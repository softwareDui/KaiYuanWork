"""设置 COLLECTION_DB_TEST=1 时，以项目现有 cases 表结构创建独立临时测试库。"""
import os
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from medical_app.collection.haodf import HaodfSource, identity
from medical_app.collection.service import run, Unavailable
from medical_app.collection.settings import install, save_settings, read_settings
from medical_app.collection.worker import dispatch_due, schedule_daily
from medical_app.data.schema import ensure_data_management_tables
from utils.db_config import get_db_connection, get_db_config


class PageFixture:
    description = "独立测试库的病例描述"

    def listing(self, disease, page):
        return [('haodf:1234', {'content': self.description, 'time':'2026-11-29'})] if page == 1 else []

    def detail(self, key):
        return self.description

    def close(self):
        pass


class AdapterTests(unittest.TestCase):
    def test_only_case_links_have_stable_identity(self):
        self.assertEqual(identity('/bingcheng/1234.html?q=1'),'haodf:1234')
        self.assertIsNone(identity('https://other.test/bingcheng/1234.html'))
        self.assertIsNone(identity('#'))

    def test_access_verification_is_an_error(self):
        with patch('requests.Session.get') as get:
            get.return_value.content = b'<script src="/jshield/alipay-prod-captcha"></script>'
            with self.assertRaisesRegex(ValueError,'访问验证'):
                HaodfSource().listing('感冒',1)


@unittest.skipUnless(os.getenv('COLLECTION_DB_TEST')=='1','需要启用隔离 MySQL 集成测试')
class CollectionIntegration(unittest.TestCase):
    def setUp(self):
        production = get_db_config()['database']
        name = 'test_collection_' + uuid4().hex
        admin = get_db_connection()
        self.addCleanup(admin.close)
        with admin.cursor() as cur:
            cur.execute(f'CREATE DATABASE `{name}` CHARACTER SET utf8mb4')
            self.addCleanup(self.remove_database,admin,name)
            cur.execute(f'CREATE TABLE `{name}`.cases LIKE `{production.replace(chr(96),chr(96)*2)}`.cases')
        env = patch.dict(os.environ, DB_NAME=name)
        env.start()
        self.addCleanup(env.stop)
        from medical_app.migrations import run_migrations
        run_migrations()
        ensure_data_management_tables(['感冒','肺炎'])
        install()
        self.options = dict(realtime=True, daily=False, minutes=10, selected=['感冒'])
        self.fixture = PageFixture()
        self.collect = lambda code,mode,pages: run(code,mode,pages,lambda:self.fixture)

    @staticmethod
    def remove_database(admin,name):
        with admin.cursor() as cur:
            cur.execute(f'DROP DATABASE `{name}`')

    def test_select_schedule_idempotence_and_manual_mode(self):
        save_settings(self.options)
        with patch('medical_app.collection.worker.run',wraps=self.collect) as collect:
            dispatch_due()
            self.assertEqual(collect.call_args.args,('感冒','realtime',3))
            dispatch_due()
            self.assertEqual(collect.call_count,1)
        save_settings({**self.options,'realtime':False})
        self.assertEqual(self.collect('感冒','manual',1)['delta'],0)
        self.fixture.description = '变更后的正文'
        self.assertEqual(self.collect('感冒','manual',1)['updated'],1)
        self.assertEqual(self.collect('肺炎','manual',1)['delta'],0)
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute('SELECT COUNT(*),MAX(content) FROM cases')
            self.assertEqual(cur.fetchone(),(1,'变更后的正文'))
            cur.execute('SELECT COUNT(*) FROM crawl_memberships')
            self.assertEqual(cur.fetchone()[0],2)
        schedule_daily()
        with patch('medical_app.collection.worker.run') as collect:
            dispatch_due()
            collect.assert_not_called()

    def test_stop_at_page_boundary_and_disable_source(self):
        save_settings(self.options)
        def listing(code,page):
            self.assertEqual(page,1)
            save_settings({**self.options,'realtime':False})
            return [('haodf:1234',{'content':'测试'})]
        with patch.object(self.fixture,'listing',side_effect=listing):
            result = self.collect('感冒','realtime',3)
            self.assertEqual((result['state'],result['delta']),('stopped',1))
        from medical_app import create_app
        client = create_app(initialize=False).test_client()
        self.assertEqual(client.post('/data/sources/感冒/toggle',json={'enabled':False}).status_code,200)
        with self.assertRaises(Unavailable):
            self.collect('感冒','manual',1)
        save_settings({**self.options,'selected':['肺炎'],'daily':True})
        schedule_daily()
        with patch('medical_app.collection.worker.run',wraps=self.collect) as collect:
            dispatch_due()
            self.assertEqual(collect.call_args_list[0].args,('肺炎','daily',10))
            self.assertEqual(collect.call_count,1)

    def test_same_source_lock_and_ambiguous_history(self):
        with patch.object(self.fixture, 'listing', wraps=self.fixture.listing) as listing:
            def concurrent(code,page):
                with self.assertRaises(Unavailable):
                    self.collect(code,'manual',1)
                return PageFixture().listing(code,page)
            listing.side_effect = concurrent
            self.collect('感冒','manual',1)
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute("""INSERT INTO cases(type,detailUrl,content)
                SELECT type,detailUrl,'另一条历史记录' FROM cases""")
            conn.commit()
        self.fixture.description = '出现修订'
        self.collect('感冒','manual',1)
        self.assertEqual(read_settings()['sources'][0]['review'],1)
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM cases WHERE content=%s",(self.fixture.description,))
            self.assertEqual(cur.fetchone()[0],0)
            cur.execute("SELECT review_needed FROM crawl_links")
            self.assertEqual(cur.fetchone()[0],1)

    def test_commit_notifies_open_view_and_failure_keeps_version(self):
        from medical_app import create_app
        app = create_app(initialize=False)
        socket = app.extensions['socketio'].test_client(app, namespace='/cases')
        http = app.test_client()
        try:
            socket.get_received('/cases')
            self.collect('感冒','manual',1)
            version = http.get('/data/collection/version').json['data']
            self.assertGreater(version,0)
            deadline = time.monotonic()+5
            while time.monotonic()<deadline:
                if any(e['name']=='cases-version' and e['args']==[version] for e in socket.get_received('/cases')):
                    break
                time.sleep(0.1)
            else:
                self.fail('提交后未收到新版本')
            self.assertEqual(http.get('/stats/overview').json['data']['total'],1)
            with patch.object(self.fixture,'listing',side_effect=ValueError('来源要求验证')):
                result=self.collect('感冒','manual',1)
                self.assertFalse(result['success'])
            self.assertEqual(http.get('/data/collection/version').json['data'],version)
            self.assertEqual(read_settings()['sources'][0]['failed'],1)
        finally:
            socket.disconnect(namespace='/cases')
