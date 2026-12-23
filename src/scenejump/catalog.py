"""Incremental catalog updates with per-file commits."""

import logging
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from stat import S_ISREG

from .database import insert_cues
from .discovery import discover_library
from .media import fingerprint, probe
from .subtitles import parse

log = logging.getLogger(__name__)


@dataclass
class Report:
    added: int = 0
    duplicates: int = 0
    unchanged: int = 0
    removed: int = 0
    failed: int = 0
    cues: int = 0


def stamp(path: Path) -> str:
    stat = path.stat()
    return f"{stat.st_dev}:{stat.st_ino}:{stat.st_size}:{stat.st_mtime_ns}:{stat.st_ctime_ns}"


def register(db: sqlite3.Connection, path: Path) -> str:
    before = stamp(path)
    row = db.execute(
        "SELECT stamp,digest FROM files WHERE path=?", (str(path),)
    ).fetchone()
    if row and row["stamp"] == before:
        return "unchanged"
    digest = fingerprint(path)
    known = db.execute("SELECT 1 FROM videos WHERE digest=?", (digest,)).fetchone()
    if not known:
        try:
            media = probe(path)
        except ValueError:
            # A changed, unreadable replacement must not play the old file's hits.
            if row and stamp(path) == before:
                with db:
                    db.execute(
                        "DELETE FROM files WHERE path=? AND stamp=?",
                        (str(path), row["stamp"]),
                    )
            raise
    if stamp(path) != before:
        raise ValueError("video changed during indexing")
    with db:
        if row and row["digest"] != digest:
            db.execute("DELETE FROM sidecars WHERE video=?", (str(path),))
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


def sync_subtitles(
    db: sqlite3.Connection, video: Path, subtitles: list[Path], report: Report
) -> None:
    key = str(video)
    digest = db.execute("SELECT digest FROM files WHERE path=?", (key,)).fetchone()[0]
    previous = dict(
        db.execute("SELECT path, stamp FROM sidecars WHERE video=?", (key,))
    )
    obsolete = previous.keys() - {str(s) for s in subtitles}
    with db:
        db.executemany(
            "DELETE FROM sidecars WHERE video=? AND path=?",
            ((key, path) for path in obsolete),
        )
    for path in subtitles:
        try:
            before = stamp(path)
            if previous.get(str(path)) == before:
                continue
            source = fingerprint(path)
            track = db.execute(
                "SELECT id FROM tracks WHERE digest=? AND source=?", (digest, source)
            ).fetchone()
            cues = [] if track else parse(path)
            if stamp(path) != before:
                raise ValueError("subtitles changed during indexing")
            with db:
                if track:
                    track_id = track[0]
                else:
                    track_id = db.execute(
                        "INSERT INTO tracks(digest,source,kind) VALUES(?,?,'subtitle') RETURNING id",
                        (digest, source),
                    ).fetchone()[0]
                    insert_cues(db, track_id, cues)
                db.execute(
                    "INSERT OR REPLACE INTO sidecars VALUES(?,?,?,?)",
                    (key, str(path), before, track_id),
                )
            report.cues += len(cues)
        except (OSError, ValueError) as exc:
            report.failed += 1
            log.warning("%s: %s", path, exc)


def scan(db: sqlite3.Connection, root: Path) -> Report:
    root = root.resolve(strict=True)
    report = Report()

    def error(exc: OSError) -> None:
        report.failed += 1
        log.warning("%s", exc)

    for path, subtitles in discover_library(root, error):
        try:
            status = register(db, path)
            sync_subtitles(db, path, subtitles, report)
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
                if not S_ISREG(previous.stat().st_mode):
                    missing.append((str(previous),))
            except (FileNotFoundError, NotADirectoryError):
                missing.append((str(previous),))
            except OSError:
                continue
    with db:
        db.executemany("DELETE FROM files WHERE path=?", missing)
        db.execute(
            "DELETE FROM videos WHERE NOT EXISTS (SELECT 1 FROM files WHERE files.digest=videos.digest)"
        )
        db.execute(
            "DELETE FROM tracks WHERE kind='subtitle' AND NOT EXISTS (SELECT 1 FROM sidecars WHERE sidecars.track=tracks.id)"
        )
    report.removed = len(missing)
    return report
