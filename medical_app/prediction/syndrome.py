"""Syndrome classifier. Formula counts are separate from all model inputs."""
import json
from functools import lru_cache
from medical_app.prediction.models.seven_models import DEFAULT, load_classifier, resolve
from .text import ROOT, clean, read
import torch
from torch import nn

LIMIT = 112


def grams(text):
    text = clean(text)[:LIMIT]
    return list(text) + [text[i:i+2] for i in range(len(text)-1)]


def encode_grams(text, vocab):
    ids = [vocab[g] for g in grams(text) if g in vocab]
    return ids + [0]*(2*LIMIT-len(ids))


class GramNet(nn.Module):
    # 实验分支将字符片段的向量求和，零号填充项不参与累加。
    def __init__(self, size, classes):
        super().__init__()
        self.emb = nn.EmbeddingBag(size, 192, mode="sum", padding_idx=0)
        self.head = nn.Sequential(nn.LayerNorm(192), nn.Dropout(.35), nn.Linear(192, classes))

    def forward(self, ids):
        return self.head(self.emb(ids))


def encode(text, vocab):
    ids = [vocab.get(ch, 1) for ch in clean(text)[:LIMIT]]
    return ids + [0]*(LIMIT-len(ids))


class TextCNN(nn.Module):
    # 卷积分支从连续字符提取局部特征，均值和最大值拼接后用于分类。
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
        # 掩码排除补齐的位置，空序列的分母至少为一，避免除零。
        mean = (x*mask).sum(2)/mask.sum(2).clamp_min(1)
        return self.head(torch.cat([mean, (x*mask).amax(2)], 1))


class Ensemble:
    # 实验集成器按配置加载各分支，七证页面使用独立的分类器入口。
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
            # 分类器和近邻检索共享同一份文本向量，避免重复运行编码器。
            pooled = self.vector(texts)
            result["bert"] = self.bert.classifier(pooled).softmax(1)
            if self.bank is not None:
                v = nn.functional.normalize(pooled).to(self.bank["vectors"].dtype)
                sims, ids = (v @ self.bank["vectors"].T).topk(32)
                # 相似度转换为近邻权重，同一类别的多条邻居会合并得票。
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
    from medical_app.prediction.models.hierarchy_net import SyndromeTransformer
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



# 仅缓存最近使用的一套七证模型，切换编号时重新加载权重。
@lru_cache(maxsize=1)
def seven_model(model_id=DEFAULT):
    net, tok, labels, temperature = load_classifier(resolve(model_id))
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return net.to(device),tok,labels,temperature,read("formulas.json")


# 对七个标签排序，随后为前三个候选分别补充相似医案。
@torch.inference_mode()
def predict_syndrome(text, model_id=DEFAULT):
    from medical_app.prediction.inquiry import facets
    from medical_app.prediction.similar_cases import retrieve
    net,tok,labels,temperature,formulas = seven_model(model_id)
    # 训练与推理共用清洗规则。96 个位置中预留两个特殊标记。
    normalized = clean(text)
    inputs = tok([normalized],truncation=True,max_length=96,return_tensors="pt")
    logits = net(**inputs.to(next(net.parameters()).device)).logits
    # 温度参数为正，缩放会改变分数的集中程度，但不会改变证型排名。
    scores = (logits[0]/temperature).softmax(0).cpu()
    candidates = []
    # 取最高的三个分数，按训练时的标签顺序将下标还原为证型名。
    for i in scores.topk(3).indices.tolist():
        label = labels[i]
        stats = formulas[label]
        candidates.append(dict(name=label, tags=facets(label),score=float(scores[i]),total=stats["total"],
                               cases=[],formulas=[]))
    # 候选排序完成后才检索历史医案，避免方剂信息参与预测。
    ready = retrieve(text,{item["name"]:item for item in candidates})
    return dict(candidates=candidates,labels=labels,casesReady=ready,
                modelVersion=model_id,truncated=len(normalized)>94,confidence=candidates[0]["score"],
                resultData=candidates[0]["name"],advice="仅在七种证型内比较，历史方剂仅供教学。")
