"""会话仓储的数据库适配层；所有连接均限定在中医课程库。"""
from pymysql.cursors import Cursor
from medical_app.common.db import connect


def get_db_connection():
    connection = connect()
    connection.cursorclass = Cursor
    return connection
