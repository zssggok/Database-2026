from common.responses import api_response


class ApiError(Exception):
    def __init__(self, code, message, status=400, errors=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.errors = errors if errors is not None else []

    def response(self, request):
        return api_response(
            request, code=self.code, message=self.message, status=self.status, errors=self.errors
        )


def validation_error(errors):
    return ApiError("VALIDATION_ERROR", "请求参数不合法", errors=errors)


def database_error(exception):
    """只转换已知错误，不将 SQL 原文、索引值或任意 SIGNAL 文本返回前端。"""
    number = exception.args[0] if exception.args and type(exception.args[0]) is int else None
    if number in {1040, 1044, 1045, 1049, 1205, 1213, 2002, 2003, 2005, 2006, 2013}:
        return ApiError("SERVICE_UNAVAILABLE", "数据库暂时不可用，请稍后再试", 503)
    if number == 1062:
        return ApiError("INVALID_STATE", "数据已存在或状态已变化，请刷新后重试", 409)
    if number == 1451:
        return ApiError("RESOURCE_IN_USE", "该资料仍被使用，无法删除", 409)
    if number in {1048, 1264, 1406, 1452, 3819}:
        return validation_error(
            [
                {
                    "field": "non_field_errors",
                    "code": "INVALID",
                    "message": "数据不满足约束，请检查输入",
                }
            ]
        )
    if number == 1644 and len(exception.args) > 1:
        known_signals = {
            "用户不存在": ApiError("AUTH_REQUIRED", "请重新登录", 401),
            "需要管理员权限": ApiError("PERMISSION_DENIED", "需要管理员权限", 403),
            "音乐不存在或不属于当前用户": ApiError("NOT_FOUND", "资源不存在", 404),
            "歌单不存在或不属于当前用户": ApiError("NOT_FOUND", "资源不存在", 404),
            "需要交换的音乐不在歌单内": ApiError("NOT_FOUND", "曲目不在歌单中", 404),
            "只能收藏公开歌单": ApiError("NOT_FOUND", "资源不存在", 404),
            "只能审核待审核音乐": ApiError("INVALID_STATE", "只能审核待审音乐", 409),
            "音乐不存在或不是已通过状态": ApiError("INVALID_STATE", "音乐状态已变化", 409),
            "只能添加审核通过的音乐": ApiError("INVALID_STATE", "音乐状态已变化", 409),
            "只能评论审核通过的音乐": ApiError("INVALID_STATE", "音乐状态已变化", 409),
            "歌单位置超过INT上限": ApiError("INVALID_STATE", "歌单曲目数量已达上限", 409),
            "批量曲目已经存在": ApiError("TRACK_ALREADY_IN_PLAYLIST", "所选音乐已有曲目在歌单中", 409),
            "批量排序状态已变化": ApiError("CONFLICT", "可播放曲目已变化，请刷新歌单后重试", 409),
            "批量曲目不可用": ApiError("NOT_FOUND", "所选音乐不存在或不可播放", 404),
        }
        if exception.args[1] in known_signals:
            return known_signals[exception.args[1]]
    return ApiError("INTERNAL_ERROR", "服务暂时出错", 500)


def bad_request(request, exception=None):
    from django.core.exceptions import RequestDataTooBig

    if isinstance(exception, RequestDataTooBig):
        return api_response(request, code="PAYLOAD_TOO_LARGE", message="请求内容过大", status=413)
    return api_response(request, code="VALIDATION_ERROR", message="请求不合法", status=400)


def permission_denied(request, exception=None):
    return api_response(request, code="PERMISSION_DENIED", message="没有操作权限", status=403)


def not_found(request, exception=None):
    return api_response(request, code="NOT_FOUND", message="资源不存在", status=404)


def server_error(request):
    return api_response(request, code="INTERNAL_ERROR", message="服务暂时出错", status=500)


def csrf_failure(request, reason=""):
    return api_response(
        request, code="CSRF_FAILED", message="请求校验失败，请刷新后重新提交", status=403
    )
