"""观察已提交的数据版本，向在线页面广播。"""

from threading import Lock

from flask import request
from flask_socketio import SocketIO, emit


def install_events(app, current_version):
    """每个进程按需启动一个观察循环，只广播版本号，页面自行按筛选条件重查。"""
    # 使用与 HTTP API 相同的代理入口，支持通过长轮询或 WebSocket 传输。
    socket = SocketIO(app, async_mode="threading", path="case-events/socket.io")
    listeners = set()
    lock = Lock()
    running = False

    def observe():
        nonlocal running
        previous = None
        while True:
            # 最后一个页面离开后允许观察线程退出，退出标志和订阅集合在同一把锁下更新。
            with lock:
                if not listeners:
                    running = False
                    return
            try:
                version = current_version()
                # 只广播变化后的版本号，让各个页面按自己的筛选条件重查。
                if version != previous:
                    socket.emit("cases-version", version, namespace="/cases")
                    previous = version
            except Exception:
                app.logger.warning("暂时无法读取病例版本", exc_info=True)
            socket.sleep(2)

    @socket.on("connect", namespace="/cases")
    def connect(auth=None):
        nonlocal running
        # 多个页面同时连接时只启动一个观察任务，避免重复轮询数据库。
        with lock:
            listeners.add(request.sid)
            if not running:
                running = True
                socket.start_background_task(observe)
        # 新连接立即收到当前版本，重连后也能发现断线期间提交的批次。
        emit("cases-version", current_version())

    @socket.on("disconnect", namespace="/cases")
    def disconnect(reason=None):
        with lock:
            listeners.discard(request.sid)
