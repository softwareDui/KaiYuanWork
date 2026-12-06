"""Provision a local course-only MySQL login once; never overwrite credentials."""

from getpass import getpass
import os
from pathlib import Path
import secrets

import pymysql
from dotenv import load_dotenv

root = Path(__file__).resolve().parents[1]
load_dotenv(root / ".env")
config = root / ".env.tcm"
if config.exists():
    raise SystemExit("已有 .env.tcm，未修改")
port = int(os.getenv("DB_PORT", "3306"))
password = secrets.token_urlsafe(30) + "9Az!"
user = "tcm_" + secrets.token_hex(5)
with (
    pymysql.connect(
        host="127.0.0.1",
        port=port,
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD") or getpass("本机 MySQL 管理员密码 "),
        autocommit=True,
    ) as c,
    c.cursor() as q,
):
    q.execute("CREATE DATABASE IF NOT EXISTS medical_tcm_course CHARACTER SET utf8mb4")
    q.execute("CREATE USER %s@'localhost' IDENTIFIED BY %s", (user, password))
    q.execute("SELECT @@partial_revokes")
    schema = "medical_tcm_course" if q.fetchone()[0] else r"medical\_tcm\_course"
    q.execute(
        f"GRANT SELECT, INSERT, UPDATE, CREATE, REFERENCES ON `{schema}`.* TO %s@'localhost'", (user,)
    )
    with config.open("x", encoding="utf-8") as f:
        f.write(
            f"DB_HOST=127.0.0.1\nDB_PORT={port}\nTCM_DB_NAME=medical_tcm_course\n"
            f"TCM_DB_USER={user}\nTCM_DB_PASSWORD={password}\n"
        )
print("课程库及本机账号已配置")
