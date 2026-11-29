import re
from datetime import date

from django.views.decorators.http import require_GET, require_http_methods
from pymysql import IntegrityError

from api.accounts.services import require_admin
from common.db import call_procedure, query_all, query_one
from common.errors import ApiError
from common.resources import (
    field_error,
    identifier,
    iso_time,
    paginated,
    pagination,
    query_number,
    query_params,
    require_row,
)
from common.responses import api_response
from common.validation import read_json, text_field

CATALOG = {
    "artist": {"table": "artists", "extra": "bio", "limit": 100},
    "album": {"table": "albums", "extra": "bio", "limit": 100},
    "tag": {"table": "tags", "extra": "description", "limit": 50},
}


def detail(kind, item_id):
    identifier(item_id)
    table = CATALOG[kind]["table"]
    row = require_row(f"SELECT * FROM {table} WHERE {kind}_id=%s", [item_id])
    return serialize(kind, row)


def serialize(kind, row):
    item = {"id": row[f"{kind}_id"], "name": row[f"{kind}_name"]}
    extra = CATALOG[kind]["extra"]
    item[extra] = row[f"{kind}_{extra}"]
    if kind != "tag":
        item["created_at"] = iso_time(row[f"{kind}_created_time"])
    if kind == "album":
        item["release_date"] = (
            row["album_release_date"].isoformat() if row["album_release_date"] else None
        )
        item["artists"] = query_all(
            "SELECT a.artist_id AS id,a.artist_name AS name FROM album_artists aa "
            "JOIN artists a ON a.artist_id=aa.artist_id WHERE aa.album_id=%s ORDER BY a.artist_id",
            [item["id"]],
        )
    return item


@require_GET
def listing(request, kind):
    allowed = {"q", "page", "page_size"} | ({"artist_id"} if kind == "album" else set())
    params = query_params(request, allowed)
    page, size, offset = pagination(params)
    conditions, values = ["1=1"], []
    keyword = params.get("q", "").strip()
    if len(keyword) > CATALOG[kind]["limit"]:
        raise field_error("q", "关键词过长", "MAX_LENGTH")
    if keyword:
        conditions.append(f"{kind}_name LIKE %s")
        values.append("%" + keyword + "%")
    if kind == "album":
        artist_id = query_number(params, "artist_id")
        if artist_id is not None:
            conditions.append(
                "EXISTS(SELECT 1 FROM album_artists aa WHERE aa.album_id=albums.album_id AND aa.artist_id=%s)"
            )
            values.append(artist_id)
    table = CATALOG[kind]["table"]
    where = " AND ".join(conditions)
    total = query_one(f"SELECT COUNT(*) AS n FROM {table} WHERE {where}", values)["n"]
    rows = query_all(
        f"SELECT * FROM {table} WHERE {where} ORDER BY {kind}_id LIMIT %s OFFSET %s",
        [*values, size, offset],
    )
    return api_response(
        request, data=paginated([serialize(kind, row) for row in rows], total, page, size)
    )


@require_GET
def get_detail(request, kind, item_id):
    return api_response(request, data={kind: detail(kind, item_id)})


def fields(request, kind, creating):
    allowed = {"name", CATALOG[kind]["extra"]}
    if kind == "album":
        allowed.add("release_date")
    payload = read_json(request, allowed=allowed, required={"name"} if creating else allowed)
    name = text_field(payload, "name", maximum=CATALOG[kind]["limit"])
    extra = text_field(
        payload, CATALOG[kind]["extra"], maximum=255 if kind == "tag" else 2000, nullable=True
    )
    if kind != "album":
        return [name, extra]
    released = payload.get("release_date")
    if released is not None:
        try:
            if not isinstance(released, str) or not re.fullmatch(
                r"[0-9]{4}-[0-9]{2}-[0-9]{2}", released
            ):
                raise ValueError()
            released = date.fromisoformat(released)
            if released.year < 1000:
                raise ValueError()
        except ValueError:
            raise field_error("release_date", "日期必须是有效的 YYYY-MM-DD") from None
    return [name, released, extra]


@require_http_methods(["POST", "PUT", "DELETE"])
def manage(request, kind, item_id=None):
    actor = require_admin(request)
    if item_id is not None:
        detail(kind, item_id)
    creating = request.method == "POST"
    if (creating and item_id is not None) or (not creating and item_id is None):
        response = api_response(
            request, code="METHOD_NOT_ALLOWED", message="请求方法不支持", status=405
        )
        response["Allow"] = "PUT, DELETE" if item_id else "POST"
        return response
    args = [actor["id"]] + ([] if creating else [item_id])
    if request.method == "DELETE":
        read_json(request, allowed=set(), allow_empty=True)
        call_procedure(f"sp_delete_{kind}", args)
        return api_response(request)
    args.extend(fields(request, kind, creating))
    try:
        results = call_procedure(f"sp_{'create' if creating else 'edit'}_{kind}", args)
    except IntegrityError as error:
        if kind == "tag" and error.args[0] == 1062:
            raise ApiError("TAG_NAME_EXISTS", "标签名称已存在", 409) from None
        raise
    if creating:
        item_id = results[0][0][f"{kind}_id"]
    return api_response(
        request, data={kind: detail(kind, item_id)}, status=201 if creating else 200
    )


@require_http_methods(["PUT", "DELETE"])
def album_artist(request, album_id, artist_id):
    actor = require_admin(request)
    detail("album", album_id)
    detail("artist", artist_id)
    read_json(request, allowed=set(), allow_empty=True)
    adding = request.method == "PUT"
    try:
        call_procedure(
            "sp_add_album_artist" if adding else "sp_remove_album_artist",
            [actor["id"], album_id, artist_id],
        )
    except IntegrityError as error:
        if not adding or error.args[0] != 1062:
            raise
        require_row(
            "SELECT album_id FROM album_artists WHERE album_id=%s AND artist_id=%s",
            [album_id, artist_id],
        )
    return api_response(request)
