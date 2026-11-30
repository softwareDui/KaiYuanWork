"""数据变化追踪 HTTP 接口蓝图。"""
from flask import Blueprint, jsonify, request

from .engine import (
    compare_tracking_versions,
    list_tracking_versions,
    query_tracking_cases,
)

bp = Blueprint("tracking", __name__)


def _parse_filters_from_query():
    filters = {}
    for key in ("gender", "type", "disease", "department", "docHospital", "hospital", "ageBand", "time"):
        val = request.args.get(key)
        if val:
            filters[key] = [v for v in str(val).split(",") if v]
    for key in ("ageMin", "ageMax", "dateStart", "dateEnd"):
        val = request.args.get(key)
        if val not in (None, ""):
            filters[key] = val
    return filters


@bp.route("/stats/tracking/versions", methods=["GET", "POST"])
def tracking_versions():
    """获取版本趋势序列（按提交时间正序）及当前口径下各版本分子/分母/占比。"""
    try:
        if request.method == "POST":
            body = request.get_json(silent=True) or {}
            target_disease = body.get("disease") or body.get("targetDisease") or None
            filters = body.get("filters") or {}
        else:
            target_disease = request.args.get("target") or request.args.get("targetDisease") or None
            filters = _parse_filters_from_query()

        data = list_tracking_versions(target_disease=target_disease, filters=filters)
        return jsonify({"message": "success", "code": 200, "data": data})
    except Exception as e:
        print("变化追踪版本列表接口异常：", e)
        return jsonify({"message": "error", "code": 500, "data": {"error": str(e)}}), 500


@bp.route("/stats/tracking/compare", methods=["POST"])
def tracking_compare():
    """获取两个版本之间的前后对照 KPI、批次贡献与瀑布图数据。"""
    try:
        body = request.get_json(silent=True) or {}
        target_disease = body.get("disease") or body.get("targetDisease") or None
        from_version = body.get("fromVersion")
        to_version = body.get("toVersion")
        filters = body.get("filters") or {}
        sort_by = body.get("sortBy") or "impact_abs"

        data = compare_tracking_versions(
            target_disease=target_disease,
            from_version=from_version,
            to_version=to_version,
            filters=filters,
            sort_by=sort_by,
        )
        return jsonify({"message": "success", "code": 200, "data": data})
    except Exception as e:
        print("变化追踪对比接口异常：", e)
        return jsonify({"message": "error", "code": 500, "data": {"error": str(e)}}), 500


@bp.route("/stats/tracking/cases", methods=["POST"])
def tracking_cases():
    """分页查询脱敏后的病例变更明细，支持维度、方向与合并/逐次视角切换。"""
    try:
        body = request.get_json(silent=True) or {}
        data = query_tracking_cases(
            target_disease=body.get("disease") or body.get("targetDisease") or None,
            from_version=body.get("fromVersion"),
            to_version=body.get("toVersion"),
            filters=body.get("filters") or {},
            scope=body.get("scope") or "all",
            direction=body.get("direction") or "all",
            view_mode=body.get("viewMode") or "merged",
            operation_key=body.get("operationKey") or None,
            commit_version_id=body.get("commitVersionId") or None,
            page=body.get("page") or 1,
            page_size=body.get("pageSize") or 20,
        )
        return jsonify({"message": "success", "code": 200, "data": data})
    except Exception as e:
        print("变化追踪明细接口异常：", e)
        return jsonify({"message": "error", "code": 500, "data": {"error": str(e)}}), 500
