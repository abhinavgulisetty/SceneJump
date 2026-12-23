"""Scan once per directory without following directory symlinks."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path
from stat import S_ISDIR

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm"}


def discover_library(
    root: Path, on_error: Callable[[OSError], None] | None = None
) -> Iterator[tuple[Path, list[Path]]]:
    """Associate plain and language-qualified sidecars with the longest video stem."""
    if not S_ISDIR(root.stat().st_mode):
        raise NotADirectoryError(root)
    for directory, folders, names in os.walk(root, onerror=on_error):
        folders.sort()
        videos = []
        subtitles = []
        for name in sorted(names):
            path = Path(directory) / name
            suffix = path.suffix.lower()
            if suffix in VIDEO_EXTENSIONS and path.is_file():
                videos.append(path)
            elif suffix in {".srt", ".vtt"} and path.is_file():
                subtitles.append(path)
        tracks: dict[str, list[Path]] = {v.stem.casefold(): [] for v in videos}
        for sub in subtitles:
            stem = sub.stem.casefold()
            while stem:
                if stem in tracks:
                    tracks[stem].append(sub)
                    break
                stem = stem.rpartition(".")[0]
        for video in videos:
            yield video, tracks[video.stem.casefold()]


def discover_videos(root: Path) -> list[Path]:
    """Return video files under root in sorted path order."""
    return sorted(path for path, _ in discover_library(root))
