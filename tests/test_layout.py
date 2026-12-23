from pathlib import Path
from unittest import TestCase

from scenejump import discovery

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "scenejump"


class TestLayout(TestCase):
    def test_discovery_imports_from_src(self) -> None:
        self.assertFalse((ROOT / "scenejump").exists())
        self.assertEqual(Path(discovery.__file__).resolve(), PACKAGE / "discovery.py")
        self.assertTrue(callable(discovery.discover_videos))

    def test_regressions_live_outside_the_application(self) -> None:
        self.assertTrue((ROOT / "tests" / "test_discovery.py").is_file())
        for pattern in ("test_*.py", "*_test.py"):
            self.assertEqual(list(PACKAGE.rglob(pattern)), [])
