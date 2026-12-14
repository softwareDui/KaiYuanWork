"""导出策略。输入为分块的脱敏医案，输出为文件内容或流。"""
import csv
import io
import json
import zipfile
from typing import NamedTuple
from collections.abc import Callable
from xml.sax.saxutils import escape as xml_escape

from werkzeug.exceptions import BadRequest

from medical_app.cases import repository as case_repository
from medical_app.cases import query

HEADERS = ["医案编号", "性别", "年龄", "主诉关键词", "证型", "方剂", "西医诊断", "采集时间"]
EXCEL_LIMIT = 50_000


def _safe_cell(value):
    # 在电子表格可能识别为公式的文本前加单引号，保留字段的文本含义。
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


def _cells(record):
    values = (
        record["id"], record["sex"], record["age"], "、".join(record["symptoms"]),
        record["syndrome"], record["formula"], record["western"], record["collectedAt"],
    )
    return [_safe_cell(value) for value in values]


def _csv(version, chunks):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(HEADERS)
    yield "\ufeff" + buffer.getvalue()
    for chunk in chunks:
        buffer.seek(0)
        buffer.truncate()
        writer.writerows(map(_cells, chunk))
        yield buffer.getvalue()


def _json(version, chunks):
    items = [record for chunk in chunks for record in chunk]
    return json.dumps(
        {"versionId": version, "total": len(items), "items": items},
        ensure_ascii=False, indent=2,
    )


def _xlsx(version, chunks):
    rows = []
    for chunk in chunks:
        if len(rows) + len(chunk) > EXCEL_LIMIT:
            raise BadRequest("Excel 单次最多导出 50,000 条，请缩小筛选范围或改用 CSV 导出")
        rows.extend(map(_cells, chunk))
    return _build_xlsx(HEADERS, rows)


class ExportFormat(NamedTuple):
    """导出策略把渲染函数与读取上限绑定。Excel 多取一条以识别越界，避免静默截断。"""
    mimetype: str
    render: Callable
    limit: int | None = None


# 同一查询可以交给不同渲染器，格式表还决定响应类型和读取上限。
FORMATS = {
    "csv": ExportFormat("text/csv", _csv),
    "json": ExportFormat("application/json; charset=utf-8", _json),
    "xlsx": ExportFormat("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                         _xlsx, EXCEL_LIMIT + 1),
}


# 从同一份版本与筛选条件生成文件名和记录流，使导出范围可追溯。
def export(payload):
    fmt = payload.get("format", "csv")
    if not isinstance(fmt, str) or fmt not in FORMATS:
        raise BadRequest("不支持的导出格式，请选择 csv、xlsx 或 json")
    # 用户选择格式后复用同一套筛选条件，只有文件生成方式和读取上限随格式变化。
    strategy = FORMATS[fmt]
    version, selection = query.selected(payload)
    chunks = case_repository.chunks(selection, limit=strategy.limit)
    return f"cases-{version}.{fmt}", strategy.mimetype, strategy.render(version, chunks)
