"""Fine-tune a local Chinese BERT encoder and select checkpoints on validation only."""
import argparse
import json
from pathlib import Path
import random
import sys
import time

import numpy as np
import torch
from sklearn.metrics import accuracy_score, f1_score, top_k_accuracy_score
from transformers import BertForSequenceClassification, BertTokenizerFast, get_linear_schedule_with_warmup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from medical_app.prediction.training_data import load

OUTPUT = ROOT / "data" / "prediction_models"
MAX_LENGTH = 128


def batches(rows, tokenizer, labels, size, shuffle=False):
    texts = [row["content"] for row in rows]
    tokens = tokenizer(texts, truncation=True, max_length=MAX_LENGTH)
    order = sorted(range(len(rows)), key=lambda i: len(tokens["input_ids"][i]))
    if shuffle:
        for offset in range(0, len(order), size * 10):
            block = order[offset:offset + size * 10]
            random.shuffle(block)
            order[offset:offset + size * 10] = block
    blocks = [order[start:start + size] for start in range(0, len(order), size)]
    if shuffle:
        random.shuffle(blocks)
    for indices in blocks:
        inputs = tokenizer.pad([{k: v[i] for k, v in tokens.items()} for i in indices],
                               pad_to_multiple_of=8, return_tensors="pt")
        target = torch.tensor([labels[rows[i]["type"]] for i in indices])
        yield indices, inputs, target


def metrics(scores, target):
    pred = scores.argmax(axis=1)
    return dict(n=len(target), correct=int((pred == target).sum()),
                accuracy=accuracy_score(target, pred),
                macro_f1=f1_score(target, pred, average="macro"),
                top3=top_k_accuracy_score(target, scores, k=3, labels=np.arange(scores.shape[1])))


@torch.inference_mode()
def probabilities(model, tokenizer, rows):
    model.eval()
    labels = model.config.label2id
    scores = np.zeros((len(rows), len(labels)))
    for indices, inputs, _ in batches(rows, tokenizer, labels, 32):
        scores[indices] = model(**inputs.to(model.device)).logits.softmax(1).cpu().numpy()
    return scores


def train(args):
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    train_rows = load("prediction_train.jsonl")
    if args.domain:
        extra = json.loads((Path(args.source) / "extra.json").read_text(encoding="utf8"))
        train_rows.extend(extra)
    validation = load("prediction_validation.jsonl")
    labels = {name: i for i, name in enumerate(sorted({r["type"] for r in train_rows}))}
    target = np.array([labels[row["type"]] for row in validation])
    tokenizer = BertTokenizerFast.from_pretrained(args.source, local_files_only=True)
    model = BertForSequenceClassification.from_pretrained(
        args.source, local_files_only=True, label2id=labels,
        id2label={i: label for label, i in labels.items()})
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    print(args.name, device, len(train_rows), len(validation), flush=True)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01,
                                  fused=device == "cuda")
    steps = ((len(train_rows) + args.batch - 1) // args.batch) * args.epochs
    scheduler = get_linear_schedule_with_warmup(optimizer, int(steps * 0.08), steps)
    folder = OUTPUT / args.name
    folder.mkdir(parents=True, exist_ok=True)
    best = (-1, -1)
    history = []
    start = time.monotonic()
    for epoch in range(args.epochs):
        model.train()
        epoch_rows = train_rows
        if args.domain:
            epoch_rows = [dict(r, content=r["chief_complaint"]) if random.random() < .25 else r
                          for r in train_rows]
        for step, (_, inputs, gold) in enumerate(batches(epoch_rows, tokenizer, labels, args.batch, True)):
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device, dtype=torch.bfloat16, enabled=device == "cuda"):
                loss = model(**inputs.to(device), labels=gold.to(device)).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            if step % 50 == 0:
                print(epoch + 1, step, round(loss.item(), 4), round(time.monotonic()-start), flush=True)
        scores = probabilities(model, tokenizer, validation)
        report = metrics(scores, target)
        history.append(report)
        print(epoch + 1, report, flush=True)
        rank = (report["correct"], report["macro_f1"])
        if rank > best:
            best = rank
            model.save_pretrained(folder, safe_serialization=True)
            tokenizer.save_pretrained(folder)
            np.save(folder / "validation.npy", scores)
        (folder / "history.json").write_text(json.dumps(dict(
            settings=vars(args), epochs=history), indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("name")
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--lr", type=float, default=3e-5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--domain", action="store_true")
    torch.set_num_threads(6)
    train(parser.parse_args())
