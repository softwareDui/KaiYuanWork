"""助手传输层：通过 HTTP 和现有 Socket.IO 服务访问归属明确的会话。"""
import secrets
from flask import Blueprint, request, g, jsonify
from flask_socketio import emit
from werkzeug.exceptions import HTTPException
from medical_app.common.http import ok, body
from .contracts import AnalysisError, integer
from .conversations import COOKIE, browser_owner, ConversationRepository
from .tools import normalize_context, versions
from .migrations import require_schema

bp = Blueprint("assistant_chat", __name__, url_prefix="/assistant")
repository = ConversationRepository()


@bp.before_request
def identify():
    # 先确认会话表已迁移，避免把数据库结构缺失误判成用户没有历史记录。
    require_schema()
    token = request.cookies.get(COOKIE)
    if not isinstance(token, str) or not 32 <= len(token) <= 100:
        token = secrets.token_urlsafe(32)
        g.new_assistant_token = token
    g.assistant_owner = browser_owner(token)


@bp.after_request
def cookie(response):
    if getattr(g, "new_assistant_token", None):
        response.set_cookie(COOKIE, g.new_assistant_token, httponly=True, samesite="Lax", max_age=365*86400)
    return response


@bp.errorhandler(AnalysisError)
def invalid(error):
    return jsonify(code=error.status, message=str(error), errorType=error.kind), error.status


@bp.route("/conversations", methods=["GET", "POST"])
def conversations():
    if request.method == "GET":
        return ok(repository.list(g.assistant_owner, integer(request.args.get("offset", 0), "offset", 0, 100000), request.args.get("favorite") == "1"))
    data = body()
    return ok(repository.create(g.assistant_owner, normalize_context(data.get("context", {}))))


@bp.route("/conversations/<cid>", methods=["GET", "PATCH", "DELETE"])
def conversation(cid):
    if request.method == "GET":
        return ok(repository.get(g.assistant_owner, cid))
    if request.method == "PATCH":
        return ok(repository.update(g.assistant_owner, cid, body()))
    repository.delete(g.assistant_owner, cid)
    return ok({"id": cid})


@bp.get("/conversations/search")
def search():
    return ok(repository.search(g.assistant_owner, request.args.get("q")))


@bp.get("/conversations/<cid>/messages")
def messages(cid):
    value = lambda k: integer(request.args[k], k) if k in request.args else None
    return ok(repository.get(g.assistant_owner, cid, before=value("beforeId"), around=value("aroundId"), limit=integer(request.args.get("limit", 40), "limit", 1, 100)))


@bp.post("/conversations/<cid>/requests/<rid>/cancel")
def cancel(cid, rid):
    return ok(repository.cancel(g.assistant_owner, cid, rid, body().get("question")))


@bp.post("/conversations/batch-delete")
def remove_many():
    ids = body().get("ids")
    if not isinstance(ids, list) or not 1 <= len(ids) <= 100 or any(not isinstance(x, str) for x in ids):
        raise AnalysisError("INVALID_ARGUMENT", "请选择1—100个会话")
    results = []
    # 同一编号只删除一次，逐项返回结果，允许页面单独重试失败项。
    for cid in dict.fromkeys(ids):
        try:
            repository.delete(g.assistant_owner, cid)
            results.append({"id": cid, "success": True})
        except AnalysisError as error:
            results.append({"id": cid, "success": False, "message": str(error)})
    return ok(results)


@bp.get("/versions")
def data_versions():
    values = versions()
    return ok({"versions": values, "latestVersionId": values[0]["id"] if values else None})


def install_chat(app):
    from .model import DeepSeekModel
    from .service import ChatService
    service = ChatService(repository, DeepSeekModel())
    # 复用版本通知的 Socket.IO 服务，用独立命名空间区分对话事件。
    socket = app.extensions["socketio"]
    @socket.on("connect", namespace="/assistant")
    def connect(auth=None):
        try:
            browser_owner(request.cookies.get(COOKIE))
        except AnalysisError:
            return False
    @socket.on("message", namespace="/assistant")
    def message(data):
        cid = rid = None
        try:
            if not isinstance(data, dict):
                raise AnalysisError("INVALID_ARGUMENT", "消息格式不正确")
            # 响应和错误都带回原请求编号，前端据此将消息归入对应的会话轮次。
            cid, rid = data.get("conversationId"), data.get("requestId")
            result = service.answer(browser_owner(request.cookies.get(COOKIE)), cid, rid, data.get("content"), data.get("replyTo"), data.get("entryContext"), on_progress=lambda value: emit("response", value))
            emit("response", result)
        except (AnalysisError, HTTPException) as error:
            emit("response", dict(type="error", conversationId=cid, requestId=rid, errorType=getattr(error, "kind", "INVALID_ARGUMENT"), message=str(error)))
        except Exception:
            app.logger.exception("助手请求失败")
            emit("response", dict(type="error", conversationId=cid, requestId=rid, errorType="SERVICE_UNAVAILABLE", message="分析服务暂不可用，请重试"))
