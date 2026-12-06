#!/usr/bin/env python3
"""diagram_assets: the judgements it makes about pictures, on fixture text."""

from __future__ import annotations

import tempfile
import unittest

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()


class DiagramAssetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "diagram_assets")
        self.svg = _fixture.load_module(self.root, "svgfigures")

    def test_alt_text_replaces_the_characters_that_end_the_syntax(self):
        self.assertEqual(self.mod.alt_text("查询（含 JOIN）"), "查询·含 JOIN·")
        self.assertEqual(self.mod.alt_text("plain"), "plain")

    def test_a_light_ink_is_not_printable(self):
        self.assertGreater(self.mod._luminance("#e6edf3"), self.mod.MIN_LUMINANCE)
        self.assertLess(self.mod._luminance("#1f2328"), self.mod.MIN_LUMINANCE)

    def test_a_structural_drawing_that_drops_words_is_not_used(self):
        # a tree label set keeps no field or method words, so coverage is low
        body = "├── Table\n│   fields: schema, id\n└── MVTable\n│   基于 TransactionMap 行存储\n"
        self.assertLess(self.svg.text_coverage(body), 0.98)

    def test_a_verbatim_tree_has_full_coverage(self):
        body = "├── Table\n├── TableBase\n└── MVTable\n"
        self.assertGreaterEqual(self.svg.text_coverage(body), 0.98)

    def test_the_block_limit_comes_from_the_book_itself(self):
        self.assertIsInstance(self.mod.block_limit(), int)


if __name__ == "__main__":
    unittest.main()
