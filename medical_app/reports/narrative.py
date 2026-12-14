"""按医学学术论文（IMRaD）规范撰写报告全文。

结构：结构式摘要（目的 / 方法 / 结果 / 结论）+ 关键词 → 1 引言 → 2 资料与方法 → 3 结果
     → 4 讨论（主要发现 / 中医学阐释 / 局限性）→ 5 结论 → 参考文献。

原则：
  * 只做描述性统计与组间比较的客观表述，所有数字来自 composer / stats 的计算结果；
  * 中医学阐释仅引用教材层面的证候病机与方药功效常识，用"提示""可能"等审慎措辞，
    不作诊断、疗效或用药推荐；
  * 统计单位为"份医案"（数据无患者唯一标识）；
  * 参考文献只列可核实的标准与方法学文献，不虚构临床文献。
"""

MULTI = {"herb", "symptom"}


def date_cn(iso):
    """'2026-12-07T00:26:48' → '2026 年 12 月 7 日'"""
    y, m, d = iso[:10].split("-")
    return f"{int(y)} 年 {int(m)} 月 {int(d)} 日"

AGE_LABELS = ["0～17 岁", "18～29 岁", "30～44 岁", "45～59 岁", "60～74 岁", "≥75 岁"]


# ---------------------------------------------------------------- 格式

def num(n):
    """GB/T 15835 风格：千位以窄空格分隔。"""
    return f"{int(n):,}".replace(",", " ")


def pct(x, d=1):
    return "—" if x is None else f"{x * 100:.{d}f}%"


def ci(row):
    lo, hi = row.get("ci") or (None, None)
    return f"95%CI：{pct(lo)}～{pct(hi)}" if lo is not None else ""


def ptxt(test):
    if not test or test.get("p") is None:
        return "—"
    p = test["p"]
    ps = "P<0.001" if p < 0.001 else f"P={p:.3f}"
    if test["method"] == "Fisher":
        return f"Fisher 确切概率法，{ps}"
    return f"χ²={test['stat']:.2f}，{ps}"


def _q(name):
    return f"“{name}”"


# ---------------------------------------------------------------- 中医学知识（教材常识层面）

SYNDROME_KEYS = [
    ("肝郁", "肝失疏泄、气机郁滞，多与情志失调相关"),
    ("气滞", "气机阻滞、升降失常"),
    ("血瘀", "瘀血内阻、脉络不畅，属病理产物性证候"),
    ("痰", "痰浊内生、阻滞气机"),
    ("湿", "湿邪困阻、病势缠绵"),
    ("腑实", "邪热内结、腑气不通"),
    ("少阳", "邪犯少阳、枢机不利"),
    ("气虚", "脏腑功能减退、元气不足"),
    ("阴虚", "阴液亏损、虚热内生"),
    ("阳虚", "阳气虚衰、温煦失职"),
    ("血虚", "营血亏虚、脏腑失养"),
    ("脾", "脾失健运、运化失司"),
    ("肾", "肾之精气不足或气化失常"),
    ("热", "热邪内盛"),
    ("寒", "寒邪凝滞或阳气不足"),
    ("营卫", "营卫失和"),
]

FORMULAS = {
    "大柴胡汤": ("《伤寒论》", "和解少阳、内泻热结", ["少阳", "腑实", "热", "肝郁"]),
    "小柴胡汤": ("《伤寒论》", "和解少阳", ["少阳"]),
    "半夏泻心汤": ("《伤寒论》", "寒热平调、消痞散结", ["寒", "热", "痞", "脾"]),
    "肾气丸": ("《金匮要略》", "补肾助阳", ["肾", "阳虚"]),
    "金匮肾气丸": ("《金匮要略》", "补肾助阳", ["肾", "阳虚"]),
    "六味地黄丸": ("《小儿药证直诀》", "滋阴补肾", ["肾", "阴虚"]),
    "逍遥散": ("《太平惠民和剂局方》", "疏肝解郁、养血健脾", ["肝郁", "血虚", "脾"]),
    "四君子汤": ("《太平惠民和剂局方》", "益气健脾", ["气虚", "脾"]),
    "二陈汤": ("《太平惠民和剂局方》", "燥湿化痰、理气和中", ["痰", "湿"]),
    "补中益气汤": ("《内外伤辨惑论》", "补中益气、升阳举陷", ["气虚", "脾"]),
    "归脾汤": ("《正体类要》", "益气补血、健脾养心", ["气虚", "血虚", "脾"]),
    "血府逐瘀汤": ("《医林改错》", "活血化瘀、行气止痛", ["血瘀", "气滞"]),
    "桂枝汤": ("《伤寒论》", "解肌发表、调和营卫", ["营卫", "寒"]),
    "温胆汤": ("《三因极一病证方论》", "理气化痰、和胃利胆", ["痰"]),
    "柴胡疏肝散": ("《医学统旨》", "疏肝理气、活血止痛", ["肝郁", "气滞"]),
    "四逆散": ("《伤寒论》", "透邪解郁、疏肝理脾", ["肝郁", "气滞"]),
    "麻黄汤": ("《伤寒论》", "发汗解表、宣肺平喘", ["寒"]),
    "真武汤": ("《伤寒论》", "温阳利水", ["阳虚", "湿", "肾"]),
}

HERBS = {
    "甘草": "调和诸药，多作佐使", "生甘草": "清热解毒、调和诸药", "炙甘草": "补脾益气、调和诸药",
    "茯苓": "利水渗湿、健脾宁心", "白芍": "养血敛阴、柔肝止痛", "生白芍": "养血敛阴、柔肝止痛",
    "当归": "补血活血", "柴胡": "疏散退热、疏肝解郁", "黄芪": "补气升阳、益卫固表",
    "白术": "健脾益气、燥湿利水", "炒白术": "健脾益气、燥湿利水", "陈皮": "理气健脾、燥湿化痰",
    "半夏": "燥湿化痰、降逆止呕", "法半夏": "燥湿化痰", "姜半夏": "降逆止呕",
    "川芎": "活血行气、祛风止痛", "党参": "补中益气、健脾益肺", "熟地黄": "补血滋阴、益精填髓",
    "生地黄": "清热凉血、养阴生津", "黄芩": "清热燥湿、泻火解毒", "枳实": "破气消积、化痰散痞",
    "大黄": "泻下攻积、清热泻火", "桂枝": "发汗解肌、温通经脉", "丹参": "活血祛瘀、通经止痛",
    "山药": "补脾养胃、益肾", "麦冬": "养阴生津、润肺清心", "黄连": "清热燥湿、泻火解毒",
    "干姜": "温中散寒、回阳通脉", "大枣": "补中益气、养血安神", "生姜": "解表散寒、温中止呕",
    "酸枣仁": "养心补肝、宁心安神", "牡丹皮": "清热凉血、活血化瘀", "郁金": "活血止痛、行气解郁",
}


def _syndrome_notes(names):
    out = []
    for name in names:
        for key, desc in SYNDROME_KEYS:
            if key in name:
                out.append((name, desc))
                break
    return out


# ---------------------------------------------------------------- 3 结果：各模块文字

def _rank_text(r):
    rows, n, label, key = r["rows"], r["total"], r["label"], r["dimension"]
    if not rows or not n:
        return f"所选范围内无{label}记录。", ""
    if key == "sex":
        by = {x["name"]: x for x in rows}
        parts = [f"{k}性 {num(by[k]['count'])} 份（{pct(by[k]['share'])}）" for k in ("女", "男") if k in by]
        return "性别构成：" + "，".join(parts) + "。", ""
    if key == "ageBand":
        peak = max(rows, key=lambda x: x["count"])
        older = sum(x["count"] for x in rows if x["value"] >= 3)
        pname = AGE_LABELS[peak["value"]]
        return (
            f"年龄有效记录 {num(r['valid'] or 0)} 份。各年龄组中以 {pname}组最多，"
            f"{num(peak['count'])} 份（{pct(peak['share'])}，{ci(peak)}）；45 岁及以上合计 {pct(older / n)}。",
            f"年龄分布以 {pname}组最多（{pct(peak['share'])}）",
        )
    valid = r["valid"] or 0
    top = rows[:3]
    items = "、".join(f"{x['name']}（{num(x['count'])} 份，{pct(x['share'])}，{ci(x)}）" for x in top[:-1])
    if len(top) > 1:
        items += f"和{top[-1]['name']}（{num(top[-1]['count'])} 份，{pct(top[-1]['share'])}，{ci(top[-1])}）"
    else:
        items = f"{top[0]['name']}（{num(top[0]['count'])} 份，{pct(top[0]['share'])}，{ci(top[0])}）"
    text = (
        f"{num(n)} 份医案中有{label}记录者 {num(valid)} 份（记录完整率 {pct(valid / n)}），"
        f"共涉及 {num(r.get('distinct', len(rows)))} 种{label}。频数居前的依次为{items}。"
    )
    if key in MULTI:
        text += f"{label}按医案去重计数，一份医案可涉及多项，故各项构成比之和可超过 100%。"
    elif valid:
        conc = sum(x["count"] for x in rows) / valid
        text += f"前 {len(rows)} 位累计占有{label}记录医案的 {pct(conc)}，" + (
            "分布相对集中。" if conc >= 0.6 else "分布较为分散，呈明显长尾特征。" if conc < 0.3 else "集中程度中等。"
        )
    return text, f"{label}以{_q(rows[0]['name'])}最常见（{pct(rows[0]['share'])}）"


def _compare_text(r):
    a, b, label, rows = r["a"], r["b"], r["label"], r["rows"]
    if not rows:
        return f"两组均无{label}记录。", ""
    sig = [x for x in rows if x["test"]["p"] is not None and x["test"]["p"] < 0.05]
    strict = [x for x in sig if x["test"]["p"] < r["alpha"]]
    text = f"以{a['name']}（n={num(a['total'])}）与{b['name']}（n={num(b['total'])}）比较{label}构成（前 {len(rows)} 位）。"
    if sig:
        parts = []
        for x in sorted(sig, key=lambda y: y["test"]["p"])[:3]:
            hi, lo = (a["name"], b["name"]) if x["shareA"] >= x["shareB"] else (b["name"], a["name"])
            parts.append(
                f"{x['name']}在{hi}中的构成比高于{lo}（{a['name']} {pct(x['shareA'], 2)} vs {b['name']} {pct(x['shareB'], 2)}，{ptxt(x['test'])}）"
            )
        text += "；".join(parts) + "。"
        text += (
            f"经 Bonferroni 法校正（α′=0.05/{len(rows)}={r['alpha']:.4f}）后，"
            + (f"仍有 {len(strict)} 项差异具有统计学意义。" if strict else "上述差异均不再具有统计学意义，宜视为探索性结果。")
        )
        first = sorted(strict or sig, key=lambda y: y["test"]["p"])[0]
        if strict:
            headline = f"{a['name']}与{b['name']}比较，{label}{_q(first['name'])}的构成差异有统计学意义（校正后）"
        else:
            headline = f"{a['name']}与{b['name']}的{label}构成差异经多重比较校正后无统计学意义"
    else:
        text += f"各项构成比在两组间的差异均无统计学意义（P 均≥0.05）。"
        headline = f"{a['name']}与{b['name']}的{label}构成差异无统计学意义"
    return text, headline


def _change_text(r, version):
    if r.get("unavailable"):
        return r["unavailable"] + "。", ""
    label, rows = r["label"], r["rows"]
    text = (
        f"前期医案 {num(r['before'])} 份，其后新增医案 {num(r['added'])} 份，合计 {num(r['after'])} 份。"
        f"以新增医案与前期医案作为两独立样本比较{label}构成："
    )
    # 缺少可用检验结果的类别不参加显著性筛选。
    sig = [x for x in rows if x["test"]["p"] is not None and x["test"]["p"] < 0.05]
    if sig:
        parts = [
            f"{x['name']}由 {pct(x['shareBefore'], 2)} 变为 {pct(x['shareNew'], 2)}（{ptxt(x['test'])}）"
            for x in sorted(sig, key=lambda y: y["test"]["p"])[:3]
        ]
        text += "；".join(parts) + "，差异有统计学意义；其余各项差异无统计学意义。"
        headline = f"新增医案中{label}{_q(sorted(sig, key=lambda y: y['test']['p'])[0]['name'])}的构成与前期医案不同"
    else:
        text += f"前 {len(rows)} 位{label}的构成比差异均无统计学意义（P 均≥0.05），新增数据未改变{label}构成。"
        headline = f"新增医案与前期医案的{label}构成无统计学差异"
    return text, headline


def _trend_text(r):
    pts = r["points"]
    if not pts:
        return "暂无分批收集记录。", ""
    last = pts[-1]
    return (
        f"资料共分 {len(pts)} 批收集，累计纳入医案 {num(last['total'])} 份，"
        f"平均每批 {num(round(last['total'] / len(pts)))} 份，最后一批新增 {num(last['added'])} 份。",
        "",
    )


def _quality(items):
    # 缺失分母时保留未知状态，避免将无法计算的完整率归为低覆盖。
    good = [i["name"] for i in items if i["share"] is not None and i["share"] >= 0.9]
    mid = [i["name"] for i in items if i["share"] is not None and 0.3 <= i["share"] < 0.9]
    low = [i["name"] for i in items if i["share"] is not None and i["share"] < 0.3]
    return good, mid, low


def _quality_text(items):
    good, mid, low = _quality(items)
    parts = []
    if good:
        parts.append(f"{'、'.join(good)}的记录完整率≥90%")
    if mid:
        parts.append(f"{'、'.join(mid)}为 30%～90%")
    if low:
        parts.append(f"{'、'.join(low)}<30%")
    return "各变量记录完整率：" + "；".join(parts) + "。各项统计均以相应变量的有效记录为准，缺失值未作填补。"


def analyze(kind, result, version):
    if not result:
        return None
    # 指标卡和覆盖表使用不同字段名，先统一为同一种统计条目再生成文字。
    if kind in ("kpi", "coverage"):
        items = result["items"] if kind == "kpi" else result["rows"]
        _, _, low = _quality(items)
        return {"lead": _quality_text(items), "headline": f"{'、'.join(low[:2])}记录完整率偏低" if low else "", "takeaway": ""}
    if kind == "ranking":
        lead, head = _rank_text(result)
    elif kind == "compare":
        lead, head = _compare_text(result)
    elif kind == "change":
        lead, head = _change_text(result, version)
    elif kind == "trend":
        lead, head = _trend_text(result)
    else:
        return None
    return {"lead": lead, "headline": head, "takeaway": ""}


# ---------------------------------------------------------------- 全文

DIM_WORDS = {"syndrome": "证型", "formula": "方剂", "herb": "用药", "symptom": "主诉症状", "western": "西医诊断"}


def _baseline_text(report):
    b = report["baseline"]
    meta = b["meta"]
    n = report["total"]
    sexes = [r for r in report["coverage"] if r["key"] == "sex"]
    age = meta["age"]["合计"]
    text = f"本研究共纳入医案 {num(n)} 份"
    if meta["stratified"]:
        f, m = meta["n"]["女"], meta["n"]["男"]
        text += f"，其中女性 {num(f)} 份（{pct(f / n)}），男性 {num(m)} 份（{pct(m / n)}）"
        if b["unknownSex"]:
            text += f"，性别不详 {num(b['unknownSex'])} 份"
    text += "。"
    if age:
        text += (
            f"年龄有效记录 {num(age['n'])} 份，年龄 {age['min']:.0f}～{age['max']:.0f} 岁，"
            f"平均（{age['mean']:.1f}±{age['sd']:.1f}）岁，中位数 {age['median']:.0f}（{age['q1']:.0f}，{age['q3']:.0f}）岁"
        )
        t = meta.get("ageTest")
        if t:
            fa, ma = meta["age"]["女"], meta["age"]["男"]
            sig = "差异有统计学意义" if t["pt"] < 0.05 else "差异无统计学意义"
            ps = "P<0.001" if t["pt"] < 0.001 else f"P={t['pt']:.3f}"
            text += f"；女性（{fa['mean']:.1f}±{fa['sd']:.1f}）岁，男性（{ma['mean']:.1f}±{ma['sd']:.1f}）岁，{sig}（t={t['t']:.2f}，{ps}）"
        text += "。"
    bands = meta["ageBands"]
    if bands["valid"]["合计"]:
        counts = bands["counts"]["合计"]
        i = max(range(len(counts)), key=lambda k: counts[k])
        text += f"年龄分组以 {report_age_band(i)}组最多（{pct(counts[i] / bands['valid']['合计'])}）"
        test = bands.get("test")
        if test and test["p"] is not None:
            ps = "P<0.001" if test["p"] < 0.001 else f"P={test['p']:.3f}"
            text += f"，两性年龄分组构成{'差异有统计学意义' if test['p'] < 0.05 else '差异无统计学意义'}（χ²={test['stat']:.2f}，{ps}）"
        text += "。"
    bmi = meta.get("bmi", {}).get("合计")
    if bmi and meta.get("bmiBands"):
        bc, bv = meta["bmiBands"]["counts"]["合计"], meta["bmiBands"]["valid"]["合计"]
        text += (
            f"成人 BMI 有效记录 {num(bmi['n'])} 份，平均（{bmi['mean']:.1f}±{bmi['sd']:.1f}）kg/m²，"
            f"超重及肥胖合计 {pct((bc[2] + bc[3]) / bv) if bv else '—'}。"
        )
    text += "研究对象一般特征见表 1。"
    return text


def report_age_band(i):
    return AGE_LABELS[i]


def _discussion_tcm(report):
    rank = {b["data"]["dimension"]: b["data"] for b in report["blocks"] if b["type"] == "ranking" and b.get("data") and b["data"].get("rows")}
    paras = []
    syn = rank.get("syndrome")
    top_syn = [r["name"] for r in (syn["rows"][:3] if syn else [])] or ([report["top"]["syndrome"]] if report["top"].get("syndrome") not in (None, "—") else [])
    if top_syn:
        notes = _syndrome_notes(top_syn)
        s = f"证候方面，本组医案证型以{'、'.join(_q(x) for x in top_syn)}居前。"
        if notes:
            s += "从病机看，" + "；".join(f"{_q(n)}多属{d}" for n, d in notes) + "。"
        kinds = {"实": sum(1 for n in top_syn if any(k in n for k in ("郁", "瘀", "痰", "湿", "实", "热", "滞"))),
                 "虚": sum(1 for n in top_syn if "虚" in n)}
        if kinds["实"] > kinds["虚"]:
            s += "高频证型以实证或虚实夹杂为主，提示气机郁滞及痰、瘀等病理因素在该人群中较为突出。"
        elif kinds["虚"] > kinds["实"]:
            s += "高频证型以虚证为主，提示脏腑功能不足在该人群中较为常见。"
        if syn and syn["total"] and (syn["valid"] or 0) / syn["total"] < 0.7:
            s += f"需要指出的是，证型记录完整率仅 {pct(syn['valid'] / syn['total'])}，且原始证型名称未经标准化，同证异名及复合证型会使单一证型的构成比被分散。"
        paras.append(s)
    form = rank.get("formula")
    top_form = [r["name"] for r in (form["rows"][:3] if form else [])] or ([report["top"]["formula"]] if report["top"].get("formula") not in (None, "—") else [])
    if top_form:
        known = [(f, FORMULAS[f]) for f in top_form if f in FORMULAS]
        s = f"方剂方面，使用频次居前的为{'、'.join(_q(x) for x in top_form)}。"
        if known:
            s += "；".join(f"{_q(f)}出自{src}，功能{func}" for f, (src, func, _) in known) + "。"
            matched = [f for f, (_, _, keys) in known if top_syn and any(k in top_syn[0] for k in keys)]
            if matched:
                s += f"其中{_q(matched[0])}的功效与居首证型{_q(top_syn[0])}的病机相合，体现了“方证相应”的辨证用方思路。"
        s += "上述方剂多为经典名方，提示该数据集中的医案以经方及其加减应用较为常见。" if len(known) >= 2 else ""
        paras.append(s)
    herb = rank.get("herb")
    if herb:
        top_h = herb["rows"][:5]
        known = [(r["name"], HERBS[r["name"]]) for r in top_h if r["name"] in HERBS]
        s = f"用药方面，高频药物依次为{'、'.join(_q(r['name']) for r in top_h)}，其中{_q(top_h[0]['name'])}见于 {pct(top_h[0]['share'])} 的医案。"
        if known:
            s += "按《中药学》常规认识，" + "；".join(f"{n}{d}" for n, d in known[:4]) + "。"
        if any("甘草" in r["name"] for r in top_h[:2]):
            s += "甘草类药物使用频率最高，与其调和诸药、多作佐使的配伍地位相符。"
        paras.append(s)
    if not paras:
        paras.append("本报告所选章节未包含证型、方剂或药物的分布分析，故不作中医学阐释。")
    paras.append("需强调的是，上述阐释仅基于频数分布与中医学理论的一般认识，同一医案内的证、方、药共现不能等同于因果关系或疗效证据。")
    return paras


def period_text(report):
    p = report.get("period")
    if not p:
        return ""
    return range_cn(p["start"], p["end"])


def _hm(value):
    """取出 'YYYY-MM-DD HH:MM[:SS]' 或 ISO 串中的时分；纯日期返回空串。"""
    rest = str(value)[10:].lstrip("T ")
    return rest[:5] if len(rest) >= 5 and rest[2] == ":" else ""


def range_cn(start, end):
    s, e = date_cn(start + "T"), date_cn(end + "T")
    hs, he = _hm(start), _hm(end)
    if hs or he:
        hs, he = hs or "00:00", he or "23:59"
        if s == e:
            return f"{s} {hs}～{he}"
        return f"{s} {hs}至 {e} {he}"
    return s if s == e else f"{s}至 {e}"


def move(cur, prev):
    """正文中的变化表述：上升 / 下降 x 个百分点。"""
    if cur is None or prev is None:
        return ""
    d = (cur - prev) * 100
    return "基本持平" if abs(d) < 0.05 else f"{'上升' if d > 0 else '下降'} {abs(d):.1f} 个百分点"


def _delta(cur, prev, unit="", pct_points=False):
    if prev is None or cur is None:
        return "—"
    if pct_points:
        d = (cur - prev) * 100
        return "持平" if abs(d) < 0.05 else f"{'+' if d > 0 else ''}{d:.1f} 个百分点"
    d = cur - prev
    if abs(d) < 1e-9:
        return "持平"
    if isinstance(cur, int) and prev:
        return f"{'+' if d > 0 else ''}{num(d) if d > 0 else '-' + num(-d)}（{'+' if d > 0 else ''}{d / prev * 100:.1f}%）"
    return f"{'+' if d > 0 else ''}{d:.1f}{unit}"


def summary_section(report):
    """“总结”：以简明的工作汇报口吻概括本期情况、与上期比较及下一步建议，并给出指标一览表。"""
    cur, prev = report["current"], report.get("previous")
    period = report.get("period")
    cum = report.get("previousIsCumulative")
    n = cur["total"]
    this_label = f"本期（{period_text(report)}）" if period else "本期"
    # 累计版本和相邻时间段有不同的参照范围，摘要必须区分这两种表述。
    prev_short = "上一批次累计" if cum else "上期"
    prev_label = f"上期（{range_cn(period['prevStart'], period['prevEnd'])}）" if period and prev else prev_short

    def top(m, key):
        return m[key][0] if m and m.get(key) else None

    paras = []
    # 一、概况
    s = f"{this_label}共纳入医案 {num(n)} 份"
    if prev:
        s += f"，{prev_label}为 {num(prev['total'])} 份"
        if not cum and prev["total"]:
            d = n - prev["total"]
            s += f"，{'增加' if d > 0 else '减少' if d < 0 else '持平'}" + (f" {num(abs(d))} 份（{abs(d) / prev['total'] * 100:.1f}%）" if d else "")
        elif cum:
            s += f"，即本期新增 {num(n - prev['total'])} 份"
    elif period:
        s += "；上一等长时段内没有收集到医案，暂无环比数据"
    paras.append(("本期概况", s + "。"))
    # 二、人群
    if n:
        f = cur["female"] / n
        s = f"女性 {num(cur['female'])} 份（{pct(f)}），男性 {num(cur['male'])} 份（{pct(cur['male'] / n)}）"
        if cur["ageMean"] is not None:
            s += f"，平均年龄 {cur['ageMean']:.1f} 岁"
        if prev and prev["total"]:
            s += f"；女性占比较{prev_short}{move(f, prev['female'] / prev['total'])}"
        paras.append(("人群特征", s + "。"))
    # 三、证治特点
    parts = []
    for key, word in (("syndrome", "证型"), ("formula", "方剂"), ("herb", "药物")):
        items = cur.get(key) or []
        if not items:
            continue
        lead = items[0]
        t = f"最常见的{word}是{_q(lead['name'])}（{num(lead['count'])} 份，{pct(lead['share'])}）"
        if len(items) > 1:
            t += "，其次为" + "、".join(_q(x["name"]) for x in items[1:3])
        p0 = top(prev, key)
        if prev and p0:
            if p0["name"] == lead["name"]:
                t += f"，与{prev_short}一致"
            else:
                t += f"，{prev_short}居首的为{_q(p0['name'])}"
        parts.append(t)
    if parts:
        paras.append(("证治特点", "；".join(parts) + "。"))
    # 四、数据质量
    cov = cur["coverage"]
    s = f"证型、方剂记录率分别为 {pct(cov['syndrome'])}、{pct(cov['formula'])}，西医诊断记录率仅 {pct(cov['western'])}"
    if prev:
        s += f"；证型记录率较{prev_short}{move(cov['syndrome'], prev['coverage']['syndrome'])}"
    paras.append(("数据质量", s + "。"))
    # 五、建议
    tips = []
    if cov["syndrome"] is not None and cov["syndrome"] < 0.7:
        tips.append("证型记录率偏低且名称未统一，建议参照 GB/T 16751.2—2021 对证型名称进行规范化归并，以提高统计集中度")
    if cov["western"] is not None and cov["western"] < 0.3:
        tips.append("西医诊断等字段缺失较多，后续收集时宜补充记录，以便开展病证结合分析")
    lead_syn = top(cur, "syndrome")
    lead_form = top(cur, "formula")
    if lead_syn and lead_form:
        tips.append(f"可围绕{_q(lead_syn['name'])}及{_q(lead_form['name'])}开展专题分析，进一步考察其证—方—药对应关系")
    tips.append("持续按期收集与比较，关注主要证型、方剂构成的变化趋势")
    paras.append(("下一步建议", "；".join(f"{chr(9312 + i)}{t}" for i, t in enumerate(tips)) + "。"))

    # 指标一览表
    def row(label, c, p, d):
        return [label, c, p if prev else "—", d if prev else "—"]

    rows = [row("医案数（份）", num(n), num(prev["total"]) if prev else "", _delta(n, prev["total"]) if prev and not cum else (f"新增 {num(n - prev['total'])}" if prev else ""))]
    if n:
        rows.append(row("女性占比（%）", pct(cur["female"] / n)[:-1], pct(prev["female"] / prev["total"])[:-1] if prev and prev["total"] else "—",
                        _delta(cur["female"] / n, prev["female"] / prev["total"], pct_points=True) if prev and prev["total"] else "—"))
    rows.append(row("平均年龄（岁）", f"{cur['ageMean']:.1f}" if cur["ageMean"] is not None else "—",
                    f"{prev['ageMean']:.1f}" if prev and prev["ageMean"] is not None else "—",
                    _delta(cur["ageMean"], prev["ageMean"] if prev else None, " 岁")))
    for key, word in (("syndrome", "首位证型"), ("formula", "首位方剂"), ("herb", "首位药物")):
        c0, p0 = top(cur, key), top(prev, key)
        rows.append(row(word, f"{c0['name']}（{pct(c0['share'])}）" if c0 else "—", f"{p0['name']}（{pct(p0['share'])}）" if p0 else "—",
                        ("相同" if c0 and p0 and c0["name"] == p0["name"] else "变化") if c0 and p0 else "—"))
    for key, word in (("syndrome", "证型记录率（%）"), ("formula", "方剂记录率（%）")):
        rows.append(row(word, pct(cov[key])[:-1], pct(prev["coverage"][key])[:-1] if prev else "—",
                        _delta(cov[key], prev["coverage"][key] if prev else None, pct_points=True)))
    header = ["指标", "本期", prev_short, "变化"]
    note = (
        f"注：本期为 {period_text(report)}；上期为等长的前一时段（{range_cn(period['prevStart'], period['prevEnd'])}）。" if period and prev
        else f"注：本期为 {period_text(report)}；上一等长时段内无医案。" if period
        else "注：未限定统计时段，本期为全部纳入医案，参照为截至上一批次的累计医案。" if cum
        else ""
    )
    return {"paras": paras, "table": {"header": header, "rows": rows, "note": note}}


def paper(report, blocks):
    n = report["total"]
    v = report["versionId"]
    scope = report["scope"]
    kinds = {b["type"] for b in blocks}
    whole = scope == "全部医案"
    subject = "本组" if whole else f"“{scope}”"
    dims = [DIM_WORDS[b["dimension"]] for b in blocks if b["type"] == "ranking" and b.get("dimension") in DIM_WORDS]
    # 同一维度可以用于多个模块，摘要只保留它首次出现的位置。
    dims = list(dict.fromkeys(dims))
    has_cmp = "compare" in kinds
    has_chg = "change" in kinds
    meta = report["baseline"]["meta"]
    age = meta["age"]["合计"]
    findings = [b["analysis"]["headline"] for b in report["blocks"] if b.get("analysis") and b["analysis"].get("headline")]
    # 按模板顺序去掉重复结论，摘要最多引用六条不同的发现。
    findings = list(dict.fromkeys(findings))[:6]

    # ---- 摘要
    aim = f"描述{subject}中医医案的人群特征" + (f"及{'、'.join(dims)}分布特征" if dims else "")
    if has_cmp:
        aim += "，并比较不同人群间的构成差异"
    if has_chg:
        aim += "，评估新增医案对构成的影响"
    aim += "。"
    methods_abs = (
        (f"收集 {period_text(report)}的中医医案资料，" if report.get("period") else f"收集截至 {date_cn(report['versionTime'])}的中医医案资料，")
        + f"纳入{'全部' if scope == '全部医案' else '符合条件（' + scope + '）的'}医案共 {num(n)} 份，开展回顾性描述性分析。"
        "计数资料以频数、构成比及其 95% 置信区间（Wilson 法）表示，计量资料以 x̄±s 及 M（P25，P75）表示；"
        "组间比较采用 χ² 检验或 Fisher 确切概率法、Welch t 检验及 Mann-Whitney U 检验，多重比较采用 Bonferroni 法校正，检验水准 α=0.05。"
    )
    res = f"{num(n)} 份医案"
    if meta["stratified"]:
        res += f"中女性占 {pct(meta['n']['女'] / n)}"
    if age:
        res += f"，年龄（{age['mean']:.1f}±{age['sd']:.1f}）岁"
    res += "。"
    if findings:
        res += "；".join(findings) + "。"
    low = [r["name"] for r in report["coverage"] if r["share"] is not None and r["share"] < 0.3]
    concl = f"{subject}医案"
    if meta["stratified"]:
        concl += "以女性为主，" if meta["n"]["女"] > meta["n"]["男"] else "以男性为主，"
    if report["top"].get("syndrome") not in (None, "—"):
        concl += f"证型以{_q(report['top']['syndrome'])}最常见，常用方剂为{_q(report['top']['formula'])}。"
    else:
        concl += "构成特征见正文。"
    if low:
        concl += f"{'、'.join(low)}等变量记录完整率较低，限制了相关分析。"
    concl += "本研究为描述性证据，结论有待在规范化证候诊断标准与更大样本中进一步验证。"
    keywords = ["中医医案", "描述性研究"] + [
        {"证型": "证候分布", "方剂": "方剂", "用药": "用药规律", "主诉症状": "主诉症状", "西医诊断": "西医诊断"}[d] for d in dims
    ]
    if has_cmp:
        keywords.append("组间比较")
    keywords.append("数据挖掘")
    keywords = list(dict.fromkeys(keywords))[:7]

    # ---- 1 引言
    intro = [
        "中医医案是记录中医临床辨证论治过程的原始资料，承载着证候特征、治法方药及其变化的丰富信息。"
        "对医案资料开展系统的描述性分析，有助于把握特定人群的证候分布与遣方用药规律，为临床研究选题、教学示范及数据治理提供依据。",
        f"本研究以收集的公开中医医案资料为研究对象，{'；'.join(_objectives(dims, has_cmp, has_chg))}。",
    ]

    # ---- 2 资料与方法
    cond = "未设附加限定条件" if scope == "全部医案" else f"限定条件为“{scope}”"
    methods = [
        {"h": "资料来源", "p": [
            "研究资料来源于公开的中医医案资料，经结构化整理后纳入分析，"
            + (f"本次统计时段为 {period_text(report)}。" if report.get("period") else f"资料收集截至 {date_cn(report['versionTime'])}。")
            + "每份医案包含性别、年龄、主诉、现病史、证型、方剂及药物组成等信息。"
        ]},
        {"h": "纳入标准", "p": [
            f"纳入{'统计时段内收集' if report.get('period') else '资料收集期内'}的医案，{cond}，共 {num(n)} 份。"
            "因原始数据缺少可靠的患者唯一标识与就诊日期，统计单位为“份医案”，同一患者的多次就诊可能被分别计入。"
        ]},
        {"h": "变量定义", "p": [
            "性别、年龄按原始记录提取，年龄限定于 0～125 岁并分为 0～17、18～29、30～44、45～59、60～74、≥75 岁 6 组；"
            "身高 30～250 cm、体重 1～350 kg 视为有效值，体质指数（BMI）=体重（kg）/身高²（m²），"
            "成人（≥18 岁）参照 WS/T 428—2013《成人体重判定》分为偏瘦、正常、超重及肥胖[2]。",
            "证型、方剂与西医诊断按原始文本完整匹配归类，未作同义词合并与证候规范化处理（规范化可参照 GB/T 16751.2—2021[1]）；"
            "药味自药物组成文本中识别药名并按医案去重，主诉关键词由主诉文本按词表匹配提取。缺失值不予填补，各变量以其有效记录为准，并报告记录完整率。",
        ]},
        {"h": "统计学方法", "p": [
            "采用 Python（SciPy）进行统计分析，报告撰写参照 STROBE 观察性研究报告规范[3]。"
            "计数资料以频数及构成比（%）表示，构成比的 95% 置信区间采用 Wilson 得分法计算[4]；"
            "计量资料以 x̄±s 及 M（P25，P75）表示，两组比较分别采用 Welch t 检验及 Mann-Whitney U 检验。",
            "两组构成比较：总例数≥40 且所有理论频数 T≥5 时采用 Pearson χ² 检验，1≤T<5 时采用连续性校正 χ² 检验，"
            "总例数<40 或 T<1 时采用 Fisher 确切概率法；R×C 表采用 Pearson χ² 检验。"
            "同一维度多个类别逐一比较时，采用 Bonferroni 法校正检验水准。"
            + ("前后批次资料以新增医案与前期医案作为两独立样本进行比较。" if has_chg else "")
            + "以 P<0.05 为差异有统计学意义。"
        ]},
    ]

    # ---- 4 讨论
    disc_main = (
        f"本研究对 {num(n)} 份中医医案进行了描述性分析。"
        + (f"主要发现包括：{'；'.join(findings)}。" if findings else "")
        + (f"研究对象以 45 岁及以上中老年人群为主，" if meta["ageBands"]["valid"]["合计"] and sum(meta["ageBands"]["counts"]["合计"][3:]) / meta["ageBands"]["valid"]["合计"] > 0.5 else "")
        + ("女性占比明显高于男性，" if meta["stratified"] and meta["n"]["女"] > 1.3 * meta["n"]["男"] else "")
        + "这一人群构成可能与医案来源（门诊就诊人群及病种分布）有关，在解读证型与方药分布时应予考虑。"
    )
    cov = {r["key"]: r for r in report["coverage"]}
    limits = [
        "医案来源于公开医案资料，并非随机抽样，可能存在选择偏倚，结果不宜外推为人群患病率或证候流行率。",
        f"部分关键变量记录不全（证型完整率 {pct(cov['syndrome']['share'])}、方剂 {pct(cov['formula']['share'])}"
        + (f"、{'、'.join(low)}均<30%" if low else "")
        + "），且证型、方剂名称未经标准化，同证异名与复合证型可能导致构成比被分散低估。",
        "缺少患者唯一标识与就诊时间，无法区分初诊与复诊，亦不能开展时间趋势、预后或疗效分析；前后批次比较反映的是资料收集批次的差异，而非时间变化。",
        "药味与主诉关键词基于文本规则提取，未识别否定语境与剂量信息，存在一定的信息提取误差。",
        "本研究为横断面描述性分析，虽对多重比较进行了校正，所示差异与共现关系仍属探索性结果，不代表因果关联或临床疗效。",
    ]
    discussion = [
        {"h": "主要发现", "p": [disc_main]},
        {"h": "中医学阐释", "p": _discussion_tcm(report)},
        {"h": "局限性", "p": [f"本研究存在以下局限：{'；'.join(f'{chr(9312 + i)}{t.rstrip(chr(12290))}' for i, t in enumerate(limits))}。"]},
    ]

    # ---- 5 结论
    conclusion = concl

    references = [
        "国家市场监督管理总局, 国家标准化管理委员会. 中医临床诊疗术语 第2部分：证候：GB/T 16751.2—2021[S]. 北京: 中国标准出版社, 2021.",
        "中华人民共和国国家卫生和计划生育委员会. 成人体重判定：WS/T 428—2013[S]. 北京: 中国标准出版社, 2013.",
        "von Elm E, Altman DG, Egger M, et al. The Strengthening the Reporting of Observational Studies in Epidemiology (STROBE) statement: guidelines for reporting observational studies[J]. Lancet, 2007, 370(9596): 1453-1457.",
        "Wilson EB. Probable inference, the law of succession, and statistical inference[J]. J Am Stat Assoc, 1927, 22(158): 209-212.",
    ]

    summary = {
        "abstract": f"目的：{aim}方法：{methods_abs}结果：{res}结论：{concl}",
        "findings": findings,
        "conclusions": [conclusion],
    }
    return {
        "date": date_cn(report["generatedAt"].replace(" ", "T")),
        "period": period_text(report),
        "summarySection": summary_section(report),
        "abstract": {"objective": aim, "methods": methods_abs, "results": res, "conclusion": concl},
        "keywords": keywords,
        "introduction": intro,
        "methods": methods,
        "baselineText": _baseline_text(report),
        "discussion": discussion,
        "conclusion": conclusion,
        "references": references,
        "summary": summary,
    }


def _objectives(dims, has_cmp, has_chg):
    goals = ["研究目的为：①描述研究对象的人口学特征与变量记录完整情况"]
    i = 2
    if dims:
        goals.append(f"{chr(9311 + i)}分析{'、'.join(dims)}的分布特征")
        i += 1
    if has_cmp:
        goals.append(f"{chr(9311 + i)}比较不同人群间的构成差异")
        i += 1
    if has_chg:
        goals.append(f"{chr(9311 + i)}评估新增医案与前期医案的构成差异")
    return goals
