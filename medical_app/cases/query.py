"""Version-scoped queries shared by tables, comparisons, reports and the assistant."""

import json
from collections import Counter
from functools import lru_cache

from werkzeug.exceptions import BadRequest, NotFound
from medical_app.common.db import connect
from medical_app.common.privacy import redact
from medical_app.collection.projection import FILTER_PARTS, COVERAGE as BOARD_COVERAGE
from medical_app.collection.dataset import latest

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
    # 严格检查整数类型，防止布尔值被当作版本号 1 或 0。
    if type(x) is not int or not minimum <= x <= maximum:
        raise BadRequest("数字超出范围")
    return x


def version(value=None):
    with connect() as c, c.cursor() as q:
        # 仅省略版本号时才选择最新批次，指定的历史版本必须真实存在。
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
    # 空数组、空字符串和缺失数值需要分别判断，零岁仍是有效年龄。
    if key in ARRAYS:
        return f"JSON_LENGTH({value})>0"
    if key == "chief":
        return f"{value}='true'"
    if key in ("age", "ageBand", "height", "weight"):
        return f"{value}<>'null'"
    return f"{value}<>''"


def dimension(key):
    # 字段表达式只接受预定义统计维度，用户传入的值作为查询参数绑定。
    if not isinstance(key, str) or key not in DIMENSIONS:
        raise BadRequest("不支持该统计维度")
    return key


def condition(key, value, terms, args):
    dimension(key)
    if key == "ageBand":
        value = str(integer(value, 0, 5))
    elif not isinstance(value, str) or not value.strip() or len(value) > 4096:
        raise BadRequest("分类筛选值无效")
    # 症状与药味可一案多值，检索时匹配完整数组元素。
    if key in ARRAYS:
        terms.append(f"JSON_CONTAINS({field(key)},JSON_QUOTE(%s))")
    else:
        terms.append(f"{field(key)} COLLATE utf8mb4_bin=%s")
    args.append(value)


def chart_condition(chart, terms, args):
    """Mirror the board's paired selectors for case lists and analysis."""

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
    # 年龄和诊断的图表参数是分组编号，先检查范围再拼接筛选条件。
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
    # 桑基图只统计三项齐全的记录，点击其中一条边时也要保留第三项的存在条件。
    if kind in ("syndromeFormula", "formulaHerb"):
        terms.append(present("herb" if kind == "syndromeFormula" else "syndrome"))
    for key, value in zip(pairs.get(kind, [kind]), parts):
        condition(key, value, terms, args)


def normalize_batch_ids(raw):
    """校验并规范化任意多批次 ID 列表，返回升序去重列表。"""
    if not isinstance(raw, list) or not raw:
        raise BadRequest("请至少选择一个批次")
    # 批次去重并排序，使相同集合以不同顺序提交时仍生成相同参数。
    ids = sorted({integer(x) for x in raw})
    placeholders = ",".join(["%s"] * len(ids))
    with connect() as c, c.cursor() as q:
        q.execute(f"SELECT id FROM tcm_batches WHERE id IN ({placeholders})", tuple(ids))
        found = {r["id"] for r in q}
    if len(found) != len(ids):
        raise NotFound("所选批次中包含不存在的版本")
    return ids


def scope(v, filters, after=None, item=None, batch_ids=None):
    """普通版本累计到 v，区间查询排除起点，指定批次则只取所选集合。条件与参数分开传递。"""
    if not isinstance(filters, dict):
        raise BadRequest("筛选条件应为对象")
    # 显式批次集合优先，可跳过两次采集之间未选中的批次。
    if batch_ids is not None:
        ids = normalize_batch_ids(batch_ids)
        placeholders = ",".join(["%s"] * len(ids))
        terms, args = [f"batch_id IN ({placeholders})"], list(ids)
    else:
        terms, args = ["batch_id<=%s"], [v]
        # 区间取左开右闭，连续两个区间不会重复计算边界批次。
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
            if not isinstance(value, str) or (value not in DIMENSIONS and value not in COVERAGE):
                raise BadRequest("不支持该缺失字段")
            terms.append(f"NOT ({present(value)})")
        else:
            condition(key, value, terms, args)
    # 从图表进入明细时叠加所选类别，保留页面已有的筛选条件。
    if item is not None:
        if not isinstance(item, dict):
            raise BadRequest("类别无效")
        condition(item.get("dimension"), item.get("value"), terms, args)
    return " AND ".join(terms), tuple(args)


def selected(body):
    v = version(body.get("versionId"))
    return v, scope(
        v,
        body.get("filters", {}),
        body.get("afterVersionId"),
        body.get("item"),
        body.get("batchIds"),
    )


@lru_cache(maxsize=128)
def totals(query):
    where, args = query
    # 各字段分别计有效条数，同一条记录可同时计入多个字段。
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
    # 多值字段在这里展开。入库时已按医案去重，每个词在一条医案中最多贡献一次。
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
    # 兼容双组视图按两组总频数排序，单组独有的类别也参与排名。
    keys = sorted(x.keys() | y.keys(), key=lambda k: (-x[k] - y[k], k))[:limit]
    return {
        "a": totals(a),
        "b": totals(b),
        "items": [dict(category(key, k), a=x[k], b=y[k]) for k in keys],
    }


def profile(query):
    """单组画像衍生统计：年龄/性别分布、平均药味数及分箱、有效 BMI 分布。"""
    where, args = query
    age_expr = "CASE WHEN projection->>'$.age'<>'null' THEN CAST(projection->>'$.age' AS DOUBLE) END"
    herb_len = "JSON_LENGTH(projection->'$.herbs')"
    # 身高和体重同时有效才计算 BMI，缺失测量值不以零代替。
    bmi_cond = (
        "projection->>'$.height'<>'null' AND projection->>'$.weight'<>'null' "
        "AND CAST(projection->>'$.height' AS DOUBLE)>0"
    )
    bmi_expr = (
        f"CASE WHEN {bmi_cond} "
        "THEN CAST(projection->>'$.weight' AS DOUBLE)/POW(CAST(projection->>'$.height' AS DOUBLE)/100.0,2) END"
    )
    sql = f"""
        SELECT
            AVG({age_expr}) AS avgAge,
            AVG(CASE WHEN {herb_len}>0 THEN {herb_len} END) AS avgHerbs,
            SUM(CASE WHEN {herb_len} BETWEEN 1 AND 8 THEN 1 ELSE 0 END) AS hb0,
            SUM(CASE WHEN {herb_len} BETWEEN 9 AND 15 THEN 1 ELSE 0 END) AS hb1,
            SUM(CASE WHEN {herb_len} BETWEEN 16 AND 22 THEN 1 ELSE 0 END) AS hb2,
            SUM(CASE WHEN {herb_len}>=23 THEN 1 ELSE 0 END) AS hb3,
            COUNT({bmi_expr}) AS bmiValid,
            AVG({bmi_expr}) AS avgBmi,
            SUM(CASE WHEN {bmi_expr}<18.5 THEN 1 ELSE 0 END) AS bmi0,
            SUM(CASE WHEN {bmi_expr}>=18.5 AND {bmi_expr}<24 THEN 1 ELSE 0 END) AS bmi1,
            SUM(CASE WHEN {bmi_expr}>=24 AND {bmi_expr}<28 THEN 1 ELSE 0 END) AS bmi2,
            SUM(CASE WHEN {bmi_expr}>=28 THEN 1 ELSE 0 END) AS bmi3,
            SUM(CASE WHEN projection->>'$.sex'='女' THEN 1 ELSE 0 END) AS sexF,
            SUM(CASE WHEN projection->>'$.sex'='男' THEN 1 ELSE 0 END) AS sexM,
            SUM(CASE WHEN projection->>'$.sex' NOT IN ('女','男') THEN 1 ELSE 0 END) AS sexU,
            SUM(CASE WHEN projection->>'$.ageBand'='0' THEN 1 ELSE 0 END) AS ab0,
            SUM(CASE WHEN projection->>'$.ageBand'='1' THEN 1 ELSE 0 END) AS ab1,
            SUM(CASE WHEN projection->>'$.ageBand'='2' THEN 1 ELSE 0 END) AS ab2,
            SUM(CASE WHEN projection->>'$.ageBand'='3' THEN 1 ELSE 0 END) AS ab3,
            SUM(CASE WHEN projection->>'$.ageBand'='4' THEN 1 ELSE 0 END) AS ab4,
            SUM(CASE WHEN projection->>'$.ageBand'='5' THEN 1 ELSE 0 END) AS ab5
        FROM tcm_records WHERE {where}
    """
    with connect() as c, c.cursor() as q:
        q.execute(sql, args)
        r = q.fetchone() or {}
    num = lambda k: int(r.get(k) or 0)
    flt = lambda k: round(float(r[k]), 1) if r.get(k) is not None else None
    return {
        "avgAge": flt("avgAge"),
        "avgHerbs": flt("avgHerbs"),
        "herbBands": [num("hb0"), num("hb1"), num("hb2"), num("hb3")],
        "bmiValid": num("bmiValid"),
        "avgBmi": flt("avgBmi"),
        "bmiBands": [num("bmi0"), num("bmi1"), num("bmi2"), num("bmi3")],
        "sexDist": {"女": num("sexF"), "男": num("sexM"), "未知": num("sexU")},
        "ageDist": [num(f"ab{i}") for i in range(6)],
    }


def overlaps(scopes, totals_list):
    """计算两两组间的重叠医案条数矩阵（N x N，对角线为各组总数）。"""
    n = len(scopes)
    matrix = [[0] * n for _ in range(n)]
    for i in range(n):
        matrix[i][i] = totals_list[i]["total"]
    with connect() as c, c.cursor() as q:
        for i in range(n):
            wi, ai = scopes[i]
            # 两组交集与顺序无关，只查矩阵上三角，再将结果写入对称位置。
            for j in range(i + 1, n):
                if not totals_list[i]["total"] or not totals_list[j]["total"]:
                    continue
                wj, aj = scopes[j]
                q.execute(
                    f"SELECT COUNT(*) AS n FROM tcm_records WHERE ({wi}) AND ({wj})",
                    ai + aj,
                )
                cnt = int((q.fetchone() or {}).get("n") or 0)
                matrix[i][j] = cnt
                matrix[j][i] = cnt
    return matrix


def compare_many(scopes, key, limit=25, sort="range", denominator="total"):
    """多组对比：每组一个已构造的 scope，返回逐组计数、画像与组间重叠。"""
    if not 2 <= len(scopes) <= 5:
        raise BadRequest("对比组数量应为 2 至 5 组")
    if sort not in ("range", "total"):
        raise BadRequest("不支持该排序方式")
    if denominator not in ("total", "valid"):
        raise BadRequest("不支持该分母口径")
    limit = integer(limit, 5, 50)
    series = [counts(scope, key) for scope in scopes]
    totals_list = [totals(scope) for scope in scopes]
    profiles = [profile(scope) for scope in scopes]
    overlap_matrix = overlaps(scopes, totals_list)
    # 年龄段由原始年龄派生，选择有效值作分母时沿用年龄的覆盖数。
    cov_key = "age" if key == "ageBand" else key
    denoms = [
        (t["coverage"].get(cov_key, 0) if denominator == "valid" else t["total"])
        for t in totals_list
    ]
    # 合并全部组的类别，保留只出现在某一组中的差异项。
    all_keys = set().union(*(s.keys() for s in series))

    def sort_key(k):
        if sort == "range":
            # 极差排序使用组内百分比。分母为零时仅为排序计算暂取零值。
            shares = [(s[k] / d * 100.0) if d else 0.0 for s, d in zip(series, denoms)]
            spread = max(shares) - min(shares) if shares else 0.0
            # 舍入后极差相同，先比较总频数，再按类别名稳定排序。
            return (-round(spread, 6), -sum(s[k] for s in series), k)
        return (-sum(s[k] for s in series), k)

    keys = sorted(all_keys, key=sort_key)[:limit]
    return {
        "groups": totals_list,
        "profiles": profiles,
        "overlaps": overlap_matrix,
        "totalItems": len(all_keys),
        "items": [
            dict(category(key, k), counts=[s[k] for s in series]) for k in keys
        ],
    }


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
    # 页码只限制返回的明细，满足条件的总数按完整筛选范围计算。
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
