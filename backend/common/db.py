"""原生 MySQL 连接入口；不经过 Django ORM，也不维护隐式调用方事务。"""

import re
from contextlib import contextmanager

import pymysql
from django.conf import settings
from pymysql.constants.SERVER_STATUS import SERVER_STATUS_IN_TRANS


@contextmanager
def database_connection():
    connection = pymysql.connect(**settings.MYSQL_CONNECTION)
    try:
        yield connection
    finally:
        connection.close()


def _read_result_sets(cursor):
    """读完最终状态后才返回；后续结果中的错误必须继续向上传递。"""
    results = []
    while True:
        if cursor.description is not None:
            results.append(list(cursor.fetchall()))
        if not cursor.nextset():
            return results


def query_all(sql, params=()):
    """执行由后端代码提供的查询；用户输入只通过 params 绑定。"""
    with database_connection() as connection:
        with connection.cursor(pymysql.cursors.DictCursor) as cursor:
            cursor.execute(sql, params)
            results = _read_result_sets(cursor)
    if len(results) != 1:
        raise RuntimeError("普通查询必须返回一个结果集。")
    return results[0]


def query_one(sql, params=()):
    rows = query_all(sql, params)
    if len(rows) > 1:
        raise RuntimeError("单行查询意外返回多行。")
    return rows[0] if rows else None


def call_procedure(name, params=()):
    """过程名来自后端代码；参数绑定，结果集中不包含最终无列状态集。"""
    if not re.fullmatch(r"sp_[a-z][a-z0-9_]*", name):
        raise ValueError("不合法的存储过程名称。")
    with database_connection() as connection:
        if not connection.get_autocommit() or connection.server_status & SERVER_STATUS_IN_TRANS:
            raise RuntimeError("存储过程必须在自动提交开启、没有已有事务的连接上调用。")
        with connection.cursor(pymysql.cursors.DictCursor) as cursor:
            placeholders = ",".join(["%s"] * len(params))
            cursor.execute(f"CALL `{name}`({placeholders})", params)
            return _read_result_sets(cursor)
