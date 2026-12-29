#!/usr/bin/env python3
"""Shared fact-row contract, doc-summary shape, and the multi-language fact matrix."""

from __future__ import annotations

import ast
import importlib
import json
import os
import re
import shutil
import sys
import tempfile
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
GOLDEN = os.path.join(FIXTURES, "golden")


def _golden_cases() -> dict[str, dict]:
    """Golden case name -> its stored inventory, the metadata source for language."""
    cases: dict[str, dict] = {}
    for filename in sorted(os.listdir(GOLDEN)):
        if not filename.endswith("-inventory.json"):
            continue
        with open(os.path.join(GOLDEN, filename), encoding="utf-8") as handle:
            cases[filename[: -len("-inventory.json")]] = json.load(handle)
    return cases


def _fixture_dir(name: str) -> str:
    mini = os.path.join(FIXTURES, f"mini-{name}")
    return mini if os.path.isdir(mini) else os.path.join(FIXTURES, name)


def _analyze_case(name: str) -> dict:
    directory = _fixture_dir(name)
    language = _golden_cases().get(name, {}).get("language", name)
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


class CapabilityMatrixTest(unittest.TestCase):
    """The declared adapter capability matrix is the single fact spec for every language."""

    def test_every_registered_analyzer_declares_a_matrix_row(self):
        for language, analyzer in sorted(languages.ANALYZERS.items()):
            with self.subTest(language=language):
                self.assertIsInstance(analyzer.capabilities, _base.Capabilities)
        self.assertEqual(sorted(languages.capability_matrix()), sorted(languages.ANALYZERS))

    def test_registering_a_language_without_capabilities_is_reported(self):
        class BareAnalyzer(_base.Analyzer):
            name = "bare"
            suffixes = (".bare",)

        with mock.patch.dict(languages.ANALYZERS, {"bare": BareAnalyzer}, clear=True):
            with self.assertRaises(SystemExit):
                languages.capability_matrix()

    def test_a_new_registered_analyzer_enters_the_matrix_without_test_edits(self):
        class ProbeAnalyzer(_base.Analyzer):
            name = "probe"
            suffixes = (".probe",)
            capabilities = _base.Capabilities(
                package="directory",
                visibility="naming",
                dependencies="imports",
                failures=("raise",),
                invariants=("comment",),
                calls=True,
                docs=("module", "unit"),
            )

        with mock.patch.dict(languages.ANALYZERS, {"probe": ProbeAnalyzer}, clear=True):
            matrix = languages.capability_matrix()
        self.assertEqual(matrix["probe"]["failures"], ["raise"])

    def test_pipeline_and_architecture_gate_have_no_language_literals(self):
        names = set(languages.ANALYZERS)
        suffixes = {
            suffix for analyzer in languages.ANALYZERS.values() for suffix in analyzer.suffixes
        }
        targets = [
            os.path.join(TOOLS_DIR, "ingest", "digest.py"),
            os.path.join(TOOLS_DIR, "audit", "check_architecture.py"),
        ]
        for path in targets:
            with open(path, encoding="utf-8") as handle:
                tree = ast.parse(handle.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    with self.subTest(path=path, literal=node.value):
                        self.assertNotIn(node.value, names | suffixes)

    def test_capabilities_reject_unknown_vocabulary(self):
        with self.assertRaises(ValueError):
            _base.Capabilities("module", "naming", "imports")
        with self.assertRaises(ValueError):
            _base.Capabilities("directory", "guess", "imports")
        with self.assertRaises(ValueError):
            _base.Capabilities("directory", "naming", "includes", failures=("explode",))
        with self.assertRaises(ValueError):
            _base.Capabilities("directory", "naming", "imports", invariants=("guess",))
        with self.assertRaises(ValueError):
            _base.Capabilities("directory", "naming", "imports", docs=("class",))

    def _package_strategy(self, language: str) -> str:
        """Probe how package keys respond to the file's directory."""
        fixture = _fixture_dir(language)
        source = languages.get(language).discover(fixture)[0]
        with tempfile.TemporaryDirectory() as tmp:
            packages = []
            for folder in ("probe/left", "probe/right"):
                target = os.path.join(tmp, folder, os.path.basename(source))
                os.makedirs(os.path.dirname(target))
                shutil.copyfile(source, target)
                packages.append(languages.get(language).package_of(tmp, target))
        return "declared" if packages[0] == packages[1] else "directory"

    def test_the_declared_matrix_matches_what_the_adapters_extract(self):
        goldens = _golden_cases()
        for language in sorted(languages.ANALYZERS):
            caps = languages.ANALYZERS[language].capabilities
            cases = [name for name, data in goldens.items() if data["language"] == language]
            with self.subTest(language=language):
                self.assertTrue(cases, f"{language}: 没有可核验的黄金夹具")
                inventories = [_analyze_case(name) for name in cases]
                packages = [p for inv in inventories for p in inv["packages"].values()]
                failures = {r["mode"] for p in packages for r in p["failures"]}
                invariants = {r["kind"] for p in packages for r in p["invariants"]}
                public_flags = {u["public"] for p in packages for u in p["classes"]}
                deps = any(p["depends_on"] for p in packages)
                calls = any(p["paths"] for p in packages)
                doc_scopes = set()
                if any(p["summary"] for p in packages):
                    doc_scopes.add("module")
                if any(u["summary"] for p in packages for u in p["classes"]):
                    doc_scopes.add("unit")
                self.assertEqual(self._package_strategy(language), caps.package)
                self.assertEqual(public_flags, {True, False})
                self.assertEqual(deps, bool(caps.dependencies))
                self.assertEqual(failures, set(caps.failures))
                self.assertEqual(invariants, set(caps.invariants))
                self.assertEqual(calls, caps.calls)
                self.assertEqual(doc_scopes, set(caps.docs))


class LanguageFactContractMatrixTest(unittest.TestCase):
    def _inventories(self) -> dict[str, dict]:
        cases = {
            name[: -len("-inventory.json")] for name in os.listdir(os.path.join(FIXTURES, "golden"))
        }
        return {name: _analyze_case(name) for name in sorted(cases)}

    def test_every_golden_case_names_a_registered_language(self):
        for name, golden in _golden_cases().items():
            with self.subTest(case=name):
                self.assertIn(golden["language"], languages.ANALYZERS)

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

    def test_each_case_stays_within_its_language_capabilities(self):
        goldens = _golden_cases()
        for name, inventory in self._inventories().items():
            caps = languages.ANALYZERS[goldens[name]["language"]].capabilities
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
                self.assertLessEqual(modes, set(caps.failures))
                self.assertLessEqual(kinds, set(caps.invariants))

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
