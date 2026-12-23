from pathlib import Path
from stat import S_ISDIR

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".webm"}


def discover_videos(root: Path) -> list[Path]:
    """Return video files under root in sorted path order.

    Raise FileNotFoundError for a missing root and NotADirectoryError
    if the root is not a directory.
    """
    if not S_ISDIR(root.stat().st_mode):
        raise NotADirectoryError(root)

    return sorted(
        path
        for path in root.rglob("*")
        if path.suffix.lower() in VIDEO_EXTENSIONS and path.is_file()
    )
