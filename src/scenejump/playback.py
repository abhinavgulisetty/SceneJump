"""Launch a local player with an absolute, high-resolution start seek."""

import math
import subprocess
from pathlib import Path

from .search import Hit


def play(hit: Hit, preroll: float) -> None:
    if not math.isfinite(preroll) or preroll < 0:
        raise ValueError("Preroll must be a finite non-negative number")
    if not Path(hit.path).is_file():
        raise ValueError(f"Video unavailable: {hit.path}. Re-index its directory.")
    seconds = max(0.0, hit.start_ms / 1000 - preroll)
    try:
        subprocess.run(
            [
                "mpv",
                "--no-terminal",
                "--hr-seek=yes",
                f"--start={seconds:.3f}",
                "--",
                hit.path,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "Install mpv and put it on PATH to play search results"
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            f"mpv exited with status {exc.returncode} for {hit.path}"
        ) from exc
