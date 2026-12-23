"""Incremental catalog updates with per-file commits."""

import logging
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from .discovery import discover_videos
from .media import fingerprint, probe

log = logging.getLogger(__name__)


@dataclass
class Report:
    added: int = 0
    duplicates: int = 0
    unchanged: int = 0
    removed: int = 0
    failed: int = 0


def stamp(path: Path) -> str:
    stat = path.stat()
    return f"{stat.st_dev}:{stat.st_ino}:{stat.st_size}:{stat.st_mtime_ns}:{stat.st_ctime_ns}"


def register(db: sqlite3.Connection, path: Path) -> str:
    before = stamp(path)
    row = db.execute("SELECT stamp FROM files WHERE path=?", (str(path),)).fetchone()
    if row and row["stamp"] == before:
        return "unchanged"
    digest = fingerprint(path)
    known = db.execute("SELECT 1 FROM videos WHERE digest=?", (digest,)).fetchone()
    if not known:
        media = probe(path)
    if stamp(path) != before:
        raise ValueError("video changed during indexing")
    with db:
        if not known:
            db.execute(
                "INSERT OR IGNORE INTO videos VALUES(?,?,?,?,?)",
                (digest, media.duration_ms, media.width, media.height, media.codec),
            )
        db.execute(
            """INSERT INTO files(path,stamp,digest) VALUES(?,?,?)
                    ON CONFLICT(path) DO UPDATE SET stamp=excluded.stamp,digest=excluded.digest""",
            (str(path), before, digest),
        )
    return "duplicates" if known else "added"


def scan(db: sqlite3.Connection, root: Path) -> Report:
    root = root.resolve(strict=True)
    report = Report()
    for path in discover_videos(root):
        try:
            status = register(db, path)
            setattr(report, status, getattr(report, status) + 1)
        except (OSError, ValueError) as exc:
            report.failed += 1
            log.warning("%s: %s", path, exc)
    # Only prune confirmed deletions inside this scan, never inaccessible subtrees.
    missing = []
    for row in db.execute("SELECT path FROM files"):
        previous = Path(row["path"])
        if previous.is_relative_to(root):
            try:
                previous.stat()
            except (FileNotFoundError, NotADirectoryError):
                missing.append((str(previous),))
            except OSError:
                continue
    with db:
        db.executemany("DELETE FROM files WHERE path=?", missing)
        db.execute(
            "DELETE FROM videos WHERE NOT EXISTS (SELECT 1 FROM files WHERE files.digest=videos.digest)"
        )
    report.removed = len(missing)
    return report
