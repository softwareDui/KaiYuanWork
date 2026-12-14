"""Rebuild syndrome splits, then train TextCNN. No formula or prescription input."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import time
import unicodedata
import numpy as np
import torch
from safetensors.torch import save_model

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from medical_app.collection.source import DATASET, verify
from medical_app.prediction.text import ROOT, clean
from medical_app.prediction.syndrome import TextCNN, encode, GramNet, grams, encode_grams


def save(name, data):
    (ROOT/name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")


def prepare():
    ROOT.mkdir(exist_ok=True, parents=True)
    files = sorted(DATASET.glob("*.jsonl"))
    verify([p.name for p in files])
    cases = {}
    parent = {}
    duplicates = Counter()
    raw = Counter()

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for p in files:
        for line in p.open(encoding="utf8"):
            row = json.loads(line)
            label = unicodedata.normalize("NFKC", row["syndrome"]).strip(" 。,;")
            if not label:
                continue
            raw["labeled"] += 1
            if "治法:" in label:
                raw["treatment_removed"] += 1
                label = label.split("治法:", 1)[0].strip()
            if not re.fullmatch(r"[一-龥]{2,24}", label):
                raw["invalid_label"] += 1
                continue
            if not label.endswith(("证","病")):
                label += "证"
            chief, text = clean(row["chief_complaint"]), clean(row["content"])
            formula = row["formula"].strip()
            if not chief or len(text)<4 or label in text or (formula and formula in text):
                raw["invalid_or_disclosed"] += 1
                continue
            # Keep contradictory labels in a single partition, collapse exact duplicates.
            key = (text, label)
            parent[find(text)] = find(chief)
            if key in cases:
                raw["duplicate"] += 1
                continue
            cases[key] = (chief, row["id"], formula)
            duplicates[chief, label] += 1
    splits = defaultdict(list)
    formulas = defaultdict(Counter)
    for (text, label), (chief, rid, formula) in cases.items():
        bucket = int(sha256(("tcm-v1/"+find(chief)).encode()).hexdigest(),16) % 100
        part = "test" if bucket < 5 else "validation" if bucket < 10 else "train"
        splits[part].append((rid, chief, text, label))
        if part == "train" and re.fullmatch(r"[\u3400-\u9fff]{2,22}",formula) and formula not in {"不详","未记录","无方","自拟方"}:
            formulas[label][formula] += 1
    top = {}
    for (chief, label), count in duplicates.items():
        top[chief] = max(top.get(chief, 0), count)
    raw["chief_ceiling"] = sum(top.values())/len(cases)
    raw["cough_labels"] = sum(k=="咳嗽" for k,_ in duplicates)
    counts = Counter(r[3] for r in splits["train"])
    labels = sorted(k for k,n in counts.items() if n>=10)
    vocab = {c:i+2 for i,c in enumerate(sorted(set("".join(r[2] for r in splits["train"]))))}
    for name, rows in splits.items():
        raw[name] = len(rows)
        save(name+".json", rows)
    stats = dict(raw, classes=len(labels), supervised=sum(counts[k] for k in labels))
    print(stats, flush=True)
    save("meta.json", dict(labels=labels, vocab=vocab, stats=stats))
    save("formulas.json", {k:dict(total=counts[k], forms=[(f,n) for f,n in formulas[k].most_common(3) if n>=3])
                           for k in labels})
    return splits, labels, vocab


def train(use_grams=False):
    torch.set_num_threads(5)
    torch.manual_seed(2026)
    if use_grams:
        splits = {k:json.loads((ROOT/(k+".json")).read_text(encoding="utf8")) for k in ("train","validation")}
        labels = json.loads((ROOT/"meta.json").read_text(encoding="utf8"))["labels"]
        counts = Counter(g for r in splits["train"] for g in grams(r[2]))
        vocab = {g:i+1 for i,(g,n) in enumerate(counts.most_common(80000)) if n>=6}
        save("grams.json", vocab)
    else:
        splits, labels, vocab = prepare()
    encoder = encode_grams if use_grams else encode
    index = {k:i for i,k in enumerate(labels)}
    device = "cuda" if torch.cuda.is_available() else "cpu"

    def tensors(rows):
        return [torch.tensor(np.array([encoder(r[j],vocab) for r in rows],dtype=np.int32),device=device)
                for j in (1,2)] + [torch.tensor([index.get(r[3],-1) for r in rows],device=device)]

    chief, full, y = tensors([r for r in splits["train"] if r[3] in index])
    vc,vf,vy = tensors(splits["validation"])
    net = (GramNet if use_grams else TextCNN)(len(vocab)+2,len(labels)).to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=.003, fused=device=="cuda")
    schedule = torch.optim.lr_scheduler.OneCycleLR(opt,.025 if use_grams else .003,epochs=10,steps_per_epoch=(len(y)+511)//512,pct_start=.12)
    best = -1
    history = []
    start = time.monotonic()
    for epoch in range(10):
        net.train()
        for ids in torch.randperm(len(y),device=device).split(512):
            x = torch.where(torch.rand(len(ids),1,device=device)<.18,chief[ids],full[ids])
            opt.zero_grad(set_to_none=True)
            with torch.autocast(device,dtype=torch.bfloat16,enabled=device=="cuda"):
                loss = torch.nn.functional.cross_entropy(net(x), y[ids], label_smoothing=.03)
            loss.backward()
            opt.step()
            schedule.step()
        net.eval()
        with torch.no_grad():
            scores = [float((torch.cat([net(x) for x in inputs.split(512)]).argmax(1)==vy).float().mean())
                      for inputs in (vf,vc)]
        print(epoch+1, scores, round(time.monotonic()-start),flush=True)
        history.append(scores)
        if sum(scores)>best:
            save_model(net,str(ROOT/("grams.safetensors" if use_grams else "cnn.safetensors")))
            best=sum(scores)
        save("gram_history.json" if use_grams else "history.json", history)


if __name__=="__main__":
    train("--grams" in sys.argv)
