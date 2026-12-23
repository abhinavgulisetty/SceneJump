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


@pytest.mark.parametrize(
    "field,value",
    [
        ("duration", "nan"),
        ("duration", "1e30"),
        ("codec_name", None),
        ("width", 0),
        ("height", 2**70),
    ],
)
def test_invalid_metadata(tmp_path, monkeypatch, field, value):
    import json
    import subprocess

    stream = {
        "duration": "1.23",
        "width": 320,
        "height": 240,
        "codec_name": "h264",
        field: value,
    }
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args, 0, json.dumps({"streams": [stream]})
        ),
    )
    with pytest.raises(ValueError, match="metadata"):
        probe(tmp_path / "test.webm")
