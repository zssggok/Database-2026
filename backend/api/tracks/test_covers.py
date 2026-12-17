from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from api.tracks.covers import cached_cover, extract_cover

JPEG = b"\xff\xd8\xffcover"
PNG = b"\x89PNG\r\n\x1a\nback"
HASH = "a" * 64


class CoverTests(SimpleTestCase):
    def test_extract_prefers_front_and_ignores_unsupported_images(self):
        pictures = [
            SimpleNamespace(type=4, data=PNG),
            SimpleNamespace(type=3, data=b"<svg/>"),
            SimpleNamespace(type=3, data=JPEG),
        ]
        with patch("api.tracks.covers.mutagen.File", return_value=SimpleNamespace(pictures=pictures)):
            self.assertEqual(extract_cover(Path("song.flac")), JPEG)

    def test_cache_keeps_both_images_and_missing_cover_results(self):
        with TemporaryDirectory() as temporary, self.settings(RUNTIME_DIR=Path(temporary)):
            with patch("api.tracks.covers.extract_cover", side_effect=[JPEG, b""]) as extract:
                for _ in range(2):
                    self.assertEqual(cached_cover(Path("song.mp3"), HASH), JPEG)
                    self.assertEqual(cached_cover(Path("no-cover.wav"), "b" * 64), b"")
                self.assertEqual(extract.call_count, 2)

    def test_cover_requires_login_before_returning_even_a_cached_response(self):
        url = "/api/v1/tracks/1/cover"
        tag = f'"cover-v1-{HASH}"'
        self.assertEqual(self.client.get(url, HTTP_IF_NONE_MATCH=tag).status_code, 401)
        actor = {"id": 2, "role": "user"}
        row = {"track_audio_hash": HASH, "track_audio_path": "audio/song.mp3"}
        with (
            patch("api.tracks.views.require_user", return_value=actor),
            patch("api.tracks.views.services.get_track", return_value=row) as get_track,
            patch("api.tracks.views.services.audio_path", return_value=Path("song.mp3")),
            patch("api.tracks.views.cached_cover", return_value=JPEG) as get_cover,
        ):
            response = self.client.get(url)
            self.assertEqual(response.content, JPEG)
            self.assertEqual(response["Content-Type"], "image/jpeg")
            self.assertEqual(response["Cache-Control"], "private, no-cache")
            self.assertEqual(self.client.get(url, HTTP_IF_NONE_MATCH=tag).status_code, 304)
            self.assertEqual(self.client.head(url)["Content-Length"], str(len(JPEG)))
            get_track.assert_called_with(1, actor, "visible")
            get_cover.return_value = b""
            self.assertEqual(self.client.get(url).status_code, 404)
