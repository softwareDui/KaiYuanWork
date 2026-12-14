"""医案读取。每次查询独立管理连接，分块迭代期间保持游标打开。"""
from pymysql.cursors import SSDictCursor

from medical_app.cases import query
from medical_app.common.db import connect


def batches():
    with connect() as c, c.cursor() as q:
        q.execute("SELECT * FROM tcm_batches ORDER BY id DESC")
        return q.fetchall()


def find(uid, version):
    with connect() as c, c.cursor() as q:
        # 在查询内同时限制医案编号和版本，阻止历史页取到后续批次的详情。
        q.execute(
            f"SELECT {query.COLUMNS},raw_record FROM tcm_records WHERE uid=%s AND batch_id<=%s",
            (uid, version),
        )
        return q.fetchone()


def chunks(selection, *, limit=None):
    """生成器分块读取，调用方消费完毕后才关闭连接。最终文件仍可能占用内存。"""
    where, args = selection
    # 使用流式游标按块读取，避免驱动先把整个结果集缓存在客户端。
    with connect() as c, c.cursor(SSDictCursor) as q:
        sql = f"SELECT {query.COLUMNS} FROM tcm_records WHERE {where} ORDER BY seq DESC"
        if limit is not None:
            sql += " LIMIT %s"
            args = (*args, limit)
        q.execute(sql, args)
        # 每次取 500 行控制读取内存，和最终文件允许导出的条数无关。
        while rows := q.fetchmany(500):
            yield [query.record(row) for row in rows]
