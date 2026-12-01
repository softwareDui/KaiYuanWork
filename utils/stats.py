"""统一统计口径模块。

设计目标：同一指标只在这里计算一次，供大屏接口、分组对比、数据质量看板与报告共用，
避免"前端一套、后端一套"导致同一批病例在不同页面得出不同结果。

关键口径：
  - 年龄段分母 = 年龄可解析的记录数（缺失不计入分母，单独上报）
  - 性别分母   = 全部记录数（未知单独计数）
  - 身高/体重  = 各自按有效记录数求均值（两者互不牵连）
  - 病种/科室  = 构成比，分母为该组记录总数
  - 过敏史     = "无过敏史"（显式填写）与"未填写"分开计数
"""

import os
from datetime import date, datetime

from utils.db_config import get_db_connection

CASE_COLUMNS = [
    "id", "type", "gender", "age", "time", "content", "docName", "docHospital",
    "department", "detailUrl", "height", "weight", "illDuration", "allergy",
    "published_at", "year_known", "crawled_at", "source", "is_mock", "content_hash",
]

AGE_BANDS = [
    ("0-9岁", 0, 9),
    ("10-19岁", 10, 19),
    ("20-29岁", 20, 29),
    ("30-39岁", 30, 39),
    ("40-49岁", 40, 49),
    ("50-59岁", 50, 59),
    ("60岁以上", 60, 200),
]

DIMENSION_LABELS = {
    "type": "病种",
    "department": "科室",
    "docHospital": "医院",
    "gender": "性别",
}

DIMENSION_COLUMNS = {
    "type": "type",
    "department": "department",
    "docHospital": "docHospital",
    "gender": "gender",
}


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------

def _fmt_date(value):
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def _to_int(value):
    if value is None:
        return None
    s = str(value).strip()
    if not s or s in ("无", "未知"):
        return None
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return None


def _to_float(value):
    if value is None:
        return None
    s = str(value).strip()
    if not s or s in ("无", "未知"):
        return None
    try:
        n = float(s)
        return n if n > 0 else None
    except (TypeError, ValueError):
        return None


def age_band(age):
    n = _to_int(age)
    if n is None:
        return None
    for name, low, high in AGE_BANDS:
        if low <= n <= high:
            return name
    return None


def _row_to_dict(row):
    item = {}
    for idx, name in enumerate(CASE_COLUMNS):
        item[name] = _fmt_date(row[idx]) if name in ("published_at", "crawled_at") else row[idx]
    return item


def parse_age_band(band):
    """把 '0-10' / '60+' 解析成 [low, high) 区间。"""
    s = str(band).strip()
    if s.endswith("+"):
        try:
            return int(s[:-1]), 200
        except ValueError:
            return None
    if "-" in s:
        left, right = s.split("-", 1)
        try:
            return int(left), int(right)
        except ValueError:
            return None
    return None


def _build_where(filters, alias=""):
    """把筛选条件转成 WHERE 片段与参数。"""
    filters = filters or {}
    prefix = f"{alias}." if alias else ""
    clauses = []
    params = []

    def as_list(value):
        if value is None or value == "":
            return []
        return value if isinstance(value, (list, tuple)) else [value]

    for field, column in (
        ("gender", "gender"),
        ("type", "type"),
        ("disease", "type"),
        ("department", "department"),
        ("docHospital", "docHospital"),
        ("hospital", "docHospital"),
    ):
        values = as_list(filters.get(field))
        if values:
            placeholders = ",".join(["%s"] * len(values))
            clauses.append(f"{prefix}{column} IN ({placeholders})")
            params.extend(values)

    age_min = _to_int(filters.get("ageMin"))
    age_max = _to_int(filters.get("ageMax"))
    # age 为 varchar，用 CAST 后比较；非数值会在 CAST 时变为 0，需同时限制格式
    if age_min is not None:
        clauses.append(f"CAST({prefix}age AS UNSIGNED) >= %s AND {prefix}age REGEXP '^[0-9]+$'")
        params.append(age_min)
    if age_max is not None:
        clauses.append(f"CAST({prefix}age AS UNSIGNED) <= %s AND {prefix}age REGEXP '^[0-9]+$'")
        params.append(age_max)

    # 年龄段多选（与前端筛选一致，避免"取首尾"造成区间空洞）
    bands = as_list(filters.get("ageBand"))
    if bands:
        band_clauses = []
        for band in bands:
            rng = parse_age_band(band)
            if rng:
                low, high = rng
                band_clauses.append(
                    f"(CAST({prefix}age AS UNSIGNED) >= %s AND CAST({prefix}age AS UNSIGNED) < %s "
                    f"AND {prefix}age REGEXP '^[0-9]+$')"
                )
                params.extend([low, high])
        if band_clauses:
            clauses.append("(" + " OR ".join(band_clauses) + ")")

    # 就诊时间（月日字符串）多选
    times = as_list(filters.get("time"))
    if times:
        placeholders = ",".join(["%s"] * len(times))
        clauses.append(f"{prefix}time IN ({placeholders})")
        params.extend(times)

    if not filters.get("includeMock"):
        clauses.append(f"{prefix}is_mock = 0")

    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


def describe_filters(filters):
    """生成人类可读的筛选说明，供图表与报告标注。"""
    filters = filters or {}
    parts = []
    if filters.get("gender"):
        g = filters["gender"]
        parts.append("性别=" + ("、".join(g) if isinstance(g, list) else str(g)))
    disease = filters.get("type") or filters.get("disease")
    if disease:
        parts.append("病种=" + ("、".join(disease) if isinstance(disease, list) else str(disease)))
    if filters.get("department"):
        d = filters["department"]
        parts.append("科室=" + ("、".join(d) if isinstance(d, list) else str(d)))
    hospital = filters.get("docHospital") or filters.get("hospital")
    if hospital:
        parts.append("医院=" + ("、".join(hospital) if isinstance(hospital, list) else str(hospital)))
    age_min = _to_int(filters.get("ageMin"))
    age_max = _to_int(filters.get("ageMax"))
    if age_min is not None or age_max is not None:
        parts.append(f"年龄={age_min if age_min is not None else '不限'}~{age_max if age_max is not None else '不限'} 岁")
    bands = filters.get("ageBand")
    if bands:
        parts.append("年龄段=" + ("、".join(bands) if isinstance(bands, (list, tuple)) else str(bands)))
    times = filters.get("time")
    if times:
        parts.append("就诊时间=" + ("、".join(times) if isinstance(times, (list, tuple)) else str(times)))
    return "；".join(parts) if parts else "全部记录"


# --------------------------------------------------------------------------
# 取数
# --------------------------------------------------------------------------

def fetch_cases(filters=None, limit=None, offset=0):
    filters = filters or {}
    where, params = _build_where(filters)
    sql = (
        f"SELECT {', '.join(CASE_COLUMNS)} FROM cases{where} ORDER BY id ASC"
    )
    if limit is not None:
        sql += " LIMIT %s OFFSET %s"
        params = params + [int(limit), int(offset)]

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(sql, params)
        return [_row_to_dict(r) for r in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()


def count_cases(filters=None):
    filters = filters or {}
    where, params = _build_where(filters)
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(f"SELECT COUNT(*) FROM cases{where}", params)
        return int(cursor.fetchone()[0])
    finally:
        cursor.close()
        conn.close()


# --------------------------------------------------------------------------
# 大屏总览
# --------------------------------------------------------------------------

def _count_by(cases, field):
    counter = {}
    for item in cases:
        key = item.get(field)
        if key is None or key == "":
            key = "未填写"
        counter[key] = counter.get(key, 0) + 1
    return counter


def _items(counter, total, limit=None):
    items = [
        {
            "name": name,
            "value": count,
            "share": round(count / total * 100, 1) if total else 0.0,
        }
        for name, count in counter.items()
    ]
    items.sort(key=lambda x: x["value"], reverse=True)
    return items[:limit] if limit else items


def build_overview(filters=None, *, cases=None):
    """构建大屏总览统计，所有分母/缺失均显式返回。"""
    cases = fetch_cases(filters) if cases is None else cases
    total = len(cases)

    # 性别
    male = sum(1 for c in cases if c.get("gender") == "男")
    female = sum(1 for c in cases if c.get("gender") == "女")
    unknown_gender = total - male - female

    # 年龄
    age_counter = {}
    age_valid = 0
    for c in cases:
        band = age_band(c.get("age"))
        if band:
            age_valid += 1
            age_counter[band] = age_counter.get(band, 0) + 1
    age_bins = [
        {"name": name, "value": age_counter.get(name, 0),
         "share": round(age_counter.get(name, 0) / age_valid * 100, 1) if age_valid else 0.0}
        for name, _, _ in AGE_BANDS
    ]

    # 病种 / 科室
    disease_counter = {}
    department_counter = {}
    hospital_counter = {}
    male_disease = {}
    female_disease = {}
    for c in cases:
        t = c.get("type") or "未填写"
        d = c.get("department") or "未填写"
        h = c.get("docHospital") or "未填写"
        disease_counter[t] = disease_counter.get(t, 0) + 1
        department_counter[d] = department_counter.get(d, 0) + 1
        hospital_counter[h] = hospital_counter.get(h, 0) + 1
        if c.get("gender") == "男":
            male_disease[t] = male_disease.get(t, 0) + 1
        elif c.get("gender") == "女":
            female_disease[t] = female_disease.get(t, 0) + 1

    disease_items = _items(disease_counter, total)
    department_items = _items(department_counter, total)
    hospital_items = _items(hospital_counter, total)
    male_items = _items(male_disease, male)
    female_items = _items(female_disease, female)

    # KPI 极值（与构成比同源）
    ages = [a for a in (_to_int(c.get("age")) for c in cases) if a is not None]
    kpi = {
        "total": total,
        "maxType": disease_items[0]["name"] if disease_items else None,
        "maxDepartment": department_items[0]["name"] if department_items else None,
        "maxHospital": hospital_items[0]["name"] if hospital_items else None,
        "maxAge": max(ages) if ages else None,
        "minAge": min(ages) if ages else None,
    }

    # 医院集中度 CR5
    top5 = sum(i["value"] for i in hospital_items[:5])
    cr5 = round(top5 / total * 100, 1) if total else 0.0

    # 身高 / 体重：各自按有效记录数求均值
    body_map = {}
    for c in cases:
        t = c.get("type") or "未填写"
        entry = body_map.setdefault(
            t, {"height_sum": 0.0, "height_n": 0, "weight_sum": 0.0, "weight_n": 0}
        )
        h = _to_float(c.get("height"))
        w = _to_float(c.get("weight"))
        if h is not None:
            entry["height_sum"] += h
            entry["height_n"] += 1
        if w is not None:
            entry["weight_sum"] += w
            entry["weight_n"] += 1

    body_items = []
    for name, value in body_map.items():
        body_items.append({
            "name": name,
            "height": round(value["height_sum"] / value["height_n"], 1) if value["height_n"] else None,
            "weight": round(value["weight_sum"] / value["weight_n"], 1) if value["weight_n"] else None,
            "heightValid": value["height_n"],
            "weightValid": value["weight_n"],
        })
    body_items.sort(key=lambda x: (x["height"] or 0), reverse=True)

    # 时间
    year_unknown = sum(1 for c in cases if int(c.get("year_known") or 0) != 1)
    series = sorted({c.get("time") for c in cases if c.get("time")})

    return {
        "total": total,
        "kpi": kpi,
        "filters": filters or {},
        "filterText": describe_filters(filters),
        "gender": {
            "male": male,
            "female": female,
            "unknown": unknown_gender,
            "total": total,
            "ratio": [round(female / total * 100, 1) if total else 0.0,
                      round(male / total * 100, 1) if total else 0.0],
            "denominator": total,
            "items": {"male": male_items, "female": female_items},
        },
        "age": {
            "bins": age_bins,
            "valid": age_valid,
            "missing": total - age_valid,
            "denominator": age_valid,
        },
        "disease": {
            "items": disease_items,
            "total": total,
            "missing": disease_counter.get("未填写", 0),
            "denominator": total,
        },
        "department": {
            "items": department_items,
            "total": total,
            "missing": department_counter.get("未填写", 0),
            "denominator": total,
        },
        "hospital": {
            "items": hospital_items,
            "top": hospital_items[0]["name"] if hospital_items else None,
            "cr5": cr5,
            "denominator": total,
        },
        "body": {
            "items": body_items,
            "note": "身高、体重分别按各自有效记录数求均值",
        },
        "time": {
            "yearUnknown": year_unknown,
            "distinct": series,
        },
        "meta": {
            "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": "medicalinfo.cases",
            "note": "构成比分母为该条件下记录总数；率类指标需外部人群分母，本系统不提供患病率",
        },
    }


# --------------------------------------------------------------------------
# 分组对比
# --------------------------------------------------------------------------

def group_compare(group_a, group_b, dimension="type", limit=None, *, cases_a=None, cases_b=None):
    """两组病例在指定维度上的计数与组内占比。"""
    dimension = dimension if dimension in DIMENSION_COLUMNS else "type"
    column = DIMENSION_COLUMNS[dimension]

    cases_a = fetch_cases(group_a) if cases_a is None else cases_a
    cases_b = fetch_cases(group_b) if cases_b is None else cases_b

    def counter(cases):
        result = {}
        for c in cases:
            key = c.get(column) or "未填写"
            result[key] = result.get(key, 0) + 1
        return result

    count_a, count_b = counter(cases_a), counter(cases_b)
    union = set(count_a) | set(count_b)
    ordered = sorted(union, key=lambda k: (-(count_a.get(k, 0) + count_b.get(k, 0)), k))
    if limit:
        ordered = ordered[:limit]

    total_a, total_b = len(cases_a), len(cases_b)
    return {
        "dimension": dimension,
        "dimensionLabel": DIMENSION_LABELS.get(dimension, dimension),
        "categories": ordered,
        "groups": [
            {
                "key": "A",
                "label": (group_a or {}).get("label") or "A 组",
                "total": total_a,
                "filterText": describe_filters(group_a),
                "items": [
                    {
                        "name": name,
                        "count": count_a.get(name, 0),
                        "share": round(count_a.get(name, 0) / total_a * 100, 1) if total_a else 0.0,
                    }
                    for name in ordered
                ],
            },
            {
                "key": "B",
                "label": (group_b or {}).get("label") or "B 组",
                "total": total_b,
                "filterText": describe_filters(group_b),
                "items": [
                    {
                        "name": name,
                        "count": count_b.get(name, 0),
                        "share": round(count_b.get(name, 0) / total_b * 100, 1) if total_b else 0.0,
                    }
                    for name in ordered
                ],
            },
        ],
        "meta": {
            "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "note": "组内占比 = 该组该类别记录数 / 该组记录总数；两组样本量不同时仍可比较",
        },
    }


def group_cases(group, dimension="type", name=None, limit=200, offset=0):
    """分组对比的下钻明细。"""
    filters = dict(group or {})
    filters.pop("label", None)
    if dimension in DIMENSION_COLUMNS and name:
        filters[DIMENSION_COLUMNS[dimension]] = [name]
    total = count_cases(filters)
    rows = fetch_cases(filters, limit=limit, offset=offset)
    return {
        "total": total,
        "rows": rows,
        "filterText": describe_filters(filters),
    }


# --------------------------------------------------------------------------
# 数据质量
# --------------------------------------------------------------------------

def quality_summary():
    """数据质量快照：缺失、重复、未知年份、模拟标记。"""
    cases = fetch_cases({"includeMock": True})
    total = len(cases)

    def missing(predicate):
        return sum(1 for c in cases if predicate(c))

    hash_counter = {}
    for c in cases:
        h = c.get("content_hash")
        if h:
            hash_counter[h] = hash_counter.get(h, 0) + 1
    dup_groups = [h for h, n in hash_counter.items() if n > 1]
    dup_rows = sum(hash_counter[h] for h in dup_groups)

    allergy_none = missing(lambda c: (c.get("allergy") or "").strip() == "无")
    allergy_blank = missing(lambda c: (c.get("allergy") or "").strip() == "")
    allergy_recorded = total - allergy_none - allergy_blank

    by_source = {}
    for c in cases:
        s = c.get("source") or "未标注"
        by_source[s] = by_source.get(s, 0) + 1

    fields = [
        ("content", "病例内容", missing(lambda c: not (c.get("content") or "").strip())),
        ("age", "年龄", missing(lambda c: _to_int(c.get("age")) is None)),
        ("gender", "性别", missing(lambda c: c.get("gender") not in ("男", "女"))),
        ("type", "病种", missing(lambda c: not (c.get("type") or "").strip())),
        ("department", "科室", missing(lambda c: not (c.get("department") or "").strip())),
        ("docHospital", "医院", missing(lambda c: not (c.get("docHospital") or "").strip())),
        ("detailUrl", "详情链接", missing(lambda c: not (c.get("detailUrl") or "").strip())),
        ("height", "身高", missing(lambda c: _to_float(c.get("height")) is None)),
        ("weight", "体重", missing(lambda c: _to_float(c.get("weight")) is None)),
        ("published_at", "完整日期", missing(lambda c: int(c.get("year_known") or 0) != 1)),
    ]

    return {
        "total": total,
        "duplicate": {
            "groups": len(dup_groups),
            "rows": dup_rows,
            "extraRows": dup_rows - len(dup_groups),
        },
        "yearUnknown": missing(lambda c: int(c.get("year_known") or 0) != 1),
        "mock": missing(lambda c: int(c.get("is_mock") or 0) == 1),
        "allergy": {
            "recorded": allergy_recorded,
            "none": allergy_none,
            "blank": allergy_blank,
        },
        "bySource": [{"name": k, "value": v} for k, v in by_source.items()],
        "fields": [
            {
                "field": key,
                "label": label,
                "missing": count,
                "missingPct": round(count / total * 100, 1) if total else 0.0,
            }
            for key, label, count in fields
        ],
        "meta": {
            "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "note": "缺失统计以全部记录为分母；重复按 content_hash 分组识别，仅提示疑似，删除前需人工核查",
        },
    }
