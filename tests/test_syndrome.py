import unittest
from unittest.mock import patch

import torch
from medical_app.prediction.syndrome import clean, encode, encode_grams, predict_syndrome, LIMIT


class SyndromeTests(unittest.TestCase):
    def test_snippets(self):
        from medical_app.prediction.similar_cases import snippets
        self.assertEqual(snippets("患者姓名某某电话123456无发热咳嗽白痰"), ["咳嗽","白痰"])

    def test_invalid_scope(self):
        from medical_app import create_app
        client = create_app(initialize=False).test_client()
        for scope in ("../syndrome", [], "top20"):
            response = client.post("/submitModel", json=dict(task="syndrome", content="样例", scope=scope))
            self.assertEqual(response.status_code, 400)

    def test_normalization(self):
        self.assertEqual(clean("咳嗽，１０ 天。"), "咳嗽10天")
        self.assertEqual(len(encode("疼"*300, {})), LIMIT)
        self.assertEqual(len(encode_grams("疼"*300, {"疼":1})), 2*LIMIT)

    def test_missing_index_does_not_fall_back_to_global_formulas(self):
        class Stub(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.param = torch.nn.Parameter(torch.zeros(1))

            def forward(self):
                return MagicMock(logits=torch.tensor([[.2,.5,.3]]))

        from unittest.mock import MagicMock
        tok = MagicMock()
        tok.return_value.to.return_value = {}
        labels = ["甲","乙","丙"]
        stats = {k:dict(total=10,forms=[(k+"方",3)]) for k in labels}
        stats["丙"]["forms"] = []
        bundle = (Stub(),tok,labels,1.,stats)
        with patch("medical_app.prediction.syndrome.seven_model",return_value=bundle), patch("medical_app.prediction.similar_cases.retrieve",return_value=False):
            result = predict_syndrome("样例")
        self.assertNotIn("groups",result)
        self.assertAlmostEqual(result["confidence"],float(torch.tensor([.2,.5,.3]).softmax(0)[1]))
        self.assertEqual(result["resultData"],"乙")
        self.assertNotIn("questions",result)
        self.assertEqual(result["candidates"][0]["formulas"],[])
        self.assertEqual(result["candidates"][1]["formulas"],[])

    def test_formulas_follow_symptoms_and_label(self):
        from medical_app.prediction.similar_cases import retrieve
        from unittest.mock import MagicMock
        import numpy as np
        rows = [[label,[term],str(i)+name,name] for label,term,name in
                [("甲","腹痛","甲方"),("甲","咳嗽","乙方"),("丙","腹痛","丙方")] for i in range(3)]
        matrix = MagicMock()
        matrix.__matmul__.return_value.toarray.return_value = np.ones(len(rows))
        with patch("medical_app.prediction.similar_cases.PATH",MagicMock()), patch(
                "medical_app.prediction.similar_cases.index",return_value=(MagicMock(),matrix,rows)):
            for word,name in [("腹痛","甲方"),("咳嗽","乙方")]:
                targets = {"甲":{"cases":[]}}
                retrieve(word,targets)
                self.assertEqual(targets["甲"]["formulas"],[dict(name=name,count=3)])
