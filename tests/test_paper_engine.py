"""Startet die Tests der Paper-Trading-Engine (tests/paper_engine_test.js) gegen paper.js der Lotwise-Seite.

Gesucht wird wie in test_web_engine.py: LOTWISE_HTML oder ../denizyaman752-commits.github.io/.
Ohne Node.js oder ohne Seite wird übersprungen.
"""
import shutil
import subprocess
import unittest
from pathlib import Path

from tests.test_web_engine import SEITE

NODE = shutil.which("node")
TEST_JS = Path(__file__).resolve().parent / "paper_engine_test.js"


@unittest.skipIf(NODE is None, "Node.js nicht installiert")
@unittest.skipIf(SEITE is None or not (SEITE.parent / "paper.js").is_file(), "paper.js der Lotwise-Seite nicht gefunden")
class TestPaperEngine(unittest.TestCase):
    def test_paper_engine(self):
        res = subprocess.run([NODE, str(TEST_JS), str(SEITE.parent)], capture_output=True, text=True, timeout=120)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn(" 0 failed", res.stdout)


if __name__ == "__main__":
    unittest.main()
