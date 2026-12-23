'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {git,history,snapshots,changes,readBlob} = require('./git');

async function setup(t) {
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'rewind test '));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  await git(root,'init','-q','-b','main');
  await git(root,'config','user.email','test@example.org');
  await git(root,'config','user.name','Tester');
  await git(root,'config','core.autocrlf','false');
  return root;
}

test('recover a deleted file and compare changes without modifying HEAD or disk',async t=>{
  const root=await setup(t);
  const file='[v2] café #.txt';
  const write=(name,data)=>fs.writeFileSync(path.join(root,name),data);
  write(file,'one\r\ntwo\n');
  write('keep','first');
  await git(root,'add','.');
  await git(root,'commit','-qm','initial');
  const base=await git(root,'rev-parse','HEAD');
  fs.unlinkSync(path.join(root,file));
  write('keep','last');
  write('fresh','hello');
  await git(root,'add','.');
  await git(root,'commit','-qm','update');
  const head=await git(root,'rev-parse','HEAD');
  await git(root,'update-ref','refs/rewind/123',base);
  const files=await changes(root,base,head);
  const deleted=files.find(f=>f.file===file);
  assert.equal(deleted.newId,null);
  assert.equal(await readBlob(root,deleted.oldId),'one\r\ntwo\n');
  assert.equal(await readBlob(root,files.find(f=>f.file==='fresh').oldId),'');
  assert.equal(await readBlob(root,files.find(f=>f.file==='keep').newId),'last');
  assert.equal((await history(root,file))[1].sha,base);
  assert.equal((await history(root))[0].sha,head);
  assert.equal((await snapshots(root))[0].sha,base);
  assert.equal(await git(root,'status','--porcelain'),'');
  assert.equal(await git(root,'rev-parse','HEAD'),head);
  assert.equal(fs.existsSync(path.join(root,file)),false);
});

test('reject invalid object IDs, binary content, invalid UTF-8 and large files',async t=>{
  const root=await setup(t);
  await assert.rejects(readBlob(root,'--help'),/Invalid/);
  for (const [data,message] of [[Buffer.from([0]),/Binary/],[Buffer.from([255]),/UTF-8/],
    [Buffer.alloc(2097153),/2 MiB/]]) {
    fs.writeFileSync(path.join(root,'blob'),data);
    const id=await git(root,'hash-object','-w','blob');
    await assert.rejects(readBlob(root,id),message);
  }
});

test('a reset commit remains available via reflog',async t=>{
  const root=await setup(t);
  for (const name of ['one','two']) await git(root,'commit','--allow-empty','-qm',name);
  const saved=await git(root,'rev-parse','HEAD');
  await git(root,'reset','--soft','HEAD~1');
  assert.equal((await history(root))[1].sha,saved);
});

test('read Git Rewind snapshot labels and untracked text',async t=>{
  const root=await setup(t);
  await git(root,'commit','--allow-empty','-qm','start');
  fs.writeFileSync(path.join(root,'draft'),'draft');
  const python=process.env.PYTHON || (process.platform==='win32'?'python':'python3');
  require('node:child_process').execFileSync(python,['-m','git_rewind','snapshot','-m','Before cleanup'],{
    cwd:root,env:{...process.env,PYTHONPATH:path.resolve(__dirname,'../src')}
  });
  const [p]=await snapshots(root);
  assert.equal(p.branch,'main');
  assert.equal(p.text,'Before cleanup');
  const [f]=await changes(root,p.sha,await git(root,'rev-parse','HEAD'));
  assert.equal(await readBlob(root,f.oldId),'draft');
});

test('sidebar routes a deleted file into an untitled copy via the VS Code API',async t=>{
  const root=await setup(t);
  fs.writeFileSync(path.join(root,'gone.txt'),'rescue me');
  await git(root,'add','.');
  await git(root,'commit','-qm','before deletion');
  await git(root,'rm','gone.txt');
  await git(root,'commit','-qm','after deletion');
  const commands=new Map();
  let tree, copy;
  const stub={
    TreeItemCollapsibleState:{Collapsed:1,Expanded:2},
    EventEmitter:class {}, ThemeIcon:class {}, ThemeColor:class {},
    TreeItem:class {constructor(label){this.label=label;}},
    StatusBarAlignment:{Left:1},
    workspace:{
      workspaceFolders:[{uri:{fsPath:root}}],
      onDidChangeWorkspaceFolders(){}, registerTextDocumentContentProvider(){}, onDidCloseTextDocument(){},
      openTextDocument:async options=>options
    },
    commands:{registerCommand:(name,handler)=>commands.set(name,handler)},
    window:{
      createTreeView(name,options){tree=options.treeDataProvider;return {onDidChangeVisibility(){}};},
      onDidChangeWindowState(){},createStatusBarItem:()=>({show(){}}),
      showTextDocument:async doc=>{copy=doc;},showErrorMessage:assert.fail
    }
  };
  const code=fs.readFileSync(path.join(__dirname,'extension.js'),'utf8');
  const plugin={exports:{}};
  require('node:vm').runInNewContext(code,{module:plugin,require:name=>name==='vscode'?stub:require(name)});
  plugin.exports.activate({subscriptions:[]});
  for (const entry of require('./package.json').contributes.commands)
    assert.ok(commands.has(entry.command),entry.command);
  const [repo]=await tree.getChildren();
  const [,timeline]=await tree.getChildren(repo);
  const [,previous]=await tree.getChildren(timeline);
  const [deleted]=await tree.getChildren(previous);
  assert.equal(deleted.contextValue,'recoverable');
  await commands.get('rewind.rescue')(deleted);
  assert.equal(copy.content,'rescue me');
  assert.equal(await git(root,'status','--porcelain'),'');
});

test('visual timeline uses the selected Git objects for comparison and copy',async t=>{
  const root=await setup(t);
  for (const text of ['first','second']) {
    fs.writeFileSync(path.join(root,'notes.txt'),text);
    await git(root,'add','.');
    await git(root,'commit','-qm',text);
  }
  let receive, message, compared, copied;
  const webview={
    onDidReceiveMessage(fn){receive=fn;},
    postMessage(m){message=m;}
  };
  const api={
    window:{createWebviewPanel:()=>({webview,onDidDispose(){}})}, ViewColumn:{Active:1},
    commands:{executeCommand:(id,file)=>{compared=file;}}
  };
  require('./visual').openTimeline(api,root,async (cwd,id)=>{copied=await readBlob(cwd,id);});
  assert.match(webview.html,/function createDeck/);
  assert.doesNotMatch(webview.html,/__DECK__|__NONCE__|__THEME__/);
  new (require('node:vm').Script)(webview.html.split(/<script nonce="[^"]+">/)[1].split('</script>')[0]);
  await receive({action:'refresh'});
  assert.equal(message.history.length,1);
  await receive({action:'select',seq:1,tab:'history',index:0});
  assert.equal(message.files[0].file,'notes.txt');
  await receive({action:'rescue',i:0,seq:0});
  assert.equal(copied,undefined);
  await receive({action:'rescue',i:0,seq:1});
  assert.equal(copied,'first');
  await receive({action:'compare',i:0,seq:1});
  assert.equal(await readBlob(root,compared.newId),'second');
});

test('tape controls map right to newest, cancel pending drags and respect reduced motion', async ()=>{
  const older={}, newer={}, range={setAttribute(){}}, counter={}, detail={};
  const hero={insertAdjacentHTML(){},querySelectorAll:()=>[{animate(){assert.fail('motion disabled');}}]};
  const bar={querySelectorAll:()=>[older,newer],querySelector:q=>q==='input'?range:counter};
  const elements={'.hero':hero,'.transport':bar,'#detail':detail,'#list':{children:[]}};
  const root={querySelector:q=>elements[q]};
  const deck=fs.readFileSync(path.resolve(__dirname,'../src/git_rewind/deck.js'),'utf8');
  const create=require('node:vm').runInNewContext(deck+'\ncreateDeck',{
    setTimeout,clearTimeout,matchMedia:()=>({matches:true})
  });
  const picks=[];
  const sync=create(root,i=>{picks.push(i);sync(i,5);});
  sync(0,5);
  assert.equal(range.value,4);
  assert.equal(newer.disabled,true);
  older.onclick();
  assert.equal(counter.textContent,'02 / 05');
  range.value=0;
  range.oninput();
  assert.equal(detail.inert,true);
  range.onchange();
  assert.equal(older.disabled,true);
  assert.equal(detail.inert,false);
  newer.onclick();
  range.value=4;
  range.oninput();
  sync(0,1);
  assert.equal(bar.hidden,true);
  await new Promise(done=>setTimeout(done,130));
  assert.deepEqual(picks,[1,4,3]);
});
