#!/usr/bin/env python3
"""Shared fact-row contract, doc-summary shape, and the multi-language fact matrix."""

from __future__ import annotations

import importlib
import os
import re
import sys
import unittest
from unittest import mock

TAGS = ("layer:ingest", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
sys.path.insert(0, os.path.join(TOOLS_DIR, "lib"))

languages = importlib.import_module("ingest.languages")
_syntax = importlib.import_module("ingest.languages._syntax")
_base = importlib.import_module("ingest.languages._base")
_config = importlib.import_module("lib._config")

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")

# Per-case fact capabilities the fixtures actually exercise. Every fixture case must
# appear here so a new language or golden cannot skip the shared contract.
FACT_CONTRACT_MATRIX = {
    "c": ({"error"}, {"assert", "comment"}),
    "doc-missing": (set(), set()),
    "doc-present": (set(), set()),
    "go": ({"panic"}, {"comment"}),
    "java": (set(), set()),
    "java-edge": ({"throws", "throw"}, {"assert", "comment"}),
    "java-rules": ({"throw"}, {"assert", "comment"}),
    "kotlin": ({"throw"}, {"assert", "comment"}),
    "python": ({"raise"}, {"assert", "comment"}),
    "rust": ({"panic"}, {"assert", "comment"}),
}


def _fixture_dir(name: str) -> str:
    mini = os.path.join(FIXTURES, f"mini-{name}")
    return mini if os.path.isdir(mini) else os.path.join(FIXTURES, name)


def _analyze_case(name: str) -> dict:
    directory = _fixture_dir(name)
    language = name if name in languages.ANALYZERS else "java"
    with mock.patch.dict(_config.SOURCES, {"package_prefix": "org.example"}):
        inventory = languages.get(language).analyze(directory)
    inventory.pop("root", None)
    return inventory


class SharedFactSchemaTest(unittest.TestCase):
    def test_failure_row_uses_the_shared_keys_modes_and_truncation(self):
        row = _syntax.failure_row(
            "IllegalStateException",
            "throw",
            "  a message that is far too long to fit inside the forty-eight character budget  ",
            "a/B.java",
            7,
        )
        self.assertEqual(tuple(row), _syntax.FAILURE_KEYS)
        self.assertEqual(row["type"], "IllegalStateException")
        self.assertEqual(row["mode"], "throw")
        self.assertEqual(row["rel"], "a/B.java")
        self.assertEqual(row["line"], 7)
        self.assertLessEqual(len(row["reason"]), _syntax.REASON_LIMIT)
        self.assertTrue(row["reason"].endswith(_syntax.ELISION))
        self.assertNotIn("  ", row["reason"])

    def test_failure_row_keeps_an_empty_reason_and_rejects_unknown_modes(self):
        row = _syntax.failure_row("RuntimeException", "throws", None, "a/B.java", 3)
        self.assertEqual(row["reason"], "")
        with self.assertRaises(ValueError):
            _syntax.failure_row("Oops", "explode", "", "a.py", 1)

    def test_invariant_row_uses_the_shared_keys_kinds_and_truncation(self):
        row = _syntax.invariant_row(
            "comment",
            " ".join(["alpha"] * 40) + " must hold",
            "a/B.java",
            9,
        )
        self.assertEqual(tuple(row), _syntax.INVARIANT_KEYS)
        self.assertEqual(row["kind"], "comment")
        self.assertLessEqual(len(row["text"]), _syntax.INVARIANT_LIMIT)
        self.assertTrue(row["text"].endswith(_syntax.ELISION))
        with self.assertRaises(ValueError):
            _syntax.invariant_row("precondition", "x", "a.py", 1)

    def test_comment_invariants_leave_the_builder_in_the_shared_shape(self):
        comments = [(2, "Widget must never be null.", False)]
        rows = _syntax.comment_invariants(comments, "a/Widget.java")
        expected = _syntax.invariant_row(
            "comment", "Widget must never be null.", "a/Widget.java", 2
        )
        self.assertEqual(rows, [expected])
        self.assertEqual(tuple(rows[0]), _syntax.INVARIANT_KEYS)

    def test_first_sentence_is_re_exported_by_the_base(self):
        self.assertIs(_base.first_sentence, _syntax.first_sentence)


class SharedDocSummaryTest(unittest.TestCase):
    def test_doc_summary_strips_block_markup_and_inline_tags(self):
        spec = _syntax.DocSummarySpec(
            block_markup="*",
            inline_tag_re=re.compile(r"\{@[\w-]+\s+([^}]*)\}"),
        )
        raw = "* Widget {@code null} must never pass.\n * Second sentence."
        self.assertEqual(_syntax.doc_summary(raw, spec), "Widget null must never pass.")

    def test_doc_summary_drops_boilerplate_and_missing_docs(self):
        spec = _syntax.DocSummarySpec(boilerplate_re=re.compile(r"(?i)^do not edit\b"))
        self.assertEqual(_syntax.doc_summary("DO NOT EDIT. generated copy.", spec), "")
        self.assertEqual(_syntax.doc_summary("", spec), "")
        self.assertEqual(_syntax.doc_summary("   ", spec), "")

    def test_doc_summary_before_reads_line_comments_markers_and_attributes(self):
        text = "/// Docs for Row.\n#[derive(Debug)]\npub struct Row;\nint x;\n"
        code, comments = _syntax.scan(text)
        spec = _syntax.DocSummarySpec(markers="/!", attribute_prefix="#[")
        self.assertEqual(_syntax.doc_summary_before(text, comments, 3, spec), "Docs for Row.")
        self.assertEqual(_syntax.doc_summary_before(text, comments, 4, spec), "")
        self.assertEqual(_syntax.doc_summary_before(text, comments, 1, spec), "")

    def test_leading_doc_summary_ignores_comments_after_code(self):
        text = "/* Leading summary. */\nint x;\n/* Later summary. */\n"
        code, comments = _syntax.scan(text)
        self.assertEqual(_syntax.leading_doc_summary(code, comments), "Leading summary.")
        self.assertEqual(_syntax.leading_doc_summary("int x;\n", []), "")


class LanguageFactContractMatrixTest(unittest.TestCase):
    def _inventories(self) -> dict[str, dict]:
        cases = {
            name[: -len("-inventory.json")] for name in os.listdir(os.path.join(FIXTURES, "golden"))
        }
        return {name: _analyze_case(name) for name in sorted(cases)}

    def test_every_golden_case_is_covered_by_the_matrix(self):
        goldens = {
            name[: -len("-inventory.json")]
            for name in os.listdir(os.path.join(FIXTURES, "golden"))
            if name.endswith("-inventory.json")
        }
        self.assertEqual(set(FACT_CONTRACT_MATRIX), goldens)

    def test_every_language_fact_row_matches_the_shared_contract(self):
        for name, inventory in self._inventories().items():
            with self.subTest(case=name):
                for package in inventory["packages"].values():
                    for row in package["failures"]:
                        self.assertEqual(tuple(row), _syntax.FAILURE_KEYS)
                        self.assertIn(row["mode"], _syntax.FAILURE_MODES)
                        self.assertEqual(row["reason"], row["reason"].strip())
                        self.assertLessEqual(len(row["reason"]), _syntax.REASON_LIMIT)
                    for row in package["invariants"]:
                        self.assertEqual(tuple(row), _syntax.INVARIANT_KEYS)
                        self.assertIn(row["kind"], _syntax.INVARIANT_KINDS)
                        self.assertEqual(row["text"], row["text"].strip())
                        self.assertLessEqual(len(row["text"]), _syntax.INVARIANT_LIMIT)

    def test_the_matrix_records_the_modes_and_kinds_each_case_extracts(self):
        for name, inventory in self._inventories().items():
            expected_modes, expected_kinds = FACT_CONTRACT_MATRIX[name]
            modes = {
                row["mode"]
                for package in inventory["packages"].values()
                for row in package["failures"]
            }
            kinds = {
                row["kind"]
                for package in inventory["packages"].values()
                for row in package["invariants"]
            }
            with self.subTest(case=name):
                self.assertEqual(modes, expected_modes)
                self.assertEqual(kinds, expected_kinds)

    def test_doc_summary_goldens_cover_present_and_missing_summaries(self):
        present = _analyze_case("doc-present")["packages"]["org.example"]
        missing = _analyze_case("doc-missing")["packages"]["org.example"]
        self.assertEqual(
            present["summary"], "Documented package for the shared doc-summary contract."
        )
        self.assertEqual(
            present["classes"][0]["summary"],
            "Documented type whose first sentence speaks for the file.",
        )
        self.assertEqual(missing["summary"], "")
        self.assertTrue(all(unit["summary"] == "" for unit in missing["classes"]))

    def test_doc_summaries_carry_no_block_markup_or_tags(self):
        for name in ("doc-present", "doc-missing"):
            for package in _analyze_case(name)["packages"].values():
                summaries = [package["summary"], *(unit["summary"] for unit in package["classes"])]
                for summary in summaries:
                    with self.subTest(case=name, summary=summary):
                        self.assertNotIn("*", summary)
                        self.assertNotIn("@since", summary)
                        self.assertNotIn("\n", summary)


if __name__ == "__main__":
    unittest.main()
