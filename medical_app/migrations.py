"""Flyway 是唯一结构迁移入口；业务启动仅检查已应用版本。"""
import json, os, shutil, subprocess
from pathlib import Path
from utils.db_config import get_db_config, get_db_connection
ROOT = Path(__file__).resolve().parents[1]

def require_schema():
    with get_db_connection() as conn, conn.cursor() as cur:
        try:
            cur.execute("SELECT COUNT(*) FROM flyway_schema_history WHERE version='2' AND success=1")
            ready = cur.fetchone()[0]
        except Exception as error:
            raise RuntimeError('数据库未迁移，请运行 python scripts/migrate_assistant.py') from error
        if not ready: raise RuntimeError('数据库需要升级到 V2，请运行 python scripts/migrate_assistant.py')

def run_migrations():
    cfg=get_db_config()
    executable=os.getenv('FLYWAY_EXECUTABLE') or shutil.which('flyway')
    if not executable:
        candidates=list((ROOT/'.vscode/tools').glob('flyway-*/flyway.cmd'))
        executable=str(candidates[-1]) if candidates else None
    if not executable: raise RuntimeError('请安装 Flyway，或设置 FLYWAY_EXECUTABLE')
    environment={**os.environ,'FLYWAY_URL':f"jdbc:mysql://{cfg['host']}:{cfg['port']}/{cfg['database']}?useSSL=false&allowPublicKeyRetrieval=true&characterEncoding=UTF-8",'FLYWAY_USER':cfg['user'],'FLYWAY_PASSWORD':cfg['password'],'FLYWAY_LOCATIONS':'filesystem:'+str(ROOT/'db/migration'),'FLYWAY_CLEAN_DISABLED':'true','FLYWAY_BASELINE_ON_MIGRATE':'false','REDGATE_DISABLE_TELEMETRY':'true'}
    def invoke(*arguments):
        result=subprocess.run([executable,*arguments],env=environment,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace')
        # 不把包含连接信息的工具日志输出到浏览器。
        if result.returncode: raise RuntimeError('Flyway 执行失败：'+(result.stdout+result.stderr).replace(cfg['password'],'***')[-2500:])
        return result.stdout
    with get_db_connection() as conn, conn.cursor() as cur:
        cur.execute('SHOW TABLES');tables={r[0] for r in cur.fetchall()}
        if tables and 'flyway_schema_history' not in tables:
            expected=json.loads((ROOT/'db/baseline.json').read_text(encoding='utf-8'))
            for name in tables:
                if name not in expected: raise RuntimeError('存在未识别的表，不能自动建立迁移基线：'+name)
                cur.execute('SHOW COLUMNS FROM `'+name+'`');actual={r[0]:r[1] for r in cur.fetchall()}
                if actual!=expected[name]: raise RuntimeError('已有表与迁移基线不一致：'+name)
            if tables==set(expected): invoke('-baselineVersion=1','baseline')
            elif tables=={'cases'}: invoke('-baselineVersion=0','baseline')
            else: raise RuntimeError('现有数据库结构不完整，请先核对，未执行迁移')
    invoke('-ignoreMigrationPatterns=*:pending','validate'); print(invoke('migrate').strip()); invoke('validate')
