// Project-scoped views. All repository text is rendered as text nodes.
const studio=$('#studio'), toolMenu=$('#toolsMenu');
const inspectGit=(tool,data={})=>api('inspect',{tool,...data});
function button(label,fn,cls=''){
 const b=node('button',label,cls);
 b.type='button';
 b.onclick=async()=>{try{await fn()}catch(err){notice(err.message)}};
 return b;
}
function box(parent,cls=''){
 const div=node('div','',cls);
 parent.append(div);
 return div;
}
function field(parent,placeholder){
 const el=node('input','');
 el.type='search';el.placeholder=placeholder;
 el.setAttribute('aria-label',placeholder);
 parent.append(el);
 return el;
}
function report(parent,err){parent.replaceChildren(node('p',err.message,'warn'))}
function saveText(name,text){
 const a=node('a','');
 a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));
 a.download=(name.split('/').pop()||'copy')+'.recovered.txt';
 app.append(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
async function showBlob(parent,f,query=''){
 parent.replaceChildren();
 const pane=box(parent);
 pane.append(node('h3',f.path));
 try{
   const {text}=await inspectGit('blob',{id:f.id});
   if(pane.isConnected===false)return;
   const area=node('textarea','');
   area.readOnly=true;
   area.value=text;
   area.setAttribute('aria-label',f.path);
   pane.append(area,node('p','Select lines or a function to save just that text. Downloads are separate files.'));
   const partial=button('Save selection',()=>{
     const part=area.value.slice(area.selectionStart,area.selectionEnd);
     if(part)saveText(f.path,part);
   });
   const update=()=>{partial.disabled=area.selectionStart===area.selectionEnd};
   area.onselect=area.onkeyup=area.onmouseup=area.onselectionchange=update;
   if(query){
     const n=area.value.toLowerCase().indexOf(query.toLowerCase());
     if(n>=0){area.focus();area.setSelectionRange(n,n+query.length)}
   }
   update();
   box(pane,'row').append(partial,button('Save file',()=>saveText(f.path,text),'primary'));
 }catch(err){report(pane,err)}
}
function filePicker(parent,files,query='',previous=''){
 const split=box(parent,'split');
 const side=box(split), detail=box(split);
 const filter=field(side,'Filter paths');
 let selected=files.find(f=>f.path===previous);
 if(parent.dataset.machine)filter.value=machine.filter||'';
 const count=node('p','');
 side.append(count);
 const paths=box(side,'toolList');
 function display(){
   const needle=filter.value.trim().toLowerCase();
   if(parent.dataset.machine)machine.filter=filter.value;
   const filtered=files.filter(f=>f.path.toLowerCase().includes(needle));
   count.textContent=filtered.length===0?(files.length?'No matching paths':'No files found'):
     filtered.length+(filtered.length===1?' file':' files');
   paths.replaceChildren();
   let offset=0;
   function more(){
     for(const f of filtered.slice(offset,offset+100)){
       const b=button(f.path,()=>{
         for(const other of paths.children)other.setAttribute('aria-pressed',other===b);
         selected=f;
         if(parent.dataset.machine)machine.file=f.path;
         return showBlob(detail,f,query);
       });
       b.title=f.path;
       b.setAttribute('aria-pressed',f===selected);
       if(f.source)b.append(node('code',' · '+f.source+' · '+f.sha.slice(0,7)));
       paths.append(b);
     }
     offset+=100;
     if(offset<filtered.length){
       const next=button('Show more',()=>{next.remove();more()});
       paths.append(next);
     }
   }
   more();
 }
 filter.oninput=display;
 display();
 if(selected)showBlob(detail,selected,query);
 else if(previous)detail.append(node('p',previous+' is absent at this revision.'));
 else if(files.length)detail.append(node('p','Pick a file to read or recover it.'));
}
let machine={entries:[],file:'',ticket:0};
async function browseStep(i){
 const entry=machine.entries[i];
 if(!entry||app.dataset.tool!=='machine')return;
 const ticket=++machine.ticket;
 syncDeck(i,machine.entries.length);
 const result=machine.result;
 result.replaceChildren(node('code',entry.sha.slice(0,7)),node('h3',entry.subject));
 const body=box(result);
 body.textContent='Reading files…';
 body.dataset.machine='yes';
 try{
   const {files}=await inspectGit('tree',{sha:entry.sha});
   if(ticket===machine.ticket && body.isConnected){
     body.replaceChildren();
     filePicker(body,files,'',machine.file);
   }
 }catch(err){report(body,err)}
}
async function timeMachine(parent){
 parent.append(node('p','Drag through commits with the orange slider. Choose a file to follow its path across revisions.'));
 const {commits}=await inspectGit('history');
 if(!parent.isConnected)return;
 machine={entries:commits,file:'',ticket:0,result:box(parent)};
 if(!commits.length){parent.append(node('p','Make your first commit to begin.'));return}
 await browseStep(0);
}
async function showStory(parent,sha){
 parent.replaceChildren();
 const target=box(parent);
 try{
   const data=await inspectGit('story',{sha});
   target.append(node('code',sha.slice(0,7)),node('h3',data.title),node('p',data.text));
   const changed=node('details','');
   changed.append(node('summary',data.files.length+' changed paths'),
     node('pre',data.files.map(f=>f.status+'  '+f.path).join('\n')));
   target.append(changed);
   const browse=button('Browse this revision',async()=>{
     browse.disabled=true;
     try{
       const {files}=await inspectGit('tree',{sha});
       browse.remove();
       filePicker(target,files);
     }finally{browse.disabled=false}
   });
   target.append(browse);
 }catch(err){report(target,err)}
}
function graphLayout(commits){
 const lanes=[], positions=[];
 for(const c of commits){
   let lane=lanes.indexOf(c.sha);
   if(lane<0){lane=lanes.indexOf(null);if(lane<0)lane=lanes.length}
   lanes[lane]=null;
   for(const [j,p] of c.parents.entries()){
     if(lanes.includes(p))continue;
     let next=j===0?lane:lanes.indexOf(null);
     if(next<0)next=lanes.length;
     lanes[next]=p;
   }
   positions.push(lane);
 }
 return positions;
}
async function graphView(parent){
 const {commits}=await inspectGit('graph');
 if(!commits.length){parent.append(node('p','No commits to display.'));return}
 parent.append(node('p','Local and remote branch tips · up to 100 commits. Choose a commit for its story.'));
 const split=box(parent,'split'), chart=box(split,'commitGraph'), info=box(split);
 const lanes=graphLayout(commits), width=30+Math.max(0,...lanes)*15;
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
 svg.setAttribute('width',width);svg.setAttribute('height',52*commits.length);
 svg.setAttribute('aria-hidden','true');
 const x=i=>14+lanes[i]*15, y=i=>26+i*52;
 const color=i=>['#dc4923','#197e6a','#474b95','#af7413'][lanes[i]%4];
 function shape(tag,attrs){
   const s=document.createElementNS(svg.namespaceURI,tag);
   for(const [k,v] of Object.entries(attrs))s.setAttribute(k,v);
   svg.append(s);
 }
 for(const [i,c] of commits.entries()){
   for(const p of c.parents){
     const j=commits.findIndex(e=>e.sha===p);
     if(j<0)continue;
     const bend=lanes[j]===lanes[i]?y(i)+20:y(j)-24;
     shape('path',{d:'M'+x(i)+' '+y(i)+' C'+x(i)+' '+bend+' '+x(j)+' '+bend+' '+x(j)+' '+y(j),stroke:color(j),fill:'none','stroke-width':2});
   }
 }
 commits.forEach((c,i)=>{
   shape('circle',{cx:x(i),cy:y(i),r:c.parents.length>1?6:4,fill:'#fffefa',stroke:color(i),'stroke-width':3});
   const b=button(c.subject||'(untitled)',()=>{
     for(const other of chart.querySelectorAll('button'))other.setAttribute('aria-pressed',b===other);
     return showStory(info,c.sha);
   });
   b.style.paddingLeft=width+'px';
   b.title=c.refs+' '+c.subject;
   b.append(node('code',c.sha.slice(0,7)+'  '+c.refs));
   chart.append(b);
 });
 chart.append(svg);
 chart.querySelector('button')?.click();
}
async function conflictView(parent){
 const {conflicts,rebase}=await inspectGit('conflicts');
 if(!conflicts.length)parent.append(node('p','No unmerged files in the index.'));
 if(rebase)parent.append(node('p','During rebase, stage 2 is the upstream state and stage 3 is the commit being replayed.','warn'));
 for(const item of conflicts){
   const details=node('details','');
   details.append(node('summary',item.path),node('p',item.hint));
   parent.append(details);
   details.ontoggle=async()=>{
     if(!details.open||details.dataset.loaded)return;
     details.dataset.loaded='yes';
     const sides=box(details,'versions');
     for(const [key,title] of [['2','Ours · stage 2'],['3','Theirs · stage 3'],['1','Common base']]){
       const side=box(key==='1'?details:sides);
       side.append(node('h3',title));
       if(!item.stages[key]){side.append(node('p','Absent'));continue}
       try{
         const {text}=await inspectGit('blob',{id:item.stages[key]});
         side.append(node('pre',text),button('Save copy',()=>saveText(item.path+'.'+key,text)));
       }catch(err){report(side,err)}
     }
   };
 }
}
function searchView(parent){
 parent.append(node('p','Search recent deleted versions, reflog, snapshots and stashes by literal text. Deep search adds unreachable objects and may take longer.'));
 const row=box(parent,'row'), input=field(row,'Text to recover');
 const check=node('input','');check.type='checkbox';
 const label=node('label',' Deep search');label.prepend(check);row.append(label);
 const result=box(parent,'result');
 const go=button('Search',async()=>{
   go.disabled=true;
   const query=input.value;
   input.readOnly=check.disabled=true;
   result.textContent='Searching local Git objects…';
   try{
     const {hits,limited}=await inspectGit('search',{query,deep:check.checked});
     result.replaceChildren();
     if(limited)result.append(node('p','Showing the first 80 matches.'));
     filePicker(result,hits,query);
   }catch(err){report(result,err)}finally{go.disabled=input.readOnly=check.disabled=false}
 },'primary');
 row.append(go);
 input.oninput=check.onchange=()=>result.replaceChildren();
 input.onkeydown=e=>{if(e.key==='Enter')go.click()};
}
function simulator(parent){
 parent.append(node('p','Preview only. Try reset, switch, merge, rebase, cherry-pick or clean -fd.'));
 const row=box(parent,'row'), input=field(row,'git reset --hard HEAD~1');
 input.value='git reset --hard HEAD~1';
 const result=box(parent,'result');
 const go=button('Simulate',async()=>{
   go.disabled=true;
   const command=input.value;
   input.readOnly=true;
   result.textContent='Calculating…';
   try{
     const data=await inspectGit('simulate',{command});
     result.replaceChildren(node('h3',command),node('p',data.summary));
     for(const note of data.notes)result.append(node('p',note,'warn'));
     result.append(node('pre',data.files||'No file changes listed.'));
   }catch(err){report(result,err)}finally{go.disabled=false;input.readOnly=false}
 },'primary');
 row.append(go);
 input.onkeydown=e=>{if(e.key==='Enter')go.click()};
 input.oninput=()=>result.replaceChildren();
 parent.append(node('h3','Airbag'),node('p','For a checkpoint before execution, use the guard command in your terminal. For example, to switch to an existing branch named feature:'),
   node('pre','git rewind guard switch feature'),node('p','Only guard commands are covered. Staged edits must be committed or stashed. Ignored files and submodule contents are excluded.'));
}
async function projectsView(parent){
 const {rows}=await inspectGit('projects');
 parent.append(node('p','Trusted projects · refreshed every 15 seconds'));
 for(const row of rows){
   const b=button(row.path,()=>{
     if(app.ownerDocument!==document)app.ownerDocument.defaultView.close();
     const url=new URL(location.href);
     url.searchParams.set('project',row.index);
     location.assign(url.toString());
   },'block');
   b.disabled=!!row.error;
   b.append(node('div',row.error||[row.branch,row.head?.slice(0,7),row.busy||(row.dirty?'Local edits':'Clean'),row.points+' snapshots'].filter(Boolean).join(' · '),'subtle'));
   parent.append(b);
 }
 if(rows.length===1)parent.append(node('p','Add folders through the tray picker or launch git rewind ui --repo ../other-project'));
}
const tools=[
 ['home','Timeline',null],
 ['machine','Time Machine',timeMachine],
 ['graph','Branch graph',graphView],
 ['story','Commit story',parent=>state.head?showStory(parent,state.head):parent.append(node('p','Make your first commit.'))],
 ['simulate','Simulate & Airbag',simulator],
 ['panic','Panic button',async parent=>{
   const data=await inspectGit('panic');
   parent.append(node('h3',data.latest));
   for(const text of data.advice)parent.append(node('p',text,'statusline'));
   box(parent,'row').append(button('Conflicts',()=>openTool('conflicts')),button('Lost code',()=>openTool('search')),button('Timeline',()=>openTool('home')));
 }],
 ['conflicts','Conflicts',conflictView],
 ['search','Lost code',searchView],
 ['health','Repository health',async parent=>{
   const data=await inspectGit('health');
   for(const [title,rows] of Object.entries(data))parent.append(node('h3',title),node('pre',rows.join('\n')||'None found'));
 }],
 ['projects','Projects',projectsView]
];
function toggleTools(show){
 toolMenu.hidden=!show;
 $('#tools').setAttribute('aria-expanded',show);
}
async function openTool(id){
 if(!state||writing)return;
 const [,title,draw]=tools.find(t=>t[0]===id);
 toggleTools(false);
 ++revision;
 syncDeck(0,0);
 studio.replaceChildren();
 studio.hidden=!draw;
 for(const b of toolMenu.children)b.setAttribute('aria-pressed',b.dataset.key===id);
 if(!draw){delete app.dataset.tool;render();load();return}
 app.dataset.tool=id;
 const heading=box(studio,'row');
 heading.append(node('h2',title),button('← Timeline',()=>openTool('home'),'push'));
 const body=box(studio);
 const loading=node('p','Reading repository…','subtle');
 body.append(loading);
 try{await draw(body)}catch(err){report(body,err)}finally{loading.remove()}
}
tools.forEach(([id,title],i)=>{
 const b=button(title,()=>openTool(id));
 b.prepend(node('b',String(i+1).padStart(2,'0')));
 b.dataset.key=id;
 toolMenu.append(b);
});
$('#tools').onclick=()=>toggleTools(toolMenu.hidden);
setInterval(()=>{
 if(app.dataset.tool==='projects'&&!app.ownerDocument.hidden){
   const body=studio.lastElementChild;
   const next=node('div','');
   projectsView(next).then(()=>body.replaceWith(next)).catch(e=>report(body,e));
 }
},15000);
