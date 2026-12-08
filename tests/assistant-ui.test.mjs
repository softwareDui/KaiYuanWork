import test from 'node:test';
import assert from 'node:assert/strict';
import {freezeDashboardScope} from '../front-end-template-1-master/src/utils/tcmAssistantScope.mjs';
import {fitAssistantWindow} from '../front-end-template-1-master/src/utils/assistantWindow.mjs';
import {pickChart} from '../front-end-template-1-master/src/utils/chartSelection.mjs';
import {conversationGroups} from '../front-end-template-1-master/src/utils/conversationPresentation.mjs';

test('图表分析冻结成功响应的版本及当时筛选',()=>{
 const response={progress:{versionId:2}};
 const params=new URLSearchParams({sex:'女',filter:'ageSymptom'});
 params.append('value','2');params.append('value','咳嗽');
 const frozen=freezeDashboardScope(response,params);
 response.progress.versionId=3;params.set('sex','男');params.append('value','失眠');
 assert.deepEqual(frozen,{versionId:2,filters:{sex:'女',chart:{kind:'ageSymptom',parts:['2','咳嗽']}}});
});
test('拖动窗口和缩小屏幕后关闭入口仍在屏幕内',()=>{
 const bounds=fitAssistantWindow({width:1440,height:900},{left:9999,top:-100});
 assert.equal(bounds.left,456);assert.equal(bounds.top,24);
 const mobile=fitAssistantWindow({width:390,height:844},bounds);
 assert.equal(mobile.left,8);assert.equal(mobile.width,374);
 assert.ok(mobile.top+mobile.height<=836);
});
test('框选只选择实际相交的图表，空白处不命中',()=>{
 const chart={rect:{left:100,top:100,right:300,bottom:300,width:200,height:200}};
 assert.equal(pickChart({left:120,top:120,width:100,height:100},[chart]),chart);
 assert.equal(pickChart({left:500,top:500,width:100,height:100},[chart]),null);
});
test('置顶会话与日期分组分别保留',()=>{
 const groups=conversationGroups([{id:'pin',pinned:true,updatedAt:'2026-12-01'},{id:'today',updatedAt:'2026-12-08T10:00:00'}],new Date('2026-12-08T12:00:00'));
 assert.equal(groups[0].items[0].id,'pin');
 assert.ok(groups.some(g=>g.items.some(i=>i.id==='today')));
});
