"""助手 MySQL 测试只在独立临时数据库执行。"""
import os
import unittest
from uuid import uuid4
from unittest.mock import patch

from medical_app import create_app
from medical_app.assistant.analysis import AnalysisService
from medical_app.assistant.conversations import ConversationRepository, browser_owner, ensure_schema
from medical_app.assistant.contracts import AnalysisError
from medical_app.data.schema import ensure_data_management_tables
from medical_app.collection.settings import install
from utils.db_config import get_db_connection, get_db_config


@unittest.skipUnless(os.getenv('COLLECTION_DB_TEST') == '1', '需要启用隔离 MySQL 集成测试')
class AssistantIntegration(unittest.TestCase):
    def setUp(self):
        original = get_db_config()['database']
        self.database = 'test_assistant_' + uuid4().hex
        self.admin = get_db_connection()
        self.addCleanup(self.admin.close)
        with self.admin.cursor() as cur:
            cur.execute(f'CREATE DATABASE `{self.database}` CHARACTER SET utf8mb4')
            cur.execute(f'CREATE TABLE `{self.database}`.cases LIKE `{original}`.cases')
            cur.execute(f'''INSERT INTO `{self.database}`.cases(type,gender,age,time,content,is_mock)
                VALUES ('感冒','女','30','01.01','样例甲',0),('感冒','男','60','01.02','样例乙',0)''')
        self.admin.commit()
        self.addCleanup(self.drop_database)
        environment = patch.dict(os.environ, DB_NAME=self.database)
        environment.start()
        self.addCleanup(environment.stop)
        from medical_app.migrations import run_migrations
        run_migrations()
        ensure_data_management_tables(['感冒'])
        install()
        ensure_schema()
        self.client = create_app(initialize=False).test_client()
        self.repository = ConversationRepository()

    def drop_database(self):
        with self.admin.cursor() as cur:
            cur.execute(f'DROP DATABASE `{self.database}`')
        self.admin.commit()

    def test_browser_ownership_reconnect_and_context_persistence(self):
        self.client.get('/assistant/conversations')
        token = self.client.get_cookie('medical_assistant_browser').value
        owner = browser_owner(token)
        conversation = self.client.post('/assistant/conversations', json={}).json['data']
        cid = conversation['id']
        other_browser = create_app(initialize=False).test_client()
        self.assertEqual(other_browser.get('/assistant/conversations/' + cid).status_code, 404)
        other = self.repository.create(owner)
        context, cached = self.repository.begin(owner, cid, 'request-1', '只看女性')
        self.assertIsNone(cached)
        result = {'type': 'response', 'content': '女性统计', 'evidence': [], 'context': {'filters': {'gender': ['女']}}}
        self.repository.complete(owner, cid, 'request-1', result['context'], result)
        restored = ConversationRepository().get(owner, cid)
        self.assertEqual(restored['context']['filters'], {'gender': ['女']})
        self.assertEqual(len(restored['messages']), 2)
        self.assertEqual(self.repository.get(owner, other['id'])['context'], {})
        _, cached = self.repository.begin(owner, cid, 'request-1', '只看女性')
        self.assertEqual(cached['content'], '女性统计')
        with self.assertRaises(AnalysisError):
            self.repository.begin(owner, cid, 'request-1', '另一个问题')
        self.repository.begin(owner, cid, 'request-2', '继续')
        with self.assertRaises(AnalysisError):
            self.repository.begin(owner, cid, 'request-3', '并发提问')
        self.repository.fail(cid, 'request-2')
        self.assertEqual(self.repository.get(owner, cid)['context'], result['context'])
        self.client.delete('/assistant/conversations/' + cid)
        with self.assertRaises(AnalysisError):
            self.repository.get(owner, cid)

    def test_snapshot_dashboard_and_all_routes(self):
        analysis = AnalysisService()
        overview, tracking, rows = analysis.dashboard({})
        self.assertEqual(overview['total'], 2)
        self.assertEqual(tracking['currentVersion']['id'], overview['analysisContext']['versionId'])
        self.assertEqual(len(rows), 2)
        data = self.client.post('/assistant/statistics', json={'topic':'disease','targetDisease':'感冒'}).json['data']
        self.assertEqual(data['result']['items'][0]['sharePct'], 100)
        self.assertNotIn('content', str(data['result']))
        for path in ('/assistant/options','/assistant/versions','/getHomeData'):
            self.assertEqual(self.client.get(path).status_code, 200)
        changes = self.client.post('/assistant/change-analyses', json={'fromVersionId':1,'toVersionId':1,'targetDisease':'感冒'})
        self.assertEqual(changes.status_code, 200)
        self.assertFalse(changes.json['data']['result']['hasComparison'])
        self.assertEqual(self.client.post('/assistant/change-analyses', json={
            'fromVersionId':1,'toVersionId':1,'operationKey':'not-in-range'}).status_code, 422)
        self.assertEqual(self.client.post('/assistant/statistics', json={'versionId':999}).status_code, 404)
        self.assertEqual(self.client.post('/assistant/group-comparisons', json={
            'groups':[{'filters':'invalid'},{}]}).status_code, 422)

    def test_old_chat_import_and_expired_request_recovery(self):
        self.client.get('/assistant/conversations')
        owner = browser_owner(self.client.get_cookie('medical_assistant_browser').value)
        imported = self.client.post('/assistant/conversations', json={'title':'旧会话', 'history':[
            {'role':'user','content':'旧问题'}, {'role':'assistant','content':'旧回复'}]})
        self.assertEqual(imported.status_code, 200)
        cid = imported.json['data']['id']
        self.assertEqual([m['content'] for m in imported.json['data']['messages']], ['旧问题','旧回复'])
        self.repository.begin(owner, cid, 'stale-request', '等待回答')
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute("UPDATE assistant_turns SET updated_at=NOW()-INTERVAL 6 MINUTE WHERE conversation_id=%s", (cid,))
            conn.commit()
        self.assertEqual(self.repository.get(owner,cid)['messages'][-1]['status'], 'failed')
        self.repository.begin(owner, cid, 'stale-request', '等待回答')
        self.repository.fail(cid, 'stale-request')

    def test_reference_ownership_and_entry_context_replay(self):
        owner = browser_owner('a'*40)
        conversation = self.repository.create(owner)
        cid = conversation['id']
        entry = {'source':'live','versionId':1,'topic':'disease','filters':{'gender':['女']}}
        self.repository.begin(owner,cid,'entry','解释图表',entry_context=entry)
        response = {'content':'女性统计','context':entry,'evidence':[{'context':entry,'result':{'topic':'disease','total':1}}]}
        self.repository.complete(owner,cid,'entry',entry,response)
        ref = {'requestId':'entry','evidenceIndex':0}
        self.assertEqual(self.repository.reference(owner,cid,ref)['result']['total'],1)
        with self.assertRaises(AnalysisError): self.repository.reference(browser_owner('b'*40),cid,ref)
        with self.assertRaises(AnalysisError): self.repository.reference(owner,cid,{**ref,'evidenceIndex':-1})
        self.assertEqual(self.repository.get(owner,cid)['messages'][0]['entryContext'],entry)
        self.assertEqual(self.repository.begin(owner,cid,'entry','解释图表',entry_context=entry)[1],response)
        reordered = dict(reversed(list(entry.items())))
        self.assertEqual(self.repository.begin(owner,cid,'entry','解释图表',entry_context=reordered)[1],response)
        with self.assertRaises(AnalysisError): self.repository.begin(owner,cid,'entry','解释图表',entry_context={**entry,'filters':{}})
        self.assertEqual(self.client.post('/assistant/contexts',json={**entry,'source':'sandbox'}).status_code,422)
        data = self.client.post('/assistant/contexts',json=entry)
        self.assertEqual(data.status_code,200)
        self.assertEqual(data.json['data']['filters'],entry['filters'])

    def test_management_search_pagination_cancel_and_batch_ownership(self):
        import json
        self.client.get('/assistant/conversations')
        owner=browser_owner(self.client.get_cookie('medical_assistant_browser').value)
        cid=self.repository.create(owner)['id']; foreign=self.repository.create(browser_owner('z'*40))['id']
        old=self.repository.get(owner,cid)['updatedAt']
        result=self.client.patch('/assistant/conversations/'+cid,json={'pinned':True,'favorite':True,'title':'统计核对'})
        self.assertEqual(result.status_code,200)
        self.assertTrue(result.json['data']['pinned']);self.assertTrue(result.json['data']['favorite'])
        self.assertEqual(result.json['data']['updatedAt'],old)
        self.assertEqual(self.client.patch('/assistant/conversations/'+foreign,json={'pinned':True}).status_code,404)
        self.assertEqual(self.client.patch('/assistant/conversations/'+cid,json={'pinned':'yes'}).status_code,422)
        with get_db_connection() as conn,conn.cursor() as cur:
            for i in range(65):
                cur.execute("INSERT INTO assistant_turns(conversation_id,request_id,fingerprint,question,status,response) VALUES(%s,%s,%s,%s,'complete',%s)",(cid,str(i),'a'*64,'问题'+str(i),json.dumps({'type':'response','content':'完整历史唯一关键词' if i==4 else '回答'+str(i)},ensure_ascii=False)))
            conn.commit()
        hits=self.client.get('/assistant/conversations/search?q=完整历史唯一关键词').json['data']
        self.assertEqual(len(hits),1);self.assertEqual(hits[0]['role'],'assistant')
        page=self.client.get('/assistant/conversations/'+cid+'/messages?limit=10').json['data']
        self.assertTrue(page['hasMore']);self.assertEqual(len(page['messages']),20)
        around=self.client.get('/assistant/conversations/'+cid+'/messages?aroundId='+str(hits[0]['turnId'])).json['data']
        self.assertTrue(any(m['content']=='完整历史唯一关键词' for m in around['messages']))
        self.repository.cancel(owner,cid,'early','提前停止')
        self.assertEqual(self.repository.begin(owner,cid,'early','提前停止')[1]['type'],'cancelled')
        self.repository.begin(owner,cid,'stopped','停止问题')
        self.repository.progress(owner,cid,'stopped',{'type':'partial','content':'保留部分回答'})
        self.client.post('/assistant/conversations/'+cid+'/requests/stopped/cancel')
        self.assertFalse(self.repository.active(owner,cid,'stopped'))
        self.repository.progress(owner,cid,'stopped',{'content':'不应覆盖'})
        restored=self.repository.get(owner,cid)
        self.assertEqual(restored['messages'][-1]['content'],'保留部分回答')
        self.assertEqual(restored['messages'][-1]['status'],'cancelled')
        with self.assertRaises(AnalysisError):self.repository.complete(owner,cid,'stopped',{}, {'content':'迟到回答'})
        result=self.client.post('/assistant/conversations/batch-delete',json={'ids':[cid,foreign]}).json['data']
        self.assertEqual([r['success'] for r in result],[True,False])
        with self.assertRaises(AnalysisError):self.repository.progress(owner,cid,'stopped',{'content':'复活'})
