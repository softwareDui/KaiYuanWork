"""Compare unrestricted, masked and dedicated predictions within each fixed scope."""
import json
import sys
import torch
from train_scopes import OUT, read, TextCNN, device, tensors, predict, load_model, save


def metrics(scores, y, labels):
    k = len(labels)
    top = scores.topk(min(k,3),1).indices
    pred = top[:,0]
    matrix = torch.bincount(y*(k+1)+pred,minlength=k*(k+1)).reshape(k,k+1)
    tp = matrix.diag()
    return dict(n=len(y), correct=int(tp.sum()), accuracy=float(tp.sum()/len(y)),
                top3=float((top==y[:,None]).any(1).float().mean()) if k>=3 else None,
                macroF1=float((2*tp/(matrix.sum(1)+matrix.sum(0)[:k]).clamp_min(1)).mean()),
                recall=(tp/matrix.sum(1).clamp_min(1)).tolist(), confusion=matrix.tolist())


def evaluate(split):
    rows = read(split+".json")
    meta = read("meta.json")
    vocab = meta["vocab"]
    base = torch.load(OUT/(split+".pt"),map_location="cpu",weights_only=True)
    for key, labels in json.loads((OUT/"groups.json").read_text("utf8")).items():
        path = OUT/key
        inputs = tensors(rows,labels,vocab)
        y = inputs[2].cpu()
        inside = y>=0
        net = TextCNN(len(vocab)+2,len(labels)).to(device)
        load_model(net,str(path/"cnn.safetensors"))
        cnn = predict(net,inputs).cpu()
        ids = [meta["labels"].index(k) for k in labels]
        lookup = torch.full((len(meta["labels"]),),len(labels))
        lookup[ids] = torch.arange(len(labels))
        report = dict(labels=labels,total=len(rows),coverage=float(inside.float().mean()))
        for j,name in enumerate(("full","chief")):
            raw = base[j,inside]
            ranks = lookup[raw.topk(3,1).indices]
            # Preserve the original top three even when multiple labels fall outside.
            direct = metrics(torch.nn.functional.one_hot(ranks[:,0],len(labels)+1).float(),y[inside],labels)
            direct["top3"] = float((ranks==y[inside,None]).any(1).float().mean())
            masked = metrics(raw[:,ids],y[inside],labels)
            special = metrics(cnn[j,inside],y[inside],labels)
            report[name] = dict(original=direct,masked=masked,cnn=special,
                                outside=int((~inside).sum()),
                                outside_score_ge_95=int((cnn[j,~inside].amax(1)>=.95).sum()),
                                all_accuracy=special["correct"]/len(rows))
            print(key,name,len(raw),*[round(m["accuracy"]*100,2) for m in (direct,masked,special)],
                  round(special["macroF1"],3),special["top3"])
        save(path/(split+".json"),report)


if __name__=="__main__":
    evaluate("test" if "--test" in sys.argv else "validation")
