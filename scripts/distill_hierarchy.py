"""Distill the old ensemble on unlabeled records outside held-out complaint groups."""
import json
import torch
from torch.nn.functional import cross_entropy
from train_hierarchy import OUT, labels, groups, read, index, device, save, save_model
from train_hierarchy_adapter import extract, HierarchicalAdapter
from medical_app.prediction.text import clean
from medical_app.prediction.syndrome import active, encode, encode_grams
from medical_app.collection.source import DATASET


@torch.no_grad()
def auxiliary(model,weights):
    blocked = {t for split in ("validation","test") for row in read(split+".json") for t in row[1:3]}
    texts = set()
    for file in DATASET.glob("*.jsonl"):
        for line in file.open(encoding="utf8"):
            row = json.loads(line)
            if row["syndrome"].strip():
                continue
            text = clean(row["content"])
            if len(text)>=4 and text not in blocked and clean(row["chief_complaint"]) not in blocked:
                texts.add(text)
    texts = sorted(texts,key=lambda t:(len(t),t))
    features,soft = [],[]
    for start in range(0,len(texts),192):
        batch = texts[start:start+192]
        with torch.autocast(device,dtype=torch.bfloat16,enabled=device=="cuda"):
            x = model.vector(batch).float()
        features.append(x)
        scores = weights["bert"]*model.bert.classifier(x).softmax(1)
        for key,(net,vocab,encoder) in model.nets.items():
            ids = torch.tensor([encoder(t,vocab) for t in batch],device=device)
            scores += weights[key]*net(ids).softmax(1)
        soft.append(scores)
        if start%19200==0:
            print("teacher",start,len(texts),flush=True)
    return torch.cat(features),torch.cat(soft)


def run():
    torch.manual_seed(42)
    model,w,_ = active()
    model.bert.requires_grad_(False)
    u,soft = auxiliary(model,w)
    x,y = extract(model,"train")
    v,t = extract(model,"validation")
    parents = torch.tensor(index,device=device)
    matrix = torch.nn.functional.one_hot(parents).float()
    target = parents[t].masked_fill(t<0,-1)
    net = HierarchicalAdapter(x.size(-1),len(groups),len(labels)).to(device)
    opt = torch.optim.AdamW(net.parameters(),lr=.001)
    best = (-1,-1)
    history = []
    for epoch in range(10):
        net.train()
        for ids in torch.randperm(len(y),device=device).split(512):
            a = x[(torch.rand(len(ids),device=device)<.2).long(),ids]
            b = torch.randint(len(u),(len(ids),),device=device)
            z = torch.cat([a,u[b]])
            g,f = net(z,model.bert.classifier(z))
            g,ug = g.chunk(2)
            f,uf = f.chunk(2)
            gold = y[ids]
            group = parents[gold]
            local = f.masked_fill(parents!=group[:,None],-1e9)
            loss = cross_entropy(g,group)+cross_entropy(f,gold)+.5*cross_entropy(local,gold)
            loss += .7*(cross_entropy(ug,soft[b]@matrix)+cross_entropy(uf,soft[b]))
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            g,f = net(v,model.bert.classifier(v))
            hits = [(s.argmax(-1)==truth).sum(1).tolist() for s,truth in ((g,target),(f,t))]
            print(epoch,hits,flush=True)
            history.append(hits)
            rank = (hits[1][0],sum(hits[0]))
            if rank>best:
                best = rank
                save_model(net,str(OUT/"distilled.safetensors"))
    save(OUT/"distilled_history.json",dict(auxiliary=len(u),history=history))


if __name__=="__main__":
    run()
