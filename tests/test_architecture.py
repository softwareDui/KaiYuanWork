"""独立于数据库、外部模型和系统时钟的架构回归测试。"""
import unittest
from datetime import timedelta
from unittest.mock import Mock, patch

from medical_app.assistant.contracts import AnalysisError
from medical_app.assistant.dialogue import AnalysisTurn
from medical_app.collection.policy import CollectionPolicy
from medical_app.prediction.disease import accepted_prediction
from medical_app.prediction.service import STRATEGIES, predict_task


class CollectionTests(unittest.TestCase):
    def plan(self, method, **kwargs):
        defaults = dict(elapsed=timedelta(minutes=5), enabled=True, remaining=600,
                        seed_count=1000, requested=None, randint=lambda low, high: high)
        return CollectionPolicy(timedelta(minutes=5), 320, 880).plan(method, **(defaults | kwargs))

    def test_initial_only_once(self):
        self.assertEqual(self.plan("initial", elapsed=None), 1000)
        self.assertEqual(self.plan("initial"), 0)

    def test_auto_boundary_and_tail(self):
        self.assertEqual(self.plan("auto", elapsed=timedelta(seconds=299)), 0)
        self.assertEqual(self.plan("auto"), 600)
        self.assertEqual(self.plan("auto", enabled=False), 0)

    def test_manual_ignores_timer_but_respects_pool(self):
        self.assertEqual(self.plan("manual", enabled=False, requested=10), 10)
        self.assertEqual(self.plan("manual", remaining=0), 0)


class PredictionTests(unittest.TestCase):
    def test_double_threshold(self):
        self.assertTrue(accepted_prediction(.65, .12))
        self.assertFalse(accepted_prediction(.649, .9))
        self.assertFalse(accepted_prediction(.99, .119))

    def test_extend_without_changing_route(self):
        strategy = Mock()
        with patch.dict(STRATEGIES, {"demo": strategy}):
            predict_task({"task": "demo"})
            strategy.predict.assert_called_once_with({"task": "demo"})

    def test_legacy_default(self):
        with patch("medical_app.prediction.service.predict_disease") as predict:
            predict_task({"content": "测试症状"})
            predict.assert_called_once_with("测试症状")


class DialogueTests(unittest.TestCase):
    def setUp(self):
        self.tool = Mock(return_value=({"result": {"total": 2}}, {"versionId": 1}))
        self.turn = AnalysisTurn({}, self.tool)
        self.model = Mock()

    def answer(self, active=True):
        return self.turn.run(self.model, [], "rid", "问题", Mock(), lambda: active)

    def test_offline_reuses_chart(self):
        self.turn.collect("query_chart", {})
        self.model.stream_complete.side_effect = OSError()
        self.assertEqual(self.answer()[1], "summary")
        self.tool.assert_called_once_with("query_chart", {}, {})

    def test_budget_blocks_excess_calls(self):
        self.model.stream_complete.return_value = {"tool_calls": [{}] * 7}
        self.assertEqual(self.answer()[1], "summary")
        self.tool.assert_called_once_with("query_statistics", {}, {})

    def test_cancel_does_not_fallback(self):
        self.model.stream_complete.side_effect = OSError()
        with self.assertRaises(AnalysisError):
            self.answer(False)
        self.tool.assert_not_called()


class AdapterTests(unittest.TestCase):
    def test_interleaved_fragments(self):
        from types import SimpleNamespace as Part
        from medical_app.assistant.model import DeepSeekModel

        model = DeepSeekModel.__new__(DeepSeekModel)
        model.client = Mock()
        stream = Mock()
        stream.__enter__ = Mock(return_value=stream)
        stream.__exit__ = Mock(return_value=False)
        parts = [
            Part(index=i, id=key, function=Part(name=name, arguments=args))
            for i, key, name, args in [(1, "b", "second", "{"), (0, "a", "first", "{}"),
                                       (1, None, None, "}")]
        ]
        stream.__iter__ = Mock(return_value=iter(
            Part(choices=[Part(delta=Part(content=None, tool_calls=[part]))]) for part in parts
        ))
        model.client.chat.completions.create.return_value = stream
        result = model.stream_complete([], [], self.fail, lambda: True)
        self.assertEqual([call["id"] for call in result["tool_calls"]], ["a", "b"])
        self.assertEqual(result["tool_calls"][1]["function"], {"name": "second", "arguments": "{}"})
