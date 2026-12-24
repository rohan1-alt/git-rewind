"""Self-contained desktop UI. No remote fonts, scripts, or assets."""

from pathlib import Path

_ROOT = Path(__file__).parent
_THEME = "\n".join((_ROOT / name).read_text(encoding="utf-8")
                   for name in ("theme.css", "studio.css"))
_STUDIO = (_ROOT / "studio.js").read_text(encoding="utf-8")
_DECK = (_ROOT / "deck.js").read_text(encoding="utf-8")

PAGE = r"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Git Rewind</title>
<style>__THEME__</style>
<main id="app">
<header>
<svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
<rect width="32" height="32" rx="8" fill="#ff572c"/>
<path fill="#181b1c" d="M5 16 15 9v14zm10 0L25 9v14z"/></svg>
Git Rewind
<button class="push" id="tools" disabled aria-expanded="false" aria-controls="toolsMenu">Tools ▾</button>
<button id="pin" hidden>Pin on top</button>
<button id="refresh" aria-label="Refresh" title="Refresh">
<svg width="16" height="16" viewBox="0 0 20 20" stroke="currentColor" fill="none" stroke-width="1.8"><path d="M17 8a7 7 0 1 0 0 5M17 2v6h-6"/></svg></button>
</header>
<div id="toolsMenu" hidden></div>
<div class="hero">

<h1>Connecting…</h1>
<div class="row"><svg width="15" height="16" viewBox="0 0 16 16" stroke="currentColor" fill="none" stroke-width="1.6"><circle cx="4" cy="3" r="2"/><circle cx="4" cy="13" r="2"/><circle cx="12" cy="4" r="2"/><path d="M4 5v6m0 0q0-3 4-3t4-2"/></svg>
<span id="branch"></span><code id="hash"></code></div>
<div id="status">Reading local repository</div>
</div>
<nav>
<button id="timeline">Timeline</button>
<button id="points">Restore points</button>
<button id="save" class="push" disabled>+ Snapshot</button>
</nav>
<div class="grid"><div id="list"></div><section id="detail" aria-live="polite">Loading history…</section></div>
<section id="studio" hidden></section>
<footer><span>Local only</span><span class="push" id="updated"></span></footer>
<dialog><form>
<h2 id="title"></h2><p id="copy"></p>
<input maxlength="80" placeholder="Before refactor (optional)" aria-label="Snapshot name">
<div class="row"><button type="button" id="cancel">Cancel</button><button class="primary" id="confirm">Confirm</button></div>
</form></dialog>
<div id="notice" role="status"></div>
</main>
<p id="away" hidden>Git Rewind is pinned. Close the floating window to bring it back here.</p>
<script>
const app=document.querySelector('main'), $=q=>app.querySelector(q);
__DECK__
const syncDeck=createDeck(app,i=>app.dataset.tool==='machine'?browseStep(i):select(i));
const project=new URLSearchParams(location.search).get('project')||'0';
const compact=new URLSearchParams(location.search).has('widget');
if(compact) app.style.maxWidth='470px';
const dialog=$('dialog'), panel=$('#detail'), list=$('#list');
let state, reloadAfterWrite=false, mode='steps', index=0, revision=0, loading=false, writing=false, pending;
function node(tag,text,cls=''){
 const el=document.createElement(tag);
 el.textContent=text;
 el.className=cls;
 return el;
}
function notice(text){
 const box=$('#notice');
 box.textContent=text;
 clearTimeout(box.timer);
 box.timer=setTimeout(()=>box.textContent='',6000);
}
async function api(path,data){
 const r=await fetch('/api/'+path,{
   headers:{'X-Token':'__TOKEN__','X-Project':project,'Content-Type':'application/json'},
   method:data?'POST':'GET',body:JSON.stringify(data)
 });
 const result=await r.json();
 if(!r.ok) throw Error(result.error);
 return result;
}
function context(){return {branch:state.branch,head:state.head}}
function blocked(){return state.busy || !state.head || !state.branch}
function render(){
 $('#tools').disabled=false;
 $('h1').textContent=$('h1').title=state.name;
 $('#branch').textContent=$('#branch').title=state.branch||'Detached HEAD';
 $('#hash').textContent=state.head?.slice(0,7)||'';
 const status=$('#status');
 status.className=state.dirty||blocked()?'warn':'';
 status.textContent=state.busy?'Finish '+state.busy+' first':!state.head?'Make your first commit':
   !state.branch?'Switch to a branch':state.dirty?
   Object.entries(state.counts).filter(([,n])=>n).map(([k,n])=>n+' '+k).join(' · '):'●  Working tree clean';
 $('#save').disabled=!!blocked()||writing;
 $('#timeline').setAttribute('aria-pressed',mode==='steps');
 $('#points').setAttribute('aria-pressed',mode==='points');
 $('#updated').textContent='Checked '+new Date().toLocaleTimeString();
 const scroll=list.scrollTop;
 list.replaceChildren();
 state[mode].forEach((s,i)=>{
   const button=node('button','','entry');
   button.title=s.text;
   const title=mode==='steps'?s.text.replace(/^You committed: "(.*)"$/, '$1'):s.text;
   button.append(node('span',title));
   const meta=node('div','','meta');
   meta.append(node('b',(s.sha||s.target).slice(0,7)),' · '+s.ago);
   button.append(meta);
   button.onclick=()=>select(i);
   list.append(button);
 });
 list.scrollTop=scroll;
 select(index);
}
async function select(i){
 const request=++revision;
 index=i;
 syncDeck(i,state[mode].length);
 const s=state[mode][i], restore=mode==='points';
 Array.from(list.children).forEach((el,j)=>el.setAttribute('aria-pressed',j===i));
 panel.replaceChildren();
 if(!s||!state.branch||!state.head){
   panel.append(node('h2',!state.head?'Make your first commit':!state.branch?'Switch to a branch':
     restore?'No restore points here yet':'Nothing to rewind yet'),
     node('p',restore?'Save a snapshot to capture this branch and your files.':
       'Rewind needs two local branch history entries. New commits will appear here.'));
   return;
 }
 const data={context:context(),target:s.target};
 if(restore)Object.assign(data,{ref:s.ref,snap:s.snap});
 else Object.assign(data,{i:s.i,sha:s.sha});
 const route=node('div','','route');
 route.append(node('code',state.head.slice(0,7)),'→',node('code',s.target.slice(0,7)));
 panel.append(node('small',restore?'Restore snapshot':'Rewind preview'),
   node('h2',restore?s.text:s.destination),
   route);
 const summary=node('p','Checking changes…');
 panel.append(summary);
 try{
   const result=await api('preview',data);
   if(request!==revision)return;
   summary.className='totals';
   summary.replaceChildren(node('span','Commits removed: '+result.removed,'out'),
     node('span','Restored: '+result.restored,'back'));
   if(result.commits){
     const details=node('details','');
     details.append(node('summary','Affected commits (up to 8)'),
       node('pre',result.commits.replace(/^< /gm,'Out  ').replace(/^> /gm,'Back ')));
     panel.append(details);
   }
   panel.append(node('pre',result.files||'No file changes'));
   if(result.pushed.length)panel.append(node('p','Already on '+result.pushed.join(', ')+'. Consider git revert for shared history.','warn'));
   if(state.dirty)panel.append(node('p','Commit or stash changes first. A snapshot alone leaves your files in place.','warn'));
   const action=node('button',restore?'Restore this point':'◀◀  Rewind here','primary');
   action.disabled=!!blocked()||state.dirty||writing;
   action.onclick=()=>ask(restore?'redo':'undo',data,
     (restore?'Restore files and move ':'Move ')+state.branch+' to '+s.target.slice(0,7)+'?',
     'Git Rewind will save a restore point first. This changes local history and files. Ignored files are outside snapshots.');
   panel.append(action);
 }catch(e){if(request===revision)summary.textContent=e.message}
}
function switchTo(tab){
 if(!state||writing)return;
 mode=tab;index=0;list.scrollTop=0;render();
}
async function load(manual=false){
 if(loading||writing||dialog.open||app.dataset.tool)return;
 loading=true;
 try{
   const next=await api('state');
   if(writing||reloadAfterWrite||dialog.open||app.dataset.tool)return;
   if(JSON.stringify(state)!==JSON.stringify(next)||manual){
     const old=state?.[mode][index];
     if(!old||state.head!==next.head||state.branch!==next.branch) index=0;
     else index=Math.max(0,next[mode].findIndex(s=>old.ref?s.ref===old.ref:s.sha===old.sha&&s.target===old.target));
     state=next;
     render();
   }else $('#updated').textContent='Checked '+new Date().toLocaleTimeString();
 }catch(e){
   if(!app.dataset.tool&&!dialog.open&&!writing){
     ++revision;syncDeck(0,0);state=null;list.replaceChildren();$('#save').disabled=true;
     toggleTools(false);$('#tools').disabled=true;
     $('#status').textContent='Disconnected';
     panel.textContent='Refresh or restart Git Rewind. '+e.message;
   }
 }finally{
   loading=false;
   if(reloadAfterWrite){reloadAfterWrite=false;load(true)}
 }
}
function ask(path,data,title,copy){
 if(writing)return;
 pending={path,data};
 $('#title').textContent=title;
 $('#copy').textContent=copy;
 $('dialog input').hidden=path!=='snapshot';
 $('dialog input').value='';
 $('#confirm').textContent={snapshot:'Save snapshot',redo:'Restore',undo:'Rewind'}[path];
 dialog.showModal();
 (path==='snapshot'?$('dialog input'):$('#cancel')).focus();
}
$('#save').onclick=()=>ask('snapshot',{context:context()},'Save a restore point',
 'Includes tracked and new files. Ignored files and separate staged versions are excluded.');
$('#cancel').onclick=()=>dialog.close();
$('form').onsubmit=async e=>{
 e.preventDefault();
 if(writing||!pending)return;
 const {path,data}=pending;
 pending=null;
 if(path==='snapshot')data.label=$('dialog input').value;
 writing=true;
 ++revision;
 dialog.close();
 app.inert=true;
 try{
   const result=await api(path,data);
   notice(result.message);
   mode=path==='snapshot'?'points':'steps';index=0;list.scrollTop=0;
 }catch(err){notice(err.message)}
 finally{
   writing=false;app.inert=false;
   if(loading){reloadAfterWrite=true;panel.replaceChildren();$('#save').disabled=true;}
   else await load(true);
 }
};
$('#timeline').onclick=()=>switchTo('steps');
$('#points').onclick=()=>switchTo('points');
$('#refresh').onclick=()=>load(true);
app.addEventListener('keydown',e=>{
 if(e.key==='Escape' && !toolMenu.hidden && !dialog.open){
   toggleTools(false);$('#tools').focus();return;
 }
 if(!toolMenu.hidden||app.dataset.tool||e.target.type==='range'||!state||dialog.open||!list.children.length||!['ArrowUp','ArrowDown'].includes(e.key))return;
 e.preventDefault();
 const i=Math.max(0,Math.min(list.children.length-1,index+(e.key==='ArrowUp'?-1:1)));
 select(i);list.children[i].focus();
});
const pin=$('#pin');
pin.hidden=!window.documentPictureInPicture;
pin.onclick=async()=>{
 try{
   const win=await window.documentPictureInPicture.requestWindow({width:440,height:720});
   win.document.head.append(document.querySelector('style').cloneNode(true));
   const away=document.querySelector('#away');
   away.hidden=false;pin.hidden=true;
   win.document.body.append(app);
   win.addEventListener('pagehide',()=>{
     document.body.prepend(app);away.hidden=true;pin.hidden=false;load();
   });
 }catch(e){notice('Pin unavailable. Keep this window beside your editor.')}
};
__STUDIO__
load();
setInterval(()=>{if(!app.ownerDocument.hidden)load()},15000);
window.addEventListener('focus',()=>load());
</script></html>""".replace("__THEME__", _THEME).replace("__DECK__", _DECK).replace("__STUDIO__", _STUDIO)
