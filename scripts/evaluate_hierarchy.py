"""Evaluate the exact default route, including errors in the first stage."""
import torch
from train_hierarchy import OUT, EXPERIMENTS, read, prepare, labels, vocab, groups, index, TextCNN, device, predict, save
from safetensors.torch import load_model


def measure(scores, truth):
    top = scores.topk(3,2).indices
    return [dict(correct=int(t[:,0].eq(truth).sum()),top3=int(t.eq(truth[:,None]).any(1).sum())) for t in top]


def run():
    net = TextCNN(len(vocab)+2,len(groups)).to(device)
    load_model(net,str(OUT/"coarse.safetensors"))
    parents = torch.tensor(index)
    report = {}
    for split in ("validation","test"):
        data = prepare(split)
        coarse = predict(net,data).cpu()
        y = data[2].cpu()
        rows = read(split+".json")
        gold = torch.tensor([labels.index(r[3]) if r[3] in labels else -1 for r in rows])
        path = EXPERIMENTS/(split+".pt")
        if path.exists():
            scores = torch.load(path,map_location="cpu",weights_only=True)
        else:
            from train_scopes import baseline
            scores = baseline(rows)
        allowed = parents==coarse.argmax(2).unsqueeze(2)
        # Pad a group of two with an impossible third label.
        gated = scores.masked_fill(~allowed,-1)
        gated = torch.cat([gated,torch.zeros_like(gated[:,:,:1])],2)
        mass = scores @ torch.nn.functional.one_hot(parents).float()
        def joint(weight):
            return scores * ((1-weight)+weight*coarse[:,:,parents]/mass[:,:,parents].clamp_min(1e-12))
        if split=="validation":
            trials = {w:measure(joint(w),gold) for w in (.05,.1,.2,.35,.5,.75,1.)}
            print(trials)
            weight = max(trials,key=lambda w:sum(r["correct"] for r in trials[w]))
            report["weight"] = weight
        report[split] = dict(n=len(rows),coarse=measure(coarse,y),fine=measure(gated,gold),
                             original=measure(scores,gold),joint=measure(joint(weight),gold))
        print(split,report[split])
    save(OUT/"evaluation.json",report)


if __name__=="__main__":
    run()
