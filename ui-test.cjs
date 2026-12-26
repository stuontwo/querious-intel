/* Dependency-free DOM smoke test; browser rendering is not tested here. */
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'../public/index.html'),'utf8'),script=html.split('<script>')[1].split('</script>')[0];
class El{
 constructor(){this.children=[];this.attrs={};this.value='';this.checked=false;this.dataset={};this.className='';this.textContent='';this.innerHTML='';}
 setAttribute(k,v){this.attrs[k]=v;}
 appendChild(el){this.children.push(el);return el;}
 append(el){this.children.push(el);}
 replaceChildren(){this.children=[];}
 addEventListener(){}
}
const els={};
const document={getElementById(id){return els[id]??=new El()},createElement:()=>new El(),createElementNS:()=>new El(),addEventListener(){}};
const context=vm.createContext({document,console,structuredClone,Date,Math,Number,Array,Object,Map,Set,AbortSignal,fetch:()=>new Promise(()=>{}),setInterval:()=>0,setTimeout:()=>0});
vm.runInContext(script,context);
assert.equal(els.map.children.filter(g=>g.attrs.class==='node').length,95);
assert.equal((els.table.innerHTML.match(/<tr>/g)||[]).length,95);
vm.runInContext(`
const now=Date.now()/1000;
const fixture={version:2,generated:now,traffic:{hours:{jumps:24,kills:24},latest:{jumps:now,kills:now},last_complete:{end:now,start:now-86400,systems:Object.fromEntries(systems.map(d=>[d.id,{jumps:50,npc:1100,ships:1,pods:0}]))}},month:{start:now-30*86400,end:now,count:1,systems:Object.fromEntries(systems.map(d=>[d.id,{month:0,paladin:0,marauder:0,npcOnly:0,pressure:0,isk:0,unknownValue:0,examples:[]}]))},errors:{}};
Object.assign(fixture.month.systems[byName['RF-CN3'].id],{month:1,paladin:1,pressure:5,isk:1e9,examples:[{id:12345,time:now-1000,name:'Paladin',isk:1e9,npc:false}]});
applyLive(fixture);
`,context);
assert.match(els.state.textContent,/COMBINED/);
assert.match(els.detail.innerHTML,/30d Paladins: 1/);
assert.match(els.detail.innerHTML,/12345/);
vm.runInContext("choose('VT-G2P')",context);
assert.match(els.detail.innerHTML,/<h2>VT-G2P<\/h2>/);
els.search.value='RF-CN3';vm.runInContext('table()',context);
assert.equal((els.table.innerHTML.match(/<tr>/g)||[]).length,1);
vm.runInContext('fixture.traffic.last_complete.end=now-86400;applyLive(fixture)',context);
assert.match(els.state.textContent,/HISTORICAL/);
console.log('UI logic smoke test: 95 map nodes, rows, combined risk, focus, search, loss details and stale fallback passed.');
