#!/usr/bin/env python3
"""Long blocks are counted per file and ratcheted: a count may fall, never rise."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _fixture

TAGS = ("layer:audit", "tier:fast")


class BlockLengthTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "readability")

    def chapter(self, body: str) -> str:
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_a_block_over_the_limit_is_counted_against_its_file(self):
        block = "```text\n" + "\n".join(f"│ 行 {i} │" for i in range(90)) + "\n```\n"
        path = self.chapter(block)
        self.mod._scan_fences(path, block.split("\n"))
        self.assertEqual(self.mod.block_counts.get("ch1-test.md"), 1)

    def test_a_block_within_the_limit_is_not_counted(self):
        block = "```text\n" + "\n".join(f"│ 行 {i} │" for i in range(10)) + "\n```\n"
        path = self.chapter(block)
        self.mod._scan_fences(path, block.split("\n"))
        self.assertEqual(self.mod.block_counts, {})

    def test_the_record_round_trips(self):
        saved = self.mod.save_block_baseline({"ch1-test.md": 7})
        self.assertTrue(os.path.isfile(saved))
        self.assertEqual(self.mod.load_block_baseline(), {"ch1-test.md": 7})


if __name__ == "__main__":
    unittest.main()
