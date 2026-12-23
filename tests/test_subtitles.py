import pytest

from scenejump.subtitles import Cue, format_time, parse, timestamp


def test_srt(tmp_path, caplog):
    path = tmp_path / "test.srt"
    path.write_text(
        "1\r\n01:02:03,4 --> 01:02:04,050\r\n<i>夜</i>\r\n&amp; day\r\n\r\n2\r\nbad --> 0\r\nnoise",
        encoding="utf-16",
    )
    assert parse(path) == [Cue(3723400, 3724050, "夜 & day")]
    assert "malformed" in caplog.text
    assert format_time(timestamp("120:00:00,02")) == "120:00:00.020"


def test_vtt(tmp_path):
    path = tmp_path / "test.vtt"
    path.write_text(
        """WEBVTT

NOTE hidden
00:01.100 --> 00:02.000
ignore

cue 2
00:03.123 --> 00:05.000 align:start
<v John><c.red>Hello</c> 🌍

00:00:01.231 --> 00:02.100
one < two""",
        encoding="utf-8-sig",
    )
    assert parse(path) == [Cue(1231, 2100, "one < two"), Cue(3123, 5000, "Hello 🌍")]


@pytest.mark.parametrize(
    "data",
    [
        b"\xff",
        b"",
        b"00:60.010 --> 00:00.000\nx",
        b"00:02.000 --> 00:01.000\nx",
        b"00:00.000 --> 00:01.000",
    ],
)
def test_invalid(tmp_path, data):
    path = tmp_path / "test.vtt"
    path.write_bytes(data)
    with pytest.raises(ValueError):
        parse(path)
