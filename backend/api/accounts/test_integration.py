"""显式启用的真实 MySQL 测试，使用随机独立库和独立应用账号，结束后清理。"""

import json
import os
import secrets
import unittest
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

import pymysql
from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.contrib.sessions.backends.file import SessionStore
from django.core.management import call_command
from django.test import Client, SimpleTestCase, override_settings
from dotenv import dotenv_values

from common.db import call_procedure


@unittest.skipUnless(
    os.environ.get("SHIYIN_INTEGRATION_TESTS") == "1", "需显式启用独立 MySQL 集成测试"
)
class DatabaseIntegrationCase(SimpleTestCase):
    password = " test'password-123 "

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        admin_file = Path(
            os.environ.get("SHIYIN_TEST_ADMIN_FILE") or Path(settings.BASE_DIR) / ".env.admin"
        )
        if not admin_file.exists():
            raise RuntimeError("集成测试需要本地 .env.admin 管理配置，不会使用开发库执行写测试。")
        config = dotenv_values(admin_file)
        cls.database = "shiyin_test_" + uuid4().hex[:16]
        cls.test_user = "st_" + uuid4().hex[:16]
        cls.account_host = os.environ.get("SHIYIN_TEST_ACCOUNT_HOST", "127.0.0.1")
        cls.admin = None
        cls.config_override = None
        cls.session_path_override = None
        cls.sessions = TemporaryDirectory(prefix="shiyin-test-sessions-")
        admin_options = {
            "host": config["DB_HOST"],
            "port": int(config.get("DB_PORT", "3306")),
            "user": config["DB_USER"],
            "password": config.get("DB_PASSWORD", ""),
            "charset": "utf8mb4",
            "autocommit": True,
            "connect_timeout": 5,
            "read_timeout": 10,
            "init_command": "SET time_zone = '+00:00'",
        }
        try:
            cls.admin = pymysql.connect(**admin_options)
            with override_settings(MYSQL_CONNECTION={**admin_options, "database": cls.database}):
                call_command("init_database", stdout=StringIO())
            password = "Aa1!" + secrets.token_urlsafe(32)
            with cls.admin.cursor() as cursor:
                cursor.execute(
                    "CREATE USER %s@%s IDENTIFIED BY %s",
                    [cls.test_user, cls.account_host, password],
                )
                cursor.execute(
                    f"GRANT SELECT, EXECUTE ON `{cls.database}`.* TO %s@%s",
                    [cls.test_user, cls.account_host],
                )
            cls.config_override = override_settings(
                MYSQL_CONNECTION={
                    **admin_options,
                    "database": cls.database,
                    "host": "127.0.0.1",
                    "user": cls.test_user,
                    "password": password,
                },
                SESSION_FILE_PATH=cls.sessions.name,
                MEDIA_ROOT=Path(cls.sessions.name) / "media",
            )
            cls.config_override.enable()
            # Django文件会话后端缓存目录；各测试类必须显式隔离并恢复该缓存。
            cls.session_path_override = patch.object(
                SessionStore, "_storage_path", cls.sessions.name, create=True
            )
            cls.session_path_override.start()
        except Exception:
            cls.clean_up()
            raise

    @classmethod
    def clean_up(cls):
        if cls.session_path_override is not None:
            cls.session_path_override.stop()
        if cls.config_override is not None:
            cls.config_override.disable()
        try:
            if cls.admin is not None:
                with cls.admin.cursor() as cursor:
                    # 名称由本次测试随机生成，不接收请求或配置中的库名。
                    cursor.execute(f"DROP DATABASE IF EXISTS `{cls.database}`")
                    cursor.execute("DROP USER IF EXISTS %s@%s", [cls.test_user, cls.account_host])
        finally:
            if cls.admin is not None:
                cls.admin.close()
            cls.sessions.cleanup()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.clean_up()
        finally:
            super().tearDownClass()

    def setUp(self):
        with self.admin.cursor() as cursor:
            cursor.execute(f"DELETE FROM `{self.database}`.users")
        self.client = Client(enforce_csrf_checks=True)
        self.token = self.client.get("/api/v1/auth/csrf").json()["data"]["csrf_token"]

    def post(self, path, payload=None):
        kwargs = {"HTTP_X_CSRFTOKEN": self.token, "data": b"", "content_type": "application/json"}
        if payload is not None:
            kwargs.update(data=json.dumps(payload), content_type="application/json")
        response = self.client.post("/api/v1" + path, **kwargs)
        body = response.json()
        if response.status_code < 400 and isinstance(body["data"], dict):
            self.token = body["data"].get("csrf_token", self.token)
        return response

    def register(self, username="alice", email="Alice@Example.com"):
        return self.post(
            "/auth/register",
            {
                "username": username,
                "email": email,
                "password": self.password,
            },
        )

    def login(self, username="alice", password=None):
        return self.post(
            "/auth/login",
            {
                "username": username,
                "password": self.password if password is None else password,
            },
        )


class AccountIntegrationTests(DatabaseIntegrationCase):
    def test_registration_login_me_logout_and_old_cookie_invalidation(self):
        self.assertEqual(self.client.get("/api/v1/me").status_code, 401)
        response = self.register()
        self.assertEqual(response.status_code, 201)
        user = response.json()["data"]["user"]
        self.assertEqual(
            set(user),
            {"id", "username", "email", "nickname", "bio", "role", "created_at", "updated_at"},
        )
        self.assertEqual(user["email"], "alice@example.com")
        self.assertEqual(user["role"], "user")
        self.assertTrue(user["created_at"].endswith("+00:00"))
        self.assertEqual(self.client.get("/api/v1/me").status_code, 401)
        with self.admin.cursor() as cursor:
            cursor.execute(
                f"SELECT user_password_hash FROM `{self.database}`.users WHERE user_id=%s",
                [user["id"]],
            )
            stored_hash = cursor.fetchone()[0]
        self.assertTrue(check_password(self.password, stored_hash))
        self.previous_csrf = self.token
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.cookies["sessionid"]["httponly"])
        old_cookie = self.client.cookies["sessionid"].value
        self.assertEqual(self.client.get("/api/v1/me").json()["data"]["user"]["id"], user["id"])
        response = self.client.post(
            "/api/v1/auth/logout",
            data=b"",
            content_type="application/json",
            HTTP_X_CSRFTOKEN=self.previous_csrf,
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "CSRF_FAILED")
        self.assertEqual(self.post("/auth/logout").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/me").status_code, 401)
        another_client = Client()
        another_client.cookies["sessionid"] = old_cookie
        self.assertEqual(another_client.get("/api/v1/me").status_code, 401)

    def test_unique_constraints_follow_database_collation_and_normalized_email(self):
        self.assertEqual(self.register().status_code, 201)
        response = self.register("ALICE", "different@example.com")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["code"], "USERNAME_EXISTS")
        response = self.register("other", "ALICE@EXAMPLE.COM")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["code"], "EMAIL_EXISTS")

    def test_apostrophes_are_bound_and_password_spaces_are_preserved(self):
        self.assertEqual(self.register("o'neal").status_code, 201)
        self.assertEqual(self.login("o'neal", self.password.strip()).status_code, 401)
        self.assertEqual(self.login("o'neal").status_code, 200)

    def test_wrong_credentials_do_not_replace_existing_session(self):
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.login().status_code, 200)
        cookie = self.client.cookies["sessionid"].value
        for username in ("alice", "missing"):
            response = self.login(username, "wrong-password")
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json()["code"], "INVALID_CREDENTIALS")
        self.assertEqual(self.client.cookies["sessionid"].value, cookie)
        self.assertEqual(self.client.get("/api/v1/me").status_code, 200)

    def test_current_role_and_deleted_account_are_read_from_database(self):
        user_id = self.register().json()["data"]["user"]["id"]
        self.assertEqual(self.login().status_code, 200)
        with self.admin.cursor() as cursor:
            cursor.execute(
                f"UPDATE `{self.database}`.users SET user_role='admin' WHERE user_id=%s", [user_id]
            )
        response = self.client.get("/api/v1/me")
        self.assertEqual(response.json()["data"]["user"]["role"], "admin")
        with self.admin.cursor() as cursor:
            cursor.execute(f"DELETE FROM `{self.database}`.users WHERE user_id=%s", [user_id])
        response = self.client.get("/api/v1/me")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "AUTH_REQUIRED")

    def test_login_invalidates_preexisting_session(self):
        self.assertEqual(self.register().status_code, 201)
        session = SessionStore()
        session["untrusted"] = "discard"
        session.save()
        old_key = session.session_key
        self.client.cookies["sessionid"] = old_key
        self.assertEqual(self.login().status_code, 200)
        self.assertNotEqual(self.client.cookies["sessionid"].value, old_key)
        self.assertFalse(SessionStore().exists(old_key))

    def test_database_outage_is_503_and_logout_remains_available(self):
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.login().status_code, 200)
        with patch(
            "common.db.pymysql.connect",
            side_effect=pymysql.OperationalError(2003, "private-driver-details"),
        ):
            response = self.client.get("/api/v1/me")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["code"], "SERVICE_UNAVAILABLE")
            self.assertNotIn("private-driver-details", response.content.decode())
            self.assertEqual(self.post("/auth/logout").status_code, 200)

    def test_session_renews_for_one_day_and_expired_session_is_rejected(self):
        self.assertEqual(self.register().status_code, 201)
        self.assertEqual(self.login().status_code, 200)
        response = self.client.get("/api/v1/me")
        self.assertEqual(int(response.cookies["sessionid"]["max-age"]), 86400)
        session = SessionStore(self.client.cookies["sessionid"].value)
        session.set_expiry(-1)
        session.save()
        response = self.client.get("/api/v1/me")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "AUTH_REQUIRED")

    def test_actual_call_results_and_late_signal(self):
        with self.admin.cursor() as cursor:
            cursor.execute(f"""CREATE PROCEDURE `{self.database}`.sp_test_results()
                BEGIN SELECT 1 AS first; SELECT 2 AS second; END""")
            cursor.execute(f"""CREATE PROCEDURE `{self.database}`.sp_test_late_failure()
                BEGIN SELECT 123 AS user_id;
                SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='test-only delayed failure'; END""")
        self.assertEqual(call_procedure("sp_test_results"), [[{"first": 1}], [{"second": 2}]])
        with self.assertRaises(pymysql.MySQLError) as caught:
            call_procedure("sp_test_late_failure")
        self.assertEqual(caught.exception.args[0], 1644)
