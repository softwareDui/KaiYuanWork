"""在现有课程库中显式执行助手存储的 Flyway 迁移。"""
import os
import shutil
import subprocess
from medical_app.common.db import COURSE_TABLES, connect, database
from medical_app.common.paths import ROOT


def require_schema():
    with connect() as connection, connection.cursor() as cursor:
        try:
            cursor.execute("SELECT COUNT(*) AS n FROM flyway_schema_history WHERE version='1' AND success=1")
            if cursor.fetchone()["n"]:
                return
        except Exception:
            pass
    raise RuntimeError("助手数据库尚未迁移，请运行 python scripts/migrate_assistant.py")


def migrate():
    from medical_app.common.db import install
    install()
    executable = os.getenv("FLYWAY_EXECUTABLE") or shutil.which("flyway")
    if not executable:
        raise RuntimeError("请安装官方 Flyway CLI，并设置 FLYWAY_EXECUTABLE")
    environment = {**os.environ,
        "FLYWAY_URL": f"jdbc:mysql://{os.getenv('DB_HOST','127.0.0.1')}:{os.getenv('DB_PORT','3306')}/{database()}?useSSL=false&allowPublicKeyRetrieval=true",
        "FLYWAY_USER": os.environ["TCM_DB_USER"], "FLYWAY_PASSWORD": os.environ["TCM_DB_PASSWORD"],
        "FLYWAY_LOCATIONS": "filesystem:" + str(ROOT / "db/assistant"),
        "FLYWAY_CLEAN_DISABLED": "true", "FLYWAY_BASELINE_ON_MIGRATE": "false"}
    def run(*arguments):
        result = subprocess.run([executable, *arguments], env=environment, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if result.returncode:
            raise RuntimeError("Flyway迁移失败：" + (result.stdout + result.stderr).replace(environment["FLYWAY_PASSWORD"], "***")[-2000:])
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute("SHOW TABLES")
        tables = {next(iter(row.values())) for row in cursor}
    # 首次迁移只允许已有课程表，基线设为零才能执行助手的第一版迁移。
    if "flyway_schema_history" not in tables:
        if tables != COURSE_TABLES:
            raise RuntimeError("课程库结构不符，未建立基线")
        run("-baselineVersion=0", "baseline")
    # 先核验已执行的迁移，再应用待处理版本，最后检查最终状态。
    run("-ignoreMigrationPatterns=*:pending", "validate")
    run("migrate")
    run("validate")
    print("助手 Flyway V1 迁移完成，原医案记录保留")
