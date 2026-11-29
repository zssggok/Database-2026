import json
import unicodedata

from django.core.exceptions import RequestDataTooBig, ValidationError
from django.core.validators import validate_email

from common.errors import ApiError, validation_error

MAX_JSON_BYTES = 16 * 1024


class DuplicateKey(ValueError):
    pass


def _object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKey()
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError()


def read_json(request, *, allowed, required=(), allow_empty=False):
    # CSRF 中间件可能已解析表单流，先拒绝不支持的类型，避免再次读取已消费的流。
    if request.content_type != "application/json":
        if allow_empty and request.META.get("CONTENT_LENGTH", "0") in {"", "0"}:
            return {}
        raise ApiError("UNSUPPORTED_MEDIA_TYPE", "请使用 application/json", 415)
    try:
        body = request.body
    except RequestDataTooBig:
        raise ApiError("PAYLOAD_TOO_LARGE", "请求内容过大", 413) from None
    if len(body) > MAX_JSON_BYTES:
        raise ApiError("PAYLOAD_TOO_LARGE", "请求内容过大", 413)
    if allow_empty and not body:
        return {}
    try:
        payload = json.loads(
            body.decode("utf-8"), object_pairs_hook=_object_pairs, parse_constant=_reject_constant
        )
    except DuplicateKey:
        raise validation_error(
            [{"field": "non_field_errors", "code": "DUPLICATE", "message": "JSON 不允许重复字段"}]
        ) from None
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise ApiError("INVALID_JSON", "JSON 格式错误") from None
    if not isinstance(payload, dict):
        raise validation_error(
            [{"field": "non_field_errors", "code": "INVALID", "message": "请求体必须是 JSON 对象"}]
        )
    errors = [
        {"field": field, "code": "REQUIRED", "message": "该字段必填"}
        for field in sorted(set(required) - payload.keys())
    ] + [
        {"field": field, "code": "INVALID", "message": "不支持该字段"}
        for field in sorted(payload.keys() - set(allowed))
    ]
    if errors:
        raise validation_error(errors)
    return payload


def text_field(payload, name, *, maximum, minimum=1, nullable=False, strip=True):
    value = payload.get(name)
    if value is None and nullable:
        return None
    error_code, message = "INVALID", "必须是字符串"
    if isinstance(value, str):
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            raise validation_error(
                [{"field": name, "code": "INVALID", "message": "包含无效的 Unicode 字符"}]
            ) from None
        if strip:
            value = value.strip()
        if nullable and not value:
            return None
        if len(value) < minimum:
            error_code, message = "MIN_LENGTH", f"至少 {minimum} 个字符"
        elif len(value) > maximum:
            error_code, message = "MAX_LENGTH", f"最多 {maximum} 个字符"
        else:
            return value
    raise validation_error([{"field": name, "code": error_code, "message": message}])


def username_field(payload):
    value = text_field(payload, "username", maximum=7)
    if any(char.isspace() or unicodedata.category(char).startswith("C") for char in value):
        raise validation_error(
            [{"field": "username", "code": "INVALID", "message": "用户名不能包含空白或控制字符"}]
        )
    return value


def email_field(payload):
    value = text_field(payload, "email", maximum=50).lower()
    try:
        validate_email(value)
    except ValidationError:
        raise validation_error(
            [{"field": "email", "code": "INVALID", "message": "邮箱格式不合法"}]
        ) from None
    return value
