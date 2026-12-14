"""Home panels over a single committed version."""

from collections import Counter, defaultdict
from functools import lru_cache
import json
from sys import intern

from pymysql.cursors import SSDictCursor

from medical_app.common.db import connect
from medical_app.collection.projection import COVERAGE, covered, selector

SEXES = ("女", "男", "")


def top(counts, maximum):
    # 频次相同时按名称排序，保证多次请求选出的前几项一致。
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:maximum]


def relation(rows):
    # 桑基图逐层筛选。先限定三项都有记录的医案，再依次选择证型、方剂和药味。
    complete = [row for row in rows if row["syndrome"] and row["formula"] and row["herbs"]]
    syndromes = {name for name, _ in top(Counter(row["syndrome"] for row in complete), 4)}
    candidates = [row for row in complete if row["syndrome"] in syndromes]
    formulas = {name for name, _ in top(Counter(row["formula"] for row in candidates), 6)}
    included = [row for row in candidates if row["formula"] in formulas]
    herbs = {name for name, _ in top(Counter(herb for row in included for herb in row["herbs"]), 6)}
    links = Counter()
    support = Counter()
    cases = 0
    for row in included:
        terms = herbs.intersection(row["herbs"])
        if terms:
            # 同一条医案可以贡献多条药味关联，但图中的医案总数只加一次。
            cases += 1
            links[(0, row["syndrome"], row["formula"])] += len(terms)
            links.update((1, row["formula"], term) for term in terms)
    # Link widths count selected herb occurrences. Support follows the pair selector.
    # 支持数按完整医案中的两项组合计算，和按药味次数绘制的线宽分开维护。
    for row in complete:
        if row["formula"] in formulas:
            support[(0, row["syndrome"], row["formula"])] += 1
            for term in herbs.intersection(row["herbs"]):
                support[(1, row["formula"], term)] += 1
    ordered = top(links, len(links))
    return {
        "cases": cases,
        "links": [[*key, value] for key, value in ordered],
        "support": [support[key] for key, value in ordered],
    }


# 在同一批筛选结果上生成各个图表，缺失项只影响对应指标。
def summarize(rows, batches):
    ages = [[0, 0, 0] for _ in range(6)]
    demographics = [[[], []] for _ in ages]
    age_symptoms = [Counter() for _ in ages]
    symptoms, herbs, formulas, syndromes, fields = (Counter() for _ in range(5))
    by_sex = {sex: Counter() for sex in SEXES}
    sex_totals = Counter()
    diagnostics = [0] * 4
    counts_by_batch = defaultdict(lambda: {"summary": [0] * 4, "diagnosis": [0] * 4})
    medication = 0
    for row in rows:
        symptoms.update(row["symptoms"])
        herbs.update(row["herbs"])
        sex_totals[row["sex"]] += 1
        by_sex[row["sex"]].update(row["symptoms"])
        diagnostics[row["diagnosis"]] += 1
        medication += row["medication"]
        if row["formula"]:
            formulas[row["formula"]] += 1
        if row["syndrome"]:
            syndromes[row["syndrome"]] += 1
        fields.update(field for field in COVERAGE if covered(row, field))
        band = row["ageBand"]
        # 未知年龄仍计入总数，年龄分布和分段体征统计只接收有分组的医案。
        if band is not None:
            ages[band][SEXES.index(row["sex"])] += 1
            age_symptoms[band].update(row["symptoms"])
            for i, field in enumerate(("weight", "height")):
                if row[field] is not None:
                    demographics[band][i].append(row[field])
        # 按批次单独保存增量，后续可以在不重查数据库的情况下计算累计趋势。
        counts = counts_by_batch[row["batch"]]
        counts["diagnosis"][row["diagnosis"]] += 1
        for i, value in enumerate((1, row["medication"], bool(row["syndrome"]), bool(row["western"]))):
            counts["summary"][i] += value

    words = [name for name, _ in top(symptoms, 5)]
    common = [name for name, _ in top(herbs, 5)]
    pairs = [[0] * len(common) for _ in common]
    for row in rows:
        matched = [index for index, term in enumerate(common) if term in row["herbs"]]
        # 每个药对只访问一次，排除自身配对和正反顺序造成的重复。
        for index, left in enumerate(matched):
            for right in matched[:index]:
                pairs[left][right] += 1

    running = [0] * 4
    trend = []
    # 依次累加各批数量，某批没有匹配记录时仍保留该版本的时间点。
    for batch in batches:
        counts = counts_by_batch[batch["id"]]
        running = [a + b for a, b in zip(running, counts["summary"])]
        trend.append(
            {
                "id": batch["id"],
                "at": batch["at"],
                "label": batch["label"],
                "total": running,
                "diagnosis": counts["diagnosis"],
            }
        )
    return {
        "count": len(rows),
        "medication": medication,
        "ages": ages,
        "ageMissing": len(rows) - sum(map(sum, ages)),
        "body": [
            [
                {"value": round(sum(values) / len(values), 1) if values else None, "n": len(values)}
                for values in band
            ]
            for band in demographics
        ],
        "symptoms": top(symptoms, 6),
        "syndromes": top(syndromes, 6),
        "formulas": top(formulas, 9),
        "coverage": [fields[field] for field in COVERAGE],
        "diagnosis": diagnostics,
        "radar": {
            "words": words,
            "series": [[by_sex[sex][word] for word in words] for sex in SEXES[:2]],
            "totals": [sex_totals[sex] for sex in SEXES[:2]],
        },
        "heat": {
            "words": words[:4],
            "counts": [[counter[word] for word in words[:4]] for counter in age_symptoms],
        },
        "herbs": {"words": common, "counts": pairs},
        "flow": relation(rows),
        "trend": trend[-30:],
        "trendBase": trend[-31] if len(trend) > 30 else {"label": "采集前", "total": [0] * 4},
        "details": [
            {key: row[key] for key in ("id", "age", "sex", "symptoms", "syndrome", "formula")}
            for row in rows[-8:][::-1]
        ],
    }


def detail_page(rows):
    keys = ("id", "age", "sex", "symptoms", "syndrome", "formula")
    return {
        "details": [{k: r[k] for k in keys} for r in rows],
        # 以本页最后一条医案作为下一页的排他边界，避免相邻两页重叠。
        "before": rows[-1]["cursor"] if rows else None,
    }


def older_details(sex, kind, parts, before):
    match = selector(kind, parts)
    rows = []
    with connect() as c, c.cursor() as q:
        # 每次多读一批后执行图表筛选，直到凑够一页或耗尽可用记录。
        while len(rows) < 50:
            q.execute(
                """SELECT projection,batch_id,seq FROM tcm_records
                         WHERE batch_id<=%s AND seq<%s ORDER BY seq DESC LIMIT 500""",
                before,
            )
            chunk = q.fetchall()
            for item in chunk:
                before = (item["batch_id"], item["seq"])
                row = json.loads(item["projection"])
                if (not sex or row["sex"] == sex) and match(row):
                    rows.append(dict(row, cursor=before))
                    if len(rows) == 50:
                        break
            if len(chunk) < 500:
                break
    return detail_page(rows)


@lru_cache(maxsize=24)
def aggregate(version, sex, kind, parts):
    rows = []
    match = selector(kind, parts)
    with connect() as c, c.cursor() as q:
        q.execute("SELECT id,completed_at FROM tcm_batches WHERE id<=%s ORDER BY id", (version,))
        batches = [
            {
                "id": b["id"],
                "at": b["completed_at"].isoformat(),
                "label": "首次采集" if i == 0 else f"第 {i} 批",
            }
            for i, b in enumerate(q)
        ]
        # 流式游标逐条读取投影，只把符合当前筛选的医案保留给统计函数。
        with c.cursor(SSDictCursor) as stream:
            stream.execute(
                "SELECT seq,batch_id,projection FROM tcm_records WHERE batch_id<=%s ORDER BY seq",
                (version,),
            )
            for item in stream:
                row = json.loads(item["projection"])
                if (not sex or row["sex"] == sex) and match(row):
                    for key in ("herbs", "symptoms"):
                        row[key] = [intern(s) for s in row[key]]
                    row.update(batch=item["batch_id"], cursor=(item["batch_id"], item["seq"]))
                    rows.append(row)
    # 统计使用全部匹配行，首页明细只展示其中最新的 50 条。
    return {**summarize(rows, batches), **detail_page(rows[-50:][::-1])}
