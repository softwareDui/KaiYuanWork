"""只读数据包校验，训练和推理无需初始化数据库。"""
import hashlib
import json
from functools import lru_cache

from medical_app.common.paths import DATA

DATASET = DATA / "tcm_struct_general_v2"


def files():
    return json.loads((DATASET / "manifest.json").read_bytes())["files"]


@lru_cache(maxsize=16)
def _verify(path, size, modified, expected, count):
    digest = hashlib.sha256()
    actual = 0
    with path.open("rb") as stream:
        for line in stream:
            actual += 1
            digest.update(line)
    if digest.hexdigest() != expected or actual != count:
        raise ValueError(f"文件校验失败 {path.name}")


def verify(names):
    info = files()
    for name in names:
        path = DATASET / name
        stat = path.stat()
        _verify(path, stat.st_size, stat.st_mtime_ns, info[name]["sha256"], info[name]["count"])
    return info
