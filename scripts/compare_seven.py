"""Compare seven-class runs on validation. Only the selected run sees test data."""
import json
import re
import sys
import torch
from train_seven_trial import BASE, LAB, write, read, clean, counts, validation_rank, BertForSequenceClassification, BertTokenizerFast


def passes(result, baseline):
    now,old = counts(result),counts(baseline)
    return now[0]>old[0] and all(a>=b for a,b in zip(now,old))


@torch.inference_mode()
def evaluate(names):
    torch.set_num_threads(5)
    baseline = json.loads((BASE/"evaluation.json").read_text("utf8"))
    trials = {name:json.loads((LAB/name/"trial.json").read_text("utf8")) for name in names}
    ranks = {key:validation_rank(trial["history"][trial["chosen"]-1],baseline)
             for key,trial in trials.items()}
    name = max(names,key=ranks.get)
    print("validation winner",name,trials[name])
    path = LAB/name
    model = BertForSequenceClassification.from_pretrained(path,local_files_only=True,use_safetensors=True).eval().cuda()
    tok = BertTokenizerFast.from_pretrained(path,local_files_only=True)
    labels = [model.config.id2label[i] for i in range(7)]
    assert labels==baseline["labels"]
    report = dict(labels=labels,model=name)

    def logits(texts):
        order = sorted(range(len(texts)),key=lambda i:len(texts[i]))
        z = torch.empty(len(texts),7)
        for start in range(0,len(texts),96):
            ids = order[start:start+96]
            batch = tok([clean(texts[i]) for i in ids],padding=True,max_length=96,
                        truncation=True,return_tensors="pt").to("cuda")
            z[ids] = model(**batch).logits.cpu()
        return z

    for split in ("validation","test"):
        rows = read(split+".json")
        y = torch.tensor([labels.index(r[3]) if r[3] in labels else -1 for r in rows])
        mask = y>=0
        report[split] = dict(total=len(rows),inside=int(mask.sum()))
        assert int(mask.sum())==baseline[split]["inside"]
        for j,key in ((2,"full"),(1,"chief")):
            z = logits([r[j] for r in rows])
            if split=="validation" and j==2:
                t = min([i/100 for i in range(30,301)],
                        key=lambda k:float(torch.nn.functional.cross_entropy(z[mask]/k,y[mask])))
                report["temperature"] = t
            scores,ids = (z/t).softmax(1).topk(3,1)
            correct = ids[:,0]==y
            high = scores[:,0]>=.95
            report[split][key] = dict(correct=int(correct.sum()),top3=int((ids==y[:,None]).any(1).sum()),
                high=int((high&mask).sum()),high_correct=int((high&correct).sum()),
                outside_high=int((high&~mask).sum()),mean_confidence=float(scores[mask,0].mean()))
        report[split]["passes"] = passes(report[split],baseline[split])
        print(split,report[split],flush=True)
    page = (BASE.parents[1]/"front-end-template-1-master/src/views/Pred.vue").read_text("utf8")
    demos = re.findall(r'title:"([^"]+)",text:"([^"]+)",label:"([^"]+)"',page)
    values,ids = (logits([d[1] for d in demos])/t).softmax(1).max(1)
    report["demo"] = {d[0]:dict(correct=labels[int(i)]==d[2],score=float(s)) for d,i,s in zip(demos,ids,values)}
    print(report["demo"])
    report["eligible"] = (all(report[s]["passes"] for s in ("validation","test"))
                          and len(demos)==7 and all(v["correct"] for v in report["demo"].values()))
    write(path/"evaluation.json",report)


if __name__=="__main__":
    evaluate(sys.argv[1:])
