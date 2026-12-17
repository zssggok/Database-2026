import json
import struct
import wave
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pymysql
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings

from api.accounts.test_integration import DatabaseIntegrationCase
from common.db import call_procedure, query_one


class BusinessIntegrationTests(DatabaseIntegrationCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.fixture_hash = make_password(cls.password)

    def setUp(self):
        with self.admin.cursor() as cursor:
            for table in ("tracks", "users", "album_artists", "albums", "artists", "tags"):
                cursor.execute(f"DELETE FROM `{self.database}`.`{table}`")
            self.user_ids = {}
            for name, role in (("owner", "user"), ("other", "user"), ("admin", "admin")):
                cursor.execute(
                    f"INSERT INTO `{self.database}`.users(user_name,user_email,user_password_hash,user_role) VALUES(%s,%s,%s,%s)",
                    [name, name + "@example.com", self.fixture_hash, role],
                )
                self.user_ids[name] = cursor.lastrowid
        # 前一个测试留下的文件仅位于本测试类创建的私有临时目录。
        media = Path(settings.MEDIA_ROOT)
        if media.exists():
            for file in media.rglob("*"):
                if file.is_file():
                    file.unlink()
        self.guest = Client(enforce_csrf_checks=True)
        self.owner = self.client_for("owner")
        self.other = self.client_for("other")
        self.manager = self.client_for("admin")

    def client_for(self, name):
        client = Client(enforce_csrf_checks=True)
        client.csrf_value = client.get("/api/v1/auth/csrf").json()["data"]["csrf_token"]
        response = self.send(
            client, "POST", "/auth/login", {"username": name, "password": self.password}
        )
        self.assertEqual(response.status_code, 200)
        return client

    def send(self, client, method, path, payload=None):
        response = client.generic(
            method,
            "/api/v1" + path,
            data=json.dumps(payload) if payload is not None else b"",
            content_type="application/json",
            HTTP_X_CSRFTOKEN=client.csrf_value,
        )
        if not response.streaming and response.status_code < 400:
            body = response.json()
            if isinstance(body["data"], dict) and "csrf_token" in body["data"]:
                client.csrf_value = body["data"]["csrf_token"]
        return response

    def data(self, response, status=200):
        self.assertEqual(
            response.status_code, status, response.content if not response.streaming else "stream"
        )
        return response.json()["data"]

    def catalog(self):
        artist = self.data(
            self.send(self.manager, "POST", "/admin/artists", {"name": "歌手"}), 201
        )["artist"]["id"]
        tag = self.data(self.send(self.manager, "POST", "/admin/tags", {"name": "轻音乐"}), 201)[
            "tag"
        ]["id"]
        album = self.data(self.send(self.manager, "POST", "/admin/albums", {"name": "专辑"}), 201)[
            "album"
        ]["id"]
        return artist, tag, album

    def wav_bytes(self, variant=0):
        buffer = BytesIO()
        with wave.open(buffer, "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(8000)
            file.writeframes(struct.pack("<h", variant) * 8000)
        return buffer.getvalue()

    def upload(self, variant=0, artist_ids=None, tag_ids=None, album_id=None, client=None):
        client = client or self.owner
        payload = {
            "audio": SimpleUploadedFile(
                "../../untrusted.exe", self.wav_bytes(variant), "application/octet-stream"
            ),
            "name": "示例曲目",
            "artist_ids": json.dumps(artist_ids or []),
            "tag_ids": json.dumps(tag_ids or []),
        }
        if album_id is not None:
            payload["album_id"] = str(album_id)
        return client.post("/api/v1/tracks", payload, HTTP_X_CSRFTOKEN=client.csrf_value)

    def new_track(self, variant=0, approved=False, **kwargs):
        item = self.data(self.upload(variant, **kwargs), 201)["track"]
        if approved:
            self.data(
                self.send(
                    self.manager,
                    "POST",
                    f"/admin/tracks/{item['id']}/review",
                    {"status": "approved", "comment": None},
                )
            )
        return item["id"]

    def edit_track(
        self, track_id, name="修改曲名", artists=None, tags=None, album=None, client=None
    ):
        return self.send(
            client or self.owner,
            "PUT",
            f"/tracks/{track_id}",
            {
                "name": name,
                "album_id": album,
                "artist_ids": artists or [],
                "tag_ids": tags or [],
            },
        )

    def new_playlist(self, public=False):
        item = self.data(self.send(self.owner, "POST", "/playlists", {"name": "歌单"}), 201)[
            "playlist"
        ]
        if public:
            self.publish(item["id"], True)
        return item["id"]

    def publish(self, playlist_id, public):
        return self.data(
            self.send(
                self.owner,
                "PUT",
                f"/playlists/{playlist_id}",
                {
                    "name": "歌单",
                    "bio": None,
                    "is_public": public,
                },
            )
        )

    def test_profile_noop_and_admin_grant_permissions(self):
        for _ in range(2):
            data = self.data(
                self.send(self.owner, "PUT", "/me/profile", {"nickname": "小音", "bio": "  简介  "})
            )
            self.assertEqual(data["user"]["bio"], "简介")
        target = self.user_ids["other"]
        self.assertEqual(
            self.send(
                self.owner, "PUT", f"/admin/users/{target}/role", {"role": "admin"}
            ).status_code,
            403,
        )
        for _ in range(2):
            self.data(
                self.send(self.manager, "PUT", f"/admin/users/{target}/role", {"role": "admin"})
            )
        self.assertEqual(self.data(self.other.get("/api/v1/me"))["user"]["role"], "admin")
        self.assertEqual(
            self.send(
                self.manager, "PUT", "/admin/users/2147483647/role", {"role": "admin"}
            ).status_code,
            404,
        )
        self.assertEqual(
            self.send(
                self.manager, "PUT", f"/admin/users/{target}/role", {"role": "user"}
            ).status_code,
            400,
        )

    def test_catalog_crud_relations_constraints_and_queries(self):
        artist, tag, album = self.catalog()
        self.assertEqual(
            self.send(self.owner, "POST", "/admin/tags", {"name": "无权"}).status_code, 403
        )
        self.assertEqual(
            self.send(self.manager, "POST", "/admin/tags", {"name": "轻音乐"}).status_code, 409
        )
        for _ in range(2):
            self.data(self.send(self.manager, "PUT", f"/admin/albums/{album}/artists/{artist}"))
        data = self.data(self.guest.get(f"/api/v1/albums?artist_id={artist}&q=专"))
        self.assertEqual(data["pagination"]["total"], 1)
        self.assertEqual(data["items"][0]["artists"][0]["id"], artist)
        self.assertEqual(
            self.send(self.manager, "DELETE", f"/admin/artists/{artist}").status_code, 409
        )
        self.assertEqual(
            self.send(
                self.manager,
                "PUT",
                f"/admin/albums/{album}",
                {"name": "专辑", "bio": None, "release_date": "2026-02-30"},
            ).status_code,
            400,
        )
        for _ in range(2):
            self.data(self.send(self.manager, "DELETE", f"/admin/albums/{album}/artists/{artist}"))
        self.data(
            self.send(
                self.manager, "PUT", f"/admin/artists/{artist}", {"name": "歌手", "bio": None}
            )
        )
        self.data(
            self.send(
                self.manager, "PUT", f"/admin/tags/{tag}", {"name": "轻音乐", "description": "描述"}
            )
        )
        self.data(self.send(self.manager, "DELETE", f"/admin/artists/{artist}"))
        self.data(self.send(self.manager, "DELETE", f"/admin/albums/{album}"))
        self.data(self.send(self.manager, "DELETE", f"/admin/tags/{tag}"))
        self.assertEqual(self.guest.get(f"/api/v1/tags/{tag}").status_code, 404)

    def test_upload_review_search_visibility_and_owner_permissions(self):
        artist, tag, album = self.catalog()
        track_id = self.new_track(artist_ids=[artist], tag_ids=[tag], album_id=album)
        self.assertEqual(self.guest.get(f"/api/v1/tracks/{track_id}").status_code, 404)
        self.assertEqual(self.guest.get(f"/api/v1/tracks/{track_id}/audio").status_code, 404)
        self.assertEqual(self.other.get(f"/api/v1/me/tracks/{track_id}").status_code, 404)
        preview = self.owner.get(f"/api/v1/me/tracks/{track_id}/audio")
        self.assertEqual(b"".join(preview.streaming_content), self.wav_bytes())
        self.assertEqual(
            self.send(
                self.owner,
                "POST",
                f"/admin/tracks/{track_id}/review",
                {"status": "approved", "comment": None},
            ).status_code,
            403,
        )
        self.data(
            self.send(
                self.manager,
                "POST",
                f"/admin/tracks/{track_id}/review",
                {"status": "approved", "comment": "通过"},
            )
        )
        data = self.data(
            self.guest.get(f"/api/v1/tracks?name=曲目&artist=歌手&tag_id={tag}&page_size=1")
        )
        self.assertEqual(data["pagination"]["total"], 1)
        self.assertEqual(data["items"][0]["album"]["id"], album)
        self.assertNotIn("track_audio_path", json.dumps(data))
        self.assertNotIn("track_audio_hash", json.dumps(data))
        self.assertEqual(self.edit_track(track_id, client=self.other).status_code, 403)
        self.assertEqual(self.edit_track(track_id, client=self.manager).status_code, 403)
        self.assertEqual(
            self.send(
                self.manager,
                "POST",
                f"/admin/tracks/{track_id}/review",
                {"status": "approved", "comment": None},
            ).status_code,
            409,
        )
        self.assertEqual(self.data(self.guest.get("/api/v1/tracks?page=99"))["items"], [])

    def test_edit_is_atomic_and_resets_approval_and_associations(self):
        artist, tag, album = self.catalog()
        track_id = self.new_track(approved=True, artist_ids=[artist], tag_ids=[tag], album_id=album)
        response = self.edit_track(track_id, artists=[2147483647])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            self.data(self.guest.get(f"/api/v1/tracks/{track_id}"))["track"]["status"], "approved"
        )
        data = self.data(self.edit_track(track_id))["track"]
        self.assertEqual(data["status"], "pending")
        self.assertIsNone(data["review"])
        self.assertEqual(data["artists"], [])
        self.assertEqual(data["tags"], [])
        self.assertEqual(self.guest.get(f"/api/v1/tracks/{track_id}").status_code, 404)
        self.assertEqual(
            self.data(self.manager.get("/api/v1/admin/tracks?status=pending"))["pagination"][
                "total"
            ],
            1,
        )

    def test_upload_duplicate_and_validation_cleanup(self):
        self.new_track()
        self.assertEqual(self.upload().status_code, 409)
        self.assertEqual(len(list(Path(settings.MEDIA_ROOT).rglob("*.wav"))), 1)
        bad = self.owner.post(
            "/api/v1/tracks",
            {
                "audio": SimpleUploadedFile("bad.wav", b"not audio"),
                "name": "假音频",
                "artist_ids": "[]",
                "tag_ids": "[]",
            },
            HTTP_X_CSRFTOKEN=self.owner.csrf_value,
        )
        self.assertEqual(bad.status_code, 400)
        with override_settings(MAX_AUDIO_BYTES=32):
            self.assertEqual(self.upload(1).status_code, 413)
        with patch("api.tracks.media.mutagen.File", return_value=object()):
            self.assertEqual(self.upload(2).status_code, 415)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM tracks")["n"], 1)
        self.assertEqual(len(list(Path(settings.MEDIA_ROOT).rglob("*.wav"))), 1)
        self.assertEqual(list(Path(settings.MEDIA_ROOT).rglob("*.upload")), [])

    def test_upload_foreign_key_failure_rolls_back_row_and_removes_file(self):
        with patch("api.tracks.services.validate_references"):
            response = self.upload(artist_ids=[2147483647])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM tracks")["n"], 0)
        self.assertEqual(list(Path(settings.MEDIA_ROOT).rglob("*.wav")), [])
        with self.assertRaises(pymysql.MySQLError):
            call_procedure(
                "sp_upload_track_full",
                [
                    self.user_ids["owner"],
                    "回滚",
                    1,
                    "audio/test.wav",
                    "a" * 64,
                    None,
                    "[2147483647]",
                    "[]",
                ],
            )
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM tracks")["n"], 0)

    def test_audio_ranges_head_offline_and_file_cleanup(self):
        track_id = self.new_track(approved=True)
        path = f"/api/v1/tracks/{track_id}/audio"
        contents = self.wav_bytes()
        for header, expected in (
            ("bytes=0-9", contents[:10]),
            ("bytes=10-", contents[10:]),
            ("bytes=-10", contents[-10:]),
        ):
            response = self.guest.get(path, HTTP_RANGE=header)
            self.assertEqual(response.status_code, 206)
            self.assertEqual(b"".join(response.streaming_content), expected)
            self.assertEqual(int(response["Content-Length"]), len(expected))
            self.assertEqual(response["Cache-Control"], "private, no-store")
        response = self.guest.head(path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"")
        self.assertEqual(int(response["Content-Length"]), len(contents))
        response = self.guest.get(path, HTTP_RANGE="bytes=999999-")
        self.assertEqual(response.status_code, 416)
        self.assertEqual(response.json()["code"], "RANGE_NOT_SATISFIABLE")
        self.assertEqual(response["Content-Range"], f"bytes */{len(contents)}")
        response = self.guest.get(path, HTTP_RANGE="bytes=0-1,3-4")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), contents)
        self.data(self.send(self.manager, "POST", f"/admin/tracks/{track_id}/offline"))
        self.assertEqual(self.guest.get(path).status_code, 404)
        self.data(self.send(self.manager, "DELETE", f"/admin/tracks/{track_id}"))
        self.assertEqual(list(Path(settings.MEDIA_ROOT).rglob("*.wav")), [])
        self.assertEqual(
            self.send(self.manager, "DELETE", f"/admin/tracks/{track_id}").status_code, 404
        )

    def test_playlist_permissions_order_favorites_and_private_filtering(self):
        playlist_id = self.new_playlist()
        base = f"/playlists/{playlist_id}"
        self.assertEqual(self.guest.get("/api/v1" + base).status_code, 404)
        self.assertEqual(self.other.get("/api/v1" + base + "/tracks").status_code, 404)
        self.assertEqual(self.send(self.other, "PUT", base + "/favorite").status_code, 404)
        admin_view = self.data(self.manager.get("/api/v1" + base))["playlist"]
        self.assertFalse(admin_view["can_edit"])
        self.assertTrue(admin_view["can_delete"])
        self.assertEqual(
            self.send(
                self.manager, "PUT", base, {"name": "违规编辑", "bio": None, "is_public": True}
            ).status_code,
            403,
        )
        self.publish(playlist_id, True)
        first, second = self.new_track(approved=True), self.new_track(1, approved=True)
        for track_id in (first, second):
            self.data(self.send(self.owner, "POST", base + "/tracks", {"track_id": track_id}), 201)
        self.assertEqual(
            self.send(self.owner, "POST", base + "/tracks", {"track_id": first}).status_code, 409
        )
        self.data(
            self.send(
                self.owner,
                "POST",
                base + "/tracks/swap",
                {"track_a_id": first, "track_b_id": second},
            )
        )
        items = self.data(self.guest.get("/api/v1" + base + "/tracks"))["items"]
        self.assertEqual([item["track"]["id"] for item in items], [second, first])
        for _ in range(2):
            self.data(self.send(self.other, "PUT", base + "/favorite"))
        self.assertEqual(
            self.data(self.other.get("/api/v1/me/favorites"))["pagination"]["total"], 1
        )
        hot = self.data(self.guest.get("/api/v1/playlists/hot"))["items"]
        self.assertEqual(hot[0]["favorite_count"], 1)
        self.data(self.edit_track(first))
        self.assertEqual(
            self.data(self.guest.get("/api/v1" + base + "/tracks"))["pagination"]["total"], 1
        )
        self.publish(playlist_id, False)
        self.assertEqual(self.data(self.other.get("/api/v1/me/favorites"))["items"], [])
        for _ in range(2):
            self.data(self.send(self.other, "DELETE", base + "/favorite"))
            self.data(self.send(self.owner, "DELETE", base + f"/tracks/{second}"))
        self.data(self.send(self.manager, "DELETE", base))
        self.assertEqual(self.owner.get("/api/v1" + base).status_code, 404)

    def test_extended_library_and_atomic_playlist_batch(self):
        artist, tag, album = self.catalog()
        first = self.new_track(approved=True, artist_ids=[artist], tag_ids=[tag], album_id=album)
        hidden = self.new_track(1, approved=True)
        third = self.new_track(2, approved=True)
        pending = self.new_track(3)
        endpoint = f"/api/v1/tracks?artist_id={artist}&album_id={album}&tag_ids={tag}&sort=title"
        self.assertEqual([item["id"] for item in self.data(self.guest.get(endpoint))["items"]], [first])
        summary = self.data(self.manager.get("/api/v1/admin/statistics/library"))
        self.assertEqual(summary["counts"]["approved"], 3)
        self.assertEqual(summary["pending"]["under_day"], 1)
        self.assertEqual(summary["monthly"][0]["count"], 4)
        self.assertEqual(self.guest.get("/api/v1/admin/statistics/library").status_code, 401)

        playlist = self.new_playlist(public=True)
        path = f"/playlists/{playlist}/tracks"
        batch = path + "/batch"

        def send(action, ids, previous=None, client=None):
            payload = {"action": action, "track_ids": ids}
            if previous:
                payload["previous"] = previous
            return self.send(client or self.owner, "POST", batch, payload)

        self.assertEqual(send("add", [first, pending]).status_code, 404)
        self.assertEqual(self.data(self.guest.get("/api/v1" + path))["items"], [])
        self.assertEqual(send("add", [first, third], client=self.other).status_code, 403)
        self.data(send("add", [first, hidden, third]))
        self.assertEqual(send("add", [first, third]).status_code, 409)
        self.data(self.edit_track(hidden))
        self.data(send("reorder", [third, first], [3, 1]))
        self.assertEqual(send("reorder", [third, first], [3, 1]).status_code, 409)
        items = self.data(self.guest.get("/api/v1" + path))["items"]
        self.assertEqual([(x["track"]["id"], x["position"]) for x in items], [(third, 1), (first, 3)])
        self.assertEqual(query_one("SELECT position FROM playlist_tracks WHERE playlist_id=%s AND track_id=%s", [playlist, hidden])["position"], 2)
        self.data(send("remove", [first, third]))
        self.assertEqual(self.data(self.guest.get("/api/v1" + path))["items"], [])

    def test_comments_visibility_author_and_admin_deletion(self):
        track_id = self.new_track(approved=True)
        base = f"/tracks/{track_id}/comments"
        comment = self.data(self.send(self.other, "POST", base, {"content": "  保留空白  "}), 201)[
            "comment"
        ]
        self.assertTrue(comment["can_delete"])
        self.assertEqual(comment["content"], "  保留空白  ")
        self.assertEqual(self.send(self.other, "POST", base, {"content": "  "}).status_code, 400)
        self.assertFalse(self.data(self.guest.get("/api/v1" + base))["items"][0]["can_delete"])
        self.assertEqual(
            self.send(self.owner, "DELETE", f"/comments/{comment['id']}").status_code, 403
        )
        self.data(self.edit_track(track_id))
        self.assertEqual(self.guest.get("/api/v1" + base).status_code, 404)
        self.assertEqual(self.other.get("/api/v1" + base).status_code, 404)
        self.assertEqual(self.owner.get("/api/v1" + base).status_code, 200)
        self.assertEqual(self.manager.get("/api/v1" + base).status_code, 200)
        self.data(self.send(self.manager, "DELETE", f"/comments/{comment['id']}"))
        self.assertEqual(
            self.send(self.other, "DELETE", f"/comments/{comment['id']}").status_code, 404
        )

    def test_account_deletion_preserves_audio_comments_and_revokes_all_sessions(self):
        track_id = self.new_track(approved=True)
        self.data(
            self.send(
                self.owner, "POST", f"/tracks/{track_id}/comments", {"content": "注销后保留"}
            ),
            201,
        )
        playlist_id = self.new_playlist(True)
        self.data(self.send(self.other, "PUT", f"/playlists/{playlist_id}/favorite"))
        another_session = self.client_for("owner")
        self.assertEqual(
            self.send(self.owner, "DELETE", "/me", {"current_password": "wrong"}).status_code, 401
        )
        self.assertEqual(self.owner.get("/api/v1/me").status_code, 200)
        self.data(self.send(self.owner, "DELETE", "/me", {"current_password": self.password}))
        self.assertEqual(another_session.get("/api/v1/me").status_code, 401)
        track = self.data(self.guest.get(f"/api/v1/tracks/{track_id}"))["track"]
        self.assertIsNone(track["uploader"]["id"])
        comments = self.data(self.guest.get(f"/api/v1/tracks/{track_id}/comments"))["items"]
        self.assertIsNone(comments[0]["author"]["id"])
        self.assertEqual(self.data(self.other.get("/api/v1/me/favorites"))["items"], [])
        self.assertEqual(len(list(Path(settings.MEDIA_ROOT).rglob("*.wav"))), 1)

    def test_statistics_zero_counts_and_deleted_uploads(self):
        artist, tag, album = self.catalog()
        self.new_track(approved=True, tag_ids=[tag])
        self.new_track(1, tag_ids=[tag])
        self.assertEqual(self.owner.get("/api/v1/admin/statistics/tags").status_code, 403)
        counts = self.data(self.manager.get("/api/v1/admin/statistics/tags"))["items"][0]["counts"]
        self.assertEqual(
            counts, {"pending": 1, "approved": 1, "rejected": 0, "offline": 0, "total": 2}
        )
        data = self.data(self.manager.get("/api/v1/admin/statistics/uploads?page_size=1"))
        self.assertEqual(data["pagination"]["total"], 3)
        self.assertEqual(len(data["items"]), 1)
        self.data(self.send(self.owner, "DELETE", "/me", {"current_password": self.password}))
        counts = self.data(self.manager.get("/api/v1/admin/statistics/deleted-uploads"))["counts"]
        self.assertEqual(counts["total"], 2)

    def test_pagination_and_unknown_query_parameters(self):
        for path in (
            "/tracks?page=0",
            "/tracks?page_size=101",
            "/tracks?page=1&page=2",
            "/tags?sort=name",
            "/albums?artist_id=false",
            "/artists?q=" + "a" * 101,
        ):
            self.assertEqual(self.guest.get("/api/v1" + path).status_code, 400, path)
        for path in ("/tracks", "/artists", "/albums", "/tags"):
            data = self.data(self.guest.get("/api/v1" + path + "?page=99"))
            self.assertEqual(data["items"], [])
            self.assertEqual(data["pagination"]["total"], 0)

    def test_concurrent_duplicate_uploads_leave_one_record_and_file(self):
        clients = [self.client_for("owner"), self.client_for("owner")]
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda client: self.upload(7, client=client), clients))
        self.assertEqual(sorted(response.status_code for response in responses), [201, 409])
        self.assertEqual(query_one("SELECT COUNT(*) AS n FROM tracks")["n"], 1)
        self.assertEqual(len(list(Path(settings.MEDIA_ROOT).rglob("*.wav"))), 1)

    def test_concurrent_playlist_additions_preserve_unique_positions(self):
        playlist_id = self.new_playlist()
        ids = [self.new_track(1, approved=True), self.new_track(2, approved=True)]
        clients = [self.client_for("owner"), self.client_for("owner")]
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(
                pool.map(
                    lambda pair: self.send(
                        pair[0], "POST", f"/playlists/{playlist_id}/tracks", {"track_id": pair[1]}
                    ),
                    zip(clients, ids),
                )
            )
        self.assertEqual([response.status_code for response in responses], [201, 201])
        items = self.data(self.owner.get(f"/api/v1/playlists/{playlist_id}/tracks"))["items"]
        self.assertEqual([item["position"] for item in items], [1, 2])

    def test_deleted_reviewer_preserves_history_and_remaining_admin_can_offline(self):
        track_id = self.new_track(approved=True)
        self.data(
            self.send(
                self.manager,
                "PUT",
                f"/admin/users/{self.user_ids['other']}/role",
                {"role": "admin"},
            )
        )
        self.data(self.send(self.manager, "DELETE", "/me", {"current_password": self.password}))
        owner_view = self.data(self.owner.get(f"/api/v1/me/tracks/{track_id}"))["track"]
        self.assertEqual(owner_view["status"], "approved")
        self.assertIsNone(owner_view["review"]["reviewer"]["id"])
        self.assertEqual(self.guest.get(f"/api/v1/tracks/{track_id}").status_code, 200)
        self.data(self.send(self.other, "POST", f"/admin/tracks/{track_id}/offline"))

    def test_same_pending_timestamp_has_stable_id_order(self):
        first, second = self.new_track(1), self.new_track(2)
        with self.admin.cursor() as cursor:
            cursor.execute(
                f"UPDATE `{self.database}`.tracks SET track_created_time='2026-01-01 00:00:00'"
            )
        items = self.data(self.manager.get("/api/v1/admin/tracks?status=pending"))["items"]
        self.assertEqual([item["id"] for item in items], [first, second])
