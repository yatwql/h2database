#!/usr/bin/env python3
"""A figure that is a picture becomes one inlined, self-contained `<img>`.

The renderer had no picture syntax at all: `![alt](src)` came out as `!<a …>` because
the inline-link rule matched its tail. These cases pin the branch that runs first, and
the rule that an unreadable asset is named in the page instead of rendered broken.
"""

from __future__ import annotations

import base64
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:render", "tier:fast")

_fixture.ensure_tools_path()

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>'


class FigureRenderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        # `to_html` renders at import, so the merged markdown has to exist first
        self.config = _fixture.load_module(self.root, "_config")
        merged = self.config.merged_md()
        os.makedirs(os.path.dirname(merged), exist_ok=True)
        with open(merged, "w", encoding="utf-8") as handle:
            handle.write("# 试书\n\n正文。\n")
        self.mod = _fixture.load_module(self.root, "to_html")
        asset_dir = os.path.join(self.root, "data", "manuscript", "assets", "diagrams")
        os.makedirs(asset_dir, exist_ok=True)
        with open(os.path.join(asset_dir, "fig-1-1.svg"), "w", encoding="utf-8") as handle:
            handle.write(SVG)

    def test_a_picture_becomes_an_inlined_img_not_a_broken_link(self):
        html = self.mod.md_to_html("![图 1-1 数据流](assets/diagrams/fig-1-1.svg)")
        self.assertIn('<figure class="diagram">', html)
        self.assertIn('alt="图 1-1 数据流"', html)
        self.assertNotIn("!<a", html)
        encoded = base64.b64encode(SVG.encode("utf-8")).decode("ascii")
        self.assertIn(f"data:image/svg+xml;base64,{encoded}", html)

    def test_a_missing_asset_is_named_in_the_page(self):
        html = self.mod.md_to_html("![图 1-2 缺图](assets/diagrams/fig-1-2.svg)")
        self.assertIn("缺图：assets/diagrams/fig-1-2.svg", html)
        self.assertNotIn("<img", html)

    def test_an_unreadable_asset_is_not_inlined(self):
        inline = _fixture.load_module(self.root, "inline_md")
        inline.inline_asset("assets/diagrams/fig-1-1.svg")
        with mock.patch("builtins.open", side_effect=OSError("denied")):
            self.assertEqual(inline.inline_asset("assets/diagrams/fig-1-1.svg"), "")

    def test_the_asset_digest_sees_the_picture_bytes(self):
        inline = _fixture.load_module(self.root, "inline_md")
        text = "![图 1-1](assets/diagrams/fig-1-1.svg)"
        self.assertRegex(inline.assets_digest(text), r"^[0-9a-f]{16}$")

    def test_a_suffix_outside_the_allowlist_is_not_inlined(self):
        weird = os.path.join(self.root, "data", "manuscript", "assets", "diagrams", "fig.png")
        with open(weird, "w", encoding="utf-8") as handle:
            handle.write("not a picture")
        html = self.mod.md_to_html("![图 1-3](assets/diagrams/fig.png)")
        self.assertIn("缺图：", html)

    def test_a_statement_row_is_escaped_like_any_other_drawing_line(self):
        # the rows are dropped from the fence before the delivery copy is written
        # (`_mdfigures.strip_statement_rows`); unwrapping them here would print the
        # label inside the drawing, which is what a reader must not meet
        self.assertEqual(
            self.mod._escaped_code_line("<!-- 源：A.java:1-2 -->"),
            "&lt;!-- 源：A.java:1-2 --&gt;\n",
        )

    def test_a_drawing_row_is_escaped_as_before(self):
        self.assertEqual(self.mod._escaped_code_line("┌──┐"), "┌──┐\n")

    def test_an_ordinary_link_still_renders_as_a_link(self):
        html = self.mod.md_to_html("见[术语表](back/glossary.md)。")
        self.assertIn('<a href="back/glossary.md">术语表</a>', html)
        self.assertNotIn("figure", html)


class AssetLookupTest(unittest.TestCase):
    """`diagram_asset` is the one place that decides what an asset reference means."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.config = _fixture.load_module(self.root, "_config")

    def test_a_relative_reference_resolves_inside_the_manuscript(self):
        path = self.config.current().diagram_asset("assets/diagrams/fig.svg")
        self.assertTrue(
            path.endswith(os.path.join("manuscript", "assets", "diagrams", "fig.svg")), path
        )

    def test_climbing_out_or_naming_a_scheme_is_refused(self):
        config = self.config.current()
        self.assertIsNone(config.diagram_asset("../outside.svg"))
        self.assertIsNone(config.diagram_asset("https://example.com/a.svg"))
        self.assertIsNone(config.diagram_asset("/etc/passwd"))
        self.assertIsNone(config.diagram_asset(""))


if __name__ == "__main__":
    unittest.main()
