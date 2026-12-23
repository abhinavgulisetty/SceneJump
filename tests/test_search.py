import pytest

from scenejump.catalog import scan
from scenejump.database import connect
from scenejump.search import search


def test_rank_context_and_pages(video, tmp_path):
    video.with_suffix(".srt").write_text("""00:00.000 --> 00:01.000
distributed, local and remote systems

00:01.234 --> 00:02.000
distributed systems

00:02.000 --> 00:03.000
café OR tea""")
    with connect(tmp_path / "db") as db:
        scan(db, tmp_path)
        hits = search(db, "distributed systems")
        assert [hit.start_ms for hit in hits] == [1234, 0]
        assert hits[0].before == hits[1].text
        assert hits[0].after == "café OR tea"
        assert hits[0].timestamp == "00:00:01.234"
        assert search(db, "distributed systems", phrase=True) == hits[:1]
        assert search(db, "distributed systems", page=2, limit=1) == hits[1:]
        assert search(db, "distributed systems", page=3, limit=1) == []
        assert search(db, 'cafe "OR"')[0].text == hits[0].after
        assert not search(db, '* OR ("')
        with pytest.raises(ValueError):
            search(db, " ")


def test_page_edges_still_include_neighbors(video, tmp_path):
    video.with_suffix(".srt").write_text(
        "\n\n".join(f"00:0{i}.000 --> 00:0{i + 1}.000\nsame {i}" for i in range(5))
    )
    with connect(tmp_path / "db") as db:
        scan(db, tmp_path)
        first, second = search(db, "same", page=2, limit=2)
        assert (first.before, first.text, second.text, second.after) == (
            "same 1",
            "same 2",
            "same 3",
            "same 4",
        )
