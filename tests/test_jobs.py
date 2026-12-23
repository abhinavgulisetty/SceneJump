import pytest

from scenejump.catalog import scan
from scenejump.database import connect
from scenejump.jobs import transcribe
from scenejump.search import search
from scenejump.speech import Transcriber
from scenejump.subtitles import Cue


def test_resume_cache_and_visibility(video, tmp_path, monkeypatch):
    starts = []

    def segments(self, path, start):
        starts.append(start)
        if len(starts) == 1:
            yield Cue(0, 1050, "hello")
            raise KeyboardInterrupt
        yield Cue(1100, 2500, self.model)

    monkeypatch.setattr(Transcriber, "segments", segments)
    path = tmp_path / "db"
    engine = Transcriber("tiny", "cpu")
    events = []
    with connect(path) as db:
        scan(db, tmp_path)
        digest = db.execute("SELECT digest FROM videos").fetchone()[0]
        with pytest.raises(KeyboardInterrupt):
            transcribe(db, digest, video, engine, events.append)
        assert not search(db, "hello")
    with connect(path) as db:
        assert transcribe(db, digest, video, engine, events.append)
        assert events == [0, 1050, 1050, 2500]
        assert search(db, "hello")[0].after == "tiny"
        assert not transcribe(db, digest, video, engine, events.append)
        assert transcribe(db, digest, video, Transcriber("base", "cpu"), events.append)
        assert not search(db, "hello")
        assert search(db, "base")[0].source == "speech"
        assert not transcribe(db, digest, video, engine, events.append)
        assert starts == [0, 1050, 0]
        assert len(search(db, "hello")) == 1
        video.with_suffix(".srt").write_text("00:00.100 --> 00:01.100\nhello")
        scan(db, tmp_path)
        assert [h.source for h in search(db, "hello")] == ["subtitle"]


def test_cli_speech(video, tmp_path, monkeypatch):
    import shutil

    from typer.testing import CliRunner

    from scenejump.cli import app

    monkeypatch.setenv("SCENEJUMP_HOME", str(tmp_path))
    shutil.copyfile(video, video.with_suffix(".mov"))
    calls = []

    def simulate(self, path, start):
        calls.append((self.model, self.device))
        yield Cue(0, 1200, "hello")

    monkeypatch.setattr(Transcriber, "segments", simulate)
    runner = CliRunner()
    args = [
        "index",
        str(video.parent),
        "--transcribe",
        "--model",
        "tiny",
        "--device",
        "cpu",
    ]
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.exception
    assert "Transcribed 1" in result.stdout
    assert "00:00:01.200 / 00:00:05.000" in result.stderr
    assert "Cached 1" in runner.invoke(app, args).stdout
    assert "hello" in runner.invoke(app, ["search", "hello"]).stdout
    video.with_suffix(".srt").write_text("00:00.000 --> 00:01.000\nsubtitles")
    assert "Transcribed 0" in runner.invoke(app, [*args[:-4], "--model", "base"]).stdout
    assert calls == [("tiny", "cpu")]
