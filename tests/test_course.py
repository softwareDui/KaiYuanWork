"""The optional integration suite creates and drops its own randomly named database."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import csv
import io
import json
import os
import unittest
import zipfile
from unittest.mock import patch
from uuid import uuid4

from docx import Document
from medical_app import create_app
from medical_app.common import db
from medical_app.collection import dataset as ds
from medical_app.cases import query
from medical_app.dashboard import service as tcm_dashboard


class GuardTests(unittest.TestCase):
    def test_schema_allowlist(self):
        with patch.dict(os.environ, {"TCM_DB_NAME": "medicalinfo"}):
            with self.assertRaises(RuntimeError):
                db.database()

    def test_projection(self):
        row = ds.prepare(
            ds.project(
                dict(
                    id="a",
                    age=0,
                    height_cm=999,
                    weight_kg=None,
                    sex=" 女",
                    chief_complaint="咳嗽咳嗽",
                    western_diagnosis="",
                    syndrome="证",
                    formula="",
                    herbs="白术10 白术5",
                )
            )
        )
        self.assertEqual(
            (row["ageBand"], row["height"], row["symptoms"], row["herbs"]), (0, None, ["咳嗽"], ["白术"])
        )
        self.assertEqual(row["diagnosis"], 0)

    def test_removed_routes(self):
        client = create_app(initialize=False).test_client()
        for path in (
            "/data/import",
            "/tableData",
            "/data/sources/flu/run",
            "/data/versions/1/rollback",
            "/tcm/replay",
        ):
            self.assertEqual(client.post(path).status_code, 404)
        self.assertEqual(client.post("/tcm/collection", json={}).status_code, 400)
        self.assertEqual(client.post("/submitModel", json={"content": ""}).status_code, 400)


@unittest.skipUnless(os.getenv("TCM_DB_TEST") == "1", "需要本机 MySQL 管理账号和完整数据包")
class Integration(unittest.TestCase):
    def setUp(self):
        from dotenv import load_dotenv

        load_dotenv(db.ROOT / ".env")
        name = "medical_tcm_test_" + uuid4().hex
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "TCM_DB_NAME": name,
                    "TCM_DB_USER": os.environ["DB_USER"],
                    "TCM_DB_PASSWORD": os.environ["DB_PASSWORD"],
                },
            )
        )
        with db.connect(setup=True) as c, c.cursor() as q:
            q.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4")

        def cleanup():
            with db.connect(setup=True) as c, c.cursor() as q:
                q.execute(f"DROP DATABASE `{name}`")
            for f in (query.counts, query.totals, tcm_dashboard.aggregate):
                f.cache_clear()

        self.addCleanup(cleanup)
        self.client = create_app().test_client()

    def post(self, url, payload):
        result = self.client.post(url, json=payload)
        self.assertEqual(result.status_code, 200)
        return result.json["data"]

    def test_workflow(self):
        self.assertEqual(ds.collect("initial")["inserted"], 0)
        self.assertEqual(self.client.get("/tcm/dashboard?sex=女").json["data"]["count"], 630)
        spec = {"versionId": 1, "filters": {"sex": "女"}}
        self.assertEqual(self.post("/reports/generate", spec)["total"], 630)
        key = str(uuid4())
        with ThreadPoolExecutor(2) as pool:
            a, b = list(pool.map(lambda _: ds.collect("manual", key, count=1000), range(2)))
        self.assertEqual(a, b)
        self.assertEqual(a["total"], 2000)
        self.assertEqual(self.post("/tcm/collection", {"requestId": key}), a)
        doc = self.client.post("/reports/export", json=spec).data
        self.assertIn("630 条", Document(io.BytesIO(doc)).paragraphs[1].text)
        data = self.post("/tcm/changes", dict(spec, versionId=2, afterVersionId=1, dimension="syndrome"))
        self.assertEqual(data["added"]["total"], 597)
        self.assertEqual(data["b"]["total"], 1227)
        csv_data = self.client.post("/tcm/cases/export", json=spec).data.decode("utf-8-sig")
        self.assertEqual(len(list(csv.reader(io.StringIO(csv_data)))), 631)
        json_export = json.loads(
            self.client.post("/tcm/cases/export", json={**spec, "format": "json"}).data.decode("utf-8")
        )
        self.assertEqual(json_export["total"], 630)
        self.assertNotIn("presentIllness", json_export["items"][0])
        xlsx_bytes = self.client.post("/tcm/cases/export", json={**spec, "format": "xlsx"}).data
        with zipfile.ZipFile(io.BytesIO(xlsx_bytes)) as zf:
            self.assertIn("xl/worksheets/sheet1.xml", zf.namelist())
            sheet_xml = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
            self.assertIn("医案编号", sheet_xml)
        self.assertEqual(
            self.client.post("/tcm/cases/export", json={**spec, "format": "pdf"}).status_code, 400
        )
        versions = self.client.get("/tcm/versions").json["data"]
        self.assertEqual(versions[0]["method"], "manual")
        self.assertEqual(versions[-1]["method"], "initial")
        status_data = self.client.get("/tcm/collection").json["data"]
        self.assertEqual(status_data["poolTotal"], 306633)
        self.assertEqual(status_data["poolRemaining"], 304633)
        missing_height = self.post(
            "/tcm/cases/query", {"versionId": 1, "filters": {"missingField": "height"}}
        )
        self.assertGreater(missing_height["total"], 0)
        missing_tcm = self.post(
            "/tcm/cases/query", {"versionId": 1, "filters": {"missingField": "tcmDiagnosis"}}
        )
        self.assertEqual(missing_tcm["total"], 1000 - 29)
        for key in query.DIMENSIONS:
            item = self.post(
                "/tcm/compare", {"versionId": 1, "dimension": key, "groupA": spec["filters"]}
            )["items"][0]
            scope = dict(spec, item={"dimension": key, "value": item["value"]})
            self.assertEqual(self.post("/tcm/cases/query", scope)["total"], item["a"])
            self.assertEqual(
                self.post("/assistant/statistics", dict(scope, dimension=key))["total"], item["a"]
            )
        self.assertEqual(
            self.post("/tcm/cases/query", {"filters": {"keyword": "not-a-match-123"}})["total"], 0
        )
        for payload in (
            {"filters": {"source": "old"}},
            {"versionId": True},
            {"filters": {"ageBand": 6}},
        ):
            self.assertEqual(self.client.post("/tcm/cases/query", json=payload).status_code, 400)
        self.assertEqual(self.client.post("/tcm/overview", json={"versionId": 999}).status_code, 404)
        first = self.post("/tcm/cases/query", {})["items"][0]
        self.assertEqual(self.client.get("/tcm/cases/" + first["id"] + "?versionId=1").status_code, 404)

    def test_transaction_and_scheduler(self):
        with patch.object(ds, "batch_info", side_effect=RuntimeError()):
            with self.assertRaises(RuntimeError):
                ds.collect("manual", str(uuid4()))
        self.assertEqual(ds.status()["total"], 1000)
        with patch.object(ds, "INTERVAL", timedelta(0)):
            self.assertEqual(ds.collect("auto")["inserted"], 0)
            self.client.patch("/tcm/collection", json={"enabled": True})
            batch = ds.collect("auto", count=1000)
        self.assertEqual(batch["total"], 2000)
        self.assertEqual(ds.collect("auto")["inserted"], 0)
        self.assertEqual(query.totals(query.scope(batch["versionId"], {}))["coverage"]["western"], 101)
        self.assertEqual(ds.collect("initial")["inserted"], 0)

    def test_chart_filters(self):
        for kind, parts in [
            ("coverage", ["western"]),
            ("ageSymptom", ["2", "咳嗽"]),
            ("diagnosis", ["0"]),
            ("herbs", ["生甘草", "茯苓"]),
        ]:
            board = self.client.get(
                "/tcm/dashboard", query_string={"filter": kind, "value": parts}
            ).json["data"]
            query_spec = {"filters": {"chart": {"kind": kind, "parts": parts}}}
            self.assertEqual(board["count"], self.post("/tcm/cases/query", query_spec)["total"])
            self.assertEqual(
                board["count"],
                self.post("/assistant/statistics", dict(query_spec, dimension="sex"))["total"],
            )

    def test_socket(self):
        app = self.client.application
        client = app.extensions["socketio"].test_client(app, namespace="/cases")
        self.addCleanup(client.disconnect, namespace="/cases")
        self.assertTrue(any(x["args"] == [1] for x in client.get_received("/cases")))
        ds.collect("manual", str(uuid4()))
        import time

        for _ in range(60):
            if any(x["args"] == [2] for x in client.get_received("/cases")):
                break
            time.sleep(0.1)
        else:
            self.fail("缺少新版本广播")

    def test_tail(self):
        info = ds.files()
        info[ds.POOL]["count"] = 3
        with patch.object(ds, "verify", return_value=info):
            self.assertEqual(ds.collect("manual", str(uuid4()))["inserted"], 3)
            self.assertEqual(ds.collect("manual", str(uuid4()))["inserted"], 0)
        self.assertEqual(ds.status()["total"], 1003)

    def test_dynamic_batch_and_interval(self):
        res = self.client.patch("/tcm/collection", json={"intervalMinutes": 12})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json["data"]["intervalMinutes"], 12)
        self.assertEqual(self.client.get("/tcm/collection").json["data"]["intervalMinutes"], 12)

        for bad in (
            {},
            {"intervalMinutes": 0},
            {"intervalMinutes": -5},
            {"intervalMinutes": 1441},
            {"intervalMinutes": "10"},
            {"intervalMinutes": True},
        ):
            self.assertEqual(self.client.patch("/tcm/collection", json=bad).status_code, 400)

        key = str(uuid4())
        manual = self.post("/tcm/collection", {"requestId": key})
        self.assertTrue(ds.BATCH_MIN <= manual["inserted"] <= ds.BATCH_MAX)
        self.assertEqual(manual["total"], 1000 + manual["inserted"])
        self.assertEqual(self.post("/tcm/collection", {"requestId": key}), manual)

        with patch.object(ds, "INTERVAL", timedelta(0)):
            self.client.patch("/tcm/collection", json={"enabled": True, "intervalMinutes": 15})
            auto_batch = ds.collect("auto")
            self.assertTrue(ds.BATCH_MIN <= auto_batch["inserted"] <= ds.BATCH_MAX)
            self.assertEqual(self.client.get("/tcm/collection").json["data"]["intervalMinutes"], 15)
