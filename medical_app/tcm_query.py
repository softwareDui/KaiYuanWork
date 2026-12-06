"""Version-scoped queries shared by tables, comparisons, reports and the assistant."""

import json
import re
from collections import Counter
from functools import lru_cache

from werkzeug.exceptions import BadRequest, NotFound
from .db import connect
from .tcm_dataset import latest

DIMENSIONS = {
    "syndrome": "证型",
    "formula": "方剂",
    "western": "西医诊断",
    "symptom": "主诉关键词",
    "herb": "药味",
    "sex": "性别",
    "ageBand": "年龄段",
}
ARRAYS = {"herb": "herbs", "symptom": "symptoms"}
AGES = ["0–17岁", "18–29岁", "30–44岁", "45–59岁", "60–74岁", "75岁及以上"]
COVERAGE = {
    "sex": "性别",
    "age": "年龄",
    "height": "身高",
    "weight": "体重",
    "syndrome": "证型",
    "formula": "方剂",
    "western": "西医诊断",
    "chief": "主诉",
    "symptom": "主诉关键词",
    "herb": "药味",
    "tcmDiagnosis": "中医诊断",
}


def integer(x, minimum=1, maximum=2147483647):
    if type(x) is not int or not minimum <= x <= maximum:
        raise BadRequest("数字超出范围")
    return x


def version(value=None):
    with connect() as c, c.cursor() as q:
        if value is None:
            return latest(q)["id"]
        q.execute("SELECT id FROM tcm_batches WHERE id=%s", (integer(value),))
        if not q.fetchone():
            raise NotFound("没有这个采集版本")
        return value


def field(key):
    if key == "tcmDiagnosis":
        return "TRIM(raw_record->>'$.tcm_diagnosis')"
    return f"projection->>'$.{ARRAYS.get(key, key)}'"


def present(key):
    value = field(key)
    if key in ARRAYS:
        return f"JSON_LENGTH({value})>0"
    if key == "chief":
        return f"{value}='true'"
    if key in ("age", "ageBand", "height", "weight"):
        return f"{value}<>'null'"
    return f"{value}<>''"


def dimension(key):
    if not isinstance(key, str) or key not in DIMENSIONS:
        raise BadRequest("不支持该统计维度")
    return key


def condition(key, value, terms, args):
    dimension(key)
    if key == "ageBand":
        value = str(integer(value, 0, 5))
    elif not isinstance(value, str) or not value.strip() or len(value) > 4096:
        raise BadRequest("分类筛选值无效")
    if key in ARRAYS:
        terms.append(f"JSON_CONTAINS({field(key)},JSON_QUOTE(%s))")
    else:
        terms.append(f"{field(key)} COLLATE utf8mb4_bin=%s")
    args.append(value)


def chart_condition(chart, terms, args):
    """Mirror the board's paired selectors for case lists and analysis."""
    from .tcm_dashboard import FILTER_PARTS
    from .tcm_dataset import COVERAGE as BOARD_COVERAGE

    if not isinstance(chart, dict):
        raise BadRequest("图表筛选无效")
    kind, parts = chart.get("kind"), chart.get("parts")
    if (
        not isinstance(kind, str)
        or not isinstance(parts, list)
        or len(parts) != FILTER_PARTS.get(kind)
        or any(not isinstance(x, str) or not x or len(x) > 4096 for x in parts)
    ):
        raise BadRequest("图表筛选无效")
    if kind in ("age", "ageSymptom", "diagnosis"):
        if parts[0] not in list("0123" if kind == "diagnosis" else "012345"):
            raise BadRequest("分组无效")
        if kind == "diagnosis":
            terms.append("projection->>'$.diagnosis'=%s")
            args.append(parts[0])
            return
        condition("ageBand", int(parts[0]), terms, args)
        if kind == "ageSymptom":
            condition("symptom", parts[1], terms, args)
        return
    if kind == "coverage":
        if parts[0] not in BOARD_COVERAGE:
            raise BadRequest("字段无效")
        terms.append(present(parts[0]))
        return
    pairs = {
        "herbs": ["herb", "herb"],
        "syndromeFormula": ["syndrome", "formula"],
        "formulaHerb": ["formula", "herb"],
    }
    if kind in ("syndromeFormula", "formulaHerb"):
        terms.append(present("herb" if kind == "syndromeFormula" else "syndrome"))
    for key, value in zip(pairs.get(kind, [kind]), parts):
        condition(key, value, terms, args)


def scope(v, filters, after=None, item=None):
    if not isinstance(filters, dict):
        raise BadRequest("筛选条件应为对象")
    terms, args = ["batch_id<=%s"], [v]
    if after is not None:
        if version(after) >= v:
            raise BadRequest("起始版本应早于结束版本")
        terms.append("batch_id>%s")
        args.append(after)
    for key, value in filters.items():
        if key == "chart":
            chart_condition(value, terms, args)
        elif key == "keyword":
            if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100:
                raise BadRequest("请输入 1 至 100 字的关键词")
            terms.append("LOCATE(%s,raw_record->>'$.content')>0")
            args.append(value.strip())
        elif key == "missingField":
            dimension(value)
            terms.append(f"NOT ({present(value)})")
        else:
            condition(key, value, terms, args)
    if item is not None:
        if not isinstance(item, dict):
            raise BadRequest("类别无效")
        condition(item.get("dimension"), item.get("value"), terms, args)
    return " AND ".join(terms), tuple(args)


def selected(body):
    v = version(body.get("versionId"))
    return v, scope(v, body.get("filters", {}), body.get("afterVersionId"), body.get("item"))


@lru_cache(maxsize=128)
def totals(query):
    where, args = query
    columns = ",".join(f"COUNT(CASE WHEN {present(k)} THEN 1 END) AS `{k}`" for k in COVERAGE)
    with connect() as c, c.cursor() as q:
        q.execute(f"SELECT COUNT(*) AS total,{columns} FROM tcm_records WHERE {where}", args)
        result = q.fetchone()
    return {"total": result.pop("total"), "coverage": result}


@lru_cache(maxsize=48)
def counts(query, key):
    where, args = query
    dimension(key)
    expr, join = field(key), ""
    if key in ARRAYS:
        join = f", JSON_TABLE({expr}, '$[*]' COLUMNS(term VARCHAR(64) PATH '$')) AS tokens"
        expr = "tokens.term"
    with connect() as c, c.cursor() as q:
        q.execute(
            f"""SELECT {expr} COLLATE utf8mb4_bin AS label,COUNT(*) AS n
                      FROM tcm_records {join} WHERE {where} AND {present(key)}
                      GROUP BY label""",
            args,
        )
        return Counter({r["label"]: r["n"] for r in q})


def category(key, value):
    return {
        "value": int(value) if key == "ageBand" else value,
        "name": AGES[int(value)] if key == "ageBand" else value,
    }


def ranked(query, key, limit=10):
    data = counts(query, key)
    return [
        dict(category(key, k), count=data[k]) for k in sorted(data, key=lambda k: (-data[k], k))[:limit]
    ]


def compare(a, b, key, limit=15):
    x, y = counts(a, key), counts(b, key)
    keys = sorted(x.keys() | y.keys(), key=lambda k: (-x[k] - y[k], k))[:limit]
    return {
        "a": totals(a),
        "b": totals(b),
        "items": [dict(category(key, k), a=x[k], b=y[k]) for k in keys],
    }


def compare_many(scopes, key, limit=15):
    """多组对比：每组一个已构造的 scope，返回逐组计数。"""
    if not 2 <= len(scopes) <= 5:
        raise BadRequest("对比组数量应为 2 至 5 组")
    series = [counts(scope, key) for scope in scopes]
    totals_list = [totals(scope) for scope in scopes]
    keys = sorted(
        set().union(*(s.keys() for s in series)),
        key=lambda k: (-sum(s[k] for s in series), k),
    )[:limit]
    return {
        "groups": totals_list,
        "items": [
            dict(category(key, k), counts=[s[k] for s in series]) for k in keys
        ],
    }


def redact(text):
    text = re.sub(r"[\w.+-]+@[\w.-]+|\d{7,}[Xx]?", "〔已隐去〕", text)
    return re.sub(r"(姓名|住址|电话|身份证|联系人)[：:\s]*[^，。；\n]+", r"\1〔已隐去〕", text)


COLUMNS = """uid,batch_id,projection,raw_record->>'$.chief_complaint' AS complaint,
             (SELECT completed_at FROM tcm_batches WHERE id=batch_id) AS collected"""


def record(row):
    result = json.loads(row["projection"])
    result.update(
        versionId=row["batch_id"],
        collectedAt=row["collected"].isoformat(),
        chiefComplaint=redact(row["complaint"]),
    )
    return result


def cases(body):
    v, (where, args) = selected(body)
    size = integer(body.get("pageSize", 25), 1, 100)
    page = integer(body.get("page", 1))
    with connect() as c, c.cursor() as q:
        q.execute(f"SELECT COUNT(*) AS n FROM tcm_records WHERE {where}", args)
        total = q.fetchone()["n"]
        q.execute(
            f"SELECT {COLUMNS} FROM tcm_records WHERE {where} ORDER BY seq DESC LIMIT %s OFFSET %s",
            args + (size, (page - 1) * size),
        )
        return {"total": total, "versionId": v, "items": [record(row) for row in q]}
