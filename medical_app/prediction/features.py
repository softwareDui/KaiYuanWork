"""Character features, explicit clinical cues and within-group re-ranking."""
import json
import re
from functools import lru_cache

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

from medical_app.collection.projection import SYMPTOMS

LOCATIONS = "头 额 眼 耳 鼻 口 咽 喉 颈 肩 胸 背 胃 腹 脐 腰 臀 腿 膝 踝 足 手 指 肘 腕 关节 上肢 下肢".split()
TERMS = (*SYMPTOMS, *"痒 酸痛 疼痛 咽干 异物感 多饮 多尿 眠差 早醒 打鼾 盗汗 潮热 清涕 黄痰 白痰 晨僵 放射 反复 加重".split())
DURATION = re.compile(r"[0-9一二三四五六七八九十半两数]+[余多来个]*(小时|天|日|周|月|年)")
GROUPS = (("胃炎", "慢性胃炎"), ("鼻炎", "慢性鼻炎", "过敏性鼻炎"),
          ("急性咽炎", "急性咽喉炎", "慢性咽炎"),
          ("病毒性感冒", "上呼吸道感染", "支气管炎"))


def cues(text):
    result = {"部位/" + word: 1 for word in LOCATIONS if word in text}
    result.update({"症状/" + word: 1 for word in TERMS if word in text})
    result.update({"病程/" + unit: 1 for unit in DURATION.findall(text)})
    result.update({"主诉/" + word: 1 for word in TERMS if word in text.split("。", 1)[0]})
    return result


def features(texts, chars, structured, fit=False):
    transform = "fit_transform" if fit else "transform"
    x = getattr(chars, transform)(texts)
    tags = getattr(structured, transform)(map(cues, texts))
    return hstack([x, normalize(tags) * .45], format="csr")


@lru_cache(maxsize=1)
def fit_features(folder):
    from .training_data import TRAIN, load
    rows = load(TRAIN) + json.loads((folder/"domain30k"/"extra.json").read_text(encoding="utf8"))
    chars = TfidfVectorizer(analyzer="char", ngram_range=(1, 3), min_df=3, sublinear_tf=True)
    structured = DictVectorizer()
    x = features([r["content"] for r in rows], chars, structured, True)
    y = np.array([r["type"] for r in rows])
    with threadpool_limits(limits=1):
        global_clf = LogisticRegression(C=8, max_iter=300).fit(x, y)
        local = []
        for group in GROUPS:
            mask = np.isin(y, group)
            local.append(LogisticRegression(C=5, max_iter=300).fit(x[mask], y[mask]))
    return chars, structured, global_clf, local


def cue_predictions(texts, labels, folder):
    chars, structured, clf, local = fit_features(folder)
    x = features(texts, chars, structured)
    # 专项分类器的输出要映射回全局列索引，标签顺序必须与主模型一致。
    if not np.array_equal(labels, clf.classes_):
        raise ValueError("Label order mismatch")
    indices = {label: i for i, label in enumerate(labels)}
    return clf.predict_proba(x), [
        ([indices[c] for c in specialist.classes_], specialist.predict_proba(x))
        for specialist in local
    ]


def rerank(scores, specialists, strength):
    adjusted = scores.copy()
    for columns, conditional in specialists:
        group = scores[:, columns]
        # 仅在组内重新分配原有的概率总量，避免整个类别组凭空增加权重。
        adjusted[:, columns] = (1-strength)*group + strength*group.sum(axis=1, keepdims=True)*conditional
    return adjusted
