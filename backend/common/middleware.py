import logging
from uuid import uuid4

from django.conf import settings
from pymysql import MySQLError

from api.accounts.services import require_user
from common.errors import ApiError, database_error
from common.responses import api_response

logger = logging.getLogger(__name__)


class PrivateSiteMiddleware:
    """Require an existing account for API access in a private deployment."""

    anonymous_paths = {
        "/api/v1/health",
        "/api/v1/auth/csrf",
        "/api/v1/auth/login",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info
        if settings.SHIYIN_PRIVATE_SITE and path.startswith("/api/v1/"):
            if path == "/api/v1/auth/register":
                return api_response(
                    request, code="PERMISSION_DENIED", message="自助注册未开放", status=403
                )
            if path not in self.anonymous_paths:
                try:
                    require_user(request)
                except ApiError as error:
                    return error.response(request)
                except MySQLError as error:
                    return database_error(error).response(request)
        return self.get_response(request)


class ApiResponseMiddleware:
    """在开发及正式环境都保留统一的 API 错误结构和请求标识。"""

    def __init__(self, get_response):
        self.get_response = get_response

    def process_exception(self, request, exception):
        if not request.path.startswith("/api/"):
            return None
        if isinstance(exception, ApiError):
            return exception.response(request)
        if isinstance(exception, MySQLError):
            number = (
                exception.args[0] if exception.args and type(exception.args[0]) is int else None
            )
            logger.error(
                "Database operation failed: errno=%s request_id=%s", number, request.request_id
            )
            return database_error(exception).response(request)
        return None

    def __call__(self, request):
        request.request_id = uuid4().hex
        if request.path == "/api/v1/tracks" and request.method == "POST":
            length = request.META.get("CONTENT_LENGTH", "0") or "0"
            if length.isdigit() and int(length) > settings.MAX_AUDIO_BYTES + 65536:
                return api_response(
                    request, code="PAYLOAD_TOO_LARGE", message="请求内容过大", status=413
                )
        response = self.get_response(request)
        if request.path.startswith("/api/"):
            if response.status_code >= 400 and not response.get("Content-Type", "").startswith(
                "application/json"
            ):
                errors = {
                    400: ("VALIDATION_ERROR", "请求不合法"),
                    403: ("PERMISSION_DENIED", "没有操作权限"),
                    404: ("NOT_FOUND", "资源不存在"),
                    405: ("METHOD_NOT_ALLOWED", "请求方法不支持"),
                    413: ("PAYLOAD_TOO_LARGE", "请求内容过大"),
                    415: ("UNSUPPORTED_MEDIA_TYPE", "不支持的内容类型"),
                }
                code, message = errors.get(response.status_code, ("INTERNAL_ERROR", "服务暂时出错"))
                original_response = response
                response = api_response(
                    request, code=code, message=message, status=response.status_code
                )
                for header in ("Allow", "Retry-After", "Content-Range"):
                    if header in original_response:
                        response[header] = original_response[header]
                original_response.close()
            response["X-Request-ID"] = request.request_id
        return response
