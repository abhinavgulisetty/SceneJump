"""Identify video content and inspect the first playable video stream."""

import hashlib
import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Media:
    duration_ms: int | None
    width: int
    height: int
    codec: str


def fingerprint(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def probe(path: Path) -> Media:
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-select_streams",
                "V:0",
                "-show_entries",
                "stream=width,height,codec_name,duration:format=duration",
                "-of",
                "json",
                str(path.absolute()),
            ],
            capture_output=True,
            timeout=45,
            check=True,
        )
        info = json.loads(result.stdout)
        stream = info["streams"][0]
        width, height = int(stream["width"]), int(stream["height"])
        codec = stream["codec_name"]
        if not isinstance(codec, str) or not codec:
            raise ValueError("missing codec")
        if not (0 < min(width, height) <= max(width, height) <= 2**31 - 1):
            raise ValueError("invalid dimensions")
        duration = info.get("format", {}).get("duration") or stream.get("duration")
        seconds = float(duration) if duration and duration != "N/A" else None
        if seconds is not None and (
            not math.isfinite(seconds) or seconds < 0 or seconds * 1000 >= 2**63
        ):
            raise ValueError("invalid duration")
        return Media(
            round(seconds * 1000) if seconds is not None else None,
            width,
            height,
            codec,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("Install FFmpeg with ffprobe to index videos") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("ffprobe timed out") from exc
    except subprocess.CalledProcessError as exc:
        raise ValueError(
            exc.stderr.decode(errors="replace").strip() or "ffprobe failed"
        ) from exc
    except (
        AttributeError,
        TypeError,
        IndexError,
        KeyError,
        ValueError,
        OverflowError,
    ) as exc:
        raise ValueError("Missing or invalid video metadata") from exc
