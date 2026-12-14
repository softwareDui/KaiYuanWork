"""Validated v2 ingestion. A committed batch is an immutable version."""

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone

from .policy import CollectionPolicy, validate_interval
from .projection import prepare, project
from .source import DATASET, files, verify
from medical_app.common.db import connect

SOURCE = "tcm_struct_general_v2"
SEED = "collection_seed.jsonl"
POOL = "collection_pool.jsonl"
BATCH_SIZE = 1000
BATCH_MIN = 320
BATCH_MAX = 880
DEFAULT_INTERVAL = timedelta(minutes=5)
INTERVAL = DEFAULT_INTERVAL
_RNG = random.SystemRandom()


# 从上次提交的字节位置续读，返回本批记录和下一条记录的起点。
def read_batch(filename, offset, count):
    records = []
    # 按二进制定位，避免中文字符长度和换行转换影响文件偏移。
    with (DATASET / filename).open("rb") as stream:
        stream.seek(offset)
        for _ in range(count):
            line = stream.readline()
            # 提前读到文件末尾说明清单与文件不符，整批放弃以保留原进度。
            if not line:
                raise ValueError(f"{filename} 的记录数少于 manifest 声明")
            raw = json.loads(line)
            # 投影供统计查询，原始字段留给医案详情，两者共用同一编号。
            records.append((project(raw), raw))
        return records, stream.tell()


def now():
    return datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None, microsecond=0)


def current_version():
    """提交后版本才对独立连接可见。空库用 0 表示尚无版本。"""
    with connect() as c, c.cursor() as q:
        q.execute("SELECT COALESCE(MAX(id),0) AS v FROM tcm_batches")
        return q.fetchone()["v"]


def latest(q):
    q.execute("SELECT * FROM tcm_batches ORDER BY id DESC LIMIT 1")
    return q.fetchone()


def batch_info(row):
    return {
        "versionId": row["id"],
        "inserted": row["added"],
        "total": row["total"],
        "completedAt": row["completed_at"].isoformat(),
    }


def _settings(q):
    q.execute("SELECT interval_minutes, batch_min, batch_max FROM tcm_settings WHERE id=1")
    row = q.fetchone()
    if row:
        return row
    return {
        "interval_minutes": int(DEFAULT_INTERVAL.total_seconds() // 60),
        "batch_min": BATCH_MIN,
        "batch_max": BATCH_MAX,
    }


def _effective_interval(settings):
    if INTERVAL != DEFAULT_INTERVAL:
        return INTERVAL
    return timedelta(minutes=settings["interval_minutes"])


def update_settings(*, enabled=None, interval_minutes=None):
    if enabled is None and interval_minutes is None:
        raise ValueError("请指定要更新的采集设置")
    if interval_minutes is not None:
        validate_interval(interval_minutes)
    # 两项设置可分别更新。未提交的字段保留原值，避免切换开关时重置间隔。
    with connect() as c, c.cursor() as q:
        if enabled is not None:
            q.execute("UPDATE tcm_state SET enabled=%s WHERE id=1", (enabled,))
        if interval_minutes is not None:
            q.execute("UPDATE tcm_settings SET interval_minutes=%s WHERE id=1", (interval_minutes,))
        c.commit()
    return status()


def status():
    with connect() as c, c.cursor() as q:
        q.execute("SELECT * FROM tcm_state WHERE id=1")
        state = q.fetchone()
        batch = latest(q)
        settings = _settings(q)
    file_info = files()
    seed_total = file_info[SEED]["count"]
    pool_count = file_info[POOL]["count"]
    # 采集池与种子集分开计数，首批入库不会占用采集池的行数。
    remaining = max(0, pool_count - state["pool_line"])
    more = state["pool_line"] < pool_count
    # 最近一次心跳用于判断进程是否在线，自动采集开关另行判断。
    online = bool(state["scheduler_seen"] and now() - state["scheduler_seen"] < timedelta(seconds=45))
    interval = _effective_interval(settings)
    due = batch["completed_at"] + interval
    return {
        **batch_info(batch),
        "online": online,
        "enabled": bool(state["enabled"]),
        "failed": bool(state["failed"]),
        "hasMore": more,
        "nextAt": due.isoformat() if online and more and state["enabled"] else None,
        "poolTotal": seed_total + pool_count,
        "poolRemaining": remaining,
        "batchSize": BATCH_SIZE,
        "batchMin": settings["batch_min"],
        "batchMax": settings["batch_max"],
        "intervalMinutes": settings["interval_minutes"],
        "sourceCode": SOURCE,
        "schedulerSeen": state["scheduler_seen"].isoformat() if state["scheduler_seen"] else None,
    }


# 初始化、手动和定时采集共用一个事务入口，每次成功写入对应一个新版本。
def collect(method, request_id=None, count=None):
    info = verify([SEED, POOL])
    # 两份文件的顺序共同决定进度含义，任一文件变化都不能沿用旧偏移。
    digest = hashlib.sha256((info[SEED]["sha256"] + info[POOL]["sha256"]).encode()).hexdigest()
    with connect() as c, c.cursor() as q:
        # 先锁定唯一进度行，再查请求编号。并发重试会读到首个事务提交的版本。
        q.execute("SELECT * FROM tcm_state WHERE id=1 FOR UPDATE")
        state = q.fetchone()
        settings = _settings(q)
        if state["digest"] and state["digest"] != digest:
            raise ValueError("采集数据与库内指纹不一致")
        # 网络重试沿用原请求编号，命中已提交的批次就直接返回。
        if request_id:
            q.execute("SELECT * FROM tcm_batches WHERE request_id=%s", (request_id,))
            previous = q.fetchone()
            if previous:
                return batch_info(previous)
        last = latest(q)
        # 余量按记录条数计算，文件定位则使用字节偏移，两者不能互换。
        remaining = info[POOL]["count"] - state["pool_line"]
        # 即使尚未到采集时间，调度器也需要更新在线状态。
        if method == "auto":
            q.execute("UPDATE tcm_state SET scheduler_seen=%s WHERE id=1", (now(),))
        policy = CollectionPolicy(
            _effective_interval(settings), settings["batch_min"], settings["batch_max"]
        )
        batch_count = policy.plan(
            method, elapsed=now() - last["completed_at"] if last else None,
            enabled=state["enabled"], remaining=remaining, seed_count=info[SEED]["count"],
            requested=count, randint=_RNG.randint,
        )
        # 本轮无新增时仍提交心跳，并沿用最近的版本号。
        if not batch_count:
            c.commit()
            return {**batch_info(last), "inserted": 0}
        # 初次读取种子集，后续批次从采集池续读。
        rows, offset = read_batch(POOL if last else SEED, state["pool_offset"], batch_count)
        q.execute(
            """INSERT INTO tcm_batches(request_id,method,added,total,completed_at,source_code)
                     VALUES (%s,%s,%s,%s,%s,%s)""",
            (request_id, method, batch_count, batch_count + (last["total"] if last else 0), now(), SOURCE),
        )
        version = q.lastrowid
        # 批次、医案和文件偏移共用一个事务，写入失败时不能单独推进偏移。
        q.executemany(
            "INSERT INTO tcm_records(uid,batch_id,projection,raw_record) VALUES (%s,%s,%s,%s)",
            [
                (
                    p["id"],
                    version,
                    json.dumps(prepare(p), ensure_ascii=False),
                    json.dumps(raw, ensure_ascii=False),
                )
                for p, raw in rows
            ],
        )
        # 首批读完种子文件后将池游标留在起点，否则会跳过池首的医案。
        q.execute(
            "UPDATE tcm_state SET digest=%s,pool_line=%s,pool_offset=%s,failed=0 WHERE id=1",
            (digest, state["pool_line"] + batch_count if last else 0, offset if last else 0),
        )
        # 用批次写入完成的时间计算下一次到期时间，避免把写入耗时算进间隔。
        q.execute("UPDATE tcm_batches SET completed_at=%s WHERE id=%s", (now(), version))
        result = batch_info(latest(q))
        c.commit()
        return result


if __name__ == "__main__":
    names = [
        SEED,
        POOL,
        "prediction_train.jsonl",
        "prediction_validation.jsonl",
        "prediction_test.jsonl",
    ]
    expected = [1000, 305633, 3500, 365, 362]
    checked = verify(names)
    for name, count in zip(names, expected):
        if checked[name]["count"] != count:
            raise ValueError(f"数据量与课程数据包不一致 {name}")
        print(name, count, checked[name]["sha256"])
