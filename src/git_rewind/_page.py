PAGE = r"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>git rewind</title>
<style>
:root{--bg:#1e1e2e;--card:#181825;--line:#313244;--fg:#cdd6f4;--dim:#6c7086;--pu:#cba6f7;--gr:#a6e3a1;--rd:#f38ba8;--cy:#89dceb;--yl:#f9e2af}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,"Segoe UI",sans-serif}
.mono{font-family:ui-monospace,Consolas,Menlo,monospace}
header{display:flex;align-items:center;gap:12px;padding:18px 24px;border-bottom:1px solid var(--line)}
h1{margin:0;font-size:20px;color:var(--pu)}.pill{padding:2px 12px;border-radius:99px;background:var(--card);border:1px solid var(--line);color:var(--cy);font-size:13px}
main{display:grid;grid-template-columns:1.1fr 1fr;gap:20px;padding:20px 24px}@media(max-width:800px){main{grid-template-columns:1fr}}
h2{margin:0 0 12px;font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--dim)}
.step{display:flex;justify-content:space-between;gap:12px;padding:12px 14px;margin-bottom:8px;background:var(--card);border:1px solid var(--line);border-radius:10px;cursor:pointer;transition:.12s}
.step:hover{border-color:var(--dim)}.step.sel{border-color:var(--pu);box-shadow:0 0 0 1px var(--pu)}.step small{color:var(--dim);white-space:nowrap}
.panel{position:sticky;top:20px;align-self:start;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
.row{padding:3px 0;font-size:13px;word-break:break-word}.rd{color:var(--rd)}.gr{color:var(--gr)}.dim{color:var(--dim)}.warn{color:var(--yl);margin-top:10px;font-size:13px}
button{font:600 14px system-ui,sans-serif;border:1px solid var(--line);background:var(--bg);color:var(--fg);padding:9px 16px;border-radius:9px;cursor:pointer}
button:hover:not(:disabled){border-color:var(--pu)}button:disabled{opacity:.4;cursor:default}button.primary{background:var(--pu);border-color:var(--pu);color:#1e1e2e}
.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}.bar{display:flex;gap:8px;flex-wrap:wrap;padding:0 24px 24px}
#toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);padding:10px 18px;border-radius:10px;background:var(--card);border:1px solid var(--gr);display:none}#toast.err{border-color:var(--rd)}
</style>
<header><h1 class="mono">git rewind</h1><span class="pill mono" id="branch"></span><span class="dim" id="note"></span></header>
<main><section><h2>What happened (newest first)</h2><div id="steps"></div></section><section class="panel" id="panel"></section></main>
<div class="bar"><button id="redo">Redo (undo the undo)</button><button id="snap">Save restore point now</button></div>
<div id="toast"></div>
<script>
const T="__TOKEN__";let S=null,sel=0,ask=false,force=false;
const $=q=>document.querySelector(q);
function el(t,c,x){const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
async function api(p,b){const r=await fetch(p,{method:b?"POST":"GET",headers:{"X-Token":T,"Content-Type":"application/json"},body:b?JSON.stringify(b):undefined});const j=await r.json();if(!r.ok)throw new Error(j.error||"Something went wrong");return j}
function toast(m,ok=true){const t=$("#toast");t.textContent=m;t.className=ok?"":"err";t.style.display="block";clearTimeout(t.h);t.h=setTimeout(()=>t.style.display="none",4000)}
async function load(){try{S=await api("/api/state");sel=Math.min(sel,Math.max(0,S.steps.length-1));render()}catch(e){toast(e.message,false)}}
async function run(path,body){try{const r=await api(path,body);toast(r.message);ask=false;force=false;sel=0;await load()}catch(e){toast(e.message,false);if(path=="/api/undo"){force=true;render()}}}
function render(){
 $("#branch").textContent=S.branch;$("#note").textContent=S.busy?"Finish the "+S.busy+" in progress first.":(S.dirty?"You have uncommitted changes. They are saved before any undo.":"");
 const list=$("#steps");list.replaceChildren();
 if(!S.steps.length)list.append(el("div","dim","Nothing to undo yet."));
 S.steps.forEach((s,i)=>{const d=el("div","step"+(i==sel?" sel":""));d.append(el("span",null,s.text),el("small",null,s.ago));d.onclick=()=>{sel=i;ask=false;force=false;render()};list.append(d)});
 const p=$("#panel");p.replaceChildren();const s=S.steps[sel];if(!s){p.append(el("div","dim","Pick a step to see what changes."));}else{
  p.append(el("h2",null,"Undoing this step will"));
  if(!s.removed.length&&!s.restored.length)p.append(el("div","row dim","only move the branch pointer"));
  s.removed.forEach(c=>p.append(el("div","row mono rd","\u2212 "+c[0]+" "+c[1])));
  s.restored.forEach(c=>p.append(el("div","row mono gr","+ "+c[0]+" "+c[1])));
  if(s.stat)p.append(el("div","row dim",s.stat.trim()));
  if(s.removed.length&&S.pushed.length)p.append(el("div","warn","Already pushed to "+S.pushed[0]+". You would need to force-push; consider git revert for shared branches."));
  const a=el("div","actions");
  if(!ask){const b=el("button","primary","Undo this step");b.disabled=!!S.busy;b.onclick=()=>{ask=true;render()};a.append(b)}
  else{const y=el("button","primary",force?"Force undo (work stays saved)":"Yes, undo it");y.onclick=()=>run("/api/undo",{i:s.i,sha:s.sha,hard:force});const n=el("button",null,"Cancel");n.onclick=()=>{ask=false;force=false;render()};a.append(y,n)}
  p.append(a)}
 const r=$("#redo");r.disabled=!S.latest_point||!!S.busy;r.title=S.latest_point?S.latest_point.reason+" ("+S.latest_point.ago+")":"No restore point yet";r.onclick=()=>run("/api/redo",{});
 $("#snap").onclick=()=>run("/api/snapshot",{});}
load();
</script></html>"""
