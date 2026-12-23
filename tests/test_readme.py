import tomllib
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]


class TestReadme(TestCase):
    def test_development_commands_match_test_dependencies(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        with (ROOT / "pyproject.toml").open("rb") as project:
            groups = tomllib.load(project)["dependency-groups"]

        self.assertIn("pytest", groups["test"])
        self.assertIn("python3 -m pip install --group test", readme.splitlines())
        self.assertIn("python3 -B -m pytest -v --color=no", readme.splitlines())
