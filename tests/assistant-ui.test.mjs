import test from 'node:test';
import assert from 'node:assert/strict';
import {fitAssistantWindow} from '../front-end-template-1-master/src/utils/assistantWindow.mjs';

test('floating assistant stays reachable after drag and viewport shrink', () => {
 const desktop=fitAssistantWindow({width:1440,height:900});
 assert.deepEqual(desktop,{width:960,height:760,left:240,top:70});
 const moved=fitAssistantWindow({width:1440,height:900},{left:9999,top:-999});
 assert.equal(moved.left,456); assert.equal(moved.top,24);
 const mobile=fitAssistantWindow({width:390,height:844},moved);
 assert.equal(mobile.left,8); assert.equal(mobile.width,374);
 assert.ok(mobile.top>=8 && mobile.top+mobile.height<=836);
});
import {buildChartContext, demoEvidence, analysisTitle, analysisScope, activeAnalysisContext} from '../front-end-template-1-master/src/utils/assistantPresentation.mjs';

test('chart entry freezes successful response scope and versions',()=>{
 const overview={analysisContext:{versionId:8,filters:{ageBand:['60岁以上']},filterText:'60岁以上'}};
 const tracking={previousVersion:{id:7},currentVersion:{id:8}};
 const first=buildChartContext(overview,tracking,{topic:'disease',targetDisease:'感冒',changes:true});
 overview.analysisContext.filters.ageBand[0]='0-9岁';
 const second=buildChartContext(overview,tracking,{topic:'disease',targetDisease:'感冒',changes:true});
 assert.deepEqual(first.filters.ageBand,['60岁以上']);
 assert.deepEqual(second.filters.ageBand,['0-9岁']);
 assert.equal(first.fromVersionId,7); assert.equal(first.toVersionId,8);
 assert.equal(analysisTitle(first),'解释感冒病例构成比');
 assert.match(analysisScope(first),/V7 → V8/);
});
test('single baseline remains explicit',()=>{
 const context=buildChartContext({analysisContext:{versionId:1,filters:{}}},{currentVersion:{id:1}},{topic:'disease',changes:true});
 assert.equal(context.fromVersionId,context.toVersionId);
});
test('demo card selects clicked batch, aggregates rest and keeps links in sandbox',()=>{
 const data={context:{targetDisease:'感冒',filters:{gender:['女']},fromVersion:{id:100},toVersion:{id:104}},summary:{},narrative:'演示变化',batches:Array.from({length:5},(_,i)=>({operationKey:`batch${i}`,opType:'crawl',numNet:i,denNet:i*2,shareImpactPp:i}))};
 const evidence=demoEvidence(data,{operationKey:'batch0'});
 assert.equal(evidence.result.card.batches[0].operationKey,'batch0');
 assert.equal(evidence.result.card.others.count,2);
 assert.equal(evidence.result.card.others.numNet,3);
 assert.equal(data.batches[0].operationKey,'batch0');
 for(const action of evidence.actions){ assert.equal(action.query.sandbox,'1');assert.equal(action.query.from,100);assert.equal(action.query.to,104);assert.deepEqual(JSON.parse(action.query.analysisFilters),{gender:['女']}); }
 assert.match(analysisScope(evidence.context),/演示数据/);
});


test('graph requests queue in one conversation and keep separate frozen scopes',async()=>{
 const {readFile}=await import('node:fs/promises');
 const {runInNewContext}=await import('node:vm');
 let source=await readFile(new URL('../front-end-template-1-master/src/api/assistant.js',import.meta.url),'utf8');
 source=source.replace(/^import .*;\r?$/gm,'').replace(/export /g,'');
 const handlers={}, sent=[]; let creates=0; let counter=0;
 const wire={on:(name,callback)=>handlers[name]=callback,emit:(name,data)=>sent.push(data)};
 const chat={id:'graph-chat',context:{},messages:[]};
 const sandbox={Vue:{observable:value=>value,set:(obj,key,value)=>obj[key]=value},io:()=>wire,
 http:{get:async path=>({data:path==='/assistant/conversations'?[]:structuredClone(chat)}),post:async()=>{creates++;return {data:structuredClone(chat)}}},
 localStorage:{getItem:()=>null,setItem:()=>{}},window:{location:{hostname:'localhost'},crypto:{randomUUID:()=>`request-${++counter}`}},setInterval:()=>{},setTimeout:()=>{}};
 runInNewContext(source+';globalThis.api={assistantState,startChartAnalysis};',sandbox);
 const context={source:'live',topic:'disease',versionId:1,filters:{}};
 await sandbox.api.startChartAnalysis(context,'解释全部');
 handlers.connect();
 await Promise.resolve();
 const age={...context,filters:{ageMin:60}};
 await sandbox.api.startChartAnalysis(age,'解释年龄筛选');
 age.filters.ageMin=10;
 assert.equal(creates,1);assert.equal(sent.length,1);
 const first=sent[0];
 handlers.response({type:'response',conversationId:'graph-chat',requestId:first.requestId,content:'全部345条',context,evidence:[{context,result:{total:345}}]});
 assert.equal(sent.length,2);
 assert.equal(sent[0].conversationId,sent[1].conversationId);
 assert.notEqual(sent[0].requestId,sent[1].requestId);
 assert.equal(sent[1].entryContext.filters.ageMin,60);
 assert.deepEqual(JSON.parse(JSON.stringify(first.entryContext.filters)),{});
 assert.equal(sandbox.api.assistantState.conversations[0].messages.find(m=>m.role==='assistant').evidence[0].result.total,345);
});

test('drawer scope follows pending graph or referenced card instead of later conversation scope',()=>{
 const old={versionId:1,filters:{}}; const current={versionId:1,filters:{ageMin:60}};
 const conversation={context:current,messages:[{role:'assistant',requestId:'old',evidence:[{context:old}]},{role:'user',status:'sending',replyTo:{requestId:'old',evidenceIndex:0}}]};
 assert.equal(activeAnalysisContext(conversation),old);
 conversation.messages.push({role:'user',status:'pending',entryContext:current});
 assert.equal(activeAnalysisContext(conversation),current);
 assert.equal(activeAnalysisContext(null),null);
});

test('conversation groups prioritize pinned and group by local calendar day',async()=>{
 const {conversationGroups}=await import('../front-end-template-1-master/src/utils/conversationPresentation.mjs');
 const rows=[{id:'old',updatedAt:'2026-12-01T10:00:00',pinned:true,pinnedAt:'2026-12-07T09:00:00'},{id:'today',updatedAt:'2026-12-07T10:00:00'},{id:'yesterday',updatedAt:'2026-12-06T10:00:00'},{id:'week',updatedAt:'2026-12-03T10:00:00'}];
 assert.deepEqual(conversationGroups(rows,new Date('2026-12-07T20:00:00')).map(g=>g.label),['置顶','今天','昨天','7天内']);
 assert.equal(rows[0].id,'old');
});

test('chart selection supports drag and click without selecting empty space',async()=>{
 const {pickChart}=await import('../front-end-template-1-master/src/utils/chartSelection.mjs');
 const targets=[{topic:'age',rect:{left:10,top:10,width:100,height:100}}];
 assert.equal(pickChart({left:20,top:20,width:60,height:60},targets).topic,'age');
 assert.equal(pickChart({left:20,top:20,width:0,height:0},targets).topic,'age');
 assert.equal(pickChart({left:500,top:500,width:50,height:50},targets),null);
});
