import json
from datetime import datetime

from utils.db_config import get_db_connection


def _get_default_report_templates():
    """静态默认的统计类报告模板，用于首次初始化或数据库异常时回退。"""
    return [
        {
            "id": "tpl-stat-month",
            "name": "月度疾病统计报告",
            "type": "统计类",
            "scene": "用于展示某个月内各疾病类型、年龄段、科室就诊情况。",
            "version": "1.0",
            "status": "published",
            "updatedAt": "2025-12-01 10:20",
            "blocks": [
                {
                    "id": "b1",
                    "type": "text",
                    "config": {
                        "template": "本报告基于 {{startDate}} 至 {{endDate}} 期间的病例数据生成，仅供医疗决策与教学参考。"
                    },
                },
                {
                    "id": "b2",
                    "type": "kpi",
                    "config": {"source": "/getHomeData"},
                },
                {
                    "id": "b3",
                    "type": "chart",
                    "config": {
                        "chartType": "disease",
                        "desc": "主要疾病类型占比情况",
                    },
                },
                {
                    "id": "b4",
                    "type": "table",
                    "config": {
                        "source": "cases",
                        "fields": "type,gender,age,time,docHospital,department",
                    },
                },
            ],
            "versions": [
                {
                    "id": "v1",
                    "code": "V1.0",
                    "time": "2025-12-01",
                    "desc": "初始版本：包含概览说明、关键指标、疾病饼图与病例明细表。",
                }
            ],
        }
    ]


def ensure_report_template_tables():
    """初始化报告模板相关表，并写入默认统计类模板。"""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS report_templates (
              id VARCHAR(64) NOT NULL,
              name VARCHAR(255) NOT NULL,
              type VARCHAR(50) NOT NULL,
              scene VARCHAR(255) DEFAULT NULL,
              status VARCHAR(20) NOT NULL DEFAULT 'draft',
              version VARCHAR(20) NOT NULL DEFAULT '1.0',
              blocks_json JSON NOT NULL,
              versions_json JSON NULL,
              created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
              updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
              PRIMARY KEY (id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
        )

        # 如果表为空，插入默认模板
        cursor.execute("SELECT COUNT(*) FROM report_templates")
        count = cursor.fetchone()[0] or 0
        if count == 0:
            default_templates = _get_default_report_templates()
            for tpl in default_templates:
                blocks_json = json.dumps(tpl.get("blocks") or [], ensure_ascii=False)
                versions_json = json.dumps(tpl.get("versions") or [], ensure_ascii=False)
                cursor.execute(
                    """
                    INSERT INTO report_templates
                      (id, name, type, scene, status, version, blocks_json, versions_json)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        tpl.get("id"),
                        tpl.get("name"),
                        tpl.get("type"),
                        tpl.get("scene"),
                        tpl.get("status", "draft"),
                        tpl.get("version", "1.0"),
                        blocks_json,
                        versions_json,
                    ),
                )

        conn.commit()
    except Exception as e:
        print("[System] 初始化报告模板表失败:", e)
        if conn:
            conn.rollback()
    finally:
        try:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
        except Exception:
            pass


def get_report_templates():
    """从数据库 report_templates 读取模板列表；异常或空表时退回默认模板。"""
    conn = None
    cursor = None
    templates = []
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, name, type, scene, status, version, updated_at, blocks_json, versions_json "
            "FROM report_templates ORDER BY updated_at DESC"
        )
        rows = cursor.fetchall()
        for r in rows:
            blocks_raw = r[7]
            versions_raw = r[8]
            try:
                if isinstance(blocks_raw, str):
                    blocks = json.loads(blocks_raw)
                elif isinstance(blocks_raw, (bytes, bytearray)):
                    blocks = json.loads(blocks_raw.decode("utf-8"))
                else:
                    blocks = blocks_raw or []
            except Exception:
                blocks = []

            try:
                if isinstance(versions_raw, str):
                    versions = json.loads(versions_raw)
                elif isinstance(versions_raw, (bytes, bytearray)):
                    versions = json.loads(versions_raw.decode("utf-8"))
                else:
                    versions = versions_raw or []
            except Exception:
                versions = []

            updated_at = r[6]
            if isinstance(updated_at, datetime):
                updated_str = updated_at.strftime("%Y-%m-%d %H:%M")
            else:
                updated_str = str(updated_at) if updated_at is not None else ""

            templates.append(
                {
                    "id": r[0],
                    "name": r[1],
                    "type": r[2],
                    "scene": r[3] or "",
                    "status": r[4],
                    "version": r[5],
                    "updatedAt": updated_str,
                    "blocks": blocks,
                    "versions": versions,
                }
            )
    except Exception as e:
        print("加载报告模板失败，将使用内置默认模板。", e)
        templates = _get_default_report_templates()
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    if not templates:
        templates = _get_default_report_templates()

    return templates
