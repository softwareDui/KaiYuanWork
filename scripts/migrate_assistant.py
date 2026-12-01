"""增量升级已有数据库，不重新导入病例。运行前使用 mysqldump 备份。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.migrate_v2 import main as migrate_cases
from medical_app.collection.haodf import DISEASES
from medical_app.data.schema import ensure_data_management_tables
from medical_app.collection.settings import install
from medical_app.reports.template_store import ensure_report_template_tables
from medical_app.assistant.conversations import ensure_schema
from utils.db_config import get_db_connection


def main():
    with get_db_connection() as conn, conn.cursor() as cursor:
        cursor.execute('SELECT COUNT(*) FROM cases')
        before = cursor.fetchone()[0]
    migrate_cases()
    ensure_data_management_tables(DISEASES)
    install()
    ensure_report_template_tables()
    ensure_schema()
    with get_db_connection() as conn, conn.cursor() as cursor:
        cursor.execute('SELECT COUNT(*) FROM cases')
        after = cursor.fetchone()[0]
    if before != after:
        raise RuntimeError('升级前后病例数发生变化，请核查备份')
    print(f'助手增量升级完成，病例数保持 {after} 条。')


if __name__ == '__main__':
    main()
