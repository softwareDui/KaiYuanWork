"""Select a fixed mixture by validation Top-1, then evaluate once on the test split."""
import argparse
from collections import Counter
from itertools import product
import json
import os

import numpy as np
import torch
from transformers import BertForSequenceClassification, BertTokenizerFast

from train_prediction import MAX_LENGTH, OUTPUT, load, metrics, probabilities
from prepare_tcm_dataset import normalized, NON_ALPHANUMERIC
from medical_app.prediction.disease import accepted_prediction, model


def save_json(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")
    os.replace(temp, path)


def evaluate(names):
    torch.set_num_threads(6)
    vectorizer, matrix, clf, train = model()
    labels = clf.classes_
    mapping = {name: i for i, name in enumerate(labels)}
    seen = {row["id"] for row in train}

    def descriptions(rows):
        return {NON_ALPHANUMERIC.sub("", normalized(row["content"])) for row in rows} - {""}

    seen_texts = descriptions(train)
    splits = {}
    for split in ("validation", "test"):
        rows = splits[split] = load(f"prediction_{split}.jsonl")
        if seen.intersection(row["id"] for row in rows):
            raise ValueError("Overlapping records")
        seen.update(row["id"] for row in rows)
        texts = descriptions(rows)
        if seen_texts & texts:
            raise ValueError("Overlapping normalized descriptions")
        seen_texts.update(texts)
    splits["test_complaint_only"] = [
        dict(row, content=row["chief_complaint"]) for row in splits["test"]
    ]
    disease_names = set(labels).union(alias for row in train for alias in row["aliases"] if alias)
    result = {}
    selected = {}
    for split, rows in splits.items():
        target = np.array([mapping[row["type"]] for row in rows])
        x = vectorizer.transform(row["content"] for row in rows)
        nearest = (x @ matrix.T).max(axis=1).toarray().ravel()
        predictions = {"char-lr-1": clf.predict_proba(x)}
        for name in names:
            if split != "validation" and name not in selected:
                continue
            folder = OUTPUT / name
            tokenizer = BertTokenizerFast.from_pretrained(folder, local_files_only=True)
            net = BertForSequenceClassification.from_pretrained(folder, local_files_only=True,
                                                                use_safetensors=True)
            if torch.cuda.is_available():
                net.cuda()
            if net.config.label2id != mapping:
                raise ValueError("Inconsistent labels")
            predictions[name] = probabilities(net, tokenizer, rows)
            del net
        if split == "validation":
            options = []
            for parts in product(range(6), repeat=len(predictions)):
                if sum(parts) != 5:
                    continue
                weights = {key: weight / 5 for key, weight in zip(predictions, parts) if weight}
                scores = sum(predictions[key] * w for key, w in weights.items())
                report = metrics(scores, target)
                options.append(((report["correct"], report["macro_f1"], -len(weights)), weights))
            _, selected = max(options, key=lambda item: item[0])
            print("validation selection", selected, flush=True)
        combined = sum(predictions[key] * w for key, w in selected.items())
        predictions["selected"] = combined
        summary = {}
        for name, scores in predictions.items():
            stats = metrics(scores, target)
            accepted = accepted_prediction(scores.max(axis=1), nearest)
            correct = scores.argmax(axis=1) == target
            stats["accepted"] = int(accepted.sum())
            stats["accepted_correct"] = int((accepted & correct).sum())
            summary[name] = stats
        errors = Counter(f"{labels[a]} → {labels[b]}" for a, b in
                         zip(target, combined.argmax(axis=1)) if a != b)
        result[split] = {"metrics": summary, "confusion": errors.most_common()}
        if split == "test_complaint_only":
            known = descriptions([dict(content=r["chief_complaint"])
                                  for r in train + splits["validation"]])
            unseen = np.array([NON_ALPHANUMERIC.sub("", normalized(r["content"])) not in known
                               for r in rows])
            if unseen.any():
                result[split]["unseen_complaints"] = metrics(combined[unseen], target[unseen])
            unnamed = np.array([not any(label in row["content"] for label in disease_names)
                                for row in rows])
            if unnamed.any():
                result[split]["without_disease_names"] = metrics(combined[unnamed], target[unnamed])
            counts = Counter((r["content"], r["type"]) for r in rows)
            best = {}
            for (text, _), count in counts.items():
                best[text] = max(best.get(text, 0), count)
            result[split]["minimum_errors_from_identical_inputs"] = len(rows) - sum(best.values())
        print(split, summary, flush=True)
    settings = {"version": "+".join(selected), "weights": selected, "max_length": MAX_LENGTH}
    save_json(OUTPUT / "evaluation.json", {"selection": settings, **result})
    save_json(OUTPUT / "selected.json", settings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="+")
    evaluate(parser.parse_args().names)
