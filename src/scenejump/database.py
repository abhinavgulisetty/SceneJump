"""SQLite catalog. Each physical path points to one content identity."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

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
