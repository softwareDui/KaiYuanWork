from flask import Blueprint, jsonify, request

from medical_app.tracking.engine import build_dashboard_tracking_summary
from utils import stats as stats_service

bp = Blueprint("analytics", __name__)


def _split_param(value):
    if not value:
        return []
    return [v for v in str(value).split(',') if v]


def _request_filters():
    """从请求中解析统一筛选条件（大屏、分组对比与质量看板共用）。"""
    filters = {}
    for key in ('gender', 'type', 'disease', 'department', 'docHospital', 'hospital',
                'ageBand', 'time'):
        values = _split_param(request.args.get(key))
        if values:
            filters[key] = values
    for key in ('ageMin', 'ageMax'):
        value = request.args.get(key)
        if value not in (None, ''):
            filters[key] = value
    return filters


def _legacy_row(case):
    """把 stats 层的 dict 还原成大屏历来的数组顺序，兼容现有前端。"""
    return [
        case.get('id'), case.get('type'), case.get('gender'), case.get('age'),
        case.get('time'), case.get('content'), case.get('docName'),
        case.get('docHospital'), case.get('department'), case.get('detailUrl'),
        case.get('height'), case.get('weight'), case.get('illDuration'),
        case.get('allergy'),
    ]


@bp.route('/getHomeData', methods=['GET', 'POST'])
def getHomeData():
    """大屏总览。所有指标来自 utils.stats，避免与前端/报告口径分叉。"""
    filters = _request_filters()
    overview = stats_service.build_overview(filters)
    tracking = build_dashboard_tracking_summary(filters)
    overview['tracking'] = tracking
    cases = stats_service.fetch_cases(filters)

    disease_items = overview['disease']['items']
    body_items = overview['body']['items']

    return jsonify({
        'message': 'success',
        'code': 200,
        'data': {
            # —— 新结构（推荐使用）——
            'overview': overview,
            'tracking': tracking,
            # —— 兼容旧字段 ——
            'pieData': overview['age']['bins'],
            'configOne': disease_items[:6],
            'wordData': disease_items,
            'casesData': [_legacy_row(c) for c in cases],
            'maxNum': overview['total'],
            'maxType': overview['kpi']['maxType'],
            'maxDep': overview['kpi']['maxDepartment'],
            'maxHos': overview['kpi']['maxHospital'],
            'maxAge': overview['kpi']['maxAge'],
            'minAge': overview['kpi']['minAge'],
            'boyList': overview['gender']['items']['male'],
            'girlList': overview['gender']['items']['female'],
            'ratioData': overview['gender']['ratio'],
            'circleData': overview['department']['items'],
            'lastData': {
                'xData': [i['name'] for i in body_items],
                'y1Data': [i['height'] for i in body_items],
                'y2Data': [i['weight'] for i in body_items],
            },
        }
    })


@bp.route('/stats/overview', methods=['GET', 'POST'])
def stats_overview():
    """统一口径的总览统计，供大屏与外部核对使用。"""
    try:
        filters = _request_filters()
        data = stats_service.build_overview(filters)
        data['tracking'] = build_dashboard_tracking_summary(filters)
        return jsonify({'message': 'success', 'code': 200, 'data': data})
    except Exception as e:
        print("总览统计接口异常：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500


@bp.route('/stats/groupCompare', methods=['POST'])
def stats_group_compare():
    """两组病例在病种/科室/医院/性别维度上的对比。"""
    try:
        payload = request.get_json(silent=True) or {}
        dimension = payload.get('dimension') or 'type'
        limit = payload.get('limit')
        group_a = payload.get('groupA') or {}
        group_b = payload.get('groupB') or {}
        data = stats_service.group_compare(group_a, group_b, dimension=dimension,
                                           limit=int(limit) if limit else None)
        return jsonify({'message': 'success', 'code': 200, 'data': data})
    except Exception as e:
        print("分组对比接口异常：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500


@bp.route('/stats/groupCases', methods=['POST'])
def stats_group_cases():
    """分组对比的下钻明细：保留组别与类别条件。"""
    try:
        payload = request.get_json(silent=True) or {}
        group = payload.get('group') or {}
        dimension = payload.get('dimension') or 'type'
        name = payload.get('name')
        limit = int(payload.get('limit') or 200)
        offset = int(payload.get('offset') or 0)
        data = stats_service.group_cases(group, dimension=dimension, name=name,
                                         limit=limit, offset=offset)
        return jsonify({'message': 'success', 'code': 200, 'data': data})
    except Exception as e:
        print("分组明细接口异常：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500


@bp.route('/stats/quality', methods=['GET'])
def stats_quality():
    """数据质量快照：缺失、疑似重复、未知年份、模拟标记。"""
    try:
        data = stats_service.quality_summary()
        return jsonify({'message': 'success', 'code': 200, 'data': data})
    except Exception as e:
        print("数据质量接口异常：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500
