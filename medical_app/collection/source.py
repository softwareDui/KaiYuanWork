"""只读数据包校验，训练和推理无需初始化数据库。"""
import hashlib
import json
from functools import lru_cache

from medical_app.common.paths import DATA

DATASET = DATA / "tcm_struct_general_v2"


def files():
    return json.loads((DATASET / "manifest.json").read_bytes())["files"]


# 文件大小和修改时间参与缓存键，文件变动后重新计算摘要。
@lru_cache(maxsize=16)
def _verify(path, size, modified, expected, count):
    digest = hashlib.sha256()
    actual = 0
    # 逐行累加原始字节，保留换行符并避免一次加载整个采集池。
    with path.open("rb") as stream:
        for line in stream:
            actual += 1
            digest.update(line)
    # 行数决定可读余量，摘要约束内容和顺序，两项都要与清单一致。
    if digest.hexdigest() != expected or actual != count:
        raise ValueError(f"文件校验失败 {path.name}")


def verify(names):
    info = files()
    for name in names:
        path = DATASET / name
        stat = path.stat()
        _verify(path, stat.st_size, stat.st_mtime_ns, info[name]["sha256"], info[name]["count"])
    return info
