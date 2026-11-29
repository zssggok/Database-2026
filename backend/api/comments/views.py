from django.views.decorators.http import require_http_methods

from api.accounts.services import optional_user, require_user
from api.tracks.services import get_track
from common.db import call_procedure, query_all, query_one
from common.errors import ApiError
from common.resources import (
    identifier,
    iso_time,
    not_found,
    paginated,
    pagination,
    query_params,
    user_ref,
)
from common.responses import api_response
from common.validation import read_json, text_field

COMMENT_SELECT = """SELECT c.*,u.user_name,u.user_nickname FROM comments c
    LEFT JOIN users u ON u.user_id=c.comment_user_id"""


def serialize(row, actor):
    return {
        "id": row["comment_id"],
        "content": row["comment_content"],
        "author": user_ref(row["comment_user_id"], row["user_nickname"], row["user_name"]),
        "created_at": iso_time(row["comment_created_time"]),
        "can_delete": actor is not None
        and (actor["id"] == row["comment_user_id"] or actor["role"] == "admin"),
    }


@require_http_methods(["GET", "POST"])
def collection(request, track_id):
    actor = optional_user(request) if request.method == "GET" else require_user(request)
    get_track(track_id, actor, "visible" if request.method == "GET" else "public")
    if request.method == "POST":
        payload = read_json(request, allowed={"content"}, required={"content"})
        content = text_field(payload, "content", maximum=1000, strip=False)
        if not content.strip():
            from common.resources import field_error

            raise field_error("content", "评论不能为空白")
        result = call_procedure("sp_add_comment_returning", [actor["id"], track_id, content])
        row = query_one(COMMENT_SELECT + " WHERE c.comment_id=%s", [result[0][0]["comment_id"]])
        if row is None:
            raise not_found()
        return api_response(request, data={"comment": serialize(row, actor)}, status=201)
    params = query_params(request, {"page", "page_size"})
    page, size, offset = pagination(params)
    total = query_one("SELECT COUNT(*) AS n FROM comments WHERE comment_track_id=%s", [track_id])[
        "n"
    ]
    rows = query_all(
        COMMENT_SELECT
        + " WHERE c.comment_track_id=%s ORDER BY c.comment_created_time,c.comment_id LIMIT %s OFFSET %s",
        [track_id, size, offset],
    )
    return api_response(
        request, data=paginated([serialize(row, actor) for row in rows], total, page, size)
    )


@require_http_methods(["DELETE"])
def remove(request, comment_id):
    actor = require_user(request)
    identifier(comment_id, "comment_id")
    row = query_one(
        "SELECT comment_user_id,comment_track_id FROM comments WHERE comment_id=%s", [comment_id]
    )
    if row is None:
        raise not_found()
    if row["comment_user_id"] != actor["id"] and actor["role"] != "admin":
        get_track(row["comment_track_id"], actor, "visible")
        raise ApiError("PERMISSION_DENIED", "没有操作权限", 403)
    read_json(request, allowed=set(), allow_empty=True)
    result = call_procedure("sp_delete_comment", [actor["id"], comment_id])
    if not result[0][0]["affected_rows"]:
        raise not_found()
    return api_response(request)
