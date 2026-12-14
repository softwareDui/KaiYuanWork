"""大屏参数校验与 HTTP 响应。"""
from threading import Lock

from flask import Blueprint, jsonify, request

from medical_app.collection.dataset import status
from medical_app.collection.projection import COVERAGE, FILTER_PARTS
from .service import SEXES, aggregate, older_details

bp = Blueprint("tcm_dashboard", __name__)
lock = Lock()


@bp.get("/tcm/dashboard")
def get_dashboard():
    sex = request.args.get("sex", "")
    kind = request.args.get("filter", "")
    parts = request.args.getlist("value")
    # 单项与配对筛选需要的值数量不同，先检查参数个数再访问下标。
    valid = sex in SEXES and len(parts) == FILTER_PARTS.get(kind, -1 if kind else 0)
    if valid and kind in ("age", "ageSymptom", "diagnosis"):
        valid = parts[0] in [str(i) for i in range(4 if kind == "diagnosis" else 6)]
    if valid and kind == "coverage":
        valid = parts[0] in COVERAGE
    if not valid or any(not part or len(part) > 4096 for part in parts):
        return jsonify(code=400, message="首页筛选条件无效。"), 400
    # 翻页沿用上次明细的游标，只补充更早的记录。
    if "before" in request.args:
        cursor = request.args["before"].split(",")
        if len(cursor) != 2 or not all(v.isdecimal() and len(v) <= 20 for v in cursor):
            return jsonify(code=400, message="病例位置无效"), 400
        return jsonify(code=200, data=older_details(sex, kind, parts, tuple(map(int, cursor))))
    with lock:
        progress = status()
        panels = aggregate(progress["versionId"], sex, kind, tuple(parts))
    return jsonify(code=200, data=dict(panels, progress=progress))
