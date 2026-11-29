import hashlib
import math
import os
import re
from pathlib import Path
from uuid import uuid4

import mutagen
from django.conf import settings
from django.http import HttpResponse, StreamingHttpResponse
from mutagen.flac import FLAC
from mutagen.mp3 import MP3
from mutagen.wave import WAVE

from common.errors import ApiError
from common.resources import field_error
from common.responses import api_response


def save_audio(upload):
    if upload.size > settings.MAX_AUDIO_BYTES:
        raise ApiError("PAYLOAD_TOO_LARGE", "音频最大50 MiB", 413)
    directory = Path(settings.MEDIA_ROOT) / "audio"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = directory / (uuid4().hex + ".upload")
    digest, size = hashlib.sha256(), 0
    created = False
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        created = True
        with os.fdopen(descriptor, "wb") as destination:
            for chunk in upload.chunks():
                size += len(chunk)
                if size > settings.MAX_AUDIO_BYTES:
                    raise ApiError("PAYLOAD_TOO_LARGE", "音频最大50 MiB", 413)
                digest.update(chunk)
                destination.write(chunk)
        try:
            audio = mutagen.File(temporary)
        except (mutagen.MutagenError, ValueError, EOFError):
            raise field_error("audio", "无法解析音频文件") from None
        if audio is None:
            raise field_error("audio", "无法解析音频文件")
        suffix = next(
            (
                ext
                for cls, ext in ((MP3, ".mp3"), (FLAC, ".flac"), (WAVE, ".wav"))
                if isinstance(audio, cls)
            ),
            None,
        )
        if suffix is None:
            raise ApiError("UNSUPPORTED_MEDIA_TYPE", "仅支持 MP3、FLAC、WAV", 415)
        seconds = audio.info.length
        if not math.isfinite(seconds) or seconds <= 0 or seconds > 2147483647:
            raise field_error("audio", "音频时长不合法")
        final = temporary.with_suffix(suffix)
        if final.exists():
            raise RuntimeError("音频存储名称冲突。")
        temporary.rename(final)
        return {
            "path": f"audio/{final.name}",
            "hash": digest.hexdigest(),
            "seconds": math.ceil(seconds),
        }
    except Exception:
        if created:
            temporary.unlink(missing_ok=True)
        raise


def range_bounds(header, size):
    match = re.fullmatch(r"bytes=([0-9]*)-([0-9]*)", header or "")
    if match is None or not any(match.groups()):
        return None
    first, last = match.groups()

    def number(value):
        value = value.lstrip("0") or "0"
        return int(value) if len(value) <= 20 else size + 1

    if not first:
        suffix = number(last)
        if not suffix or not size:
            return "unsatisfiable"
        return max(0, size - suffix), size - 1
    start = number(first)
    end = number(last) if last else size - 1
    if last and start > end:
        return None
    if start >= size:
        return "unsatisfiable"
    return start, min(end, size - 1)


def audio_response(request, path):
    file = path.open("rb")
    size = os.fstat(file.fileno()).st_size
    bounds = range_bounds(request.headers.get("Range"), size) if request.method == "GET" else None
    if bounds == "unsatisfiable":
        file.close()
        response = api_response(
            request, code="RANGE_NOT_SATISFIABLE", message="音频范围无法满足", status=416
        )
        response["Content-Range"] = f"bytes */{size}"
    else:
        start, end = bounds if bounds is not None else (0, size - 1)
        length = max(0, end - start + 1)
        status = 206 if bounds is not None else 200
        content_type = {".mp3": "audio/mpeg", ".flac": "audio/flac", ".wav": "audio/wav"}[
            path.suffix
        ]
        if request.method == "HEAD":
            file.close()
            response = HttpResponse(content_type=content_type, status=status)
        else:

            def chunks():
                try:
                    file.seek(start)
                    remaining = length
                    while remaining:
                        chunk = file.read(min(65536, remaining))
                        if not chunk:
                            break
                        remaining -= len(chunk)
                        yield chunk
                finally:
                    file.close()

            response = StreamingHttpResponse(chunks(), content_type=content_type, status=status)
            response._resource_closers.append(file.close)
        response["Content-Length"] = str(length)
        if bounds is not None:
            response["Content-Range"] = f"bytes {start}-{end}/{size}"
    response["Accept-Ranges"] = "bytes"
    response["Cache-Control"] = "private, no-store"
    return response
