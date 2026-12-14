"""Domain-adaptive masked language modelling on local medical narratives."""
import json
import random
import time
from collections import Counter
import torch
from transformers import BertForMaskedLM, BertTokenizerFast, get_linear_schedule_with_warmup
from train_prediction import ROOT, OUTPUT, load
from expand_tcm_training_set import description_group, rows, training_label
from prepare_tcm_dataset import NON_ALPHANUMERIC, normalized, ALIASES
from medical_app.collection.source import DATASET, verify

DEST = OUTPUT / "domain30k"


def prepare():
    verify(["collection_seed.jsonl", "collection_pool.jsonl"])
    train = load("prediction_train.jsonl")
    labels = {r["type"] for r in train}
    held = load("prediction_validation.jsonl") + load("prediction_test.jsonl")
    blocked = {description_group(r) for r in held}
    complaints = {NON_ALPHANUMERIC.sub("", normalized(r["chief_complaint"])) for r in held}
    assert not blocked.intersection(map(description_group, train))
    corpus = {description_group(r): r for r in train}
    original = set(corpus)
    candidates = {}
    conflicts = set()
    for file in ("collection_pool.jsonl", "collection_seed.jsonl"):
        for _, r in rows(DATASET / file):
            key = description_group(r)
            if key in blocked or key in original or not r["chief_complaint"]:
                continue
            if NON_ALPHANUMERIC.sub("", normalized(r["chief_complaint"])) in complaints:
                continue
            label = training_label(r)
            if key in candidates and candidates[key]["type"] != label:
                conflicts.add(key)
            if label in labels:
                candidates[key] = dict(r, type=label, aliases=ALIASES.get(label, []))
            elif r["western_diagnosis"]:
                conflicts.add(key)
            if len(corpus) < 30000 and len(key) >= 12:
                corpus.setdefault(key, r)
    extra = [r for k, r in candidates.items() if k not in conflicts]
    for r in extra:
        corpus[description_group(r)] = r
    required = {description_group(r) for r in extra} | original
    selected = [r for k,r in corpus.items() if k in required]
    selected += [r for k,r in corpus.items() if k not in required][:30000-len(selected)]
    assert len(selected) == 30000 and not {r["id"] for r in selected}.intersection(r["id"] for r in held)
    DEST.mkdir(exist_ok=True, parents=True)
    (DEST/"extra.json").write_text(json.dumps(extra, ensure_ascii=False), encoding="utf8")
    audit = dict(ids=[r["id"] for r in selected], supervised=len(train)+len(extra),
                 added=Counter(r["type"] for r in extra))
    (DEST/"audit.json").write_text(json.dumps(audit, ensure_ascii=False), encoding="utf8")
    print(len(selected), len(train), len(extra), audit["added"], flush=True)
    return [r["content"] for r in selected]


def adapt():
    torch.manual_seed(42)
    random.seed(42)
    torch.set_num_threads(6)
    texts = prepare()
    source = ROOT/"data"/"macbert-base"
    tok = BertTokenizerFast.from_pretrained(source, local_files_only=True)
    net, info = BertForMaskedLM.from_pretrained(source, local_files_only=True, output_loading_info=True)
    print("missing", info["missing_keys"], flush=True)
    net.bert.embeddings.requires_grad_(False)
    net.bert.encoder.layer[:8].requires_grad_(False)
    net.cuda().train()
    params = [p for p in net.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(params, lr=4e-5, fused=True)
    tokens = tok(texts, truncation=True, max_length=96)["input_ids"]
    tokens.sort(key=len)
    blocks = [tokens[i:i+48] for i in range(0,len(tokens),48)]
    random.shuffle(blocks)
    scheduler = get_linear_schedule_with_warmup(optimizer, 40, len(blocks))
    start = time.monotonic()
    losses = []
    for step, block in enumerate(blocks):
        batch = tok.pad({"input_ids":block}, padding=True, pad_to_multiple_of=8, return_tensors="pt").to("cuda")
        ids = batch.input_ids
        chosen = (torch.rand(ids.shape, device="cuda") < .15) & (ids > 102)
        gold = ids[chosen].clone()
        noise = torch.rand(ids.shape, device="cuda")
        ids[chosen & (noise < .8)] = tok.mask_token_id
        replace = chosen & (noise >= .8) & (noise < .9)
        ids[replace] = torch.randint_like(ids, high=len(tok))[replace]
        optimizer.zero_grad(set_to_none=True)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            hidden = net.bert(**batch).last_hidden_state[chosen]
            loss = torch.nn.functional.cross_entropy(net.cls(hidden), gold)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.)
        optimizer.step()
        scheduler.step()
        losses.append(loss.item())
        if step % 50 == 0:
            print(step, len(blocks), round(sum(losses[-50:])/len(losses[-50:]), 4),
                  round(time.monotonic()-start), flush=True)
    net.save_pretrained(DEST)
    tok.save_pretrained(DEST)
    (DEST/"loss.json").write_text(json.dumps(losses))


if __name__ == "__main__":
    adapt()
