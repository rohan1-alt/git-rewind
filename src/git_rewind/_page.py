PAGE = r"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>git rewind</title>
<style>
:root{--bg:#11111b;--card:#1e1e2e;--card2:#181825;--line:#313244;--fg:#cdd6f4;--dim:#7f849c;--pu:#cba6f7;--gr:#a6e3a1;--rd:#f38ba8;--cy:#89dceb;--yl:#f9e2af}
*{box-sizing:border-box}html,body{height:100%}
body{margin:0;display:flex;flex-direction:column;overflow:hidden;color:var(--fg);font:14px/1.5 "Segoe UI Variable","Segoe UI",system-ui,sans-serif;background:radial-gradient(900px 500px at 85% -10%,#2b2250 0,transparent 60%),var(--bg);user-select:none}
.mono{font-family:ui-monospace,"Cascadia Code",Consolas,Menlo,monospace}.dim{color:var(--dim)}
::-webkit-scrollbar{width:10px}::-webkit-scrollbar-thumb{background:var(--line);border-radius:9px;border:3px solid transparent;background-clip:content-box}
.top{display:flex;align-items:center;gap:12px;padding:14px 20px;border-bottom:1px solid var(--line);background:rgba(24,24,37,.75);backdrop-filter:blur(10px)}
.logo{width:26px;height:26px;fill:var(--pu)}.top b{font-size:17px;letter-spacing:.2px}
.pill,.chip{padding:2px 12px;border-radius:99px;font-size:12.5px;border:1px solid var(--line);background:var(--card2)}.pill{color:var(--cy)}
.chip.ok{color:var(--gr)}.chip.warn{color:var(--yl)}.chip.bad{color:var(--rd)}
main{flex:1;min-height:0;display:grid;grid-template-columns:minmax(300px,38%) 1fr}@media(max-width:760px){main{grid-template-columns:1fr}}
aside,#panel{overflow:auto;padding:18px 22px}aside{border-right:1px solid var(--line)}
.lbl{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--dim);margin-bottom:12px}
.tl{position:relative;padding-left:24px}.tl:before{content:"";position:absolute;left:7px;top:10px;bottom:10px;width:2px;background:var(--line)}
.step{position:relative;display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 14px;margin-bottom:8px;background:var(--card2);border:1px solid var(--line);border-radius:12px;cursor:pointer;transition:transform .12s,border-color .12s,background .12s}
.step:hover{transform:translateX(3px);border-color:var(--dim)}
.step:before{content:"";position:absolute;left:-23px;top:50%;margin-top:-6px;width:12px;height:12px;border-radius:50%;background:var(--bg);border:2px solid var(--dim)}
.step.gone{background:rgba(243,139,168,.07);border-color:rgba(243,139,168,.25)}.step.gone:before{border-color:var(--rd);background:var(--rd)}
.step.sel{border-color:var(--pu);box-shadow:0 0 0 1px var(--pu),0 6px 24px rgba(203,166,247,.15)}
.step.sel:before{box-shadow:0 0 0 5px rgba(243,139,168,.2)}
.step .t{font-weight:600}.step .sub{font-size:12px;color:var(--dim)}
.tag{font-size:11px;padding:1px 9px;border-radius:99px;color:var(--cy);border:1px solid rgba(137,220,235,.4);white-space:nowrap}
#panel>*{animation:up .25s both}@keyframes up{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
h1{margin:0 0 18px;font-size:24px;line-height:1.25}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:16px}
.tile{background:var(--card2);border:1px solid var(--line);border-radius:12px;padding:12px 14px}.tile .n{font-size:22px;font-weight:700}.tile .k{font-size:12px;color:var(--dim)}
.rd{color:var(--rd)}.gr{color:var(--gr)}
.box{background:var(--card2);border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin-bottom:14px}
.row{padding:3px 0;font-size:13px;word-break:break-word}
.note{display:flex;gap:8px;font-size:13px;margin:6px 0;color:var(--dim)}.note:before{content:"\2713";color:var(--gr)}.note.w{color:var(--yl)}.note.w:before{content:"!";color:var(--yl);font-weight:700}
.actions{display:flex;gap:10px;margin-top:18px;align-items:center;flex-wrap:wrap}
button{font:600 14px "Segoe UI",system-ui,sans-serif;border:1px solid var(--line);background:var(--card2);color:var(--fg);padding:10px 18px;border-radius:11px;cursor:pointer;transition:.12s}
button:hover:not(:disabled){border-color:var(--pu);transform:translateY(-1px)}button:disabled{opacity:.4;cursor:default}button:focus-visible{outline:2px solid var(--cy);outline-offset:2px}
button.primary{background:linear-gradient(135deg,#cba6f7,#b4befe);border:0;color:#1e1e2e}button.danger{background:linear-gradient(135deg,#f38ba8,#eba0ac);border:0;color:#1e1e2e}
kbd{font:11px ui-monospace,Consolas,monospace;padding:0 6px;border:1px solid currentColor;border-radius:5px;opacity:.7;margin-left:6px}
footer{display:flex;align-items:center;gap:10px;padding:12px 20px;border-top:1px solid var(--line);background:rgba(24,24,37,.75)}footer .g{flex:1}footer .h{font-size:12px;color:var(--dim)}
.empty{text-align:center;color:var(--dim);margin-top:60px;font-size:15px}
#toast{position:fixed;left:50%;bottom:72px;transform:translate(-50%,20px);opacity:0;padding:11px 20px;border-radius:12px;background:var(--card);border:1px solid var(--gr);box-shadow:0 10px 30px rgba(0,0,0,.4);transition:.25s;pointer-events:none}
#toast.show{opacity:1;transform:translate(-50%,0)}#toast.err{border-color:var(--rd)}
</style>
<header class="top"><svg class="logo" viewBox="0 0 24 24"><path d="M11 6v12L2 12zM22 6v12l-9-6z"/></svg><b class="mono">git rewind</b><span class="pill mono" id="branch"></span><span class="chip" id="chip"></span></header>
<main><aside><div class="lbl">History &middot; newest first</div><div class="tl" id="steps"></div></aside><section id="panel"></section></main>
<footer><button id="redo">&#8634; Redo</button><button id="snap">Save restore point</button><span class="g"></span><span class="h">&uarr; &darr; choose &middot; Enter rewind &middot; Esc cancel</span></footer>
<div id="toast"></div>
<script>
const T="__TOKEN__";let S=null,sel=0,ask=false,force=false;
const $=q=>document.querySelector(q);
function el(t,c,x){const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
async function api(p,b){const r=await fetch(p,{method:b?"POST":"GET",headers:{"X-Token":T,"Content-Type":"application/json"},body:b?JSON.stringify(b):undefined});const j=await r.json();if(!r.ok)throw new Error(j.error||"Something went wrong");return j}
function toast(m,ok=true){const t=$("#toast");t.textContent=m;t.className="show"+(ok?"":" err");clearTimeout(t.h);t.h=setTimeout(()=>t.className="",4200)}
async function load(){try{S=await api("/api/state");sel=Math.min(sel,Math.max(0,S.steps.length-1));render()}catch(e){toast(e.message,false)}}
async function run(path,body){try{const r=await api(path,body);toast(r.message);ask=false;force=false;sel=0;await load()}catch(e){toast(e.message,false);if(path=="/api/undo"){force=true;render()}}}
function tile(label,val,cls){const t=el("div","tile");t.append(el("div","n "+(cls||""),val),el("div","k",label));return t}
function pick(i){sel=i;ask=false;force=false;render()}
function go(){const s=S.steps[sel];if(!s||S.busy)return;if(!ask){ask=true;render()}else run("/api/undo",{i:s.i,sha:s.sha,hard:force})}
function render(){
 $("#branch").textContent=S.branch;const c=$("#chip");
 c.textContent=S.busy?"Finish the "+S.busy+" first":S.dirty?"Uncommitted changes (kept safe)":"Working tree clean";c.className="chip "+(S.busy?"bad":S.dirty?"warn":"ok");
 const list=$("#steps");list.replaceChildren();
 if(!S.steps.length)list.append(el("div","dim","Nothing to undo yet."));
 S.steps.forEach((s,i)=>{const d=el("div","step"+(i<=sel?" gone":"")+(i==sel?" sel":""));
  const m=el("div");m.append(el("div","t",s.text));const sub=el("div","sub");sub.append(el("span","mono",s.sha.slice(0,7)),el("span",null,"  \u00b7  "+s.ago));m.append(sub);d.append(m);
  if(i==sel+1)d.append(el("span","tag","you land here"));d.onclick=()=>pick(i);list.append(d)});
 const p=$("#panel");p.replaceChildren();const s=S.steps[sel];
 if(!s){p.append(el("div","empty","Nothing to rewind yet. Make a few commits and come back."))}else{
  p.append(el("div","lbl","Rewind to just before"));p.append(el("h1",null,s.text));
  const f=/(\d+) files? changed/.exec(s.stat||""),a=/(\d+) insertions?/.exec(s.stat||""),b=/(\d+) deletions?/.exec(s.stat||"");
  const st=el("div","stats");st.append(tile("Commits undone",s.removed.length>=6?"6+":String(s.removed.length),"rd"),tile("Files touched",f?f[1]:"0"),tile("Lines changed",(a?"+"+a[1]:"+0")+" / "+(b?"\u2212"+b[1]:"\u22120")));p.append(st);
  if(s.removed.length||s.restored.length){const bx=el("div","box");
   s.removed.forEach(x=>bx.append(el("div","row mono rd","\u2212 "+x[0]+"  "+x[1])));s.restored.forEach(x=>bx.append(el("div","row mono gr","+ "+x[0]+"  "+x[1])));p.append(bx)}
  p.append(el("div","note","A restore point is saved first. Redo brings everything back."));
  if(S.dirty)p.append(el("div","note","Your uncommitted files stay in place."));
  if(s.removed.length&&S.pushed.length)p.append(el("div","note w","Already pushed to "+S.pushed[0]+". You would need to force-push; consider git revert for shared branches."));
  const a2=el("div","actions");
  if(!ask){const x=el("button","primary","Rewind to here");x.append(el("kbd",null,"Enter"));x.disabled=!!S.busy;x.onclick=go;a2.append(x)}
  else{const y=el("button","danger",force?"Force it (your work stays saved)":"Yes, rewind");y.onclick=go;const n=el("button",null,"Cancel");n.onclick=()=>{ask=false;force=false;render()};a2.append(y,n)}
  p.append(a2)}
 const r=$("#redo");r.disabled=!S.latest_point||!!S.busy;r.title=S.latest_point?S.latest_point.reason+" ("+S.latest_point.ago+")":"No restore point yet";r.onclick=()=>run("/api/redo",{});
 $("#snap").onclick=()=>run("/api/snapshot",{});
 const cur=document.querySelector(".step.sel");if(cur)cur.scrollIntoView({block:"nearest"})}
addEventListener("keydown",e=>{if(!S||!S.steps.length)return;
 if(e.key=="ArrowDown"){pick(Math.min(sel+1,S.steps.length-1));e.preventDefault()}
 else if(e.key=="ArrowUp"){pick(Math.max(sel-1,0));e.preventDefault()}
 else if(e.key=="Enter"&&e.target.tagName!="BUTTON"){go()}
 else if(e.key=="Escape"){ask=false;force=false;render()}});
load();
</script></html>"""
