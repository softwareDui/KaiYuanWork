"""入库投影及图表筛选语义。采集、大屏和医案查询共用字段约定。"""
import math
import re

FILTER_PARTS = {
    "age": 1,
    "diagnosis": 1,
    "symptom": 1,
    "ageSymptom": 2,
    "herbs": 2,
    "syndromeFormula": 2,
    "formulaHerb": 2,
    "coverage": 1,
    "syndrome": 1,
    "formula": 1,
}


SYMPTOMS = (
    "咳嗽",
    "咳痰",
    "失眠",
    "头晕",
    "头痛",
    "乏力",
    "出汗",
    "胸闷",
    "心悸",
    "气短",
    "鼻塞",
    "流涕",
    "喷嚏",
    "咽痛",
    "发热",
    "口干",
    "口苦",
    "口渴",
    "便秘",
    "腹泻",
    "腹痛",
    "腹胀",
    "胃痛",
    "胃胀",
    "恶心",
    "反酸",
    "嗳气",
    "瘙痒",
    "腰痛",
    "疲倦",
    "盗汗",
    "耳鸣",
    "麻木",
    "关节痛",
    "月经不调",
)
SYMPTOM_PATTERN = re.compile("|".join(SYMPTOMS))
HERB_PATTERN = re.compile(r"([\u3400-\u9fff]{1,12})\s*\d+(?:\.\d+)?")
AGE_LIMITS = (18, 30, 45, 60, 75, 126)
COVERAGE = ("chief", "weight", "height", "syndrome", "western")


# 布尔值在 Python 中也可参与数值比较，这里只接受有限且在范围内的测量值。
def number(value, minimum, maximum):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if math.isfinite(value) and minimum <= value <= maximum:
            return value
    return None


# 年龄上界不含端点，恰好 18 岁的医案进入下一组。
def age_group(age):
    if age is not None:
        return next((i for i, limit in enumerate(AGE_LIMITS) if age < limit), None)
    return None


# 入库时统一处理空白和越界值，让大屏和明细使用相同的统计字段。
def project(raw):
    chief = raw["chief_complaint"].strip()
    sex = raw["sex"].strip()
    herbs = raw["herbs"].strip()
    return {
        "id": raw["id"],
        "sex": sex[:1] if sex[:1] in ("女", "男") else "",
        "age": number(raw["age"], 0, 125),
        "height": number(raw["height_cm"], 30, 250),
        "weight": number(raw["weight_kg"], 1, 350),
        "chief": bool(chief),
        "western": raw["western_diagnosis"].strip(),
        "syndrome": raw["syndrome"].strip(),
        "formula": raw["formula"].strip(),
        "medication": bool(herbs),
        # 同一条医案内按首次出现顺序去重，重复提到同一症状只计一次。
        "symptoms": list(dict.fromkeys(SYMPTOM_PATTERN.findall(chief))),
        "herbs": list(dict.fromkeys(HERB_PATTERN.findall(herbs))),
    }


def selector(kind, parts):
    """Define the chart and detail cohort once, including both members of pair filters."""
    if kind == "age":
        return lambda row: row["ageBand"] == int(parts[0])
    if kind == "diagnosis":
        return lambda row: row["diagnosis"] == int(parts[0])
    if kind == "symptom":
        return lambda row: parts[0] in row["symptoms"]
    if kind == "ageSymptom":
        return lambda row: row["ageBand"] == int(parts[0]) and parts[1] in row["symptoms"]
    # 药对要求同案包含两味药，任意一味单独出现都不计入。
    if kind == "herbs":
        return lambda row: all(term in row["herbs"] for term in parts)
    if kind == "syndromeFormula":
        return lambda row: (row["syndrome"], row["formula"]) == tuple(parts) and bool(row["herbs"])
    if kind == "formulaHerb":
        return lambda row: (
            row["formula"] == parts[0] and parts[1] in row["herbs"] and bool(row["syndrome"])
        )
    if kind == "coverage":
        return lambda row: covered(row, parts[0])
    if kind in ("syndrome", "formula"):
        return lambda row: row[kind] == parts[0]
    return lambda row: True


def covered(row, field):
    if field in ("height", "weight"):
        return row[field] is not None
    return bool(row[field])


def prepare(row):
    row["ageBand"] = age_group(row["age"])
    # 诊断编码依次表示仅证型、两项齐全、仅西医诊断和两项均缺。
    row["diagnosis"] = (1 if row["western"] else 0) if row["syndrome"] else (2 if row["western"] else 3)
    return row
