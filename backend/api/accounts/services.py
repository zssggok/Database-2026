from datetime import timezone

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from pymysql import IntegrityError

from api.accounts import queries
from common.errors import ApiError


def serialize_user(user):
    result = {
        field: user[field] for field in ("id", "username", "email", "nickname", "bio", "role")
    }
    for field in ("created_at", "updated_at"):
        value = user[field]
        # 应用连接已强制 UTC，数据库 DATETIME 从该会话读取后按 UTC 解释。
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        result[field] = value.astimezone(timezone.utc).isoformat()
    return result


def register_user(username, email, password, nickname):
    try:
        user_id = queries.create_user(username, email, make_password(password), nickname)
    except IntegrityError as exc:
        if not exc.args or exc.args[0] != 1062:
            raise
        if queries.username_exists(username):
            raise ApiError("USERNAME_EXISTS", "用户名已存在", 409) from None
        if queries.email_exists(email):
            raise ApiError("EMAIL_EXISTS", "邮箱已存在", 409) from None
        raise ApiError("INVALID_STATE", "账号数据已变化，请刷新后重试", 409) from None
    user = queries.find_user(user_id)
    if user is None:
        raise ApiError("INVALID_STATE", "账号状态已变化，请重新登录", 409)
    return user


def authenticate(username, password):
    record = queries.find_login_user(username)
    if record is None:
        # 与密码错误一样执行哈希计算，避免不存在账号直接快速返回。
        make_password(password)
        raise ApiError("INVALID_CREDENTIALS", "用户名或密码错误", 401)
    if not check_password(password, record["user_password_hash"]):
        raise ApiError("INVALID_CREDENTIALS", "用户名或密码错误", 401)
    user = queries.find_user(record["user_id"])
    if user is None:
        raise ApiError("INVALID_CREDENTIALS", "用户名或密码错误", 401)
    return user


def require_user(request):
    if hasattr(request, "_shiyin_authenticated_user"):
        return request._shiyin_authenticated_user
    user_id = request.session.get("user_id")
    if type(user_id) is not int or not 1 <= user_id <= 2147483647:
        if request.session.session_key:
            request.session.flush()
        raise ApiError("AUTH_REQUIRED", "请先登录", 401)
    user = queries.find_user(user_id)
    if user is None:
        request.session.flush()
        raise ApiError("AUTH_REQUIRED", "账号已失效，请重新登录", 401)
    request.session.set_expiry(settings.SESSION_COOKIE_AGE)
    request._shiyin_authenticated_user = user
    return user


def optional_user(request):
    return require_user(request) if request.session.get("user_id") is not None else None


def require_admin(request):
    user = require_user(request)
    if user["role"] != "admin":
        raise ApiError("PERMISSION_DENIED", "需要管理员权限", 403)
    return user
