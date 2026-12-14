"""Use validation only for model selection. Retain unsupported test labels as errors."""
from itertools import product
from pathlib import Path
import sys
import torch
from safetensors.torch import save_file
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from medical_app.prediction.text import ROOT, read
from medical_app.prediction.syndrome import Ensemble
from train_syndrome import save

NAMES = ["cnn","grams","bert","knn"]


def batches(rows):
    for start in range(0, len(rows), 192):
        yield rows[start:start+192]


def fit_bank(net, index, rows):
    rows = sorted([r for r in rows if r[3] in index], key=lambda r:len(r[2]))
    vectors = []
    for step,batch in enumerate(batches(rows)):
        features = net.vector([r[2] for r in batch])
        vectors.append(torch.nn.functional.normalize(features).half().cpu())
        if step % 100 == 0:
            torch.cuda.empty_cache()
            print("index",step,torch.cuda.memory_allocated(),flush=True)
    net.bank = {"vectors":torch.cat(vectors).to(net.device),
                "labels":torch.tensor([index[r[3]] for r in rows],device=net.device)}
    save_file(net.bank,str(ROOT/"neighbors.safetensors"))
    print("retrieval index",len(rows),flush=True)


def evaluate(scores, gold):
    top = scores.topk(3,dim=1)
    correct = top.indices[:,0]==gold
    confident = top.values[:,0]>=.95
    return dict(n=len(gold), correct=int(correct.sum()), accuracy=float(correct.float().mean()),
                top3=float((top.indices==gold[:,None]).any(1).float().mean()),
                score_ge_95=int(confident.sum()), correct_ge_95=int((correct & confident).sum()),
                unsupported=int((gold<0).sum()))


def choose(predictions, gold):
    best = (-1,-1,-1)
    for counts in product(range(11),repeat=4):
        if sum(counts)!=10:
            continue
        weights = {k:c/10 for k,c in zip(NAMES,counts) if c}
        combined = sum(predictions[k]*w for k,w in weights.items())
        hits = (combined.argmax(1)==gold).reshape(2,-1).sum(1)
        rank = (int(hits.sum()),int(hits[1]),-len(weights))
        if rank>best:
            best, chosen = rank,weights
    print("selected",chosen,best,flush=True)
    return chosen


@torch.inference_mode()
def run():
    torch.set_num_threads(5)
    net = Ensemble(NAMES,"cuda",build=True)
    index = {k:i for i,k in enumerate(net.labels)}
    train = read("train.json")
    held = [read("validation.json"),read("test.json")]
    known = set()
    for rows in [train,*held]:
        inputs = {v for r in rows for v in r[:3]}
        if known.intersection(inputs):
            raise ValueError("Repeated ID, complaint or narrative across splits")
        known.update(inputs)
    fit_bank(net,index,train)
    report = {"dataset":read("meta.json")["stats"]}
    for split,rows in zip(("validation","test"),held):
        gold = torch.tensor([index.get(r[3],-1) for r in rows]*2,device=net.device)
        predictions = {k:[] for k in NAMES}
        for j in (2,1):
            for batch in batches(rows):
                for k,scores in net.scores([r[j] for r in batch]).items():
                    predictions[k].append(scores)
        predictions = {k:torch.cat(v) for k,v in predictions.items()}
        if split=="validation":
            weights = choose(predictions,gold)
        predictions["selected"] = sum(predictions[k]*w for k,w in weights.items())
        for key, sl in [(split,slice(0,len(rows))), (split+"_chief",slice(len(rows),None))]:
            report[key] = {k:evaluate(s[sl],gold[sl]) for k,s in predictions.items()}
            print(key,report[key]["selected"],flush=True)
    report["weights"] = weights
    save("evaluation.json",report)
    save("selected.json",{"weights":weights})


if __name__=="__main__":
    run()
