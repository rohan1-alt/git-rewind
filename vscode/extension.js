'use strict';
const v = require('vscode');
const path = require('node:path');
const {randomUUID} = require('node:crypto');
const {git, history, snapshots, changes, readBlob} = require('./git');
const {Collapsed, Expanded} = v.TreeItemCollapsibleState;

function item(label, icon, props={}, fold, color) {
  const row = new v.TreeItem(label, fold);
  row.iconPath = new v.ThemeIcon(icon, color && new v.ThemeColor(color));
  return Object.assign(row, props);
}

async function roots() {
  const paths = await Promise.all((v.workspace.workspaceFolders || []).map(async folder => {
    try { return await git(folder.uri.fsPath, 'rev-parse', '--show-toplevel'); }
    catch { return null; }
  }));
  return [...new Set(paths.filter(Boolean))];
}

async function pickRoot() {
  const paths = await roots();
  if (!paths.length) throw Error('Open a Git folder and check that Git is on PATH.');
  return paths.length===1 ? paths[0] : v.window.showQuickPick(paths,{title:'Choose a repository'});
}

async function children(row) {
  if (!row) {
    const paths = await roots();
    if (!paths.length) return [item('Open a Git folder to begin','folder-open',{
      command:{command:'vscode.openFolder',title:'Open folder'}
    })];
    return Promise.all(paths.map(async root => {
      const head = await git(root,'rev-parse','--verify','HEAD').catch(()=>null);
      const branch = await git(root,'branch','--show-current');
      return item(path.basename(root),'repo',{kind:'root', root, head, tooltip:root,
        description:branch || head?.slice(0,7) || 'No commits'}, Expanded);
    }));
  }
  const {root, head} = row;
  if (row.kind==='root') {
    if (!head) return [item('Make your first commit to begin','info')];
    return [
      item('Restore points','bookmark',{kind:'points',root,head},Collapsed,'charts.yellow'),
      item('Local timeline','history',{kind:'timeline',root,head},Expanded,'charts.purple')
    ];
  }
  if (row.kind==='points' || row.kind==='timeline') {
    const points = row.kind==='points';
    const entries = points ? await snapshots(root) : await history(root);
    if (!entries.length) return [item(points?'Use the camera to save a snapshot':'No local history','info')];
    return entries.map(({sha,text,time,branch})=>{
      const current = sha===head;
      const rev = sha.slice(0,7);
      return item(text || rev, points?'bookmark':current?'target':'git-commit',{
        root,head,sha,kind:'revision',description:branch|| (current?'HEAD':rev),
        tooltip:[text,branch,rev,new Date(time*1000).toLocaleString()].filter(Boolean).join('\n')
      },current?undefined:Collapsed,points?'charts.yellow':current?'charts.green':'charts.purple');
    });
  }
  if (row.kind==='revision') {
    const files = await changes(root,row.sha,head);
    if (!files.length) return [item('No file differences from HEAD','check')];
    const result = files.slice(0,500).map(f=>{
      const deleted = !f.newId, added = !f.oldId;
      const props = {...f,root,head,sha:row.sha};
      return item(path.posix.basename(f.file),deleted?'diff-removed':added?'diff-added':'diff-modified',{
        ...props,description:path.posix.dirname(f.file), tooltip:f.file,
        contextValue:added?'new':'recoverable',
        command:{command:'rewind.compare',title:'Compare with HEAD',arguments:[props]}
      },undefined,deleted?'gitDecoration.deletedResourceForeground':
        added?'gitDecoration.addedResourceForeground':'gitDecoration.modifiedResourceForeground');
    });
    if (files.length>500) result.push(item('Showing the first 500 changes','info'));
    return result;
  }
  return [];
}

function activate(context) {
  const keep = (...items)=>context.subscriptions.push(...items);
  const updates = new v.EventEmitter();
  const refresh = ()=>updates.fire(undefined);
  const documents = new Map();
  const error = e=>v.window.showErrorMessage('Git Rewind · '+e.message);
  const register = (id,handler)=>keep(v.commands.registerCommand('rewind.'+id,async (...args)=>{
    try { await handler(...args); } catch(e) { await error(e); }
  }));
  const view = v.window.createTreeView('rewind.history',{treeDataProvider:{
    onDidChangeTreeData:updates.event, getTreeItem:r=>r,
    getChildren:async row=>{
      try { return await children(row); }
      catch(e) { return [item('Refresh to retry','warning',{tooltip:e.message})]; }
    }
  }});
  keep(updates,view,v.workspace.onDidChangeWorkspaceFolders(refresh),
    view.onDidChangeVisibility(e=>{ if(e.visible) refresh(); }),
    v.window.onDidChangeWindowState(e=>{ if(e.focused && view.visible) refresh(); }));
  const bar = v.window.createStatusBarItem(v.StatusBarAlignment.Left, 45);
  bar.text='$(history) Rewind';
  bar.tooltip='Open Git Rewind recovery';
  bar.command='rewind.history.focus';
  bar.show();
  keep(bar);
  keep(v.workspace.registerTextDocumentContentProvider('git-rewind',{
    provideTextDocumentContent(uri) {
      const source=documents.get(uri.toString());
      if (!source) throw Error('Reopen this comparison from Git Rewind.');
      return readBlob(source.root,source.id);
    }
  }),v.workspace.onDidCloseTextDocument(doc=>documents.delete(doc.uri.toString())));

  function virtual(root,id,file) {
    const uri=v.Uri.from({scheme:'git-rewind',path:'/'+randomUUID()+'/'+path.posix.basename(file)});
    documents.set(uri.toString(),{root,id});
    return uri;
  }
  async function rescue(root,id,language) {
    const content=await readBlob(root,id);
    const copy=await v.workspace.openTextDocument({content,language});
    await v.window.showTextDocument(copy,{preview:false});
  }
  register('visual',async ()=>{
    const root=await pickRoot();
    if (root) require('./visual').openTimeline(v,root,rescue);
  });
  register('refresh',refresh);
  register('compare',async ({root,file,oldId,newId,sha,head})=>{
    const title=path.posix.basename(file)+' · '+sha.slice(0,7)+' ↔ HEAD '+head.slice(0,7);
    await v.commands.executeCommand('vscode.diff',virtual(root,oldId,file),virtual(root,newId,file),title);
  });
  register('rescue',row=>rescue(row.root,row.oldId));
  register('file',async ()=>{
    const doc=v.window.activeTextEditor?.document;
    if (doc?.uri.scheme!=='file') throw Error('Open a saved file in a Git folder.');
    const root=await git(path.dirname(doc.uri.fsPath),'rev-parse','--show-toplevel');
    const file=path.relative(root,doc.uri.fsPath).split(path.sep).join('/');
    const entries=await history(root,file);
    if (!entries.length) throw Error('No commits found at this path.');
    const pick=await v.window.showQuickPick(entries.map(e=>({
      label:e.text||e.sha.slice(0,7), description:e.sha.slice(0,7),
      detail:new Date(e.time*1000).toLocaleString(),sha:e.sha
    })),{title:'File history · '+path.basename(file),matchOnDescription:true});
    if (!pick) return;
    const id=await git(root,'rev-parse','--verify',pick.sha+':'+file).catch(()=>null);
    if (!id) throw Error('File absent in that commit. Select an earlier version.');
    const action=await v.window.showQuickPick(['Compare with editor','Open recovered copy']);
    if (action==='Compare with editor') {
      await v.commands.executeCommand('vscode.diff',virtual(root,id,file),doc.uri,
        path.basename(file)+' · '+pick.description+' ↔ Editor');
    } else if (action) await rescue(root,id,doc.languageId);
  });
  register('snapshot',async ()=>{
    const root=await pickRoot();
    if (!root) return;
    if (v.workspace.textDocuments.some(d=>d.isDirty && d.uri.scheme==='file' &&
        d.uri.fsPath.startsWith(path.resolve(root)+path.sep)))
      throw Error('Save editor changes before taking a snapshot.');
    const name=await v.window.showInputBox({title:'Save files on disk, including new non-ignored files',
      prompt:'Ignored files and separately staged versions are excluded.',
      validateInput:s=>!s.trim()||s.length>80||/[\u0000-\u001f\u007f-\u009f]/.test(s)?'Enter a name of 1–80 characters.':null});
    if (!name) return;
    await git(root,'rewind','snapshot','--message='+name.trim());
    refresh();
    v.window.showInformationMessage('Saved a restore point · '+name.trim());
  });
  register('widget',async ()=>{
    const root=await pickRoot();
    if (!root) return;
    const terminal=v.window.createTerminal({name:'Git Rewind',cwd:root,shellPath:'git',shellArgs:['rewind','widget']});
    terminal.show();
  });
}
module.exports={activate};
