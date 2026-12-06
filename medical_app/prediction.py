"""Train locally once per process. No legacy checkpoint or database access."""

import json
from functools import lru_cache
from threading import Lock

from flask import Blueprint
from werkzeug.exceptions import BadRequest

from .api import body, ok
from .tcm_dataset import verify, DATASET
from .tcm_query import redact

bp = Blueprint("prediction", __name__)
lock = Lock()
TRAIN = "prediction_train.jsonl"
THRESHOLD = 0.65


def load(name):
    verify([name])
    with (DATASET / name).open(encoding="utf8") as stream:
        return [json.loads(row) for row in stream]


@lru_cache(maxsize=1)
def model():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from threadpoolctl import threadpool_limits

    rows = load(TRAIN)
    vec = TfidfVectorizer(analyzer="char", ngram_range=(1, 2), min_df=3, sublinear_tf=True)
    matrix = vec.fit_transform(r["content"] for r in rows)
    classifier = LogisticRegression(C=8, max_iter=300)
    with threadpool_limits(limits=1):
        classifier.fit(matrix, [r["type"] for r in rows])
    return vec, matrix, classifier, rows


@bp.post("/submitModel")
def predict():
    text = body().get("content")
    if not isinstance(text, str) or not 4 <= len(text.strip()) <= 2000:
        raise BadRequest("请填写 4 至 2000 字的病情描述")
    with lock:
        vec, matrix, clf, rows = model()
    x = vec.transform([text])
    scores = clf.predict_proba(x)[0]
    similarity = (matrix @ x.T).toarray().ravel()
    reliable = scores.max() >= THRESHOLD and similarity.max() >= 0.12
    candidates = (
        [{"name": clf.classes_[i], "score": float(scores[i])} for i in scores.argsort()[::-1][:3]]
        if reliable
        else []
    )
    similar = [
        {
            "id": rows[i]["id"],
            "label": rows[i]["type"],
            "summary": redact(rows[i]["chief_complaint"])[:120],
            "similarity": float(similarity[i]),
        }
        for i in similarity.argsort()[::-1][:3]
        if similarity[i] >= 0.12
    ]
    return ok(
        {
            "resultData": candidates[0]["name"] if candidates else "无法可靠分类",
            "candidates": candidates,
            "confidence": float(scores.max()) if reliable else 0,
            "similarCases": similar,
            "modelVersion": "char-lr-1",
            "advice": "仅用于课程展示。分数不是患病概率，请向专业医生咨询。",
        }
    )


def evaluate(split):
    from sklearn.metrics import classification_report, top_k_accuracy_score

    vec, matrix, clf, _ = model()
    rows = load("prediction_" + split + ".jsonl")
    y = [r["type"] for r in rows]
    x = vec.transform(r["content"] for r in rows)
    scores = clf.predict_proba(x)
    accepted = (scores.max(axis=1) >= THRESHOLD) & ((x @ matrix.T).max(axis=1).toarray().ravel() >= 0.12)
    pred = clf.classes_[scores.argmax(axis=1)]
    print(classification_report(y, pred, digits=4, zero_division=0))
    print("top3", top_k_accuracy_score(y, scores, k=3, labels=clf.classes_))
    print("accepted", accepted.sum(), "of", len(y), "correct", ((pred == y) & accepted).sum())


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["validation", "test"])
    evaluate(parser.parse_args().split)
