"""数据变化追踪计算引擎：统一口径复算、顺序列占比影响归因、历史兼容与隐私脱敏。"""
import json
import re
from datetime import date, datetime

from medical_app.collection.haodf import identity
from utils.db_config import get_db_connection
from utils.stats import describe_filters, parse_age_band
from .recorder import build_deterministic_uid, extract_stat_payload, make_trace_code

TRIGGER_LABELS = {
    "system": "系统初始化",
    "manual": "手动定向采集",
    "realtime": "实时自动采集",
    "daily": "每日定时补采",
    "file_upload": "文件导入",
    "rollback": "版本回滚",
    "unrecorded": "历史来源未记录",
}

OP_TYPE_LABELS = {
    "init": "基线初始化",
    "crawl": "爬虫采集",
    "import": "文件导入",
    "rollback": "版本回滚",
    "unrecorded": "历史来源未记录",
}

CHANGE_TYPE_LABELS = {
    "insert": "新增",
    "update": "修订",
    "delete": "移除",
    "mixed": "多次变更",
}

DIFF_FIELD_LABELS = [
    ("type", "病种"),
    ("gender", "性别"),
    ("age", "年龄"),
    ("department", "科室"),
    ("docHospital", "医院"),
    ("time", "就诊时间"),
    ("published_at", "完整日期"),
    ("height", "身高"),
    ("weight", "体重"),
    ("illDuration", "病程"),
    ("allergy", "过敏史"),
]

_DIGITS_RE = re.compile(r"^[0-9]+$")


def _fmt_dt(value):
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d %H:%M:%S") if isinstance(value, datetime) else value.isoformat()
    return str(value)


def _as_list(value):
    if value is None or value == "":
        return []
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value if v not in (None, "")]
    return [str(value)]


def _parse_int_strict(value):
    if value is None:
        return None
    s = str(value).strip()
    if not _DIGITS_RE.match(s):
        return None
    return int(s)


def match_denominator(record, filters=None):
    """按 utils/stats.py 相同口径判断单条病例是否计入当前筛选分母。"""
    if not record:
        return False
    filters = filters or {}

    if not filters.get("includeMock") and int(record.get("is_mock") or 0) != 0:
        return False

    for f_key, col in (
        ("gender", "gender"),
        ("type", "type"),
        ("disease", "type"),
        ("department", "department"),
        ("docHospital", "docHospital"),
        ("hospital", "docHospital"),
    ):
        allowed = _as_list(filters.get(f_key))
        if allowed and (record.get(col) or "") not in allowed:
            return False

    age_min = _parse_int_strict(filters.get("ageMin"))
    age_max = _parse_int_strict(filters.get("ageMax"))
    if age_min is not None or age_max is not None:
        age_val = _parse_int_strict(record.get("age"))
        if age_val is None:
            return False
        if age_min is not None and age_val < age_min:
            return False
        if age_max is not None and age_val > age_max:
            return False

    bands = _as_list(filters.get("ageBand"))
    if bands:
        age_val = _parse_int_strict(record.get("age"))
        if age_val is None:
            return False
        matched_band = False
        for band in bands:
            rng = parse_age_band(band)
            if rng and rng[0] <= age_val < rng[1]:
                matched_band = True
                break
        if not matched_band:
            return False

    times = _as_list(filters.get("time"))
    if times and (record.get("time") or "") not in times:
        return False

    date_start = (filters.get("dateStart") or "").strip()
    date_end = (filters.get("dateEnd") or "").strip()
    if date_start or date_end:
        if int(record.get("year_known") or 0) != 1:
            return False
        pub = record.get("published_at")
        if not pub:
            return False
        pub_str = str(pub)[:10]
        if date_start and pub_str < date_start:
            return False
        if date_end and pub_str > date_end:
            return False

    return True


def match_numerator(record, filters=None, target_disease=None):
    """判断单条病例是否计入分子（须先满足分母口径，且匹配目标病种；target_disease 不写入分母筛选）。"""
    if not match_denominator(record, filters):
        return False
    if target_disease:
        return (record.get("type") or "") == str(target_disease)
    return True


def _load_versions(cursor):
    cursor.execute(
        """
        SELECT v.id, v.name, v.version_code, v.operator, v.action, v.description,
               v.created_at, v.total_records, v.delta_records,
               v.operation_id, v.page_no, v.checked_count, v.unchanged_count,
               v.inserted_count, v.updated_count, v.removed_count,
               COALESCE(v.snapshot_schema_ver, 1),
               o.op_type, o.trigger_mode, o.source_code, o.target_disease,
               o.crawl_run_id, o.import_batch_id, o.rollback_target_version_id
        FROM data_versions v
        LEFT JOIN change_operations o ON o.id = v.operation_id
        ORDER BY v.id ASC
        """
    )
    versions = []
    for row in cursor.fetchall():
        versions.append({
            "id": int(row[0]),
            "versionLabel": f"V{int(row[0])}",
            "name": row[1],
            "versionCode": row[2],
            "operator": row[3] or "系统",
            "action": row[4],
            "description": row[5] or "",
            "createdAt": _fmt_dt(row[6]),
            "totalRecords": int(row[7] or 0),
            "deltaRecords": int(row[8] or 0),
            "operationId": int(row[9]) if row[9] is not None else None,
            "pageNo": int(row[10]) if row[10] is not None else None,
            "checkedCount": int(row[11] or 0),
            "unchangedCount": int(row[12] or 0),
            "insertedCount": int(row[13] or 0),
            "updatedCount": int(row[14] or 0),
            "removedCount": int(row[15] or 0),
            "snapshotSchemaVer": int(row[16] or 1),
            "opType": row[17] or (row[4] if row[4] in OP_TYPE_LABELS else "unrecorded"),
            "triggerMode": row[18] or ("system" if row[4] == "init" else "unrecorded"),
            "sourceCode": row[19] or "",
            "targetDisease": row[20],
            "crawlRunId": row[21],
            "importBatchId": row[22],
            "rollbackTargetVersionId": row[23],
        })
    return versions


def _load_snapshot_map(cursor, version_id, schema_ver=2):
    cursor.execute(
        """
        SELECT id, case_uid, type, gender, age, time, department, docHospital,
               height, weight, illDuration, allergy, published_at, year_known,
               source, is_mock, detailUrl, content
        FROM cases_snapshot
        WHERE version_id = %s
        ORDER BY id ASC
        """,
        (int(version_id),),
    )
    cols = (
        "snap_id", "case_uid", "type", "gender", "age", "time", "department", "docHospital",
        "height", "weight", "illDuration", "allergy", "published_at", "year_known",
        "source", "is_mock", "detailUrl", "content",
    )
    rows = cursor.fetchall()
    result = {}
    occ = {}
    for row in rows:
        rec = dict(zip(cols, row))
        if int(schema_ver or 1) < 2 and rec.get("is_mock") is None:
            rec["is_mock"] = 0
        uid = rec.get("case_uid")
        if not uid:
            key = identity(rec.get("detailUrl"))
            if key and key not in result:
                uid = key
            else:
                raw_key = f"{(rec.get('detailUrl') or '').strip()}|{(rec.get('content') or '').strip()}"
                occ[raw_key] = occ.get(raw_key, 0) + 1
                uid = build_deterministic_uid(rec.get("detailUrl"), rec.get("content"), occ[raw_key])
        while uid in result:
            uid = f"{uid}#{rec['snap_id']}"
        result[uid] = extract_stat_payload(rec)
    return result


def _count_snapshot_metrics(snap_map, filters, target_disease):
    den = 0
    num = 0
    for rec in snap_map.values():
        if match_denominator(rec, filters):
            den += 1
            if not target_disease or (rec.get("type") or "") == str(target_disease):
                num += 1
    share = (100.0 * num / den) if den > 0 else None
    return num, den, share


def _parse_json_col(raw):
    if raw is None:
        return None
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return None


def _diff_snapshots_as_events(before_map, after_map):
    events = []
    for uid in sorted(set(before_map) | set(after_map)):
        b_rec = before_map.get(uid)
        a_rec = after_map.get(uid)
        if b_rec is None and a_rec is not None:
            events.append({
                "case_uid": uid,
                "change_type": "insert",
                "existed_before": False,
                "existed_after": True,
                "before": None,
                "after": a_rec,
            })
        elif b_rec is not None and a_rec is None:
            events.append({
                "case_uid": uid,
                "change_type": "delete",
                "existed_before": True,
                "existed_after": False,
                "before": b_rec,
                "after": None,
            })
        elif b_rec != a_rec:
            events.append({
                "case_uid": uid,
                "change_type": "update",
                "existed_before": True,
                "existed_after": True,
                "before": b_rec,
                "after": a_rec,
            })
    return events


def _load_commit_events(cursor, versions_in_interval, from_version_meta, filters):
    """加载区间 (from, to] 内每个提交版本的变更事件；若历史版本缺少事件则自动比对相邻快照补算。"""
    version_ids = [v["id"] for v in versions_in_interval]
    events_by_ver = {vid: [] for vid in version_ids}
    if version_ids:
        placeholders = ",".join(["%s"] * len(version_ids))
        cursor.execute(
            f"""
            SELECT version_id, operation_id, case_uid, change_type,
                   existed_before, existed_after, before_json, after_json
            FROM case_change_events
            WHERE version_id IN ({placeholders})
            ORDER BY id ASC
            """,
            version_ids,
        )
        for vid, op_id, uid, ctype, ex_b, ex_a, b_json, a_json in cursor.fetchall():
            events_by_ver[int(vid)].append({
                "operation_id": int(op_id) if op_id is not None else None,
                "case_uid": uid,
                "change_type": ctype,
                "existed_before": bool(ex_b),
                "existed_after": bool(ex_a),
                "before": _parse_json_col(b_json),
                "after": _parse_json_col(a_json),
            })

    reconstructed_versions = []
    prev_ver = from_version_meta
    prev_snap = None
    for v in versions_in_interval:
        vid = v["id"]
        has_recorded_events = bool(events_by_ver[vid])
        is_noop = (
            v["insertedCount"] == 0
            and v["updatedCount"] == 0
            and v["removedCount"] == 0
            and v["deltaRecords"] == 0
        )
        if not has_recorded_events and not is_noop:
            if prev_snap is None and prev_ver is not None:
                prev_snap = _load_snapshot_map(cursor, prev_ver["id"], prev_ver["snapshotSchemaVer"])
            elif prev_snap is None:
                prev_snap = {}
            curr_snap = _load_snapshot_map(cursor, vid, v["snapshotSchemaVer"])
            events_by_ver[vid] = _diff_snapshots_as_events(prev_snap, curr_snap)
            reconstructed_versions.append(v["versionLabel"])
            prev_snap = curr_snap
        else:
            prev_snap = None
        prev_ver = v

    return events_by_ver, reconstructed_versions


def _build_field_diffs(before_rec, after_rec):
    if not before_rec and not after_rec:
        return []
    b = before_rec or {}
    a = after_rec or {}
    diffs = []
    for field, label in DIFF_FIELD_LABELS:
        bv = b.get(field)
        av = a.get(field)
        b_disp = "未知" if bv in (None, "") else str(bv)
        a_disp = "未知" if av in (None, "") else str(av)
        if b_disp != a_disp:
            diffs.append({
                "field": field,
                "label": label,
                "before": b_disp,
                "after": a_disp,
            })
    return diffs


def _build_causal_reason(change_type, before_rec, after_rec, delta_num, delta_den, target_disease, diffs):
    disease_after = (after_rec or {}).get("type") or "未知病种"
    disease_before = (before_rec or {}).get("type") or "未知病种"
    target_label = target_disease or "目标病种"

    if change_type == "insert":
        if delta_num > 0 and delta_den > 0:
            return f"新增【{disease_after}】病例且符合当前筛选条件，同时计入分母(+1)与【{target_label}】分子(+1)"
        if delta_den > 0 and delta_num == 0:
            return f"新增【{disease_after}】病例并符合当前筛选，计入总分母(+1)，因非【{target_label}】而稀释其占比"
        return f"新增【{disease_after}】病例，但未命中当前筛选条件，对本次统计无影响"

    if change_type == "delete":
        if delta_num < 0 and delta_den < 0:
            return f"移除原【{disease_before}】病例，从分母(-1)及【{target_label}】分子(-1)退出"
        if delta_den < 0 and delta_num == 0:
            return f"移除原【{disease_before}】病例，从总分母(-1)退出"
        return f"移除原【{disease_before}】病例，原记录未在当前筛选范围内"

    changed_desc = "、".join(f"{d['label']}({d['before']}→{d['after']})" for d in diffs[:3])
    if delta_num > 0 and delta_den > 0:
        return f"病例字段修订（{changed_desc}），新状态满足筛选与目标病种条件，进入分母(+1)与分子(+1)"
    if delta_num < 0 and delta_den < 0:
        return f"病例字段修订（{changed_desc}），修订后不再满足当前筛选条件，退出分母(-1)与分子(-1)"
    if delta_den > 0 and delta_num == 0:
        return f"病例字段修订（{changed_desc}），进入分母(+1)，对【{target_label}】分子无变化"
    if delta_den < 0 and delta_num == 0:
        return f"病例字段修订（{changed_desc}），退出分母(-1)，对【{target_label}】分子无变化"
    if delta_num > 0 and delta_den == 0:
        return f"病种由【{disease_before}】修订为【{disease_after}】，分母不变，分子(+1)"
    if delta_num < 0 and delta_den == 0:
        return f"病种由【{disease_before}】修订为【{disease_after}】，分母不变，分子(-1)"
    return f"病例修订（{changed_desc}），未改变分子/分母归属"


def _operation_display(version_meta, op_row_map):
    op_id = version_meta.get("operationId")
    if op_id is not None and op_id in op_row_map:
        op = op_row_map[op_id]
        op_key = f"op:{op_id}"
        op_type = op["op_type"]
        trigger = op["trigger_mode"]
        source_code = op["source_code"] or ""
        target_dis = op["target_disease"]
        if op_type == "crawl":
            op_name = f"{source_code or target_dis or '未知病种'}采集批次 #{op['crawl_run_id'] or op_id}"
        elif op_type == "import":
            op_name = f"文件导入 · {source_code or '批量上传'}"
        elif op_type == "rollback":
            op_name = f"版本回滚 · {source_code or ('目标 V' + str(op['rollback_target_version_id'] or '?'))}"
        else:
            op_name = source_code or OP_TYPE_LABELS.get(op_type, "数据变更")
        return {
            "operationKey": op_key,
            "operationId": op_id,
            "operationName": op_name,
            "opType": op_type,
            "opTypeLabel": OP_TYPE_LABELS.get(op_type, op_type),
            "triggerMode": trigger,
            "triggerLabel": TRIGGER_LABELS.get(trigger, trigger),
            "sourceCode": source_code,
            "targetDisease": target_dis,
            "crawlRunId": op["crawl_run_id"],
            "importBatchId": op["import_batch_id"],
            "rollbackTargetVersionId": op["rollback_target_version_id"],
            "opCheckedCount": op["checked_count"],
            "opUnchangedCount": op["unchanged_count"],
        }

    return {
        "operationKey": "unrecorded",
        "operationId": None,
        "operationName": "历史来源未记录",
        "opType": "unrecorded",
        "opTypeLabel": OP_TYPE_LABELS["unrecorded"],
        "triggerMode": "unrecorded",
        "triggerLabel": TRIGGER_LABELS["unrecorded"],
        "sourceCode": version_meta.get("sourceCode") or "",
        "targetDisease": None,
        "crawlRunId": None,
        "importBatchId": None,
        "rollbackTargetVersionId": None,
        "opCheckedCount": version_meta.get("checkedCount", 0),
        "opUnchangedCount": version_meta.get("unchangedCount", 0),
    }


def _load_operations_map(cursor, op_ids):
    clean_ids = sorted({int(x) for x in op_ids if x is not None})
    if not clean_ids:
        return {}
    placeholders = ",".join(["%s"] * len(clean_ids))
    cursor.execute(
        f"""
        SELECT id, op_type, trigger_mode, source_code, target_disease,
               crawl_run_id, import_batch_id, rollback_target_version_id,
               checked_count, unchanged_count, inserted_count, updated_count, removed_count,
               operator, created_at
        FROM change_operations
        WHERE id IN ({placeholders})
        """,
        clean_ids,
    )
    res = {}
    for row in cursor.fetchall():
        res[int(row[0])] = {
            "id": int(row[0]),
            "op_type": row[1],
            "trigger_mode": row[2],
            "source_code": row[3],
            "target_disease": row[4],
            "crawl_run_id": row[5],
            "import_batch_id": row[6],
            "rollback_target_version_id": row[7],
            "checked_count": int(row[8] or 0),
            "unchanged_count": int(row[9] or 0),
            "inserted_count": int(row[10] or 0),
            "updated_count": int(row[11] or 0),
            "removed_count": int(row[12] or 0),
            "operator": row[13] or "系统",
            "created_at": _fmt_dt(row[14]),
        }
    return res


def list_tracking_versions(target_disease=None, filters=None):
    """查询版本演化序列，计算每个已提交版本在当前筛选口径下的分子、分母、占比与相邻差值。"""
    filters = filters or {}
    with get_db_connection() as conn, conn.cursor() as cur:
        versions = _load_versions(cur)
        diseases_set = set()
        cur.execute("SELECT DISTINCT type FROM cases WHERE is_mock = 0 AND type IS NOT NULL AND type <> ''")
        for (d,) in cur.fetchall():
            diseases_set.add(d)

        if not versions:
            return {
                "versions": [],
                "diseases": sorted(diseases_set),
                "latestVersionId": None,
                "defaultFromId": None,
                "defaultToId": None,
            }

        enriched = []
        prev_num, prev_den, prev_share = None, None, None
        for v in versions:
            snap_map = _load_snapshot_map(cur, v["id"], v["snapshotSchemaVer"])
            for rec in snap_map.values():
                if rec.get("type"):
                    diseases_set.add(rec["type"])
            num, den, share = _count_snapshot_metrics(snap_map, filters, target_disease)
            delta_num = (num - prev_num) if prev_num is not None else None
            delta_den = (den - prev_den) if prev_den is not None else None
            if prev_share is not None and share is not None:
                delta_share = round(share - prev_share, 2)
            else:
                delta_share = None
            enriched.append({
                "id": v["id"],
                "versionLabel": v["versionLabel"],
                "createdAt": v["createdAt"],
                "description": v["description"],
                "opType": v["opType"],
                "opTypeLabel": OP_TYPE_LABELS.get(v["opType"], v["opType"]),
                "triggerMode": v["triggerMode"],
                "triggerLabel": TRIGGER_LABELS.get(v["triggerMode"], v["triggerMode"]),
                "sourceName": v["sourceCode"] or v["operator"],
                "targetDisease": v["targetDisease"],
                "pageNo": v["pageNo"],
                "numerator": num,
                "denominator": den,
                "share": round(share, 2) if share is not None else None,
                "shareCalculable": share is not None,
                "deltaNumerator": delta_num,
                "deltaDenominator": delta_den,
                "deltaSharePp": delta_share,
            })
            prev_num, prev_den, prev_share = num, den, share

        latest_id = enriched[-1]["id"]
        default_from = enriched[-2]["id"] if len(enriched) >= 2 else enriched[-1]["id"]
        return {
            "versions": enriched,
            "diseases": sorted(diseases_set),
            "latestVersionId": latest_id,
            "defaultFromId": default_from,
            "defaultToId": latest_id,
        }


def _compute_interval_ledger(cursor, versions, from_id, to_id, filters, target_disease):
    """在 [from_id, to_id] 区间内执行精确快照对齐 + 按提交顺序回放 + 批次/病例明细构建。"""
    ver_by_id = {v["id"]: v for v in versions}
    from_ver = ver_by_id[from_id]
    to_ver = ver_by_id[to_id]

    from_snap = _load_snapshot_map(cursor, from_id, from_ver["snapshotSchemaVer"])
    to_snap = _load_snapshot_map(cursor, to_id, to_ver["snapshotSchemaVer"])

    num_before, den_before, share_before = _count_snapshot_metrics(from_snap, filters, target_disease)
    num_after, den_after, share_after = _count_snapshot_metrics(to_snap, filters, target_disease)

    interval_versions = [v for v in versions if from_id < v["id"] <= to_id]
    op_map = _load_operations_map(cursor, [v.get("operationId") for v in interval_versions])

    events_by_ver, reconstructed_labels = _load_commit_events(
        cursor, interval_versions, from_ver, filters
    )

    warnings = []
    date_filter_active = bool((filters.get("dateStart") or "").strip() or (filters.get("dateEnd") or "").strip())
    legacy_endpoints = [
        v["versionLabel"]
        for v in (from_ver, to_ver, *interval_versions)
        if int(v.get("snapshotSchemaVer") or 1) < 2
    ]
    if legacy_endpoints and date_filter_active:
        warnings.append(
            f"版本 {', '.join(sorted(set(legacy_endpoints)))} 使用旧版快照（缺少完整日期字段），日期范围筛选结果可能不完整。"
        )
    if reconstructed_labels:
        warnings.append(
            f"版本 {', '.join(reconstructed_labels)} 缺少写入时变更明细，已由相邻快照自动比对还原。"
        )

    batches = {}
    commit_events_flat = []

    curr_num = num_before
    curr_den = den_before

    for v in interval_versions:
        vid = v["id"]
        op_info = _operation_display(v, op_map)
        op_key = op_info["operationKey"]
        batch = batches.setdefault(op_key, {
            **op_info,
            "versionLabels": [],
            "versionIds": [],
            "firstCommittedAt": v["createdAt"],
            "lastCommittedAt": v["createdAt"],
            "lastCommitId": vid,
            "checkedCount": 0,
            "unchangedCount": 0,
            "insertedCount": 0,
            "updatedCount": 0,
            "removedCount": 0,
            "numInflow": 0,
            "numOutflow": 0,
            "numNet": 0,
            "denInflow": 0,
            "denOutflow": 0,
            "denNet": 0,
            "shareImpactRaw": 0.0,
            "shareCalculable": True,
            "commits": [],
        })

        batch["versionLabels"].append(v["versionLabel"])
        batch["versionIds"].append(vid)
        batch["lastCommittedAt"] = v["createdAt"]
        batch["lastCommitId"] = vid
        batch["checkedCount"] += v["checkedCount"]
        batch["unchangedCount"] += v["unchangedCount"]
        batch["insertedCount"] += v["insertedCount"]
        batch["updatedCount"] += v["updatedCount"]
        batch["removedCount"] += v["removedCount"]

        step_num_in, step_num_out = 0, 0
        step_den_in, step_den_out = 0, 0

        for ev in events_by_ver.get(vid, []):
            b_rec = ev.get("before") if ev.get("existed_before") else None
            a_rec = ev.get("after") if ev.get("existed_after") else None

            b_den = 1 if match_denominator(b_rec, filters) else 0
            a_den = 1 if match_denominator(a_rec, filters) else 0
            b_num = 1 if match_numerator(b_rec, filters, target_disease) else 0
            a_num = 1 if match_numerator(a_rec, filters, target_disease) else 0

            d_den = a_den - b_den
            d_num = a_num - b_num

            if d_num > 0:
                step_num_in += d_num
            elif d_num < 0:
                step_num_out += (-d_num)
            if d_den > 0:
                step_den_in += d_den
            elif d_den < 0:
                step_den_out += (-d_den)

            if d_num != 0 or d_den != 0:
                diffs = _build_field_diffs(b_rec, a_rec)
                commit_events_flat.append({
                    "case_uid": ev["case_uid"],
                    "traceCode": make_trace_code(ev["case_uid"]),
                    "versionId": vid,
                    "versionLabel": v["versionLabel"],
                    "committedAt": v["createdAt"],
                    "operationKey": op_key,
                    "operationName": op_info["operationName"],
                    "opType": op_info["opType"],
                    "opTypeLabel": op_info["opTypeLabel"],
                    "triggerMode": op_info["triggerMode"],
                    "triggerLabel": op_info["triggerLabel"],
                    "changeType": ev["change_type"],
                    "changeTypeLabel": CHANGE_TYPE_LABELS.get(ev["change_type"], ev["change_type"]),
                    "beforeRec": b_rec,
                    "afterRec": a_rec,
                    "deltaNum": d_num,
                    "deltaDen": d_den,
                    "fieldDiffs": diffs,
                    "reason": _build_causal_reason(
                        ev["change_type"], b_rec, a_rec, d_num, d_den, target_disease, diffs
                    ),
                })

        step_num_net = step_num_in - step_num_out
        step_den_net = step_den_in - step_den_out
        next_num = curr_num + step_num_net
        next_den = curr_den + step_den_net

        prev_share = (100.0 * curr_num / curr_den) if curr_den > 0 else None
        next_share = (100.0 * next_num / next_den) if next_den > 0 else None
        if prev_share is not None and next_share is not None:
            step_impact = next_share - prev_share
            step_calc = True
            batch["shareImpactRaw"] += step_impact
        else:
            step_impact = None
            step_calc = False
            batch["shareCalculable"] = False

        batch["numInflow"] += step_num_in
        batch["numOutflow"] += step_num_out
        batch["numNet"] += step_num_net
        batch["denInflow"] += step_den_in
        batch["denOutflow"] += step_den_out
        batch["denNet"] += step_den_net

        batch["commits"].append({
            "versionId": vid,
            "versionLabel": v["versionLabel"],
            "pageNo": v["pageNo"],
            "committedAt": v["createdAt"],
            "description": v["description"],
            "checkedCount": v["checkedCount"],
            "unchangedCount": v["unchangedCount"],
            "insertedCount": v["insertedCount"],
            "updatedCount": v["updatedCount"],
            "removedCount": v["removedCount"],
            "numBefore": curr_num,
            "numAfter": next_num,
            "numInflow": step_num_in,
            "numOutflow": step_num_out,
            "numNet": step_num_net,
            "denBefore": curr_den,
            "denAfter": next_den,
            "denInflow": step_den_in,
            "denOutflow": step_den_out,
            "denNet": step_den_net,
            "shareBefore": round(prev_share, 2) if prev_share is not None else None,
            "shareAfter": round(next_share, 2) if next_share is not None else None,
            "shareImpactPp": round(step_impact, 2) if step_impact is not None else None,
            "shareCalculable": step_calc,
        })

        curr_num = next_num
        curr_den = next_den

    # 校验区间终点闭合性：若存在历史未归因差额，显式补列并提示
    gap_num = num_after - curr_num
    gap_den = den_after - curr_den
    if gap_num != 0 or gap_den != 0:
        prev_share = (100.0 * curr_num / curr_den) if curr_den > 0 else None
        gap_impact = (share_after - prev_share) if (share_after is not None and prev_share is not None) else None
        gap_calc = gap_impact is not None
        unrec = batches.setdefault("unrecorded", {
            "operationKey": "unrecorded",
            "operationId": None,
            "operationName": "历史来源未记录",
            "opType": "unrecorded",
            "opTypeLabel": OP_TYPE_LABELS["unrecorded"],
            "triggerMode": "unrecorded",
            "triggerLabel": TRIGGER_LABELS["unrecorded"],
            "sourceCode": "",
            "targetDisease": None,
            "crawlRunId": None,
            "importBatchId": None,
            "rollbackTargetVersionId": None,
            "opCheckedCount": 0,
            "opUnchangedCount": 0,
            "versionLabels": [],
            "versionIds": [],
            "firstCommittedAt": to_ver["createdAt"],
            "lastCommittedAt": to_ver["createdAt"],
            "lastCommitId": to_id,
            "checkedCount": 0,
            "unchangedCount": 0,
            "insertedCount": 0,
            "updatedCount": 0,
            "removedCount": 0,
            "numInflow": 0,
            "numOutflow": 0,
            "numNet": 0,
            "denInflow": 0,
            "denOutflow": 0,
            "denNet": 0,
            "shareImpactRaw": 0.0,
            "shareCalculable": True,
            "commits": [],
        })
        unrec["numNet"] += gap_num
        unrec["denNet"] += gap_den
        if gap_num > 0:
            unrec["numInflow"] += gap_num
        elif gap_num < 0:
            unrec["numOutflow"] += (-gap_num)
        if gap_den > 0:
            unrec["denInflow"] += gap_den
        elif gap_den < 0:
            unrec["denOutflow"] += (-gap_den)
        if gap_calc:
            unrec["shareImpactRaw"] += gap_impact
        else:
            unrec["shareCalculable"] = False
        warnings.append("部分历史版本缺少完整变更记录，差额已单列为「历史来源未记录」。")

    # 整理 batch 输出字段
    batch_list = []
    for b in batches.values():
        # 对于跨多页或全周期的采集操作，优先使用操作级检查数（若操作覆盖区间内全部提交）
        eff_checked = max(b["checkedCount"], b["opCheckedCount"])
        eff_unchanged = max(b["unchangedCount"], b["opUnchangedCount"])
        is_dilution = (
            b["opType"] == "crawl"
            and bool(b["targetDisease"])
            and bool(target_disease)
            and b["targetDisease"] != target_disease
            and b["denNet"] != 0
            and b["numNet"] == 0
        )
        b["effectiveCheckedCount"] = eff_checked
        b["effectiveUnchangedCount"] = eff_unchanged
        b["isCrossDiseaseDilution"] = is_dilution
        b["shareImpactPp"] = round(b["shareImpactRaw"], 2) if b["shareCalculable"] else None
        batch_list.append(b)

    return {
        "fromVer": from_ver,
        "toVer": to_ver,
        "numBefore": num_before,
        "numAfter": num_after,
        "denBefore": den_before,
        "denAfter": den_after,
        "shareBefore": share_before,
        "shareAfter": share_after,
        "batches": batch_list,
        "events": commit_events_flat,
        "warnings": warnings,
    }


def _build_narrative(target_disease, ledger):
    from_ver = ledger["fromVer"]
    to_ver = ledger["toVer"]
    nb, na = ledger["numBefore"], ledger["numAfter"]
    db, da = ledger["denBefore"], ledger["denAfter"]
    sb, sa = ledger["shareBefore"], ledger["shareAfter"]
    num_net = na - nb
    den_net = da - db
    batches = ledger["batches"]

    disease_label = target_disease or "所选病例"
    if from_ver["id"] == to_ver["id"]:
        return f"当前选中单一基线版本 {from_ver['versionLabel']}（{from_ver['createdAt']}），{disease_label}共有 {na} 条，总分母 {da} 条。"

    if sb is not None and sa is not None:
        pp = sa - sb
        sign = "+" if pp > 0 else ("-" if pp < 0 else "")
        share_text = f"构成比由 {sb:.2f}% 变为 {sa:.2f}%（{sign}{abs(pp):.2f} 个百分点）"
    else:
        share_text = "其中一端分母为 0，构成比及百分点差暂不可计算"

    num_word = f"从 {nb} 条变为 {na} 条（净变化 {num_net:+d} 条）" if num_net != 0 else f"保持 {na} 条不变"
    den_word = f"从 {db} 条变为 {da} 条（净变化 {den_net:+d} 条）" if den_net != 0 else f"保持 {da} 条不变"

    parts = [
        f"自 {from_ver['versionLabel']} 至 {to_ver['versionLabel']}，【{disease_label}】病例数{num_word}，筛选分母{den_word}，{share_text}。"
    ]

    if batches:
        sorted_b = sorted(batches, key=lambda x: abs(x["shareImpactRaw"]), reverse=True)
        top_descs = []
        for b in sorted_b[:2]:
            if b["isCrossDiseaseDilution"]:
                top_descs.append(
                    f"「{b['operationName']}」定向采集其他病种使分母 {b['denNet']:+d} 条（占比稀释 {b['shareImpactPp']:+.2f} pp）"
                )
            else:
                pp_str = f"{b['shareImpactPp']:+.2f} pp" if b["shareImpactPp"] is not None else "不可计算"
                top_descs.append(
                    f"「{b['operationName']}」（分子 {b['numNet']:+d}、分母 {b['denNet']:+d}、影响 {pp_str}）"
                )
        parts.append("主要变动来自 " + "；".join(top_descs) + "。")

    return "".join(parts)


def compare_tracking_versions(target_disease=None, from_version=None, to_version=None, filters=None, sort_by="impact_abs"):
    """返回版本对照 KPI、顺序列瀑布桥、批次贡献表与文字叙事。"""
    filters = filters or {}
    with get_db_connection() as conn, conn.cursor() as cur:
        versions = _load_versions(cur)
        if not versions:
            return {
                "empty": True,
                "context": {
                    "targetDisease": target_disease,
                    "filterText": describe_filters(filters),
                    "latestVersionId": None,
                },
                "narrative": "当前数据库尚无版本快照记录。",
                "summary": None,
                "waterfall": [],
                "batches": [],
                "warnings": [],
            }

        ver_ids = [v["id"] for v in versions]
        to_id = int(to_version) if to_version and int(to_version) in ver_ids else ver_ids[-1]
        if from_version and int(from_version) in ver_ids:
            from_id = int(from_version)
        else:
            earlier = [vid for vid in ver_ids if vid < to_id]
            from_id = earlier[-1] if earlier else ver_ids[0]
        if from_id > to_id:
            from_id, to_id = to_id, from_id

        ledger = _compute_interval_ledger(cur, versions, from_id, to_id, filters, target_disease)

    nb, na = ledger["numBefore"], ledger["numAfter"]
    db, da = ledger["denBefore"], ledger["denAfter"]
    sb, sa = ledger["shareBefore"], ledger["shareAfter"]

    total_num_in = sum(b["numInflow"] for b in ledger["batches"])
    total_num_out = sum(b["numOutflow"] for b in ledger["batches"])
    total_den_in = sum(b["denInflow"] for b in ledger["batches"])
    total_den_out = sum(b["denOutflow"] for b in ledger["batches"])

    share_diff = round(sa - sb, 2) if (sb is not None and sa is not None) else None

    # 排序批次贡献
    batches = list(ledger["batches"])
    if sort_by == "numerator":
        batches.sort(key=lambda b: (abs(b["numNet"]), abs(b["denNet"])), reverse=True)
    elif sort_by == "denominator":
        batches.sort(key=lambda b: (abs(b["denNet"]), abs(b["numNet"])), reverse=True)
    elif sort_by == "time":
        batches.sort(key=lambda b: b["lastCommitId"])
    else:
        batches.sort(key=lambda b: (abs(b["shareImpactRaw"]), abs(b["denNet"])), reverse=True)

    # 构造瀑布图序列（按提交时间正序展示起点 → 各批次影响 → 终点）
    chronological = sorted(ledger["batches"], key=lambda b: b["lastCommitId"])
    waterfall = []
    if sb is not None and sa is not None:
        running = sb
        waterfall.append({
            "label": f"起点 {ledger['fromVer']['versionLabel']}",
            "kind": "baseline",
            "operationKey": None,
            "start": 0.0,
            "end": round(sb, 2),
            "value": round(sb, 2),
            "deltaPp": None,
        })
        for b in chronological:
            if not b["shareCalculable"]:
                continue
            delta = b["shareImpactRaw"]
            nxt = running + delta
            waterfall.append({
                "label": b["operationName"],
                "kind": "positive" if delta >= 0 else "negative",
                "operationKey": b["operationKey"],
                "start": round(min(running, nxt), 4),
                "end": round(max(running, nxt), 4),
                "value": round(abs(delta), 2),
                "deltaPp": round(delta, 2),
                "numNet": b["numNet"],
                "denNet": b["denNet"],
            })
            running = nxt
        waterfall.append({
            "label": f"终点 {ledger['toVer']['versionLabel']}",
            "kind": "total",
            "operationKey": None,
            "start": 0.0,
            "end": round(sa, 2),
            "value": round(sa, 2),
            "deltaPp": share_diff,
        })

    # 定向采集偏倚提示
    directional_crawls = [
        b["targetDisease"]
        for b in chronological
        if b["opType"] == "crawl" and b["targetDisease"]
    ]
    bias_note = "样本来自系统收录的在线问诊记录，非全人群随机抽样。"
    if directional_crawls:
        unique_targets = "、".join(dict.fromkeys(directional_crawls))
        bias_note += f" 区间内包含针对【{unique_targets}】的定向采集，可能直接抬高或稀释目标病种的库内构成比。"

    clean_batches = []
    for b in batches:
        item = {k: v for k, v in b.items() if k != "shareImpactRaw"}
        item['shareImpactExact'] = b['shareImpactRaw'] if b['shareCalculable'] else None
        clean_batches.append(item)

    return {
        "empty": False,
        "context": {
            "targetDisease": target_disease,
            "filters": filters,
            "filterText": describe_filters(filters),
            "fromVersion": {
                "id": ledger["fromVer"]["id"],
                "versionLabel": ledger["fromVer"]["versionLabel"],
                "createdAt": ledger["fromVer"]["createdAt"],
                "description": ledger["fromVer"]["description"],
            },
            "toVersion": {
                "id": ledger["toVer"]["id"],
                "versionLabel": ledger["toVer"]["versionLabel"],
                "createdAt": ledger["toVer"]["createdAt"],
                "description": ledger["toVer"]["description"],
            },
            "latestVersionId": versions[-1]["id"],
            "latestVersionLabel": versions[-1]["versionLabel"],
            "biasNote": bias_note,
        },
        "narrative": _build_narrative(target_disease, ledger),
        "summary": {
            "numerator": {
                "before": nb,
                "after": na,
                "net": na - nb,
                "inflow": total_num_in,
                "outflow": total_num_out,
                "closureOk": (nb + (na - nb)) == na,
            },
            "denominator": {
                "before": db,
                "after": da,
                "net": da - db,
                "inflow": total_den_in,
                "outflow": total_den_out,
                "closureOk": (db + (da - db)) == da,
            },
            "share": {
                "before": round(sb, 2) if sb is not None else None,
                "after": round(sa, 2) if sa is not None else None,
                "diffPp": share_diff,
                "calculable": sb is not None and sa is not None,
                "zeroDenNote": "无可计算样本" if (db == 0 or da == 0) else "",
            },
        },
        "waterfall": waterfall,
        "batches": clean_batches,
        "warnings": ledger["warnings"],
    }


def query_tracking_cases(
    target_disease=None,
    from_version=None,
    to_version=None,
    filters=None,
    scope="all",
    direction="all",
    view_mode="merged",
    operation_key=None,
    commit_version_id=None,
    page=1,
    page_size=20,
):
    """查询区间内受影响的脱敏病例明细，支持按病例合并(首尾状态)或逐次提交展开。"""
    filters = filters or {}
    page = max(1, int(page or 1))
    page_size = min(100, max(1, int(page_size or 20)))

    with get_db_connection() as conn, conn.cursor() as cur:
        versions = _load_versions(cur)
        if not versions:
            return {
                "total": 0,
                "page": page,
                "pageSize": page_size,
                "scopeCounts": {"all": 0, "numerator": 0, "denominator": 0, "other_disease": 0},
                "rows": [],
            }

        ver_ids = [v["id"] for v in versions]
        to_id = int(to_version) if to_version and int(to_version) in ver_ids else ver_ids[-1]
        if from_version and int(from_version) in ver_ids:
            from_id = int(from_version)
        else:
            earlier = [vid for vid in ver_ids if vid < to_id]
            from_id = earlier[-1] if earlier else ver_ids[0]
        if from_id > to_id:
            from_id, to_id = to_id, from_id

        ledger = _compute_interval_ledger(cur, versions, from_id, to_id, filters, target_disease)

    events = ledger["events"]
    if operation_key:
        events = [e for e in events if e["operationKey"] == operation_key]
    if commit_version_id:
        cvid = int(commit_version_id)
        events = [e for e in events if e["versionId"] == cvid]

    if view_mode == "commits":
        rows_all = []
        for ev in events:
            b = ev["beforeRec"] or {}
            a = ev["afterRec"] or {}
            rows_all.append({
                "traceCode": ev["traceCode"],
                "versionId": ev["versionId"],
                "versionLabel": ev["versionLabel"],
                "committedAt": ev["committedAt"],
                "commitCount": 1,
                "operationKey": ev["operationKey"],
                "operationName": ev["operationName"],
                "triggerMode": ev["triggerMode"],
                "triggerLabel": ev["triggerLabel"],
                "changeType": ev["changeType"],
                "changeTypeLabel": ev["changeTypeLabel"],
                "deltaNum": ev["deltaNum"],
                "deltaDen": ev["deltaDen"],
                "diseaseBefore": b.get("type") or "—",
                "diseaseAfter": a.get("type") or "—",
                "genderBefore": b.get("gender") or "—",
                "genderAfter": a.get("gender") or "—",
                "ageBefore": b.get("age") or "—",
                "ageAfter": a.get("age") or "—",
                "departmentBefore": b.get("department") or "—",
                "departmentAfter": a.get("department") or "—",
                "hospitalBefore": b.get("docHospital") or "—",
                "hospitalAfter": a.get("docHospital") or "—",
                "timeBefore": b.get("time") or "—",
                "timeAfter": a.get("time") or "—",
                "fieldDiffs": ev["fieldDiffs"],
                "reason": ev["reason"],
            })
    else:
        grouped = {}
        order_keys = []
        for ev in events:
            uid = ev["case_uid"]
            if uid not in grouped:
                grouped[uid] = []
                order_keys.append(uid)
            grouped[uid].append(ev)

        rows_all = []
        for uid in order_keys:
            evs = grouped[uid]
            first, last = evs[0], evs[-1]
            b_rec = first["beforeRec"]
            a_rec = last["afterRec"]
            b_den = 1 if match_denominator(b_rec, filters) else 0
            a_den = 1 if match_denominator(a_rec, filters) else 0
            b_num = 1 if match_numerator(b_rec, filters, target_disease) else 0
            a_num = 1 if match_numerator(a_rec, filters, target_disease) else 0
            net_den = a_den - b_den
            net_num = a_num - b_num
            if net_den == 0 and net_num == 0:
                continue

            if len(evs) == 1:
                ctype = first["changeType"]
                v_label = first["versionLabel"]
            else:
                if b_rec is None and a_rec is not None:
                    ctype = "insert"
                elif b_rec is not None and a_rec is None:
                    ctype = "delete"
                else:
                    ctype = "mixed"
                v_label = f"{first['versionLabel']}→{last['versionLabel']}"

            diffs = _build_field_diffs(b_rec, a_rec)
            op_names = list(dict.fromkeys(e["operationName"] for e in evs))
            b = b_rec or {}
            a = a_rec or {}
            rows_all.append({
                "traceCode": first["traceCode"],
                "versionId": last["versionId"],
                "versionLabel": v_label,
                "committedAt": last["committedAt"],
                "commitCount": len(evs),
                "operationKey": last["operationKey"],
                "operationName": "；".join(op_names),
                "triggerMode": last["triggerMode"],
                "triggerLabel": last["triggerLabel"] if len(op_names) == 1 else "多批次累计",
                "changeType": ctype,
                "changeTypeLabel": CHANGE_TYPE_LABELS.get(ctype, ctype),
                "deltaNum": net_num,
                "deltaDen": net_den,
                "diseaseBefore": b.get("type") or "—",
                "diseaseAfter": a.get("type") or "—",
                "genderBefore": b.get("gender") or "—",
                "genderAfter": a.get("gender") or "—",
                "ageBefore": b.get("age") or "—",
                "ageAfter": a.get("age") or "—",
                "departmentBefore": b.get("department") or "—",
                "departmentAfter": a.get("department") or "—",
                "hospitalBefore": b.get("docHospital") or "—",
                "hospitalAfter": a.get("docHospital") or "—",
                "timeBefore": b.get("time") or "—",
                "timeAfter": a.get("time") or "—",
                "fieldDiffs": diffs,
                "reason": _build_causal_reason(
                    ctype if ctype != "mixed" else "update",
                    b_rec,
                    a_rec,
                    net_num,
                    net_den,
                    target_disease,
                    diffs,
                ),
            })

    # 在完整结果集上计算各维度计数（分页仅影响展示）
    scope_counts = {
        "all": len(rows_all),
        "numerator": sum(1 for r in rows_all if r["deltaNum"] != 0),
        "denominator": sum(1 for r in rows_all if r["deltaDen"] != 0),
        "other_disease": sum(1 for r in rows_all if r["deltaDen"] != 0 and r["deltaNum"] == 0),
    }

    if scope == "numerator":
        filtered_rows = [r for r in rows_all if r["deltaNum"] != 0]
    elif scope == "denominator":
        filtered_rows = [r for r in rows_all if r["deltaDen"] != 0]
    elif scope == "other_disease":
        filtered_rows = [r for r in rows_all if r["deltaDen"] != 0 and r["deltaNum"] == 0]
    else:
        filtered_rows = rows_all

    if direction == "inflow":
        if scope == "numerator":
            filtered_rows = [r for r in filtered_rows if r["deltaNum"] > 0]
        else:
            filtered_rows = [r for r in filtered_rows if r["deltaNum"] > 0 or r["deltaDen"] > 0]
    elif direction == "outflow":
        if scope == "numerator":
            filtered_rows = [r for r in filtered_rows if r["deltaNum"] < 0]
        else:
            filtered_rows = [r for r in filtered_rows if r["deltaNum"] < 0 or r["deltaDen"] < 0]

    total = len(filtered_rows)
    start = (page - 1) * page_size
    paged_rows = filtered_rows[start : start + page_size]

    return {
        "total": total,
        "page": page,
        "pageSize": page_size,
        "scopeCounts": scope_counts,
        "rows": paged_rows,
    }


def build_dashboard_tracking_summary(filters=None):
    """为大屏概览生成同一数据库状态下的当前版本与较上一版本病种变化摘要。"""
    filters = filters or {}
    empty = {
        "hasComparison": False,
        "currentVersion": None,
        "previousVersion": None,
        "totalDelta": None,
        "diseaseDeltas": {},
    }
    try:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute("SHOW TABLES LIKE 'data_versions'")
            if not cur.fetchone():
                return empty
            versions = _load_versions(cur)
            if not versions:
                return empty
            latest = versions[-1]
            curr_snap = _load_snapshot_map(cur, latest["id"], latest["snapshotSchemaVer"])
            curr_cases = [r for r in curr_snap.values() if match_denominator(r, filters)]
            curr_total = len(curr_cases)
            curr_counts = {}
            for r in curr_cases:
                t = r.get("type") or "未填写"
                curr_counts[t] = curr_counts.get(t, 0) + 1

            curr_meta = {
                "id": latest["id"],
                "versionLabel": latest["versionLabel"],
                "createdAt": latest["createdAt"],
                "description": latest["description"],
                "opTypeLabel": OP_TYPE_LABELS.get(latest["opType"], latest["opType"]),
            }

            if len(versions) < 2:
                return {
                    "hasComparison": False,
                    "currentVersion": curr_meta,
                    "previousVersion": None,
                    "totalDelta": 0,
                    "diseaseDeltas": {
                        k: {
                            "count": v,
                            "share": round(100.0 * v / curr_total, 2) if curr_total else 0.0,
                            "countDelta": 0,
                            "shareDeltaPp": 0.0,
                        }
                        for k, v in curr_counts.items()
                    },
                }

            prev = versions[-2]
            prev_snap = _load_snapshot_map(cur, prev["id"], prev["snapshotSchemaVer"])
            prev_cases = [r for r in prev_snap.values() if match_denominator(r, filters)]
            prev_total = len(prev_cases)
            prev_counts = {}
            for r in prev_cases:
                t = r.get("type") or "未填写"
                prev_counts[t] = prev_counts.get(t, 0) + 1

            disease_deltas = {}
            for dis in set(curr_counts) | set(prev_counts):
                c_cnt = curr_counts.get(dis, 0)
                p_cnt = prev_counts.get(dis, 0)
                c_share = (100.0 * c_cnt / curr_total) if curr_total > 0 else None
                p_share = (100.0 * p_cnt / prev_total) if prev_total > 0 else None
                disease_deltas[dis] = {
                    "count": c_cnt,
                    "share": round(c_share, 2) if c_share is not None else None,
                    "countDelta": c_cnt - p_cnt,
                    "shareDeltaPp": round(c_share - p_share, 2) if (c_share is not None and p_share is not None) else None,
                }

            return {
                "hasComparison": True,
                "currentVersion": curr_meta,
                "previousVersion": {
                    "id": prev["id"],
                    "versionLabel": prev["versionLabel"],
                    "createdAt": prev["createdAt"],
                },
                "totalDelta": curr_total - prev_total,
                "diseaseDeltas": disease_deltas,
            }
    except Exception:
        return empty
