#!/usr/bin/env python3
"""The picture generator lives in the toolchain, and its output is deterministic.

A figure has two renderings: the ASCII block the manuscript holds (what a reader of the
repository can diff) and the SVG that goes into the artifact. The second is produced
from the first, so the two can never be two different pictures — and the generator is
code, not a one-off script beside the assets.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

FIGURE = """┌──────┐      ┌──────┐
│ 解析 │─────▶│ 执行 │
└──────┘      └──────┘
"""


class SvgFigureTest(unittest.TestCase):
    def setUp(self):
        self.svg = _fixture.load_module(_fixture.BOOK_ROOT, "svgfigures")

    def test_a_figure_survives_the_round_trip_of_its_own_bytes(self):
        first = self.svg.from_text(FIGURE)
        self.assertEqual(first, self.svg.from_text(FIGURE))

    def test_the_geometry_is_the_text_geometry(self):
        """CJK counts as two cells, so the run starts where the character starts."""
        payload = self.svg.from_text(FIGURE)
        self.assertIn('viewBox="0 0 ', payload)
        # the second run on line 1 begins after 6 cells plus the 6 spaces between them
        x = self.svg.x_of("┌──────┐      ┌──────┐", 14)
        self.assertGreater(x, self.svg.PADDING)
        self.assertIn(f'x="{x:.1f}"', payload)

    def test_one_run_per_string_not_per_character(self):
        """A `<text>` per character made a figure 35 KB instead of 6 KB."""
        payload = self.svg.from_text(FIGURE)
        runs = payload.count("<text")
        self.assertLess(runs, sum(len(line.strip()) for line in FIGURE.split("\n")))
        self.assertGreaterEqual(runs, 4)

    def test_no_timestamp_random_id_or_external_reference(self):
        payload = self.svg.from_text(FIGURE)
        # the namespace is the one allowed URL; an external reference is not
        self.assertNotIn("<image", payload)
        self.assertNotIn("xlink:href", payload)
        self.assertNotIn("<script", payload)
        self.assertNotRegex(payload, r'id="[0-9a-f]{6,}"')


class DiagramAssetTest(unittest.TestCase):
    """`diagram_assets.py` writes the asset from its fence, and reports drift."""

    CHAPTER = (
        "**图 1-1: 数据流**\n\n"
        "![图 1-1 数据流](assets/diagrams/fig-1-1.svg)\n"
        "<!-- ascii-fallback -->\n"
        "```text\n┌──────┐\n│ 解析 │\n└──────┘\n```\n"
    )

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.manuscript = os.path.join(self.root, "data", "manuscript")
        with open(os.path.join(self.manuscript, "ch1.md"), "w", encoding="utf-8") as handle:
            handle.write(self.CHAPTER)
        self.mod = _fixture.load_module(self.root, "diagram_assets")

    def test_a_missing_asset_is_reported(self):
        found = self.mod.drift("ch1.md")
        self.assertEqual([item["reason"] for item in found], ["missing"])

    def test_writing_the_asset_makes_it_match_its_fence(self):
        item = self.mod.pairs("ch1.md")[0]
        self.mod.write_asset(item)
        self.assertEqual(self.mod.drift("ch1.md"), [])

    def test_a_redrawn_fence_makes_the_asset_stale(self):
        self.mod.write_asset(self.mod.pairs("ch1.md")[0])
        with open(os.path.join(self.manuscript, "ch1.md"), "w", encoding="utf-8") as handle:
            handle.write(self.CHAPTER.replace("│ 解析 │", "│ 编译 │"))
        self.assertEqual([item["reason"] for item in self.mod.drift("ch1.md")], ["stale"])


if __name__ == "__main__":
    unittest.main()
