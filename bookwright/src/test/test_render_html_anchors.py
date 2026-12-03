#!/usr/bin/env python3
"""Anchor uniqueness in the assembled document, and which definition a repeated link names."""

from __future__ import annotations

import importlib
import os
import sys
import unittest

TAGS = ("layer:render", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

anchors = importlib.import_module("render.html_anchors")


class UniqueIdsTest(unittest.TestCase):
    def test_a_repeated_id_gets_a_numbered_suffix(self):
        html = '<h2 id="a">A</h2><p>x</p><h2 id="a">A</h2>'
        result, renamed = anchors.unique_ids(html)
        self.assertEqual(renamed, 1)
        self.assertIn('id="a"', result)
        self.assertIn('id="a-2"', result)

    def test_the_nth_link_points_at_the_nth_definition(self):
        # an index and a glossary both run A–Z: the reader clicking the second "A"
        # must land on the second heading, not back at the first
        html = '<a href="#a">A</a><a href="#a">A</a><h2 id="a">A</h2><h2 id="a">A</h2>'
        result, _renamed = anchors.unique_ids(html)
        self.assertEqual(anchors.HREF_RE.findall(result), ["a", "a-2"])

    def test_a_navigation_block_links_by_position(self):
        html = (
            '<nav id="toc-page-nav"><a href="#a">A</a><a href="#a">A</a></nav>'
            '<h2 id="a">A</h2><h2 id="a">A</h2>'
        )
        result, renamed = anchors.unique_ids(html)
        self.assertEqual(renamed, 1)
        nav = result[result.index("<nav") : result.index("</nav>")]
        self.assertEqual(anchors.HREF_RE.findall(nav), ["a", "a-2"])

    def test_a_suffix_the_document_already_uses_is_skipped(self):
        # `a`, `a`, `a-2`: the second `a` may not become `a-2`, that name is taken
        html = '<h2 id="a">A</h2><h2 id="a">A</h2><h2 id="a-2">A2</h2>'
        result, _renamed = anchors.unique_ids(html)
        self.assertEqual(anchors.ID_ATTR_RE.findall(result), ["a", "a-3", "a-2"])

    def test_unique_ids_are_left_untouched(self):
        html = '<h1 id="one">1</h1><h2 id="two">2</h2><a href="#two">2</a>'
        result, renamed = anchors.unique_ids(html)
        self.assertEqual(renamed, 0)
        self.assertEqual(result, html)

    def test_a_link_with_a_single_definition_keeps_its_target(self):
        html = '<h2 id="a">A</h2><a href="#a">A</a><h2 id="b">B</h2>'
        result, _renamed = anchors.unique_ids(html)
        self.assertIn('href="#a"', result)


if __name__ == "__main__":
    unittest.main()
