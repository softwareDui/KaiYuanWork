"""Fine-tune the local BGE Chinese 4-layer encoder for syndrome classification."""
import json
from pathlib import Path
import sys
import time
import torch
from transformers import BertForSequenceClassification, BertTokenizerFast, get_linear_schedule_with_warmup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from medical_app.prediction.text import ROOT
from collections import Counter

OUT = ROOT.parent / "syndrome_top7"


def save(name, value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding="utf8")


def run(source):
    torch.manual_seed(42)
    torch.set_num_threads(5)
    OUT.mkdir(exist_ok=True)
    counts = Counter(r[3] for r in json.loads((ROOT/"train.json").read_text("utf8")))
    labels = sorted(counts,key=lambda k:(-counts[k],k))[:7]
    save("counts.json",{k:counts[k] for k in labels})
    print(labels,sum(counts[k] for k in labels))
    index = {k:i for i,k in enumerate(labels)}
    tokenizer = BertTokenizerFast.from_pretrained(source,local_files_only=True)
    model = BertForSequenceClassification.from_pretrained(source,local_files_only=True,
        num_labels=len(labels),label2id=index,id2label=dict(enumerate(labels))).cuda()
    def data(split, j):
        rows = json.loads((ROOT/(split+".json")).read_text(encoding="utf8"))
        rows = [r for r in rows if r[3] in index]
        pack = tokenizer([r[j] for r in rows],max_length=96,padding="max_length",
                         truncation=True,return_tensors="pt",return_token_type_ids=False)
        return pack.input_ids.int().cuda(),torch.tensor([index.get(r[3],-1) for r in rows],device="cuda")

    full, y = data("train",2)
    chief, _ = data("train",1)
    val = [data("validation",j) for j in (2,1)]
    batch = 128
    epochs = 6
    opt = torch.optim.AdamW([dict(params=model.bert.parameters(),lr=5e-5),
                             dict(params=model.classifier.parameters(),lr=.001)],fused=True)
    steps = epochs*((len(y)+batch-1)//batch)
    scheduler = get_linear_schedule_with_warmup(opt,80,steps)
    best = -1
    history = []
    start = time.monotonic()

    def logits(x):
        return model(input_ids=x,attention_mask=x.ne(0)).logits

    for epoch in range(epochs):
        model.train()
        x = torch.where(torch.rand(len(y),1,device="cuda")<.17,chief,full)
        lengths = (x!=0).sum(1)
        batches = (lengths+torch.rand(len(y),device="cuda")*10).argsort().split(batch)
        for step,i in enumerate(torch.randperm(len(batches)).tolist()):
            ids = batches[i]
            size = (int(lengths[ids].max())+7)//8*8
            opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda",dtype=torch.bfloat16):
                loss = torch.nn.functional.cross_entropy(logits(x[ids,:size]),y[ids])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
            opt.step()
            scheduler.step()
            if step%200==0:
                print(epoch+1,step,round(loss.item(),4),round(time.monotonic()-start),flush=True)
        model.eval()
        with torch.no_grad():
            scores = [float((torch.cat([logits(b) for b in vx.split(batch)]).argmax(1)==vy).float().mean())
                      for vx,vy in val]
        print(epoch+1,scores,round(time.monotonic()-start),flush=True)
        history.append(scores)
        if scores[0]>best:
            best = scores[0]
            model.save_pretrained(OUT,safe_serialization=True)
            tokenizer.save_pretrained(OUT)
        save("bert_history.json",history)


if __name__=="__main__":
    run(sys.argv[1])
