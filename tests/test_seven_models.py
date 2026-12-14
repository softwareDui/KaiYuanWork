import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from medical_app import create_app
from medical_app.prediction.models import seven_models


class ModelRoutes(unittest.TestCase):
    def setUp(self):
        self.client = create_app(initialize=False).test_client()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        imported = patch.object(seven_models, "IMPORTED", self.root / "imports")
        imported.start()
        self.addCleanup(imported.stop)

    def test_unknown_model_cannot_select_a_path(self):
        for key in ["../syndrome", [], "user-0000000000000000"]:
            response = self.client.post("/submitModel", json={
                "content": "头痛", "task": "syndrome", "modelId": key})
            self.assertEqual(response.status_code, 400)

    def test_default_and_explicit_model(self):
        with patch("medical_app.prediction.syndrome.predict_syndrome", return_value={}) as predict:
            payload = dict(content="头痛", task="syndrome")
            self.client.post("/submitModel", json=payload)
            predict.assert_called_with("头痛", seven_models.DEFAULT)
            self.client.post("/submitModel", json=dict(payload, modelId="zybert"))
            predict.assert_called_with("头痛", "zybert")

    def upload(self, files):
        return self.client.post("/syndrome-models", headers={"X-Model-Import": "1"},
                                data={"name": "测试模型", "files": files})

    def test_zip_requires_all_files_and_rejects_traversal(self):
        for name in ("model/config.json", "../config.json"):
            buf = io.BytesIO()
            with ZipFile(buf, "w") as archive:
                archive.writestr(name, "{}")
            buf.seek(0)
            self.assertEqual(self.upload((buf, "test.zip")).status_code, 400)
            self.assertEqual(list(seven_models.IMPORTED.iterdir()), [])

    def test_wrong_labels_do_not_install(self):
        (self.root / "evaluation.json").write_text(json.dumps({"labels": list("abcdefg")}))
        with patch.object(seven_models, "TOP7", self.root):
            response = self.upload([(io.BytesIO(b"{}"), name) for name in seven_models.LIMITS])
        self.assertEqual(response.status_code, 400)
        self.assertIn("证型", response.json["message"])
        self.assertEqual(list(seven_models.IMPORTED.iterdir()), [])
