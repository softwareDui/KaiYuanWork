"""医案统计和跨版本比较，兼容双组与多组请求。"""
from werkzeug.exceptions import BadRequest

from medical_app.cases import query


def overview(data):
    v, selected = query.selected(data)
    return dict(query.totals(selected), versionId=v)


def options(data):
    v = query.version(data.get("versionId"))
    key = query.dimension(data.get("dimension"))
    text = data.get("q", "")
    if not isinstance(text, str):
        raise BadRequest("检索词无效")
    # 候选值来自当前版本，按实际出现频次排序，避免列出未来批次的类别。
    values = query.counts(query.scope(v, {}), key)
    ordered = sorted(values, key=lambda k: (-values[k], k))
    return [query.category(key, k) for k in ordered if text in k][:50]


def _group(item, default_version):
    filters = item.get("filters") or {}
    # 离散批次可以不连续，不能用首尾版本间的所有记录替代。
    if item.get("batchIds") is not None:
        return query.scope(default_version, filters, batch_ids=item["batchIds"]), None
    raw = item.get("versionId")
    start = item.get("afterVersionId")
    version = query.version(raw) if raw is not None else default_version
    after = query.version(start) if start is not None else None
    return query.scope(version, filters, after), dict(versionId=version, afterVersionId=after)


def groups(data):
    # 先确定默认版本，未单独指定批次的组使用相同的截止点。
    v = query.version(data.get("versionId"))
    payload = data.get("groups")
    if payload is not None:
        if not isinstance(payload, list) or not 2 <= len(payload) <= 5:
            raise BadRequest("对比组数量应为 2 至 5 组")
        scopes = []
        for item in payload:
            if not isinstance(item, dict):
                raise BadRequest("对比组参数无效")
            scope, _ = _group(item, v)
            scopes.append(scope)
        # 每组先确定样本范围，再按同一统计维度和分母规则比较。
        result = query.compare_many(
            scopes, query.dimension(data.get("dimension")),
            limit=data.get("limit", 25), sort=data.get("sort", "range"),
            denominator=data.get("denominator", "total"),
        )
        return dict(result, versionId=v)

    # 旧客户端只传 A、B 两组，保留原来的响应字段和排序方式。
    def legacy_group(prefix):
        return _group({
            "filters": data.get(prefix),
            "versionId": data.get(prefix + "VersionId"),
            "afterVersionId": data.get(prefix + "AfterVersionId"),
        }, v)

    a, meta_a = legacy_group("groupA")
    b, meta_b = legacy_group("groupB")
    result = query.compare(a, b, query.dimension(data.get("dimension")))
    return dict(result, versionId=v, groupA=meta_a, groupB=meta_b)


def changes(data):
    end = query.version(data.get("versionId"))
    start = query.version(query.integer(data.get("afterVersionId")))
    filters = data.get("filters", {})
    # 新增数量只看起点之后的数据，两期累计对比则分别查询各自截止版本。
    added = query.scope(end, filters, start)
    key = query.dimension(data.get("dimension"))
    diff = query.compare(query.scope(start, filters), query.scope(end, filters), key)
    return dict(diff, versionId=end, afterVersionId=start, added=query.totals(added))
