"""处理手动采集与配置请求，缺失字段表示保留现有设置。"""
from uuid import UUID

from werkzeug.exceptions import BadRequest

from . import dataset
from .policy import validate_interval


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
    if has_interval:
        try:
            validate_interval(interval_minutes)
        except ValueError as exc:
            raise BadRequest(str(exc)) from exc
    return dataset.update_settings(enabled=enabled, interval_minutes=interval_minutes)
