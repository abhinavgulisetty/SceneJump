from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from scenejump.discovery import discover_videos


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


def test_sidecars_and_cycles(tmp_path):
    from scenejump.discovery import discover_library

    names = ["a.mp4", "a.SRT", "A.en.us.VTT", "a.b.mov", "a.b.en.srt", "a2.srt"]
    for name in names:
        (tmp_path / name).touch()
    (tmp_path / "loop").symlink_to(tmp_path, target_is_directory=True)
    results = dict(discover_library(tmp_path))
    assert results[tmp_path / "a.mp4"] == [tmp_path / "A.en.us.VTT", tmp_path / "a.SRT"]
    assert results[tmp_path / "a.b.mov"] == [tmp_path / "a.b.en.srt"]
