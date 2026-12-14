"""按报告模板组合统计结果，并导出 Word。

模板本身保存在前端（浏览器本地 + JSON 导入导出），后端只接收"本次生成用到的模块清单"，
在同一个采集版本上计算全部模块，保证预览与导出的数字一致。

模块类型（block.type）：
  text      文字段落（内容由前端提供，支持变量，后端不计算）
  note      说明 / 免责声明（同上）
  kpi       指标卡：医案总数 + 选定字段的有效条数
  coverage  字段覆盖表：全部字段的有效条数与覆盖率
  ranking   维度排行：dimension 前 limit 项
  compare   两组对比：在报告范围内再分 A / B 两组，比较 dimension 的组内占比
  change    跨版本变化：afterVersionId → 报告版本，比较 dimension 占比并给出区间新增
  trend     采集趋势：报告范围内每个采集批次的新增与累计医案数
"""

import base64
import binascii
import io
from datetime import datetime, timedelta, timezone

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from flask import request, send_file
from werkzeug.exceptions import BadRequest

from medical_app.common.db import connect
from medical_app.cases import query
from . import narrative, stats

BLOCK_TYPES = {"text", "note", "kpi", "coverage", "ranking", "compare", "change", "trend"}
MAX_BLOCKS = 30
MAX_LIMIT = 30
MAX_IMAGE = 3 * 1024 * 1024
MAX_EXPORT_BODY = 16 * 1024 * 1024
NATURAL_ORDER = {"ageBand", "sex"}
NUMERALS = "一二三四五六七八九十"


def _now_text():
    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")


def _limit(value, default=10):
    if value is None:
        return default
    return query.integer(value, 1, MAX_LIMIT)


def _share(count, total):
    return round(count / total, 4) if total else None


def _merge(base, extra):
    """组内筛选叠加在报告范围之上，同名条件以组内为准。"""
    if extra is None:
        extra = {}
    if not isinstance(extra, dict):
        raise BadRequest("分组条件应为对象")
    # 每组都从基础条件副本开始，避免后一组继承前一组的临时筛选。
    merged = dict(base)
    merged.update(extra)
    return merged


def _ranked(scope, key, limit):
    data = query.counts(scope, key)
    if key in NATURAL_ORDER:
        order = sorted(data, key=lambda k: (int(k) if key == "ageBand" else k))
    else:
        order = sorted(data, key=lambda k: (-data[k], k))[:limit]
    return [dict(query.category(key, k), count=data[k]) for k in order]


def _coverage_rows(metrics):
    n = metrics["total"]
    return [
        {"key": k, "name": query.COVERAGE[k], "count": x, "share": _share(x, n)}
        for k, x in metrics["coverage"].items()
    ]


def _trend(version_id, where, args):
    with connect() as c, c.cursor() as q:
        # 筛选条件放在左连接中，某批即使没有命中医案也会保留一个零值点。
        q.execute(
            f"""SELECT b.id AS v, b.completed_at AS at, COUNT(r.seq) AS n
                FROM tcm_batches b LEFT JOIN tcm_records r ON r.batch_id=b.id AND {where}
                WHERE b.id<=%s GROUP BY b.id, b.completed_at ORDER BY b.id""",
            (*args, version_id),
        )
        rows = list(q)
    total, points = 0, []
    for row in rows:
        total += row["n"]
        points.append(
            {"versionId": row["v"], "completedAt": row["at"].isoformat(), "added": row["n"], "total": total}
        )
    return points


def _compute(block, v, filters, scope, metrics, after=None):
    kind = block["type"]
    n = metrics["total"]
    # 纯文本和备注只提供展示内容，无须发起统计查询。
    if kind in ("text", "note"):
        return None
    if kind == "kpi":
        fields = block.get("fields") or ["age", "syndrome", "formula", "herb"]
        if not isinstance(fields, list) or len(fields) > len(query.COVERAGE):
            raise BadRequest("指标字段无效")
        items = []
        for key in fields:
            if key not in query.COVERAGE:
                raise BadRequest("指标字段无效")
            # 指标卡使用各字段的有效记录数，所有卡片共用当前筛选的医案总数作分母。
            x = metrics["coverage"][key]
            items.append({"key": key, "name": query.COVERAGE[key], "count": x, "share": _share(x, n)})
        return {"total": n, "items": items}
    if kind == "coverage":
        return {"total": n, "rows": _coverage_rows(metrics)}
    if kind == "trend":
        where, args = scope
        points = [p for p in _trend(v, where, args) if after is None or p["versionId"] > after]
        total = 0
        for p in points:
            total += p["added"]
            p["total"] = total
        return {"points": points}
    key = query.dimension(block.get("dimension"))
    limit = _limit(block.get("limit"))
    if kind == "ranking":
        rows = _ranked(scope, key, limit)
        valid = metrics["coverage"].get("age" if key == "ageBand" else key)
        for row in rows:
            row["share"] = _share(row["count"], n)
            row["ci"] = list(stats.wilson(row["count"], n))
        distinct = len(query.counts(scope, key))
        return {
            "dimension": key,
            "label": query.DIMENSIONS[key],
            "total": n,
            "valid": valid,
            "distinct": distinct,
            "rows": rows,
        }
    if kind == "compare":
        groups = []
        for side in ("groupA", "groupB"):
            spec = block.get(side) or {}
            if not isinstance(spec, dict):
                raise BadRequest("分组条件应为对象")
            groups.append(query.scope(v, _merge(filters, spec.get("filters")), after))
        result = query.compare(groups[0], groups[1], key, limit)
        na, nb = result["a"]["total"], result["b"]["total"]
        rows = []
        for item in result["items"]:
            test = stats.two_by_two(item["a"], na, item["b"], nb)
            rows.append(dict(item, shareA=_share(item["a"], na), shareB=_share(item["b"], nb), test=test))
        alpha = 0.05 / len(rows) if rows else 0.05
        return {
            "alpha": alpha,
            "dimension": key,
            "label": query.DIMENSIONS[key],
            "a": {"name": _group_name(block.get("groupA"), "A 组"), "total": na},
            "b": {"name": _group_name(block.get("groupB"), "B 组"), "total": nb},
            "rows": rows,
        }
    if kind == "change":
        # 按时段统计时，比较对象固定为“本时段之前的医案”与“本时段新增医案”
        start = after if after is not None else block.get("afterVersionId")
        if start is None:
            return {"unavailable": "所选范围之前没有更早的医案，无法比较前期与新增医案"}
        start = query.version(query.integer(start))
        if start >= v:
            return {"unavailable": "所选范围之前没有更早的医案，无法比较前期与新增医案"}
        before, after = query.scope(start, filters), scope
        added_scope = query.scope(v, filters, start)
        added = query.totals(added_scope)
        added_counts = query.counts(added_scope, key)
        result = query.compare(before, after, key, limit)
        nb, na = result["a"]["total"], result["b"]["total"]
        rows = []
        for item in result["items"]:
            new = added_counts.get(item["value"] if key != "ageBand" else str(item["value"]), 0)
            # 既有医案（≤起始版本）与新增医案（区间内）为互不重叠的两组，可做独立样本检验
            test = stats.two_by_two(item["a"], nb, new, added["total"])
            rows.append(
                dict(
                    item,
                    new=new,
                    shareBefore=_share(item["a"], nb),
                    shareAfter=_share(item["b"], na),
                    shareNew=_share(new, added["total"]),
                    test=test,
                )
            )
        return {
            "alpha": 0.05 / len(rows) if rows else 0.05,
            "dimension": key,
            "label": query.DIMENSIONS[key],
            "afterVersionId": start,
            "before": nb,
            "after": na,
            "added": added["total"],
            "rows": rows,
        }
    raise BadRequest("不支持的报告模块")


def _group_name(spec, fallback):
    if isinstance(spec, dict) and isinstance(spec.get("name"), str) and spec["name"].strip():
        return spec["name"].strip()[:30]
    return fallback


def _blocks(data):
    blocks = data.get("blocks")
    if not isinstance(blocks, list) or not 1 <= len(blocks) <= MAX_BLOCKS:
        raise BadRequest(f"报告模块应为 1 至 {MAX_BLOCKS} 个")
    # 先验证每个模块的类型和编号，后续据编号关联自定义文字与图表。
    for block in blocks:
        if not isinstance(block, dict) or block.get("type") not in BLOCK_TYPES:
            raise BadRequest("不支持的报告模块")
        if not isinstance(block.get("id"), str) or not 1 <= len(block["id"]) <= 64:
            raise BadRequest("报告模块缺少编号")
    return blocks


def _parse_time(text, end=False):
    if not isinstance(text, str) or not text.strip():
        raise BadRequest("请选择完整的起止日期")
    text = text.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            value = datetime.strptime(text, fmt)
        except ValueError:
            continue
        if fmt == "%Y-%m-%d" and end:
            value = value.replace(hour=23, minute=59, second=59)
        return value
    raise BadRequest("日期格式应为 YYYY-MM-DD")


def _resolve_period(period):
    """把起止日期换算为采集批次区间 (afterVersionId, versionId]，并给出等长的上一时段。"""
    if not period:
        return None
    if not isinstance(period, dict):
        raise BadRequest("统计时段格式无效")
    start, end = _parse_time(period.get("start")), _parse_time(period.get("end"), end=True)
    if start > end:
        raise BadRequest("开始日期不能晚于结束日期")
    if (end - start).days > 3660:
        raise BadRequest("统计时段不能超过 10 年")
    with connect() as c, c.cursor() as q:
        q.execute("SELECT id, completed_at FROM tcm_batches ORDER BY id")
        batches = [(r["id"], r["completed_at"]) for r in q]
    # 时间范围按批次完成时间划定，和患者的就诊日期无关。
    inside = [b for b, at in batches if start <= at <= end]
    if not inside:
        raise BadRequest("所选时段内没有收集到医案，请调整起止日期")
    before = [b for b, at in batches if at < start]
    length = end - start
    # 上一期结束于本期开始前一秒，避免两期同时包含边界上的批次。
    prev_start = start - length - timedelta(seconds=1)
    prev_inside = [b for b, at in batches if prev_start <= at < start]
    prev_before = [b for b, at in batches if at < prev_start]
    # 前端只传日期时保持纯日期；传了时分（精确到分钟的时段）才在报告中写出时分
    timed = any(":" in str(period.get(k) or "") for k in ("start", "end"))
    fmt = "%Y-%m-%d %H:%M" if timed else "%Y-%m-%d"
    return {
        "start": start.strftime(fmt),
        "end": end.strftime(fmt),
        "versionId": max(inside),
        "afterVersionId": max(before) if before else None,
        "batches": len(inside),
        "prev": (max(prev_inside), max(prev_before) if prev_before else None) if prev_inside else None,
        "prevStart": prev_start.strftime(fmt),
        "prevEnd": (start - timedelta(seconds=1)).strftime(fmt),
    }


def _previous_version(v):
    with connect() as c, c.cursor() as q:
        q.execute("SELECT MAX(id) AS id FROM tcm_batches WHERE id<%s", (v,))
        row = q.fetchone()
    return row["id"] if row else None


def _period_metrics(scope):
    """总结用的关键指标：总数、性别、年龄、首位证型 / 方剂 / 药物及记录率。"""
    totals = query.totals(scope)
    n = totals["total"]
    sex = query.counts(scope, "sex")
    ages = [a for a in (stats._num(r[1]) for r in stats._rows(scope)) if a is not None]
    out = {
        "total": n,
        "female": sex.get("女", 0),
        "male": sex.get("男", 0),
        "ageMean": round(sum(ages) / len(ages), 1) if ages else None,
        "coverage": {k: _share(totals["coverage"][k], n) for k in ("syndrome", "formula", "herb", "western")},
    }
    for key in ("syndrome", "formula", "herb", "symptom"):
        rows = query.ranked(scope, key, 3)
        out[key] = [{"name": r["name"], "count": r["count"], "share": _share(r["count"], n)} for r in rows]
    return out


def compose(data):
    """计算一份按模板组合的报告。预览与导出共用。"""
    from medical_app.cases.description import describe

    blocks = _blocks(data)  # 先做格式校验，再访问数据库
    filters = data.get("filters", {})
    # 预览和导出各自调用本函数。若按日期取数，期间新增的批次可能改变范围。
    period = _resolve_period(data.get("period"))
    if period:
        v, after = period["versionId"], period["afterVersionId"]
    else:
        v, after = query.version(data.get("versionId")), None
    scope = query.scope(v, filters, after)
    metrics = query.totals(scope)
    with connect() as c, c.cursor() as q:
        q.execute("SELECT completed_at FROM tcm_batches WHERE id=%s", (v,))
        completed = q.fetchone()["completed_at"].isoformat()
    results = []
    for block in blocks:
        # 每个模板块接收同一份基础范围，预览和导出共用这里生成的报告内容。
        result = _compute(block, v, filters, scope, metrics, after)
        results.append(
            {
                "id": block["id"],
                "type": block["type"],
                "data": result,
                "analysis": narrative.analyze(block["type"], result, v),
            }
        )
    # 各维度的首位项独立计算，不能把它们拼成一条真实医案。
    top = {}
    for key in ("syndrome", "formula", "herb", "symptom"):
        rows = query.ranked(scope, key, 1)
        top[key] = rows[0]["name"] if rows else "—"
    report = {
        "versionId": v,
        "versionTime": completed,
        "total": metrics["total"],
        "scope": describe(filters),
        "generatedAt": _now_text(),
        "reportNo": f"TCM-V{v}-{datetime.now(timezone(timedelta(hours=8))).strftime('%m%d%H%M')}",
        "coverage": _coverage_rows(metrics),
        "top": top,
        "blocks": results,
        "note": "占比以所选医案总数为分母；多值项可能重叠，合计可超过 100%。同案共现不代表疗效或用药建议。",
    }
    # 一般特征表与正文共用同一次解析出的版本边界，避免混入其他批次。
    report["baseline"] = stats.baseline(v, filters, after)
    report["filters"] = filters
    report["period"] = period
    report["current"] = _period_metrics(scope)
    report["previous"] = None
    # 按时段比较时沿用相同筛选条件，只移动批次范围。
    if period and period.get("prev"):
        pv, pafter = period["prev"]
        report["previous"] = _period_metrics(query.scope(pv, filters, pafter))
    elif not period and v > 1:
        # 未指定时段时，以“截至上一批”的累计数据作为上期参照
        prev = _previous_version(v)
        if prev:
            report["previous"] = _period_metrics(query.scope(prev, filters))
            report["previousIsCumulative"] = True
    report["paper"] = narrative.paper(report, blocks)
    report["summary"] = report["paper"]["summary"]
    return report


# ---------------------------------------------------------------- Word 导出

INK = RGBColor(0x1C, 0x1B, 0x19)
TEAL = RGBColor(0x1F, 0x4E, 0x4A)
GOLD = RGBColor(0xA7, 0x74, 0x1D)
VERMILION = RGBColor(0xB5, 0x3A, 0x2A)
MUTED = RGBColor(0x76, 0x6E, 0x62)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
SERIF = "SimSun"
SANS = "Microsoft YaHei"
SONG = "SimSun"
HEI = "SimHei"
KAI = "KaiTi"


def _font(run, size=None, bold=None, color=None, italic=None, family=SANS):
    run.font.name = family
    rpr = run._element.get_or_add_rPr()
    rpr.get_or_add_rFonts().set(qn("w:eastAsia"), family)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    return run


def _para(container, text="", size=10.5, color=INK, bold=False, italic=False, align=None, before=0, after=6,
          family=SANS, indent=False, line=1.5):
    p = container.add_paragraph()
    if text:
        _font(p.add_run(text), size, bold, color, italic, family)
    fmt = p.paragraph_format
    fmt.space_before, fmt.space_after, fmt.line_spacing = Pt(before), Pt(after), line
    if indent:
        fmt.first_line_indent = Pt(size * 2)
    if align is not None:
        p.alignment = align
    return p


def _shade(cell, hex_fill):
    tcpr = cell._element.get_or_add_tcPr()
    shd = tcpr.makeelement(qn("w:shd"), {qn("w:val"): "clear", qn("w:color"): "auto", qn("w:fill"): hex_fill})
    tcpr.append(shd)


def _borders(table, color="D8CFC0", size=4, inside=True):
    tblpr = table._element.tblPr
    borders = tblpr.makeelement(qn("w:tblBorders"), {})
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        val = "single" if (inside or edge in ("top", "bottom", "left", "right")) else "nil"
        if edge in ("left", "right", "insideV"):
            val = "nil"
        borders.append(
            borders.makeelement(qn(f"w:{edge}"), {qn("w:val"): val, qn("w:sz"): str(size), qn("w:color"): color})
        )
    tblpr.append(borders)


def _field(paragraph, code, size=8, color=MUTED):
    run = paragraph.add_run()
    _font(run, size, color=color)
    begin = run._element.makeelement(qn("w:fldChar"), {qn("w:fldCharType"): "begin"})
    instr = run._element.makeelement(qn("w:instrText"), {qn("xml:space"): "preserve"})
    instr.text = code
    end = run._element.makeelement(qn("w:fldChar"), {qn("w:fldCharType"): "end"})
    run._element.append(begin)
    run._element.append(instr)
    run._element.append(end)


def _page_break(doc):
    from docx.enum.text import WD_BREAK

    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def _cell_border(cell, **edges):
    tcpr = cell._element.get_or_add_tcPr()
    borders = tcpr.find(qn("w:tcBorders"))
    if borders is None:
        borders = tcpr.makeelement(qn("w:tcBorders"), {})
        tcpr.append(borders)
    for edge, size in edges.items():
        borders.append(borders.makeelement(qn(f"w:{edge}"), {qn("w:val"): "single" if size else "nil", qn("w:sz"): str(size or 0), qn("w:color"): "000000"}))


def _no_borders(table):
    tblpr = table._element.tblPr
    borders = tblpr.makeelement(qn("w:tblBorders"), {})
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borders.append(borders.makeelement(qn(f"w:{edge}"), {qn("w:val"): "nil"}))
    tblpr.append(borders)


def _three_line(doc, header, rows, num_from=1, groups=(), indents=(), bold_cells=()):
    """三线表：顶线 1.5 磅、栏目线 0.75 磅、底线 1.5 磅，无竖线。"""
    table = doc.add_table(rows=1, cols=len(header))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _no_borders(table)
    for i, (cell, value) in enumerate(zip(table.rows[0].cells, header)):
        p = cell.paragraphs[0]
        _font(p.add_run(value), 9, True, INK, family=HEI)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i >= num_from else WD_ALIGN_PARAGRAPH.LEFT
        _cell_border(cell, top=12, bottom=6)
    for r_i, row in enumerate(rows):
        cells = table.add_row().cells
        last = r_i == len(rows) - 1
        for i, (cell, value) in enumerate(zip(cells, row)):
            p = cell.paragraphs[0]
            text = str(value)
            bold = (r_i, i) in bold_cells or (r_i in groups and i == 0)
            _font(p.add_run(text), 9, bold, INK, family=HEI if r_i in groups and i == 0 else SONG)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i >= num_from else WD_ALIGN_PARAGRAPH.LEFT
            if i == 0 and r_i in indents:
                p.paragraph_format.left_indent = Pt(18)
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(1)
            if last:
                _cell_border(cell, bottom=12)
    return table


def _caption(doc, text, before=6, after=3):
    _para(doc, text, 9, INK, True, align=WD_ALIGN_PARAGRAPH.CENTER, before=before, after=after, family=HEI, line=1.2)


def _note(doc, text):
    _para(doc, text, 8, INK, align=WD_ALIGN_PARAGRAPH.LEFT, before=2, after=8, family=SONG, line=1.3)


def _pct1(x):
    return "—" if x is None else f"{x * 100:.1f}"


def _n(n):
    return f"{int(n):,}".replace(",", " ")


def _pval(p):
    return "—" if p is None else ("<0.001" if p < 0.001 else f"{p:.3f}")


def _decode(raw):
    if not isinstance(raw, str) or not raw.startswith("data:image/png;base64,"):
        raise BadRequest("图表图片格式无效")
    try:
        png = base64.b64decode(raw.split(",", 1)[1], validate=True)
    except (binascii.Error, ValueError):
        raise BadRequest("图表图片格式无效")
    if len(png) > MAX_IMAGE or not png.startswith(b"\x89PNG"):
        raise BadRequest("图表图片过大或格式无效")
    return png


def _texts(data):
    texts = data.get("texts") or {}
    charts = data.get("charts") or {}
    titles = data.get("titles") or {}
    for value in (texts, charts, titles):
        if not isinstance(value, dict):
            raise BadRequest("导出内容格式无效")
    for value in list(texts.values()) + list(titles.values()):
        if not isinstance(value, str) or len(value) > 20000:
            raise BadRequest("文字内容过长或格式无效")
    # 图片按模块编号关联，跳过没有附图的文本块。
    images = {k: _decode(v) for k, v in charts.items() if v}
    return texts, images, titles


def _block_table(kind, result, version):
    """返回 (表题, 表头, 行, 数值列起点, 表注, 加粗单元格)。"""
    if kind == "ranking":
        natural = result["dimension"] in ("sex", "ageBand")
        title = f"{result['label']}构成" if natural else f"{result['label']}频数分布（前 {len(result['rows'])} 位）"
        rows = [
            [i + 1, r["name"], _n(r["count"]), _pct1(r["share"]),
             f"{_pct1(r['ci'][0])}～{_pct1(r['ci'][1])}" if r.get("ci") else "—"]
            for i, r in enumerate(result["rows"])
        ]
        note = f"注：构成比以纳入医案总数（n={_n(result['total'])}）为分母；95%CI 采用 Wilson 得分法。"
        if result["dimension"] in ("herb", "symptom"):
            note += "按医案去重计数，一份医案可涉及多项，构成比之和可超过 100%。"
        return title, ["序号", result["label"], "频数", "构成比（%）", "95%CI（%）"], rows, 2, note, set()
    if kind in ("compare", "change"):
        cmp = kind == "compare"
        bold = set()
        rows = []
        fisher = False
        for i, r in enumerate(result["rows"]):
            t = r["test"]
            fisher = fisher or t["method"] == "Fisher"
            stat = "—ᵃ" if t["method"] == "Fisher" else ("—" if t["stat"] is None else f"{t['stat']:.2f}")
            p = _pval(t["p"]) + ("*" if t["p"] is not None and t["p"] < result["alpha"] else "")
            if t["p"] is not None and t["p"] < 0.05:
                bold.add((i, 4 if cmp else 5))
            if cmp:
                rows.append([r["name"], f"{_n(r['a'])}（{_pct1(r['shareA'])}）", f"{_n(r['b'])}（{_pct1(r['shareB'])}）", stat, p])
            else:
                rows.append([r["name"], f"{_n(r['a'])}（{_pct1(r['shareBefore'])}）", f"{_n(r['new'])}（{_pct1(r['shareNew'])}）", _pct1(r["shareAfter"]), stat, p])
        if cmp:
            title = f"{result['a']['name']}与{result['b']['name']}{result['label']}构成比较〔n（%）〕"
            header = [result["label"], f"{result['a']['name']}（n={_n(result['a']['total'])}）", f"{result['b']['name']}（n={_n(result['b']['total'])}）", "χ² 值", "P 值"]
        else:
            title = f"前期医案与新增医案{result['label']}构成比较〔n（%）〕"
            header = [result["label"], f"前期（n={_n(result['before'])}）", f"新增（n={_n(result['added'])}）", "累计（%）", "χ² 值", "P 值"]
        note = (
            "注：各类别分别以四格表比较，采用 χ² 检验（理论频数 1～5 时采用连续性校正）"
            + ("；ᵃ 采用 Fisher 确切概率法" if fisher else "")
            + f"。* 经 Bonferroni 法校正后 P<α′（α′=0.05/{len(result['rows'])}={result['alpha']:.4f}）。"
            + ("" if cmp else "前期医案与新增医案为先后两批资料，互不重叠。")
        )
        return title, header, rows, 1, note, bold
    if kind == "trend":
        pts = result["points"][-12:]
        offset = len(result["points"]) - len(pts)
        rows = [[f"第 {offset + i + 1} 批", _n(p["added"]), _n(p["total"])] for i, p in enumerate(pts)]
        note = f"注：表中仅列出最近 12 批，共 {len(result['points'])} 批。" if len(result["points"]) > 12 else ""
        return "各批次医案数", ["批次", "本批新增", "累计"], rows, 1, note, set()
    if kind == "kpi":
        rows = [["医案总数", _n(result["total"]), "—"]] + [[i["name"], _n(i["count"]), _pct1(i["share"])] for i in result["items"]]
        return "主要变量记录完整情况", ["变量", "有效记录数", "完整率（%）"], rows, 1, "", set()
    if kind == "coverage":
        rows = [[r["name"], _n(r["count"]), _pct1(r["share"])] for r in result["rows"]]
        return "主要变量记录完整情况", ["变量", "有效记录数", "完整率（%）"], rows, 1, "", set()
    return None


def _fig_title(kind, result, version):
    if kind == "ranking":
        natural = result["dimension"] in ("sex", "ageBand")
        return f"{result['label']}构成（n={_n(result['total'])}）" if natural else f"{result['label']}频数分布（前 {len(result['rows'])} 位，n={_n(result['total'])}）"
    if kind == "compare":
        return f"{result['a']['name']}与{result['b']['name']}{result['label']}构成比（%）"
    if kind == "change":
        return f"前期医案与新增医案{result['label']}构成比（%）"
    if kind == "trend":
        return "医案累计数与各批次新增数"
    return "各变量记录完整率（%）"


def write_docx(data, report):
    texts, images, titles = _texts(data)
    title = data.get("title") if isinstance(data.get("title"), str) else ""
    title = title.strip()[:80] or "中医医案描述性统计分析报告"
    specs = {b["id"]: b for b in _blocks(data)}
    paper = report["paper"]

    import re

    cov = {r["key"]: r["share"] for r in report["coverage"]}
    values = {
        "报告名称": title,
        "版本": f"V{report['versionId']}",
        "版本时间": report["versionTime"].replace("T", " ")[:16],
        "生成时间": report["generatedAt"],
        "范围": report["scope"],
        "总数": _n(report["total"]),
        "首位证型": report["top"].get("syndrome", "—"),
        "首位方剂": report["top"].get("formula", "—"),
        "首位药味": report["top"].get("herb", "—"),
        "首位主诉": report["top"].get("symptom", "—"),
        "证型覆盖率": f"{_pct1(cov.get('syndrome'))}%",
        "方剂覆盖率": f"{_pct1(cov.get('formula'))}%",
    }

    def t(key, fallback):
        # 模板变量 {{总数}} 等在后端也替换一次，前端未提供文字时同样输出实际数值
        text = texts.get(key, fallback) or ""
        return re.sub(r"\{\{\s*([^{}\s]+)\s*\}\}", lambda m: str(values.get(m.group(1), m.group(0))), text)

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = SONG
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), SONG)
    normal.font.size = Pt(10.5)
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2.5)
    section.top_margin, section.bottom_margin = Cm(2.5), Cm(2.2)

    hp = section.header.paragraphs[0]
    _font(hp.add_run(title), 8, color=MUTED, family=SONG)
    hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _bottom_rule(hp)
    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _field(fp, "PAGE", size=9, color=INK)

    def body(text):
        for line in str(text).split("\n"):
            if line.strip():
                _para(doc, line.strip(), 10.5, INK, indent=True, after=0, family=SONG, line=1.5)

    def h1(text):
        _para(doc, text, 12, INK, True, before=12, after=4, family=HEI, line=1.3)

    def h2(text):
        _para(doc, text, 10.5, INK, True, before=6, after=2, family=HEI, line=1.3)

    # ---------------- 题名区
    _para(doc, title, 18, INK, True, align=WD_ALIGN_PARAGRAPH.CENTER, before=6, after=6, family=HEI, line=1.3)
    if paper.get("period"):
        _para(doc, f"统计时段：{paper['period']}", 10.5, INK, align=WD_ALIGN_PARAGRAPH.CENTER, after=0, family=KAI)
    _para(doc, paper.get("date", ""), 10.5, INK, align=WD_ALIGN_PARAGRAPH.CENTER, after=16, family=KAI)

    # ---------------- 摘要
    p = _para(doc, after=2, family=SONG, line=1.4)
    _font(p.add_run("【摘要】"), 9, True, INK, family=HEI)
    for i, (key, label) in enumerate((("objective", "目的"), ("methods", "方法"), ("results", "结果"), ("conclusion", "结论"))):
        if i:
            p = _para(doc, after=2, family=SONG, line=1.4)
            p.paragraph_format.left_indent = Pt(36)
        _font(p.add_run(f"{label}："), 9, True, INK, family=HEI)
        _font(p.add_run(t(f"abstract:{key}", paper["abstract"][key])), 9, False, INK, family=SONG)
    p = _para(doc, after=14, family=SONG, line=1.4)
    _font(p.add_run("【关键词】"), 9, True, INK, family=HEI)
    _font(p.add_run("；".join(paper["keywords"])), 9, False, INK, family=SONG)

    # ---------------- 1 引言
    h1("1　引言")
    for i, para in enumerate(paper["introduction"]):
        body(t(f"intro:{i}", para))
    for b in report["blocks"]:
        if b["type"] == "text":
            body(t(b["id"], specs[b["id"]].get("content", "")))

    # ---------------- 2 资料与方法
    h1("2　资料与方法")
    for i, m in enumerate(paper["methods"]):
        h2(f"2.{i + 1}　{m['h']}")
        for j, para in enumerate(m["p"]):
            body(t(f"method:{i}:{j}", para))

    # ---------------- 3 结果
    h1("3　结果")
    h2("3.1　一般资料")
    body(t("baseline", paper["baselineText"]))
    bl = report["baseline"]
    strat = bl["meta"]["stratified"]
    rows, groups, indents, bold = [], set(), set(), set()
    for i, r in enumerate(bl["rows"]):
        row = [r["label"]] + r["cells"] + ([r.get("stat", ""), r.get("p", "")] if strat else [])
        rows.append(row)
        if r.get("group"):
            groups.add(i)
        if r.get("indent"):
            indents.add(i)
        p_val = r.get("p", "")
        if strat and p_val and p_val != "—" and (p_val == "<0.001" or float(p_val) < 0.05):
            bold.add((i, len(row) - 1))
    _caption(doc, "表 1　研究对象一般特征")
    _three_line(doc, bl["header"], rows, 1, groups, indents, bold)
    note = "注：年龄、BMI 以有效记录计算；BMI 仅统计成人（≥18 岁），分类参照 WS/T 428—2013。"
    if strat:
        note += "年龄（x̄±s）、BMI 比较采用 Welch t 检验，年龄 M(P25，P75) 采用 Mann-Whitney U 检验，构成比较采用 χ² 检验。"
    if bl["unknownSex"]:
        note += f"性别不详 {bl['unknownSex']} 份未纳入分层比较。"
    _note(doc, note)

    tab, fig, no = 1, 0, 1
    for block in report["blocks"]:
        kind = block["type"]
        if kind in ("text", "note"):
            continue
        spec, result, analysis = specs[block["id"]], block["data"], block.get("analysis") or {}
        heading = titles.get(block["id"]) or spec.get("title") or kind
        no += 1
        h2(f"3.{no}　{heading}")
        lead = t(f"lead:{block['id']}", analysis.get("lead", ""))
        if lead:
            body(lead)
        if not result or result.get("unavailable"):
            if result and not lead:
                body(result["unavailable"])
            continue
        if kind in ("ranking", "compare", "change") and not result.get("rows"):
            continue
        show_table = not (kind == "ranking" and spec.get("showTable", True) is False and spec.get("chart") != "none")
        tb = _block_table(kind, result, report["versionId"]) if show_table else None
        if tb and tb[2]:
            tab += 1
            _caption(doc, f"表 {tab}　{tb[0]}")
            _three_line(doc, tb[1], tb[2], tb[3], bold_cells=tb[5])
            if tb[4]:
                _note(doc, tb[4])
            else:
                _para(doc, after=6)
        if block["id"] in images:
            doc.add_picture(io.BytesIO(images[block["id"]]), width=Cm(14.5))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            fig += 1
            _caption(doc, f"图 {fig}　{_fig_title(kind, result, report['versionId'])}", before=2, after=8)

    # ---------------- 4 讨论 / 5 结论
    h1("4　讨论")
    for i, d in enumerate(paper["discussion"]):
        h2(f"4.{i + 1}　{d['h']}")
        for j, para in enumerate(d["p"]):
            body(t(f"disc:{i}:{j}", para))
    h1("5　结论")
    body(t("conclusion", paper["conclusion"]))

    # ---------------- 6 总结
    summ = paper.get("summarySection")
    if summ:
        h1("6　总结")
        for i, (head, text) in enumerate(summ["paras"]):
            q = _para(doc, after=0, family=SONG, line=1.5)
            q.paragraph_format.first_line_indent = Pt(21)
            _font(q.add_run(f"（{'一二三四五六七八'[i]}）{head}　"), 10.5, True, INK, family=HEI)
            _font(q.add_run(t(f"sum:{i}", text)), 10.5, False, INK, family=SONG)
        tab += 1
        _caption(doc, f"表 {tab}　本期主要指标一览", before=8)
        _three_line(doc, summ["table"]["header"], summ["table"]["rows"], 1)
        if summ["table"]["note"]:
            _note(doc, summ["table"]["note"])

    notes = [t(b["id"], specs[b["id"]].get("content", "")) for b in report["blocks"] if b["type"] == "note"]
    notes = [n for n in notes if n.strip()]
    if notes:
        p = _para(doc, before=12, after=2, family=SONG)
        _font(p.add_run("声明："), 9, True, INK, family=HEI)
        _font(p.add_run(" ".join(notes)), 9, False, INK, family=SONG)

    # ---------------- 参考文献
    p = _para(doc, "参考文献", 10.5, INK, True, before=16, after=4, family=HEI)
    _top_rule(p)
    for i, ref in enumerate(paper["references"], 1):
        q = _para(doc, f"[{i}] {ref}", 8.5, INK, after=2, family=SONG, line=1.3)
        q.paragraph_format.left_indent = Pt(18)
        q.paragraph_format.first_line_indent = Pt(-18)

    stream = io.BytesIO()
    doc.save(stream)
    stream.seek(0)
    return stream


def _bottom_rule(paragraph, size=6):
    ppr = paragraph._element.get_or_add_pPr()
    bdr = ppr.makeelement(qn("w:pBdr"), {})
    bdr.append(bdr.makeelement(qn("w:bottom"), {qn("w:val"): "single", qn("w:sz"): str(size), qn("w:space"): "1", qn("w:color"): "000000"}))
    ppr.append(bdr)


def _top_rule(paragraph, size=6):
    ppr = paragraph._element.get_or_add_pPr()
    bdr = ppr.makeelement(qn("w:pBdr"), {})
    bdr.append(bdr.makeelement(qn("w:top"), {qn("w:val"): "single", qn("w:sz"): str(size), qn("w:space"): "4", qn("w:color"): "000000"}))
    ppr.append(bdr)


def register(bp):
    from medical_app.common.http import body, ok

    @bp.post("/reports/template/generate")
    def template_preview():
        return ok(compose(body()))

    @bp.post("/reports/template/export")
    def template_export():
        # 导出请求携带前端渲染好的图表图片，单独放宽本接口的请求体上限
        request.max_content_length = MAX_EXPORT_BODY
        data = body()
        # 指定统计时段时由 compose 依时段解析数据批次，否则必须给出 versionId
        if not data.get("period"):
            query.integer(data.get("versionId"))
        # 导出时重新计算统计表，浏览器提交的编辑文本和图片单独传给文档生成器。
        report = compose(data)
        stream = write_docx(data, report)
        return send_file(
            stream,
            as_attachment=True,
            download_name="report.docx",
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
