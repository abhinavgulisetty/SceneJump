import json
import logging

import pytest

from scenejump.config import JsonFormatter, load_settings


def test_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("SCENEJUMP_HOME", str(tmp_path))
    assert load_settings().database == tmp_path / "index.sqlite3"
    config = tmp_path / "config.toml"
    config.write_text('database="other.db"\nmodel="tiny"\npreroll=0\ndevice="cuda"')
    settings = load_settings()
    assert settings.database == tmp_path / "other.db"
    assert (settings.model, settings.device, settings.preroll) == ("tiny", "cuda", 0)
    for bad in [
        "device=42",
        "unknown=true",
        "model=[]",
        "preroll=nan",
        "preroll=-1",
        "preroll=true",
        "database=1",
    ]:
        config.write_text(bad)
        with pytest.raises(ValueError):
            load_settings()


def test_log_format():
    record = logging.LogRecord("scenejump", 30, "", 1, "skip %s", ("a\nb",), None)
    assert json.loads(JsonFormatter().format(record)) == {
        "level": "WARNING",
        "logger": "scenejump",
        "message": "skip a\nb",
    }
