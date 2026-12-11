from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException


def create_app(*, initialize=True):
    from . import db, tcm_dataset, tcm_dashboard, api, prediction, reports, assistant
    from .events import install_events

    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 65536
    app.json.ensure_ascii = False
    for module in (tcm_dashboard, api, prediction, reports, assistant):
        app.register_blueprint(module.bp)
    install_events(app)
    from .assistant.routes import bp as chat_bp, install_chat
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
        tcm_dataset.verify([tcm_dataset.SEED, tcm_dataset.POOL])
        db.install()
        tcm_dataset.collect("initial")
    return app
