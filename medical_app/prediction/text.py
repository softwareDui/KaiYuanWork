"""七证分类与相似医案检索共用的文本标准化和元数据。"""
import json
import re
import unicodedata

from medical_app.common.paths import DATA

ROOT = DATA / "syndrome"


def clean(text):
    # 统一全角字符和字母大小写，让训练文本和用户输入使用相同表示。
    text = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"[^\u3400-\u9fffa-z0-9]", "", text)


def read(name):
    return json.loads((ROOT/name).read_text(encoding="utf8"))
