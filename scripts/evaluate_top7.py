"""Fit temperature on validation data and freeze it before evaluating test."""
from train_top7 import OUT,save,BertForSequenceClassification,BertTokenizerFast
from medical_app.prediction.text import read, clean
from medical_app.prediction.similar_cases import snippets
import torch


@torch.inference_mode()
def run():
    torch.set_num_threads(5)
    model = BertForSequenceClassification.from_pretrained(OUT,local_files_only=True).cuda().eval()
    tok = BertTokenizerFast.from_pretrained(OUT,local_files_only=True)
    labels = [model.config.id2label[i] for i in range(7)]
    report = dict(labels=labels)

    def logits(texts):
        result = []
        for start in range(0,len(texts),128):
            batch = tok([clean(t) for t in texts[start:start+128]],padding=True,max_length=96,
                        truncation=True,return_tensors="pt").to("cuda")
            result.append(model(**batch).logits.cpu())
        return torch.cat(result)

    for split in ("validation","test"):
        rows = read(split+".json")
        y = torch.tensor([labels.index(r[3]) if r[3] in labels else -1 for r in rows])
        mask = y>=0
        report[split] = dict(total=len(rows),inside=int(mask.sum()))
        for j,key in ((2,"full"),(1,"chief")):
            z = logits([r[j] for r in rows])
            if split=="validation" and j==2:
                t = min([i/100 for i in range(30,301)],
                        key=lambda k:float(torch.nn.functional.cross_entropy(z[mask]/k,y[mask])))
                report["temperature"] = t
            scores,ids = (z/t).softmax(1).topk(3,1)
            correct = ids[:,0]==y
            high = scores[:,0]>=.95
            result = dict(correct=int(correct.sum()),top3=int((ids==y[:,None]).any(1).sum()),
                          high=int((high&mask).sum()),high_correct=int((high&correct).sum()),
                          outside_high=int((high&~mask).sum()),mean_confidence=float(scores[mask,0].mean()))
            report[split][key] = result
        print(split,t,report[split])
        if split=="validation":
            # Inspect only allowlisted symptom terms for possible classroom examples.
            texts = ["，".join(snippets(r[2])) for r in rows if r[3] in labels]
            pred = (logits(texts)/t).softmax(1)
            for i,label in enumerate(labels):
                options = [k for k in pred[:,i].argsort(descending=True).tolist()
                           if y[mask][k]==i and pred[k].argmax()==i and texts[k].count("，")>=2]
                print(label,[(round(float(pred[k,i]),4),texts[k]) for k in options[:2]])
    save("evaluation.json",report)


if __name__=="__main__":
    run()
