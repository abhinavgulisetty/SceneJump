"""Catalog projections used by the local scene browser."""

import sqlite3
import time
from pathlib import Path
from typing import Any

from .catalog import stamp
from .search import RANKED_PAGE, expression


def videos(db: sqlite3.Connection) -> list[dict[str, Any]]:
    videos = {}
    for row in db.execute("""
        SELECT digest, min(path) AS path, duration_ms, width, height,
               coalesce(queued_at, 0) AS queued_at,
               coalesce(position_ms, 0) AS position_ms,
               coalesce(played_at, 0) AS played_at
        FROM videos JOIN files USING(digest) LEFT JOIN viewing USING(digest)
        GROUP BY digest
        ORDER BY path COLLATE NOCASE
    """):
        video = dict(row)
        path = Path(video.pop("path"))
        video.update(name=path.name, folder=path.parent.name, tracks=[])
        videos[video["digest"]] = video
    for track, digest, kind, source in db.execute("""
        SELECT t.id, t.digest, t.kind, min(s.path)
        FROM visible_tracks t LEFT JOIN sidecars s ON s.track=t.id
        WHERE EXISTS (SELECT 1 FROM files WHERE digest=t.digest)
        GROUP BY t.id ORDER BY t.id
    """):
        label = Path(source).name if source else "Speech"
        videos[digest]["tracks"].append(dict(id=track, kind=kind, label=label))
    return list(videos.values())


def watchlist(db: sqlite3.Connection, digest: str, add: bool) -> int:
    """Keep queue order stable on retries, independently of playback."""
    with db:
        row = db.execute(
            """
            INSERT INTO viewing(digest, queued_at)
            SELECT digest, ? FROM videos WHERE digest=?
            ON CONFLICT(digest) DO UPDATE SET queued_at =
                CASE WHEN excluded.queued_at=0 THEN 0
                     WHEN viewing.queued_at=0 THEN excluded.queued_at
                     ELSE viewing.queued_at END
            RETURNING queued_at
            """,
            (time.time_ns() // 1_000_000 if add else 0, digest),
        ).fetchone()
        if row is None:
            raise ValueError("Video unavailable. Refresh the library.")
        return int(row[0])


def progress(db: sqlite3.Connection, digest: str, ms: int) -> int:
    """A position of zero clears resume without changing watchlist membership."""
    now = time.time_ns() // 1_000_000
    with db:
        row = db.execute(
            """
            INSERT INTO viewing(digest, position_ms, played_at)
            SELECT digest, ?, ? FROM videos WHERE digest=?
                AND ? >= 0 AND (duration_ms IS NULL OR ? <= duration_ms)
            ON CONFLICT(digest) DO UPDATE SET
                position_ms=excluded.position_ms, played_at=excluded.played_at
            RETURNING played_at
            """,
            (ms, now, digest, ms, ms),
        ).fetchone()
        if row is None:
            raise ValueError("Cannot save this position. Refresh the library.")
    return now


def transcript(db: sqlite3.Connection, digest: str, track: int) -> list[dict[str, Any]]:
    rows = db.execute(
        """
        SELECT c.id, c.start_ms, c.end_ms, c.text, b.id IS NOT NULL AS saved
        FROM cues c JOIN visible_tracks t ON t.id=c.track
        LEFT JOIN bookmarks b ON b.cue=c.id
        WHERE t.digest=? AND c.track=? ORDER BY c.position
        """,
        (digest, track),
    )
    return [dict(row) for row in rows]


def scenes(
    db: sqlite3.Connection, query: str, phrase: bool, offset: int
) -> dict[str, Any]:
    """A page of ranked hits, or saved lines in most recently saved order."""
    if not 0 <= offset <= 2**31:
        raise ValueError("Invalid offset")
    size = 30
    if query:
        rows = db.execute(
            RANKED_PAGE
            + """
            SELECT digest, track, id, start_ms, text FROM page
            ORDER BY score, start_ms, id
            """,
            (expression(query, phrase), size + 1, offset),
        )
    else:
        rows = db.execute(
            """
            SELECT t.digest, c.track, c.id, c.start_ms, c.text
            FROM bookmarks b JOIN cues c ON c.id=b.cue
            JOIN visible_tracks t ON t.id=c.track
            ORDER BY b.id DESC LIMIT ? OFFSET ?
            """,
            (size + 1, offset),
        )
    items = [dict(row) for row in rows]
    return dict(items=items[:size], more=len(items) > size)


def bookmark(db: sqlite3.Connection, digest: str, cue: int, saved: bool) -> None:
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute(
            """
            SELECT 1 FROM cues c JOIN visible_tracks t ON t.id=c.track
            WHERE t.digest=? AND c.id=?
            """,
            (digest, cue),
        ).fetchone():
            raise ValueError("This line is no longer available. Refresh the library.")
        if saved:
            db.execute("INSERT OR IGNORE INTO bookmarks(cue) VALUES(?)", (cue,))
        else:
            db.execute("DELETE FROM bookmarks WHERE cue=?", (cue,))


def video_file(db: sqlite3.Connection, digest: str) -> Path:
    """Only serve a cataloged, unchanged copy. Try duplicates if one is missing."""
    for name, expected in db.execute(
        "SELECT path, stamp FROM files WHERE digest=? ORDER BY path", (digest,)
    ):
        path = Path(name)
        try:
            if path.is_file() and stamp(path) == expected:
                return path
        except OSError:
            continue
    raise ValueError("Video unavailable or changed. Re-index its directory.")
