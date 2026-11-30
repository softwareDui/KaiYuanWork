import hashlib
import json
import os
from datetime import datetime

import pandas as pd
from medical_app.collection.haodf import identity
from medical_app.tracking.recorder import (
    build_deterministic_uid,
    create_operation,
    extract_stat_payload,
    record_case_events,
)
from utils import stats as stats_service
from utils.db_config import get_db_connection
from .snapshots import create_version_with_snapshot
from ..case_fields import REQUIRED_COLUMNS, TEMPLATE_COLUMNS


def _parse_full_date(value):
    """解析完整日期，返回 (ISO 日期 或 None, 年份是否可核实)。"""
    if not value:
        return None, 0
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            d = datetime.strptime(s, fmt)
            return d.date().isoformat(), 1
        except Exception:
            continue
    return None, 0


def read_import_dataframe(file):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext == '.csv':
        df = pd.read_csv(file)
    elif ext in ('.xls', '.xlsx'):
        df = pd.read_excel(file, engine='openpyxl')
    else:
        raise ValueError('仅支持 CSV / Excel 文件导入')

    cols = [str(c).strip() for c in df.columns]
    if cols != TEMPLATE_COLUMNS:
        raise ValueError('文件列结构与导入模板不一致，请先下载最新模板')
    return df.where(pd.notnull(df), None)


def analyze_import(df):
    """逐行校验、识别重复并给出预检结论（不写库）。"""
    try:
        existing_rows = stats_service.fetch_cases({'includeMock': True})
        existing_hashes = {r.get('content_hash') for r in existing_rows if r.get('content_hash')}
    except Exception:
        existing_hashes = set()

    seen = {}
    accepted = []
    problems = []
    counts = {
        'read': len(df),
        'invalid': 0,
        'duplicateInFile': 0,
        'duplicateInDb': 0,
        'unknownYear': 0,
        'wouldInsert': 0,
    }

    for idx, row in df.iterrows():
        rowno = idx + 2  # 表头 + 1-based
        reasons = []
        blocking = False

        missing = [
            c for c in REQUIRED_COLUMNS
            if row.get(c) is None or (isinstance(row.get(c), str) and not row.get(c).strip())
        ]
        if missing:
            reasons.append('缺少必填字段：' + '、'.join(missing))
            blocking = True
            counts['invalid'] += 1

        url = row.get('detailUrl')
        content = row.get('content')
        row_hash = hashlib.sha256(f"{url or ''}|{content or ''}".encode('utf-8')).hexdigest()

        if row_hash in seen:
            reasons.append(f"文件内重复（与第 {seen[row_hash]} 行相同）")
            blocking = True
            counts['duplicateInFile'] += 1
        elif row_hash in existing_hashes:
            reasons.append('与库内已有记录重复')
            blocking = True
            counts['duplicateInDb'] += 1
        else:
            seen[row_hash] = rowno

        published_at, year_known = _parse_full_date(row.get('time'))
        if not year_known:
            reasons.append('日期仅有月日，年份未知（可用，但无法参与日期范围筛选）')
            counts['unknownYear'] += 1

        if not blocking:
            counts['wouldInsert'] += 1
            accepted.append({
                'values': tuple(
                    (None if (isinstance(v, float) and pd.isna(v)) else v)
                    for v in [row.get(c) for c in TEMPLATE_COLUMNS]
                ),
                'published_at': published_at,
                'year_known': year_known,
                'content_hash': row_hash,
                'case_uid': identity(url) or build_deterministic_uid(url, content, rowno),
            })

        if reasons:
            preview = {c: ('' if row.get(c) is None else str(row.get(c))[:40]) for c in REQUIRED_COLUMNS}
            problems.append({
                'row': rowno,
                'blocking': blocking,
                'reasons': reasons,
                'preview': preview,
            })

    return {'counts': counts, 'accepted': accepted, 'problems': problems}


def save_import_batch(filename, analysis):
    """在同一事务内写入病例、批次、来源操作、快照和逐条变更事件。"""
    counts = analysis['counts']
    accepted = analysis['accepted']

    inserted = 0
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if accepted:
            sql = (
                "INSERT INTO cases (type, gender, age, time, content, "
                "docName, docHospital, department, detailUrl, height, weight, "
                "illDuration, allergy, published_at, year_known, source, is_mock, "
                "content_hash, case_uid, crawled_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
            )
            now = datetime.now()
            payload = []
            events = []
            for idx, item in enumerate(accepted, start=1):
                uid = item.get('case_uid') or f"imp:{item['content_hash'][:16]}:{idx}"
                payload.append(
                    item['values'] + (
                        item['published_at'], item['year_known'], 'import', 0,
                        item['content_hash'], uid, now,
                    )
                )
                row_dict = dict(zip(TEMPLATE_COLUMNS, item['values']))
                row_dict.update({
                    'published_at': item['published_at'],
                    'year_known': item['year_known'],
                    'source': 'import',
                    'is_mock': 0,
                })
                events.append({
                    'case_uid': uid,
                    'change_type': 'insert',
                    'existed_before': False,
                    'existed_after': True,
                    'before': None,
                    'after': extract_stat_payload(row_dict),
                })
            cursor.executemany(sql, payload)
            inserted = cursor.rowcount or len(payload)

        dup_skipped = counts['duplicateInFile'] + counts['duplicateInDb']
        cursor.execute(
            "INSERT INTO import_batches "
            "(filename, mode, total_read, inserted, skipped_duplicate, failed, detail) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                filename, 'import', counts['read'], inserted,
                dup_skipped,
                counts['invalid'],
                json.dumps(counts, ensure_ascii=False),
            )
        )
        batch_id = cursor.lastrowid

        if accepted:
            op_id = create_operation(
                cursor,
                op_type='import',
                trigger_mode='file_upload',
                source_code=filename,
                import_batch_id=batch_id,
                operator='数据导入',
                checked_count=counts['read'],
                unchanged_count=dup_skipped,
                inserted_count=inserted,
            )
            version_id = create_version_with_snapshot(
                conn,
                action='import',
                description=(
                    f"文件 {filename} 导入：读取 {counts['read']} 条，"
                    f"新增 {inserted} 条，跳过重复 {dup_skipped} 条，"
                    f"无效 {counts['invalid']} 条"
                ),
                operator='数据导入',
                delta_records=inserted,
                operation_id=op_id,
                checked_count=counts['read'],
                unchanged_count=dup_skipped,
                inserted_count=inserted,
                snapshot_schema_ver=2,
            )
            record_case_events(cursor, version_id, op_id, events)

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()

    return {
        'batchId': batch_id,
        'read': counts['read'],
        'inserted': inserted,
        'skippedDuplicate': counts['duplicateInFile'] + counts['duplicateInDb'],
        'failed': counts['invalid'],
        'unknownYear': counts['unknownYear'],
    }
