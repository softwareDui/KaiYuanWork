"""Use a locally validated classifier and retrieve evidence from the training set."""

import json
from functools import lru_cache
from threading import Lock

from flask import Blueprint
from werkzeug.exceptions import BadRequest

from .http import body, ok
from .tcm_dataset import verify, DATASET
from .tcm_query import redact

bp = Blueprint("prediction", __name__)
lock = Lock()
TRAIN = "prediction_train.jsonl"
THRESHOLD = 0.65
MODELS = DATASET.parent / "prediction_models"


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


def candidate(name, score, rows, ranked, similarity):
    aliases = sorted({alias for row in rows if row["type"] == name for alias in row["aliases"]})
    reference = None
    for index in ranked:
        if similarity[index] < 0.12:
            break
        row = rows[index]
        if row["type"] != name or row["western_diagnosis"].strip() not in (name, *aliases):
            continue
        if row["formula"].strip():
            reference = {key: row[key] for key in ("id", "formula", "syndrome")}
            break
    return {"name": name, "score": float(score), "aliases": aliases, "reference": reference}


@lru_cache(maxsize=1)
def encoders(names):
    import torch
    from transformers import BertForSequenceClassification, BertTokenizerFast

    device = "cuda" if torch.cuda.is_available() else "cpu"
    result = []
    for name in names:
        folder = MODELS / name
        tokenizer = BertTokenizerFast.from_pretrained(folder, local_files_only=True)
        net = BertForSequenceClassification.from_pretrained(
            folder, local_files_only=True, use_safetensors=True
        ).eval().to(device)
        result.append((tokenizer, net))
    return result


def classify(texts, x, clf, settings=None):
    config = MODELS / "selected.json"
    if settings is None:
        if not config.is_file():
            return clf.predict_proba(x), "char-lr-1"
        settings = json.loads(config.read_text(encoding="utf8"))
    weights = settings["weights"]
    scores = clf.predict_proba(x) * weights.get("char-lr-1", 0)
    names = tuple(name for name in weights if name not in ("char-lr-1", "cues"))
    if names:
        import torch

        with lock, torch.inference_mode():
            for name, (tokenizer, net) in zip(names, encoders(names)):
                order = [net.config.label2id[label] for label in clf.classes_]
                for start in range(0, len(texts), 16):
                    inputs = tokenizer(texts[start:start + 16], padding=True, truncation=True,
                                       max_length=settings["max_length"], return_tensors="pt")
                    logits = net(**inputs.to(net.device)).logits
                    scores[start:start + 16] += weights[name] * logits.softmax(1).cpu().numpy()[:, order]
    if "cues" in weights or settings.get("rerank"):
        from .prediction_features import cue_predictions, rerank
        with lock:
            cues, specialists = cue_predictions(texts, clf.classes_, MODELS)
        scores += weights.get("cues", 0) * cues
        scores = rerank(scores, specialists, settings.get("rerank", 0))
    return scores, settings["version"]


@bp.post("/submitModel")
def predict():
    payload = body()
    text = payload.get("content")
    if payload.get("task") == "syndrome":
        from .syndrome import clean, predict_syndrome
        from werkzeug.exceptions import ServiceUnavailable
        if not isinstance(text, str) or len(text)>2000 or len(clean(text)) < 2:
            raise BadRequest("请填写至少两个字的症状描述")
        if payload.get("scope","all") != "all":
            raise BadRequest("当前仅支持七种高频证型")
        with lock:
            try:
                return ok(predict_syndrome(text))
            except FileNotFoundError as exc:
                raise ServiceUnavailable("本机缺少七证预测模型文件") from exc
    if not isinstance(text, str) or not 4 <= len(text.strip()) <= 2000:
        raise BadRequest("请填写 4 至 2000 字的病情描述")
    with lock:
        vec, matrix, clf, rows = model()
    x = vec.transform([text])
    probabilities, version = classify([text], x, clf)
    scores = probabilities[0]
    similarity = (matrix @ x.T).toarray().ravel()
    ranked = similarity.argsort()[::-1]
    reliable = scores.max() >= THRESHOLD and similarity.max() >= 0.12
    candidates = (
        [candidate(clf.classes_[i], scores[i], rows, ranked, similarity)
         for i in scores.argsort()[::-1][:3]]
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
        for i in ranked[:3]
        if similarity[i] >= 0.12
    ]
    return ok(
        {
            "resultData": candidates[0]["name"] if candidates else "无法可靠分类",
            "candidates": candidates,
            "confidence": float(scores.max()) if reliable else 0,
            "similarCases": similar,
            "modelVersion": version,
            "advice": "仅用于课程展示。分数不是患病概率，请向专业医生咨询。",
        }
    )


def evaluate(split):
    from sklearn.metrics import classification_report, top_k_accuracy_score

    vec, matrix, clf, _ = model()
    rows = load("prediction_" + split + ".jsonl")
    y = [r["type"] for r in rows]
    x = vec.transform(r["content"] for r in rows)
    scores, version = classify([r["content"] for r in rows], x, clf)
    print("model", version)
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
