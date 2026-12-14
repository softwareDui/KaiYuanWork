"""Check deployed checkpoint end to end on the original holdout."""
from pathlib import Path
import sys
import torch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from medical_app.prediction.text import read, clean
from medical_app.prediction.syndrome import hierarchy, predict_syndrome
from medical_app.prediction.models.syndrome_groups import parent


@torch.inference_mode()
def run():
    net,tok,labels,names,parents,_ = hierarchy()
    assert len(set(labels))==438
    assert [parent(k) for k in labels]==[names[i] for i in parents]
    rows = read("test.json")
    gold = torch.tensor([labels.index(r[3]) if r[3] in labels else -1 for r in rows])
    targets = parents[gold].masked_fill(gold<0,-1)
    outputs = []
    for start in range(0,len(rows),128):
        texts = [clean(r[2]) for r in rows[start:start+128]]
        inputs = tok(texts,padding=True,truncation=True,max_length=96,return_tensors="pt")
        outputs.append(net(**inputs.to(next(net.parameters()).device)))
    for j,y in enumerate((targets,gold)):
        top = torch.cat([o[j] for o in outputs]).cpu().topk(3).indices
        hits = int(top[:,0].eq(y).sum())
        print(j,hits,len(y),hits/len(y),int(top.eq(y[:,None]).any(1).sum()))
    assert hits>=.2*len(y)
    r = predict_syndrome("咳嗽有痰白痰鼻塞气喘")
    for g in r["groups"]:
        assert g["cases"] and all(parent(c["label"])==g["name"] for c in g["cases"])
        assert all(c["group"]==g["name"] for c in g["candidates"])
    for k in r["candidates"]:
        assert all(c["label"]==k["name"] for c in k["cases"])
    print("case mappings verified")


if __name__=="__main__":
    run()
