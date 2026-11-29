from unittest.mock import patch

from django.test import SimpleTestCase
from pymysql import OperationalError

from common.db import call_procedure, query_one


class ResultCursor:
    def __init__(self, result_sets):
        self.result_sets = result_sets
        self.index = 0
        self.executed = None
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True

    @property
    def description(self):
        return None if self.result_sets[self.index] is None else (("column",),)

    def execute(self, sql, params):
        self.executed = (sql, params)

    def fetchall(self):
        return self.result_sets[self.index]

    def nextset(self):
        self.index += 1
        if self.index >= len(self.result_sets):
            return None
        if isinstance(self.result_sets[self.index], Exception):
            raise self.result_sets[self.index]
        return True


class ResultConnection:
    server_status = 0

    def __init__(self, result_sets):
        self.result_cursor = ResultCursor(result_sets)
        self.closed = False

    def cursor(self, cursor_class):
        return self.result_cursor

    def get_autocommit(self):
        return True

    def close(self):
        self.closed = True


class SqlCallTests(SimpleTestCase):
    def test_empty_select_is_preserved_and_final_status_is_consumed(self):
        connection = ResultConnection([[{"id": 1}], [], None])
        with patch("common.db.pymysql.connect", return_value=connection):
            results = call_procedure("sp_example", ["x' OR 1=1 --"])
        self.assertEqual(results, [[{"id": 1}], []])
        self.assertEqual(connection.result_cursor.index, 3)
        self.assertEqual(
            connection.result_cursor.executed,
            ("CALL `sp_example`(%s)", ["x' OR 1=1 --"]),
        )
        self.assertTrue(connection.closed)

    def test_error_after_first_result_is_not_reported_as_success(self):
        connection = ResultConnection([[{"user_id": 1}], OperationalError(2013, "late failure")])
        with patch("common.db.pymysql.connect", return_value=connection):
            with self.assertRaises(OperationalError):
                call_procedure("sp_example")
        self.assertTrue(connection.closed)

    def test_untrusted_procedure_name_is_rejected_before_connecting(self):
        with patch("common.db.pymysql.connect") as connect:
            with self.assertRaises(ValueError):
                call_procedure("sp_example; DROP TABLE users")
        connect.assert_not_called()

    def test_active_transaction_is_rejected_and_connection_closed(self):
        connection = ResultConnection([None])
        connection.server_status = 1
        with patch("common.db.pymysql.connect", return_value=connection):
            with self.assertRaises(RuntimeError):
                call_procedure("sp_example")
        self.assertIsNone(connection.result_cursor.executed)
        self.assertTrue(connection.closed)

    def test_single_row_query_rejects_unexpected_multiple_rows(self):
        connection = ResultConnection([[{"id": 1}, {"id": 2}]])
        with patch("common.db.pymysql.connect", return_value=connection):
            with self.assertRaises(RuntimeError):
                query_one("SELECT user_id AS id FROM users")
        self.assertTrue(connection.closed)
