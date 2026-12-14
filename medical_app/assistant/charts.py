"""复用首页聚合规则，为每种图表提供明确的单位、分母及核对数据。"""
import json
from pymysql.cursors import SSDictCursor
from medical_app.dashboard import service as board
from medical_app.cases import query as q
from medical_app.common.db import connect

CHARTS = {
    "age": "年龄与性别", "flow": "证型—方剂—药味", "diagnosis": "诊断记录结构",
    "radar": "主诉对比雷达", "formula": "方剂构成", "symptom": "主诉热点",
    "heat": "年龄段主诉画像", "herbs": "中药共现", "syndrome": "证型频次",
    "pairs": "常见药对", "body": "各年龄段平均身高 / 体重",
}


def aggregate(context):
    filters = context.get("filters", {})
    if not set(filters) - {"sex", "chart"} and not context.get("afterVersionId") and not context.get("item"):
        chart = filters.get("chart", {})
        return board.aggregate(context["versionId"], filters.get("sex", ""), chart.get("kind", ""), tuple(chart.get("parts", [])))
    where, args = q.scope(context["versionId"], filters, context.get("afterVersionId"), context.get("item"))
    with connect() as connection, connection.cursor(SSDictCursor) as cursor:
        cursor.execute("SELECT batch_id,projection FROM tcm_records WHERE " + where, args)
        rows = []
        for row in cursor:
            projection = json.loads(row["projection"])
            projection["batch"] = row["batch_id"]
            rows.append(projection)
    return board.summarize(rows, [])


def snapshot(context):
    # 从筛选条件重新计算统计值，助手无需依赖图表像素或页面显示时的舍入值。
    data = aggregate(context)
    chart, total = context["chartId"], data["count"]
    rows, columns = [], []
    note = "分母为当前范围全部医案；缺失值不填补。"
    # 空集合的比例保留为空，区分无可用样本和有样本但未命中。
    rate = lambda value, denominator: round(100 * value / denominator, 2) if denominator else None
    if chart == "age":
        columns = ["年龄段", "女性条数", "男性条数", "其他条数", "医案合计"]
        rows = [[label, *band, sum(band)] for label, band in zip(q.AGES, data["ages"])]
        note = f"年龄有效 {total-data['ageMissing']} 条，缺失 {data['ageMissing']} 条。柱形为医案条数。"
    elif chart in ("formula", "symptom", "syndrome"):
        key = {"formula":"formulas", "symptom":"symptoms", "syndrome":"syndromes"}[chart]
        columns = [CHARTS[chart], "医案条数", "占全部医案（%）"]
        rows = [[label, n, rate(n, total)] for label, n in data[key]]
    elif chart == "diagnosis":
        columns = ["诊断记录", "医案条数", "占全部医案（%）"]
        rows = [[label, n, rate(n,total)] for label,n in zip(["仅证型","证型与西医诊断","仅西医诊断","两项均缺"],data["diagnosis"])]
        note = "环形仅展示前三类，中心值为记有证型或西医诊断的医案合计；两项均缺另列，不能视为没有疾病。"
    elif chart == "flow":
        # 分开传递支持医案数和药味关联次数，避免把桑基图线宽解读为病例数。
        columns = ["来源层", "来源", "目标", "支持医案条数", "药味关联次数"]
        rows = [["证型" if stage==0 else "方剂", source, target, data["flow"]["support"][i], count] for i,(stage,source,target,count) in enumerate(data["flow"]["links"])]
        note = f"图中涵盖 {data['flow']['cases']} 条医案；线宽按选定药味关联次数计算，支持医案数按对应组合另计。前若干项筛选后的子图不代表全部关系，共现不代表疗效。"
    elif chart == "radar":
        columns = ["主诉关键词", "女性命中条数", "女性分母", "女性组内占比（%）", "男性命中条数", "男性分母", "男性组内占比（%）"]
        radar = data["radar"]
        for i,word in enumerate(radar["words"]):
            a,b = radar["series"][0][i],radar["series"][1][i]
            na,nb = radar["totals"]
            rows.append([word,a,na,rate(a,na),b,nb,rate(b,nb)])
        note = "两组各以筛选后的本组医案数为分母；关键词可重叠且不识别否定语境。"
    elif chart == "heat":
        columns = ["年龄段", "主诉关键词", "命中医案条数", "本年龄段分母", "组内占比（%）"]
        for i,band in enumerate(data["heat"]["counts"]):
            denominator = sum(data["ages"][i])
            rows.extend([[q.AGES[i],word,n,denominator,rate(n,denominator)] for word,n in zip(data["heat"]["words"],band)])
        note = "各单元格以对应年龄段的全部筛选医案为分母；年龄缺失记录不进入年龄分组。"
    elif chart in ("herbs", "pairs"):
        columns = ["药味一", "药味二", "共现医案条数", "占全部医案（%）"]
        herbs = data["herbs"]
        rows = [[herbs["words"][i],herbs["words"][j],n,rate(n,total)] for i,band in enumerate(herbs["counts"]) for j,n in enumerate(band[:i])]
        if chart == "pairs":
            rows = sorted([r for r in rows if r[2]],key=lambda r:-r[2])[:6]
        note = "与首页相同，选取前五味高频药的两两组合；每条医案内药名去重，不统计重复组合。共现不是疗效或用药建议。"
    elif chart == "body":
        columns = ["年龄段", "平均体重（kg）", "体重有效条数", "平均身高（cm）", "身高有效条数"]
        rows = [[label,band[0]["value"],band[0]["n"],band[1]["value"],band[1]["n"]] for label,band in zip(q.AGES,data["body"])]
        note = "身高与体重分别按各自有效记录计算均值，不能共用分母；年龄缺失记录不进入分组。空均值显示—，不补零。"
    return {"mode":"chart", "label":CHARTS[chart], "total":total, "columns":columns, "rows":rows, "items":[], "note":note}
