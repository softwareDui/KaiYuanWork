"""医案读取。每次查询独立管理连接，分块迭代期间保持游标打开。"""
from pymysql.cursors import SSDictCursor

from . import tcm_query as query
from .db import connect


def batches():
    with connect() as c, c.cursor() as q:
        q.execute("SELECT * FROM tcm_batches ORDER BY id DESC")
        return q.fetchall()


def find(uid, version):
    with connect() as c, c.cursor() as q:
        q.execute(
            f"SELECT {query.COLUMNS},raw_record FROM tcm_records WHERE uid=%s AND batch_id<=%s",
            (uid, version),
        )
        return q.fetchone()


def chunks(selection, *, limit=None):
    where, args = selection
    with connect() as c, c.cursor(SSDictCursor) as q:
        sql = f"SELECT {query.COLUMNS} FROM tcm_records WHERE {where} ORDER BY seq DESC"
        if limit is not None:
            sql += " LIMIT %s"
            args = (*args, limit)
        q.execute(sql, args)
        while rows := q.fetchmany(500):
            yield [query.record(row) for row in rows]
