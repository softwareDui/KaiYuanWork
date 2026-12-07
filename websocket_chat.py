"""独立对话服务：传输层不保存会话，也不直接实现统计。"""
import json
import logging
from flask import Flask, request
from flask_socketio import SocketIO, emit
from dotenv import load_dotenv

load_dotenv()

from assistant_chat.model import DeepSeekModel
from assistant_chat.service import ChatService
from assistant_chat.tools import AnalysisGateway
from medical_app.assistant.contracts import AnalysisError
from medical_app.assistant.conversations import COOKIE, ConversationRepository, browser_owner, ensure_schema

logging.basicConfig(level=logging.INFO)
app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins='*', async_mode='threading')
service = ChatService(ConversationRepository(), AnalysisGateway(), DeepSeekModel())


@socketio.on('connect', namespace='/ws/chat')
def connect(auth=None):
    try:
        browser_owner(request.cookies.get(COOKIE))
    except AnalysisError:
        return False
    emit('connected', {'status': 'connected'})


@socketio.on('message', namespace='/ws/chat')
def message(data):
    conversation_id = request_id = None
    try:
        data = json.loads(data) if isinstance(data, str) else data
        if not isinstance(data, dict):
            raise AnalysisError('INVALID_ARGUMENT', '消息格式不正确', 400)
        conversation_id, request_id = data.get('conversationId'), data.get('requestId')
        owner = browser_owner(request.cookies.get(COOKIE))
        result = service.answer(owner, conversation_id, request_id, data.get('content'), data.get('replyTo'), data.get('entryContext'), on_progress=lambda value: emit('response',value))
        emit('response', result)
    except AnalysisError as error:
        emit('response', {'type': 'error', 'errorType': error.kind, 'message': str(error),
                          'conversationId': conversation_id, 'requestId': request_id})
    except Exception:
        app.logger.exception('对话处理失败')
        emit('response', {'type': 'error', 'errorType': 'SERVICE_UNAVAILABLE',
                          'message': '分析服务暂不可用，请重试', 'conversationId': conversation_id, 'requestId': request_id})


if __name__ == '__main__':
    ensure_schema()
    socketio.run(app, host='127.0.0.1', port=5001, allow_unsafe_werkzeug=True)
