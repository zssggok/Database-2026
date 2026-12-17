from django.urls import path

from api.accounts import views as accounts
from api.catalog import views as catalog
from api.comments import views as comments
from api.playlists import views as playlists
from api.statistics import views as statistics
from api.tracks import views as tracks
from api.views import health

urlpatterns = [
    path("health", health, name="health"),
    path("auth/csrf", accounts.csrf, name="auth-csrf"),
    path("auth/register", accounts.register, name="auth-register"),
    path("auth/login", accounts.login, name="auth-login"),
    path("auth/logout", accounts.logout, name="auth-logout"),
    path("me", accounts.me, name="me"),
    path("me/profile", accounts.profile),
    path("admin/users/<int:user_id>/role", accounts.grant_role),
    path("tracks", tracks.collection),
    path("tracks/<int:track_id>", tracks.detail),
    path("tracks/<int:track_id>/audio", tracks.media),
    path("tracks/<int:track_id>/cover", tracks.cover),
    path("me/tracks", tracks.private_list, {"mode": "owner"}),
    path("me/tracks/<int:track_id>", tracks.private_detail, {"mode": "owner"}),
    path("me/tracks/<int:track_id>/audio", tracks.media, {"mode": "owner"}),
    path("admin/tracks", tracks.private_list, {"mode": "admin"}),
    path("admin/tracks/<int:track_id>", tracks.private_detail, {"mode": "admin"}),
    path("admin/tracks/<int:track_id>/audio", tracks.media, {"mode": "admin"}),
    path("admin/tracks/<int:track_id>/review", tracks.review, {"action": "review"}),
    path("admin/tracks/<int:track_id>/offline", tracks.review, {"action": "offline"}),
    path("playlists", playlists.create),
    path("playlists/hot", playlists.hot),
    path("playlists/<int:playlist_id>", playlists.detail),
    path("playlists/<int:playlist_id>/tracks", playlists.playlist_tracks),
    path("playlists/<int:playlist_id>/tracks/swap", playlists.swap),
    path("playlists/<int:playlist_id>/tracks/batch", playlists.batch_tracks),
    path("playlists/<int:playlist_id>/tracks/<int:track_id>", playlists.remove_track),
    path("playlists/<int:playlist_id>/favorite", playlists.favorite),
    path("me/playlists", playlists.personal),
    path("me/favorites", playlists.personal, {"favorites": True}),
    path("tracks/<int:track_id>/comments", comments.collection),
    path("comments/<int:comment_id>", comments.remove),
    path("admin/statistics/tags", statistics.tags),
    path("admin/statistics/library", statistics.library),
    path("admin/statistics/uploads", statistics.uploads),
    path("admin/statistics/deleted-uploads", statistics.deleted_uploads),
]

for kind, plural, key in (
    ("artist", "artists", "artist_id"),
    ("album", "albums", "album_id"),
    ("tag", "tags", "tag_id"),
):
    urlpatterns += [
        path(plural, catalog.listing, {"kind": kind}),
        path(f"{plural}/<int:item_id>", catalog.get_detail, {"kind": kind}),
        path(f"admin/{plural}", catalog.manage, {"kind": kind}),
        path(f"admin/{plural}/<int:item_id>", catalog.manage, {"kind": kind}),
    ]
urlpatterns.append(
    path("admin/albums/<int:album_id>/artists/<int:artist_id>", catalog.album_artist)
)
