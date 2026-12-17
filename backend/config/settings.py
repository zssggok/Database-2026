"""Django 提供请求和会话，PyMySQL 负责原生 SQL，不启用 ORM 数据库后端。"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured("缺少 DJANGO_SECRET_KEY，请先运行 python scripts/bootstrap_env.py。")

debug_value = os.environ.get("DJANGO_DEBUG", "false").lower()
if debug_value not in {"true", "false"}:
    raise ImproperlyConfigured("DJANGO_DEBUG 只能为 true 或 false。")
DEBUG = debug_value == "true"
SHIYIN_PRIVATE_SITE = os.environ.get("SHIYIN_PRIVATE_SITE", "").lower() == "true"
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if host.strip()
]

INSTALLED_APPS = ["api.apps.ApiConfig"]
MIDDLEWARE = [
    "common.middleware.ApiResponseMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "common.middleware.PrivateSiteMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
TEMPLATES = []
APPEND_SLASH = False

DATABASES = {}
try:
    database_port = int(os.environ.get("DB_PORT", "3306"))
except ValueError:
    raise ImproperlyConfigured("DB_PORT 必须是有效端口号。") from None
if not 1 <= database_port <= 65535:
    raise ImproperlyConfigured("DB_PORT 必须在 1～65535 范围内。")
MYSQL_CONNECTION = {
    "host": os.environ.get("DB_HOST", "127.0.0.1"),
    "port": database_port,
    "database": os.environ.get("DB_NAME", "shiyin"),
    "user": os.environ.get("DB_USER", "shiyin_app"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "autocommit": True,
    "charset": "utf8mb4",
    "init_command": "SET time_zone = '+00:00'",
    "connect_timeout": 5,
    "read_timeout": 10,
    "write_timeout": 10,
}

LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True

RUNTIME_DIR = BASE_DIR / ".runtime"
MEDIA_ROOT = RUNTIME_DIR / "media"
MAX_AUDIO_BYTES = 50 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 64 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
SESSION_ENGINE = "django.contrib.sessions.backends.file"
SESSION_FILE_PATH = str(RUNTIME_DIR / "sessions")
Path(SESSION_FILE_PATH).mkdir(parents=True, exist_ok=True, mode=0o700)
SESSION_COOKIE_NAME = "sessionid"
SESSION_COOKIE_AGE = 24 * 60 * 60
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SAMESITE = "Lax"
# 未来认证层负责在成功认证后续期，不让匿名请求延长登录状态。
SESSION_SAVE_EVERY_REQUEST = False

CSRF_FAILURE_VIEW = "common.errors.csrf_failure"
CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
