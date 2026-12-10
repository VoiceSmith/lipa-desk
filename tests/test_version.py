import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class VersionTests(unittest.TestCase):
    """The version lives in two files: the engine's (pyproject.toml) and the app's (Cargo.toml; Tauri and the release
    read it from there). A bump that misses one fails here, not in someone's Settings."""

    def test_the_engine_and_the_app_have_the_same_version(self):
        engine, app = (re.search(r'^version = "(.+)"$', (ROOT / f).read_text(), re.M).group(1)
                       for f in ("pyproject.toml", "src/app/src-tauri/Cargo.toml"))
        self.assertRegex(engine, r"^\d+\.\d+\.\d+$")
        self.assertEqual(engine, app)

    def test_no_other_file_keeps_a_version_of_its_own(self):
        import json
        for name in ("src/app/src-tauri/tauri.conf.json", "src/app/package.json"):
            self.assertNotIn("version", json.loads((ROOT / name).read_text()), name)
