#!/usr/bin/env python3
"""The merged document carries one figure source per figure.

A picture may carry both forms: the image line and an ASCII fallback fence behind
`<!-- ascii-fallback -->`. `[toolchain] diagram_form` is what makes "回退到 ASCII" one
config key instead of an edit to every figure — the escape hatch the diagram upgrade
needs when an SVG turns out not to render somewhere.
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
        text, counts = self.mod.apply_diagram_form(self.PAIR, "ascii")
        self.assertNotIn("![", text)
        self.assertIn("┌──┐", text)
        self.assertNotIn("ascii-fallback", text)
        self.assertEqual(counts, {"images": 1, "fallbacks": 1, "without_fallback": 0})

    def test_image_keeps_the_picture_and_drops_the_fence(self):
        text, counts = self.mod.apply_diagram_form(self.PAIR, "image")
        self.assertIn("![图 1-1 数据流]", text)
        self.assertNotIn("┌──┐", text)
        self.assertNotIn("ascii-fallback", text)
        self.assertEqual(counts["fallbacks"], 1)

    def test_a_picture_with_no_fallback_survives_ascii_mode_and_is_counted(self):
        """Rendering what the book has beats refusing to render it."""
        picture = "![图 2-1 只有图](assets/diagrams/fig-2-1.svg)\n"
        text, counts = self.mod.apply_diagram_form(picture, "ascii")
        self.assertIn("![图 2-1 只有图]", text)
        self.assertEqual(counts["without_fallback"], 1)

    def test_ascii_only_figures_are_untouched(self):
        fence = "**图 3-1: 文本图**\n\n```text\n┌──┐\n└──┘\n```\n"
        text, counts = self.mod.apply_diagram_form(fence, "image")
        self.assertEqual(text, fence)
        self.assertEqual(counts["images"], 0)

    def test_the_book_overrides_the_tree_default(self):
        """The book decides which form its readers get; the tree is the fallback."""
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

    def test_the_form_comes_from_the_configuration(self):
        """`[toolchain] diagram_form` is the switch; `ascii` is the shipped default."""
        config = _fixture.load_module(self.root, "_config")
        with open(config.default_path("base.json"), encoding="utf-8") as handle:
            shipped = json.load(handle)
        self.assertEqual(shipped["toolchain"]["diagram_form"], "ascii")


if __name__ == "__main__":
    unittest.main()
