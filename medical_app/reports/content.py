import re
from collections import Counter
from datetime import date, datetime

from ..case_fields import CASES_COLUMN_INDEX, FIELD_LABELS


def _parse_filter_date(date_str):
    """解析前端传入的完整日期（YYYY-MM-DD / YYYY/MM/DD），不做年份替换。"""
    if not date_str:
        return None
    s = str(date_str).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except Exception:
            continue
    return None


def _case_date_info(row):
    """返回 (完整日期 或 None, (月, 日) 或 None)。

    年份可核实的记录（year_known=1）返回完整日期；仅月日的旧记录 full_date 为 None，
    避免把不同年份的同月同日误当成同一天比较。
    """
    published_at = row[14] if len(row) > 14 else None
    year_known = row[15] if len(row) > 15 else 0
    if published_at and int(year_known or 0) == 1:
        if isinstance(published_at, datetime):
            d = published_at.date()
            return d, (d.month, d.day)
        if isinstance(published_at, date):
            return published_at, (published_at.month, published_at.day)
        try:
            d = datetime.strptime(str(published_at)[:10], "%Y-%m-%d").date()
            return d, (d.month, d.day)
        except Exception:
            pass

    raw = row[4] if len(row) > 4 else None
    if raw:
        s = str(raw).strip()
        for fmt in ("%m.%d", "%Y-%m-%d"):
            try:
                d = datetime.strptime(s, fmt)
                return (d.date() if fmt == "%Y-%m-%d" else None), (d.month, d.day)
            except Exception:
                continue
    return None, None


def _build_filter_text(case_filter, date_mode, start_dt, end_dt):
    parts = []
    if case_filter.get('disease'):
        parts.append(f"病种={case_filter['disease']}")
    if case_filter.get('gender'):
        parts.append(f"性别={case_filter['gender']}")
    if case_filter.get('hospital'):
        parts.append(f"医院={case_filter['hospital']}")
    if date_mode == 'range' and (start_dt or end_dt):
        parts.append(
            f"日期={start_dt.isoformat() if start_dt else '不限'}~{end_dt.isoformat() if end_dt else '不限'}"
        )
    else:
        parts.append("日期=全部数据")
    return "；".join(parts) if parts else "全部记录"


def _filter_cases(cases, params):
    """按病例条件与时间范围过滤，并显式记录未知年份记录的去向。

    返回 dict：
      rows                过滤后的记录
      dateMode            all / range
      startDate/endDate   生效的日期范围
      unknownYearExcluded 因日期范围被排除的"年份未知"记录数
      unknownYearIncluded 选择全部数据时纳入的"年份未知"记录数
      filterText          人类可读的筛选说明
    """
    params = params or {}
    case_filter = params.get('caseFilter') or {}
    disease = case_filter.get('disease') or ''
    gender = case_filter.get('gender') or ''
    hospital = case_filter.get('hospital') or ''

    start_dt = _parse_filter_date(params.get('startDate'))
    end_dt = _parse_filter_date(params.get('endDate'))

    explicit_mode = str(params.get('dateMode') or '').lower()
    if explicit_mode in ('all', 'range'):
        date_mode = explicit_mode
    else:
        date_mode = 'range' if (start_dt or end_dt) else 'all'

    use_range = date_mode == 'range' and (start_dt or end_dt)

    result = []
    unknown_excluded = 0
    unknown_included = 0

    for row in cases:
        r_type = row[1] if len(row) > 1 else None
        r_gender = row[2] if len(row) > 2 else None
        r_hospital = row[7] if len(row) > 7 else None

        if disease and r_type != disease:
            continue
        if gender and r_gender != gender:
            continue
        if hospital and r_hospital != hospital:
            continue

        full_date, _ = _case_date_info(row)
        if use_range:
            if full_date is None:
                unknown_excluded += 1
                continue
            if start_dt and full_date < start_dt:
                continue
            if end_dt and full_date > end_dt:
                continue
        else:
            if full_date is None:
                unknown_included += 1

        result.append(row)

    return {
        'rows': result,
        'dateMode': date_mode,
        'startDate': start_dt.isoformat() if start_dt else None,
        'endDate': end_dt.isoformat() if end_dt else None,
        'unknownYearExcluded': unknown_excluded,
        'unknownYearIncluded': unknown_included,
        'filterText': _build_filter_text(case_filter, date_mode, start_dt, end_dt),
    }


def _build_kpi(cases):
    total = len(cases)
    ages = []
    for r in cases:
        try:
            ages.append(float(r[3]))
        except Exception:
            continue
    avg_age = round(sum(ages) / len(ages), 1) if ages else None

    sorted_ages = sorted(ages)
    median_age = None
    if sorted_ages:
        mid = len(sorted_ages) // 2
        median_age = (
            sorted_ages[mid]
            if len(sorted_ages) % 2
            else round((sorted_ages[mid - 1] + sorted_ages[mid]) / 2, 1)
        )

    disease_count = {}
    for r in cases:
        t = (r[1] if len(r) > 1 else None) or '未填写'
        disease_count[t] = disease_count.get(t, 0) + 1
    top_disease = max(disease_count, key=disease_count.get) if disease_count else None
    top_share = round(disease_count[top_disease] / total * 100, 1) if total and top_disease else None

    dept_count = {}
    for r in cases:
        d = (r[8] if len(r) > 8 else None) or '未填写'
        dept_count[d] = dept_count.get(d, 0) + 1
    top_department = max(dept_count, key=dept_count.get) if dept_count else None

    gender_male = sum(1 for r in cases if len(r) > 2 and r[2] == '男')
    gender_female = sum(1 for r in cases if len(r) > 2 and r[2] == '女')

    return [
        {
            "key": "total",
            "label": "筛选病例数",
            "value": total,
            "desc": "当前筛选条件下的记录条数（构成比的分母）。"
        },
        {
            "key": "avgAge",
            "label": "平均年龄",
            "value": avg_age,
            "desc": "按年龄可解析的记录计算；缺失不计入分母。"
        },
        {
            "key": "topDisease",
            "label": "最多病种",
            "value": top_disease,
            "desc": f"出现次数最高的病种，占筛选病例 {top_share}%。" if top_share is not None else "无数据。"
        },
        {
            "key": "medianAge",
            "label": "年龄中位数",
            "value": median_age,
            "desc": "比平均值更不受极端年龄影响。"
        },
        {
            "key": "topDepartment",
            "label": "最多科室",
            "value": top_department,
            "desc": "按收录记录数排序，不代表实际接诊量。"
        },
        {
            "key": "genderSplit",
            "label": "性别构成",
            "value": f"男 {gender_male} / 女 {gender_female}",
            "desc": "以筛选病例总数为分母，未知性别未计入两端。"
        },
    ]


def _apply_variables_to_text(template_str, var_map):
    if not template_str:
        return ""

    def replace(match):
        key = match.group(1).strip()
        value = var_map.get(key)
        if value is None or value == "":
            return match.group(0)
        return str(value)

    return re.sub(r"{{(.*?)}}", replace, template_str)


def _build_chart_payload(rows, cfg):
    """为报告中的图表区块生成真实聚合结果（不再返回空对象）。"""
    dimension = (cfg.get('dimension') or 'type').strip()
    index_map = {
        'type': 1, 'gender': 2, 'age': 3, 'department': 8, 'docHospital': 7,
    }
    idx = index_map.get(dimension, 1)
    labels = {
        'type': '病种', 'gender': '性别', 'age': '年龄',
        'department': '科室', 'docHospital': '医院',
    }

    counts = Counter()
    for r in rows:
        if len(r) > idx:
            counts[(r[idx] if r[idx] not in (None, '') else '未填写')] += 1

    top_n = int(cfg.get('topN') or 8)
    items = counts.most_common(top_n)
    return {
        "dimension": dimension,
        "dimensionLabel": labels.get(dimension, dimension),
        "chartType": cfg.get('chartType') or 'bar',
        "categories": [i[0] for i in items],
        "series": [{"name": "记录数", "data": [i[1] for i in items]}],
        "total": len(rows),
        "note": f"分母为筛选病例数 {len(rows)} 条；构成比 = 该类别记录数 / 筛选病例数",
    }


def _build_similar_case_rows(query, field_names, ai_engine):
    """调用已加载的 BERT 检索，返回相似病例表格行（而非复用筛选结果）。"""
    if not query or ai_engine is None:
        return [], "未提供参照病例文本或 AI 引擎未就绪，无法生成相似病例"
    try:
        result = ai_engine.predict(query)
    except Exception as e:
        return [], f"相似病例检索失败：{e}"

    similar = result.get('similar_cases') or []
    if not similar:
        return [], "未检索到相似病例（相似度过低）"

    # 模板字段名与检索结果字段名的映射
    alias = {
        'type': 'type', 'disease': 'type', 'gender': 'gender', 'age': 'age',
        'time': 'visitTime', 'visitTime': 'visitTime',
        'content': 'content', 'symptoms': 'symptoms',
        'docName': 'docName', 'docHospital': 'docHospital',
        'department': 'department', 'detailUrl': 'detailUrl',
    }
    rows = []
    for item in similar[:10]:
        rows.append([item.get(alias.get(f, f), '') for f in field_names])
    return rows, ""


def _build_sections_from_template(template, filtered_cases, kpi, params, filter_result=None, ai_engine=None):
    sections = []
    blocks = template.get('blocks') or []
    filter_result = filter_result or {}

    case_filter = params.get('caseFilter') or {}

    top_disease_value = None
    for item in kpi:
        if item.get('key') == 'topDisease':
            top_disease_value = item.get('value')
            break

    var_map = {
        'startDate': params.get('startDate') or '',
        'endDate': params.get('endDate') or '',
        'disease': case_filter.get('disease') or '',
        'gender': case_filter.get('gender') or '',
        'hospital': case_filter.get('hospital') or '',
        'total_cases': len(filtered_cases),
        'top_disease': top_disease_value or '',
        'query': params.get('query') or case_filter.get('disease') or '',
        'filter_text': filter_result.get('filterText') or '',
        'unknown_year': filter_result.get('unknownYearExcluded', 0),
    }

    for blk in blocks:
        blk_type = blk.get('type')
        cfg = blk.get('config') or {}
        blk_id = blk.get('id')

        if blk_type == 'text':
            tpl_str = cfg.get('template') or ''
            content = _apply_variables_to_text(tpl_str, var_map)
            sections.append({
                "id": blk_id,
                "type": "text",
                "typeLabel": "文本说明",
                "title": "诊断说明 / 报告概述",
                "runtimeContent": content,
            })
        elif blk_type == 'kpi':
            sections.append({
                "id": blk_id,
                "type": "kpi",
                "typeLabel": "关键指标",
                "title": "关键统计指标",
                "runtimeKpi": kpi,
            })
        elif blk_type == 'chart':
            sections.append({
                "id": blk_id,
                "type": "chart",
                "typeLabel": "统计图表",
                "title": cfg.get('title') or "统计图表",
                "chartDesc": cfg.get('desc') or "",
                "chartType": cfg.get('chartType') or "",
                "data": _build_chart_payload(filtered_cases, cfg),
            })
        elif blk_type == 'table':
            source = cfg.get('source') or ''
            fields_str = cfg.get('fields') or ''
            field_names = [f.strip() for f in fields_str.split(',') if f.strip()]
            if not field_names:
                continue

            header = [FIELD_LABELS.get(f, f) for f in field_names]
            note = ""

            rows = []
            if source == 'cases':
                rows_source = filtered_cases
                title = "筛选病例明细（Top 10）"
                for r in rows_source[:10]:
                    row_vals = []
                    for fname in field_names:
                        idx = CASES_COLUMN_INDEX.get(fname)
                        if idx is None or idx >= len(r):
                            row_vals.append("")
                        else:
                            row_vals.append(r[idx])
                    rows.append(row_vals)
            elif source == 'similar_cases':
                query = var_map['query'] or ''
                rows, note = _build_similar_case_rows(query, field_names, ai_engine)
                title = "相似病例（检索结果，参照文本：" + (query or "未提供") + "）"
            else:
                continue

            section = {
                "id": blk_id,
                "type": "table",
                "typeLabel": "病例表格",
                "title": title,
                "runtimeHeader": header,
                "runtimeRows": rows,
            }
            if note:
                section["note"] = note
            sections.append(section)

    return sections
