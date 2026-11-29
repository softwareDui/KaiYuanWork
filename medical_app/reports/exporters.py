import io
import os
from dataclasses import dataclass

import pandas as pd
from docx import Document
from docx.shared import Inches
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


@dataclass
class ReportExport:
    title: str
    sections: list
    summary_rows: list
    filtered_cases: list
    case_dicts: list
    charts: list



# ReportLab 中文字体配置，用于 PDF 报告避免出现方块/乱码
PDF_CHINESE_FONT_NAME = "SimSun"
PDF_CHINESE_FONT_PATHS = [
    r"C:\\Windows\\Fonts\\simsun.ttc",
    r"C:\\Windows\\Fonts\\SIMSUN.TTC",
    r"C:\\Windows\\Fonts\\msyh.ttc",
    r"C:\\Windows\\Fonts\\MSYH.TTC",
]

_pdf_font_registered = False


def _ensure_pdf_chinese_font():
    """确保为 ReportLab 注册中文字体，返回可用字体名称；若注册失败则返回 None。"""
    global _pdf_font_registered
    if _pdf_font_registered:
        return PDF_CHINESE_FONT_NAME

    for path in PDF_CHINESE_FONT_PATHS:
        try:
            if os.path.exists(path):
                pdfmetrics.registerFont(TTFont(PDF_CHINESE_FONT_NAME, path))
                _pdf_font_registered = True
                return PDF_CHINESE_FONT_NAME
        except Exception as e:
            print("注册 PDF 中文字体失败：", e)
            break
    return None


def _section_no_to_cn(no):
    """将章节序号转换为中文数字，用于“二、三、四”这样的标题。"""
    mapping = {
        1: "一",
        2: "二",
        3: "三",
        4: "四",
        5: "五",
        6: "六",
        7: "七",
        8: "八",
        9: "九",
        10: "十",
    }
    return mapping.get(no, str(no))


def render_csv(report):
    data = pd.DataFrame(report.case_dicts).to_csv(index=False)
    return io.BytesIO(data.encode("utf-8-sig"))


def render_word(report):
    # 生成 Word 报告：
    # 1）按模板 / 预览中的文本模块顺序输出各节（包含用户手动编辑内容和 LLM 文本）；
    # 2）随后输出“报告参数”“关键指标”“图表”“病例明细”等结构化内容。
    buffer = io.BytesIO()
    doc = Document()

    doc.add_heading(report.title, level=1)

    section_no = 0

    # 一、二、...：文本模块（按 sections 顺序）
    text_sections = [s for s in report.sections if s.get('type') == 'text']
    for sec in text_sections:
        section_no += 1
        sec_title = sec.get('title') or '文本说明'
        doc.add_heading(f"{_section_no_to_cn(section_no)}、{sec_title}", level=2)
        content = sec.get('runtimeContent') or ''
        if content:
            for line in str(content).splitlines():
                doc.add_paragraph(line)

    # 后续一节：报告参数
    section_no += 1
    doc.add_heading(f"{_section_no_to_cn(section_no)}、报告参数", level=2)
    for row in report.summary_rows:
        if row['类别'] == '报告参数':
            key = row.get('键', '')
            value = row.get('值', '')
            doc.add_paragraph(f"{key}：{value}")

    # 再下一节：关键指标
    kpi_items = [r for r in report.summary_rows if r['类别'] == '关键指标']
    if kpi_items:
        section_no += 1
        doc.add_heading(f"{_section_no_to_cn(section_no)}、关键指标", level=2)
        table = doc.add_table(rows=1, cols=3)
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = '指标'
        hdr_cells[1].text = '数值'
        hdr_cells[2].text = '说明'
        for item in kpi_items:
            row_cells = table.add_row().cells
            row_cells[0].text = str(item.get('键', ''))
            row_cells[1].text = str(item.get('值', ''))
            row_cells[2].text = str(item.get('说明', ''))

    # 继续：维度统计图
    for ch in report.charts:
        if not ch or not ch.get('bytes'):
            continue
        section_no += 1
        title_text = ch.get('title') or '维度统计'
        doc.add_heading(f"{_section_no_to_cn(section_no)}、{title_text}", level=2)
        chart_stream = io.BytesIO(ch['bytes'])
        doc.add_picture(chart_stream, width=Inches(4.5))

    # 最后一节：部分病例明细（前 50 条）
    if report.filtered_cases:
        section_no += 1
        heading_text = f"{_section_no_to_cn(section_no)}、部分病例明细（前 50 条）"
        doc.add_heading(heading_text, level=2)
        display_cols = [
            ('type', '疾病类型'),
            ('gender', '性别'),
            ('age', '年龄'),
            ('time', '就诊时间'),
            ('docHospital', '医院'),
            ('department', '科室'),
        ]
        table = doc.add_table(rows=1, cols=len(display_cols))
        hdr_cells = table.rows[0].cells
        for i, (_, label) in enumerate(display_cols):
            hdr_cells[i].text = label

        for r in report.filtered_cases[:50]:
            row_cells = table.add_row().cells
            row_cells[0].text = '' if r[1] is None else str(r[1])
            row_cells[1].text = '' if r[2] is None else str(r[2])
            row_cells[2].text = '' if r[3] is None else str(r[3])
            row_cells[3].text = '' if r[4] is None else str(r[4])
            row_cells[4].text = '' if r[7] is None else str(r[7])
            row_cells[5].text = '' if r[8] is None else str(r[8])

    doc.add_page_break()
    doc.save(buffer)
    buffer.seek(0)
    return buffer


def render_pdf(report):
    # 生成 PDF 报告：以文本形式展示模板文本、摘要与部分病例
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 40

    # 为 PDF 设置中文字体，避免中文显示为方块/乱码
    font_name = _ensure_pdf_chinese_font()
    if font_name:
        c.setFont(font_name, 11)
    else:
        c.setFont("Helvetica", 11)

    def draw_line(text):
        """在当前行绘制一段文本，自动按页面宽度换行，并处理分页。"""
        nonlocal y
        if text is None:
            text = ""
        text = str(text)
        max_width = width - 80  # 左右各留 40 边距
        font_used = font_name or "Helvetica"

        # 支持显式换行符：逐行处理
        for raw_line in text.split("\n"):
            line = raw_line
            # 空行：仅向下移动一行
            if line == "":
                y -= 14
                if y < 40:
                    c.showPage()
                    y = height - 40
                    if font_name:
                        c.setFont(font_name, 11)
                    else:
                        c.setFont("Helvetica", 11)
                continue

            while line:
                # 若整行宽度已在可用范围内，直接输出
                if pdfmetrics.stringWidth(line, font_used, 11) <= max_width:
                    c.drawString(40, y, line)
                    y -= 14
                    if y < 40:
                        c.showPage()
                        y = height - 40
                        if font_name:
                            c.setFont(font_name, 11)
                        else:
                            c.setFont("Helvetica", 11)
                    break

                # 否则从后往前裁剪到合适长度
                cut = len(line)
                while cut > 0 and pdfmetrics.stringWidth(line[:cut], font_used, 11) > max_width:
                    cut -= 1
                if cut <= 0:
                    # 防御性退出，避免死循环
                    break
                part = line[:cut]
                c.drawString(40, y, part)
                y -= 14
                if y < 40:
                    c.showPage()
                    y = height - 40
                    if font_name:
                        c.setFont(font_name, 11)
                    else:
                        c.setFont("Helvetica", 11)
                line = line[cut:]

    draw_line(report.title)
    draw_line("")

    section_no = 0

    # 一、二、...：文本模块（按 sections 顺序）
    text_sections = [s for s in report.sections if s.get('type') == 'text']
    for sec in text_sections:
        section_no += 1
        sec_title = sec.get('title') or '文本说明'
        draw_line(f"{_section_no_to_cn(section_no)}、{sec_title}")
        content = sec.get('runtimeContent') or ''
        if content:
            for line in str(content).splitlines():
                draw_line(line)
        draw_line("")

    # 后续一节：报告参数
    section_no += 1
    draw_line(f"{_section_no_to_cn(section_no)}、报告参数")
    for row in report.summary_rows:
        if row['类别'] == '报告参数':
            key = row.get('键', '')
            value = row.get('值', '')
            draw_line(f"- {key}：{value}")

    kpi_items = [r for r in report.summary_rows if r['类别'] == '关键指标']
    if kpi_items:
        draw_line("")
        section_no += 1
        draw_line(f"{_section_no_to_cn(section_no)}、关键指标")
        for item in kpi_items:
            label = item.get('键', '')
            value = item.get('值', '')
            desc = item.get('说明', '')
            draw_line(f"- {label}：{value}")
            if desc:
                draw_line(f"  说明：{desc}")
    # 三、四、五...：维度统计图
    for ch in report.charts:
        if not ch or not ch.get('bytes'):
            continue
        draw_line("")
        section_no += 1
        draw_line(f"{_section_no_to_cn(section_no)}、{ch.get('title') or '维度统计'}")
        img = ImageReader(io.BytesIO(ch['bytes']))
        img_width, img_height = img.getSize()
        max_width = width - 80
        max_height = 240
        scale = min(max_width / img_width, max_height / img_height)
        w = img_width * scale
        h = img_height * scale
        if y - h < 40:
            c.showPage()
            y = height - 40
            if font_name:
                c.setFont(font_name, 11)
            else:
                c.setFont("Helvetica", 11)
        c.drawImage(img, 40, y - h, width=w, height=h)
        y -= h + 20

    if report.case_dicts:
        draw_line("")
        section_no += 1
        title_text = f"{_section_no_to_cn(section_no)}、部分病例明细（前 50 条）"
        draw_line(title_text)
        for row in report.case_dicts[:50]:
            line = f"病例ID={row.get('id')}, 疾病={row.get('type')}, 性别={row.get('gender')}, 年龄={row.get('age')}, 医院={row.get('docHospital')}, 科室={row.get('department')}"
            draw_line(line)

    c.save()
    buffer.seek(0)
    return buffer


def render_excel(report):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame(report.summary_rows).to_excel(writer, index=False, sheet_name="summary")
        pd.DataFrame(report.case_dicts).to_excel(writer, index=False, sheet_name="cases")
    buffer.seek(0)
    return buffer


# 每个策略接收同一份报告数据，返回可供下载的内存文件。
EXPORT_FORMATS = {
    "csv": (render_csv, "report_export.csv", "text/csv"),
    "word": (render_word, "report_export.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "pdf": (render_pdf, "report_export.pdf", "application/pdf"),
    "excel": (render_excel, "report_export.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
}
