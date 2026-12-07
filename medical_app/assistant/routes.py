import secrets
from flask import Blueprint, jsonify, request, g, current_app
from .analysis import AnalysisService, TOPICS
from .contracts import AnalysisError, normalize_filters, integer
from .conversations import COOKIE, ConversationRepository, browser_owner

bp = Blueprint('assistant', __name__, url_prefix='/assistant')
analysis = AnalysisService()
conversations = ConversationRepository()


@bp.before_request
def identify_browser():
    if '/conversations' in request.path:
        token = request.cookies.get(COOKIE)
        g.new_assistant_token = None
        if not token:
            token = secrets.token_urlsafe(32)
            g.new_assistant_token = token
        g.assistant_owner = browser_owner(token)


@bp.after_request
def save_browser_cookie(response):
    token = getattr(g, 'new_assistant_token', None)
    if token:
        response.set_cookie(COOKIE, token, httponly=True, samesite='Lax', secure=request.is_secure, max_age=30 * 86400)
    return response


@bp.errorhandler(Exception)
def unavailable(error):
    from werkzeug.exceptions import HTTPException
    if isinstance(error, HTTPException):
        return error
    current_app.logger.exception('助手数据接口失败')
    return jsonify(code=503, message='数据服务暂不可用，请重试',
                   error={'type': 'DATA_SERVICE_UNAVAILABLE', 'message': '数据服务暂不可用，请重试'}), 503


@bp.errorhandler(AnalysisError)
def invalid_query(error):
    return jsonify(code=error.status, message=str(error), error={'type': error.kind, 'message': str(error)}), error.status


def body():
    value = request.get_json(silent=True)
    if not isinstance(value, dict):
        raise AnalysisError('INVALID_ARGUMENT', '请求正文必须为 JSON 对象', 400)
    return value


def success(data):
    return jsonify(code=200, message='success', data=data)


@bp.get('/options')
def options():
    return success(analysis.options(request.args.get('versionId')))


@bp.get('/versions')
def versions():
    return success(analysis.versions())


@bp.post('/statistics')
def statistics():
    return success(analysis.statistics(body()))


@bp.post('/group-comparisons')
def groups():
    return success(analysis.groups(body()))


@bp.post('/change-analyses')
def changes():
    return success(analysis.changes(body()))


@bp.route('/conversations', methods=['GET', 'POST'])
def conversation_list():
    if request.method == 'GET':
        return success(conversations.list(g.assistant_owner,integer(request.args.get('offset',0),'offset',0,100000),request.args.get('favorite')=='1'))
    payload = body()
    context = resolve_context(payload.get('context') or {})
    conversation = conversations.create(g.assistant_owner, context)
    try:
        if payload.get('history'):
            conversations.import_history(g.assistant_owner, conversation['id'], payload['history'])
            if payload.get('title'):
                conversations.rename(g.assistant_owner, conversation['id'], payload['title'])
            conversation = conversations.get(g.assistant_owner, conversation['id'])
    except Exception:
        conversations.delete(g.assistant_owner, conversation['id'])
        raise
    return success(conversation)


@bp.route('/conversations/<conversation_id>', methods=['GET', 'PATCH', 'DELETE'])
def conversation_detail(conversation_id):
    if request.method == 'GET':
        return success(conversations.get(g.assistant_owner, conversation_id))
    if request.method == 'PATCH':
        return success(conversations.update(g.assistant_owner, conversation_id, body()))
    else:
        conversations.delete(g.assistant_owner, conversation_id)
    return success({'id': conversation_id})


def resolve_context(context):
    if not isinstance(context, dict) or context.get('source', 'live') != 'live':
        raise AnalysisError('INVALID_ARGUMENT', '演示数据不能带入真实数据会话')
    allowed = {'source','topic','targetDisease','filters','versionId','latestVersionId','filterText',
               'fromVersionId','toVersionId','mode','metric','operationKey'}
    if set(context) - allowed:
        raise AnalysisError('INVALID_ARGUMENT', '包含不支持的分析上下文字段')
    if context.get('topic', 'overview') not in TOPICS or context.get('mode', 'statistics') not in ('statistics','changes'):
        raise AnalysisError('INVALID_ARGUMENT', '分析主题或方式不正确')
    for key, maximum in (('targetDisease',255),('operationKey',100)):
        if context.get(key) is not None and (not isinstance(context[key],str) or len(context[key]) > maximum):
            raise AnalysisError('INVALID_ARGUMENT', f'{key} 格式错误')
    if context.get('mode') == 'changes' and context.get('fromVersionId') is None:
        raise AnalysisError('INVALID_VERSION_RANGE', '变化分析需要起点版本')
    filters = normalize_filters(context.get('filters'))
    snapshot = analysis.snapshots.load(context.get('versionId') or context.get('toVersionId'))
    context = {**context, **analysis.context(snapshot, filters)}
    if context.get('fromVersionId') is not None:
        # 使用与模型工具一致的严格版本校验，不悄悄回退。
        evidence = analysis.changes(context)
        context = {**context, **evidence['context'], 'mode': 'changes'}
    return context


@bp.post('/contexts')
def contexts():
    return success(resolve_context(body()))


@bp.get('/conversations/search')
def search_conversations():
    return success(conversations.search(g.assistant_owner,request.args.get('q')))

@bp.get('/conversations/<cid>/messages')
def conversation_messages(cid):
    value=lambda key: integer(request.args[key],key,1) if key in request.args else None
    return success(conversations.get(g.assistant_owner,cid,before=value('beforeId'),around=value('aroundId'),limit=integer(request.args.get('limit',40),'limit',1,100)))

@bp.post('/conversations/<cid>/requests/<rid>/cancel')
def cancel_request(cid,rid):
    return success(conversations.cancel(g.assistant_owner,cid,rid,(request.get_json(silent=True) or {}).get('question')))

@bp.post('/conversations/batch-delete')
def batch_delete():
    ids=body().get('ids')
    if not isinstance(ids,list) or not 1<=len(ids)<=100 or any(not isinstance(cid,str) for cid in ids): raise AnalysisError('INVALID_ARGUMENT','请选择1—100个会话')
    result=[]
    for cid in dict.fromkeys(ids):
        try:
            conversations.delete(g.assistant_owner,cid);result.append({'id':cid,'success':True})
        except AnalysisError as error: result.append({'id':cid,'success':False,'message':str(error)})
    return success(result)
