#!/usr/bin/env python3
"""The judgement map: every gate that judges a chapter says how it reads it."""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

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


class CliAndGapsTest(unittest.TestCase):
    """The three exits a caller uses: check, json, write — and the two gap paths."""

    def setUp(self):
        self.mod = _fixture.load_module(BOOK_ROOT, "judgement_map")

    def test_a_gate_without_a_declaration_is_named(self):
        with mock.patch.object(self.mod, "judges", return_value=["audit/llm_policy.py"]):
            self.assertEqual(self.mod.missing(), ["audit/llm_policy.py"])

    def test_a_missing_doc_block_reads_as_stale(self):
        with mock.patch.object(self.mod, "DOC", "docs/managements/no-such-doc.md"):
            self.assertTrue(self.mod.stale())

    def test_check_exits_zero_on_the_real_tree(self):
        self.assertEqual(self.mod.main(["--check"]), 0)

    def test_json_carries_the_rows(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--json"]), 0)
        self.assertIn("audit/claims.py", buffer.getvalue())

    def test_write_reports_the_path_it_rewrote(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "write", return_value="/tmp/technical.md"),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main(["--write"]), 0)
        self.assertIn("technical.md", buffer.getvalue())


class DeclarationAndDocTest(unittest.TestCase):
    """A declaration that is not a literal, and a doc block that has to be rewritten."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "judgement_map")

    def module_with(self, source: str) -> str:
        path = os.path.join(self.tmp.name, "m.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(source)
        return path

    def test_a_declaration_that_is_not_a_literal_reads_as_missing(self):
        path = self.module_with("READS = dict(unit='line')\n")
        with mock.patch.object(self.mod, "path_of", return_value=path):
            self.assertIsNone(self.mod.declared("audit/x.py"))

    def test_a_declaration_that_is_not_a_mapping_reads_as_missing(self):
        path = self.module_with("READS = ['line']\n")
        with mock.patch.object(self.mod, "path_of", return_value=path):
            self.assertIsNone(self.mod.declared("audit/x.py"))

    def test_a_doc_without_markers_is_stale(self):
        doc = os.path.join(self.tmp.name, "technical.md")
        with open(doc, "w", encoding="utf-8") as handle:
            handle.write("no markers here\n")
        with (
            mock.patch.object(self.mod, "DOC", os.path.basename(doc)),
            mock.patch.object(self.mod._config, "TOOLCHAIN_ROOT", self.tmp.name),
        ):
            self.assertTrue(self.mod.stale())

    def test_write_replaces_only_the_block(self):
        doc = os.path.join(self.tmp.name, "technical.md")
        with open(doc, "w", encoding="utf-8") as handle:
            handle.write(f"head\n{self.mod.START}\nold\n{self.mod.END}\ntail\n")
        with (
            mock.patch.object(self.mod, "DOC", os.path.basename(doc)),
            mock.patch.object(self.mod._config, "TOOLCHAIN_ROOT", self.tmp.name),
        ):
            self.mod.write()
        with open(doc, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("head", text)
        self.assertIn("tail", text)
        self.assertNotIn("old", text)

    def test_a_gate_without_a_declaration_makes_check_red(self):
        with mock.patch.object(self.mod, "judges", return_value=["audit/llm_policy.py"]):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(self.mod.main(["--check"]), 1)


if __name__ == "__main__":
    unittest.main()
