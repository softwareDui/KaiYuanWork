"""采集、版本和医案详情用例。"""
import json
from uuid import UUID

from werkzeug.exceptions import BadRequest, NotFound

from . import case_repository, tcm_dataset as dataset, tcm_query as query


def collect(payload):
    try:
        key = str(UUID(str(payload.get("requestId"))))
    except ValueError:
        raise BadRequest("缺少有效的采集请求编号")
    return dataset.collect("manual", key)


def configure(payload):
    has_enabled = "enabled" in payload
    has_interval = "intervalMinutes" in payload
    if not has_enabled and not has_interval:
        raise BadRequest("请指定自动采集状态或时间间隔")
    enabled = payload.get("enabled") if has_enabled else None
    interval_minutes = payload.get("intervalMinutes") if has_interval else None
    if has_enabled and type(enabled) is not bool:
        raise BadRequest("请指定有效的自动采集状态")
    if has_interval and (type(interval_minutes) is not int or not 1 <= interval_minutes <= 1440):
        raise BadRequest("自动采集时间间隔需为 1 至 1440 分钟的整数")
    return dataset.update_settings(enabled=enabled, interval_minutes=interval_minutes)


def versions():
    return [
        {**dataset.batch_info(row), "method": row["method"], "sourceCode": row["source_code"]}
        for row in case_repository.batches()
    ]


def detail(uid, version_id):
    try:
        version = query.version(int(version_id))
    except ValueError:
        raise BadRequest("版本无效")
    row = case_repository.find(uid, version)
    if not row:
        raise NotFound("该版本中没有此医案")
    raw = json.loads(row["raw_record"])
    return dict(
        query.record(row),
        presentIllness=query.redact(raw["present_illness"]),
        tcmDiagnosis=query.redact(raw["tcm_diagnosis"]),
    )
