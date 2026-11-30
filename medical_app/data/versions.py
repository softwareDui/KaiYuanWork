from datetime import datetime

from flask import Blueprint, jsonify
from medical_app.tracking.recorder import (
    build_deterministic_uid,
    create_operation,
    extract_stat_payload,
    record_case_events,
)
from medical_app.tracking.schema import backfill_cases_uids
from scripts.migrate_v2 import content_hash as compute_content_hash, parse_time_value
from utils.db_config import get_db_connection

from .snapshots import create_version_with_snapshot

bp = Blueprint("versions", __name__)

_STATE_COLS = (
    "id", "case_uid", "type", "gender", "age", "time", "department", "docHospital",
    "height", "weight", "illDuration", "allergy", "published_at", "year_known",
    "source", "is_mock", "detailUrl", "content",
)


def _fetch_case_state_map(cursor):
    cursor.execute(
        f"SELECT {', '.join(_STATE_COLS)} FROM cases ORDER BY id ASC"
    )
    state_map = {}
    occ = {}
    for row in cursor.fetchall():
        rec = dict(zip(_STATE_COLS, row))
        uid = rec.get("case_uid")
        if not uid:
            raw_key = f"{(rec.get('detailUrl') or '').strip()}|{(rec.get('content') or '').strip()}"
            occ[raw_key] = occ.get(raw_key, 0) + 1
            uid = build_deterministic_uid(rec.get("detailUrl"), rec.get("content"), occ[raw_key])
        while uid in state_map:
            uid = f"{uid}#{rec['id']}"
        state_map[uid] = extract_stat_payload(rec)
    return state_map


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
            "FROM data_versions ORDER BY id DESC LIMIT 50"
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
    """回滚到指定版本：用该版本的 cases 快照替换当前 cases 表，并记录版本与逐条变更明细。"""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, COALESCE(snapshot_schema_ver, 1) FROM data_versions WHERE id=%s",
            (version_id,),
        )
        ver_row = cursor.fetchone()
        if not ver_row:
            return jsonify({'message': 'not_found', 'code': 404, 'data': {}}), 404
        schema_ver = int(ver_row[1] or 1)

        before_map = _fetch_case_state_map(cursor)
        before_cnt = len(before_map)

        # 清空当前 cases
        cursor.execute("DELETE FROM cases")

        # 从快照写回（兼容历史 v1 快照与 v2 完整快照）
        if schema_ver >= 2:
            cursor.execute(
                """
                INSERT INTO cases (
                  case_uid, type, gender, age, time, content,
                  docName, docHospital, department, detailUrl,
                  height, weight, illDuration, allergy,
                  published_at, year_known, crawled_at, source, is_mock, content_hash
                )
                SELECT
                  case_uid, type, gender, age, time, content,
                  docName, docHospital, department, detailUrl,
                  height, weight, illDuration, allergy,
                  published_at, COALESCE(year_known, 0), crawled_at,
                  COALESCE(source, 'haodf'), COALESCE(is_mock, 0), content_hash
                FROM cases_snapshot
                WHERE version_id = %s
                """,
                (version_id,),
            )
            backfill_cases_uids(cursor)
        else:
            cursor.execute(
                """
                INSERT INTO cases (
                  type, gender, age, time, content,
                  docName, docHospital, department, detailUrl,
                  height, weight, illDuration, allergy,
                  source, is_mock
                )
                SELECT
                  type, gender, age, time, content,
                  docName, docHospital, department, detailUrl,
                  height, weight, illDuration, allergy,
                  'haodf', 0
                FROM cases_snapshot
                WHERE version_id = %s
                """,
                (version_id,),
            )
            backfill_cases_uids(cursor)
            cursor.execute("SELECT id, time, detailUrl, content FROM cases")
            for cid, t_val, d_url, c_text in cursor.fetchall():
                parsed, known = parse_time_value(t_val)
                cursor.execute(
                    "UPDATE cases SET published_at=%s, year_known=%s, content_hash=%s WHERE id=%s",
                    (parsed, known, compute_content_hash(d_url, c_text), cid),
                )

        after_map = _fetch_case_state_map(cursor)
        after_cnt = len(after_map)
        delta = int(after_cnt) - int(before_cnt)

        events = []
        inserted_cnt = 0
        updated_cnt = 0
        removed_cnt = 0
        for uid in sorted(set(before_map) | set(after_map)):
            b_state = before_map.get(uid)
            a_state = after_map.get(uid)
            if b_state is None and a_state is not None:
                inserted_cnt += 1
                events.append({
                    "case_uid": uid,
                    "change_type": "insert",
                    "existed_before": False,
                    "existed_after": True,
                    "before": None,
                    "after": a_state,
                })
            elif b_state is not None and a_state is None:
                removed_cnt += 1
                events.append({
                    "case_uid": uid,
                    "change_type": "delete",
                    "existed_before": True,
                    "existed_after": False,
                    "before": b_state,
                    "after": None,
                })
            elif b_state != a_state:
                updated_cnt += 1
                events.append({
                    "case_uid": uid,
                    "change_type": "update",
                    "existed_before": True,
                    "existed_after": True,
                    "before": b_state,
                    "after": a_state,
                })

        op_id = create_operation(
            cursor,
            op_type="rollback",
            trigger_mode="rollback",
            source_code=f"回滚至 V{version_id}",
            rollback_target_version_id=version_id,
            operator="系统",
            checked_count=before_cnt + after_cnt,
            inserted_count=inserted_cnt,
            updated_count=updated_cnt,
            removed_count=removed_cnt,
        )

        # 新增一次回滚版本记录（也会写入当前快照）
        new_version_id = create_version_with_snapshot(
            conn,
            action='rollback',
            description=f'回滚到版本 {version_id}（记录数由 {before_cnt} 变为 {after_cnt}）',
            operator='系统',
            delta_records=delta,
            operation_id=op_id,
            checked_count=before_cnt + after_cnt,
            inserted_count=inserted_cnt,
            updated_count=updated_cnt,
            removed_count=removed_cnt,
            snapshot_schema_ver=2,
        )
        record_case_events(cursor, new_version_id, op_id, events)

        conn.commit()

        return jsonify({
            'message': 'success',
            'code': 200,
            'data': {
                'versionId': version_id,
                'newVersionId': new_version_id,
                'before': before_cnt,
                'after': after_cnt,
                'delta': delta,
            }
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
