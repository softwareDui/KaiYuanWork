"""检查包边界和无数据库启动，避免后续扩展重新引入循环依赖。"""
import ast
from importlib.util import resolve_name
from pathlib import Path
import unittest
from unittest.mock import patch

from medical_app import create_app

ROOT = Path(__file__).resolve().parents[1] / "medical_app"
ALLOWED = {
    "common": set(),
    "collection": {"common"},
    "cases": {"collection", "common"},
    "dashboard": {"collection", "common"},
    "prediction": {"collection", "common"},
    "reports": {"cases", "common"},
    "assistant": {"cases", "dashboard", "common"},
}


def dependencies(path):
    package = ".".join(path.parent.relative_to(ROOT.parent).parts)
    for node in ast.walk(ast.parse(path.read_text("utf8"))):
        if isinstance(node, ast.Import):
            yield from (name.name for name in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = resolve_name("." * node.level + (node.module or ""), package)
            for name in node.names:
                yield f"{module}.{name.name}"


class PackageTests(unittest.TestCase):
    def test_dependency_direction(self):
        for file in ROOT.glob("*/**/*.py"):
            owner = file.relative_to(ROOT).parts[0]
            for module in dependencies(file):
                if not module.startswith("medical_app."):
                    continue
                target = module.split(".")[1]
                if owner != target:
                    self.assertIn(target, ALLOWED[owner], f"{file} -> {module}")
                    self.assertNotIn("routes", module.split("."), f"{file} -> {module}")

    def test_prediction_uses_only_read_only_collection_modules(self):
        for file in (ROOT / "prediction").rglob("*.py"):
            for module in dependencies(file):
                if module.startswith("medical_app.collection."):
                    self.assertIn(module.split(".")[2], {"source", "projection"}, str(file))
                self.assertFalse(module.startswith("medical_app.common.db"), str(file))

    def test_event_reader_injected_at_startup(self):
        with patch("medical_app.collection.dataset.current_version", return_value=17):
            app = create_app(initialize=False)
        socket = app.extensions["socketio"]
        with patch.object(socket, "start_background_task") as start:
            first = socket.test_client(app, namespace="/cases")
            second = socket.test_client(app, namespace="/cases")
            self.addCleanup(first.disconnect, namespace="/cases")
            self.addCleanup(second.disconnect, namespace="/cases")
            self.assertEqual(first.get_received("/cases")[0]["args"], [17])
            start.assert_called_once()
