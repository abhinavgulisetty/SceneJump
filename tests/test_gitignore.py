import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

ROOT = Path(__file__).resolve().parents[1]


class TestGitIgnore(TestCase):
    @skipUnless((ROOT / ".git").exists(), "Requires a Git checkout")
    def test_no_ignored_artifacts_are_tracked(self) -> None:
        result = subprocess.run(
            ["git", "ls-files", "--cached", "--ignored", "--exclude-from=.gitignore"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        self.assertEqual(result.stdout, b"")

    def test_python_artifacts_are_ignored_and_project_files_are_trackable(self) -> None:
        ignored = [
            ".venv/pyvenv.cfg",
            "venv/pyvenv.cfg",
            "src/scenejump/__pycache__/entry",
            "src/scenejump/discovery.pyc",
            "src/scenejump/discovery.pyo",
            "src/scenejump/discovery.pyd",
            ".pytest_cache/v/cache/nodeids",
            ".ruff_cache/data",
            ".mypy_cache/data",
            ".coverage",
            "htmlcov/index.html",
            "build/lib/scenejump/discovery.py",
            "dist/scenejump.whl",
            "src/scenejump.egg-info/PKG-INFO",
            ".env",
            ".env.local",
            ".audit/report.json",
            "data/index.db",
            "data/index.sqlite",
            "data/index.sqlite3-wal",
            "library/clip.mp4",
            "library/clip.Mp4",
            "library/clip.mkv",
            "library/clip.mKV",
            "library/clip.avi",
            "library/clip.AvI",
            "library/clip.mov",
            "library/clip.MoV",
            "library/clip.webm",
            "library/clip.WebM",
            "library/clip.srt",
            "library/clip.vtt",
            "models/whisper/model.bin",
            "transcripts/clip.json",
        ]
        trackable = [
            "src/scenejump/discovery.py",
            "tests/test_discovery.py",
            "pyproject.toml",
            "README.md",
            "LICENSE",
            "SPEC.md",
            "TASKS.md",
        ]
        # Exercise the project's rules even in a source snapshot without .git.
        with TemporaryDirectory() as directory:
            repo = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            (repo / ".gitignore").write_bytes((ROOT / ".gitignore").read_bytes())
            result = subprocess.run(
                [
                    "git",
                    "-c",
                    f"core.excludesFile={os.devnull}",
                    "-c",
                    "core.ignoreCase=false",
                    "check-ignore",
                    "--no-index",
                    "--",
                    *ignored,
                    *trackable,
                ],
                cwd=repo,
                check=True,
                capture_output=True,
                text=True,
            )
        self.assertCountEqual(result.stdout.splitlines(), ignored)
