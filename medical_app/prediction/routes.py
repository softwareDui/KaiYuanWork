"""预测 HTTP 适配层。上传大小限制只对导入路由生效。"""
from flask import Blueprint, request
from werkzeug.exceptions import BadRequest

from medical_app.prediction.models import seven_models
from medical_app.common.http import body, ok
from medical_app.prediction.service import install_model, predict_task

bp = Blueprint("prediction", __name__)


@bp.get("/syndrome-models")
def models():
    return ok(seven_models.catalog())


@bp.post("/syndrome-models")
def import_model():
    if request.headers.get("X-Model-Import") != "1":
        raise BadRequest("请从预测页面导入模型")
    # 仅为显式模型导入请求放宽上传体积限制，普通预测仍使用应用默认值。
    request.max_content_length = 1320 * seven_models.MIB
    request.max_form_parts = 4
    files = request.files.getlist("files")
    name = request.form.get("name", "").strip()
    return ok(install_model(files, name))


@bp.post("/submitModel")
def predict():
    return ok(predict_task(body()))
