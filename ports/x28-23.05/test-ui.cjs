const fs=require('fs'), assert=require('assert/strict');
let response={ok:true};
const calls=[];
function E(tag,attrs={},children=[]){return {tag,attrs,children,value:attrs.value??'',events:{},setAttribute(k,v){this.attrs[k]=v},addEventListener(k,f){this.events[k]=f},appendChild(n){this.children=[].concat(this.children,n)}}}
const code=fs.readFileSync(__dirname+'/source/luci-app-dvram-cleaner/htdocs/luci-static/resources/view/dvram-cleaner.js','utf8');
const view=new Function('view','rpc','ui','dom','E','window','document',code)({extend:x=>x},{declare:spec=>async()=>{calls.push(spec.method);return response;}},{},{content:(el,children)=>el.children=children},E,{}, {hidden:false});
function flatten(n){return n==null?[]:Array.isArray(n)?n.flatMap(flatten):typeof n==='object'?[n,...flatten(n.children)]:[n]}
const text=n=>flatten(n).filter(x=>typeof x==='string').join(' ');
const context={...view,dashboardState:{ok:true,memory:{MemTotal:1000,MemAvailable:500,Cached:100,Shmem:0,Dirty:0,SReclaimable:20},memoryPSI:0.1,ioPSI:0},dashboardAllowed:true,dashboardAction:(label,description,invoke)=>({...E('button',{},label),invoke})};
assert(text(context.dashboardCachePanel()).includes('Memory pressure detected.'));
assert(!text(context.dashboardCachePanel()).includes('Low available RAM.'));
context.dashboardState.memoryPSI=null;
assert(text(context.dashboardCachePanel()).includes('10s PSI'));
context.dashboardState.ioPSI=null;
assert(text(context.dashboardCachePanel()).includes('PSI unavailable. Using RAM and swap counters.'));
context.dashboardState.memory.MemAvailable=50;
assert(text(context.dashboardCachePanel()).includes('Low available RAM.'));
async function form(){const panel=context.dashboardZramSettings({size:'128',algorithm:'lz4',priority:'100'},{algorithms:'lzo [lz4]'});panel.open=true;await panel.events.toggle();return panel}
function field(panel,name){return flatten(panel).find(n=>n.attrs?.['aria-label']===name)}
(async()=>{
 let panel=await form();const size=field(panel,'Capacity (MiB)');size.value='129';size.events.input();assert(context.dashboardDraft.dirty);
 panel=await form();assert.equal(field(panel,'Capacity (MiB)').value,'129');
 assert(text(panel).includes('Unsaved changes retained'));
 context.dashboardSelected=3;context.dashboardPaintPanel=()=>{};context.dashboardUpdate=()=>{};context.dashboardSelect(1);assert(context.dashboardDraft.dirty);
 panel=await form();assert.equal(field(panel,'Capacity (MiB)').value,'129');
 const save=flatten(panel).find(n=>n.invoke);response={ok:false};await save.invoke();assert(context.dashboardDraft.dirty);
 response={ok:true};await save.invoke();assert.equal(context.dashboardDraft,null);
 console.log('PASS: Cache messages, draft restoration after repaint/tab, failed-save retention, successful-save reset');
 const root={isConnected:true,querySelectorAll:()=>[],setAttribute(){},removeAttribute(){}};
 const runtime={...view,dashboardRoot:root,dashboardAllowed:true,dashboardPaint(){},dashboardPaintPanel(){},dashboardState:{ok:true,memory:{MemTotal:1000,MemAvailable:500}},dashboardSelected:0};
 response={ok:true,memory:{MemTotal:1000,MemAvailable:500}};calls.length=0;
 await runtime.dashboardUpdate();assert.deepEqual(calls,['status_overview']);
 calls.length=0;response={...response,counters:{oom_kill:0}};
 await runtime.dashboardSelect(1);assert.deepEqual(calls,['status_summary']);
 runtime.dashboardState.zram={boot:false};runtime.dashboardZramOpen=true;
 for(const code of ['settings_saved','zram_enable','zram_disable']){
  calls.length=0;await runtime.dashboardUpdate(async()=>({ok:true,code}));assert.deepEqual(calls,[]);
 }
 assert.equal(runtime.dashboardState.zram.boot,false);
 calls.length=0;await runtime.dashboardUpdate(async()=>({ok:false,code:'zram_start_incomplete'}));assert.deepEqual(calls,['status_devices']);
 runtime.dashboardNext={};runtime.dashboardSelected=2;runtime.dashboardZramOpen=false;calls.length=0;
 await runtime.dashboardUpdate(null,'refresh');await runtime.dashboardUpdate(null,'refresh');
 await runtime.dashboardUpdate(null,'check');await runtime.dashboardUpdate(null,'traffic');await runtime.dashboardUpdate(null,'traffic');
 assert.deepEqual(calls,['status_overview','check','traffic']);
 await runtime.dashboardSelect(0);await runtime.dashboardUpdate(null,'refresh');
 await runtime.dashboardSelect(2);await runtime.dashboardUpdate(null,'check');
 assert.deepEqual(calls,['status_overview','check','traffic']);
 runtime.dashboardNext={};response={ok:false};await runtime.dashboardUpdate(null,'refresh');
 response={ok:true,memory:{MemTotal:1000,MemAvailable:500},counters:{},memoryPSI:null};
 await runtime.dashboardUpdate(null,'check');await runtime.dashboardUpdate(null,'refresh');
 assert.deepEqual(calls.slice(3),['status_overview','check']);
 console.log('PASS: shared read window, fast retry after failure, check supersedes summary');
 runtime.dashboardNext={};runtime.dashboardCounters={oom_kill:0,pswpout:1};
 response={...response,counters:{oom_kill:0,pswpout:2},memoryPSI:null,ioPSI:null,wan:200,lan:400};
 await runtime.dashboardUpdate(null,'traffic');
 assert.equal(runtime.dashboardSignal,'pswpout');
 assert.equal(runtime.dashboardNet.lan,400);
 assert(text(runtime.dashboardCachePanel()).includes('Swap activity'));
 assert(text(runtime.dashboardCachePanel()).includes('baseline'));
 runtime.dashboardNext={};runtime.dashboardNet.time-=4000;
 response={...response,wan:1048776,lan:1};
 await runtime.dashboardUpdate(null,'traffic');
 assert(text(runtime.dashboardCachePanel()).includes('WAN 1.0 MiB'));
 assert(text(runtime.dashboardCachePanel()).includes('LAN baseline'));
 runtime.dashboardNext={};runtime.dashboardCounters={pgscan_direct:10,allocstall_movable:2};
 response={ok:true,memory:{MemTotal:1000,MemAvailable:500},counters:{pgscan_direct:15,allocstall_movable:2},memoryPSI:null};
 await runtime.dashboardUpdate(null,'check');assert.equal(runtime.dashboardSignal,'pgscan_direct');
 assert(text(runtime.dashboardCachePanel()).includes('direct reclaim'));
 runtime.dashboardNext={};response={...response,counters:{pgscan_direct:0,allocstall_movable:0}};
 await runtime.dashboardUpdate(null,'check');assert.equal(runtime.dashboardSignal,undefined);
 console.log('PASS: lightweight overview, lazy Memory counters, no redundant reads after confirmed settings/boot writes, partial failures still refresh');
})().catch(e=>{console.error(e);process.exitCode=1});
