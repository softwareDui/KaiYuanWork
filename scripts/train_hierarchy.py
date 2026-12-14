"""Train a first-stage TextCNN, then rank original labels within each parent."""
import sys
import json
from pathlib import Path
import torch
from safetensors.torch import save_model
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from medical_app.prediction.text import read
from medical_app.prediction.syndrome import EXPERIMENTS, TextCNN, Ensemble
from medical_app.prediction.models.syndrome_groups import parent
from train_scopes import tensors, predict, device, save

OUT = EXPERIMENTS/"hierarchy"
OUT.mkdir(exist_ok=True)
meta = read("meta.json")
labels, vocab = meta["labels"], meta["vocab"]
groups = sorted(set(map(parent,labels)))
index = [groups.index(parent(k)) for k in labels]


def prepare(split):
    return tensors([(*r[:3],parent(r[3]) if r[3] in labels else "") for r in read(split+".json")
                    if split!="train" or r[3] in labels],groups,vocab)


def train():
    torch.manual_seed(2026)
    x,c,y = prepare("train")
    valid = prepare("validation")
    net = TextCNN(len(vocab)+2,len(groups)).to(device)
    old = Ensemble(["cnn"],device).nets["cnn"][0]
    net.emb.load_state_dict(old.emb.state_dict())
    net.conv.load_state_dict(old.conv.state_dict())
    opt = torch.optim.AdamW(net.parameters(),lr=.0007)
    best = -1
    for epoch in range(5):
        net.train()
        for ids in torch.randperm(len(y),device=device).split(512):
            batch = torch.where(torch.rand(len(ids),1,device=device)<.2,c[ids],x[ids])
            opt.zero_grad(set_to_none=True)
            with torch.autocast(device,dtype=torch.bfloat16,enabled=device=="cuda"):
                loss = torch.nn.functional.cross_entropy(net(batch),y[ids],label_smoothing=.02)
            loss.backward()
            opt.step()
        hits = (predict(net,valid).argmax(2)==valid[2]).sum(1).tolist()
        print(epoch,hits,flush=True)
        if sum(hits)>best:
            best = sum(hits)
            save_model(net,str(OUT/"coarse.safetensors"))
            save(OUT/"config.json",dict(groups=groups,parents=dict(zip(labels,index)),epoch=epoch+1))


if __name__=="__main__":
    train()
