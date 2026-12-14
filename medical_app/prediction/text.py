"""七证分类与相似医案检索共用的文本标准化和元数据。"""
import json
import re
import unicodedata

from medical_app.common.paths import DATA

ROOT = DATA / "syndrome"


def clean(text):
    text = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"[^\u3400-\u9fffa-z0-9]", "", text)


def read(name):
    return json.loads((ROOT/name).read_text(encoding="utf8"))
