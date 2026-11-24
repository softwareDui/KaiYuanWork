"""数据模型升级脚本（幂等）。

为 cases 表补充：
  - published_at   来源可核实的完整日期
  - year_known     年份是否可核实（1/0）
  - crawled_at     采集时间
  - source         数据来源
  - is_mock        是否模拟数据
  - content_hash   内容指纹（用于疑似重复识别）

并回填历史数据、创建索引、创建导入批次表。

运行：
    .venv\\Scripts\\python.exe scripts\\migrate_v2.py
"""

import hashlib
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from utils.db_config import get_db_connection

COLUMNS = [
    ("published_at", "DATE NULL COMMENT '来源可核实的完整日期'"),
    ("year_known", "TINYINT NOT NULL DEFAULT 0 COMMENT '1=年份可核实 0=仅月日'"),
    ("crawled_at", "DATETIME NULL COMMENT '采集时间'"),
    ("source", "VARCHAR(32) NOT NULL DEFAULT 'haodf' COMMENT '数据来源'"),
    ("is_mock", "TINYINT NOT NULL DEFAULT 0 COMMENT '1=模拟数据'"),
    ("content_hash", "CHAR(64) NULL COMMENT '内容指纹'"),
]

INDEXES = [
    ("idx_cases_content_hash", "CREATE INDEX idx_cases_content_hash ON cases (content_hash)"),
    ("idx_cases_published_at", "CREATE INDEX idx_cases_published_at ON cases (published_at)"),
    ("idx_cases_source", "CREATE INDEX idx_cases_source ON cases (source)"),
]

IMPORT_BATCH_DDL = """
CREATE TABLE IF NOT EXISTS import_batches (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  filename VARCHAR(255) NULL,
  mode VARCHAR(16) NOT NULL DEFAULT 'import' COMMENT 'import/precheck',
  total_read INT NOT NULL DEFAULT 0,
  inserted INT NOT NULL DEFAULT 0,
  skipped_duplicate INT NOT NULL DEFAULT 0,
  failed INT NOT NULL DEFAULT 0,
  detail JSON NULL,
  operator VARCHAR(64) NOT NULL DEFAULT '数据导入',
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  KEY idx_import_batches_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""


def content_hash(detail_url, content):
    raw = f"{(detail_url or '').strip()}|{(content or '').strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def column_exists(cursor, table, column):
    cursor.execute(
        "SELECT COUNT(*) FROM information_schema.columns "
        "WHERE table_schema = DATABASE() AND table_name = %s AND column_name = %s",
        (table, column),
    )
    return cursor.fetchone()[0] > 0


def index_exists(cursor, table, index_name):
    cursor.execute(
        "SELECT COUNT(*) FROM information_schema.statistics "
        "WHERE table_schema = DATABASE() AND table_name = %s AND index_name = %s",
        (table, index_name),
    )
    return cursor.fetchone()[0] > 0


def parse_time_value(value):
    """返回 (published_at 或 None, year_known)。"""
    if not value:
        return None, 0
    s = str(value).strip()
    # 完整日期：YYYY-MM-DD 或 YYYY/MM/DD
    for sep in ("-", "/"):
        parts = s.split(sep)
        if len(parts) == 3 and len(parts[0]) == 4:
            try:
                y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
                return f"{y:04d}-{m:02d}-{d:02d}", 1
            except ValueError:
                continue
    return None, 0


def main():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # 1) 补字段
        added = []
        for name, ddl in COLUMNS:
            if not column_exists(cursor, "cases", name):
                cursor.execute(f"ALTER TABLE cases ADD COLUMN `{name}` {ddl}")
                added.append(name)
        print(f"[字段] 新增：{added or '无（已存在）'}")

        # 2) 回填日期与年份可信度
        cursor.execute("SELECT id, time, published_at, year_known FROM cases")
        rows = cursor.fetchall()
        updated_date = 0
        for cid, time_value, published_at, year_known in rows:
            parsed, known = parse_time_value(time_value)
            # 已有人工/来源填写的完整日期则不覆盖
            if published_at and year_known == 1:
                continue
            if parsed:
                cursor.execute(
                    "UPDATE cases SET published_at = %s, year_known = 1 WHERE id = %s",
                    (parsed, cid),
                )
                updated_date += 1
            elif time_value and not year_known:
                cursor.execute(
                    "UPDATE cases SET year_known = 0 WHERE id = %s", (cid,)
                )
                updated_date += 1
        print(f"[日期] 回填 {updated_date} 条（仅月日的记录保留原值并标记年份未知）")

        # 3) 回填内容指纹
        cursor.execute(
            "SELECT COUNT(*) FROM cases WHERE content_hash IS NULL OR content_hash = ''"
        )
        need_hash = cursor.fetchone()[0]
        if need_hash:
            cursor.execute("SELECT id, detailUrl, content FROM cases WHERE content_hash IS NULL OR content_hash = ''")
            for cid, url, content in cursor.fetchall():
                cursor.execute(
                    "UPDATE cases SET content_hash = %s WHERE id = %s",
                    (content_hash(url, content), cid),
                )
        print(f"[指纹] 回填 {need_hash} 条")

        # 4) 索引
        created = []
        for name, ddl in INDEXES:
            if not index_exists(cursor, "cases", name):
                cursor.execute(ddl)
                created.append(name)
        print(f"[索引] 新建：{created or '无（已存在）'}")

        # 5) 导入批次表
        cursor.execute(IMPORT_BATCH_DDL)
        print("[表] import_batches 就绪")

        conn.commit()

        # 6) 迁移摘要
        cursor.execute("SELECT COUNT(*) FROM cases")
        total = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM cases WHERE year_known = 1")
        known = cursor.fetchone()[0]
        cursor.execute(
            "SELECT COUNT(*) FROM (SELECT content_hash FROM cases "
            "GROUP BY content_hash HAVING COUNT(*) > 1) t"
        )
        dup_groups = cursor.fetchone()[0]
        print(
            f"[摘要] 记录 {total} 条；年份可核实 {known} 条；"
            f"疑似重复分组 {dup_groups} 组"
        )
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    main()
