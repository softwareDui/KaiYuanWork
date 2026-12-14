"""Prepare public course data and local retrieval index without training the model."""
import argparse
import hashlib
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    if not DATASET.exists():
        install(args.source)
    verify(["collection_seed.jsonl", "collection_pool.jsonl", "prediction_train.jsonl",
            "prediction_validation.jsonl", "prediction_test.jsonl"])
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
