from flask import Blueprint, Response, request

from . import analysis, exports, query, service
from medical_app.collection import dataset, service as collection_service
from medical_app.common.http import body, ok

bp = Blueprint("course", __name__, url_prefix="/tcm")


@bp.route("/collection", methods=["GET", "POST", "PATCH"])
def collection():
    # 同一路径分别处理手动采集、配置更新和状态查询，只有手动请求提交采集任务。
    if request.method == "POST":
        return ok(collection_service.collect(body()))
    if request.method == "PATCH":
        return ok(collection_service.configure(body()))
    return ok(dataset.status())


@bp.get("/versions")
def versions():
    return ok(service.versions())


@bp.post("/cases/query")
def cases():
    return ok(query.cases(body()))


@bp.get("/cases/<uid>")
def detail(uid):
    return ok(service.detail(uid, request.args["versionId"]))


@bp.post("/cases/export")
def export_cases():
    filename, mimetype, content = exports.export(body())
    return Response(content, mimetype=mimetype, headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
    })


@bp.post("/overview")
def overview():
    return ok(analysis.overview(body()))


@bp.post("/options")
def options():
    return ok(analysis.options(body()))


@bp.post("/compare")
def groups():
    return ok(analysis.groups(body()))


@bp.post("/changes")
def changes():
    return ok(analysis.changes(body()))
