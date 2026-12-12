#!/usr/bin/env python3
"""The wrapping tool: it inserts a break and changes nothing else.

The two properties a bad wrapper breaks are "no character moved" and "the break landed
somewhere the reader or a gate cares about" — a sentence boundary, an inline code span, a
bold run, a list item. Each is pinned here.
"""

from __future__ import annotations

import importlib
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _mdutil

TAGS = ("layer:manuscript", "tier:fast")

WRAP = importlib.import_module("manuscript.wrap_lines")


class WrapKeepsTheTextTest(unittest.TestCase):
    def test_a_line_that_fits_is_left_alone(self):
        line = "一句不长的正文。"
        self.assertEqual(WRAP.wrap(line, 160), [line])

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


if __name__ == "__main__":
    unittest.main()
