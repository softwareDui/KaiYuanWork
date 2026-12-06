import csv
import io
import json
from uuid import UUID

from flask import Blueprint, Response, jsonify, request
from pymysql.cursors import SSDictCursor
from werkzeug.exceptions import BadRequest, NotFound

from .db import connect
from . import tcm_dataset as dataset, tcm_query as query

bp = Blueprint("course", __name__, url_prefix="/tcm")


def body():
    value = request.get_json()
    if not isinstance(value, dict):
        raise BadRequest("请求应为对象")
    return value


def ok(data):
    return jsonify(code=200, data=data)


@bp.route("/collection", methods=["GET", "POST", "PATCH"])
def collection():
    if request.method == "POST":
        try:
            key = str(UUID(str(body().get("requestId"))))
        except ValueError:
            raise BadRequest("缺少有效的采集请求编号")
        return ok(dataset.collect("manual", key))
    if request.method == "PATCH":
        enabled = body().get("enabled")
        if type(enabled) is not bool:
            raise BadRequest("请指定自动采集状态")
        with connect() as c, c.cursor() as q:
            q.execute("UPDATE tcm_state SET enabled=%s WHERE id=1", (enabled,))
            c.commit()
    return ok(dataset.status())


@bp.get("/versions")
def versions():
    with connect() as c, c.cursor() as q:
        q.execute("SELECT * FROM tcm_batches ORDER BY id DESC")
        return ok([dataset.batch_info(row) for row in q])


@bp.post("/cases/query")
def cases():
    return ok(query.cases(body()))


@bp.get("/cases/<uid>")
def detail(uid):
    try:
        v = query.version(int(request.args["versionId"]))
    except ValueError:
        raise BadRequest("版本无效")
    with connect() as c, c.cursor() as q:
        q.execute(
            f"SELECT {query.COLUMNS},raw_record FROM tcm_records WHERE uid=%s AND batch_id<=%s", (uid, v)
        )
        row = q.fetchone()
    if not row:
        raise NotFound("该版本中没有此医案")
    raw = json.loads(row["raw_record"])
    return ok(
        dict(
            query.record(row),
            presentIllness=query.redact(raw["present_illness"]),
            tcmDiagnosis=query.redact(raw["tcm_diagnosis"]),
        )
    )


@bp.post("/cases/export")
def export_cases():
    v, (where, args) = query.selected(body())

    def stream():
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            ["医案编号", "性别", "年龄", "主诉关键词", "证型", "方剂", "西医诊断", "采集时间"]
        )
        yield "\ufeff" + buffer.getvalue()
        with connect() as c, c.cursor(SSDictCursor) as q:
            q.execute(f"SELECT {query.COLUMNS} FROM tcm_records WHERE {where} ORDER BY seq DESC", args)
            while chunk := q.fetchmany(500):
                buffer.seek(0)
                buffer.truncate()
                for row in chunk:
                    r = query.record(row)
                    cells = [
                        r["id"],
                        r["sex"],
                        r["age"],
                        "、".join(r["symptoms"]),
                        r["syndrome"],
                        r["formula"],
                        r["western"],
                        r["collectedAt"],
                    ]
                    writer.writerow(
                        [
                            "'" + s
                            if isinstance(s, str) and s.lstrip().startswith(("=", "+", "-", "@"))
                            else s
                            for s in cells
                        ]
                    )
                yield buffer.getvalue()

    return Response(
        stream(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="cases-{v}.csv"'},
    )


@bp.post("/overview")
def overview():
    v, selected = query.selected(body())
    return ok(dict(query.totals(selected), versionId=v))


@bp.post("/options")
def options():
    data = body()
    v = query.version(data.get("versionId"))
    key = query.dimension(data.get("dimension"))
    text = data.get("q", "")
    if not isinstance(text, str):
        raise BadRequest("检索词无效")
    values = query.counts(query.scope(v, {}), key)
    return ok(
        [query.category(key, k) for k in sorted(values, key=lambda k: (-values[k], k)) if text in k][:50]
    )


@bp.post("/compare")
def groups():
    data = body()
    v = query.version(data.get("versionId"))
    a, b = [query.scope(v, data.get(k, {})) for k in ("groupA", "groupB")]
    key = query.dimension(data.get("dimension"))
    return ok(dict(query.compare(a, b, key), versionId=v))


@bp.post("/changes")
def changes():
    data = body()
    end = query.version(data.get("versionId"))
    start = query.version(query.integer(data.get("afterVersionId")))
    filters = data.get("filters", {})
    added = query.scope(end, filters, start)
    key = query.dimension(data.get("dimension"))
    diff = query.compare(query.scope(start, filters), query.scope(end, filters), key)
    return ok(dict(diff, versionId=end, afterVersionId=start, added=query.totals(added)))
