from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException


def create_app(*, initialize=True):
    from .assistant import statistics
    from .assistant.routes import bp as chat_bp, install_chat
    from .cases import routes as cases
    from .collection import dataset
    from .common import db
    from .common.events import install_events
    from .dashboard import routes as dashboard
    from .prediction import routes as prediction
    from .reports import routes as reports

    # 应用工厂统一装配蓝图和事件处理器，测试可跳过建库及初始采集。
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 65536
    app.json.ensure_ascii = False
    for module in (dashboard, cases, prediction, reports, statistics):
        app.register_blueprint(module.bp)
    # 注入读取函数，通知模块无需了解批次表或数据库连接。
    install_events(app, dataset.current_version)
    app.register_blueprint(chat_bp)
    install_chat(app)

    @app.errorhandler(HTTPException)
    def invalid(exc):
        message = exc.description if not exc.description.isascii() else "请求无效或功能不可用"
        return jsonify(code=exc.code, message=message), exc.code

    @app.errorhandler(Exception)
    def unavailable(exc):
        app.logger.exception("服务异常")
        return jsonify(code=503, message="服务暂时不可用，请稍后重试"), 503

    if initialize:
        dataset.verify([dataset.SEED, dataset.POOL])
        db.install()
        dataset.collect("initial")
    return app
