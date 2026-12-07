"""数据变化追踪模块契约与计算口径测试。"""
import json
import os
import unittest
from contextlib import contextmanager
from unittest.mock import patch
from uuid import uuid4

from medical_app import create_app
from medical_app.collection.service import run
from medical_app.collection.settings import install, save_settings
from medical_app.data.schema import ensure_data_management_tables
from medical_app.tracking import engine
from medical_app.tracking.recorder import extract_stat_payload, make_trace_code
from utils.db_config import get_db_config, get_db_connection


def _rec(disease, age="30", gender="男", dept="呼吸内科", hosp="协和", time_str="01.05",
         published_at=None, year_known=0, source="haodf", is_mock=0):
    return extract_stat_payload({
        "type": disease,
        "gender": gender,
        "age": age,
        "time": time_str,
        "department": dept,
        "docHospital": hosp,
        "height": "170",
        "weight": "65",
        "illDuration": "3天",
        "allergy": "无",
        "published_at": published_at,
        "year_known": year_known,
        "source": source,
        "is_mock": is_mock,
    })


class FakeConn:
    """配合单元测试的空数据库连接占位。"""
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return self

    def execute(self, *args, **kwargs):
        pass

    def fetchall(self):
        return []

    def fetchone(self):
        return (0,)


class TrackingEngineTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(initialize=False)
        self.client = self.app.test_client()

        # 构造 V100 -> V101 -> V102（复现设计草案示例：V100:20/100 -> V101:40/120 -> V102:40/125）
        self.snap_100 = {}
        for i in range(1, 21):
            self.snap_100[f"haodf:c{i}"] = _rec("感冒", age="未知" if i == 1 else "35")
        for i in range(21, 101):
            self.snap_100[f"haodf:o{i}"] = _rec("高血压", age="45")

        self.events_101 = [
            {
                "operation_id": 1,
                "case_uid": f"haodf:n{i}",
                "change_type": "insert",
                "existed_before": False,
                "existed_after": True,
                "before": None,
                "after": _rec("感冒", age="28"),
            }
            for i in range(1, 21)
        ]
        self.snap_101 = dict(self.snap_100)
        for ev in self.events_101:
            self.snap_101[ev["case_uid"]] = ev["after"]

        self.events_102 = [
            {
                "operation_id": 2,
                "case_uid": f"haodf:p{i}",
                "change_type": "insert",
                "existed_before": False,
                "existed_after": True,
                "before": None,
                "after": _rec("肺炎", age="65"),
            }
            for i in range(1, 6)
        ]
        self.snap_102 = dict(self.snap_101)
        for ev in self.events_102:
            self.snap_102[ev["case_uid"]] = ev["after"]

        # V103：年龄由未知修订为 65，并移除一条感冒，测试进入/离开与合并视角
        self.events_103 = [
            {
                "operation_id": 3,
                "case_uid": "haodf:c1",
                "change_type": "update",
                "existed_before": True,
                "existed_after": True,
                "before": self.snap_102["haodf:c1"],
                "after": _rec("感冒", age="65"),
            },
            {
                "operation_id": 3,
                "case_uid": "haodf:c2",
                "change_type": "delete",
                "existed_before": True,
                "existed_after": False,
                "before": self.snap_102["haodf:c2"],
                "after": None,
            },
        ]
        self.snap_103 = dict(self.snap_102)
        self.snap_103["haodf:c1"] = self.events_103[0]["after"]
        del self.snap_103["haodf:c2"]

        self.versions = [
            {
                "id": 100, "versionLabel": "V100", "name": "病例", "versionCode": "100",
                "operator": "系统", "action": "init", "description": "基线",
                "createdAt": "2026-11-28 09:00:00", "totalRecords": 100, "deltaRecords": 100,
                "operationId": None, "pageNo": None, "checkedCount": 100, "unchangedCount": 0,
                "insertedCount": 100, "updatedCount": 0, "removedCount": 0,
                "snapshotSchemaVer": 2, "opType": "init", "triggerMode": "system",
                "sourceCode": "初始病例库", "targetDisease": None,
                "crawlRunId": None, "importBatchId": None, "rollbackTargetVersionId": None,
            },
            {
                "id": 101, "versionLabel": "V101", "name": "病例", "versionCode": "101",
                "operator": "爬虫采集", "action": "crawl", "description": "批次A感冒",
                "createdAt": "2026-11-28 10:00:00", "totalRecords": 120, "deltaRecords": 20,
                "operationId": 1, "pageNo": 1, "checkedCount": 50, "unchangedCount": 30,
                "insertedCount": 20, "updatedCount": 0, "removedCount": 0,
                "snapshotSchemaVer": 2, "opType": "crawl", "triggerMode": "manual",
                "sourceCode": "感冒", "targetDisease": "感冒",
                "crawlRunId": 10, "importBatchId": None, "rollbackTargetVersionId": None,
            },
            {
                "id": 102, "versionLabel": "V102", "name": "病例", "versionCode": "102",
                "operator": "爬虫采集", "action": "crawl", "description": "批次B肺炎",
                "createdAt": "2026-11-28 10:10:00", "totalRecords": 125, "deltaRecords": 5,
                "operationId": 2, "pageNo": 1, "checkedCount": 5, "unchangedCount": 0,
                "insertedCount": 5, "updatedCount": 0, "removedCount": 0,
                "snapshotSchemaVer": 2, "opType": "crawl", "triggerMode": "realtime",
                "sourceCode": "肺炎", "targetDisease": "肺炎",
                "crawlRunId": 11, "importBatchId": None, "rollbackTargetVersionId": None,
            },
            {
                "id": 103, "versionLabel": "V103", "name": "病例", "versionCode": "103",
                "operator": "数据导入", "action": "import", "description": "修订与退出",
                "createdAt": "2026-11-28 11:00:00", "totalRecords": 124, "deltaRecords": -1,
                "operationId": 3, "pageNo": None, "checkedCount": 2, "unchangedCount": 0,
                "insertedCount": 0, "updatedCount": 1, "removedCount": 1,
                "snapshotSchemaVer": 2, "opType": "import", "triggerMode": "file_upload",
                "sourceCode": "fix.csv", "targetDisease": None,
                "crawlRunId": None, "importBatchId": 5, "rollbackTargetVersionId": None,
            },
        ]
        self.snaps = {100: self.snap_100, 101: self.snap_101, 102: self.snap_102, 103: self.snap_103}
        self.ops = {
            1: {"id": 1, "op_type": "crawl", "trigger_mode": "manual", "source_code": "感冒",
                "target_disease": "感冒", "crawl_run_id": 10, "import_batch_id": None,
                "rollback_target_version_id": None, "checked_count": 50, "unchanged_count": 30,
                "inserted_count": 20, "updated_count": 0, "removed_count": 0,
                "operator": "爬虫采集", "created_at": "2026-11-28 10:00:00"},
            2: {"id": 2, "op_type": "crawl", "trigger_mode": "realtime", "source_code": "肺炎",
                "target_disease": "肺炎", "crawl_run_id": 11, "import_batch_id": None,
                "rollback_target_version_id": None, "checked_count": 5, "unchanged_count": 0,
                "inserted_count": 5, "updated_count": 0, "removed_count": 0,
                "operator": "爬虫采集", "created_at": "2026-11-28 10:10:00"},
            3: {"id": 3, "op_type": "import", "trigger_mode": "file_upload", "source_code": "fix.csv",
                "target_disease": None, "crawl_run_id": None, "import_batch_id": 5,
                "rollback_target_version_id": None, "checked_count": 2, "unchanged_count": 0,
                "inserted_count": 0, "updated_count": 1, "removed_count": 1,
                "operator": "数据导入", "created_at": "2026-11-28 11:00:00"},
        }
        self.events_by_ver = {101: self.events_101, 102: self.events_102, 103: self.events_103}

    @contextmanager
    def _patched_engine(self):
        with patch.object(engine, "get_db_connection", return_value=FakeConn()), \
             patch.object(engine, "_load_versions", return_value=self.versions), \
             patch.object(engine, "_load_snapshot_map", side_effect=lambda _c, vid, _sv=2: self.snaps[vid]), \
             patch.object(engine, "_load_operations_map", return_value=self.ops), \
             patch.object(engine, "_load_commit_events", side_effect=lambda _c, vers, _fv, _flt: (
                 {v["id"]: self.events_by_ver.get(v["id"], []) for v in vers}, []
             )):
            yield

    def test_cross_batch_v100_to_v102_closure_and_dilution(self):
        with self._patched_engine():
            res = self.client.post("/stats/tracking/compare", json={
                "disease": "感冒",
                "fromVersion": 100,
                "toVersion": 102,
                "filters": {},
            })
        self.assertEqual(res.status_code, 200)
        data = res.json["data"]
        summary = data["summary"]
        self.assertEqual(summary["numerator"]["before"], 20)
        self.assertEqual(summary["numerator"]["after"], 40)
        self.assertEqual(summary["numerator"]["net"], 20)
        self.assertTrue(summary["numerator"]["closureOk"])
        self.assertEqual(summary["denominator"]["before"], 100)
        self.assertEqual(summary["denominator"]["after"], 125)
        self.assertEqual(summary["denominator"]["net"], 25)
        self.assertTrue(summary["denominator"]["closureOk"])
        self.assertEqual(summary["share"]["before"], 20.0)
        self.assertEqual(summary["share"]["after"], 32.0)
        self.assertEqual(summary["share"]["diffPp"], 12.0)

        by_op = {b["operationId"]: b for b in data["batches"]}
        # 批次 A: 20/100 -> 40/120 (+13.33 pp), checked 50, unchanged 30
        self.assertEqual(by_op[1]["numNet"], 20)
        self.assertEqual(by_op[1]["denNet"], 20)
        self.assertEqual(by_op[1]["shareImpactPp"], 13.33)
        self.assertEqual(by_op[1]["effectiveCheckedCount"], 50)
        self.assertEqual(by_op[1]["effectiveUnchangedCount"], 30)
        # 批次 B: 40/120 -> 40/125 (-1.33 pp), 跨病种分母稀释
        self.assertEqual(by_op[2]["numNet"], 0)
        self.assertEqual(by_op[2]["denNet"], 5)
        self.assertEqual(by_op[2]["shareImpactPp"], -1.33)
        self.assertTrue(by_op[2]["isCrossDiseaseDilution"])

    def test_target_disease_isolated_from_filters_and_age_revision(self):
        with self._patched_engine():
            # 筛选 ageBand=['60+']：V102 下仅 5 条肺炎(65岁)，感冒 0 条；V103 感冒 c1 年龄由未知补为 65，贡献 +1 分子与 +1 分母
            cmp_res = self.client.post("/stats/tracking/compare", json={
                "disease": "感冒",
                "fromVersion": 102,
                "toVersion": 103,
                "filters": {"ageBand": ["60+"]},
            }).json["data"]
            self.assertEqual(cmp_res["summary"]["numerator"]["before"], 0)
            self.assertEqual(cmp_res["summary"]["numerator"]["after"], 1)
            self.assertEqual(cmp_res["summary"]["denominator"]["before"], 5)
            self.assertEqual(cmp_res["summary"]["denominator"]["after"], 6)

            cases_res = self.client.post("/stats/tracking/cases", json={
                "disease": "感冒",
                "fromVersion": 102,
                "toVersion": 103,
                "filters": {"ageBand": ["60+"]},
                "scope": "all",
            }).json["data"]

        self.assertEqual(cases_res["total"], 1)
        row = cases_res["rows"][0]
        self.assertEqual(row["changeType"], "update")
        self.assertEqual(row["deltaNum"], 1)
        self.assertEqual(row["deltaDen"], 1)
        self.assertIn("未知", str(row["fieldDiffs"]))
        self.assertIn("65", str(row["fieldDiffs"]))

    def test_zero_denominator_and_deidentification(self):
        with self._patched_engine():
            # 筛选不存在的性别导致双端分母为 0
            zero_res = self.client.post("/stats/tracking/compare", json={
                "disease": "感冒",
                "fromVersion": 100,
                "toVersion": 102,
                "filters": {"gender": ["未知"]},
            }).json["data"]
            self.assertFalse(zero_res["summary"]["share"]["calculable"])
            self.assertEqual(zero_res["summary"]["share"]["zeroDenNote"], "无可计算样本")

            # 检验脱敏字段与明细条数（V100->V101 20条新增，30条未变不返回）
            cases_res = self.client.post("/stats/tracking/cases", json={
                "disease": "感冒",
                "fromVersion": 100,
                "toVersion": 101,
                "filters": {},
                "scope": "numerator",
                "pageSize": 10,
            }).json["data"]

        self.assertEqual(cases_res["total"], 20)
        self.assertEqual(len(cases_res["rows"]), 10)
        raw_text = json.dumps(cases_res, ensure_ascii=False)
        for forbidden in ("detailUrl", "docName", "case_uid", "haodf:n1"):
            self.assertNotIn(forbidden, raw_text)
        self.assertTrue(cases_res["rows"][0]["traceCode"].startswith("TRC-"))

    def test_mixed_inflow_outflow_and_trace_code_stability(self):
        self.assertEqual(make_trace_code("haodf:12345"), make_trace_code("haodf:12345"))
        self.assertNotEqual(make_trace_code("haodf:12345"), make_trace_code("haodf:99999"))
        self.assertTrue(engine.match_numerator(_rec("感冒", age="30"), {"ageBand": ["20-40"]}, "感冒"))
        self.assertFalse(engine.match_denominator(_rec("感冒", age="未知"), {"ageBand": ["60+"]}))
        self.assertFalse(engine.match_denominator(_rec("感冒", year_known=0), {"dateStart": "2026-01-01"}))


@unittest.skipUnless(os.getenv("COLLECTION_DB_TEST") == "1", "需要启用隔离 MySQL 集成测试")
class TrackingMySQLIntegrationTests(unittest.TestCase):
    def setUp(self):
        production = get_db_config()["database"]
        name = "test_tracking_" + uuid4().hex
        admin = get_db_connection()
        self.addCleanup(admin.close)
        with admin.cursor() as cur:
            cur.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4")
            self.addCleanup(self._drop_db, admin, name)
            cur.execute(f"CREATE TABLE `{name}`.cases LIKE `{production.replace(chr(96), chr(96) * 2)}`.cases")
        env = patch.dict(os.environ, DB_NAME=name)
        env.start()
        self.addCleanup(env.stop)
        from medical_app.migrations import run_migrations
        run_migrations()
        ensure_data_management_tables(["感冒", "肺炎"])
        install()

    @staticmethod
    def _drop_db(admin, name):
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE `{name}`")

    def test_crawl_and_rollback_preserve_trace_code(self):
        class StubSource:
            def __init__(self, items):
                self.items = items

            def listing(self, disease, page):
                return self.items if page == 1 else []

            def detail(self, key):
                return "测试病例详情描述"

            def close(self):
                pass

        save_settings({"realtime": False, "daily": False, "minutes": 10, "selected": []})
        r1 = run("感冒", "manual", 1, lambda: StubSource([
            ("haodf:777", {"gender": "男", "age": "32", "time": "2026-11-20", "content": "发热咳嗽"})
        ]))
        self.assertEqual(r1["delta"], 1)
        r2 = run("肺炎", "manual", 1, lambda: StubSource([
            ("haodf:888", {"gender": "女", "age": "55", "time": "2026-11-21", "content": "胸闷气短"})
        ]))
        self.assertEqual(r2["delta"], 1)

        app = create_app(initialize=False)
        client = app.test_client()
        vers = client.get("/stats/tracking/versions?target=感冒").json["data"]["versions"]
        self.assertEqual(len(vers), 2)
        v1_id, v2_id = vers[0]["id"], vers[1]["id"]

        # 回滚到 V1，再验证 traceCode 稳定
        rb = client.post(f"/data/versions/{v1_id}/rollback")
        self.assertEqual(rb.status_code, 200)
        v3_id = rb.json["data"]["newVersionId"]

        cases_12 = client.post("/stats/tracking/cases", json={
            "disease": "感冒", "fromVersion": v1_id, "toVersion": v2_id, "scope": "all"
        }).json["data"]["rows"]
        cases_23 = client.post("/stats/tracking/cases", json={
            "disease": "感冒", "fromVersion": v2_id, "toVersion": v3_id, "scope": "all"
        }).json["data"]["rows"]
        self.assertEqual(len(cases_12), 1)
        self.assertEqual(len(cases_23), 1)
        self.assertEqual(cases_12[0]["traceCode"], cases_23[0]["traceCode"])
        self.assertEqual(cases_23[0]["deltaDen"], -1)
