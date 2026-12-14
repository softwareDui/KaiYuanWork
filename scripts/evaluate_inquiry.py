"""Offline replay of known affirmative terms, not a prospective interview."""
import sys,json,re
from pathlib import Path
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from medical_app.prediction.inquiry import questions
from medical_app.prediction.text import read, ROOT
from medical_app.prediction.syndrome import active


@torch.inference_mode()
def run():
    net,weights,_=active()
    rows=read("test.json")
    def classify(texts):
        outputs=[]
        for start in range(0,len(texts),192):
            parts=net.scores(texts[start:start+192])
            top=sum(parts[k]*w for k,w in weights.items()).topk(3).indices.tolist()
            outputs.extend([[net.labels[i] for i in ix] for ix in top])
        return outputs
    before=classify([r[1] for r in rows])
    extra=[]
    indices=[]
    for i,(_,chief,full,_) in enumerate(rows):
        qs=questions([dict(name=k) for k in before[i]],chief)[:3]
        history=full.removeprefix(chief)
        terms=[t for q in qs for t in q["options"] if t in history and
               not re.search("(?:无|否认|没有|未见|不).{0,6}"+t,history)]
        if terms:
            indices.append(i)
            extra.append("，".join([chief,*terms] if len(chief)<=60 else [*terms,chief]))
    after=before.copy()
    for i,values in zip(indices,classify(extra)):
        after[i]=values
    result=dict(total=len(rows), supplemented=len(extra))
    for name,outputs in [("before",before),("after",after)]:
        result[name]=dict(correct=sum(r[3]==p[0] for r,p in zip(rows,outputs)),
                          top3=sum(r[3] in p for r,p in zip(rows,outputs)))
    print(result)
    (ROOT/"inquiry_eval.json").write_text(json.dumps(result,indent=2))

if __name__=="__main__":
    run()
