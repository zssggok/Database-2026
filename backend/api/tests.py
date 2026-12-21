from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, SimpleTestCase, override_settings
from pymysql import OperationalError

from common.sql_scripts import split_install_script


class ApiFoundationTests(SimpleTestCase):
    @override_settings(SHIYIN_PRIVATE_SITE=True)
    def test_private_site_protects_catalog_and_audio(self):
        for path in ("/tracks", "/tracks/1/audio", "/albums", "/playlists/hot", "/me"):
            with self.subTest(path=path):
                response = self.client.get("/api/v1" + path)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["code"], "AUTH_REQUIRED")
        self.assertEqual(self.client.get("/api/v1/auth/csrf").status_code, 200)

    @override_settings(SHIYIN_PRIVATE_SITE=True)
    def test_registration_is_open_and_does_not_create_a_session(self):
        payload = {"username": "member", "email": "member@example.test", "password": "example-pass"}
        url = "/api/v1/auth/register"

        def post(body):
            return self.client.post(url, body, content_type="application/json")

        with (
            patch("api.accounts.services.register_user", return_value={}) as register,
            patch("api.accounts.services.serialize_user", return_value={"role": "user"}),
        ):
            self.assertEqual(post(payload).status_code, 201)
            register.assert_called_once_with("member", "member@example.test", "example-pass", None)
        self.assertEqual(self.client.get("/api/v1/tracks").status_code, 401)
        response = Client(enforce_csrf_checks=True).post(
            url, payload, content_type="application/json"
        )
        self.assertEqual(response.json()["code"], "CSRF_FAILED")

    def test_health_works_without_database_access(self):
        response = self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["data"], {"status": "ok"})
        self.assertEqual(set(body), {"code", "message", "data", "errors", "request_id"})
        self.assertEqual(body["request_id"], response["X-Request-ID"])
        self.assertEqual(len(body["request_id"]), 32)

    @override_settings(DEBUG=True)
    def test_unknown_api_is_json_even_in_debug_mode(self):
        response = self.client.get("/api/v1/missing")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["code"], "NOT_FOUND")

    def test_trailing_slash_is_not_redirected(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 404)

    def test_method_error_preserves_allow_header(self):
        response = self.client.post("/api/v1/health")
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.json()["code"], "METHOD_NOT_ALLOWED")
        self.assertEqual(response["Allow"], "GET")

    def test_csrf_failure_uses_contract(self):
        response = Client(enforce_csrf_checks=True).post("/api/v1/health")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "CSRF_FAILED")

    def test_database_failure_does_not_expose_driver_error(self):
        output = StringIO()
        with patch(
            "common.db.pymysql.connect",
            side_effect=OperationalError("sensitive-driver-details"),
        ):
            with self.assertRaises(CommandError) as caught:
                call_command("check_database", stdout=output)
        self.assertNotIn("sensitive-driver-details", str(caught.exception))


class InstallScriptTests(SimpleTestCase):
    def test_procedure_body_is_not_split_on_internal_semicolons(self):
        script = """USE shiyin;
DELIMITER $$
CREATE PROCEDURE example()
BEGIN
    SELECT 1;
    SELECT 2;
END$$
DELIMITER ;
SELECT 3;
"""
        statements = list(split_install_script(script))
        self.assertEqual(len(statements), 3)
        self.assertIn("SELECT 1;\n    SELECT 2;", statements[1])
        self.assertTrue(statements[1].endswith("END"))
        self.assertEqual(statements[2], "SELECT 3")

    def test_incomplete_statement_is_rejected_before_install(self):
        with self.assertRaises(ValueError):
            list(split_install_script("CREATE TABLE unfinished (id INT)"))

    def test_mid_statement_delimiter_change_is_rejected(self):
        with self.assertRaises(ValueError):
            list(split_install_script("SELECT 1\nDELIMITER $$"))
