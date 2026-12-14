"""疾病分类和特征工程共享的训练集读取入口。"""
import json

from medical_app.collection.source import DATASET, verify

TRAIN = "prediction_train.jsonl"


def load(name):
    verify([name])
    with (DATASET / name).open(encoding="utf8") as stream:
        return [json.loads(row) for row in stream]
