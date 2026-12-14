"""报告用统计学方法：率的置信区间、四格表检验、两组计量比较，以及研究对象一般特征表（表 1）。

检验选择遵循常用医学统计教材的规则：
  四格表：n ≥ 40 且所有理论频数 T ≥ 5 → Pearson χ²；n ≥ 40 且 1 ≤ T < 5 → 连续性校正 χ²；
          n < 40 或 T < 1 → Fisher 确切概率法。
  R×C 表：Pearson χ²（理论频数 < 5 的格子超过 1/5 时在结果中注明）。
  计量资料：x̄ ± s 用 Welch t 检验；M(P25, P75) 用 Mann-Whitney U 检验。
"""

import math
from functools import lru_cache

import numpy as np
from scipy import stats as sps

from medical_app.common.db import connect
from medical_app.cases import query

AGE_BANDS = ["0～17 岁", "18～29 岁", "30～44 岁", "45～59 岁", "60～74 岁", "≥75 岁"]
BMI_BANDS = [("偏瘦（<18.5）", 0, 18.5), ("正常（18.5～23.9）", 18.5, 24), ("超重（24.0～27.9）", 24, 28), ("肥胖（≥28.0）", 28, 999)]


# ---------------------------------------------------------------- 基础方法

def wilson(k, n, z=1.959964):
    """Wilson 得分法 95% 置信区间，返回 (下限, 上限)，比例形式。"""
    # 没有样本时区间上下界均不可估计，不能将它们写成零。
    if not n:
        return (None, None)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def fmt_p(p):
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return "—"
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def two_by_two(a, na, b, nb):
    """比较两组中某类别的构成：a/na 对 b/nb。返回 dict(method, stat, p)。"""
    table = np.array([[a, na - a], [b, nb - b]], dtype=float)
    n = table.sum()
    # 空行或空列使两组的构成无法比较，此时保留空检验结果。
    if n == 0 or (table.sum(axis=0) == 0).any() or (table.sum(axis=1) == 0).any():
        return {"method": "—", "stat": None, "p": None}
    expected = np.outer(table.sum(axis=1), table.sum(axis=0)) / n
    tmin = expected.min()
    # 样本量或最小期望频数过小时采用精确检验，其余情况再判断是否校正。
    if n < 40 or tmin < 1:
        _, p = sps.fisher_exact(table)
        return {"method": "Fisher", "stat": None, "p": float(p)}
    corrected = tmin < 5
    chi2, p, _, _ = sps.chi2_contingency(table, correction=corrected)
    return {"method": "χ²校正" if corrected else "χ²", "stat": float(chi2), "p": float(p)}


def r_by_c(table):
    """R×C 列联表 Pearson χ²。table 为二维列表（行=类别，列=组）。"""
    arr = np.array(table, dtype=float)
    # 删除两组都未出现的类别，避免空行导致期望频数为零。
    arr = arr[arr.sum(axis=1) > 0]
    if arr.shape[0] < 2 or (arr.sum(axis=0) == 0).any():
        return {"method": "—", "stat": None, "p": None, "df": None, "sparse": False}
    chi2, p, dof, expected = sps.chi2_contingency(arr, correction=False)
    # 记录低期望频数的单元格比例，供报告提示稀疏列联表的局限。
    sparse = (expected < 5).sum() > expected.size / 5
    return {"method": "χ²", "stat": float(chi2), "p": float(p), "df": int(dof), "sparse": bool(sparse)}


def describe_numbers(values):
    if not len(values):
        return None
    arr = np.asarray(values, dtype=float)
    q1, med, q3 = np.percentile(arr, [25, 50, 75])
    return {
        "n": int(arr.size),
        "mean": float(arr.mean()),
        "sd": float(arr.std(ddof=1)) if arr.size > 1 else 0.0,
        "median": float(med),
        "q1": float(q1),
        "q3": float(q3),
        "min": float(arr.min()),
        "max": float(arr.max()),
    }


def compare_numbers(a, b):
    if len(a) < 2 or len(b) < 2:
        return None
    # 两组均值比较允许方差不同，同时保留基于秩的双侧检验结果。
    t, pt = sps.ttest_ind(a, b, equal_var=False)
    u, pu = sps.mannwhitneyu(a, b, alternative="two-sided")
    return {"t": float(t), "pt": float(pt), "u": float(u), "pu": float(pu)}


# ---------------------------------------------------------------- 表 1：研究对象一般特征

@lru_cache(maxsize=32)
def _rows(scope):
    where, args = scope
    with connect() as c, c.cursor() as q:
        q.execute(
            f"""SELECT projection->>'$.sex' AS sex, projection->>'$.age' AS age,
                       projection->>'$.height' AS h, projection->>'$.weight' AS w
                FROM tcm_records WHERE {where}""",
            args,
        )
        return tuple((r["sex"], r["age"], r["h"], r["w"]) for r in q)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def _n(k):
    return f"{int(k):,}".replace(",", " ")


def _cell(k, n):
    return f"{_n(k)}（{k / n * 100:.1f}）" if n else "—"


def _ms(d):
    return f"{d['mean']:.1f}±{d['sd']:.1f}" if d else "—"


def _mq(d):
    return f"{d['median']:.0f}（{d['q1']:.0f}，{d['q3']:.0f}）" if d else "—"


def baseline(v, filters, after=None):
    """返回一般特征表：按性别分层（若范围已限定单一性别则只给合计列）。"""
    scope = query.scope(v, filters, after)
    rows = _rows(scope)
    groups = {"合计": rows, "女": [r for r in rows if r[0] == "女"], "男": [r for r in rows if r[0] == "男"]}
    # 只有男女两组都有样本才拆列，未知性别的医案仍计入合计。
    stratified = len(groups["女"]) > 0 and len(groups["男"]) > 0
    cols = ["合计", "女", "男"] if stratified else ["合计"]
    n = {k: len(groups[k]) for k in cols}

    def ages(g):
        return [a for a in (_num(r[1]) for r in g) if a is not None]

    def bmis(g, adults=True):
        out = []
        for _, a, h, w in g:
            a, h, w = _num(a), _num(h), _num(w)
            # 成人分析要求已知年龄且年满十八岁，身高和体重缺一时跳过该条。
            if h and w and (not adults or (a is not None and a >= 18)):
                b = w / (h / 100) ** 2
                if 10 <= b <= 60:
                    out.append(b)
        return out

    table = []
    meta = {"n": n, "stratified": stratified}

    # 年龄
    age = {k: describe_numbers(ages(groups[k])) for k in cols}
    cmp_age = compare_numbers(ages(groups["女"]), ages(groups["男"])) if stratified else None
    meta["age"] = age
    meta["ageTest"] = cmp_age
    table.append({
        "label": "年龄（岁，x̄±s）",
        "cells": [_ms(age[k]) for k in cols],
        "stat": f"t={cmp_age['t']:.2f}" if cmp_age else "",
        "p": fmt_p(cmp_age["pt"]) if cmp_age else "",
    })
    table.append({
        "label": "年龄（岁，M(P25，P75)）",
        "cells": [_mq(age[k]) for k in cols],
        "stat": f"U={cmp_age['u']:.0f}" if cmp_age else "",
        "p": fmt_p(cmp_age["pu"]) if cmp_age else "",
    })

    # 年龄分组
    def band_counts(g):
        counts = [0] * len(AGE_BANDS)
        for a in ages(g):
            counts[_age_band(a)] += 1
        return counts

    bands = {k: band_counts(groups[k]) for k in cols}
    valid = {k: sum(bands[k]) for k in cols}
    test = r_by_c([[bands["女"][i], bands["男"][i]] for i in range(len(AGE_BANDS))]) if stratified else None
    meta["ageBands"] = {"counts": bands, "valid": valid, "test": test}
    table.append({
        "label": "年龄分组〔n（%）〕",
        "cells": ["" for _ in cols],
        "stat": f"χ²={test['stat']:.2f}" if test and test["stat"] is not None else "",
        "p": fmt_p(test["p"]) if test else "",
        "group": True,
    })
    for i, name in enumerate(AGE_BANDS):
        table.append({"label": name, "cells": [_cell(bands[k][i], valid[k]) for k in cols], "indent": True})

    # BMI（成人）
    bmi = {k: describe_numbers(bmis(groups[k])) for k in cols}
    cmp_bmi = compare_numbers(bmis(groups["女"]), bmis(groups["男"])) if stratified else None
    meta["bmi"] = bmi
    if bmi["合计"]:
        table.append({
            "label": f"BMI（kg/m²，x̄±s）（成人，n={_n(bmi['合计']['n'])}）",
            "cells": [_ms(bmi[k]) for k in cols],
            "stat": f"t={cmp_bmi['t']:.2f}" if cmp_bmi else "",
            "p": fmt_p(cmp_bmi["pt"]) if cmp_bmi else "",
        })

        def bmi_counts(g):
            counts = [0] * len(BMI_BANDS)
            for b in bmis(g):
                for i, (_, lo, hi) in enumerate(BMI_BANDS):
                    if lo <= b < hi:
                        counts[i] += 1
                        break
            return counts

        bc = {k: bmi_counts(groups[k]) for k in cols}
        bv = {k: sum(bc[k]) for k in cols}
        btest = r_by_c([[bc["女"][i], bc["男"][i]] for i in range(len(BMI_BANDS))]) if stratified else None
        meta["bmiBands"] = {"counts": bc, "valid": bv, "test": btest}
        table.append({
            "label": "体重分类〔n（%）〕",
            "cells": ["" for _ in cols],
            "stat": f"χ²={btest['stat']:.2f}" if btest and btest["stat"] is not None else "",
            "p": fmt_p(btest["p"]) if btest else "",
            "group": True,
        })
        for i, (name, _, _) in enumerate(BMI_BANDS):
            table.append({"label": name, "cells": [_cell(bc[k][i], bv[k]) for k in cols], "indent": True})

    # 中医信息记录情况
    table.append({"label": "中医信息记录〔n（%）〕", "cells": ["" for _ in cols], "stat": "", "p": "", "group": True})
    totals = {k: query.totals(query.scope(v, dict(filters, sex=k), after) if k != "合计" else scope) for k in cols}
    for key in ("syndrome", "formula", "herb", "western"):
        cells = [_cell(totals[k]["coverage"][key], totals[k]["total"]) for k in cols]
        t = None
        if stratified:
            t = two_by_two(totals["女"]["coverage"][key], totals["女"]["total"], totals["男"]["coverage"][key], totals["男"]["total"])
        table.append({
            "label": f"有{query.COVERAGE[key]}记录",
            "cells": cells,
            "stat": (f"χ²={t['stat']:.2f}" if t and t["stat"] is not None else ("Fisher" if t and t["method"] == "Fisher" else "")),
            "p": fmt_p(t["p"]) if t else "",
            "indent": True,
        })
    unknown = len(rows) - len(groups["女"]) - len(groups["男"])
    header = ["项目"] + [f"{k}（n={_n(n[k])}）" for k in cols] + (["统计量", "P 值"] if stratified else [])
    return {"header": header, "rows": table, "meta": meta, "unknownSex": unknown}


def _age_band(a):
    for i, upper in enumerate((18, 30, 45, 60, 75)):
        if a < upper:
            return i
    return 5
