"""Launch a local player with an absolute, high-resolution start seek."""

import math
import subprocess
from pathlib import Path

from .search import Hit


def launch(path: str, start_ms: int, preroll: float) -> subprocess.Popen[bytes]:
    if not math.isfinite(preroll) or preroll < 0:
        raise ValueError("Preroll must be a finite non-negative number")
    if not Path(path).is_file():
        raise ValueError(f"Video unavailable: {path}. Re-index its directory.")
    seconds = max(0.0, start_ms / 1000 - preroll)
    try:
        return subprocess.Popen(
            [
                "mpv",
                "--no-terminal",
                "--hr-seek=yes",
                f"--start={seconds:.3f}",
                "--",
                path,
            ],
            stdout=subprocess.DEVNULL,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "Install mpv and put it on PATH to play search results"
        ) from exc


def play(hit: Hit, preroll: float) -> None:
    status = launch(hit.path, hit.start_ms, preroll).wait()
    if status:
        raise RuntimeError(f"mpv exited with status {status} for {hit.path}")
