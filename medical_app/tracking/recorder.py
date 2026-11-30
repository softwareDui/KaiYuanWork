"""病例变更操作与逐条变更事件记录工具（与业务写入共用同一数据库事务）。"""
import hashlib
import json
from datetime import date, datetime

from medical_app.collection.haodf import identity

STAT_FIELDS = (
    "type",
    "gender",
    "age",
    "time",
    "department",
    "docHospital",
    "height",
    "weight",
    "illDuration",
    "allergy",
    "published_at",
    "year_known",
    "source",
    "is_mock",
)


def _norm_date(value):
    if value is None or value == "":
        return None
    if isinstance(value, (datetime, date)):
        return value.date().isoformat() if isinstance(value, datetime) else value.isoformat()
    return str(value)


def extract_stat_payload(record):
    """提取用于复算筛选口径与分子/分母状态的字段（不含姓名、链接、问诊原文等隐私字段）。"""
    if not record:
        return None
    payload = {}
    for field in STAT_FIELDS:
        val = record.get(field)
        if field == "published_at":
            payload[field] = _norm_date(val)
        elif field == "year_known":
            payload[field] = int(val or 0)
        elif field == "is_mock":
            payload[field] = int(val or 0)
        elif val is None:
            payload[field] = None
        else:
            payload[field] = str(val)
    return payload


def make_trace_code(case_uid):
    """基于内部稳定 case_uid 派生不可逆的脱敏追踪编号（与行号、详情链接分离）。"""
    digest = hashlib.sha256(f"kaiyuan-trace-v1:{case_uid}".encode("utf-8")).hexdigest()[:8].upper()
    return f"TRC-{digest}"


def build_deterministic_uid(detail_url, content, occurrence=1):
    """为缺失或链接冲突的病例生成确定性内部追踪键。"""
    raw = f"{(detail_url or '').strip()}|{(content or '').strip()}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"case:{digest}:{int(occurrence)}"


def resolve_unique_haodf_uid(detail_url):
    """若 detailUrl 为标准好大夫病程链接则返回规范身份键，否则返回 None。"""
    return identity(detail_url)


def create_operation(
    cursor,
    op_type,
    trigger_mode,
    source_code=None,
    target_disease=None,
    crawl_run_id=None,
    import_batch_id=None,
    rollback_target_version_id=None,
    operator="系统",
    checked_count=0,
    unchanged_count=0,
    inserted_count=0,
    updated_count=0,
    removed_count=0,
):
    """创建来源操作记录并返回 operation_id。"""
    cursor.execute(
        """
        INSERT INTO change_operations (
          op_type, trigger_mode, source_code, target_disease,
          crawl_run_id, import_batch_id, rollback_target_version_id,
          checked_count, unchanged_count, inserted_count, updated_count, removed_count,
          operator, created_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
        """,
        (
            op_type,
            trigger_mode,
            source_code,
            target_disease,
            crawl_run_id,
            import_batch_id,
            rollback_target_version_id,
            int(checked_count),
            int(unchanged_count),
            int(inserted_count),
            int(updated_count),
            int(removed_count),
            operator,
        ),
    )
    return cursor.lastrowid


def update_operation_counts(
    cursor,
    operation_id,
    checked_delta=0,
    unchanged_delta=0,
    inserted_delta=0,
    updated_delta=0,
    removed_delta=0,
):
    """累加来源操作的检查、未变、新增、修订、移除计数。"""
    if not operation_id:
        return
    cursor.execute(
        """
        UPDATE change_operations
        SET checked_count = checked_count + %s,
            unchanged_count = unchanged_count + %s,
            inserted_count = inserted_count + %s,
            updated_count = updated_count + %s,
            removed_count = removed_count + %s
        WHERE id = %s
        """,
        (
            int(checked_delta),
            int(unchanged_delta),
            int(inserted_delta),
            int(updated_delta),
            int(removed_delta),
            operation_id,
        ),
    )


def record_case_events(cursor, version_id, operation_id, events):
    """批量写入逐条病例变更明细，保证与版本快照在同一事务提交。"""
    if not events:
        return
    payload = []
    for ev in events:
        before_obj = ev.get("before")
        after_obj = ev.get("after")
        payload.append(
            (
                int(version_id),
                operation_id,
                str(ev["case_uid"]),
                ev["change_type"],
                1 if ev.get("existed_before") else 0,
                1 if ev.get("existed_after") else 0,
                json.dumps(before_obj, ensure_ascii=False) if before_obj is not None else None,
                json.dumps(after_obj, ensure_ascii=False) if after_obj is not None else None,
            )
        )
    cursor.executemany(
        """
        INSERT INTO case_change_events (
          version_id, operation_id, case_uid, change_type,
          existed_before, existed_after, before_json, after_json, created_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())
        """,
        payload,
    )
