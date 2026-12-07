"""按业务模块组装医疗数据分析 HTTP 服务。"""
from pathlib import Path

from flask import Flask


def create_app(*, initialize=True):
    """创建应用。离线联调可关闭启动初始化，并向 extensions 注入测试引擎。"""
    from . import analytics, prediction
    from .data import cases, sources, versions
    from .reports import routes, templates
    from .tracking import routes as tracking_routes
    from .assistant import routes as assistant_routes

    app = Flask(__name__, root_path=str(Path(__file__).resolve().parents[1]))
    for blueprint in (analytics.bp, cases.bp, sources.bp, versions.bp, prediction.bp,
                      templates.bp, routes.bp, tracking_routes.bp, assistant_routes.bp):
        app.register_blueprint(blueprint)

    @app.get("/")
    def hello_world():
        return "Hello World!"

    from .collection.events import install_events
    install_events(app)
    app.extensions.update(prediction_engine=None)
    if initialize:
        from .migrations import require_schema
        require_schema()
        from .data.schema import ensure_data_management_tables
        from .reports.template_store import ensure_report_template_tables
        from .assistant.conversations import ensure_schema as ensure_assistant_schema

        from .collection.haodf import DISEASES
        from .collection.settings import install
        app.extensions["prediction_engine"] = prediction.load_prediction_engine()
        ensure_data_management_tables(DISEASES)
        install()
        ensure_report_template_tables()
        ensure_assistant_schema()

    return app
