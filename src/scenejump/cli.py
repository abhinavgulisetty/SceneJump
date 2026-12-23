"""Terminal interface for SceneJump."""

import logging
import shutil
import sqlite3
from contextlib import closing
from importlib.util import find_spec

import typer
from rich.console import Console

from .config import configure_logging, load_settings

app = typer.Typer(no_args_is_help=True, help="Search local video dialogue.")
console = Console(markup=False, highlight=False)
log = logging.getLogger(__name__)


@app.callback()
def initialize() -> None:
    configure_logging()


@app.command()
def doctor() -> None:
    """Check local tools and SQLite capabilities."""
    settings = load_settings()
    console.print(f"Database: {settings.database}")
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE probe USING fts5(text)")
    console.print(f"SQLite {sqlite3.sqlite_version}: FTS5 available")
    for name, use in [
        ("ffprobe", "indexing"),
        ("ffmpeg", "media conversion"),
        ("mpv", "playback"),
    ]:
        console.print(f"{name} ({use}): {shutil.which(name) or 'missing'}")
    console.print(
        "faster-whisper (optional): "
        + ("installed" if find_spec("faster_whisper") else "missing")
    )
    if not shutil.which("ffprobe"):
        raise typer.Exit(1)


def main() -> None:
    try:
        app()
    except (OSError, ValueError, sqlite3.Error, RuntimeError) as exc:
        log.error("%s", exc)
        raise SystemExit(1) from exc
