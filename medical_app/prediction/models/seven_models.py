"""Local seven-syndrome classifiers. Never execute model package code."""
import hashlib
import json
import re
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile, BadZipFile

from werkzeug.exceptions import BadRequest

from medical_app.common.paths import DATA

TOP7 = DATA / "syndrome_top7"
IMPORTED = DATA / "imported_seven"
DEFAULT = "bge-top7-v1"
BUILTINS = {
    DEFAULT: ("BGE-small", TOP7),
    "zybert": ("ZY-BERT", DATA / "top7_trials" / "zybert"),
    "macbert": ("MacBERT", DATA / "top7_trials" / "macbert"),
}
MIB = 1024 ** 2
LIMITS = {"config.json": 65536, "vocab.txt": MIB, "model.safetensors": 1300 * MIB}


def catalog():
    items = []
    for key, (name, path) in BUILTINS.items():
        if all((path / f).is_file() for f in LIMITS):
            config = json.loads((path / "config.json").read_text("utf8"))
            items.append(dict(id=key, name=name, layers=config["num_hidden_layers"]))
    # 只展示已完成安装并写入元数据的自定义模型。
    for info in sorted(IMPORTED.glob("user-*/info.json")):
        items.append(json.loads(info.read_text("utf8")))
    return items


def resolve(key):
    # 请求只能引用预置编号或已登记的模型目录，不能直接传入文件路径。
    if isinstance(key, str):
        if key in BUILTINS:
            return BUILTINS[key][1]
        if re.fullmatch(r"user-[0-9a-f]{16}", key) and (IMPORTED / key / "info.json").is_file():
            return IMPORTED / key
    raise BadRequest("模型不存在，请重新选择")


def load_classifier(path):
    import torch
    from safetensors.torch import load_model
    from transformers import BertConfig, BertForSequenceClassification, BertTokenizerFast

    # 默认模型的评估文件规定类别顺序，导入权重必须与这套映射一致。
    report = json.loads((TOP7 / "evaluation.json").read_text("utf8"))
    labels = report["labels"]
    cfg = json.loads((path / "config.json").read_text("utf8"))
    if (len(labels) != 7 or cfg.get("id2label") != {str(i): s for i, s in enumerate(labels)}
            or cfg.get("label2id") != {s: i for i, s in enumerate(labels)}):
        raise BadRequest("证型标签或顺序与系统七证不匹配")
    # 词表顺序决定每个字符对应的向量编号，相同的词表大小不足以保证兼容。
    if (path / "vocab.txt").read_text("utf8") != (TOP7 / "vocab.txt").read_text("utf8"):
        raise BadRequest("模型词表不匹配")
    # Only pass bounded, known architecture parameters to Transformers.
    dims = ("num_hidden_layers", "hidden_size", "num_attention_heads", "intermediate_size")
    sizes = tuple(cfg.get(k) for k in dims)
    fixed = dict(vocab_size=21128, max_position_embeddings=512, type_vocab_size=2,
                 pad_token_id=0, hidden_act="gelu", position_embedding_type="absolute",
                 layer_norm_eps=1e-12)
    if (cfg.get("model_type") != "bert" or cfg.get("architectures") != ["BertForSequenceClassification"]
            or sizes not in [(4, 512, 8, 2048), (12, 768, 12, 3072), (24, 1024, 16, 4096)]
            or any(cfg.get(k, v) != v for k, v in fixed.items())):
        raise BadRequest("只支持兼容的 4、12、24 层 BERT 七证分类模型")
    config = BertConfig(**fixed, **dict(zip(dims, sizes)), id2label=dict(enumerate(labels)),
                        label2id=cfg["label2id"])
    net = BertForSequenceClassification(config)
    # 严格核对权重名称和形状，避免缺失层以随机参数参与预测。
    load_model(net, str(path / "model.safetensors"), strict=True)
    tok = BertTokenizerFast.from_pretrained(TOP7, local_files_only=True)
    # 温度只适用于原评估模型，导入的模型保留自己的原始分数尺度。
    return net.eval(), tok, labels, report["temperature"] if path == TOP7 else 1.0


def copy_part(source, path, digest):
    remaining = LIMITS[path.name]
    with path.open("xb") as out:
        while chunk := source.read(MIB):
            remaining -= len(chunk)
            if remaining < 0:
                raise BadRequest("模型文件过大")
            out.write(chunk)
            if path.name == "model.safetensors":
                digest.update(chunk)


def unpack(files, path, digest):
    if len(files) == 1 and files[0].filename.lower().endswith(".zip"):
        with ZipFile(files[0].stream) as archive:
            entries = {}
            for item in archive.infolist():
                file = PurePosixPath(item.filename)
                if file.name not in LIMITS or item.is_dir():
                    continue
                # 拒绝同名条目，避免将不同目录中的配置和权重拼成一套模型。
                if file.name in entries or ".." in file.parts or file.is_absolute():
                    raise BadRequest("压缩包内应只包含一套模型")
                entries[file.name] = item
            if len({PurePosixPath(i.filename).parent for i in entries.values()}) > 1:
                raise BadRequest("模型文件须在同一目录")
            for name, item in entries.items():
                with archive.open(item) as src:
                    copy_part(src, path / name, digest)
    else:
        seen = set()
        for file in files:
            if file.filename not in LIMITS or file.filename in seen:
                raise BadRequest("请选择一套模型文件")
            seen.add(file.filename)
            copy_part(file.stream, path / file.filename, digest)
    for name in LIMITS:
        if not (path / name).is_file():
            raise BadRequest("缺少 " + name)


def install(files, name):
    import torch
    from safetensors import SafetensorError

    if not re.fullmatch(r"[\w.（）() -]{1,40}", name):
        raise BadRequest("模型名限 1–40 个中文、字母、数字、空格、点、括号或连字符")
    IMPORTED.mkdir(parents=True, exist_ok=True)
    # 在临时目录中完成校验，失败时不向模型列表发布半成品。
    with TemporaryDirectory(dir=IMPORTED) as tmp:
        path = Path(tmp) / "model"
        path.mkdir()
        digest = hashlib.sha256()
        try:
            unpack(files, path, digest)
            # 用权重摘要识别重复导入，同一权重换名后仍沿用原编号。
            key = "user-" + digest.hexdigest()[:16]
            for item in catalog():
                if item["id"] == key:
                    return item
                if name.casefold() == item["name"].casefold():
                    raise BadRequest("模型名称已存在")
            net, tok, _, _ = load_classifier(path)
            # 试运行检查输出形状与数值有效性，不能用这一条样例评价准确率。
            with torch.inference_mode():
                logits = net(**tok(["腹痛咳嗽"], return_tensors="pt")).logits
                if logits.shape != (1, 7) or not torch.isfinite(logits).all():
                    raise BadRequest("模型试运行未通过")
            info = dict(id=key, name=name, layers=net.config.num_hidden_layers, imported=True)
        except (BadZipFile, SafetensorError, RuntimeError, ValueError, TypeError, AttributeError, EOFError) as exc:
            raise BadRequest("模型包损坏或权重与配置不匹配") from exc
        (path / "info.json").write_text(json.dumps(info, ensure_ascii=False), "utf8")
        path.rename(IMPORTED / key)
        return info
