#!/usr/bin/env python3
"""Excerpt dedupe by symbol identity across capped and full citation spans."""

from __future__ import annotations

import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


class ExcerptDedupeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.chapters = _fixture.load_module(self.root, "chapters")
        self.body = self.chapters.chapter_body

    def test_same_source_excerpt_is_fenced_once_per_chapter(self):
        ctx: dict = {}
        unit = {"anchor": "db.go:660", "name": "Batch", "rel": "db.go"}
        block = ["```go", "// db.go:660-663", "func Batch() {}", "```"]
        design = self.body.design_sections
        with mock.patch("ingest.design_excerpts.excerpt_block", return_value=block):
            first = design._excerpt_lines(1, 2, 1, [unit], ctx=ctx)
            second = design._excerpt_lines(1, 3, 1, [unit], ctx=ctx)
        self.assertEqual(first.count("```go"), 1)
        self.assertEqual(second, [])

    def test_one_symbol_seen_through_a_capped_and_a_full_span_is_fenced_once(self):
        ctx: dict = {}
        unit = {"anchor": "db.go:150", "name": "Open", "rel": "db.go"}
        capped = ["```go", "// db.go:150-165", "func Open() {", "```"]
        full = ["```go", "// db.go:150-241", "func Open() {", "...", "```"]
        design = self.body.design_sections
        excerpts = design.design_excerpts
        self.assertEqual(excerpts.block_identity(capped), excerpts.block_identity(full))
        with mock.patch("ingest.design_excerpts.excerpt_block", return_value=capped):
            first = design._excerpt_lines(1, 3, 3, [unit], ctx=ctx)
        evidence = {
            "mechanisms": [
                {
                    "entry": "Open",
                    "entry_anchor": "db.go:150",
                    "entry_body": "func Open() {",
                    "excerpts": [{"call": "Open", "anchor": "db.go:150"}],
                }
            ]
        }
        with mock.patch.object(excerpts, "capped_block", return_value="\n".join(full)):
            second = excerpts.mechanism_excerpt_lines(
                1,
                3,
                3,
                evidence,
                subheading_fn=lambda *_args: "### 1.3.3 源码摘录",
                ctx=ctx,
            )
        self.assertEqual(first.count("```go"), 1)
        self.assertEqual(second, [])


