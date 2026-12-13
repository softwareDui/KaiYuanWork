"""One immutable report specification for preview and Word export."""

import io
from docx import Document
from flask import Blueprint, send_file
from ..http import body, ok
from .. import tcm_query as query

bp = Blueprint("reports", __name__)

# 按模板组合的报告（/reports/template/generate、/reports/template/export），见 composer.py
from .composer import register as _register_template_routes  # noqa: E402

_register_template_routes(bp)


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


def build(data):
    v = query.version(data.get("versionId"))
    filters = data.get("filters", {})
    scope = query.scope(v, filters)
    metrics = query.totals(scope)
    n = metrics["total"]
    sections = [
        {
            "title": "字段覆盖",
            "rows": [{"name": query.COVERAGE[k], "count": x} for k, x in metrics["coverage"].items()],
        }
    ]
    keys = data.get("dimensions", ["syndrome", "formula"])
    if not isinstance(keys, list) or len(keys) > len(query.DIMENSIONS):
        from werkzeug.exceptions import BadRequest

        raise BadRequest("报告维度无效")
    for key in keys:
        query.dimension(key)
        sections.append({"title": query.DIMENSIONS[key] + "前十项", "rows": query.ranked(scope, key)})
    for section in sections:
        for item in section["rows"]:
            item["share"] = f"{item['count'] / n:.2%}" if n else "—"
    return {
        "versionId": v,
        "total": n,
        "scope": describe(filters),
        "sections": sections,
        "note": "占比以所选医案总数为分母。多值项可能重叠。同案共现不代表疗效或用药建议。",
    }


@bp.post("/reports/generate")
def preview():
    return ok(build(body()))


@bp.post("/reports/export")
def export():
    data = body()
    query.integer(data.get("versionId"))
    report = build(data)
    doc = Document()
    doc.add_heading("中医医案统计报告", 0)
    doc.add_paragraph(f"版本 {report['versionId']} · {report['scope']} · {report['total']} 条")
    doc.add_paragraph(report["note"])
    for section in report["sections"]:
        doc.add_heading(section["title"], level=1)
        table = doc.add_table(rows=0, cols=3)
        table.style = "Light Shading Accent 1"
        for row in [["项目", "医案数", "占比"]] + [
            [x["name"], str(x["count"]), x["share"]] for x in section["rows"]
        ]:
            for cell, value in zip(table.add_row().cells, row):
                cell.text = value
    stream = io.BytesIO()
    doc.save(stream)
    stream.seek(0)
    return send_file(stream, as_attachment=True, download_name="report.docx")
