"""Durable, resumable transcription jobs, keyed by video content and model."""

import logging
import sqlite3
from collections.abc import Callable
from functools import partial
from pathlib import Path

from .catalog import stamp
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


def run_jobs(
    db: sqlite3.Connection,
    root: Path,
    engine: Transcriber,
    progress: Callable[[Path, int | None, int], None],
) -> tuple[int, int, int]:
    """Process one copy of each unsubtitled video in the scanned directory."""
    root = root.resolve(strict=True)
    completed = cached = failed = 0
    seen: set[str] = set()
    candidates = db.execute("""
        SELECT path,stamp,digest,duration_ms FROM files JOIN videos USING(digest)
        WHERE NOT EXISTS (SELECT 1 FROM visible_tracks t
                          WHERE t.digest=files.digest AND t.kind='subtitle')
        ORDER BY path
    """).fetchall()
    for name, expected, digest, duration in candidates:
        path = Path(name)
        if digest in seen or not path.is_relative_to(root):
            continue
        try:
            if stamp(path) != expected:
                continue
            seen.add(digest)
            if transcribe(db, digest, path, engine, partial(progress, path, duration)):
                completed += 1
            else:
                cached += 1
        except (OSError, RuntimeError) as exc:
            logging.getLogger(__name__).warning("%s: %s", path, exc)
            failed += 1
    return completed, cached, failed
