"""观察已提交的数据版本，向在线页面广播；爬虫无需依赖 Web 服务。"""
from threading import Lock

from flask import request
from flask_socketio import SocketIO, emit

from utils.db_config import get_db_connection


def current_version():
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT COALESCE(MAX(id),0) FROM data_versions")
        return cur.fetchone()[0]


def install_events(app):
    # 使用与 HTTP API 相同的代理入口，支持通过长轮询或 WebSocket 传输。
    socket = SocketIO(app, async_mode='threading', path='case-events/socket.io')
    listeners = set()
    lock = Lock()
    running = False

    def observe():
        nonlocal running
        previous = None
        while True:
            with lock:
                if not listeners:
                    running = False
                    return
            try:
                version = current_version()
                if version != previous:
                    socket.emit('cases-version', version, namespace='/cases')
                    previous = version
            except Exception:
                app.logger.warning('暂时无法读取病例版本', exc_info=True)
            socket.sleep(2)

    @socket.on('connect', namespace='/cases')
    def connect(auth=None):
        nonlocal running
        with lock:
            listeners.add(request.sid)
            if not running:
                running = True
                socket.start_background_task(observe)
        emit('cases-version', current_version())

    @socket.on('disconnect', namespace='/cases')
    def disconnect(reason=None):
        with lock:
            listeners.discard(request.sid)
