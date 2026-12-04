#!/usr/bin/env python3
"""The font weld's switch: the book's configuration, overridable for one run.

The weld costs about a minute per artifact and buys 31% of its size, so the decision
belongs to the release; `BOOK_PDF_FONT_MERGE` lets one command opt out without editing
the book's configuration.
"""

from __future__ import annotations

import importlib.util
import os
import sys
import unittest
from unittest import mock

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

HAS_TOOLS = importlib.util.find_spec("pikepdf") is not None
SKIP = "the weld needs pikepdf and fontTools to be importable"

TAGS = ("layer:render", "tier:fast")


@unittest.skipUnless(HAS_TOOLS, SKIP)
class WeldSwitchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from render import pdf_font_merge

        cls.weld = pdf_font_merge

    def enabled(self, config: bool, env: str | None) -> bool:
        thresholds = {"pdf_font_merge": config} if config else {}
        environ = {} if env is None else {"BOOK_PDF_FONT_MERGE": env}
        with (
            mock.patch.object(self.weld._config, "THRESHOLDS", thresholds),
            mock.patch.dict(os.environ, environ, clear=False),
        ):
            os.environ.pop("BOOK_PDF_FONT_MERGE", None) if env is None else None
            return self.weld.enabled()

    def test_the_book_decides_when_nothing_is_overridden(self):
        self.assertTrue(self.enabled(True, None))
        self.assertFalse(self.enabled(False, None))

    def test_a_false_word_turns_it_off_for_the_run(self):
        for word in ("0", "false", "no", "off", " OFF "):
            with self.subTest(word=word):
                self.assertFalse(self.enabled(True, word))

    def test_a_true_word_turns_it_on_for_the_run(self):
        for word in ("1", "true", "yes", "on"):
            with self.subTest(word=word):
                self.assertTrue(self.enabled(False, word))

    def test_an_unrecognised_value_leaves_the_book_in_charge(self):
        self.assertTrue(self.enabled(True, "maybe"))
        self.assertFalse(self.enabled(False, "maybe"))


if __name__ == "__main__":
    unittest.main()
