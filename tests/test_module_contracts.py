import io
import unittest
from unittest.mock import Mock, patch

import pandas as pd
from docx import Document

from medical_app import create_app
from medical_app.case_fields import TEMPLATE_COLUMNS


class ModuleContractTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(initialize=False)
        self.app.testing = True
        self.client = self.app.test_client()

    @patch("medical_app.reports.service.getAllCasesData", return_value=[])
    def test_prediction_and_report_share_the_configured_engine(self, _cases):
        engine = Mock()
        engine.predict.return_value = {
            "prediction": {"disease": "样例类别", "confidence": 0.8, "advice": ""},
            "similar_cases": [{"type": "相似样例"}],
        }
        self.app.extensions["prediction_engine"] = engine
        query = "示例输入"
        prediction = self.client.post("/submitModel", json={"content": query})
        self.assertEqual(prediction.json["data"]["confidence"], 0.8)
        block = {"id": "ref", "type": "table",
                 "config": {"source": "similar_cases", "fields": "type"}}
        report = self.client.post("/reports/generate", json={
            "template": {"blocks": [block]}, "params": {"query": query},
        })
        self.assertEqual(report.json["data"]["sections"][1]["runtimeRows"], [["相似样例"]])
        self.assertEqual(engine.predict.call_count, 2)
        other = create_app(initialize=False).test_client()
        self.assertEqual(other.post("/submitModel", json={"content": query}).status_code, 503)

    @patch("medical_app.reports.service.getAllCasesData")
    def test_export_strategies_through_http(self, cases):
        cases.return_value = [(1, "样例", "男", "30", "2025-01-01", "描述",
                               "医生", "医院", "科室", "url", None, None, None, None)]
        for fmt, extension in (("csv", "csv"), ("excel", "xlsx"), ("word", "docx"),
                               ("pdf", "pdf"), ("unknown", "xlsx")):
            with self.subTest(fmt=fmt):
                response = self.client.post("/reports/export", json={
                    "format": fmt, "params": {"title": "导出样例"},
                    "sections": [{"type": "text", "runtimeContent": "章节样例"}],
                })
                self.assertEqual(response.status_code, 200)
                self.assertIn("report_export." + extension, response.headers["Content-Disposition"])
                stream = io.BytesIO(response.data)
                if extension == "csv":
                    self.assertEqual(pd.read_csv(stream).loc[0, "type"], "样例")
                elif extension == "xlsx":
                    self.assertEqual(pd.read_excel(stream, sheet_name="cases").loc[0, "type"], "样例")
                elif extension == "docx":
                    self.assertIn("章节样例", [p.text for p in Document(stream).paragraphs])
                else:
                    self.assertTrue(response.data.startswith(b"%PDF-"))
                    self.assertTrue(response.data.rstrip().endswith(b"%%EOF"))

    def upload_csv(self, url):
        row = ["样例", "男", "30", "2025-01-01", "描述"] + ["字段"] * 8
        csv = pd.DataFrame([row, row], columns=TEMPLATE_COLUMNS).to_csv(index=False)
        return self.client.post(url, data={"file": (io.BytesIO(csv.encode()), "sample.csv")})

    @patch("medical_app.data.imports.stats_service.fetch_cases", return_value=[])
    @patch("medical_app.data.imports.get_db_connection")
    def test_precheck_import_and_rollback(self, connect, _cases):
        precheck = self.upload_csv("/data/import/precheck")
        self.assertEqual(precheck.json["data"]["summary"]["wouldInsert"], 1)
        connect.assert_not_called()

        connection = connect.return_value
        cursor = connection.cursor.return_value
        cursor.rowcount = 1
        cursor.lastrowid = 7
        cursor.__enter__.return_value = cursor
        cursor.fetchone.return_value = (1,)
        result = self.upload_csv("/data/import")
        self.assertEqual(result.json["data"]["inserted"], 1)
        self.assertEqual(result.json["data"]["skippedDuplicate"], 1)
        self.assertEqual(result.json["data"]["batchId"], 7)
        connection.commit.assert_called_once()

        connection.reset_mock()
        cursor.execute.side_effect = RuntimeError("模拟快照写入失败")
        result = self.upload_csv("/data/import")
        self.assertEqual(result.status_code, 500)
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()
        connection.close.assert_called_once()
