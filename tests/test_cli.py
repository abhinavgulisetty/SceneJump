import json
import os
import subprocess
import sys


def cli(home, *args, code=0, stdin="", **env):
    result = subprocess.run(
        [sys.executable, "-m", "scenejump", *map(str, args)],
        capture_output=True,
        input=stdin,
        text=True,
        env={**os.environ, "SCENEJUMP_HOME": str(home), **env},
    )
    assert result.returncode == code, result.stdout + result.stderr
    return result


def test_doctor(tmp_path):
    assert "FTS5 available" in cli(tmp_path, "doctor", code=1, PATH="").stdout
    (tmp_path / "config.toml").write_text("model=3")
    assert json.loads(cli(tmp_path, "doctor", code=1).stderr)["level"] == "ERROR"


def test_index_and_stats(tmp_path, video):
    summary = cli(tmp_path, "index", video.parent).stdout
    assert "Added 1" in summary
    assert "--transcribe" in summary
    assert "Unchanged 1" in cli(tmp_path, "index", video.parent).stdout
    assert "Videos: 1\nFiles: 1\nDuration: 5.000 s" in cli(tmp_path, "stats").stdout
    assert "ERROR" in cli(tmp_path, "index", video, code=1).stderr


def test_json_and_terminal(tmp_path, video):
    video.with_suffix(".srt").write_text(
        "00:00.100 --> 00:01.900\nHello [red] 世界\n\n00:02.000 --> 00:04.000\ndistributed systems"
    )
    cli(tmp_path, "index", video.parent)
    result = cli(tmp_path, "search", "hello", "--json")
    assert not result.stderr
    assert json.loads(result.stdout) == [
        dict(
            path=str(video),
            source="subtitle",
            start_ms=100,
            end_ms=1900,
            timestamp="00:00:00.100",
            text="Hello [red] 世界",
            before=None,
            after="distributed systems",
        )
    ]
    output = cli(tmp_path, "search", "distributed systems", "--phrase").stdout
    assert "00:00:02.000" in output and "[red]" in output
    assert (
        cli(tmp_path, "search", "hello", "--json", "--page", 2).stdout.strip() == "[]"
    )
    cli(tmp_path, "search", "hello", "--limit", 0, code=2)


def test_player(tmp_path, video):
    import shutil

    video.with_suffix(".srt").write_text("00:03.321 --> 00:04.500\nmachine learning")
    cli(tmp_path, "index", video.parent)
    args = ["search", "machine learning"]
    cli(tmp_path, *args, "--play", "2", code=2)
    assert "Install mpv" in cli(tmp_path, *args, "--play", "1", PATH="", code=1).stderr
    player = tmp_path / "mpv"
    player.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$SCENEJUMP_HOME/args"\n')
    player.chmod(0o700)
    cli(tmp_path, *args, "-i", stdin="1\n", PATH=str(tmp_path))
    assert (tmp_path / "args").read_text().splitlines() == [
        "--no-terminal",
        "--hr-seek=yes",
        "--start=1.321",
        "--",
        str(video),
    ]
    cli(tmp_path, *args, "--play", 1, "--preroll", 5, PATH=str(tmp_path))
    assert "--start=0.000" in (tmp_path / "args").read_text()
    if shutil.which("mpv"):
        (tmp_path / "mpv.conf").write_text("vo=null\nao=null\nframes=1\n")
        cli(tmp_path, *args, "--play", 1, MPV_HOME=str(tmp_path))


def test_mixed_scan_reports_partial_success(tmp_path, video):
    (video.parent / "bad.mkv").write_bytes(b"invalid")
    video.with_suffix(".vtt").write_text("WEBVTT\n\n00:01.230 --> 00:04.000\nHello")
    result = cli(tmp_path, "index", video.parent, code=1)
    assert "bad.mkv" in json.loads(result.stderr)["message"]
    assert "Added 1" in result.stdout and "--transcribe" not in result.stdout
    assert (
        json.loads(cli(tmp_path, "search", "hello", "--json").stdout)[0]["start_ms"]
        == 1230
    )
