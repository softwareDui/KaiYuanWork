"""Syndrome classifier. Formula counts are separate from all model inputs."""
import re
import json
from functools import lru_cache
import unicodedata
from pathlib import Path
import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[1] / "data" / "syndrome"
LIMIT = 112


def grams(text):
    text = clean(text)[:LIMIT]
    return list(text) + [text[i:i+2] for i in range(len(text)-1)]


def encode_grams(text, vocab):
    ids = [vocab[g] for g in grams(text) if g in vocab]
    return ids + [0]*(2*LIMIT-len(ids))


class GramNet(nn.Module):
    def __init__(self, size, classes):
        super().__init__()
        self.emb = nn.EmbeddingBag(size, 192, mode="sum", padding_idx=0)
        self.head = nn.Sequential(nn.LayerNorm(192), nn.Dropout(.35), nn.Linear(192, classes))

    def forward(self, ids):
        return self.head(self.emb(ids))


def clean(text):
    text = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"[^\u3400-\u9fffa-z0-9]", "", text)


def encode(text, vocab):
    ids = [vocab.get(ch, 1) for ch in clean(text)[:LIMIT]]
    return ids + [0]*(LIMIT-len(ids))


class TextCNN(nn.Module):
    def __init__(self, vocab_size, classes):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, 96, padding_idx=0)
        self.conv = nn.Sequential(nn.Conv1d(96, 160, 3, padding=1), nn.BatchNorm1d(160),
                                  nn.GELU(), nn.Dropout(.15), nn.Conv1d(160, 160, 3, padding=1),
                                  nn.BatchNorm1d(160), nn.GELU())
        self.head = nn.Sequential(nn.BatchNorm1d(320), nn.Dropout(.4), nn.Linear(320, classes))

    def forward(self, ids):
        x = self.conv(self.emb(ids).transpose(1, 2))
        mask = ids.ne(0).unsqueeze(1)
        mean = (x*mask).sum(2)/mask.sum(2).clamp_min(1)
        return self.head(torch.cat([mean, (x*mask).amax(2)], 1))


def read(name):
    return json.loads((ROOT/name).read_text(encoding="utf8"))


class Ensemble:
    def __init__(self, names, device, build=False):
        from safetensors.torch import load_model, load_file
        meta = read("meta.json")
        self.labels = meta["labels"]
        self.device = device
        self.nets = {}
        for key, cls, encoder in [("cnn", TextCNN, encode), ("grams", GramNet, encode_grams)]:
            if key not in names:
                continue
            vocab = meta["vocab"] if key == "cnn" else read("grams.json")
            net = cls(len(vocab)+2, len(self.labels))
            load_model(net, str(ROOT/(key+".safetensors")))
            self.nets[key] = (net.eval().to(device), vocab, encoder)
        self.bert = None
        self.bank = None
        if "bert" in names or "knn" in names:
            from transformers import BertForSequenceClassification, BertTokenizerFast
            self.tok = BertTokenizerFast.from_pretrained(ROOT/"bert",local_files_only=True)
            self.bert = BertForSequenceClassification.from_pretrained(
                ROOT/"bert",local_files_only=True,use_safetensors=True).eval().to(device)
            if self.bert.config.label2id != {k:i for i,k in enumerate(self.labels)}:
                raise ValueError("Inconsistent syndrome labels")
            if "knn" in names and not build:
                self.bank = load_file(str(ROOT/"neighbors.safetensors"),device=device)

    def vector(self, texts):
        inputs = self.tok(texts, padding=True, pad_to_multiple_of=16, truncation=True, max_length=96,
                          return_tensors="pt").to(self.device)
        return self.bert.bert(**inputs).pooler_output

    def scores(self, texts):
        texts = [clean(t) for t in texts]
        result = {}
        for key, (net, vocab, encoder) in self.nets.items():
            ids = torch.tensor([encoder(t,vocab) for t in texts],device=self.device)
            result[key] = net(ids).softmax(1)
        if self.bert is not None:
            pooled = self.vector(texts)
            result["bert"] = self.bert.classifier(pooled).softmax(1)
            if self.bank is not None:
                v = nn.functional.normalize(pooled).to(self.bank["vectors"].dtype)
                sims, ids = (v @ self.bank["vectors"].T).topk(32)
                votes = (sims.float()/.025).softmax(1)
                result["knn"] = torch.zeros_like(result["bert"]).scatter_add_(
                    1, self.bank["labels"][ids], votes)
        return result


@lru_cache(maxsize=1)
def active():
    weights = read("selected.json")["weights"]
    return Ensemble(weights,"cuda" if torch.cuda.is_available() else "cpu"), weights, read("formulas.json")


EXPERIMENTS = ROOT.parent / "syndrome_experiments"


@lru_cache(maxsize=1)
def hierarchy():
    from safetensors.torch import load_model
    from transformers import BertConfig, BertTokenizerFast
    from .hierarchy_net import SyndromeTransformer
    path = EXPERIMENTS/"hierarchy"
    report = json.loads((path/"production.json").read_text("utf8"))
    config = BertConfig.from_json_file(str(path/"encoder.json"))
    labels = [config.id2label[i] for i in range(config.num_labels)]
    parents = torch.tensor([report["parents"][k] for k in labels])
    net = SyndromeTransformer(config,len(report["groups"]),report["strength"])
    load_model(net,str(path/"syndrome.safetensors"))
    tok = BertTokenizerFast.from_pretrained(path,local_files_only=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return net.eval().to(device),tok,labels,report["groups"],parents,read("formulas.json")


TOP7 = ROOT.parent / "syndrome_top7"


@lru_cache(maxsize=1)
def seven_model():
    from transformers import BertForSequenceClassification, BertTokenizerFast
    net = BertForSequenceClassification.from_pretrained(TOP7,local_files_only=True,use_safetensors=True)
    tok = BertTokenizerFast.from_pretrained(TOP7,local_files_only=True)
    labels = [net.config.id2label[i] for i in range(net.config.num_labels)]
    report = json.loads((TOP7/"evaluation.json").read_text("utf8"))
    if len(labels)!=7 or labels!=report["labels"]:
        raise ValueError("Inconsistent seven-class model")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return net.eval().to(device),tok,labels,report["temperature"],read("formulas.json")


@torch.inference_mode()
def predict_syndrome(text):
    from .inquiry import facets
    from .similar_cases import retrieve
    net,tok,labels,temperature,formulas = seven_model()
    inputs = tok([clean(text)],truncation=True,max_length=96,return_tensors="pt")
    logits = net(**inputs.to(next(net.parameters()).device)).logits
    scores = (logits[0]/temperature).softmax(0).cpu()
    candidates = []
    for i in scores.topk(3).indices.tolist():
        label = labels[i]
        stats = formulas[label]
        candidates.append(dict(name=label, tags=facets(label),score=float(scores[i]),total=stats["total"],
                               cases=[],formulas=[]))
    ready = retrieve(text,{item["name"]:item for item in candidates})
    return dict(candidates=candidates,labels=labels,casesReady=ready,
                modelVersion="bge-top7-v1",truncated=len(clean(text))>94,confidence=candidates[0]["score"],
                resultData=candidates[0]["name"],advice="仅在七种证型内比较，历史方剂仅供教学。")
