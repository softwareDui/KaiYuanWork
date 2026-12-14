"""疾病分类和特征工程共享的训练集读取入口。"""
import json

from medical_app.collection.source import DATASET, verify

TRAIN = "prediction_train.jsonl"


def load(name):
    # 加载前先验证清单，避免混用来自不同数据包的训练与评估文件。
    verify([name])
    with (DATASET / name).open(encoding="utf8") as stream:
        return [json.loads(row) for row in stream]
