import re
from datetime import timezone

from common.db import query_one
from common.errors import ApiError, validation_error


def field_error(field, message, code="INVALID"):
    return validation_error([{"field": field, "code": code, "message": message}])


def identifier(value, field="id", nullable=False):
    if value is None and nullable:
        return None
    if type(value) is not int or not 1 <= value <= 2147483647:
        raise field_error(field, "必须是1～2147483647的整数")
    return value


def id_array(payload, field):
    values = payload[field]
    if not isinstance(values, list):
        raise field_error(field, "必须是编号数组")
    for index, value in enumerate(values):
        identifier(value, f"{field}[{index}]")
    if len(set(values)) != len(values):
        raise field_error(field, "编号不能重复", "DUPLICATE")
    return values


def boolean(payload, field):
    if type(payload[field]) is not bool:
        raise field_error(field, "必须是布尔值")
    return payload[field]


def query_params(request, allowed):
    for key in request.GET:
        if key not in allowed or len(request.GET.getlist(key)) != 1:
            raise field_error(key, "查询参数不支持或重复")
    return request.GET


def query_number(params, name, default=None, maximum=2147483647):
    value = params.get(name)
    if value is None:
        return default
    if not re.fullmatch(r"[0-9]{1,10}", value) or not 1 <= int(value) <= maximum:
        raise field_error(name, f"必须是1～{maximum}的整数")
    return int(value)


def pagination(params):
    page = query_number(params, "page", 1)
    size = query_number(params, "page_size", 20, 100)
    return page, size, (page - 1) * size


def paginated(items, total, page, size):
    return {
        "items": items,
        "pagination": {
            "page": page,
            "page_size": size,
            "total": total,
            "total_pages": (total + size - 1) // size,
        },
    }


def iso_time(value):
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def user_ref(user_id, nickname, username):
    return {"id": user_id, "display_name": nickname or username or "该用户已注销"}


def not_found():
    return ApiError("NOT_FOUND", "资源不存在", 404)


def require_row(sql, params=()):
    row = query_one(sql, params)
    if row is None:
        raise not_found()
    return row
