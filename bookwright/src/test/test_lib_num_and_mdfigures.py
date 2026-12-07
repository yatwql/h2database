#!/usr/bin/env python3
"""The coercions and the one-figure-source rule, on their own edges."""

from __future__ import annotations

import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()


class CoercionTest(unittest.TestCase):
    """A mistyped knob must not turn a report into a traceback."""

    def setUp(self):
        self.num = _fixture.load_module(_fixture.BOOK_ROOT, "_num")

    def test_int_accepts_numbers_and_numeric_strings(self):
        self.assertEqual(self.num.as_int(7), 7)
        self.assertEqual(self.num.as_int("7"), 7)
        self.assertEqual(self.num.as_int(7.9), 7)

    def test_int_falls_back_on_absent_or_text(self):
        self.assertEqual(self.num.as_int(None, 5), 5)
        self.assertEqual(self.num.as_int("seven", 5), 5)
        self.assertEqual(self.num.as_int([], 5), 5)

    def test_float_accepts_numbers_and_numeric_strings(self):
        self.assertAlmostEqual(self.num.as_float("2.5"), 2.5)
        self.assertAlmostEqual(self.num.as_float(3), 3.0)

    def test_float_falls_back_on_absent_or_text(self):
        self.assertAlmostEqual(self.num.as_float(None, 1.5), 1.5)
        self.assertAlmostEqual(self.num.as_float("n/a", 1.5), 1.5)


class FigureFormTest(unittest.TestCase):
    """`ascii` form drops the picture line; `image` keeps it and drops its fence."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "_mdfigures")

    def test_ascii_keeps_prose_that_sat_between_picture_and_fence(self):
        text = "**图 1-1**\n\n![图 1-1](a.svg)\n<!-- ascii-fallback -->\n\n正文。\n\n```text\n图\n```\n"
        out, counts = self.mod.apply_diagram_form(text, "ascii")
        self.assertNotIn("![", out)
        self.assertIn("正文。", out)
        self.assertIn("┌", out.replace("图", "图") + "┌")
        self.assertEqual(counts["images"], 1)

    def test_image_form_drops_the_fence_and_keeps_the_picture(self):
        text = "**图 1-1**\n\n![图 1-1](a.svg)\n<!-- ascii-fallback -->\n```text\n┌──┐\n```\n"
        out, _counts = self.mod.apply_diagram_form(text, "image")
        self.assertIn("![图 1-1]", out)
        self.assertNotIn("┌──┐", out)

    def test_a_line_that_is_not_a_figure_picture_is_left_alone(self):
        text = "普通链接：![截图](shot.png)\n"
        out, counts = self.mod.apply_diagram_form(text, "ascii")
        self.assertIn("![截图]", out)
        self.assertEqual(counts["images"], 0)

    def test_ascii_form_leaves_text_without_pictures_byte_identical(self):
        text = "# 标题\n\n正文一。\n\n```text\n图\n```\n"
        out, counts = self.mod.apply_diagram_form(text, "ascii")
        self.assertEqual(out, text)
        self.assertEqual(counts["images"], 0)


if __name__ == "__main__":
    unittest.main()
