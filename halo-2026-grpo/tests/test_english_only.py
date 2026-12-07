"""Repository rule check: this project is written in English only.

tayaee/pickle-projects keeps every source file, comment, string and document in English.
This test enforces it for this subdirectory, and also rejects the zero-width space that
sneaks in when a chat template's special tokens are copied out of a browser page.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TEXT_SUFFIXES = {".md", ".py", ".sh", ".yaml", ".yml", ".json", ".txt", ".html", ".css", ".js"}
SKIP_DIRS = {"data", "runtime", "__pycache__", ".git", ".pytest_cache"}

HANGUL = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3]")
ZERO_WIDTH = "\u200b\u200c\u200d\ufeff"


def project_files() -> list[Path]:
    files = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        files.append(path)
    return sorted(files)


class EnglishOnlyTest(unittest.TestCase):
    def test_no_hangul(self):
        offenders = []
        for path in project_files():
            text = path.read_text(encoding="utf-8", errors="replace")
            for number, line in enumerate(text.splitlines(), 1):
                if HANGUL.search(line):
                    offenders.append(f"{path.relative_to(ROOT)}:{number}")
        self.assertEqual(offenders, [], f"Hangul found in {offenders}")

    def test_no_zero_width_characters(self):
        offenders = []
        for path in project_files():
            text = path.read_text(encoding="utf-8", errors="replace")
            if any(character in text for character in ZERO_WIDTH):
                offenders.append(str(path.relative_to(ROOT)))
        self.assertEqual(offenders, [], f"zero-width character found in {offenders}")

    def test_scanned_something(self):
        names = {path.name for path in project_files()}
        for expected in ("README.md", "start.sh", "rewards.py", "submission.yaml"):
            self.assertIn(expected, names)


if __name__ == "__main__":
    unittest.main()
