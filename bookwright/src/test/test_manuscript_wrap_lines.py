#!/usr/bin/env python3
"""The wrapping tool: it inserts a break and changes nothing else.

The two properties a bad wrapper breaks are "no character moved" and "the break landed
somewhere the reader or a gate cares about" — a sentence boundary, an inline code span, a
bold run, a list item. Each is pinned here.
"""

from __future__ import annotations

import importlib
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _fixture
from lib import _mdutil

TAGS = ("layer:manuscript", "tier:fast")

WRAP = importlib.import_module("manuscript.wrap_lines")


class WrapKeepsTheTextTest(unittest.TestCase):
    def test_a_line_that_fits_is_left_alone(self):
        line = "一句不长的正文。"
        self.assertEqual(WRAP.wrap(line, 160), [line])

    def test_a_mistyped_width_knob_falls_back_to_the_default(self):
        with mock.patch.dict(WRAP._config.THRESHOLDS, {"long_line_chars": "wide"}):
            self.assertEqual(WRAP.limit(), 160)

    def test_a_rewrite_that_changes_a_character_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "ch1-test.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("一句不长的话。\n")
            with mock.patch.object(WRAP, "rewrapped", return_value=("tampered\n", 1)):
                with self.assertRaises(SystemExit) as caught:
                    WRAP.check(path, 100)
        self.assertIn("折行改变了字符", str(caught.exception))

    def test_a_long_line_with_no_safe_break_is_not_counted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "ch1-test.md")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("甲" * 200 + "\n")
            self.assertEqual(WRAP.pending(path, 100), [])

    def test_the_pieces_put_back_together_are_the_line(self):
        line = "甲" * 60 + "，" + "乙" * 60 + "，" + "丙" * 60 + "，" + "丁" * 40
        pieces = WRAP.wrap(line, 100)
        self.assertGreater(len(pieces), 1)
        self.assertEqual("".join(pieces), line)
        for piece in pieces:
            self.assertLessEqual(len(piece), 100)

    def test_a_continuation_starts_at_column_zero(self):
        line = "甲" * 80 + "，" + "乙" * 80 + "，" + "丙" * 40
        pieces = WRAP.wrap(line, 100)
        self.assertGreater(len(pieces), 1)
        self.assertFalse(pieces[1][0].isspace())


class WrapCutsOnlyWhereItIsSafeTest(unittest.TestCase):
    def test_a_break_lands_after_a_clause_mark(self):
        line = "甲" * 80 + "，" + "乙" * 80 + "，" + "丙" * 40
        pieces = WRAP.wrap(line, 100)
        self.assertTrue(pieces[0].endswith("，"))

    def test_a_sentence_boundary_is_not_a_cut(self):
        line = ("甲" * 100 + "。") * 3
        self.assertEqual(WRAP.wrap(line, 160), [line])

    def test_a_clause_mark_inside_an_inline_code_span_is_not_a_cut(self):
        line = "`" + "，".join(["code"] * 40) + "`" + "，" + "乙" * 60
        pieces = WRAP.wrap(line, 120)
        for piece in pieces[:-1]:
            self.assertEqual(piece.count("`") % 2, 0, piece)

    def test_a_clause_mark_inside_a_bold_run_is_not_a_cut(self):
        line = "**" + "，".join(["粗体"] * 40) + "**" + "，" + "乙" * 60
        pieces = WRAP.wrap(line, 120)
        self.assertEqual(sum(piece.count("**") for piece in pieces[:-1]) % 2, 0)

    def test_a_list_item_is_left_to_the_writer(self):
        self.assertFalse(WRAP.wrappable("- " + "甲" * 200))
        self.assertFalse(WRAP.wrappable("1. " + "甲" * 200))
        self.assertTrue(WRAP.wrappable("甲" * 200))

    def test_a_table_row_fence_and_caption_are_never_wrapped(self):
        for line in (
            "| " + "甲，" * 120 + " |",
            "**图 1-1: " + "甲" * 200 + "**",
            "> " + "甲" * 200,
        ):
            self.assertFalse(WRAP.wrappable(line), line)
            self.assertTrue(_mdutil.long_line_prose(line) is False)


class CliTest(unittest.TestCase):
    """The two exits a writer uses: report, then write."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "wrap_lines")
        self.path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")

    def write(self, text: str) -> None:
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_a_long_line_is_reported_and_exit_one(self):
        self.write("# 标题\n\n" + "甲" * 80 + "，" + "乙" * 80 + "，" + "丙" * 40 + "\n")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.main(["--chapter", "ch1-test.md", "--width", "100"]), 1)

    def test_write_breaks_the_line_and_exits_zero(self):
        self.write("# 标题\n\n" + "甲" * 80 + "，" + "乙" * 80 + "，" + "丙" * 40 + "\n")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                self.mod.main(["--chapter", "ch1-test.md", "--width", "100", "--write"]), 0
            )
        with open(self.path, encoding="utf-8") as handle:
            self.assertGreater(handle.read().count("\n"), 2)

    def test_no_chapter_names_every_chapter_in_reading_order(self):
        names = [os.path.basename(path) for path in self.mod.chapter_files()]
        self.assertIn("ch1-test.md", names)
        self.assertNotIn("cover.md", names)

    def test_an_unknown_chapter_is_refused(self):
        with self.assertRaises(SystemExit):
            self.mod.main(["--chapter", "no-such.md"])


if __name__ == "__main__":
    unittest.main()
