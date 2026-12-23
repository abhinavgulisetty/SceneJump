import shutil

import pytest

from scenejump.media import Media, fingerprint, probe


def test_probe_and_identify(video):
    assert probe(video) == Media(5000, 160, 90, "mpeg4")
    copy = video.with_suffix(".mov")
    shutil.copyfile(video, copy)
    assert fingerprint(copy) == fingerprint(video)
    copy.write_bytes(b"invalid")
    assert fingerprint(copy) != fingerprint(video)
    with pytest.raises(ValueError):
        probe(copy)


def test_missing_ffprobe(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    with pytest.raises(RuntimeError, match="Install FFmpeg"):
        probe(tmp_path / "movie.mp4")
