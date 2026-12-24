"""Literal FTS5 queries with per-track context."""

import sqlite3
from dataclasses import dataclass

from .subtitles import format_time


@dataclass(frozen=True)
class Hit:
    path: str
    source: str
    start_ms: int
    end_ms: int
    timestamp: str
    text: str
    before: str | None
    after: str | None


RANKED_PAGE = """
WITH page AS (
    SELECT c.*, t.digest, t.kind, rank AS score
    FROM dialogue
    JOIN cues c ON c.id=dialogue.rowid
    JOIN visible_tracks t ON t.id=c.track
    WHERE dialogue MATCH ?
    ORDER BY rank, c.start_ms, c.id
    LIMIT ? OFFSET ?
)
"""

SQL = (
    RANKED_PAGE
    + """
SELECT (SELECT min(path) FROM files WHERE digest=c.digest) AS video,
       c.kind, c.start_ms, c.end_ms, c.text, prev.text, following.text
FROM page c
LEFT JOIN cues prev ON prev.track=c.track AND prev.position=c.position-1
LEFT JOIN cues following ON following.track=c.track AND following.position=c.position+1
ORDER BY c.score, c.start_ms, c.id
"""
)


def expression(query: str, phrase: bool) -> str:
    query = query.strip()
    if not query or "\x00" in query or len(query) > 1000:
        raise ValueError("Enter between 1 and 1000 characters without NUL")
    # Treat operators and punctuation as user text, never as FTS instructions.
    terms = [query] if phrase else query.split()
    return " AND ".join('"' + term.replace('"', '""') + '"' for term in terms)


def search(
    db: sqlite3.Connection,
    query: str,
    *,
    phrase: bool = False,
    page: int = 1,
    limit: int = 10,
) -> list[Hit]:
    if not 1 <= limit <= 100 or not 1 <= page <= 2**31:
        raise ValueError("Use a positive page and a limit of 1 to 100")
    return [
        Hit(path, kind, start, end, format_time(start), text, before, after)
        for path, kind, start, end, text, before, after in db.execute(
            SQL, (expression(query, phrase), limit, (page - 1) * limit)
        )
    ]
