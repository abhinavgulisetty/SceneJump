import json
import os
import subprocess
import sys


def cli(home, *args, code=0, **env):
    result = subprocess.run(
        [sys.executable, "-m", "scenejump", *map(str, args)],
        capture_output=True,
        text=True,
        env={**os.environ, "SCENEJUMP_HOME": str(home), **env},
    )
    assert result.returncode == code, result.stdout + result.stderr
    return result


def test_doctor(tmp_path):
    assert "FTS5 available" in cli(tmp_path, "doctor", code=1, PATH="").stdout
    (tmp_path / "config.toml").write_text("model=3")
    assert json.loads(cli(tmp_path, "doctor", code=1).stderr)["level"] == "ERROR"
