"""Self-contained desktop UI. No remote fonts, scripts, or assets."""

PAGE = r"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Git Rewind</title>
<style>
:root{color-scheme:dark;--bg:#11121c;--card:#1b1d2b;--line:#33354a;--ink:#f6f4ff;
 --muted:#b1b4ce;--accent:#c5b3ff;--mint:#80e0c2;--peach:#ffba94}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,sans-serif}
main{container-type:inline-size;max-width:1040px;margin:auto;padding:20px}
header,.row,nav,footer{display:flex;align-items:center;gap:9px}
header{margin-bottom:16px;font-weight:700;font-size:16px;letter-spacing:-.4px}
svg{display:block;flex:none}
button,input{font:inherit;color:inherit;border:1px solid var(--line);border-radius:11px;padding:10px 14px;background:var(--card)}
button{cursor:pointer;font-weight:600;transition:background .15s}
button:hover:enabled{background:#34364d}
button:focus-visible,input:focus-visible{outline:2px solid var(--peach);outline-offset:1px}
button:disabled{opacity:.52;cursor:default}
header button{font-size:12px;padding:7px 10px}
.push{margin-left:auto}
.hero{position:relative;isolation:isolate;overflow:hidden;background:#252444;border-radius:18px;padding:18px 20px;border:1px solid #423d60}
canvas{position:absolute;right:0;top:0;height:100%;width:100%;z-index:-2;image-rendering:pixelated}
.hero:before{content:"";position:absolute;inset:0;background:linear-gradient(90deg,#191933 0%,#191933ed 23%,transparent 77%);z-index:-1}
h1{font-size:24px;letter-spacing:-.9px;margin:0 0 4px;max-width:69%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#branch{max-width:55%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
code,pre,.meta{font:12px/1.5 ui-monospace,Consolas,monospace}
#status{margin-top:14px;color:var(--mint);font-size:12px;font-weight:600;background:#11121cd9;padding:4px 9px;border-radius:8px;display:inline-block}
#status.warn,.warn{color:var(--peach)}
nav{margin:16px 0;gap:4px}
nav button{border:0;background:none;color:var(--muted);font-size:13px;padding:9px 11px}
nav [aria-pressed=true],nav [aria-pressed=true]:hover:enabled{background:#312c49;color:var(--accent)}
#save{border:1px solid #57506e;color:var(--accent)}
.grid{display:grid;grid-template-columns:1fr 1.08fr;gap:16px;align-items:start}
#list{max-height:54vh;overflow:auto;scrollbar-width:thin;scrollbar-color:#474861 transparent;padding:3px}
.entry{position:relative;text-align:left;display:block;width:100%;background:none;border-color:transparent;padding:11px 10px 11px 32px;font-weight:500}
.entry:before{content:"";position:absolute;left:12px;top:17px;border:2px solid #8789aa;width:6px;height:6px;border-radius:50%;background:var(--bg);z-index:1}
.entry:not(:last-child):after{content:"";position:absolute;left:16px;top:22px;height:103%;width:2px;background:var(--line)}
.entry[aria-pressed=true]{background:#28263d;border-color:#5c527f}
.entry[aria-pressed=true]:before{background:var(--accent);border-color:var(--accent);box-shadow:0 0 0 4px #c5b3ff20}
.entry span{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.meta{color:var(--muted);margin-top:4px}
.meta b,code{color:var(--accent);font-weight:500}
section,dialog{border:1px solid var(--line);background:var(--card);border-radius:16px;padding:18px;min-width:0;overflow-wrap:anywhere}
.grid>*{min-width:0}
small{font-size:11px;color:var(--muted);font-weight:650;letter-spacing:1.3px;text-transform:uppercase}
h2{font-size:17px;letter-spacing:-.3px;margin:7px 0 11px}
summary{cursor:pointer;color:var(--accent);font-size:13px}
pre{white-space:pre-wrap;background:var(--bg);padding:12px;border-radius:10px;color:#deddee}
p,footer{font-size:13px;color:var(--muted)}
.primary{background:var(--accent);color:#201739;border:0}
.primary:hover:enabled{background:#deceff}
section button,input{width:100%}
footer{margin:14px 3px;font-size:12px}
dialog{width:min(390px,94vw);color:inherit}
dialog::backdrop{background:#070712bc;backdrop-filter:blur(4px)}
dialog .row{justify-content:flex-end;margin-top:16px}
#notice{position:fixed;bottom:12px;left:50%;transform:translateX(-50%);background:#302b47;padding:12px 16px;border:1px solid #655a89;border-radius:12px;width:max-content;max-width:94vw;overflow-wrap:anywhere;box-shadow:0 6px 28px #0008}
#notice:empty,[hidden]{display:none}
@container(max-width:680px){
 header{margin-bottom:12px}
 .grid{display:block}#list{max-height:clamp(126px,27vh,240px);margin-bottom:12px}
 .entry{padding-block:8px}.entry:before{top:14px}
 nav{margin:10px 0}nav button{font-size:12px;padding:9px 7px}
 section,.hero{padding:14px}h1{font-size:21px}
 .hero:before{background:linear-gradient(90deg,#191933 0%,#191933aa 40%,transparent 85%)}
}
@media(max-width:720px){main{padding:13px}}
@container(max-width:355px){nav{flex-wrap:wrap}header{gap:5px}}
</style>
<main id="app">
<header>
<svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
<rect width="32" height="32" rx="10" fill="#c5b3ff"/>
<path fill="#241b3b" d="M5 16 15 9v14zm10 0L25 9v14z"/></svg>
Git Rewind
<button class="push" id="pin" hidden>Pin on top</button>
<button id="refresh" aria-label="Refresh" title="Refresh">
<svg width="16" height="16" viewBox="0 0 20 20" stroke="currentColor" fill="none" stroke-width="1.8"><path d="M17 8a7 7 0 1 0 0 5M17 2v6h-6"/></svg></button>
</header>
<div class="hero">
<canvas aria-hidden="true"></canvas>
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
const compact=new URLSearchParams(location.search).has('widget');
if(compact) app.style.maxWidth='470px';
// A pixel landscape drawn locally at the current window width.
function landscape(){
 const c=$('canvas'), ctx=c.getContext('2d'), w=c.width=Math.round(c.clientWidth/2), h=c.height=72;
 const sky=ctx.createLinearGradient(0,0,0,h);
 ['#30265b','#7858a4','#f38f9a','#ffbd84','#48396a'].forEach((v,i)=>sky.addColorStop(i/4,v));
 ctx.fillStyle=sky;ctx.fillRect(0,0,w,h);
 ctx.fillStyle='#ffe2c6';
 for(let i=1;i<80;i++)ctx.fillRect((i*107)%w,(i*i*19%37),1,1);
 const x=Math.round(w*.77);
 for(let y=-15;y<=15;y++){
   if(y>3 && y%3===0)continue;
   const r=Math.round(Math.sqrt(225-y*y));
   ctx.fillStyle=y<2?'#fff0b1':'#ffcf99';ctx.fillRect(x-r,31+y,2*r,1);
 }
 ['#765080','#473668','#292544','#18192e'].forEach((color,k)=>{
   ctx.fillStyle=color;
   for(let i=0;i<w;i++){
     const d=i-x, ridge= Math.sin(d/9+k)*3+Math.sin(d/4)*1.3+Math.cos(i*2);
     const top=Math.round(46+k*8-Math.min(24,Math.abs(d)*.32)+ridge);
     ctx.fillRect(i,top,1,h);
     if(k===3 && i%6===0 && Math.abs(d)>24){
       const size=4+Math.round(3*Math.sin(i));
       for(let j=0;j<size;j++)ctx.fillRect(i-(j>>1),top-size*2+j*2,1+(j>>1)*2,4);
     }
   }
 });
}
new ResizeObserver(landscape).observe($('.hero'));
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
   headers:{'X-Token':'__TOKEN__','Content-Type':'application/json'},
   method:data?'POST':'GET',body:JSON.stringify(data)
 });
 const result=await r.json();
 if(!r.ok) throw Error(result.error);
 return result;
}
function context(){return {branch:state.branch,head:state.head}}
function blocked(){return state.busy || !state.head || !state.branch}
function render(){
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
   button.append(node('span',s.text));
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
 panel.append(node('small',restore?'Restore snapshot':'Rewind preview'),
   node('h2',restore?s.text:s.destination),
   node('code',state.head.slice(0,7)+' → '+s.target.slice(0,7)));
 const summary=node('p','Checking changes…');
 panel.append(summary);
 try{
   const result=await api('preview',data);
   if(request!==revision)return;
   summary.textContent=result.removed+' out  ·  '+result.restored+' back';
   if(result.commits){
     const details=node('details','');
     details.append(node('summary','Affected commits (up to 8)'),
       node('pre',result.commits.replace(/^< /gm,'Out  ').replace(/^> /gm,'Back ')));
     panel.append(details);
   }
   panel.append(node('pre',result.files||'No file changes'));
   if(result.pushed.length)panel.append(node('p','Already on '+result.pushed.join(', ')+'. Consider git revert for shared history.','warn'));
   if(state.dirty)panel.append(node('p','Commit or stash changes first. A snapshot alone leaves your files in place.','warn'));
   const action=node('button',restore?'Restore this point':'Rewind here','primary');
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
 if(loading||writing||dialog.open)return;
 loading=true;
 try{
   const next=await api('state');
   if(writing||dialog.open)return;
   if(JSON.stringify(state)!==JSON.stringify(next)||manual){
     const old=state?.[mode][index];
     if(!old||state.head!==next.head||state.branch!==next.branch) index=0;
     else index=Math.max(0,next[mode].findIndex(s=>old.ref?s.ref===old.ref:s.sha===old.sha&&s.target===old.target));
     state=next;
     render();
   }else $('#updated').textContent='Checked '+new Date().toLocaleTimeString();
 }catch(e){
   if(!dialog.open&&!writing){
     ++revision;state=null;list.replaceChildren();$('#save').disabled=true;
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
 $('input').hidden=path!=='snapshot';
 $('input').value='';
 $('#confirm').textContent={snapshot:'Save snapshot',redo:'Restore',undo:'Rewind'}[path];
 dialog.showModal();
 (path==='snapshot'?$('input'):$('#cancel')).focus();
}
$('#save').onclick=()=>ask('snapshot',{context:context()},'Save a restore point',
 'Includes tracked and new files. Ignored files and separate staged versions are excluded.');
$('#cancel').onclick=()=>dialog.close();
$('form').onsubmit=async e=>{
 e.preventDefault();
 if(writing)return;
 const {path,data}=pending;
 if(path==='snapshot')data.label=$('input').value;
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
   if(loading)reloadAfterWrite=true;
   else await load(true);
 }
};
$('#timeline').onclick=()=>switchTo('steps');
$('#points').onclick=()=>switchTo('points');
$('#refresh').onclick=()=>load(true);
app.addEventListener('keydown',e=>{
 if(!state||dialog.open||!list.children.length||!['ArrowUp','ArrowDown'].includes(e.key))return;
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
   landscape();
   win.addEventListener('pagehide',()=>{
     document.body.prepend(app);away.hidden=true;pin.hidden=false;landscape();load();
   });
 }catch(e){notice('Pin unavailable. Keep this window beside your editor.')}
};
load();
setInterval(()=>{if(!app.ownerDocument.hidden)load()},15000);
window.addEventListener('focus',()=>load());
</script></html>"""
