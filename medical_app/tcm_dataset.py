"""Validated v2 ingestion. A committed batch is an immutable version."""

import hashlib
import json
import math
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from .db import connect

DATASET = Path(__file__).resolve().parents[1] / "data" / "tcm_struct_general_v2"
SOURCE = "tcm_struct_general_v2"
SEED = "collection_seed.jsonl"
POOL = "collection_pool.jsonl"
BATCH_SIZE = 1000
INTERVAL = timedelta(minutes=5)
SYMPTOMS = (
    "咳嗽",
    "咳痰",
    "失眠",
    "头晕",
    "头痛",
    "乏力",
    "出汗",
    "胸闷",
    "心悸",
    "气短",
    "鼻塞",
    "流涕",
    "喷嚏",
    "咽痛",
    "发热",
    "口干",
    "口苦",
    "口渴",
    "便秘",
    "腹泻",
    "腹痛",
    "腹胀",
    "胃痛",
    "胃胀",
    "恶心",
    "反酸",
    "嗳气",
    "瘙痒",
    "腰痛",
    "疲倦",
    "盗汗",
    "耳鸣",
    "麻木",
    "关节痛",
    "月经不调",
)
SYMPTOM_PATTERN = re.compile("|".join(SYMPTOMS))
HERB_PATTERN = re.compile(r"([\u3400-\u9fff]{1,12})\s*\d+(?:\.\d+)?")
AGE_LIMITS = (18, 30, 45, 60, 75, 126)
COVERAGE = ("chief", "weight", "height", "syndrome", "western")


def number(value, minimum, maximum):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if math.isfinite(value) and minimum <= value <= maximum:
            return value
    return None


def age_group(age):
    if age is not None:
        return next((i for i, limit in enumerate(AGE_LIMITS) if age < limit), None)
    return None


def project(raw):
    chief = raw["chief_complaint"].strip()
    sex = raw["sex"].strip()
    herbs = raw["herbs"].strip()
    return {
        "id": raw["id"],
        "sex": sex[:1] if sex[:1] in ("女", "男") else "",
        "age": number(raw["age"], 0, 125),
        "height": number(raw["height_cm"], 30, 250),
        "weight": number(raw["weight_kg"], 1, 350),
        "chief": bool(chief),
        "western": raw["western_diagnosis"].strip(),
        "syndrome": raw["syndrome"].strip(),
        "formula": raw["formula"].strip(),
        "medication": bool(herbs),
        "symptoms": list(dict.fromkeys(SYMPTOM_PATTERN.findall(chief))),
        "herbs": list(dict.fromkeys(HERB_PATTERN.findall(herbs))),
    }


def read_batch(filename, offset, count):
    records = []
    with (DATASET / filename).open("rb") as stream:
        stream.seek(offset)
        for _ in range(count):
            line = stream.readline()
            if not line:
                raise ValueError(f"{filename} 的记录数少于 manifest 声明")
            raw = json.loads(line)
            records.append((project(raw), raw))
        return records, stream.tell()


def selector(kind, parts):
    """Define the chart and detail cohort once, including both members of pair filters."""
    if kind == "age":
        return lambda row: row["ageBand"] == int(parts[0])
    if kind == "diagnosis":
        return lambda row: row["diagnosis"] == int(parts[0])
    if kind == "symptom":
        return lambda row: parts[0] in row["symptoms"]
    if kind == "ageSymptom":
        return lambda row: row["ageBand"] == int(parts[0]) and parts[1] in row["symptoms"]
    if kind == "herbs":
        return lambda row: all(term in row["herbs"] for term in parts)
    if kind == "syndromeFormula":
        return lambda row: (row["syndrome"], row["formula"]) == tuple(parts) and bool(row["herbs"])
    if kind == "formulaHerb":
        return lambda row: (
            row["formula"] == parts[0] and parts[1] in row["herbs"] and bool(row["syndrome"])
        )
    if kind == "coverage":
        return lambda row: covered(row, parts[0])
    if kind in ("syndrome", "formula"):
        return lambda row: row[kind] == parts[0]
    return lambda row: True


def covered(row, field):
    if field in ("height", "weight"):
        return row[field] is not None
    return bool(row[field])


def prepare(row):
    row["ageBand"] = age_group(row["age"])
    row["diagnosis"] = (1 if row["western"] else 0) if row["syndrome"] else (2 if row["western"] else 3)
    return row


def now():
    return datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None, microsecond=0)


def files():
    return json.loads((DATASET / "manifest.json").read_bytes())["files"]


@lru_cache(maxsize=16)
def _verify(path, size, modified, expected, count):
    digest = hashlib.sha256()
    actual = 0
    with path.open("rb") as stream:
        for line in stream:
            actual += 1
            digest.update(line)
    if digest.hexdigest() != expected or actual != count:
        raise ValueError(f"文件校验失败 {path.name}")


def verify(names):
    info = files()
    for name in names:
        path = DATASET / name
        stat = path.stat()
        _verify(path, stat.st_size, stat.st_mtime_ns, info[name]["sha256"], info[name]["count"])
    return info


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


def status():
    with connect() as c, c.cursor() as q:
        q.execute("SELECT * FROM tcm_state WHERE id=1")
        state = q.fetchone()
        batch = latest(q)
    more = state["pool_line"] < files()[POOL]["count"]
    online = bool(state["scheduler_seen"] and now() - state["scheduler_seen"] < timedelta(seconds=45))
    due = batch["completed_at"] + INTERVAL
    return {
        **batch_info(batch),
        "online": online,
        "enabled": bool(state["enabled"]),
        "failed": bool(state["failed"]),
        "hasMore": more,
        "nextAt": due.isoformat() if online and more and state["enabled"] else None,
    }


def collect(method, request_id=None):
    info = verify([SEED, POOL])
    digest = hashlib.sha256((info[SEED]["sha256"] + info[POOL]["sha256"]).encode()).hexdigest()
    with connect() as c, c.cursor() as q:
        q.execute("SELECT * FROM tcm_state WHERE id=1 FOR UPDATE")
        state = q.fetchone()
        if state["digest"] and state["digest"] != digest:
            raise ValueError("采集数据与库内指纹不一致")
        if request_id:
            q.execute("SELECT * FROM tcm_batches WHERE request_id=%s", (request_id,))
            previous = q.fetchone()
            if previous:
                return batch_info(previous)
        last = latest(q)
        remaining = info[POOL]["count"] - state["pool_line"]
        if method == "auto":
            q.execute("UPDATE tcm_state SET scheduler_seen=%s WHERE id=1", (now(),))
        if last and (
            method == "initial"
            or not remaining
            or method == "auto"
            and (not state["enabled"] or now() - last["completed_at"] < INTERVAL)
        ):
            c.commit()
            return {**batch_info(last), "inserted": 0}
        count = min(BATCH_SIZE, remaining) if last else info[SEED]["count"]
        rows, offset = read_batch(POOL if last else SEED, state["pool_offset"], count)
        q.execute(
            """INSERT INTO tcm_batches(request_id,method,added,total,completed_at,source_code)
                     VALUES (%s,%s,%s,%s,%s,%s)""",
            (request_id, method, count, count + (last["total"] if last else 0), now(), SOURCE),
        )
        version = q.lastrowid
        # The source has unique IDs. A duplicate indicates corruption: roll back the whole batch.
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
        q.execute(
            "UPDATE tcm_state SET digest=%s,pool_line=%s,pool_offset=%s,failed=0 WHERE id=1",
            (digest, state["pool_line"] + count if last else 0, offset if last else 0),
        )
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
