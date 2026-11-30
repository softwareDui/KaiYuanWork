"""数据变化追踪所需的表结构幂等升级、历史标识回填与基线版本初始化。"""
from medical_app.collection.haodf import identity
from medical_app.data.snapshots import create_version_with_snapshot
from utils.db_config import get_db_connection
from .recorder import (
    build_deterministic_uid,
    create_operation,
    extract_stat_payload,
    record_case_events,
)

CASES_V2_COLUMNS = (
    ("case_uid", "VARCHAR(80) NULL COMMENT '稳定内部病例追踪标识'"),
)

DATA_VERSIONS_COLUMNS = (
    ("operation_id", "BIGINT NULL COMMENT '关联来源操作 ID'"),
    ("page_no", "INT NULL COMMENT '分页提交页码'"),
    ("checked_count", "INT NOT NULL DEFAULT 0 COMMENT '本次检查条数'"),
    ("unchanged_count", "INT NOT NULL DEFAULT 0 COMMENT '内容未变条数'"),
    ("inserted_count", "INT NOT NULL DEFAULT 0 COMMENT '新增条数'"),
    ("updated_count", "INT NOT NULL DEFAULT 0 COMMENT '修订条数'"),
    ("removed_count", "INT NOT NULL DEFAULT 0 COMMENT '移除条数'"),
    ("snapshot_schema_ver", "TINYINT NOT NULL DEFAULT 1 COMMENT '快照字段版本 1=旧版 2=含v2完整字段'"),
)

SNAPSHOT_EXTRA_COLUMNS = (
    ("case_uid", "VARCHAR(80) NULL"),
    ("published_at", "DATE NULL"),
    ("year_known", "TINYINT NOT NULL DEFAULT 0"),
    ("crawled_at", "DATETIME NULL"),
    ("source", "VARCHAR(32) NULL"),
    ("is_mock", "TINYINT NOT NULL DEFAULT 0"),
    ("content_hash", "CHAR(64) NULL"),
)


def _column_exists(cursor, table, column):
    cursor.execute(
        "SELECT COUNT(*) FROM information_schema.columns "
        "WHERE table_schema = DATABASE() AND table_name = %s AND column_name = %s",
        (table, column),
    )
    return (cursor.fetchone()[0] or 0) > 0


def _index_exists(cursor, table, index_name):
    cursor.execute(
        "SELECT COUNT(*) FROM information_schema.statistics "
        "WHERE table_schema = DATABASE() AND table_name = %s AND index_name = %s",
        (table, index_name),
    )
    return (cursor.fetchone()[0] or 0) > 0


def _ensure_columns(cursor, table, columns):
    for col_name, ddl in columns:
        if not _column_exists(cursor, table, col_name):
            cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN `{col_name}` {ddl}")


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
    """幂等创建/扩展追踪表结构，并回填 case_uid 与基线版本。"""
    own_conn = conn is None
    if own_conn:
        conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS change_operations (
              id BIGINT NOT NULL AUTO_INCREMENT,
              op_type VARCHAR(32) NOT NULL,
              trigger_mode VARCHAR(32) NOT NULL,
              source_code VARCHAR(128) DEFAULT NULL,
              target_disease VARCHAR(64) DEFAULT NULL,
              crawl_run_id BIGINT DEFAULT NULL,
              import_batch_id BIGINT DEFAULT NULL,
              rollback_target_version_id INT DEFAULT NULL,
              checked_count INT NOT NULL DEFAULT 0,
              unchanged_count INT NOT NULL DEFAULT 0,
              inserted_count INT NOT NULL DEFAULT 0,
              updated_count INT NOT NULL DEFAULT 0,
              removed_count INT NOT NULL DEFAULT 0,
              operator VARCHAR(64) DEFAULT '系统',
              created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
              PRIMARY KEY (id),
              KEY idx_change_ops_type (op_type, created_at),
              KEY idx_change_ops_run (crawl_run_id),
              KEY idx_change_ops_batch (import_batch_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS case_change_events (
              id BIGINT NOT NULL AUTO_INCREMENT,
              version_id INT NOT NULL,
              operation_id BIGINT DEFAULT NULL,
              case_uid VARCHAR(80) NOT NULL,
              change_type VARCHAR(16) NOT NULL,
              existed_before TINYINT(1) NOT NULL DEFAULT 0,
              existed_after TINYINT(1) NOT NULL DEFAULT 0,
              before_json JSON DEFAULT NULL,
              after_json JSON DEFAULT NULL,
              created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
              PRIMARY KEY (id),
              KEY idx_cce_version (version_id),
              KEY idx_cce_operation (operation_id),
              KEY idx_cce_case_uid (case_uid)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
        )

        _ensure_columns(cursor, "cases", CASES_V2_COLUMNS)
        if not _index_exists(cursor, "cases", "idx_cases_case_uid"):
            cursor.execute("CREATE INDEX idx_cases_case_uid ON cases (case_uid)")

        _ensure_columns(cursor, "data_versions", DATA_VERSIONS_COLUMNS)
        if not _index_exists(cursor, "data_versions", "idx_dv_operation_id"):
            cursor.execute("CREATE INDEX idx_dv_operation_id ON data_versions (operation_id)")

        _ensure_columns(cursor, "cases_snapshot", SNAPSHOT_EXTRA_COLUMNS)
        if not _index_exists(cursor, "cases_snapshot", "idx_cs_case_uid"):
            cursor.execute("CREATE INDEX idx_cs_case_uid ON cases_snapshot (case_uid)")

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
