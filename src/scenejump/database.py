"""SQLite catalog. Each physical path points to one content identity."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from .subtitles import Cue

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    digest TEXT PRIMARY KEY,
    duration_ms INTEGER, width INTEGER NOT NULL, height INTEGER NOT NULL, codec TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS files (
    path TEXT PRIMARY KEY, stamp TEXT NOT NULL,
    digest TEXT NOT NULL REFERENCES videos(digest)
);
CREATE INDEX IF NOT EXISTS files_video ON files(digest, path);
CREATE TABLE IF NOT EXISTS tracks (
    id INTEGER PRIMARY KEY, digest TEXT NOT NULL REFERENCES videos ON DELETE CASCADE,
    source TEXT NOT NULL, kind TEXT NOT NULL, UNIQUE(digest, source)
);
CREATE TABLE IF NOT EXISTS sidecars (
    video TEXT NOT NULL REFERENCES files(path) ON DELETE CASCADE,
    path TEXT NOT NULL, stamp TEXT NOT NULL,
    track INTEGER NOT NULL REFERENCES tracks ON DELETE CASCADE,
    PRIMARY KEY(video, path)
);
CREATE INDEX IF NOT EXISTS sidecars_track ON sidecars(track);
CREATE VIEW IF NOT EXISTS visible_tracks AS
SELECT t.* FROM tracks t
WHERE (t.kind='subtitle' AND EXISTS (SELECT 1 FROM sidecars WHERE track=t.id))
OR (t.kind='speech' AND NOT EXISTS (
    SELECT 1 FROM tracks sub JOIN sidecars s ON s.track=sub.id
    WHERE sub.digest=t.digest AND sub.kind='subtitle'
));
CREATE TABLE IF NOT EXISTS cues (
    id INTEGER PRIMARY KEY, track INTEGER NOT NULL REFERENCES tracks ON DELETE CASCADE,
    position INTEGER NOT NULL, start_ms INTEGER NOT NULL, end_ms INTEGER NOT NULL,
    text TEXT NOT NULL, UNIQUE(track, position)
);
CREATE TABLE IF NOT EXISTS bookmarks (
    id INTEGER PRIMARY KEY,
    cue INTEGER NOT NULL UNIQUE REFERENCES cues ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS viewing (
    digest TEXT PRIMARY KEY REFERENCES videos ON DELETE CASCADE,
    queued_at INTEGER NOT NULL DEFAULT 0,
    position_ms INTEGER NOT NULL DEFAULT 0,
    played_at INTEGER NOT NULL DEFAULT 0
);
CREATE VIRTUAL TABLE IF NOT EXISTS dialogue USING fts5(
    text, content='cues', content_rowid='id', tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS cue_insert AFTER INSERT ON cues BEGIN
    INSERT INTO dialogue(rowid,text) VALUES(new.id,new.text);
END;
CREATE TRIGGER IF NOT EXISTS cue_delete AFTER DELETE ON cues BEGIN
    INSERT INTO dialogue(dialogue,rowid,text) VALUES('delete',old.id,old.text);
END;
"""


@contextmanager
def connect(path: Path) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with closing(sqlite3.connect(path, timeout=15)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        yield db


def insert_cues(
    db: sqlite3.Connection, track: int, cues: list[Cue], offset: int = 0
) -> None:
    """Insert immutable cues in the caller's transaction."""
    db.executemany(
        "INSERT INTO cues(track,position,start_ms,end_ms,text) VALUES(?,?,?,?,?)",
        ((track, i, c.start_ms, c.end_ms, c.text) for i, c in enumerate(cues, offset)),
    )
