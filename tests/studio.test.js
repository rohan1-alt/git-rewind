// Node 20+. Exercise the dashboard's own handlers with a small DOM test double.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const script = fs.readFileSync(path.join(__dirname,'../src/git_rewind/studio.js'),'utf8');

class Element {
  constructor(tag, text='') {
    this.tag=tag;
    this.value='';
    this.textContent=text;
    this.children=[];
    this.dataset={};
    this.style={};
    this.isConnected=true;
  }
  append(...args) { this.children.push(...args); }
  prepend(...args) { this.children.unshift(...args); }
  replaceChildren(...args) { this.children=args; }
  setAttribute(k,v) { this[k]=v; }
  querySelectorAll(tag) {
    return this.children.filter(c=>c instanceof Element)
      .flatMap(c=>[...(c.tag===tag?[c]:[]), ...c.querySelectorAll(tag)]);
  }
  querySelector(tag){return this.querySelectorAll(tag)[0];}
  click(){return this.onclick();}
  remove(){}
  focus(){}
}

function page(){
  const dom={}, downloads=[], calls=[];
  const app=new Element('main');
  const create=(tag,text)=>new Element(tag,text);
  const fixture={
    history:{commits:[{sha:'new',subject:'Second'},{sha:'old',subject:'First'}]},
    tree:{files:[{path:'demo.js',id:'blob'}]},
    blob:{text:'// header\nfunction test() { return 1; }\n// footer'},
    graph:{commits:[{sha:'new',subject:'Second',parents:['old'],refs:'main'},{sha:'old',subject:'First',parents:[],refs:''}]},
    story:{title:'A change',text:'Tester edited a file',files:[]},
    conflicts:{conflicts:[{path:'demo.js',hint:'Compare',stages:{1:'base',2:'ours',3:'theirs'}}]},
    search:{hits:[]},simulate:{notes:[],summary:'Preview',files:'demo.js'},
    panic:{advice:['Check status'],latest:'Latest action'},health:{Files:[]},
    projects:{rows:[{path:'app',branch:'main',head:'1234',points:1}]}
  };
  const context=vm.createContext({
    app, node:create, $:q=>dom[q]??=new Element(q),document:{createElementNS:(_,tag)=>create(tag)},
    api:async (endpoint,data)=>{calls.push(data);return fixture[data.tool];},
    state:{head:'new'},writing:false,revision:0,syncDeck(){},render(){},load(){},
    setInterval(){},notice(message){throw Error(message);}
  });
  vm.runInContext(script,context);
  context.saveText=(name,text)=>downloads.push({name,text});
  return {context,calls,downloads,studio:dom['#studio']};
}

test('browse and save only a selected function without a write request',async()=>{
  const {context,calls,downloads,studio}=page();
  await context.openTool('machine');
  const select=studio.querySelectorAll('button').find(b=>b.title==='demo.js');
  await select.click();
  const area=studio.querySelector('textarea');
  area.selectionStart=area.value.indexOf('function');
  area.selectionEnd=area.value.lastIndexOf('\n');
  area.onselect();
  await studio.querySelectorAll('button').find(b=>b.textContent==='Save selection').click();
  assert.equal(downloads[0].text,'function test() { return 1; }');
  await context.browseStep(1);
  assert.ok(calls.some(c=>c.tool==='tree'&&c.sha==='old'));
  assert.deepEqual(calls.map(c=>c.tool),['history','tree','blob','tree','blob']);
});

test('draw distinct lanes for divergent commits and reconnect a merge',()=>{
  const {context}=page();
  const rows=[['m',['a','b']],['a',['root']],['b',['root']],['root',[]]];
  const lanes=context.graphLayout(rows.map(([sha,parents])=>({sha,parents})));
  assert.deepEqual([...lanes],[0,0,1,0]);
});

test('tool menu renders the graph and all read-only reports',async()=>{
  const {context,studio,calls}=page();
  for(const tool of ['graph','story','conflicts','projects','health','panic','simulate','search']){
    await context.openTool(tool);
    if(tool==='conflicts'){
      const details=studio.querySelector('details');
      details.open=true;
      await details.ontoggle();
      assert.equal(studio.querySelectorAll('pre').length,3);
    }
    if(tool==='graph')assert.equal(studio.querySelectorAll('circle').length,2);
    if(tool==='simulate'||tool==='search'){
      const label=tool==='simulate'?'Simulate':'Search';
      await studio.querySelectorAll('button').find(b=>b.textContent===label).click();
    }
    assert.ok(calls.some(c=>c.tool===tool),tool);
  }
});

test('time machine keeps the active file filter while scrubbing',async()=>{
  const {context,studio}=page();
  await context.openTool('machine');
  const filter=studio.querySelector('input');
  filter.value='demo';
  filter.oninput();
  await context.browseStep(1);
  assert.equal(studio.querySelector('input').value,'demo');
});

test('editing the proposed command clears the old simulation',async()=>{
  const {context,studio}=page();
  await context.openTool('simulate');
  await studio.querySelectorAll('button').find(b=>b.textContent==='Simulate').click();
  assert.ok(studio.querySelector('pre'));
  const input=studio.querySelector('input');
  input.value='git clean -fd';
  input.oninput();
  assert.equal(studio.querySelectorAll('pre').length,1); // Only the static Airbag example remains.
  assert.equal(input.readOnly,false);
});
