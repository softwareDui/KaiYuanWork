from flask import Blueprint, current_app, jsonify, request, send_file

from .exporters import EXPORT_FORMATS
from .service import build_preview, prepare_export
from .summary import build_llm_summary

bp = Blueprint("reports", __name__)


@bp.route('/reports/generate', methods=['POST'])
def generate_report():
    data = request.get_json(force=True) or {}
    preview = build_preview(data, current_app.extensions["prediction_engine"])
    return jsonify({"message": "success", "code": 200, "data": preview})


@bp.route('/reports/export', methods=['POST'])
def export_report():
    data = request.get_json(force=True) or {}
    fmt = (data.get('format') or 'excel').lower()
    report = prepare_export(data, current_app.extensions["prediction_engine"])
    try:
        render, filename, mimetype = EXPORT_FORMATS.get(fmt, EXPORT_FORMATS["excel"])
        return send_file(render(report), as_attachment=True, download_name=filename, mimetype=mimetype)
    except Exception as e:
        print("导出报告失败：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500


@bp.route('/ai/report', methods=['POST'])
def ai_report():
    """调用 DeepSeek 生成简要诊断说明，给前端预览使用。"""
    data = request.get_json(force=True) or {}
    title = data.get("title") or "医疗数据分析报告"
    kpi = data.get("kpi") or []
    filters = data.get("filters") or {}

    summary = build_llm_summary(title, kpi, filters)

    return jsonify({
        "message": "success",
        "code": 200,
        "data": {
            "summary": summary
        }
    })
