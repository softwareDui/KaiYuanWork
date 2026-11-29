from utils.getPublicData import getAllCasesData
from ..case_fields import CASES_COLUMN_INDEX, TEMPLATE_COLUMNS
from .charts import _build_dimension_chart_for_export
from .content import _build_kpi, _build_sections_from_template, _filter_cases
from .exporters import ReportExport
from .summary import build_llm_summary
from .template_store import get_report_templates

def _resolve_template(data):
    template = data.get("template")
    if template and template.get("blocks"):
        return template
    template_id = data.get("templateId")
    if template_id:
        for stored in get_report_templates():
            if stored.get("id") == template_id:
                return stored
    return template


def _report_metrics(params):
    selection = _filter_cases(getAllCasesData(), params)
    return selection, _build_kpi(selection['rows'])


def build_preview(data, prediction_engine):
    template_id = data.get('templateId')
    params = data.get('params') or {}

    filter_result, kpi = _report_metrics(params)
    filtered_cases = filter_result['rows']

    sections = []

    tpl = _resolve_template(data)

    if tpl and tpl.get('blocks'):
        sections = _build_sections_from_template(
            tpl, filtered_cases, kpi, params, filter_result, prediction_engine
        )

    if not sections:
        text_section = {
            "id": "text-1",
            "type": "text",
            "typeLabel": "文本说明",
            "title": "诊断说明 / 报告概述",
            "runtimeContent": (
                f"本报告基于模板 {template_id or '（未指定模板）'}，"
                f"筛选条件：{filter_result['filterText']}，共 {len(filtered_cases)} 条记录。"
            )
        }

        kpi_section = {
            "id": "kpi-1",
            "type": "kpi",
            "typeLabel": "关键指标",
            "title": "关键统计指标",
            "runtimeKpi": kpi
        }

        header = ["疾病类型", "性别", "年龄", "就诊时间", "医生", "医院", "科室"]
        rows = []
        for r in filtered_cases[:10]:
            rows.append([r[1], r[2], r[3], r[4], r[6], r[7], r[8]])

        table_section = {
            "id": "table-1",
            "type": "table",
            "typeLabel": "病例表格",
            "title": "筛选病例明细（Top 10）",
            "runtimeHeader": header,
            "runtimeRows": rows
        }

        sections = [text_section, kpi_section, table_section]

    # 统一在报告开头标注筛选条件、记录数与数据来源（预览与导出都会带上）
    meta_section = {
        "id": "meta-1",
        "type": "text",
        "typeLabel": "报告说明",
        "title": "筛选条件与数据来源",
        "runtimeContent": (
            f"筛选条件：{filter_result['filterText']}；"
            f"记录数：{len(filtered_cases)} 条；"
            + (
                f"年份未知记录：排除 {filter_result['unknownYearExcluded']} 条（仅有月日，无法确定年份）；"
                if filter_result['dateMode'] == 'range'
                else f"年份未知记录：纳入 {filter_result['unknownYearIncluded']} 条（仅有月日）；"
            )
            + "数据来源：medicalinfo.cases（在线问诊样本，非概率抽样），结论仅限所选记录，不代表人群患病率。"
        )
    }
    sections = [meta_section] + sections

    return {
        "sections": sections,
        "meta": {
            "filterText": filter_result['filterText'],
            "dateMode": filter_result['dateMode'],
            "startDate": filter_result['startDate'],
            "endDate": filter_result['endDate'],
            "total": len(filtered_cases),
            "unknownYearExcluded": filter_result['unknownYearExcluded'],
            "unknownYearIncluded": filter_result['unknownYearIncluded'],
            "source": "medicalinfo.cases（在线问诊样本，非概率抽样）",
        }
    }


def prepare_export(data, prediction_engine):
    params = data.get('params') or {}
    sections_from_client = data.get('sections') or []

    filter_result, kpi = _report_metrics(params)
    filtered_cases = filter_result['rows']

    tpl = _resolve_template(data)

    if tpl and tpl.get('blocks'):
        has_chart_block = any(b.get('type') == 'chart' for b in (tpl.get('blocks') or []))
    else:
        has_chart_block = False

    # sections：导出时优先使用前端传来的 previewSections，保证与预览一致；
    # 若前端未传，则退回到按模板生成的 sections。
    if sections_from_client:
        sections = sections_from_client
    elif tpl and tpl.get('blocks'):
        sections = _build_sections_from_template(
            tpl, filtered_cases, kpi, params, filter_result, prediction_engine
        )
    else:
        sections = []

    # 构造摘要 DataFrame
    summary_rows = []
    title = params.get('title') or '医疗数据分析报告'
    case_filter = params.get('caseFilter') or {}
    summary_rows.append({'类别': '报告参数', '键': '标题', '值': title})
    summary_rows.append({'类别': '报告参数', '键': '起始日期', '值': params.get('startDate') or ''})
    summary_rows.append({'类别': '报告参数', '键': '结束日期', '值': params.get('endDate') or ''})
    summary_rows.append({'类别': '报告参数', '键': '疾病筛选', '值': case_filter.get('disease') or '全部'})
    summary_rows.append({'类别': '报告参数', '键': '性别筛选', '值': case_filter.get('gender') or '全部'})
    summary_rows.append({'类别': '报告参数', '键': '医院筛选', '值': case_filter.get('hospital') or '全部'})
    summary_rows.append({'类别': '报告参数', '键': '日期模式', '值': '全部数据' if filter_result['dateMode'] == 'all' else '指定日期范围'})
    summary_rows.append({
        '类别': '报告参数',
        '键': '未知年份记录',
        '值': (
            f"排除 {filter_result['unknownYearExcluded']} 条（仅有月日，无法确定年份）"
            if filter_result['dateMode'] == 'range'
            else f"纳入 {filter_result['unknownYearIncluded']} 条（仅有月日，年份未知）"
        ),
    })
    summary_rows.append({'类别': '报告参数', '键': '数据来源', '值': 'medicalinfo.cases（在线问诊样本，非概率抽样，结论仅限所选记录）'})
    summary_rows.append({'类别': '报告参数', '键': '筛选病例数', '值': len(filtered_cases)})

    for item in kpi:
        summary_rows.append({
            '类别': '关键指标',
            '键': item.get('label'),
            '值': item.get('value'),
            '说明': item.get('desc'),
        })

    # DeepSeek 智能诊断：优先从 sections 中的“智能诊断”文本模块获取；
    # 若不存在且前端勾选了 useLLM，则调用 build_llm_summary 补充生成。
    llm_summary = None
    try:
        for sec in sections:
            if sec.get('type') != 'text':
                continue
            sec_title = (sec.get('title') or '')
            type_label = (sec.get('typeLabel') or '')
            sec_id = sec.get('id') or ''
            if (
                sec_id == 'llm-summary'
                or '智能诊断' in sec_title
                or '智能诊断' in type_label
            ):
                content = sec.get('runtimeContent') or ''
                if content:
                    llm_summary = str(content).strip()
                    break
    except Exception:
        llm_summary = None

    if not llm_summary and params.get('useLLM'):
        try:
            llm_summary = build_llm_summary(title, kpi, params)
        except Exception as e:
            print("生成智能诊断说明失败：", e)
            llm_summary = None

    if llm_summary:
        summary_rows.append({
            '类别': '智能诊断',
            '键': '智能诊断说明',
            '值': llm_summary,
        })

    # 构造病例明细 DataFrame（按当前筛选条件）
    case_dicts = []
    for r in filtered_cases:
        row = {'id': r[0]}
        for col in TEMPLATE_COLUMNS:
            idx = CASES_COLUMN_INDEX.get(col)
            if idx is not None and idx < len(r):
                row[col] = r[idx]
            else:
                row[col] = None
        case_dicts.append(row)

    # 维度图表列表（仅当模板中存在图表模块时才生成；否则不生成图表）
    if has_chart_block:
        charts = _build_dimension_chart_for_export(filtered_cases, params)
    else:
        charts = []

    return ReportExport(title, sections, summary_rows, filtered_cases, case_dicts, charts)
