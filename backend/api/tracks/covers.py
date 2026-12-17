import logging
import os
import re
from contextlib import suppress
from pathlib import Path
from tempfile import NamedTemporaryFile

import mutagen
from django.conf import settings

MAX_COVER_BYTES = 4 * 1024 * 1024
logger = logging.getLogger(__name__)


def cover_content_type(data):
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


def extract_cover(path):
    try:
        audio = mutagen.File(path)
    except (mutagen.MutagenError, ValueError, EOFError):
        return b""
    if audio is None:
        return b""
    pictures = getattr(audio, "pictures", None)
    if pictures is None:
        get_frames = getattr(audio.tags, "getall", None)
        pictures = get_frames("APIC") if get_frames is not None else []
    for picture in sorted(pictures, key=lambda item: item.type != 3):
        data = picture.data
        if 0 < len(data) <= MAX_COVER_BYTES and cover_content_type(data):
            return data
    return b""


def cover_cache_path(audio_hash):
    if re.fullmatch(r"[a-fA-F0-9]{64}", audio_hash):
        return settings.RUNTIME_DIR / "covers-v1" / audio_hash.lower()
    return None


def cached_cover(path, audio_hash):
    cached = cover_cache_path(audio_hash)
    if cached is None:
        return extract_cover(path)
    try:
        return cached.read_bytes()
    except FileNotFoundError:
        pass
    except OSError:
        logger.warning("Could not read cached track artwork")
        return extract_cover(path)

    data = extract_cover(path)
    temporary = None
    try:
        cached.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with NamedTemporaryFile(dir=cached.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
        os.replace(temporary, cached)
    except OSError:
        logger.warning("Could not cache extracted track artwork")
    finally:
        if temporary is not None:
            with suppress(OSError):
                temporary.unlink(missing_ok=True)
    return data
