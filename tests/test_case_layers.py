import io
import json
import unittest
import zipfile
from unittest.mock import call, patch

from werkzeug.exceptions import BadRequest

from medical_app.cases import analysis as case_analysis
from medical_app.cases import exports as case_exports
from medical_app.collection import service as collection_service


class CaseLayers(unittest.TestCase):
    def test_partial_settings(self):
        with patch.object(collection_service.dataset, "update_settings") as update:
            collection_service.configure({"enabled": False})
            update.assert_called_once_with(enabled=False, interval_minutes=None)
            for payload in ({}, {"enabled": 1}, {"intervalMinutes": True}, {"intervalMinutes": 1441}):
                with self.assertRaises(BadRequest):
                    collection_service.configure(payload)
            self.assertEqual(update.call_count, 1)

    def test_mixed_groups(self):
        with patch.object(case_analysis, "query") as query:
            query.version.side_effect = int
            query.scope.side_effect = ["batch", "range"]
            query.dimension.return_value = "sex"
            query.compare_many.return_value = {"rows": []}
            result = case_analysis.groups({
                "versionId": 4, "dimension": "sex",
                "groups": [{"batchIds": [1, 3]}, {"versionId": 3, "afterVersionId": 1}],
            })
            self.assertEqual(query.scope.call_args_list, [
                call(4, {}, batch_ids=[1, 3]), call(3, {}, 1),
            ])
            query.compare_many.assert_called_once_with(
                ["batch", "range"], "sex", limit=25, sort="range", denominator="total",
            )
            self.assertEqual(result, {"versionId": 4, "rows": []})

    def test_spreadsheet_escaping_and_json(self):
        row = dict(id="=1", sex="女", age=0, symptoms=["甲", "乙"],
                   syndrome="", formula="", western="", collectedAt="")
        chunks = [[row]]
        csv = case_exports.FORMATS["csv"].render(2, chunks)
        self.assertTrue(next(csv).startswith("\ufeff医案编号"))
        self.assertIn("'=1,女,0,甲、乙", next(csv))
        data = case_exports.FORMATS["xlsx"].render(2, chunks)
        with zipfile.ZipFile(io.BytesIO(data)) as book:
            self.assertIn("'=1", book.read("xl/worksheets/sheet1.xml").decode())
        data = case_exports.FORMATS["json"].render(2, chunks)
        self.assertEqual(json.loads(data), {"items": [row], "total": 1, "versionId": 2})

    def test_export_rejections(self):
        with self.assertRaises(BadRequest):
            case_exports.export({"format": []})
        with self.assertRaises(BadRequest):
            case_exports.FORMATS["xlsx"].render(2, [[None] * (case_exports.EXCEL_LIMIT + 1)])
