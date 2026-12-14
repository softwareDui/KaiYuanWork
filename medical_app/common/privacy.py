"""医案摘要和预测证据共用的文本脱敏规则。"""
import re


def redact(text):
    text = re.sub(r"[\w.+-]+@[\w.-]+|\d{7,}[Xx]?", "〔已隐去〕", text)
    return re.sub(r"(姓名|住址|电话|身份证|联系人)[：:\s]*[^，。；\n]+", r"\1〔已隐去〕", text)
