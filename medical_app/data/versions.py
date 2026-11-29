from datetime import datetime

from flask import Blueprint, jsonify
from utils.db_config import get_db_connection

from .snapshots import create_version_with_snapshot

bp = Blueprint("versions", __name__)


@bp.route('/data/versions', methods=['GET'])
def list_data_versions():
    """列出最近的数据版本记录。"""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, name, version_code, operator, description, created_at, total_records, delta_records "
            "FROM data_versions ORDER BY created_at DESC LIMIT 50"
        )
        rows = cursor.fetchall()

        versions = []
        for r in rows:
            created_at = r[5]
            if isinstance(created_at, datetime):
                t = created_at.strftime('%Y-%m-%d %H:%M:%S')
            else:
                t = str(created_at)
            versions.append({
                'id': r[0],
                'name': r[1],
                'version': r[2],
                'operator': r[3],
                'desc': r[4] or '',
                'time': t,
                'totalRecords': r[6],
                'deltaRecords': r[7],
            })

        return jsonify({'message': 'success', 'code': 200, 'data': versions})
    except Exception as e:
        print("数据版本列表接口异常：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@bp.route('/data/versions/<int:version_id>/rollback', methods=['POST'])
def rollback_version(version_id):
    """回滚到指定版本：用该版本的 cases 快照替换当前 cases 表。"""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM data_versions WHERE id=%s", (version_id,))
        if not cursor.fetchone():
            return jsonify({'message': 'not_found', 'code': 404, 'data': {}}), 404

        cursor.execute("SELECT COUNT(*) FROM cases")
        before_cnt = cursor.fetchone()[0] or 0

        # 清空当前 cases
        cursor.execute("DELETE FROM cases")

        # 从快照写回
        cursor.execute(
            """
            INSERT INTO cases (
              type, gender, age, time, content,
              docName, docHospital, department, detailUrl,
              height, weight, illDuration, allergy
            )
            SELECT
              type, gender, age, time, content,
              docName, docHospital, department, detailUrl,
              height, weight, illDuration, allergy
            FROM cases_snapshot
            WHERE version_id = %s
            """,
            (version_id,)
        )

        cursor.execute("SELECT COUNT(*) FROM cases")
        after_cnt = cursor.fetchone()[0] or 0
        delta = int(after_cnt) - int(before_cnt)

        # 新增一次回滚版本记录（也会写入当前快照）
        create_version_with_snapshot(
            conn,
            action='rollback',
            description=f'回滚到版本 {version_id}（记录数由 {before_cnt} 变为 {after_cnt}）',
            operator='系统',
            delta_records=delta
        )

        conn.commit()

        return jsonify({
            'message': 'success',
            'code': 200,
            'data': {'versionId': version_id, 'before': before_cnt, 'after': after_cnt, 'delta': delta}
        })
    except Exception as e:
        if conn:
            conn.rollback()
        print("数据版本回滚接口异常：", e)
        return jsonify({'message': 'error', 'code': 500, 'data': {'error': str(e)}}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
