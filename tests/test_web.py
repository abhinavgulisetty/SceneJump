import json
from http.client import HTTPConnection
from threading import Thread
from unittest.mock import Mock
from urllib.parse import urlencode

import pytest

from scenejump import web
from scenejump.catalog import scan
from scenejump.config import Settings
from scenejump.database import connect, insert_cues
from scenejump.subtitles import Cue


@pytest.fixture
def server(tmp_path):
    settings = Settings(tmp_path / "index.sqlite3", preroll=1.25)
    with connect(settings.database):
        pass
    with web.BrowserServer(settings, 0) as server:
        thread = Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def request(server, route, method="GET", *, headers=None, status=200, **params):
    client = HTTPConnection(server.host, timeout=15)
    try:
        client.request(
            method,
            server.prefix + route + "?" + urlencode(params),
            headers=headers or {},
        )
        response = client.getresponse()
        data = response.read()
        assert response.status == status, data[:200]
        if response.getheader("Content-Type") == "application/json":
            data = json.loads(data)
        return data, response.headers
    finally:
        client.close()


def get(server, route, **params):
    return request(server, route, **params)[0]


def post(server, route, **params):
    return request(server, route, "POST", headers={"X-SceneJump": "1"}, **params)[0]


def test_assets_and_loopback_session(server):
    assert server.server_address[0] == "127.0.0.1"
    assert get(server, "library") == []
    html, headers = request(server, "")
    assert b"SceneJump" in html and b"app.js" in html
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    for asset in ("app.js", "app.css", "icon.svg"):
        assert get(server, asset)
    get(server, "../config.py", status=404)
    get(server, "library", headers={"Host": "example.org"}, status=404)
    request(server, "play", "POST", status=403)
    get(server, "play", status=404)
    with web.BrowserServer(server.settings, 0) as other:
        assert server.prefix != other.prefix
        client = HTTPConnection(server.host, timeout=5)
        client.request("GET", other.prefix + "library")
        assert client.getresponse().status == 404
        client.close()


def test_search_transcript_and_saved_scenes(server, video):
    sidecar = video.with_suffix(".srt")
    sidecar.write_text("""00:00.000 --> 00:01.000
Café and tea

00:01.234 --> 00:02.000
Café tea""")
    with connect(server.settings.database) as db:
        scan(db, video.parent)
    (item,) = get(server, "library")
    (track,) = item["tracks"]
    assert item["name"] == video.name and track["label"] == sidecar.name
    digest = item["digest"]
    params = dict(video=digest, track=track["id"])
    lines = get(server, "transcript", **params)
    assert [line["text"] for line in lines] == ["Café and tea", "Café tea"]
    assert get(server, "transcript", video="other", track=track["id"]) == []
    hits = get(server, "scenes", q="cafe tea")["items"]
    assert [hit["start_ms"] for hit in hits] == [1234, 0]
    assert get(server, "scenes", q="cafe tea", phrase=1)["items"] == hits[:1]
    get(server, "scenes", q="x" * 1001, status=400)
    get(server, "scenes", offset=-1, status=400)
    cue = lines[1]["id"]
    post(server, "save", video="other", cue=cue, status=400)
    for _ in range(2):
        post(server, "save", video=digest, cue=cue)
    assert get(server, "scenes")["items"] == hits[:1]
    assert get(server, "transcript", **params)[1]["saved"]
    post(server, "remove", video=digest, cue=cue)
    assert not get(server, "scenes")["items"]
    post(server, "save", video=digest, cue=cue)
    sidecar.unlink()
    with connect(server.settings.database) as db:
        scan(db, video.parent)
        assert not db.execute("SELECT 1 FROM bookmarks").fetchall()
    assert not get(server, "library")[0]["tracks"]


def test_watchlist_and_resume_are_independent_and_content_based(server, video):
    copy = video.with_name("copy.mp4")
    copy.write_bytes(video.read_bytes())
    with connect(server.settings.database) as db:
        scan(db, video.parent)
    (item,) = get(server, "library")
    digest = item["digest"]
    assert item["position_ms"] == item["queued_at"] == item["played_at"] == 0

    queued = post(server, "queue", video=digest)["queued_at"]
    assert queued > 0
    played = post(server, "progress", video=digest, ms=2456)["played_at"]
    assert played > 0
    assert post(server, "queue", video=digest)["queued_at"] == queued
    copy.unlink()
    with connect(server.settings.database) as db:
        scan(db, video.parent)
    (item,) = get(server, "library")
    assert item["queued_at"] == queued and item["played_at"] == played
    assert item["position_ms"] == 2456

    post(server, "unqueue", video=digest)
    (item,) = get(server, "library")
    assert item["queued_at"] == 0 and item["position_ms"] == 2456
    post(server, "queue", video=digest)
    post(server, "progress", video=digest, ms=0)
    (item,) = get(server, "library")
    assert item["queued_at"] and item["position_ms"] == 0
    video.unlink()
    with connect(server.settings.database) as db:
        scan(db, video.parent)
        assert db.execute("SELECT count(*) FROM viewing").fetchone()[0] == 0


def test_viewing_requires_an_indexed_video_and_valid_position(server, video):
    with connect(server.settings.database) as db:
        scan(db, video.parent)
    digest = get(server, "library")[0]["digest"]
    request(server, "queue", "POST", status=403, video=digest)
    get(server, "progress", video=digest, ms=1000, status=404)
    post(server, "queue", video=str(video), status=400)
    post(server, "progress", video="missing", ms=1, status=400)
    for ms in (-1, 5001, 2**63, "nan"):
        post(server, "progress", video=digest, ms=ms, status=400)
    (item,) = get(server, "library")
    assert item["position_ms"] == item["queued_at"] == item["played_at"] == 0


def test_only_visible_tracks_are_exposed_and_paged(server):
    with connect(server.settings.database) as db, db:
        db.execute("INSERT INTO videos VALUES('v',90000,32,32,'test')")
        db.execute("INSERT INTO files VALUES('/test.mp4','stamp','v')")
        db.execute("INSERT INTO tracks VALUES(1,'v','a','speech')")
        db.execute("INSERT INTO tracks VALUES(2,'v','b','partial')")
        insert_cues(db, 1, [Cue(i, i + 1, f"line {i}") for i in range(31)])
        insert_cues(db, 2, [Cue(0, 1, "line hidden")])
    assert get(server, "library")[0]["tracks"] == [
        dict(id=1, kind="speech", label="Speech")
    ]
    assert not get(server, "transcript", video="v", track=2)
    first = get(server, "scenes", q="line")
    assert first["more"] and len(first["items"]) == 30
    last = get(server, "scenes", q="line", offset=30)
    assert not last["more"] and [s["text"] for s in last["items"]] == ["line 30"]


def test_range_playback_and_changed_media(server, video, monkeypatch):
    with connect(server.settings.database) as db:
        scan(db, video.parent)
    digest = get(server, "library")[0]["digest"]
    data = video.read_bytes()
    assert get(server, "video", video=digest) == data
    for header, expected in [("2-7", data[2:8]), ("3-", data[3:]), ("-4", data[-4:])]:
        body, headers = request(
            server,
            "video",
            headers={"Range": "bytes=" + header},
            status=206,
            video=digest,
        )
        assert body == expected
        assert headers["Content-Range"].endswith(f"/{len(data)}")
    for header in ("-0", "8-2", f"{len(data)}-", "2-3,4-5"):
        get(
            server,
            "video",
            headers={"Range": "bytes=" + header},
            status=416,
            video=digest,
        )
    assert request(server, "video", "HEAD", video=digest)[0] == b""
    assert get(server, "thumbnail", video=digest).startswith(b"\xff\xd8")
    assert get(server, "frame", video=digest, ms=1000).startswith(b"\xff\xd8")
    get(server, "video", video=str(video), status=400)
    launch = Mock()
    monkeypatch.setattr(web, "launch", launch)
    post(server, "play", video=digest, ms=2100)
    launch.assert_called_once_with(str(video), 2100, 1.25)
    video.write_bytes(b"changed")
    get(server, "video", video=digest, status=400)
    get(server, "thumbnail", video=digest, status=400)
    post(server, "play", video=digest, ms=10, status=400)
    assert launch.call_count == 1
