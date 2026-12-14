"""Choose residual strength on validation only. Evaluate all records including unseen labels."""
import torch
from safetensors.torch import load_model
from train_hierarchy import OUT, labels, groups, index, device, Ensemble, save
from train_hierarchy_adapter import extract, HierarchicalAdapter
from evaluate_hierarchy import measure


@torch.no_grad()
def run():
    model = Ensemble(["bert"],device)
    net = HierarchicalAdapter(model.bert.config.hidden_size,len(groups),len(labels)).to(device)

    net.eval()
    parents = torch.tensor(index,device=device)
    report = dict(groups=groups,parents=dict(zip(labels,index)))
    for split in ("validation","test"):
        x,y = extract(model,split)
        original = model.bert.classifier(x)
        if split=="validation":
            trials = {}
            for key in ("adapter","distilled"):
                load_model(net,str(OUT/(key+".safetensors")))
                g,f = net(x,original)
                for w in (.05,.1,.15,.2,.3,.5,.75,1.):
                    trials[key,w] = measure(original.lerp(f,w),y)
            key,strength = max(trials,key=lambda k:(trials[k][0]["correct"],trials[k][1]["correct"]))
            report.update(strength=strength,head=key)
            print(key,strength)
            load_model(net,str(OUT/(key+".safetensors")))
        g,f = net(x,original)
        target = parents[y].masked_fill(y<0,-1)
        report[split] = dict(n=len(y),coarse=measure(g,target),fine=measure(original.lerp(f,strength),y),
                             base=measure(original,y))
        print(split,strength,report[split])
    from medical_app.prediction.models.hierarchy_net import SyndromeTransformer
    from safetensors.torch import save_model
    deployed = SyndromeTransformer(model.bert.config,len(groups),strength)
    deployed.encoder.load_state_dict(model.bert.bert.state_dict())
    deployed.linear.load_state_dict(model.bert.classifier.state_dict())
    deployed.adapter.load_state_dict(net.state_dict())
    model.bert.config.to_json_file(OUT/"encoder.json")
    model.tok.save_pretrained(OUT)
    save_model(deployed,str(OUT/"syndrome.safetensors"))
    save(OUT/"production.json",report)


if __name__=="__main__":
    run()
