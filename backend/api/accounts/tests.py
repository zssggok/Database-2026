import json
from unittest.mock import patch

from django.test import Client, SimpleTestCase


class AccountValidationTests(SimpleTestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        response = self.client.get("/api/v1/auth/csrf")
        self.token = response.json()["data"]["csrf_token"]

    def post(self, body, content_type="application/json"):
        return self.client.post(
            "/api/v1/auth/register",
            body,
            content_type=content_type,
            HTTP_X_CSRFTOKEN=self.token,
        )

    def test_csrf_endpoint_sets_cookie_and_requires_no_database(self):
        self.assertIn("csrftoken", self.client.cookies)
        self.assertNotIn("sessionid", self.client.cookies)

    def test_invalid_payloads_are_rejected_before_database_access(self):
        valid = {"username": "alice", "email": "alice@example.com", "password": "example-for-tests"}
        cases = [
            ("{", "INVALID_JSON"),
            ('{"username":"alice","username":"bob"}', "VALIDATION_ERROR"),
            ("[]", "VALIDATION_ERROR"),
            ("NaN", "INVALID_JSON"),
            (json.dumps({**valid, "role": "admin"}), "VALIDATION_ERROR"),
            (json.dumps({**valid, "username": "too_long"}), "VALIDATION_ERROR"),
            (json.dumps({**valid, "username": "a b"}), "VALIDATION_ERROR"),
            (json.dumps({**valid, "email": False}), "VALIDATION_ERROR"),
            (json.dumps({**valid, "password": "short"}), "VALIDATION_ERROR"),
            (json.dumps({**valid, "password": "\ud800abcdefgh"}), "VALIDATION_ERROR"),
            (json.dumps({**valid, "nickname": "x" * 51}), "VALIDATION_ERROR"),
        ]
        with patch("common.db.pymysql.connect", side_effect=AssertionError("Unexpected DB access")):
            for body, expected in cases:
                with self.subTest(body=body):
                    response = self.post(body)
                    self.assertEqual(response.status_code, 400)
                    self.assertEqual(response.json()["code"], expected)

    def test_media_type_and_size_limits(self):
        response = self.post("{}", "text/plain")
        self.assertEqual(response.status_code, 415)
        response = self.post('"' + "x" * 17000 + '"')
        self.assertEqual(response.status_code, 413)

    def test_parsed_form_is_rejected_and_bodyless_logout_is_supported(self):
        response = self.client.post(
            "/api/v1/auth/logout", {"unexpected": "value"}, HTTP_X_CSRFTOKEN=self.token
        )
        self.assertEqual(response.status_code, 415)
        response = self.client.generic("POST", "/api/v1/auth/logout", HTTP_X_CSRFTOKEN=self.token)
        self.assertEqual(response.status_code, 200)

    def test_anonymous_me_and_repeated_logout_need_no_database(self):
        with patch("common.db.pymysql.connect", side_effect=AssertionError("Unexpected DB access")):
            response = self.client.get("/api/v1/me")
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json()["code"], "AUTH_REQUIRED")
            for _ in range(2):
                response = self.client.post(
                    "/api/v1/auth/logout",
                    data=b"",
                    content_type="application/json",
                    HTTP_X_CSRFTOKEN=self.token,
                )
                self.assertEqual(response.status_code, 200)
                self.token = response.json()["data"]["csrf_token"]
