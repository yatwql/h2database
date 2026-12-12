#!/usr/bin/env python3
"""The judgement map: every gate that judges a chapter says how it reads it."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _fixture

TAGS = ("layer:audit", "tier:fast")

BOOK_ROOT = _fixture.BOOK_ROOT


class JudgementMapTest(unittest.TestCase):
    def setUp(self):
        self.mod = _fixture.load_module(BOOK_ROOT, "judgement_map")

    def test_every_declared_gate_carries_reads(self):
        self.assertEqual(self.mod.missing(), [])

    def test_the_table_names_the_gate_the_unit_and_its_marks(self):
        rows = self.mod.table()
        self.assertTrue(any("claims" in row for row in rows))
        self.assertTrue(any("line" in row for row in rows))

    def test_the_documented_table_matches_the_modules(self):
        self.assertFalse(self.mod.stale())

    def test_a_module_without_a_declaration_reads_as_missing(self):
        self.assertIsNone(self.mod.declared("audit/llm_policy.py"))

    def test_a_gate_listed_without_a_declaration_is_a_problem(self):
        problems = [
            f"{rel}: 没有声明 READS（它判手稿正文，读法必须写下来）"
            for rel in ["audit/llm_policy.py"]
            if not self.mod.declared(rel)
        ]
        self.assertEqual(len(problems), 1)

    def test_a_declaration_is_read_without_importing_the_module(self):
        value = self.mod.declared("audit/comprehension.py")
        self.assertEqual(value["unit"], "paragraph")
        self.assertIn("：", value["marks"])


if __name__ == "__main__":
    unittest.main()
