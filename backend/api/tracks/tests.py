from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings

from api.tracks.media import range_bounds, save_audio


class AudioRangeTests(SimpleTestCase):
    def test_storage_collision_does_not_delete_existing_file(self):
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=Path(directory)):
            folder = Path(directory) / "audio"
            folder.mkdir()
            existing = folder / "existing.upload"
            existing.write_bytes(b"existing content")
            with patch("api.tracks.media.uuid4", return_value=SimpleNamespace(hex="existing")):
                with self.assertRaises(FileExistsError):
                    save_audio(SimpleUploadedFile("file.wav", b"new content"))
            self.assertEqual(existing.read_bytes(), b"existing content")

    def test_ranges_and_invalid_headers(self):
        cases = {
            "bytes=0-9": (0, 9),
            "bytes=90-": (90, 99),
            "bytes=-10": (90, 99),
            "bytes=0-999": (0, 99),
            "bytes=-999": (0, 99),
            "bytes=100-": "unsatisfiable",
            "bytes=-0": "unsatisfiable",
            "bytes=8-2": None,
            "bytes=-": None,
            "items=0-1": None,
            "bytes=0-1,5-8": None,
            "bad": None,
            "bytes=" + "9" * 100 + "-": "unsatisfiable",
        }
        for header, expected in cases.items():
            with self.subTest(header=header):
                self.assertEqual(range_bounds(header, 100), expected)
