"""助手隔离集成测试：不修改日常课程库，也不访问预测数据。"""
import os
import unittest
from unittest.mock import patch
from uuid import uuid4
from medical_app.common import db
from medical_app.collection import dataset
from medical_app.cases import query
from medical_app import create_app
from medical_app.assistant import tools
from medical_app.assistant.migrations import migrate
from medical_app.assistant.conversations import ConversationRepository
from medical_app.assistant.contracts import AnalysisError
from medical_app.assistant.service import ChatService


@unittest.skipUnless(os.getenv("TCM_DB_TEST") == "1", "需要本机测试账号与完整数据包")
class AssistantIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from dotenv import load_dotenv
        load_dotenv(db.ROOT / ".env")
        cls.name = "medical_tcm_ai_" + uuid4().hex
        cls.environment = patch.dict(os.environ, {"TCM_DB_NAME": cls.name, "TCM_DB_USER": os.environ["DB_USER"], "TCM_DB_PASSWORD": os.environ["DB_PASSWORD"]})
        cls.environment.start()
        try:
            migrate()
            dataset.collect("initial")
            cls.app = create_app(initialize=False)
        except Exception:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        try:
            with db.connect(setup=True) as connection, connection.cursor() as cursor:
                cursor.execute(f"DROP DATABASE IF EXISTS `{cls.name}`")
        finally:
            cls.environment.stop()
            query.counts.cache_clear()
            query.totals.cache_clear()

    def test_scope_inheritance_groups_reset_and_versions(self):
        first, context = tools.execute("query_statistics", {"dimension": "syndrome"}, {})
        self.assertEqual(first["result"]["total"], 1000)
        female, context = tools.execute("query_statistics", {"filters": {"sex": "女"}}, context)
        self.assertEqual(female["result"]["total"], 630)
        comparison, context = tools.execute("compare_groups", {"groupA": {"sex": "女"}, "groupB": {"sex": "男"}}, context)
        self.assertEqual((comparison["result"]["a"]["total"], comparison["result"]["b"]["total"]), (630, 370))
        reset, context = tools.execute("query_statistics", {"resetFilters": True}, context)
        self.assertEqual(reset["result"]["total"], 1000)
        self.assertNotIn("groupA", context)
        auxiliary, inherited = tools.execute("query_statistics", {"filters": {"missingField": "syndrome"}, "updateContext": False}, context)
        self.assertEqual(auxiliary["result"]["total"], 449)
        self.assertNotIn("missingField", inherited["filters"])
        self.assertEqual(sum(x["count"] for x in reset["result"]["items"]) <= 1000, True)
        with self.assertRaises(Exception):
            tools.execute("query_statistics", {"filters": {"hospital": "不存在"}}, context)
        with self.assertRaises(Exception):
            tools.execute("delete_records", {}, context)

    def test_all_chart_units_and_exact_board_scope(self):
        from medical_app.assistant.charts import CHARTS
        from medical_app.dashboard import service as board
        actual = {}
        for chart in CHARTS:
            evidence, context = tools.execute("query_chart", {"chartId":chart}, {})
            result = evidence["result"]
            self.assertEqual(result["total"], 1000)
            self.assertTrue(all(len(row)==len(result["columns"]) for row in result["rows"]))
            self.assertNotIn("details", result)
            self.assertNotIn("raw_record", result)
            actual[chart]=result
        self.assertEqual(sum(row[4] for row in actual["age"]["rows"]), 992)
        self.assertEqual(sum(row[1] for row in actual["diagnosis"]["rows"]), 1000)
        self.assertEqual(actual["flow"]["rows"][0][3:], board.aggregate(1,"","",())["flow"]["support"][:1]+[board.aggregate(1,"","",())["flow"]["links"][0][3]])
        self.assertIn("分别", actual["body"]["note"])
        female, _ = tools.execute("query_chart", {"chartId":"radar","filters":{"sex":"女"}}, {})
        self.assertEqual(female["result"]["total"],630)
        self.assertTrue(all(row[5]==0 for row in female["result"]["rows"]))
        keyword, _ = tools.execute("query_chart", {"chartId":"herbs","filters":{"keyword":"咳嗽"}}, {})
        self.assertEqual(keyword["result"]["total"], query.totals(query.scope(1,{"keyword":"咳嗽"}))["total"])

    def test_conversation_ownership_search_cancel_and_metadata(self):
        client, outsider = self.app.test_client(), self.app.test_client()
        data = client.post("/assistant/conversations", json={}).get_json()["data"]
        cid = data["id"]
        self.assertEqual(outsider.get("/assistant/conversations/" + cid).status_code, 404)
        owner = next(iter(client._cookies.values())).value
        from medical_app.assistant.conversations import browser_owner
        owner = browser_owner(owner)
        repo = ConversationRepository()
        repo.begin(owner, cid, "test-question", "查询特殊历史证型")
        repo.complete(owner, cid, "test-question", {"dimension": "syndrome"}, {"content": "可定位的历史分析", "evidence": []})
        update = client.patch("/assistant/conversations/" + cid, json={"pinned": True, "favorite": True, "title": "会话标题"})
        self.assertTrue(update.get_json()["data"]["pinned"])
        found = client.get("/assistant/conversations/search?q=可定位").get_json()["data"]
        self.assertEqual(found[0]["requestId"], "test-question")
        repo.cancel(owner, cid, "early-stop", "提前停止")
        _, cached = repo.begin(owner, cid, "early-stop", "提前停止")
        self.assertEqual(cached["type"], "cancelled")
        repo.begin(owner, cid, "partial-stop", "中途停止")
        repo.progress(owner, cid, "partial-stop", {"content": "已输出部分"})
        repo.cancel(owner, cid, "partial-stop")
        with self.assertRaises(AnalysisError):
            repo.complete(owner, cid, "partial-stop", {}, {"content": "迟到结果"})
        self.assertEqual(repo.get(owner, cid)["messages"][-1]["content"], "已输出部分")
        self.assertEqual(client.delete("/assistant/conversations/" + cid).status_code, 200)

    def test_model_registered_tools_and_request_replay(self):
        repository = ConversationRepository()
        owner = "t" * 64
        conversation = repository.create(owner, {})
        class Model:
            calls = 0
            def stream_complete(self, messages, definitions, progress, active):
                self.calls += 1
                if self.calls == 1:
                    return {"role": "assistant", "content": None, "tool_calls": [{"id": "call1", "type": "function", "function": {"name": "query_statistics", "arguments": '{"dimension":"syndrome","filters":{"sex":"女"}}'}}]}
                self_payload = messages[-1]["content"]
                if "chief_complaint" in self_payload or "present_illness" in self_payload:
                    raise AssertionError("工具泄露原始病历")
                progress("女性医案共630条。")
                return {"role": "assistant", "content": "女性医案共630条。"}
        model = Model()
        service = ChatService(repository, model)
        result = service.answer(owner, conversation["id"], "registered-tools", "只看女性证型")
        self.assertEqual(result["context"]["filters"], {"sex": "女"})
        self.assertEqual(result["evidence"][0]["result"]["total"], 630)
        again = service.answer(owner, conversation["id"], "registered-tools", "只看女性证型")
        self.assertEqual(again, result)
        self.assertEqual(model.calls, 2)

    def test_socket_progress_and_reply(self):
        browser = self.app.test_client()
        data = browser.post("/assistant/conversations", json={}).get_json()["data"]
        socket = self.app.extensions["socketio"].test_client(
            self.app, namespace="/assistant", flask_test_client=browser
        )
        self.addCleanup(socket.disconnect, namespace="/assistant")

        def stream(messages, tools, progress, active):
            progress("正在分析")
            return {"content": "分析完成"}

        with patch("medical_app.assistant.model.DeepSeekModel.stream_complete", side_effect=stream):
            socket.emit("message", {"conversationId": data["id"], "requestId": "socket-test",
                                    "content": "测试"}, namespace="/assistant")
        replies = [event["args"][0] for event in socket.get_received("/assistant")
                   if event["name"] == "response"]
        self.assertEqual([reply["type"] for reply in replies], ["partial", "response"])
        self.assertEqual(replies[-1]["content"], "分析完成")
