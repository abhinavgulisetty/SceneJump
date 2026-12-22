import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

SOURCE = str(Path(__file__).resolve().parents[1] / "src")
sys.path.insert(0, SOURCE)
try:
    from scenejump.discovery import discover_videos
finally:
    sys.path.remove(SOURCE)


class TestDiscovery(TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(TemporaryDirectory()))

    def test_discovers_only_videos_once_in_path_order(self) -> None:
        nested = self.root / "collection" / "clips"
        nested.mkdir(parents=True)
        videos = [
            self.root / "a.Mp4",
            nested / "b.MKV",
            nested / "c.avi",
            nested / "d.MoV",
            self.root / "z.WebM",
        ]
        for video in reversed(videos):
            video.touch()
        (nested / "b.srt").touch()
        (self.root / "a.mp4.bak").touch()
        (self.root / "notes").touch()

        self.assertEqual(discover_videos(self.root), videos)

    def test_empty_directory_returns_no_videos(self) -> None:
        self.assertEqual(discover_videos(self.root), [])

    def test_missing_root_raises_file_not_found(self) -> None:
        with self.assertRaises(FileNotFoundError):
            discover_videos(self.root / "missing")

    def test_file_root_raises_not_a_directory(self) -> None:
        video = self.root / "clip.mp4"
        video.touch()
        with self.assertRaises(NotADirectoryError):
            discover_videos(video)

    def test_video_named_directory_is_scanned_but_excluded(self) -> None:
        directory = self.root / "collection.MKV"
        directory.mkdir()
        video = directory / "clip.mp4"
        video.touch()

        self.assertEqual(discover_videos(self.root), [video])
