"""Fine-tune the last four layers of ZY-BERT. Cache frozen activations locally."""
import json,time,sys,tempfile
from pathlib import Path
import torch
from train_seven_trial import (LAB,BASE,read,clean,write,metrics,validation_rank,BertConfig,BertTokenizerFast,
                               BertForSequenceClassification,get_linear_schedule_with_warmup)


def run(name):
    torch.manual_seed(42)
    torch.set_num_threads(4)
    path = LAB/name
    source = LAB/"zybase"
    baseline = json.loads((BASE/"evaluation.json").read_text("utf8"))
    labels = baseline["labels"]
    index = dict(zip(labels,range(7)))
    tok = BertTokenizerFast.from_pretrained(source,local_files_only=True)
    config = BertConfig.from_pretrained(source,local_files_only=True,num_labels=7,
        label2id=index,id2label=dict(enumerate(labels)),pad_token_id=tok.pad_token_id)
    state = torch.load(source/"pytorch_model.bin",map_location="cpu",weights_only=True)
    net,info = BertForSequenceClassification.from_pretrained(None,config=config,state_dict=state,output_loading_info=True)
    del state
    print("new parameters",info["missing_keys"])
    assert all("pooler" in k or "classifier" in k for k in info["missing_keys"])
    path.mkdir(exist_ok=False)
    net.cuda().eval()
    bert = net.bert
    bert.embeddings.requires_grad_(False)
    blocks = bert.encoder.layer
    blocks[:-4].requires_grad_(False)
    batch = 64
    start = time.monotonic()

    def mask(ids):
        return bert.get_extended_attention_mask(ids.ne(tok.pad_token_id),ids.shape)

    @torch.no_grad()
    def cache(split):
        rows = [r for r in read(split+".json") if r[3] in index]
        examples = [(r[j],index[r[3]]) for r in rows for j in (2,1)
                    if j==2 or split=="validation" or torch.rand(1).item()<.25]
        if split=="train":
            examples.sort(key=lambda e:len(e[0]))
        files = []
        for i in range(0,len(examples),batch):
            ex = examples[i:i+batch]
            ids = tok([clean(e[0]) for e in ex],max_length=96,padding=True,truncation=True,
                      pad_to_multiple_of=8,return_tensors="pt").input_ids.cuda()
            att = mask(ids)
            with torch.autocast("cuda",dtype=torch.bfloat16):
                h = bert.embeddings(input_ids=ids)
                for layer in blocks[:-4]:
                    h = layer(h,attention_mask=att)[0]
            file = Path(folder)/f"{split}{i}.pt"
            torch.save((h.half().cpu(),ids.cpu(),torch.tensor([e[1] for e in ex])),file)
            files.append(file)
            if i%(batch*100)==0:
                print(split,i,len(examples),round(time.monotonic()-start))
        return files

    def batch_logits(file):
        x,ids,y = torch.load(file,map_location="cuda",weights_only=True)
        h = x.float()
        att = mask(ids)
        for layer in blocks[-4:]:
            h = layer(h,attention_mask=att)[0]
        return net.classifier(net.dropout(bert.pooler(h))),y

    with tempfile.TemporaryDirectory(dir=LAB) as folder:
        train = cache("train")
        val = cache("validation")
        opt = torch.optim.AdamW([dict(params=blocks[-4:].parameters(),lr=3e-5),
            dict(params=bert.pooler.parameters(),lr=.0002),dict(params=net.classifier.parameters(),lr=.0004)],fused=True)
        schedule = get_linear_schedule_with_warmup(opt,100,len(train)*4)
        best = None
        history = []
        for epoch in range(4):
            net.train()
            for step,i in enumerate(torch.randperm(len(train)).tolist()):
                opt.zero_grad(set_to_none=True)
                with torch.autocast("cuda",dtype=torch.bfloat16):
                    z,y = batch_logits(train[i])
                    loss = torch.nn.functional.cross_entropy(z,y)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
                opt.step()
                schedule.step()
                if step%200==0:
                    print(epoch+1,step,float(loss),round(time.monotonic()-start))
            net.eval()
            with torch.no_grad():
                z,y = [torch.cat(t) for t in zip(*(batch_logits(file) for file in val))]
                scores = metrics(z[::2],y[::2])+metrics(z[1::2],y[1::2])
            rank = validation_rank(scores,baseline)
            print("validation",epoch+1,scores,rank,round(time.monotonic()-start))
            history.append(scores)
            if best is None or rank>best:
                best = rank
                net.save_pretrained(path,safe_serialization=True)
                tok.save_pretrained(path)
                chosen = epoch+1
            write(path/"trial.json",dict(history=history,chosen=chosen,rank=best))


if __name__=="__main__":
    run(sys.argv[1])
