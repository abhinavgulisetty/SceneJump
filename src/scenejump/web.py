"""Loopback-only browser for a single local catalog."""

import json
import mimetypes
import re
import secrets
import sqlite3
import subprocess
import webbrowser
from contextlib import closing
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Semaphore, Thread
from urllib.parse import parse_qsl

from . import library
from .config import Settings
from .database import connect
from .playback import launch

ASSETS = Path(__file__).with_name("static")
TYPES = {
    "": "text/html",
    "app.js": "text/javascript",
    "app.css": "text/css",
    "icon.svg": "image/svg+xml",
}
thumbnail_slots = Semaphore(2)


@lru_cache(maxsize=96)
def frame(path: Path, digest: str, ms: int | None) -> bytes:
    """Cache by content as well as path, including across a catalog refresh."""
    seek = [] if ms is None else ["-ss", f"{ms / 1000:.3f}"]
    scale = "scale=320:-2,thumbnail=20" if ms is None else "scale=960:-2"
    with thumbnail_slots:
        return subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-protocol_whitelist",
                "file",
                "-threads",
                "1",
                *seek,
                "-i",
                str(path),
                "-map",
                "0:V:0",
                "-frames:v",
                "1",
                "-vf",
                scale,
                "-threads",
                "1",
                "-f",
                "image2pipe",
                "-c:v",
                "mjpeg",
                "-",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=12,
            check=True,
        ).stdout


def timestamp(value: str) -> int:
    ms = int(value)
    if not 0 <= ms < 2**63:
        raise ValueError("Invalid timestamp")
    return ms


def byte_range(header: str, size: int) -> tuple[int, int]:
    """Return start and inclusive end for a browser's single-range seek."""
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
    if not match or not any(match.groups()):
        raise ValueError
    first, last = match.groups()
    start = int(first) if first else max(0, size - int(last))
    end = min(size - 1, int(last)) if first and last else size - 1
    if start > end:
        raise ValueError
    return start, end


class BrowserServer(ThreadingHTTPServer):
    def __init__(self, settings: Settings, port: int):
        self.settings = settings
        self.prefix = f"/{secrets.token_urlsafe(24)}/"
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.url = f"http://{self.host}{self.prefix}"


class Handler(BaseHTTPRequestHandler):
    server: BrowserServer
    timeout = 30

    def log_message(self, format: str, *args: object) -> None:
        # Request paths include the session secret and private search terms.
        pass

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        super().end_headers()

    def reply(self, data: bytes, mime: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def stream(self, path: Path) -> None:
        with path.open("rb") as video:
            size = video.seek(0, 2)
            header = self.headers.get("Range")
            try:
                start, end = byte_range(header, size) if header else (0, size - 1)
            except ValueError:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
            self.send_response(206 if header else 200)
            if header:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header(
                "Content-Type", mimetypes.guess_type(path.name)[0] or "video/mp4"
            )
            self.send_header("Accept-Ranges", "bytes")
            remaining = end - start + 1
            self.send_header("Content-Length", str(remaining))
            self.end_headers()
            if self.command == "HEAD":
                return
            video.seek(start)
            while remaining and (chunk := video.read(min(256 * 1024, remaining))):
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def dispatch(self) -> None:
        if self.headers.get("Host") != self.server.host or not self.path.startswith(
            self.server.prefix
        ):
            self.send_error(404)
            return
        route, _, params = self.path[len(self.server.prefix) :].partition("?")
        post = self.command == "POST"
        if post and self.headers.get("X-SceneJump") != "1":
            self.send_error(403)
            return
        if not post and route in TYPES:
            self.reply(
                (ASSETS / (route or "index.html")).read_bytes(),
                TYPES[route] + "; charset=utf-8",
            )
            return
        args = dict(parse_qsl(params, max_num_fields=6))
        digest = args.get("video", "")
        settings = self.server.settings
        result: object
        with closing(sqlite3.connect(settings.database)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            if post:
                result = {}
                if route in ("save", "remove"):
                    library.bookmark(db, digest, int(args["cue"]), route == "save")
                elif route in ("queue", "unqueue"):
                    result = {
                        "queued_at": library.watchlist(db, digest, route == "queue")
                    }
                elif route == "progress":
                    result = {
                        "played_at": library.progress(db, digest, timestamp(args["ms"]))
                    }
                elif route == "play":
                    path = library.video_file(db, digest)
                    start = timestamp(args["ms"])
                    player = launch(str(path), start, settings.preroll)
                    Thread(target=player.wait, daemon=True).start()
                else:
                    self.send_error(404)
                    return
            elif route == "library":
                db.execute("BEGIN")
                result = library.videos(db)
            elif route == "transcript":
                result = library.transcript(db, digest, int(args["track"]))
            elif route == "scenes":
                result = library.scenes(
                    db,
                    args.get("q", ""),
                    args.get("phrase") == "1",
                    int(args.get("offset", "0")),
                )
            elif route == "video":
                self.stream(library.video_file(db, digest))
                return
            elif route in ("thumbnail", "frame"):
                ms = timestamp(args["ms"]) if route == "frame" else None
                self.reply(
                    frame(library.video_file(db, digest), digest, ms), "image/jpeg"
                )
                return
            else:
                self.send_error(404)
                return
        self.reply(json.dumps(result).encode(), "application/json")

    def do_GET(self) -> None:
        try:
            self.dispatch()
        except (ConnectionError, TimeoutError):
            pass  # The browser dropped a stream on seek or navigation.
        except (KeyError, OverflowError, ValueError, RuntimeError) as exc:
            self.reply(str(exc).encode(), "text/plain; charset=utf-8", 400)
        except (OSError, sqlite3.Error, subprocess.SubprocessError):
            self.reply(b"Unable to read the local catalog or video.", "text/plain", 500)

    do_HEAD = do_POST = do_GET


def serve(settings: Settings, port: int, open_browser: bool) -> None:
    with connect(settings.database):
        pass  # Initialize the schema once, before accepting requests.
    with BrowserServer(settings, port) as server:
        print(
            f"SceneJump is running at {server.url}\nPress Ctrl+C to stop.", flush=True
        )
        if open_browser:
            Thread(target=webbrowser.open, args=(server.url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
