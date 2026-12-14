"""All course connections use an explicit, separate schema."""

import os
import re
from .paths import ROOT

import pymysql
from dotenv import load_dotenv
from pymysql.cursors import DictCursor

load_dotenv(ROOT / ".env.tcm")
COURSE_TABLES = {"tcm_state", "tcm_batches", "tcm_records", "tcm_settings"}
ASSISTANT_TABLES = {"assistant_conversations", "assistant_turns", "flyway_schema_history"}


# 在建表和查询前限定课程库名称，降低误用其他业务库的风险。
def database():
    name = os.getenv("TCM_DB_NAME", "medical_tcm_course")
    if not re.fullmatch(r"medical_tcm_[a-z0-9_]{1,45}", name):
        raise RuntimeError("TCM_DB_NAME 必须以 medical_tcm_ 开头")
    return name


# 初始化连接允许先建库，普通查询则在连接时选定课程库。
def connect(*, setup=False):
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["TCM_DB_USER"],
        password=os.environ["TCM_DB_PASSWORD"],
        database=None if setup else database(),
        charset="utf8mb4",
        cursorclass=DictCursor,
        init_command="SET time_zone = '+08:00'",
    )


# 只在课程表与助手表的范围内补齐结构，发现无关表便停止初始化。
def install():
    name = database()
    with connect(setup=True) as c, c.cursor() as q:
        q.execute(f"CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4")
        c.select_db(name)
        q.execute("SHOW TABLES")
        tables = {next(iter(t.values())) for t in q}
        if tables - (COURSE_TABLES | ASSISTANT_TABLES):
            raise RuntimeError("请使用独立的空课程库")
        q.execute("""CREATE TABLE IF NOT EXISTS tcm_state (
            id INT PRIMARY KEY, digest CHAR(64), pool_line INT NOT NULL DEFAULT 0,
            pool_offset BIGINT NOT NULL DEFAULT 0, enabled BOOLEAN NOT NULL DEFAULT FALSE,
            scheduler_seen DATETIME, failed BOOLEAN NOT NULL DEFAULT FALSE
        ) ENGINE=InnoDB""")
        q.execute("""CREATE TABLE IF NOT EXISTS tcm_batches (
            id INT AUTO_INCREMENT PRIMARY KEY, request_id VARCHAR(64) UNIQUE,
            method VARCHAR(16) NOT NULL, added INT NOT NULL, total INT NOT NULL,
            completed_at DATETIME NOT NULL, source_code VARCHAR(64) NOT NULL
        ) ENGINE=InnoDB""")
        q.execute("""CREATE TABLE IF NOT EXISTS tcm_records (
            seq INT AUTO_INCREMENT PRIMARY KEY, uid VARCHAR(80) NOT NULL UNIQUE,
            batch_id INT NOT NULL, projection JSON NOT NULL, raw_record JSON NOT NULL,
            KEY batch_seq (batch_id,seq), FOREIGN KEY (batch_id) REFERENCES tcm_batches(id)
        ) ENGINE=InnoDB""")
        q.execute("""CREATE TABLE IF NOT EXISTS tcm_settings (
            id INT PRIMARY KEY,
            interval_minutes INT NOT NULL DEFAULT 5,
            batch_min INT NOT NULL DEFAULT 320,
            batch_max INT NOT NULL DEFAULT 880
        ) ENGINE=InnoDB""")
        q.execute("INSERT IGNORE INTO tcm_state(id) VALUES (1)")
        q.execute("INSERT IGNORE INTO tcm_settings(id) VALUES (1)")
        c.commit()
