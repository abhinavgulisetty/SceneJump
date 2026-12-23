"""Read SRT and WebVTT cues into a common millisecond timeline."""

import html
import logging
import re
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)
TIME = re.compile(r"(?:(\d+):)?([0-5]?\d):([0-5]\d)[,.](\d{1,3})")
TAG = re.compile(r"</?(?:b|i|u|v|c|ruby|rt|lang|font)(?:[ .][^>]*)?>|<\d[\d:.]*>", re.I)


@dataclass(frozen=True)
class Cue:
    start_ms: int
    end_ms: int
    text: str


def timestamp(value: str) -> int:
    match = TIME.fullmatch(value)
    if not match:
        raise ValueError(f"Invalid time {value}")
    hours, minutes, seconds, fraction = match.groups()
    return ((int(hours or 0) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(
        fraction.ljust(3, "0")
    )


def format_time(ms: int) -> str:
    seconds, fraction = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{fraction:03}"


def parse(path: Path) -> list[Cue]:
    raw = path.read_bytes()
    source = raw.decode(
        "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    )
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    cues = []
    for number, block in enumerate(re.split(r"\n[ \t]*\n+", source.strip()), 1):
        lines = block.strip().splitlines()
        if not lines or lines[0].split()[0] in {"WEBVTT", "STYLE", "REGION", "NOTE"}:
            continue
        try:
            if "-->" not in lines[0]:
                lines.pop(0)
            left, right = lines.pop(0).split("-->")
            start, end = timestamp(left.strip()), timestamp(right.split()[0])
            text = " ".join(html.unescape(TAG.sub("", " ".join(lines))).split())
            if not text or end <= start or end > 2**63 - 1 or "\x00" in text:
                raise ValueError("empty cue or invalid interval")
            cues.append(Cue(start, end, text))
        except (ValueError, IndexError):
            log.warning("%s: skipping malformed cue block %d", path, number)
    if not cues:
        raise ValueError(f"{path}: no usable subtitle cues")
    return sorted(cues, key=lambda cue: cue.start_ms)
