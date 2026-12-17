from django.views.decorators.http import require_GET

from api.accounts.services import require_admin
from common.db import call_procedure, query_all, query_one
from common.resources import paginated, pagination, query_params, user_ref
from common.responses import api_response


def empty_counts():
    return {"pending": 0, "approved": 0, "rejected": 0, "offline": 0, "total": 0}


def add_count(counts, status, amount):
    if status in counts and status != "total":
        counts[status] += amount
        counts["total"] += amount


@require_GET
def tags(request):
    actor = require_admin(request)
    query_params(request, set())
    rows = call_procedure("sp_stats_tags", [actor["id"]])[0]
    groups = {}
    for row in rows:
        item = groups.setdefault(
            row["tag_id"],
            {
                "tag": {"id": row["tag_id"], "name": row["tag_name"]},
                "counts": empty_counts(),
            },
        )
        add_count(item["counts"], row["track_status"], row["track_count"])
    return api_response(request, data={"items": [groups[key] for key in sorted(groups)]})


@require_GET
def uploads(request):
    require_admin(request)
    params = query_params(request, {"page", "page_size"})
    page, size, offset = pagination(params)
    total = query_one("SELECT COUNT(*) AS n FROM users")["n"]
    users = query_all(
        "SELECT user_id,user_name,user_nickname FROM users ORDER BY user_id LIMIT %s OFFSET %s",
        [size, offset],
    )
    groups = {
        row["user_id"]: {
            "user": user_ref(row["user_id"], row["user_nickname"], row["user_name"]),
            "counts": empty_counts(),
        }
        for row in users
    }
    if groups:
        placeholders = ",".join(["%s"] * len(groups))
        rows = query_all(
            "SELECT track_uploader_id,track_status,COUNT(*) AS n FROM tracks "
            f"WHERE track_uploader_id IN ({placeholders}) GROUP BY track_uploader_id,track_status",
            list(groups),
        )
        for row in rows:
            add_count(groups[row["track_uploader_id"]]["counts"], row["track_status"], row["n"])
    return api_response(request, data=paginated(list(groups.values()), total, page, size))


@require_GET
def deleted_uploads(request):
    actor = require_admin(request)
    query_params(request, set())
    rows = call_procedure("sp_stats_deleted_uploads", [actor["id"]])[0]
    counts = empty_counts()
    for row in rows:
        add_count(counts, row["track_status"], row["track_count"])
    return api_response(request, data={"uploader": user_ref(None, None, None), "counts": counts})


@require_GET
def library(request):
    require_admin(request)
    query_params(request, set())
    counts = empty_counts()
    for row in query_all("SELECT track_status,COUNT(*) AS n FROM tracks GROUP BY track_status"):
        add_count(counts, row["track_status"], row["n"])
    pending = query_one(
        "SELECT COUNT(CASE WHEN track_created_time > NOW() - INTERVAL 1 DAY THEN 1 END) AS under_day,"
        "COUNT(CASE WHEN track_created_time <= NOW() - INTERVAL 1 DAY "
        "AND track_created_time > NOW() - INTERVAL 7 DAY THEN 1 END) AS under_week,"
        "COUNT(CASE WHEN track_created_time <= NOW() - INTERVAL 7 DAY THEN 1 END) AS older "
        "FROM tracks WHERE track_status='pending'"
    )
    monthly = query_all(
        "SELECT DATE_FORMAT(track_created_time,'%%Y-%%m') AS month,COUNT(*) AS count FROM tracks "
        "GROUP BY month ORDER BY month DESC LIMIT 12"
    )
    return api_response(request, data={"counts": counts, "pending": pending, "monthly": monthly})
