"""Durable, resumable transcription jobs, keyed by video content and model."""

import sqlite3
from collections.abc import Callable
from pathlib import Path

from .database import insert_cues
from .speech import Transcriber


def transcribe(
    db: sqlite3.Connection,
    digest: str,
    path: Path,
    engine: Transcriber,
    progress: Callable[[int], None],
) -> bool:
    """Return False for a cache hit. Publish only complete tracks."""
    source = f"whisper:{engine.model}"
    with db:
        db.execute(
            "INSERT OR IGNORE INTO tracks(digest,source,kind) VALUES(?,?,'partial')",
            (digest, source),
        )
        track, kind = db.execute(
            "SELECT id,kind FROM tracks WHERE digest=? AND source=?", (digest, source)
        ).fetchone()
    if kind == "partial":
        offset, start = db.execute(
            "SELECT count(*), coalesce(max(end_ms),0) FROM cues WHERE track=?", (track,)
        ).fetchone()
        progress(start)
        for cue in engine.segments(path, start):
            with db:
                insert_cues(db, track, [cue], offset)
            offset += 1
            progress(cue.end_ms)
    if kind != "speech":
        with db:
            db.execute(
                "UPDATE tracks SET kind='cached' WHERE digest=? AND kind='speech'",
                (digest,),
            )
            db.execute("UPDATE tracks SET kind='speech' WHERE id=?", (track,))
    return bool(kind == "partial")
