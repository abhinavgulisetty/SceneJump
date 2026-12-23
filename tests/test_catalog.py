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
