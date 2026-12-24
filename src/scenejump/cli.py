"""Terminal interface for SceneJump."""

import json
import logging
import shutil
import sqlite3
from contextlib import closing
from dataclasses import asdict, replace
from importlib.util import find_spec
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from .catalog import scan
from .config import configure_logging, load_settings
from .database import connect
from .jobs import run_jobs
from .playback import play
from .search import search
from .speech import Transcriber
from .subtitles import format_time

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


def show_progress(path: Path, duration: int | None, elapsed: int) -> None:
    total = format_time(duration) if duration else "?"
    typer.echo(f"Transcribing {path.name}: {format_time(elapsed)} / {total}", err=True)


@app.command()
def index(
    directory: Path,
    transcribe: Annotated[
        bool,
        typer.Option(
            "--transcribe", help="Transcribe videos without usable subtitles."
        ),
    ] = False,
    model: Annotated[
        str | None, typer.Option(help="Whisper model name or local directory.")
    ] = None,
    device: Annotated[str | None, typer.Option(help="cpu, cuda or auto.")] = None,
) -> None:
    """Update the catalog for a directory and its subdirectories."""
    settings = load_settings()
    if model is not None:
        settings = replace(settings, model=model)
    if device is not None:
        settings = replace(settings, device=device)
    directory = directory.expanduser()
    speech_requested = transcribe or model is not None or device is not None
    with connect(settings.database) as db:
        report = scan(db, directory)
        if speech_requested:
            engine = Transcriber(settings.model, settings.device)
            done, cached, failed = run_jobs(db, directory, engine, show_progress)
            console.print(
                f"Transcribed {done} | Cached {cached} | Speech failures {failed}"
            )
            report.failed += failed
        elif db.execute("""
            SELECT 1 FROM videos v WHERE NOT EXISTS (
                SELECT 1 FROM visible_tracks t WHERE t.digest=v.digest
            ) LIMIT 1
        """).fetchone():
            console.print(
                "Some videos in the catalog have no dialogue track. Add SRT or VTT sidecars or index their directory with --transcribe (requires the speech extra)."
            )
    console.print(
        f"Added {report.added} | Duplicates {report.duplicates} | Unchanged {report.unchanged} | Removed {report.removed} | Subtitle cues added {report.cues} | Failed {report.failed}"
    )
    if report.failed:
        raise typer.Exit(1)


@app.command()
def stats() -> None:
    """Show catalog size and total known duration."""
    with connect(load_settings().database) as db:
        count, duration = db.execute(
            "SELECT count(*), coalesce(sum(duration_ms),0) FROM videos"
        ).fetchone()
        cues = db.execute(
            "SELECT count(*) FROM cues JOIN visible_tracks ON track=visible_tracks.id"
        ).fetchone()[0]
        paths = db.execute("SELECT count(*) FROM files").fetchone()[0]
        console.print(
            f"Videos: {count}\nFiles: {paths}\nDuration: {duration / 1000:.3f} s\nCues: {cues}"
        )


@app.command()
def ui(
    port: Annotated[
        int, typer.Option(min=0, max=65535, help="Local port (0 picks a free port).")
    ] = 0,
    open_browser: Annotated[
        bool, typer.Option("--open/--no-open", help="Open the UI in your browser.")
    ] = True,
) -> None:
    """Browse videos, search transcripts and save scenes in a local browser."""
    from .web import serve

    serve(load_settings(), port, open_browser)


@app.command("search")
def find(
    query: str,
    phrase: Annotated[
        bool, typer.Option("--phrase", help="Require adjacent words in order.")
    ] = False,
    page: Annotated[int, typer.Option(min=1)] = 1,
    limit: Annotated[int, typer.Option(min=1, max=100)] = 10,
    selection: Annotated[
        int | None, typer.Option("--play", min=1, help="Play result N on this page.")
    ] = None,
    interactive: Annotated[bool, typer.Option("--interactive", "-i")] = False,
    preroll: Annotated[
        float | None, typer.Option(min=0, help="Seconds before the match.")
    ] = None,
    as_json: Annotated[
        bool, typer.Option("--json", help="Write a JSON array.")
    ] = False,
) -> None:
    """Find cues containing all query terms, ranked by relevance."""
    if interactive and (as_json or selection is not None):
        raise typer.BadParameter("Use --interactive without --json or --play")
    settings = load_settings()
    with connect(settings.database) as db:
        hits = search(db, query, phrase=phrase, page=page, limit=limit)
    if selection is not None and selection > len(hits):
        raise typer.BadParameter("No such result on this page", param_hint="--play")
    if as_json:
        typer.echo(json.dumps([asdict(hit) for hit in hits], ensure_ascii=False))
    elif not hits:
        console.print("No matches.")
    else:
        for number, hit in enumerate(hits, 1):
            console.print(f"{number}. {hit.path}  {hit.timestamp}", style="bold cyan")
            if hit.before:
                console.print(f"   {hit.before}", style="dim")
            console.print(f"   {hit.text}", style="bold")
            if hit.after:
                console.print(f"   {hit.after}", style="dim")

        if interactive:
            selection = typer.prompt("Play result (0 cancels)", type=int, default=0)
            if selection == 0:
                return
            if selection is None or not 1 <= selection <= len(hits):
                raise typer.BadParameter("No such result on this page")
    if selection is not None:
        play(hits[selection - 1], settings.preroll if preroll is None else preroll)


def main() -> None:
    try:
        app()
    except (OSError, ValueError, sqlite3.Error, RuntimeError) as exc:
        log.error("%s", exc)
        raise SystemExit(1) from exc
