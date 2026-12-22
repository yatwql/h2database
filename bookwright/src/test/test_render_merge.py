#!/usr/bin/env python3
"""The merged document carries one figure source per figure.

A picture may carry both forms: the image line and an ASCII fallback fence behind
`<!-- ascii-fallback -->`. The book's `book.toml [book] diagram_form` is what makes
"回退到 ASCII" one key instead of an edit to every figure — the escape hatch when an
SVG turns out not to render somewhere; the toolchain has no tree-level form.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)


class DiagramFormTest(unittest.TestCase):
    PAIR = (
        "**图 1-1: 数据流**\n\n"
        "![图 1-1 数据流](assets/diagrams/fig-1-1.svg)\n"
        "<!-- ascii-fallback -->\n"
        "```text\n┌──┐\n└──┘\n```\n"
    )

    def setUp(self):
        # `render/merge.py` merges on import, so it has to be loaded against a fixture
        # book: loading it against the real one would write the real `dist/`.
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "merge")

    def test_ascii_keeps_the_fence_and_drops_the_image(self):
        # ascii form pairs nothing: it drops the picture line and its marker, and keeps
        # every other line, so the fence is the figure whatever sits between them
        text, counts = self.mod.apply_diagram_form(self.PAIR, "ascii")
        self.assertNotIn("![", text)
        self.assertIn("┌──┐", text)
        self.assertNotIn("ascii-fallback", text)
        self.assertEqual(counts["images"], 1)

    def test_ascii_drops_the_image_even_when_its_fence_is_far_away(self):
        # a caption run shares one drawing, so the fence can sit behind another caption;
        # the switch must not depend on finding it
        text = "**图 1-1**\n\n![图 1-1 x](a.svg)\n<!-- ascii-fallback -->\n\n正文。\n\n**图 1-2**\n\n```text\n┌──┐\n```\n"
        out, counts = self.mod.apply_diagram_form(text, "ascii")
        self.assertNotIn("![", out)
        self.assertIn("正文。", out)
        self.assertIn("┌──┐", out)
        self.assertEqual(counts["images"], 1)

    def test_ascii_keeps_a_picture_line_that_is_not_a_figure_reference(self):
        text = "普通链接：![截图](shot.png)\n"
        out, _counts = self.mod.apply_diagram_form(text, "ascii")
        self.assertIn("![截图]", out)

    def test_image_keeps_the_picture_and_drops_the_fence(self):
        text, counts = self.mod.apply_diagram_form(self.PAIR, "image")
        self.assertIn("![图 1-1 数据流]", text)
        self.assertNotIn("┌──┐", text)
        self.assertNotIn("ascii-fallback", text)
        self.assertEqual(counts["fallbacks"], 1)

    def test_a_picture_with_no_fallback_is_still_dropped_in_ascii_mode(self):
        # there is nothing to fall back to, and a picture is not an ascii figure: the
        # image line goes, the caption and the prose around it stay
        text = "**图 1-1**\n\n![图 1-1 x](a.svg)\n\n正文。\n"
        out, counts = self.mod.apply_diagram_form(text, "ascii")
        self.assertNotIn("![", out)
        self.assertIn("正文。", out)
        self.assertEqual(counts["images"], 1)

    def test_ascii_only_figures_are_untouched(self):
        fence = "**图 3-1: 文本图**\n\n```text\n┌──┐\n└──┘\n```\n"
        text, counts = self.mod.apply_diagram_form(fence, "image")
        self.assertEqual(text, fence)
        self.assertEqual(counts["images"], 0)

    def test_the_book_decides_which_form_it_reads(self):
        """The book decides which form its readers get; there is no tree-level default."""
        book = os.path.join(self.root, "data", "book", "book.toml")
        if not os.path.exists(book):
            book = os.path.join(self.root, "meta", "book.toml")
        with open(book, encoding="utf-8") as handle:
            text = handle.read()
        with open(book, "w", encoding="utf-8") as handle:
            handle.write(text.replace("[book]", '[book]\ndiagram_form = "image"', 1))
        module = _fixture.load_module(self.root, "merge")
        config = _fixture.load_module(self.root, "_config")
        form = str((config.current().cfg.get("book") or {}).get("diagram_form") or "")
        self.assertEqual(form, "image")
        self.assertTrue(hasattr(module, "apply_diagram_form"))

    def test_a_merged_book_with_pictures_reports_its_figure_forms(self):
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\n![图 1-1 数据流](assets/diagrams/fig-1-1.svg)\n")
        out = sys.stdout
        import contextlib
        import io

        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            _fixture.load_module(self.root, "merge")
        self.assertIn("图源形态", buffer.getvalue())
        self.assertEqual(sys.stdout, out)

    def test_the_toolchain_has_no_tree_level_diagram_form(self):
        """`diagram_form` is a book fact: neither the shipped defaults nor base.json set it."""
        config = _fixture.load_module(self.root, "_config")
        with open(config.default_path("base.json"), encoding="utf-8") as handle:
            shipped = json.load(handle)
        self.assertNotIn("diagram_form", shipped.get("toolchain", {}))
        from lib import figurequality

        self.assertEqual(figurequality.configured_form(), "ascii")


class ReaderViewTest(unittest.TestCase):
    """A blind-review reader copy carries no internal generator markers."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "merge")
        self.chapter = os.path.join(self.root, "data", "manuscript", "ch1-test.md")

    def marker_text(self) -> str:
        return (
            "# 示例 🟢 ①\n\n"
            "<!-- generated:foo -->\n<!-- 围栏 ch1:1 -->\n"
            "正文保留。\n"
            "<!-- /generated -->\n"
            "<!-- 示意：图一 -->\n"
            "<!-- 源：a.java:1 -->\n"
            "<!-- longform:architecture -->\n<!-- type-index -->\n"
            "<!-- ascii-fallback -->\n"
        )

    def test_reader_view_strips_markers_and_plainifies_glyphs(self):
        out = self.mod.reader_view(self.marker_text())
        for marker in (
            "generated:",
            "/generated",
            "围栏",
            "示意：",
            "源：",
            "longform",
            "type-index",
            "ascii-fallback",
        ):
            self.assertNotIn(marker, out)
        self.assertIn("正文保留。", out)
        self.assertNotIn("🟢", out)
        self.assertNotIn("①", out)
        self.assertIn("【理解】", out)
        self.assertIn("(1)", out)

    def test_reader_copy_writes_every_manuscript_file_without_markers(self):
        with open(self.chapter, "w", encoding="utf-8") as fh:
            fh.write(self.marker_text())
        dest = os.path.join(self.tmp.name, "reader")
        written = self.mod.write_reader_copy(dest)
        self.assertIn("ch1-test.md", written)
        text = open(os.path.join(dest, "ch1-test.md"), encoding="utf-8").read()
        self.assertNotIn("generated:", text)
        self.assertNotIn("围栏", text)
        self.assertIn("正文保留。", text)

    def test_reader_copy_cli_path_exits_without_merging(self):
        with open(self.chapter, "w", encoding="utf-8") as fh:
            fh.write(self.marker_text())
        dest = os.path.join(self.tmp.name, "reader-cli")
        code, output = _fixture.run_inproc(self.root, "render/merge.py", "--reader-copy", dest)
        self.assertEqual(code, 0, output)
        self.assertIn("reader copy", output)
        text = open(os.path.join(dest, "ch1-test.md"), encoding="utf-8").read()
        self.assertNotIn("generated:", text)
        self.assertIn("正文保留。", text)


if __name__ == "__main__":
    unittest.main()
