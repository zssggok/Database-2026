import json
from pathlib import Path

from django.conf import settings
from django.views.decorators.http import require_GET, require_http_methods
from pymysql import MySQLError

from api.accounts.services import require_admin, require_user
from api.tracks import services
from api.tracks.media import audio_response, save_audio
from common.db import call_procedure, query_all, query_one
from common.errors import ApiError
from common.resources import (
    field_error,
    id_array,
    identifier,
    paginated,
    pagination,
    query_number,
    query_params,
)
from common.responses import api_response
from common.validation import read_json, text_field


def list_tracks(request, mode):
    actor = (
        require_admin(request)
        if mode == "admin"
        else require_user(request)
        if mode == "owner"
        else None
    )
    allowed = {"page", "page_size"} | (
        {"name", "artist", "tag_id"} if mode == "public" else {"status"}
    )
    params = query_params(request, allowed)
    page, size, offset = pagination(params)
    clauses, values = ["1=1"], []
    if mode == "public":
        clauses.append("t.track_status='approved'")
        for key in ("name", "artist"):
            keyword = params.get(key, "").strip()
            if len(keyword) > 100:
                raise field_error(key, "关键词最多100字符", "MAX_LENGTH")
            if keyword:
                clauses.append(
                    "t.track_name LIKE %s"
                    if key == "name"
                    else "EXISTS(SELECT 1 FROM track_artists ta JOIN artists a ON a.artist_id=ta.artist_id WHERE ta.track_id=t.track_id AND a.artist_name LIKE %s)"
                )
                values.append("%" + keyword + "%")
        tag = query_number(params, "tag_id")
        if tag is not None:
            clauses.append(
                "EXISTS(SELECT 1 FROM track_tags tt WHERE tt.track_id=t.track_id AND tt.tag_id=%s)"
            )
            values.append(tag)
    else:
        if mode == "owner":
            clauses.append("t.track_uploader_id=%s")
            values.append(actor["id"])
        if "status" in params:
            if params["status"] not in services.STATUSES:
                raise field_error("status", "不支持的音乐状态")
            clauses.append("t.track_status=%s")
            values.append(params["status"])
    where = " AND ".join(clauses)
    order = "ASC" if mode == "admin" and params.get("status") == "pending" else "DESC"
    total = query_one(f"SELECT COUNT(*) AS n FROM tracks t WHERE {where}", values)["n"]
    rows = query_all(
        services.TRACK_SELECT
        + f" WHERE {where} ORDER BY t.track_created_time {order},t.track_id {order} LIMIT %s OFFSET %s",
        [*values, size, offset],
    )
    return api_response(request, data=paginated(services.serialize_many(rows), total, page, size))


def upload_track(request):
    actor = require_user(request)
    if request.content_type != "multipart/form-data":
        raise ApiError("UNSUPPORTED_MEDIA_TYPE", "上传请使用 multipart/form-data", 415)
    allowed = {"name", "album_id", "artist_ids", "tag_ids"}
    for key in request.POST:
        if key not in allowed or len(request.POST.getlist(key)) != 1:
            raise field_error(key, "表单字段不支持或重复")
    if set(request.FILES) != {"audio"} or len(request.FILES.getlist("audio")) != 1:
        raise field_error("audio", "请上传一个音频文件", "REQUIRED")
    for key in {"name", "artist_ids", "tag_ids"} - request.POST.keys():
        raise field_error(key, "该字段必填", "REQUIRED")
    name = text_field(request.POST, "name", maximum=100)
    album = query_number(request.POST, "album_id")
    try:
        associations = {key: json.loads(request.POST[key]) for key in ("artist_ids", "tag_ids")}
    except (ValueError, RecursionError):
        raise field_error("non_field_errors", "关联编号必须是JSON数组") from None
    artists, tags = id_array(associations, "artist_ids"), id_array(associations, "tag_ids")
    services.validate_references(album, artists, tags)
    audio = save_audio(request.FILES["audio"])
    try:
        track_id = services.write_full(actor, name, album, artists, tags, audio=audio)
    except ApiError:
        (Path(settings.MEDIA_ROOT) / audio["path"]).unlink(missing_ok=True)
        raise
    except MySQLError as error:
        # 明确回滚的约束/SIGNAL错误可清理；断连或提交结果不明时保留文件供核对。
        if error.args[0] in {1048, 1062, 1264, 1406, 1452, 1644, 3819}:
            (Path(settings.MEDIA_ROOT) / audio["path"]).unlink(missing_ok=True)
        raise
    return api_response(
        request,
        data={"track": services.serialize(services.get_track(track_id, actor, "owner"), "owner")},
        status=201,
    )


@require_http_methods(["GET", "POST"])
def collection(request):
    return list_tracks(request, "public") if request.method == "GET" else upload_track(request)


@require_GET
def private_list(request, mode):
    return list_tracks(request, mode)


@require_http_methods(["GET", "PUT"])
def detail(request, track_id):
    if request.method == "GET":
        return api_response(
            request, data={"track": services.serialize(services.get_track(track_id), "public")}
        )
    actor = require_user(request)
    row = services.get_track(track_id, actor, "visible")
    if row["track_uploader_id"] != actor["id"]:
        raise ApiError("PERMISSION_DENIED", "只能修改自己上传的音乐", 403)
    fields = {"name", "album_id", "artist_ids", "tag_ids"}
    payload = read_json(request, allowed=fields, required=fields)
    name = text_field(payload, "name", maximum=100)
    album = identifier(payload["album_id"], "album_id", nullable=True)
    artists, tags = id_array(payload, "artist_ids"), id_array(payload, "tag_ids")
    services.validate_references(album, artists, tags)
    services.write_full(actor, name, album, artists, tags, row=row)
    return api_response(
        request,
        data={"track": services.serialize(services.get_track(track_id, actor, "owner"), "owner")},
    )


@require_http_methods(["GET", "DELETE"])
def private_detail(request, track_id, mode):
    actor = require_admin(request) if mode == "admin" else require_user(request)
    row = services.get_track(track_id, actor, mode)
    if request.method == "DELETE":
        if mode != "admin":
            response = api_response(
                request, code="METHOD_NOT_ALLOWED", message="请求方法不支持", status=405
            )
            response["Allow"] = "GET"
            return response
        read_json(request, allowed=set(), allow_empty=True)
        call_procedure("sp_delete_track", [actor["id"], track_id])
        services.cleanup_audio(row["track_audio_path"], track_id)
        return api_response(request)
    return api_response(request, data={"track": services.serialize(row, mode)})


@require_http_methods(["GET", "HEAD"])
def media(request, track_id, mode="public"):
    actor = (
        require_admin(request)
        if mode == "admin"
        else require_user(request)
        if mode == "owner"
        else None
    )
    row = services.get_track(track_id, actor, mode)
    path = services.audio_path(row["track_audio_path"])
    try:
        return audio_response(request, path)
    except FileNotFoundError:
        from common.resources import not_found

        raise not_found() from None


@require_http_methods(["POST"])
def review(request, track_id, action):
    actor = require_admin(request)
    row = services.get_track(track_id, actor, "admin")
    if action == "review":
        payload = read_json(request, allowed={"status", "comment"}, required={"status", "comment"})
        if payload["status"] not in ("approved", "rejected"):
            raise field_error("status", "仅支持 approved 或 rejected")
        comment = text_field(payload, "comment", maximum=2000, nullable=True)
        if row["track_status"] != "pending":
            raise ApiError("INVALID_STATE", "只能审核待审音乐", 409)
        call_procedure("sp_review_track", [actor["id"], track_id, payload["status"], comment])
    else:
        read_json(request, allowed=set(), allow_empty=True)
        if row["track_status"] != "approved":
            raise ApiError("INVALID_STATE", "只能下架已通过的音乐", 409)
        call_procedure("sp_offline_track", [actor["id"], track_id])
    return api_response(
        request,
        data={"track": services.serialize(services.get_track(track_id, actor, "admin"), "admin")},
    )
