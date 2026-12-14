"""为报告和助手统一表述查询范围。"""
from . import query


def describe(filters):
    names = dict(query.DIMENSIONS, keyword="文本含", missingField="未记录")
    phrases = []
    for key, value in filters.items():
        if key == "chart":
            parts, kind = value["parts"], value["kind"]
            if kind == "coverage":
                phrases.append("有" + query.COVERAGE[parts[0]])
            elif kind == "diagnosis":
                phrases.append(["仅证型", "证型与西医诊断", "仅西医诊断", "两项均缺"][int(parts[0])])
            elif kind in ("age", "ageSymptom"):
                phrases.append(" / ".join([query.AGES[int(parts[0])], *parts[1:]]))
            else:
                phrases.append(" / ".join(parts))
            continue
        if key == "ageBand":
            value = query.AGES[value]
        elif key == "missingField":
            value = names[value]
        phrases.append(names[key] + " " + str(value))
    return "，".join(phrases) or "全部医案"
