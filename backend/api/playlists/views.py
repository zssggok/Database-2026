import json

from django.views.decorators.http import require_GET, require_http_methods
from pymysql import IntegrityError

from api.accounts.services import optional_user, require_user
from api.tracks import services as tracks
from common.db import call_procedure, query_all, query_one
from common.errors import ApiError
from common.resources import (
    boolean,
    field_error,
    id_array,
    identifier,
    iso_time,
    not_found,
    paginated,
    pagination,
    query_params,
    require_row,
    user_ref,
)
from common.responses import api_response
from common.validation import read_json, text_field

PLAYLIST_SELECT = """SELECT p.*,u.user_name,u.user_nickname,
    (SELECT COUNT(*) FROM playlist_favorites pf WHERE pf.playlist_id=p.playlist_id) AS favorite_count,
    (SELECT COUNT(*) FROM playlist_tracks pt JOIN tracks t ON t.track_id=pt.track_id
        WHERE pt.playlist_id=p.playlist_id AND t.track_status='approved') AS visible_track_count,
    (SELECT pt.track_id FROM playlist_tracks pt JOIN tracks t ON t.track_id=pt.track_id
        WHERE pt.playlist_id=p.playlist_id AND t.track_status='approved'
        ORDER BY pt.position LIMIT 1) AS cover_track_id
    FROM playlists p
    JOIN users u ON u.user_id=p.playlist_creator_id"""


def get_playlist(playlist_id, actor, editing=False, deleting=False):
    identifier(playlist_id, "playlist_id")
    row = query_one(PLAYLIST_SELECT + " WHERE p.playlist_id=%s", [playlist_id])
    if row is None:
        raise not_found()
    owner = actor is not None and actor["id"] == row["playlist_creator_id"]
    admin = actor is not None and actor["role"] == "admin"
    if not row["playlist_is_public"] and not owner and not admin:
        raise not_found()
    if (editing and not owner) or (deleting and not (owner or admin)):
        raise ApiError("PERMISSION_DENIED", "没有操作权限", 403)
    return row


def serialize(row, actor=None, detailed=False):
    item = {
        "id": row["playlist_id"],
        "name": row["playlist_name"],
        "bio": row["playlist_bio"],
        "is_public": bool(row["playlist_is_public"]),
        "creator": user_ref(row["playlist_creator_id"], row["user_nickname"], row["user_name"]),
        "created_at": iso_time(row["playlist_created_time"]),
        "updated_at": iso_time(row["playlist_updated_time"]),
        "favorite_count": row["favorite_count"] if row["playlist_is_public"] else None,
        "visible_track_count": row["visible_track_count"],
        "cover_url": f"/api/v1/tracks/{row['cover_track_id']}/cover" if row["cover_track_id"] else None,
    }
    if detailed:
        owner = actor is not None and actor["id"] == row["playlist_creator_id"]
        item.update(
            is_favorited=actor is not None
            and query_one(
                "SELECT user_id FROM playlist_favorites WHERE user_id=%s AND playlist_id=%s",
                [actor["id"], row["playlist_id"]],
            )
            is not None,
            can_edit=owner,
            can_delete=owner or (actor is not None and actor["role"] == "admin"),
        )
    return item


@require_http_methods(["POST"])
def create(request):
    actor = require_user(request)
    payload = read_json(request, allowed={"name", "bio"}, required={"name"})
    name = text_field(payload, "name", maximum=100)
    bio = text_field(payload, "bio", maximum=2000, nullable=True)
    result = call_procedure("sp_create_playlist", [actor["id"], name, bio])
    row = get_playlist(result[0][0]["playlist_id"], actor)
    return api_response(request, data={"playlist": serialize(row, actor, True)}, status=201)


@require_http_methods(["GET", "PUT", "DELETE"])
def detail(request, playlist_id):
    actor = optional_user(request) if request.method == "GET" else require_user(request)
    row = get_playlist(
        playlist_id, actor, editing=request.method == "PUT", deleting=request.method == "DELETE"
    )
    if request.method == "PUT":
        fields = {"name", "bio", "is_public"}
        payload = read_json(request, allowed=fields, required=fields)
        name = text_field(payload, "name", maximum=100)
        bio = text_field(payload, "bio", maximum=2000, nullable=True)
        public = boolean(payload, "is_public")
        call_procedure("sp_edit_playlist", [actor["id"], playlist_id, name, bio, int(public)])
        row = get_playlist(playlist_id, actor)
    elif request.method == "DELETE":
        read_json(request, allowed=set(), allow_empty=True)
        result = call_procedure("sp_delete_playlist", [actor["id"], playlist_id])
        if not result[0][0]["affected_rows"]:
            raise not_found()
        return api_response(request)
    return api_response(request, data={"playlist": serialize(row, actor, True)})


@require_GET
def personal(request, favorites=False):
    actor = require_user(request)
    params = query_params(request, {"page", "page_size"})
    page, size, offset = pagination(params)
    if favorites:
        joins = " JOIN playlist_favorites f ON f.playlist_id=p.playlist_id"
        where = "f.user_id=%s AND (p.playlist_is_public=1 OR p.playlist_creator_id=%s OR %s=1)"
        values = [actor["id"], actor["id"], int(actor["role"] == "admin")]
        order = "f.created_time DESC,p.playlist_id DESC"
        select = PLAYLIST_SELECT.replace(
            "SELECT p.*", "SELECT f.created_time AS favorited_at,p.*", 1
        )
    else:
        joins, where, values = "", "p.playlist_creator_id=%s", [actor["id"]]
        order, select = "p.playlist_created_time DESC,p.playlist_id DESC", PLAYLIST_SELECT
    total = query_one(f"SELECT COUNT(*) AS n FROM playlists p{joins} WHERE {where}", values)["n"]
    rows = query_all(
        select + joins + f" WHERE {where} ORDER BY {order} LIMIT %s OFFSET %s",
        [*values, size, offset],
    )
    items = (
        [
            {"playlist": serialize(row), "favorited_at": iso_time(row["favorited_at"])}
            for row in rows
        ]
        if favorites
        else [serialize(row) for row in rows]
    )
    return api_response(request, data=paginated(items, total, page, size))


@require_http_methods(["GET", "POST"])
def playlist_tracks(request, playlist_id):
    actor = optional_user(request) if request.method == "GET" else require_user(request)
    get_playlist(playlist_id, actor, editing=request.method == "POST")
    if request.method == "POST":
        payload = read_json(request, allowed={"track_id"}, required={"track_id"})
        track_id = identifier(payload["track_id"], "track_id")
        tracks.get_track(track_id)
        try:
            call_procedure("sp_add_playlist_track", [actor["id"], playlist_id, track_id])
        except IntegrityError as error:
            if error.args[0] == 1062:
                raise ApiError("TRACK_ALREADY_IN_PLAYLIST", "音乐已在歌单中", 409) from None
            raise
        position = require_row(
            "SELECT position FROM playlist_tracks WHERE playlist_id=%s AND track_id=%s",
            [playlist_id, track_id],
        )["position"]
        return api_response(request, data={"track_id": track_id, "position": position}, status=201)
    params = query_params(request, {"page", "page_size"})
    page, size, offset = pagination(params)
    total = query_one(
        "SELECT COUNT(*) AS n FROM playlist_tracks pt JOIN tracks t ON t.track_id=pt.track_id "
        "WHERE pt.playlist_id=%s AND t.track_status='approved'",
        [playlist_id],
    )["n"]
    select = tracks.TRACK_SELECT.replace("SELECT t.*", "SELECT pt.position,t.*", 1)
    rows = query_all(
        select + " JOIN playlist_tracks pt ON pt.track_id=t.track_id "
        "WHERE pt.playlist_id=%s AND t.track_status='approved' "
        "ORDER BY pt.position,t.track_id LIMIT %s OFFSET %s",
        [playlist_id, size, offset],
    )
    summaries = tracks.serialize_many(rows)
    items = [
        {"position": row["position"], "track": summary} for row, summary in zip(rows, summaries)
    ]
    return api_response(request, data=paginated(items, total, page, size))


@require_http_methods(["DELETE"])
def remove_track(request, playlist_id, track_id):
    actor = require_user(request)
    get_playlist(playlist_id, actor, editing=True)
    identifier(track_id, "track_id")
    read_json(request, allowed=set(), allow_empty=True)
    call_procedure("sp_remove_playlist_track", [actor["id"], playlist_id, track_id])
    return api_response(request)


@require_http_methods(["POST"])
def swap(request, playlist_id):
    actor = require_user(request)
    get_playlist(playlist_id, actor, editing=True)
    fields = {"track_a_id", "track_b_id"}
    payload = read_json(request, allowed=fields, required=fields)
    a = identifier(payload["track_a_id"], "track_a_id")
    b = identifier(payload["track_b_id"], "track_b_id")
    if a == b:
        raise field_error("track_b_id", "两首音乐编号必须不同")
    call_procedure("sp_swap_playlist_tracks", [actor["id"], playlist_id, a, b])
    return api_response(request)


@require_http_methods(["POST"])
def batch_tracks(request, playlist_id):
    actor = require_user(request)
    get_playlist(playlist_id, actor, editing=True)
    payload = read_json(
        request, allowed={"action", "track_ids", "previous"}, required={"action", "track_ids"}
    )
    action = payload["action"]
    ids = id_array(payload, "track_ids")
    if action not in ("add", "remove", "reorder") or not ids:
        raise field_error("action", "请选择有效的歌单操作和曲目")
    previous = id_array(payload, "previous") if "previous" in payload else []
    if action == "reorder" and (len(ids) != 2 or len(previous) != 2):
        raise field_error("previous", "排序时需要两首曲目和各自原位置")
    call_procedure(
        "sp_change_playlist_tracks",
        [actor["id"], playlist_id, action, json.dumps(ids), json.dumps(previous)],
    )
    return api_response(request)


@require_http_methods(["PUT", "DELETE"])
def favorite(request, playlist_id):
    actor = require_user(request)
    identifier(playlist_id, "playlist_id")
    read_json(request, allowed=set(), allow_empty=True)
    adding = request.method == "PUT"
    if adding:
        row = get_playlist(playlist_id, actor)
        if not row["playlist_is_public"]:
            raise not_found()
        try:
            call_procedure("sp_favorite_playlist", [actor["id"], playlist_id])
        except IntegrityError as error:
            if error.args[0] != 1062:
                raise
            row = get_playlist(playlist_id, actor)
            if not row["playlist_is_public"]:
                raise not_found()
            require_row(
                "SELECT user_id FROM playlist_favorites WHERE user_id=%s AND playlist_id=%s",
                [actor["id"], playlist_id],
            )
    else:
        call_procedure("sp_cancel_favorite", [actor["id"], playlist_id])
    return api_response(request, data={"is_favorited": adding})


@require_GET
def hot(request):
    query_params(request, set())
    rows = call_procedure("sp_list_hot_playlists")[0]
    return api_response(
        request,
        data={
            "items": [
                {
                    "id": row["playlist_id"],
                    "name": row["playlist_name"],
                    "favorite_count": row["favorite_count"],
                }
                for row in rows
            ]
        },
    )
