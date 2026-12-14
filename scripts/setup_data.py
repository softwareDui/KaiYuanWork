"""准备课程数据和检索索引，或离线核验组员提供的完整数据包。"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from medical_app.collection.source import DATASET, verify
from prepare_tcm_dataset import prepare
from expand_tcm_training_set import expand

URL = ("https://huggingface.co/datasets/SylvanL/Traditional-Chinese-Medicine-Dataset-SFT"
       "/resolve/main/SFT_structGeneral_310860.json")
SHA256 = "e61f1aebec370c25ebe55f031f3da62d40f11987e19a0608f69ec1abfc956dc6"


def install(source):
    with tempfile.TemporaryDirectory(dir=DATASET.parent) as folder:
        work = Path(folder)
        if source is None:
            print("下载公开数据集，可用 --source 指定本地原始文件", flush=True)
            source = work / "source.json"
            with urlopen(URL, timeout=120) as response, source.open("wb") as output:
                shutil.copyfileobj(response, output)
        with source.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256:
                raise ValueError("源文件 SHA-256 不符，请检查下载或使用原版数据")
        print("生成课程数据包", flush=True)
        prepare(source, work / "base", 42, 1000, 100)
        expand(work / "base", work / "ready", 3500)
        (work / "ready").rename(DATASET)


def check_full():
    """走正式预测入口，避免只检查文件名就判定模型可用。"""
    from medical_app.prediction import disease, similar_cases
    from medical_app.prediction.models import seven_models
    from medical_app.prediction.service import predict_task
    from medical_app.prediction.syndrome import seven_model

    selected = disease.MODELS / "selected.json"
    required = [selected, *(folder / name for _, folder in seven_models.BUILTINS.values()
                           for name in seven_models.LIMITS)]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("完整数据包缺少文件\n" + "\n".join(missing))

    vec, matrix, cases = similar_cases.index()
    if matrix.shape != (len(cases), len(vec.vocabulary_)):
        raise ValueError("相似医案矩阵与病例数或词表长度不匹配")
    print(f"相似医案索引通过，{len(cases)} 条记录，{matrix.shape[1]} 个特征", flush=True)
    sample = "反复腹痛腹泻，胃胀，食欲差，大便稀，手脚冰凉"
    for key, (name, _) in seven_models.BUILTINS.items():
        # 避免在切换到 24 层模型时同时持有上一套权重。
        seven_model.cache_clear()
        result = predict_task(dict(task="syndrome", content=sample, modelId=key))
        top = result["candidates"]
        scores = [item["score"] for item in top]
        if (result["modelVersion"] != key or not result["casesReady"]
                or len(top) != 3 or len({item["name"] for item in top}) != 3
                or not all(0 <= score <= 1 for score in scores)
                or scores != sorted(scores, reverse=True)
                or not any(item["cases"] for item in top)):
            raise RuntimeError(f"{name} 七证预测或相似医案自检失败")
        print(f"{name} 七证预测与相似医案检索通过", flush=True)
    seven_model.cache_clear()
    version = json.loads(selected.read_text("utf8"))["version"]
    result = predict_task(dict(content=sample))
    if (result["modelVersion"] != version or version == "char-lr-1"
            or not math.isfinite(result["confidence"])):
        raise RuntimeError("旧版疾病分类未按完整数据包的集成配置运行")
    print("旧版疾病分类通过", version)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--source", type=Path)
    mode.add_argument("--check-full", action="store_true",
                      help="只读检查本地完整 data 包，逐个试运行七证模型及旧版疾病分类，不下载或重建")
    args = parser.parse_args()
    if not DATASET.exists() and not args.check_full:
        install(args.source)
    verify(["collection_seed.jsonl", "collection_pool.jsonl", "prediction_train.jsonl",
            "prediction_validation.jsonl", "prediction_test.jsonl"])
    if args.check_full:
        check_full()
        return
    from train_syndrome import prepare as split_cases
    from medical_app.prediction.similar_cases import PATH, build
    from medical_app.prediction.text import ROOT
    from medical_app.prediction.syndrome import predict_syndrome
    if not all((PATH / f).is_file() for f in ("vocab.json", "matrix.npz", "idf.npy", "cases.json")):
        print("生成相似医案索引", flush=True)
        if not all((ROOT / f).is_file() for f in ("train.json", "formulas.json")):
            split_cases()
        build()
    result = predict_syndrome("腹痛腹泻")
    if not result["casesReady"] or len(result["candidates"]) != 3:
        raise RuntimeError("预测自检未通过")
    print("数据校验、七证预测及相似医案检索自检通过", result["modelVersion"])


if __name__ == "__main__":
    main()
