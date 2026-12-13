from flask import Blueprint, Response, request

from . import case_analysis, case_exports, case_service, tcm_dataset, tcm_query
from .http import body, ok

bp = Blueprint("course", __name__, url_prefix="/tcm")


@bp.route("/collection", methods=["GET", "POST", "PATCH"])
def collection():
    if request.method == "POST":
        return ok(case_service.collect(body()))
    if request.method == "PATCH":
        return ok(case_service.configure(body()))
    return ok(tcm_dataset.status())


@bp.get("/versions")
def versions():
    return ok(case_service.versions())


@bp.post("/cases/query")
def cases():
    return ok(tcm_query.cases(body()))


@bp.get("/cases/<uid>")
def detail(uid):
    return ok(case_service.detail(uid, request.args["versionId"]))


@bp.post("/cases/export")
def export_cases():
    filename, mimetype, content = case_exports.export(body())
    return Response(content, mimetype=mimetype, headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
    })


@bp.post("/overview")
def overview():
    return ok(case_analysis.overview(body()))


@bp.post("/options")
def options():
    return ok(case_analysis.options(body()))


@bp.post("/compare")
def groups():
    return ok(case_analysis.groups(body()))


@bp.post("/changes")
def changes():
    return ok(case_analysis.changes(body()))
