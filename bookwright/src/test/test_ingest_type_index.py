#!/usr/bin/env python3
"""Compact public-type coordinate index per chapter."""

from __future__ import annotations

import tempfile
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")
_fixture.ensure_tools_path()


class TypeIndexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "type_index", sub="ingest")

    def test_render_and_merge_are_idempotent(self):
        rows = [("org.example", "Widget", "`org/example/Widget.java:10-49`")]
        block = self.mod.render_block(rows)
        self.assertIn("<!-- type-index:start -->", block)
        self.assertIn("- `org.example`：`Widget`（`org/example/Widget.java:10-49`）", block)
        text = "# 第1章\n\n正文。\n"
        merged = self.mod.merge(text, block)
        self.assertIn("正文。", merged)
        self.assertEqual(self.mod.merge(merged, block), merged)
