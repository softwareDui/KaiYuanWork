import csv
import io
import json
import zipfile
from uuid import UUID
from xml.sax.saxutils import escape as xml_escape

from flask import Blueprint, Response, jsonify, request
from pymysql.cursors import SSDictCursor
from werkzeug.exceptions import BadRequest, NotFound

from .db import connect
from . import tcm_dataset as dataset, tcm_query as query

bp = Blueprint("course", __name__, url_prefix="/tcm")


def body():
    value = request.get_json()
    if not isinstance(value, dict):
        raise BadRequest("请求应为对象")
    return value


def ok(data):
    return jsonify(code=200, data=data)


@bp.route("/collection", methods=["GET", "POST", "PATCH"])
def collection():
    if request.method == "POST":
        try:
            key = str(UUID(str(body().get("requestId"))))
        except ValueError:
            raise BadRequest("缺少有效的采集请求编号")
        return ok(dataset.collect("manual", key))
    if request.method == "PATCH":
        payload = body()
        has_enabled = "enabled" in payload
        has_interval = "intervalMinutes" in payload
        if not has_enabled and not has_interval:
            raise BadRequest("请指定自动采集状态或时间间隔")
        enabled = payload.get("enabled") if has_enabled else None
        interval_minutes = payload.get("intervalMinutes") if has_interval else None
        if has_enabled and type(enabled) is not bool:
            raise BadRequest("请指定有效的自动采集状态")
        if has_interval and (type(interval_minutes) is not int or not 1 <= interval_minutes <= 1440):
            raise BadRequest("自动采集时间间隔需为 1 至 1440 分钟的整数")
        return ok(dataset.update_settings(enabled=enabled, interval_minutes=interval_minutes))
    return ok(dataset.status())


@bp.get("/versions")
def versions():
    with connect() as c, c.cursor() as q:
        q.execute("SELECT * FROM tcm_batches ORDER BY id DESC")
        return ok(
            [
                {
                    **dataset.batch_info(row),
                    "method": row["method"],
                    "sourceCode": row["source_code"],
                }
                for row in q
            ]
        )


@bp.post("/cases/query")
def cases():
    return ok(query.cases(body()))


@bp.get("/cases/<uid>")
def detail(uid):
    try:
        v = query.version(int(request.args["versionId"]))
    except ValueError:
        raise BadRequest("版本无效")
    with connect() as c, c.cursor() as q:
        q.execute(
            f"SELECT {query.COLUMNS},raw_record FROM tcm_records WHERE uid=%s AND batch_id<=%s", (uid, v)
        )
        row = q.fetchone()
    if not row:
        raise NotFound("该版本中没有此医案")
    raw = json.loads(row["raw_record"])
    return ok(
        dict(
            query.record(row),
            presentIllness=query.redact(raw["present_illness"]),
            tcmDiagnosis=query.redact(raw["tcm_diagnosis"]),
        )
    )


def _safe_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _xlsx_column_name(index):
    name = ""
    n = index + 1
    while n:
        n, rem = divmod(n - 1, 26)
        name = chr(65 + rem) + name
    return name


def _build_xlsx(headers, rows):
    """Build a minimal valid OOXML workbook with styled header row using stdlib zipfile."""
    sheet_rows = [headers, *rows]
    xml_parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<cols>'
        '<col min="1" max="1" width="20" customWidth="1"/>'
        '<col min="2" max="3" width="8" customWidth="1"/>'
        '<col min="4" max="4" width="24" customWidth="1"/>'
        '<col min="5" max="6" width="18" customWidth="1"/>'
        '<col min="7" max="7" width="20" customWidth="1"/>'
        '<col min="8" max="8" width="22" customWidth="1"/>'
        '</cols><sheetData>'
    ]
    for r_idx, row in enumerate(sheet_rows, start=1):
        style = ' s="1"' if r_idx == 1 else ""
        cells = []
        for c_idx, val in enumerate(row):
            ref = f"{_xlsx_column_name(c_idx)}{r_idx}"
            if val is None or val == "":
                continue
            if isinstance(val, (int, float)) and not isinstance(val, bool) and r_idx > 1:
                cells.append(f'<c r="{ref}"{style}><v>{val}</v></c>')
            else:
                text = xml_escape(str(val))
                cells.append(
                    f'<c r="{ref}" t="inlineStr"{style}><is><t xml:space="preserve">{text}</t></is></c>'
                )
        xml_parts.append(f'<row r="{r_idx}">{"".join(cells)}</row>')
    xml_parts.append("</sheetData></worksheet>")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            "</Types>",
        )
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/>'
            "</Relationships>",
        )
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="医案导出" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            'Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
            'Target="styles.xml"/>'
            "</Relationships>",
        )
        zf.writestr(
            "xl/styles.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2">'
            '<font><sz val="11"/><name val="Microsoft YaHei"/></font>'
            '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Microsoft YaHei"/></font>'
            "</fonts>"
            '<fills count="3">'
            '<fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF133A63"/></patternFill></fill>'
            "</fills>"
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="2">'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
            "</cellXfs></styleSheet>",
        )
        zf.writestr("xl/worksheets/sheet1.xml", "".join(xml_parts))
    return buf.getvalue()


@bp.post("/cases/export")
def export_cases():
    payload = body()
    fmt = payload.get("format", "csv")
    if fmt not in ("csv", "json", "xlsx"):
        raise BadRequest("不支持的导出格式，请选择 csv、xlsx 或 json")
    v, (where, args) = query.selected(payload)
    headers = ["医案编号", "性别", "年龄", "主诉关键词", "证型", "方剂", "西医诊断", "采集时间"]

    if fmt == "json":
        with connect() as c, c.cursor(SSDictCursor) as q:
            q.execute(f"SELECT {query.COLUMNS} FROM tcm_records WHERE {where} ORDER BY seq DESC", args)
            items = [query.record(row) for row in q]
        content = json.dumps(
            {"versionId": v, "total": len(items), "items": items},
            ensure_ascii=False,
            indent=2,
        )
        return Response(
            content,
            mimetype="application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="cases-{v}.json"'},
        )

    if fmt == "xlsx":
        with connect() as c, c.cursor() as q:
            q.execute(f"SELECT COUNT(*) AS n FROM tcm_records WHERE {where}", args)
            total = q.fetchone()["n"]
            if total > 50000:
                raise BadRequest("Excel 单次最多导出 50,000 条，请缩小筛选范围或改用 CSV 导出")
            q.execute(f"SELECT {query.COLUMNS} FROM tcm_records WHERE {where} ORDER BY seq DESC", args)
            rows = []
            for row in q:
                r = query.record(row)
                rows.append(
                    [
                        _safe_cell(r["id"]),
                        _safe_cell(r["sex"]),
                        r["age"],
                        _safe_cell("、".join(r["symptoms"])),
                        _safe_cell(r["syndrome"]),
                        _safe_cell(r["formula"]),
                        _safe_cell(r["western"]),
                        _safe_cell(r["collectedAt"]),
                    ]
                )
        return Response(
            _build_xlsx(headers, rows),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="cases-{v}.xlsx"'},
        )

    def stream():
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(headers)
        yield "\ufeff" + buffer.getvalue()
        with connect() as c, c.cursor(SSDictCursor) as q:
            q.execute(f"SELECT {query.COLUMNS} FROM tcm_records WHERE {where} ORDER BY seq DESC", args)
            while chunk := q.fetchmany(500):
                buffer.seek(0)
                buffer.truncate()
                for row in chunk:
                    r = query.record(row)
                    cells = [
                        r["id"],
                        r["sex"],
                        r["age"],
                        "、".join(r["symptoms"]),
                        r["syndrome"],
                        r["formula"],
                        r["western"],
                        r["collectedAt"],
                    ]
                    writer.writerow([_safe_cell(s) for s in cells])
                yield buffer.getvalue()

    return Response(
        stream(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="cases-{v}.csv"'},
    )


@bp.post("/overview")
def overview():
    v, selected = query.selected(body())
    return ok(dict(query.totals(selected), versionId=v))


@bp.post("/options")
def options():
    data = body()
    v = query.version(data.get("versionId"))
    key = query.dimension(data.get("dimension"))
    text = data.get("q", "")
    if not isinstance(text, str):
        raise BadRequest("检索词无效")
    values = query.counts(query.scope(v, {}), key)
    return ok(
        [query.category(key, k) for k in sorted(values, key=lambda k: (-values[k], k)) if text in k][:50]
    )


@bp.post("/compare")
def groups():
    data = body()
    v = query.version(data.get("versionId"))

    payload = data.get("groups")
    if payload is not None:
        if not isinstance(payload, list) or not 2 <= len(payload) <= 5:
            raise BadRequest("对比组数量应为 2 至 5 组")
        scopes = []
        for item in payload:
            if not isinstance(item, dict):
                raise BadRequest("对比组参数无效")
            filters = item.get("filters") or {}
            raw_ids = item.get("batchIds")
            if raw_ids is not None:
                scopes.append(query.scope(v, filters, batch_ids=raw_ids))
            else:
                raw_v = item.get("versionId")
                raw_after = item.get("afterVersionId")
                group_v = query.version(raw_v) if raw_v is not None else v
                after = query.version(raw_after) if raw_after is not None else None
                scopes.append(query.scope(group_v, filters, after))
        key = query.dimension(data.get("dimension"))
        limit = data.get("limit", 25)
        sort = data.get("sort", "range")
        denominator = data.get("denominator", "total")
        return ok(
            dict(
                query.compare_many(scopes, key, limit=limit, sort=sort, denominator=denominator),
                versionId=v,
            )
        )

    def group_scope(label):
        """两组可以各自固定版本/批次区间；不传时沿用顶层版本，保持旧行为。"""
        filters = data.get("group" + label) or {}
        raw_v = data.get("group" + label + "VersionId")
        raw_after = data.get("group" + label + "AfterVersionId")
        group_v = query.version(raw_v) if raw_v is not None else v
        after = query.version(raw_after) if raw_after is not None else None
        return query.scope(group_v, filters, after), group_v, after

    a, a_v, a_after = group_scope("A")
    b, b_v, b_after = group_scope("B")
    key = query.dimension(data.get("dimension"))
    return ok(
        dict(
            query.compare(a, b, key),
            versionId=v,
            groupA=dict(versionId=a_v, afterVersionId=a_after),
            groupB=dict(versionId=b_v, afterVersionId=b_after),
        )
    )


@bp.post("/changes")
def changes():
    data = body()
    end = query.version(data.get("versionId"))
    start = query.version(query.integer(data.get("afterVersionId")))
    filters = data.get("filters", {})
    added = query.scope(end, filters, start)
    key = query.dimension(data.get("dimension"))
    diff = query.compare(query.scope(start, filters), query.scope(end, filters), key)
    return ok(dict(diff, versionId=end, afterVersionId=start, added=query.totals(added)))
