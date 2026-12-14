"""注册只读分析工具，与页面共用同一批已提交的医案记录。"""
from copy import deepcopy
from werkzeug.exceptions import BadRequest
from medical_app.cases import query as q
from medical_app.cases.description import describe
from .charts import CHARTS, snapshot

FILTERS = {"type": "object", "properties": {
    **{k: {"type": "string"} for k in ("sex", "syndrome", "formula", "western", "symptom", "herb", "keyword", "missingField")},
    "ageBand": {"type": "integer", "minimum": 0, "maximum": 5},
}, "additionalProperties": False}


def tool(name, description, properties):
    return {"type": "function", "function": {"name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "additionalProperties": False}}}


COMMON = {"dimension": {"type": "string", "enum": list(q.DIMENSIONS)}, "filters": FILTERS,
          "resetFilters": {"type": "boolean"}, "versionId": {"type": "integer"},
          "updateContext": {"type": "boolean", "description": "辅助核对时为false，避免覆盖用户当前范围；用户明确切换条件时为true，默认true。"}}
TOOLS = [
    tool("query_chart", "读取所选首页图表的精确统计、单位和分母。优先分析当前chartId，禁止用普通排行替代关系图、热图、雷达或均值。", {**COMMON,"chartId":{"type":"string","enum":list(CHARTS)}}),
    tool("query_statistics", "查询已采集医案的排行、数量与字段覆盖。继承会话条件；filters只更新明确改变的项。恢复全部用resetFilters=true。", COMMON),
    tool("compare_groups", "比较两组医案，分别给出样本量与组内占比。filters更新公共条件；groupA/groupB分别覆盖条件。", {**COMMON, "groupA": FILTERS, "groupB": FILTERS}),
    tool("explain_changes", "比较两个采集版本，表示入库变化，不是就诊时间或疗效变化。", {**COMMON, "afterVersionId": {"type": "integer"}}),
    tool("list_data_versions", "列出实际已提交采集版本，供选择前后版本。", {}),
    tool("list_filter_options", "查找实际已采集数据中的分类精确值。", {"dimension": COMMON["dimension"], "q": {"type": "string"}}),
]


def normalize_context(value):
    if not isinstance(value, dict):
        raise BadRequest("分析范围应为对象")
    allowed = {"versionId", "afterVersionId", "filters", "item", "dimension", "groupA", "groupB", "chartId"}
    if set(value) - allowed:
        raise BadRequest("分析范围含不支持的字段")
    # 先复制再规范化，校验失败时不改动上一次成功查询的上下文。
    result = deepcopy(value)
    # 在入口确定版本号，后续追问沿用该版本，除非显式要求更新。
    result["versionId"] = q.version(value.get("versionId"))
    result["dimension"] = q.dimension(value.get("dimension", "syndrome"))
    result["filters"] = deepcopy(value.get("filters", {}))
    if "chartId" in result and result["chartId"] not in CHARTS:
        raise BadRequest("不支持该图表")
    q.scope(result["versionId"], result["filters"], result.get("afterVersionId"), result.get("item"))
    for key in ("groupA", "groupB"):
        if key in result:
            if not isinstance(result[key], dict):
                raise BadRequest("分组条件应为对象")
            q.scope(result["versionId"], {**result["filters"], **result[key]})
    return result


def versions():
    from medical_app.common.db import connect
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT id,total,added,completed_at FROM tcm_batches ORDER BY id DESC LIMIT 100")
        return [{**row, "completed_at": str(row["completed_at"])} for row in cursor]


def execute(name, arguments, context):
    # 工具清单同时限定可执行的名称和参数，防止模型自行构造任意查询。
    definitions = {t["function"]["name"]: t["function"]["parameters"]["properties"] for t in TOOLS}
    if name not in definitions or not isinstance(arguments, dict) or set(arguments) - set(definitions[name]):
        raise BadRequest("工具名称或参数无效")
    if name == "list_data_versions":
        return {"versions": versions()}, context
    if name == "list_filter_options":
        key = q.dimension(arguments.get("dimension", context.get("dimension", "syndrome")))
        text = arguments.get("q", "")
        if not isinstance(text, str) or len(text) > 100:
            raise BadRequest("选项搜索词过长")
        data = q.counts(q.scope(q.version(context.get("versionId")), {}), key)
        return {"options": [q.category(key, k) for k in sorted(data, key=lambda k: (-data[k], k)) if text in k][:50]}, context
    # 新条件叠加在旧范围的副本上，只有显式重置才清空原筛选。
    next_context = deepcopy(context)
    if arguments.get("resetFilters") is True:
        next_context = {k: v for k, v in next_context.items() if k in ("versionId", "dimension", "chartId")}
        next_context["filters"] = {}
    if "filters" in arguments:
        if not isinstance(arguments["filters"], dict):
            raise BadRequest("筛选条件应为对象")
        next_context["filters"] = {**next_context.get("filters", {}), **arguments["filters"]}
        if name == "query_statistics" and "sex" in arguments["filters"]:
            next_context.pop("groupA", None)
            next_context.pop("groupB", None)
    for key in ("dimension", "versionId", "afterVersionId", "groupA", "groupB", "chartId"):
        if key in arguments:
            next_context[key] = arguments[key]
    next_context = normalize_context(next_context)
    # 框选问题按原图的统计口径取数，不能用通用排行榜替代。
    if name == "query_chart":
        if "chartId" not in next_context:
            raise BadRequest("请先选择图表")
        result = snapshot(next_context)
        return {"context":next_context,"result":result,"scope":describe(next_context["filters"])}, (context if arguments.get("updateContext") is False else next_context)
    v, key, filters = next_context["versionId"], next_context["dimension"], next_context["filters"]
    selected = q.scope(v, filters, next_context.get("afterVersionId"), next_context.get("item"))
    result = {**q.totals(selected), "items": q.ranked(selected, key, 15), "dimension": key, "label": q.DIMENSIONS[key]}
    if name == "compare_groups" or ("groupA" in next_context and name == "query_statistics"):
        a = next_context.setdefault("groupA", {"sex": "女"})
        b = next_context.setdefault("groupB", {"sex": "男"})
        # 两组比较都保留图表指定的目标对象及版本区间。
        scopes = [q.scope(v, {**filters, **group}, next_context.get("afterVersionId"), next_context.get("item")) for group in (a, b)]
        result.update(q.compare(*scopes, key), groupA=a, groupB=b, mode="compare")
    if name == "explain_changes":
        start = next_context.get("afterVersionId")
        if start is None:
            raise BadRequest("请先选择两个实际采集版本")
        result.update(q.compare(q.scope(start, filters, item=next_context.get("item")), q.scope(v, filters, item=next_context.get("item")), key), added=q.totals(selected), mode="changes")
    label = describe(filters)
    if result.get("mode") == "compare":
        label = "A组：" + describe({**filters, **a}) + " · B组：" + describe({**filters, **b})
    # 临时核对可使用新范围取数，同时让下一次追问继续沿用原范围。
    return {"context": next_context, "result": result, "scope": label}, (context if arguments.get("updateContext") is False else next_context)
