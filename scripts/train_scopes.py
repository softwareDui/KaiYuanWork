"""Fixed split experiments. Run training before --test."""
import sys
import json
from collections import Counter
from pathlib import Path

import torch
from safetensors.torch import save_model, load_model

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from medical_app.prediction.text import ROOT, read
from medical_app.prediction.syndrome import TextCNN, encode, active

OUT = ROOT.parent / "syndrome_experiments"
OUT.mkdir(exist_ok=True)
torch.set_num_threads(5)
device = "cuda" if torch.cuda.is_available() else "cpu"


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")


@torch.no_grad()
def baseline(rows):
    ensemble, weights, _ = active()
    result = []
    for j in (2, 1):
        chunks = []
        for start in range(0, len(rows), 160):
            parts = ensemble.scores([r[j] for r in rows[start:start+160]])
            chunks.append(sum(parts[k]*w for k,w in weights.items()).cpu())
        result.append(torch.cat(chunks))
    return torch.stack(result)


def scopes(train):
    from sklearn.feature_extraction.text import TfidfVectorizer
    import numpy as np
    counts = Counter(r[3] for r in train)
    names = sorted(counts, key=lambda k: (-counts[k], k))
    groups = {f"top{k}": names[:k] for k in (10,15,20)}
    # Greedy minimum cosine similarity of class centroids, training text only.
    pool = names[:50]
    rows = [r for r in train if r[3] in pool]
    x = TfidfVectorizer(analyzer="char", ngram_range=(1,2), min_df=8).fit_transform(r[2] for r in rows)
    y = np.array([r[3] for r in rows])
    means = np.vstack([np.asarray(x[y==k].mean(axis=0)) for k in pool])
    means /= np.linalg.norm(means,axis=1,keepdims=True)
    sim = means @ means.T
    ids = list(np.unravel_index(sim.argmin(),sim.shape))
    for n in (2,3,4,5):
        groups[f"contrast{n}"] = [pool[i] for i in ids]
        ids.append(sim[ids].max(axis=0).argmin())
    return groups


def tensors(rows, labels, vocab):
    return [torch.tensor([encode(r[j],vocab) for r in rows],device=device) for j in (2,1)] + [
        torch.tensor([labels.index(r[3]) if r[3] in labels else -1 for r in rows],device=device)]


@torch.no_grad()
def predict(net, inputs):
    net.eval()
    return torch.stack([torch.cat([net(batch) for batch in x.split(384)]).softmax(1) for x in inputs[:2]])


def fit(path, labels, train, valid, vocab):
    torch.manual_seed(2026)
    rows = [r for r in train if r[3] in labels]
    full, chief, y = tensors(rows,labels,vocab)
    val = tensors([r for r in valid if r[3] in labels],labels,vocab)
    net = TextCNN(len(vocab)+2,len(labels)).to(device)
    original = active()[0].nets["cnn"][0]
    net.emb.load_state_dict(original.emb.state_dict())
    net.conv.load_state_dict(original.conv.state_dict())
    opt = torch.optim.AdamW(net.parameters(),lr=.001)
    history = []
    best = -1
    for epoch in range(6):
        net.train()
        for ids in torch.randperm(len(y),device=device).split(384):
            x = torch.where(torch.rand(len(ids),1,device=device)<.2,chief[ids],full[ids])
            opt.zero_grad(set_to_none=True)
            with torch.autocast(device,dtype=torch.bfloat16,enabled=device=="cuda"):
                loss = torch.nn.functional.cross_entropy(net(x),y[ids],label_smoothing=.03)
            loss.backward()
            opt.step()
        hits = (predict(net,val).argmax(2)==val[2]).sum(1).tolist()
        history.append(hits)
        if sum(hits)>best:
            best = sum(hits)
            chosen = epoch+1
            save_model(net,str(path/"cnn.safetensors"))
    save(path/"config.json",dict(labels=labels,train=len(rows),history=history,epoch=chosen))
    print(path.name, labels, len(rows),history)
    

if __name__=="__main__":
    test = "--test" in sys.argv
    split = "test" if test else "validation"
    rows = read(split+".json")
    base = baseline(rows)
    print("base", split, base.shape)
    if not test:
        train = read("train.json")
        groups = scopes(train)
        save(OUT/"groups.json",groups)
        for key, labels in groups.items():
            path = OUT/key
            path.mkdir(exist_ok=True)
            fit(path,labels,train,rows,read("meta.json")["vocab"])
    torch.save(base, OUT/(split+".pt"))
