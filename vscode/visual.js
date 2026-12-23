'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {randomUUID} = require('node:crypto');
const {git,history,snapshots,changes} = require('./git');

function page() {
  const assets=fs.existsSync(path.join(__dirname,'theme.css')) ? __dirname :
    path.resolve(__dirname,'../src/git_rewind');
  const theme=fs.readFileSync(path.join(assets,'theme.css'),'utf8');
  const deck=fs.readFileSync(path.join(assets,'deck.js'),'utf8');
  return fs.readFileSync(path.join(__dirname,'timeline.html'),'utf8')
    .replace('__THEME__',()=>theme).replace('__DECK__',()=>deck).replaceAll('__NONCE__',randomUUID());
}

// The webview only sends list positions. Resolve paths and IDs from Git in the host.
function openTimeline(v,root,copy) {
  const panel=v.window.createWebviewPanel('rewind.timeline','Git Rewind',v.ViewColumn.Active,
    {enableScripts:true,localResourceRoots:[],retainContextWhenHidden:true});
  const web=panel.webview;
  let state, generation=0, active;
  panel.onDidDispose(()=>{generation++;});
  web.onDidReceiveMessage(async m=>{
    try {
      if (m.action==='refresh') {
        const ticket=++generation;
        active=state=undefined;
        const head=await git(root,'rev-parse','--verify','HEAD').catch(()=>null);
        if (!head) throw Error('Make your first commit, then refresh.');
        const [branch,log,points]=await Promise.all([
          git(root,'branch','--show-current'),history(root),snapshots(root)
        ]);
        if (generation!==ticket) return;
        state={type:'state',head,name:path.basename(root),branch:branch||'Detached HEAD',
          history:log.slice(1),points};
        return web.postMessage(state);
      }
      if (!state) return;
      if (m.action==='select') {
        if (!['history','points'].includes(m.tab) || !Number.isInteger(m.index)) return;
        const entry=state[m.tab][m.index];
        if (!entry) return;
        active=undefined;
        const ticket=++generation;
        const files=await changes(root,entry.sha,state.head);
        if (generation!==ticket) return;
        active={seq:m.seq,sha:entry.sha,files:files.slice(0,500)};
        return web.postMessage({type:'files',seq:m.seq,total:files.length,
          files:active.files.map(({file,status})=>({file,status}))});
      }
      if (!active || m.seq!==active.seq || !Number.isInteger(m.i)) return;
      const f=active.files[m.i];
      if (!f) return;
      if (m.action==='compare') await v.commands.executeCommand('rewind.compare',
        {...f,root,sha:active.sha,head:state.head});
      if (m.action==='rescue' && f.oldId) await copy(root,f.oldId);
    } catch(e) {
      web.postMessage({type:'error',seq:m.seq,text:e.message});
    }
  });
  web.html=page();
}
module.exports={openTimeline};
