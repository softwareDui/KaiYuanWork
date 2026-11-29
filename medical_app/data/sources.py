from datetime import datetime

from flask import Blueprint, jsonify, request
from utils.db_config import get_db_connection
from ..collection.settings import read_settings, save_settings
from ..collection.service import run
from ..collection.events import current_version

bp = Blueprint("sources", __name__)


@bp.route('/data/summary', methods=['GET'])
def data_summary():
    """数据统计：总量 / 今日更新 / 活跃数据源。"""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM cases")
        total_records = cursor.fetchone()[0] or 0

        cursor.execute(
            "SELECT COALESCE(SUM(delta_records), 0) FROM data_versions WHERE DATE(created_at) = CURDATE()"
        )
        today_updates = cursor.fetchone()[0] or 0

        cursor.execute(
            "SELECT COUNT(*) FROM data_sources WHERE enabled = 1 AND last_success_at >= NOW() - INTERVAL 1 DAY"
        )
        active_sources = cursor.fetchone()[0] or 0

        return jsonify({
            'message': 'success',
            'code': 200,
            'data': {
                'totalRecords': int(total_records),
                'todayUpdates': int(today_updates),
                'activeSources': int(active_sources)
            }
        })
    except Exception as e:
        print("数据统计接口异常：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@bp.route('/data/sources', methods=['GET'])
def list_data_sources():
    """列出所有数据源（主要是爬虫）。"""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, code, name, disease, type, description, enabled, status, "
            "last_run_at, last_success_at, last_delta, total_records "
            "FROM data_sources ORDER BY id ASC"
        )
        rows = cursor.fetchall()

        def status_label(status):
            if status == 'success':
                return '运行中'
            if status == 'running':
                return '采集中'
            if status == 'error':
                return '异常'
            if status == 'idle':
                return '空闲'
            return status or '未知'

        def fmt_time(dt):
            if not dt:
                return '从未更新'
            if isinstance(dt, datetime):
                return dt.strftime('%Y-%m-%d %H:%M:%S')
            return str(dt)

        # 以库内真实数据为准，避免"注册了 14 个爬虫但 totalRecords 全是 0"的失真状态
        cursor.execute(
            "SELECT type, COUNT(*), MAX(crawled_at), MAX(published_at) "
            "FROM cases WHERE is_mock = 0 GROUP BY type"
        )
        real_stats = {
            row[0]: {'count': row[1], 'lastCrawled': row[2], 'lastPublished': row[3]}
            for row in cursor.fetchall()
        }
        cursor.execute("SELECT type, COUNT(*) FROM cases WHERE is_mock = 1 GROUP BY type")
        mock_stats = {row[0]: row[1] for row in cursor.fetchall()}

        data = []
        for r in rows:
            disease = r[3]
            stat = real_stats.get(disease) or {}
            real_count = int(stat.get('count') or 0)
            last_time = stat.get('lastCrawled') or stat.get('lastPublished') or r[9] or r[8]
            data.append({
                'id': r[0],
                'code': r[1],
                'name': r[2],
                'disease': disease,
                'type': r[4],
                'desc': r[5],
                'enabled': bool(r[6]),
                'status': r[7],
                'statusLabel': status_label(r[7]),
                'lastUpdate': fmt_time(last_time),
                'lastDelta': r[10],
                # 真实计数优先；注册表里的累计值作为参考
                'totalRecords': real_count,
                'registeredRecords': r[11],
                'mockRecords': mock_stats.get(disease, 0),
            })

        return jsonify({'message': 'success', 'code': 200, 'data': data})
    except Exception as e:
        print("数据源列表接口异常：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@bp.route('/data/sources/<code>/toggle', methods=['POST'])
def toggle_data_source(code):
    """启用/停用指定数据源。"""
    conn = None
    cursor = None
    try:
        body = request.get_json(force=True, silent=True) or {}
        target_enabled = body.get('enabled')

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM crawl_settings WHERE id=1 FOR UPDATE")
        cursor.fetchone()
        cursor.execute("SELECT enabled FROM data_sources WHERE code=%s", (code,))
        row = cursor.fetchone()
        if not row:
            return jsonify({'message': 'not_found', 'code': 404, 'data': {}}), 404

        current_enabled = int(row[0]) == 1
        if target_enabled is None:
            target_enabled = not current_enabled

        cursor.execute(
            "UPDATE data_sources SET enabled=%s WHERE code=%s",
            (1 if target_enabled else 0, code)
        )
        if not target_enabled:
            cursor.execute("""UPDATE crawl_schedule SET selected=0,next_due=NULL,
                daily_pending=0,generation=generation+1 WHERE code=%s""",(code,))
            cursor.execute("""UPDATE crawl_settings SET realtime=0 WHERE id=1
                AND NOT EXISTS (SELECT 1 FROM crawl_schedule WHERE selected=1)""")
        conn.commit()

        return jsonify({
            'message': 'success',
            'code': 200,
            'data': {'code': code, 'enabled': bool(target_enabled)}
        })
    except Exception as e:
        if conn:
            conn.rollback()
        print("数据源启停接口异常：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@bp.route('/data/sources/<code>/run', methods=['POST'])
def run_data_source(code):
    try:
        body = request.get_json(silent=True) or {}
        pages = int(body.get('pages',3))
        if not 1 <= pages <= 20:
            raise ValueError('页数范围为 1 至 20')
        result = run(code,'manual',pages)
        result['disease'] = code
        return jsonify(message='success',code=200,data=result)
    except (ValueError, TypeError) as exc:
        return jsonify(message='error',code=400,data={'error':str(exc)}),400


@bp.get('/data/collection/version')
def collection_version():
    return jsonify(data=current_version())


@bp.route('/data/collection/settings',methods=['GET','PUT'])
def collection_settings():
    try:
        if request.method == 'PUT':
            save_settings(request.get_json() or {})
        return jsonify(data=read_settings())
    except ValueError as exc:
        return jsonify(message='error',data={'error':str(exc)}),400
