from uuid import uuid4

from django.http import JsonResponse


def api_response(request, *, data=None, code="OK", message="成功", status=200, errors=None):
    request_id = getattr(request, "request_id", None) or uuid4().hex
    response = JsonResponse(
        {
            "code": code,
            "message": message,
            "data": data,
            "errors": errors if errors is not None else [],
            "request_id": request_id,
        },
        status=status,
        json_dumps_params={"ensure_ascii": False},
    )
    response["X-Request-ID"] = request_id
    response["Cache-Control"] = "no-store"
    return response
