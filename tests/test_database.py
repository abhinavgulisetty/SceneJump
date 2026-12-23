import sqlite3

import pytest

from scenejump.database import connect, insert_cues
from scenejump.subtitles import Cue


def test_fts_transactions(tmp_path):
    with connect(tmp_path / "test.db") as db:
        with db:
            db.execute("INSERT INTO videos VALUES('id',1000,10,10,'test')")
            db.execute("INSERT INTO tracks VALUES(1,'id','abc','subtitle')")
            insert_cues(db, 1, [Cue(0, 500, "Café world")])
        query = "SELECT rowid FROM dialogue WHERE dialogue MATCH 'cafe'"
        assert len(db.execute(query).fetchall()) == 1
        with pytest.raises(sqlite3.IntegrityError), db:
            insert_cues(db, 1, [Cue(500, 800, "Café again")], 1)
            insert_cues(db, 1, [Cue(0, 500, "conflict")])
        assert len(db.execute(query).fetchall()) == 1
        with db:
            db.execute("DELETE FROM videos")
        assert not db.execute(query).fetchall()
