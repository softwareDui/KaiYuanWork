"""Compare soft group reranking on validation. Only promote consistent gains."""
import sys,json
from pathlib import Path
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from medical_app.prediction.text import read, ROOT
from medical_app.prediction.syndrome import active
from medical_app.prediction.inquiry import facets

@torch.inference_mode()
def run():
    net,w,_=active()
    # Use the first explicit organ or pattern character as a reproducible grouping.
    groups=[(facets(label) or ["其他"])[0] for label in net.labels]
    names=sorted(set(groups))
    matrix=torch.tensor([[float(g==k) for k in names] for g in groups],device=net.device)
    report={}
    for split in ("validation","test"):
        rows=read(split+".json")
        gold=torch.tensor([net.labels.index(r[3]) if r[3] in net.labels else -1 for r in rows],device=net.device)
        scores=[]
        for j in [2,1]:
            pieces=[]
            for i in range(0,len(rows),192):
                parts=net.scores([r[j] for r in rows[i:i+192]])
                pieces.append(sum(parts[k]*v for k,v in w.items()))
            scores.append(torch.cat(pieces))
        def hits(a):
            return [int(((p*((p@matrix)@matrix.T).pow(a)).argmax(1)==gold).sum()) for p in scores]
        if split=="validation":
            trials={a:hits(a) for a in [0,.05,.1,.25,.5,1]}
            chosen=max((a for a,h in trials.items() if all(x>=b for x,b in zip(h,trials[0]))),key=lambda a:sum(trials[a]))
            report.update(validation=trials,chosen=chosen)
            print(report,flush=True)
            if not chosen:break
        else:
            report["test"]=hits(chosen)
    (ROOT/"hierarchy.json").write_text(json.dumps(report))

if __name__=="__main__":
    run()
