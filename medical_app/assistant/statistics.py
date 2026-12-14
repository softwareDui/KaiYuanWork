"""本地统计证据与可选的汇总在线解读。"""

import json
import os
from urllib.request import Request, urlopen

from flask import Blueprint
from werkzeug.exceptions import BadRequest
from medical_app.common.http import ok, body
from medical_app.cases import query as q
from medical_app.cases.description import describe

bp = Blueprint("assistant", __name__)


@bp.post("/assistant/statistics")
def analyze():
    data = body()
    v = q.version(data.get("versionId"))
    key = q.dimension(data.get("dimension"))
    filters = data.get("filters", {})
    # 入口类别和版本区间共同约束统计范围，排名和总数来自同一批医案。
    selected = q.scope(v, filters, data.get("afterVersionId"), data.get("item"))
    result = q.totals(selected)
    label = q.DIMENSIONS[key]
    items = q.ranked(selected, key, 8)
    title = describe(filters)
    if data.get("afterVersionId"):
        title += f" · 版本 {data['afterVersionId']} 之后新增"
    if data.get("item"):
        item = data["item"]
        title += " · " + describe({item["dimension"]: item["value"]})
    n = result["total"]
    intro = f"共 {n:,} 条医案。"
    if items:
        first = items[0]
        intro += (
            f"{label}中，{first['name']}计 {first['count']} 条，占所选医案的 {first['count'] / n:.2%}。"
        )
    else:
        intro += f"没有可统计的{label}。"
    return ok(dict(result, versionId=v, scope=title, items=items, text=intro, dimension=key))


@bp.post("/assistant/explain")
def explain():
    # 此接口仅向在线模型发送数量与固定字段标签。
    data = body()
    q.integer(data.get("versionId"))
    _, selected = q.selected(data)
    from dotenv import dotenv_values
    from medical_app.common.paths import ROOT

    key = os.getenv("DEEPSEEK_API_KEY") or dotenv_values(ROOT / ".env").get("DEEPSEEK_API_KEY")
    # 在线解读依赖密钥，基础统计接口不依赖外部服务。
    if not key:
        raise BadRequest("未配置在线解读，本地统计仍可使用")
    stats = q.totals(selected)
    metrics = {q.COVERAGE[k]: v for k, v in stats["coverage"].items()}
    payload = {
        "model": "deepseek-chat",
        "messages": [
            {
                "role": "user",
                "content": f"仅用两句话说明各字段缺失对统计分析的影响，不作诊断。医案总数 {stats['total']}，"
                f"各字段有效条数 {metrics}。",
            }
        ],
    }
    req = Request(
        "https://api.deepseek.com/chat/completions",
        json.dumps(payload).encode(),
        {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    with urlopen(req, timeout=30) as response:
        return ok(json.load(response)["choices"][0]["message"]["content"])
