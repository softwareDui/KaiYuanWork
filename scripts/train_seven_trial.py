"""Train seven-way Transformer challengers without touching production."""
from pathlib import Path
import json
import sys
import time
import torch
from transformers import BertConfig, BertForSequenceClassification, BertTokenizerFast, get_linear_schedule_with_warmup
from train_top7 import OUT as BASE
from medical_app.prediction.text import read, clean

LAB = BASE.parent / "top7_trials"


def write(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),"utf8")


def metrics(z, y):
    ids = z.topk(3,1).indices
    return [int(ids[:,0].eq(y).sum()),int(ids.eq(y[:,None]).any(1).sum())]


def counts(result):
    return [result[key][metric] for key in ("full","chief") for metric in ("correct","top3")]


def validation_rank(scores, baseline):
    delta = [v-b for v,b in zip(scores,counts(baseline["validation"]))]
    return (delta[0]>0 and min(delta)>=0, 3*delta[0]+sum(delta), min(delta))


def train(source, name, epochs, lr, batch, seed, rdrop=False):
    torch.manual_seed(seed)
    torch.set_num_threads(5)
    path = LAB / name
    path.mkdir(parents=True,exist_ok=False)
    baseline = json.loads((BASE/"evaluation.json").read_text("utf8"))
    labels = baseline["labels"]
    index = dict(zip(labels,range(7)))
    tok = BertTokenizerFast.from_pretrained(source,local_files_only=True)
    kwargs = dict(num_labels=7,label2id=index,id2label=dict(enumerate(labels)))
    if not (source/"model.safetensors").exists():
        state = torch.load(source/"pytorch_model.bin",map_location="cpu",weights_only=True)
        config = BertConfig.from_pretrained(source,local_files_only=True,**kwargs)
        model = BertForSequenceClassification.from_pretrained(None,config=config,state_dict=state)
        del state
    else:
        model = BertForSequenceClassification.from_pretrained(source,local_files_only=True,**kwargs)
    print(name,model.config.num_hidden_layers,flush=True)
    model.cuda()

    def pack(split):
        rows = [r for r in read(split+".json") if r[3] in index]
        x = [tok([clean(r[j]) for r in rows],max_length=96,padding="max_length",
                 truncation=True,return_tensors="pt",return_token_type_ids=False).input_ids.int().cuda() for j in (2,1)]
        return *x,torch.tensor([index[r[3]] for r in rows],device="cuda")

    full,chief,y = pack("train")
    vf,vc,vy = pack("validation")
    assert (len(y),len(vy))==(27269,1581)
    opt = torch.optim.AdamW([dict(params=model.bert.parameters(),lr=lr),
                             dict(params=model.classifier.parameters(),lr=.0004)],fused=True)
    if rdrop:
        opt.param_groups[1]["lr"] = lr*3
        average = torch.optim.swa_utils.AveragedModel(model,
            avg_fn=torch.optim.swa_utils.get_ema_avg_fn(.987))
        average.update_parameters(model)
    steps = epochs*((len(y)+batch-1)//batch)
    scheduler = get_linear_schedule_with_warmup(opt,int(.08*steps),steps)
    history = []
    start = time.monotonic()
    best = None

    def logits(x):
        return model(input_ids=x,attention_mask=x.ne(0)).logits

    for epoch in range(epochs):
        model.train()
        x = torch.where(torch.rand(len(y),1,device="cuda")<.20,chief,full)
        lengths = x.ne(0).sum(1)
        batches = (lengths+torch.rand(len(y),device="cuda")*6).argsort().split(batch)
        for step,i in enumerate(torch.randperm(len(batches)).tolist()):
            ids = batches[i]
            width = (int(lengths[ids].max())+7)//8*8
            opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda",dtype=torch.bfloat16):
                z = logits(x[ids,:width])
                loss = torch.nn.functional.cross_entropy(z,y[ids])
                if rdrop:
                    other = logits(x[ids,:width])
                    loss = (loss+torch.nn.functional.cross_entropy(other,y[ids]))/2
                    a,b = z.float().log_softmax(1),other.float().log_softmax(1)
                    loss = loss + .5*((a.exp()-b.exp())*(a-b)).sum(1).mean()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
            opt.step()
            scheduler.step()
            if rdrop:
                average.update_parameters(model)
            if step%150==0:
                print(epoch+1,step,round(loss.item(),4),round(time.monotonic()-start),flush=True)
        raw = model
        if rdrop:
            model = average.module
        model.eval()
        with torch.inference_mode():
            scores = sum([metrics(torch.cat([logits(b) for b in vx.split(batch)]),vy) for vx in (vf,vc)],[])
        history.append(scores)
        rank = validation_rank(scores,baseline)
        print("validation",epoch+1,scores,rank,round(time.monotonic()-start),flush=True)
        if best is None or rank>best:
            best = rank
            model.save_pretrained(path,safe_serialization=True)
            tok.save_pretrained(path)
            chosen = epoch+1
        write(path/"trial.json",dict(history=history,chosen=chosen,rank=best,seed=seed,batch=batch,lr=lr,rdrop=rdrop))
        model = raw


if __name__=="__main__":
    train(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]),float(sys.argv[4]),int(sys.argv[5]),int(sys.argv[6]),"--rdrop" in sys.argv)
