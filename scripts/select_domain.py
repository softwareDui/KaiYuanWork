"""Choose on paired full and complaint validation, then audit on the original holdout."""
from collections import Counter
from itertools import product
import json
import numpy as np
import torch
from train_prediction import OUTPUT, load, metrics, MAX_LENGTH
from select_prediction import save_json
from medical_app.prediction.disease import classify, model, accepted_prediction
from medical_app.prediction.features import cue_predictions, rerank

BASE = {"char-lr-1": .6, "macbert": .4}
KEYS = ["char-lr-1", "macbert", "medical30k", "cues"]


def settings(weights, strength):
    return dict(weights=weights, max_length=MAX_LENGTH, rerank=strength,
                version="+".join(weights) + ("+specialists" if strength else ""))


def select(parts, specialists, gold):
    n = len(gold) // 2

    def rank(scores):
        hits = scores.argmax(1) == gold
        return int(hits[:n].sum()), int(hits[n:].sum())

    baseline = rank(sum(parts[k]*w for k, w in BASE.items()))
    best = (sum(baseline), baseline[1], 0)
    chosen = settings(BASE, 0)
    for counts in product(range(6), repeat=len(KEYS)):
        if sum(counts) != 5:
            continue
        weights = {k: c/5 for k,c in zip(KEYS, counts) if c}
        initial = sum(parts[k]*w for k,w in weights.items())
        for strength in (0, .5, 1):
            full, brief = rank(rerank(initial, specialists, strength))
            if full < baseline[0] or brief < baseline[1]:
                continue
            score = (full+brief, brief, -len(weights)-bool(strength))
            if score > best:
                chosen, best = settings(weights, strength), score
    print("validation", baseline, best, chosen, flush=True)
    return chosen


def run():
    torch.set_num_threads(6)
    vec, matrix, clf, _ = model()
    mapping = {name:i for i,name in enumerate(clf.classes_)}
    result = {}
    for split in ("validation", "test"):
        rows = load(f"prediction_{split}.jsonl")
        n = len(rows)
        texts = [r["content"] for r in rows] + [r["chief_complaint"] for r in rows]
        gold = np.array([mapping[r["type"]] for r in rows]*2)
        x = vec.transform(texts)
        nearest = (x @ matrix.T).max(axis=1).toarray().ravel()
        parts = {"char-lr-1": clf.predict_proba(x)}
        for name in ("macbert", "medical30k"):
            parts[name], _ = classify(texts, x, clf, settings({name:1}, 0))
        parts["cues"], specialists = cue_predictions(texts, clf.classes_, OUTPUT)
        if split == "validation":
            chosen = select(parts, specialists, gold)
        parts["previous"] = sum(parts[k]*w for k,w in BASE.items())
        combined = sum(parts[k]*w for k,w in chosen["weights"].items())
        parts["before_rerank"] = combined
        parts["selected"] = rerank(combined, specialists, chosen["rerank"])
        for key, sl in [(split, slice(0,n)), (split+"_complaint_only", slice(n,None))]:
            report = {}
            for name, scores in parts.items():
                p, y = scores[sl], gold[sl]
                correct = p.argmax(1) == y
                accepted = accepted_prediction(p.max(1), nearest[sl])
                report[name] = dict(metrics(p,y), accepted=int(accepted.sum()),
                                    accepted_correct=int((accepted & correct).sum()),
                                    false_positives=Counter(clf.classes_[p.argmax(1)[~correct]]))
            result[key] = report
            print(key, [(k,s["correct"],s["accepted_correct"]) for k,s in report.items()], flush=True)
    save_json(OUTPUT/"evaluation30k.json", {"selection":chosen, **result})
    save_json(OUTPUT/"selected30k.json", chosen)


if __name__ == "__main__":
    run()
