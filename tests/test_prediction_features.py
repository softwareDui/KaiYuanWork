import unittest

import numpy as np

from medical_app.prediction_features import cues, rerank


class PredictionFeaturesTests(unittest.TestCase):
    def test_duration_and_location(self):
        tags = cues("鼻塞两周。反复喷嚏")
        for key in ("部位/鼻", "主诉/鼻塞", "病程/周", "症状/喷嚏"):
            self.assertIn(key, tags)
        self.assertNotIn("主诉/喷嚏", tags)

    def test_rerank_preserves_mass(self):
        scores = np.array([[.1, .3, .6], [.6, .2, .2]])
        specialists = [([2, 0], np.array([[.2, .8], [.7, .3]]))]
        np.testing.assert_allclose(rerank(scores, specialists, 0), scores)
        updated = rerank(scores, specialists, 1)
        np.testing.assert_allclose(updated.sum(axis=1), 1)
        np.testing.assert_allclose(updated[:, 1], scores[:, 1])
        np.testing.assert_allclose(updated[:, 2], [.14, .56])
