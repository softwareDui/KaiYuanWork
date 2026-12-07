"""数据变化追踪的历史标识回填与业务基线初始化；结构由 Flyway 管理。"""
from medical_app.collection.haodf import identity
from medical_app.data.snapshots import create_version_with_snapshot
from utils.db_config import get_db_connection
from .recorder import (
    build_deterministic_uid,
    create_operation,
    extract_stat_payload,
    record_case_events,
)

def backfill_cases_uids(cursor):
    """为尚未分配 case_uid 的病例确定性回填稳定内部标识，避免同链接多条记录合并失真。"""
    cursor.execute("SELECT COUNT(*) FROM cases WHERE case_uid IS NULL OR case_uid = ''")
    if not (cursor.fetchone()[0] or 0):
        return

    cursor.execute("SELECT id, detailUrl, content, case_uid FROM cases ORDER BY id ASC")
    rows = cursor.fetchall()

    haodf_counts = {}
    used_uids = set()
    for _cid, url, _content, uid in rows:
        if uid:
            used_uids.add(uid)
        key = identity(url)
        if key:
            haodf_counts[key] = haodf_counts.get(key, 0) + 1

    occ_counter = {}
    updates = []
    for cid, url, content, uid in rows:
        if uid:
            continue
        key = identity(url)
        if key and haodf_counts.get(key) == 1 and key not in used_uids:
            new_uid = key
        else:
            raw_key = f"{(url or '').strip()}|{(content or '').strip()}"
            occ = occ_counter.get(raw_key, 0) + 1
            occ_counter[raw_key] = occ
            new_uid = build_deterministic_uid(url, content, occ)
            while new_uid in used_uids:
                occ += 1
                occ_counter[raw_key] = occ
                new_uid = build_deterministic_uid(url, content, occ)
        used_uids.add(new_uid)
        updates.append((new_uid, cid))

    if updates:
        cursor.executemany("UPDATE cases SET case_uid = %s WHERE id = %s", updates)


def ensure_baseline_version(conn):
    """当病例表非空且尚无任何版本记录时，自动生成基线版本 V1 供变化追踪使用。"""
    with conn.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM data_versions")
        if (cursor.fetchone()[0] or 0) > 0:
            return None
        cursor.execute("SELECT COUNT(*) FROM cases")
        total = int(cursor.fetchone()[0] or 0)
        if total == 0:
            return None

        op_id = create_operation(
            cursor,
            op_type="init",
            trigger_mode="system",
            source_code="初始病例库",
            target_disease=None,
            operator="系统",
            checked_count=total,
            inserted_count=total,
        )

    version_id = create_version_with_snapshot(
        conn,
        action="init",
        description=f"初始化基线快照（共 {total} 条病例）",
        operator="系统",
        delta_records=total,
        operation_id=op_id,
        checked_count=total,
        inserted_count=total,
        snapshot_schema_ver=2,
    )

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT case_uid, type, gender, age, time, department, docHospital,
                   height, weight, illDuration, allergy, published_at, year_known, source, is_mock
            FROM cases ORDER BY id ASC
            """
        )
        cols = (
            "case_uid", "type", "gender", "age", "time", "department", "docHospital",
            "height", "weight", "illDuration", "allergy", "published_at", "year_known",
            "source", "is_mock",
        )
        events = []
        for row in cursor.fetchall():
            rec = dict(zip(cols, row))
            events.append({
                "case_uid": rec["case_uid"],
                "change_type": "insert",
                "existed_before": False,
                "existed_after": True,
                "before": None,
                "after": extract_stat_payload(rec),
            })
        record_case_events(cursor, version_id, op_id, events)

    return version_id


def ensure_tracking_schema(conn=None):
    """回填 case_uid 与业务基线版本，不修改数据库结构。"""
    own_conn = conn is None
    if own_conn:
        conn = get_db_connection()
    cursor = conn.cursor()
    try:
        backfill_cases_uids(cursor)
        conn.commit()

        ensure_baseline_version(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        if own_conn:
            conn.close()
