import json
import logging
from pathlib import Path

from django.conf import settings
from pymysql import IntegrityError, MySQLError

from common.db import call_procedure, query_all, query_one
from common.errors import ApiError
from common.resources import field_error, identifier, iso_time, not_found, user_ref

logger = logging.getLogger(__name__)
STATUSES = {"pending", "approved", "rejected", "offline"}
TRACK_SELECT = """SELECT t.*,u.user_name AS uploader_username,u.user_nickname AS uploader_nickname,
    r.user_name AS reviewer_username,r.user_nickname AS reviewer_nickname,a.album_name
    FROM tracks t LEFT JOIN users u ON u.user_id=t.track_uploader_id
    LEFT JOIN users r ON r.user_id=t.track_reviewer_id
    LEFT JOIN albums a ON a.album_id=t.track_album_id"""


def get_track(track_id, actor=None, access="public"):
    identifier(track_id, "track_id")
    row = query_one(TRACK_SELECT + " WHERE t.track_id=%s", [track_id])
    if row is None:
        raise not_found()
    owner = actor is not None and row["track_uploader_id"] == actor["id"]
    admin = actor is not None and actor["role"] == "admin"
    allowed = {
        "public": row["track_status"] == "approved",
        "owner": owner,
        "admin": admin,
        "visible": row["track_status"] == "approved" or owner or admin,
    }[access]
    if not allowed:
        raise not_found()
    return row


def serialize_many(rows, mode="summary"):
    if not rows:
        return []
    ids = [row["track_id"] for row in rows]
    placeholders = ",".join(["%s"] * len(ids))
    artists, tags = {}, {}
    for item in query_all(
        "SELECT ta.track_id,a.artist_id AS id,a.artist_name AS name FROM track_artists ta "
        f"JOIN artists a ON a.artist_id=ta.artist_id WHERE ta.track_id IN ({placeholders}) ORDER BY a.artist_id",
        ids,
    ):
        artists.setdefault(item.pop("track_id"), []).append(item)
    for item in query_all(
        "SELECT tt.track_id,g.tag_id AS id,g.tag_name AS name FROM track_tags tt "
        f"JOIN tags g ON g.tag_id=tt.tag_id WHERE tt.track_id IN ({placeholders}) ORDER BY g.tag_id",
        ids,
    ):
        tags.setdefault(item.pop("track_id"), []).append(item)
    result = []
    for row in rows:
        track_id = row["track_id"]
        item = {
            "id": track_id,
            "name": row["track_name"],
            "duration_seconds": row["track_duration_seconds"],
            "cover_url": f"/api/v1/tracks/{track_id}/cover",
            "artists": artists.get(track_id, []),
            "tags": tags.get(track_id, []),
            "album": {"id": row["track_album_id"], "name": row["album_name"]}
            if row["track_album_id"]
            else None,
            "uploader": user_ref(
                row["track_uploader_id"], row["uploader_nickname"], row["uploader_username"]
            ),
            "status": row["track_status"],
            "created_at": iso_time(row["track_created_time"]),
        }
        if mode != "summary":
            item["updated_at"] = iso_time(row["track_updated_time"])
            if mode == "public":
                item["audio_url"] = f"/api/v1/tracks/{track_id}/audio"
            else:
                item["preview_url"] = (
                    f"/api/v1/{'me' if mode == 'owner' else 'admin'}/tracks/{track_id}/audio"
                )
                item["review"] = (
                    None
                    if row["track_reviewed_time"] is None
                    else {
                        "reviewer": user_ref(
                            row["track_reviewer_id"],
                            row["reviewer_nickname"],
                            row["reviewer_username"],
                        ),
                        "reviewed_at": iso_time(row["track_reviewed_time"]),
                        "comment": row["track_review_comment"],
                    }
                )
        result.append(item)
    return result


def serialize(row, mode="summary"):
    return serialize_many([row], mode)[0]


def validate_references(album_id, artist_ids, tag_ids):
    if album_id is not None:
        identifier(album_id, "album_id")
        if query_one("SELECT album_id FROM albums WHERE album_id=%s", [album_id]) is None:
            raise field_error("album_id", "专辑不存在", "NOT_FOUND")
    for table, key, values, field in (
        ("artists", "artist_id", artist_ids, "artist_ids"),
        ("tags", "tag_id", tag_ids, "tag_ids"),
    ):
        if values:
            placeholders = ",".join(["%s"] * len(values))
            found = {
                row[key]
                for row in query_all(
                    f"SELECT {key} FROM {table} WHERE {key} IN ({placeholders})", values
                )
            }
            for index, value in enumerate(values):
                if value not in found:
                    raise field_error(f"{field}[{index}]", "关联资料不存在", "NOT_FOUND")


def write_full(actor, name, album_id, artists, tags, audio=None, row=None):
    if row is None:
        procedure = "sp_upload_track_full"
        arguments = [actor["id"], name, audio["seconds"], audio["path"], audio["hash"], album_id]
    else:
        procedure = "sp_edit_track_full"
        arguments = [
            actor["id"],
            row["track_id"],
            name,
            row["track_duration_seconds"],
            row["track_audio_path"],
            row["track_audio_hash"],
            album_id,
        ]
    try:
        results = call_procedure(procedure, [*arguments, json.dumps(artists), json.dumps(tags)])
    except IntegrityError as error:
        if error.args[0] == 1062:
            raise ApiError("AUDIO_EXISTS", "相同音频已存在", 409) from None
        raise
    return results[0][0]["track_id"] if row is None else row["track_id"]


def audio_path(stored):
    root = Path(settings.MEDIA_ROOT).resolve()
    path = (root / stored).resolve()
    if (
        not path.is_relative_to(root)
        or path.suffix not in {".mp3", ".wav", ".flac"}
        or not path.is_file()
    ):
        raise not_found()
    return path


def cleanup_audio(stored, track_id):
    try:
        if query_one("SELECT track_id FROM tracks WHERE track_audio_path=%s LIMIT 1", [stored]):
            return
        audio_path(stored).unlink()
    except (ApiError, OSError, MySQLError):
        logger.warning("Audio cleanup deferred for deleted track %s", track_id)
