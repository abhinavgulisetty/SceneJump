import shutil

from scenejump import catalog
from scenejump.database import connect


def test_catalog(video, tmp_path, monkeypatch):
    other = tmp_path / "copy.mov"
    shutil.copyfile(video, other)
    bad = tmp_path / "broken.avi"
    bad.write_bytes(b"oops")
    path = tmp_path / "catalog.sqlite"
    with connect(path) as db:
        assert catalog.scan(db, tmp_path) == catalog.Report(
            added=1, duplicates=1, failed=1
        )
        assert db.execute("SELECT count(*) FROM videos").fetchone()[0] == 1
    bad.unlink()
    with connect(path) as db:
        monkeypatch.setattr(catalog, "fingerprint", lambda path: 1 / 0)
        assert catalog.scan(db, tmp_path).unchanged == 2
        other.unlink()
        assert catalog.scan(db, video.parent).removed == 0
        assert catalog.scan(db, tmp_path).removed == 1
        video.unlink()
        assert catalog.scan(db, tmp_path).removed == 1
        assert db.execute("SELECT count(*) FROM videos").fetchone()[0] == 0


def test_subtitle_refresh_and_dedup(video, tmp_path):
    first = video.with_suffix(".en.srt")
    second = video.with_suffix(".vtt")
    first.write_text("00:00.000 --> 00:01.000\nhello")
    shutil.copyfile(first, second)
    with connect(tmp_path / "library.db") as db:
        assert catalog.scan(db, tmp_path).cues == 1
        assert catalog.scan(db, tmp_path).cues == 0
        first.write_text("00:01.000 --> 00:02.000\ngoodbye")
        second.unlink()
        assert catalog.scan(db, tmp_path).cues == 1
        assert not db.execute(
            "SELECT rowid FROM dialogue WHERE dialogue MATCH 'hello'"
        ).fetchall()
        first.write_text("broken")
        assert catalog.scan(db, tmp_path).failed == 1
        assert db.execute("SELECT text FROM cues").fetchone()[0] == "goodbye"
        first.unlink()
        catalog.scan(db, tmp_path)
        assert not db.execute("SELECT * FROM cues").fetchall()


def test_corrupt_replacement_and_recovery(video, tmp_path):
    original = video.read_bytes()
    video.with_suffix(".srt").write_text("00:00.000 --> 00:01.000\nhello")
    with connect(tmp_path / "db") as db:
        assert catalog.scan(db, tmp_path).cues == 1
        video.write_bytes(b"broken replacement")
        assert catalog.scan(db, tmp_path).failed == 1
        assert not db.execute("SELECT 1 FROM cues").fetchall()
        video.write_bytes(original)
        assert catalog.scan(db, tmp_path).cues == 1
        video.unlink()
        video.mkdir()
        assert catalog.scan(db, tmp_path).removed == 1


def test_resume_scan_after_interrupt(video, tmp_path, monkeypatch):
    shutil.copyfile(video, video.with_name("a.mp4"))
    original = catalog.fingerprint

    def interrupt(path):
        if path == video:
            raise KeyboardInterrupt
        return original(path)

    import pytest

    with monkeypatch.context() as patch, connect(tmp_path / "db") as db:
        patch.setattr(catalog, "fingerprint", interrupt)
        with pytest.raises(KeyboardInterrupt):
            catalog.scan(db, tmp_path)
    with connect(tmp_path / "db") as db:
        assert catalog.scan(db, tmp_path) == catalog.Report(unchanged=1, duplicates=1)
