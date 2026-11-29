from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.middleware.csrf import get_token, rotate_token
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from api.accounts import queries, services
from common.db import call_procedure
from common.errors import ApiError
from common.resources import identifier, not_found
from common.responses import api_response
from common.validation import email_field, read_json, text_field, username_field


@require_GET
def csrf(request):
    return api_response(request, data={"csrf_token": get_token(request)})


@require_POST
def register(request):
    payload = read_json(
        request,
        allowed={"username", "email", "password", "nickname"},
        required={"username", "email", "password"},
    )
    username = username_field(payload)
    email = email_field(payload)
    password = text_field(payload, "password", minimum=8, maximum=128, strip=False)
    nickname = text_field(payload, "nickname", maximum=50, nullable=True)
    user = services.register_user(username, email, password, nickname)
    return api_response(request, data={"user": services.serialize_user(user)}, status=201)


@require_POST
def login(request):
    payload = read_json(
        request, allowed={"username", "password"}, required={"username", "password"}
    )
    username = username_field(payload)
    password = text_field(payload, "password", maximum=128, strip=False)
    user = services.authenticate(username, password)
    # 验密成功前不改变原会话；成功后撤销旧会话并创建新的标识。
    request.session.flush()
    request.session["user_id"] = user["id"]
    request.session.set_expiry(settings.SESSION_COOKIE_AGE)
    rotate_token(request)
    return api_response(
        request, data={"user": services.serialize_user(user), "csrf_token": get_token(request)}
    )


@require_POST
def logout(request):
    read_json(request, allowed=set(), allow_empty=True)
    request.session.flush()
    rotate_token(request)
    return api_response(request, data={"csrf_token": get_token(request)})


@require_http_methods(["GET", "DELETE"])
def me(request):
    user = services.require_user(request)
    if request.method == "DELETE":
        payload = read_json(request, allowed={"current_password"}, required={"current_password"})
        password = text_field(payload, "current_password", maximum=128, strip=False)
        record = queries.find_login_user(user["username"])
        if record is None or not check_password(password, record["user_password_hash"]):
            raise ApiError("INVALID_CREDENTIALS", "用户名或密码错误", 401)
        call_procedure("sp_delete_my_account", [user["id"]])
        request.session.flush()
        rotate_token(request)
        return api_response(request)
    return api_response(request, data={"user": services.serialize_user(user)})


@require_http_methods(["PUT"])
def profile(request):
    user = services.require_user(request)
    payload = read_json(request, allowed={"nickname", "bio"}, required={"nickname", "bio"})
    nickname = text_field(payload, "nickname", maximum=50, nullable=True)
    bio = text_field(payload, "bio", maximum=2000, nullable=True)
    call_procedure("sp_edit_user_profile", [user["id"], nickname, bio])
    updated = queries.find_user(user["id"])
    if updated is None:
        request.session.flush()
        raise ApiError("AUTH_REQUIRED", "请重新登录", 401)
    return api_response(request, data={"user": services.serialize_user(updated)})


@require_http_methods(["PUT"])
def grant_role(request, user_id):
    actor = services.require_admin(request)
    identifier(user_id, "user_id")
    payload = read_json(request, allowed={"role"}, required={"role"})
    if payload["role"] != "admin":
        raise ApiError(
            "VALIDATION_ERROR",
            "只支持授予管理员角色",
            errors=[{"field": "role", "code": "INVALID", "message": "只支持 admin"}],
        )
    if queries.find_user(user_id) is None:
        raise not_found()
    call_procedure("sp_grant_admin", [actor["id"], user_id])
    if queries.find_user(user_id) is None:
        raise not_found()
    return api_response(request, data={"id": user_id, "role": "admin"})
