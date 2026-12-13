"""Interpolate related BGE checkpoints into a single network using validation only."""
import json
from train_seven_trial import BASE,LAB,read,clean,metrics,validation_rank,write,BertForSequenceClassification,BertTokenizerFast
import torch


@torch.inference_mode()
def run():
    baseline = json.loads((BASE/"evaluation.json").read_text("utf8"))
    path = LAB/"bge_interpolated"
    path.mkdir(exist_ok=False)
    labels = baseline["labels"]
    rows = [r for r in read("validation.json") if r[3] in labels]
    tok = BertTokenizerFast.from_pretrained(BASE,local_files_only=True)
    x = tok([clean(r[j]) for j in (2,1) for r in rows],max_length=96,padding="max_length",
            truncation=True,return_tensors="pt").input_ids.cuda()
    y = torch.tensor([labels.index(r[3]) for r in rows],device="cuda")
    model = BertForSequenceClassification.from_pretrained(BASE,local_files_only=True,use_safetensors=True).eval().cuda()
    other = BertForSequenceClassification.from_pretrained(LAB/"bge_rdrop",local_files_only=True,use_safetensors=True)
    assert other.config.id2label==model.config.id2label
    old = {k:p.clone() for k,p in model.named_parameters()}
    new = {k:p.cuda() for k,p in other.named_parameters()}
    history = []
    best = None
    for i,w in enumerate((.25,.5,.75)):
        for k,p in model.named_parameters():
            p.copy_(old[k].lerp(new[k],w))
        a,b = torch.cat([model(input_ids=data,attention_mask=data.ne(0)).logits for data in x.split(128)]).chunk(2)
        scores = metrics(a,y)+metrics(b,y)
        history.append(scores)
        rank = validation_rank(scores,baseline)
        print(w,scores,rank)
        if best is None or rank>best:
            best = rank
            chosen = i+1
            model.save_pretrained(path,safe_serialization=True)
            tok.save_pretrained(path)
    write(path/"trial.json",dict(history=history,chosen=chosen,rank=best,weight=chosen/4))


if __name__=="__main__":
    run()
