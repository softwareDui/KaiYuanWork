"""Train coarse and group-conditioned heads over frozen local Transformer features."""
import torch
from torch.nn.functional import cross_entropy
from train_hierarchy import OUT, labels, groups, read, index, Ensemble, device, save, save_model
from medical_app.prediction.models.hierarchy_net import HierarchicalAdapter


@torch.no_grad()
def extract(model,split):
    rows = [r for r in read(split+".json") if split!="train" or r[3] in labels]
    result = []
    for j in (2,1):
        order = sorted(range(len(rows)),key=lambda i:len(rows[i][j]))
        x = torch.empty(len(rows),model.bert.config.hidden_size,device=device)
        for start in range(0,len(rows),256):
            ix = order[start:start+256]
            with torch.autocast(device,dtype=torch.bfloat16,enabled=device=="cuda" and split=="train"):
                x[ix] = model.vector([rows[i][j] for i in ix]).float()
            if start%25600==0:
                print(split,j,start,flush=True)
        result.append(x)
    lookup = dict(zip(labels,range(len(labels))))
    return torch.stack(result),torch.tensor([lookup.get(r[3],-1) for r in rows],device=device)


def run():
    torch.manual_seed(42)
    model = Ensemble(["bert"],device)
    model.bert.requires_grad_(False)
    x,y = extract(model,"train")
    v,t = extract(model,"validation")
    parents = torch.tensor(index,device=device)
    target = parents[t].masked_fill(t<0,-1)
    net = HierarchicalAdapter(x.size(-1),len(groups),len(labels)).to(device)
    opt = torch.optim.AdamW(net.parameters(),lr=.001)
    best = -1
    history = []
    for epoch in range(10):
        net.train()
        for ids in torch.randperm(len(y),device=device).split(512):
            a = x[(torch.rand(len(ids),device=device)<.2).long(),ids]
            g,f = net(a,model.bert.classifier(a))
            gold = y[ids]
            group = parents[gold]
            local = f.masked_fill(parents!=group[:,None],-1e9)
            loss = cross_entropy(g,group)+cross_entropy(f,gold)+.5*cross_entropy(local,gold)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            g,f = net(v,model.bert.classifier(v))
            hits = [(s.argmax(-1)==truth).sum(1).tolist() for s,truth in ((g,target),(f,t))]
            print(epoch,hits,flush=True)
            history.append(hits)
            rank = sum(hits[0])+sum(hits[1])
            if rank>best:
                best = rank
                save_model(net,str(OUT/"adapter.safetensors"))
    save(OUT/"adapter_history.json",history)


if __name__=="__main__":
    run()

