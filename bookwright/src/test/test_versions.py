#!/usr/bin/env python3
"""Tests for the three-version model and its consistency gate."""

import json
import os
import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:infra", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
sys.path.insert(0, os.path.join(TOOLS_DIR, "lib"))


class VersionsCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def config(self):
        return _fixture.load_module(self.root, "_config")

    def set_base(self, **sources) -> None:
        path = os.path.join(self.root, "data", "config", "base.json")
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        payload["sources"].update(sources)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)


class TestVersions(VersionsCase):
    def test_tool_version_defaults_to_package_constant(self):
        self.assertRegex(self.config().tool_version(), r"^\d+\.\d+(\.\d+)?(-dev)?$")

    def test_doc_version_comes_from_book_toml(self):
        self.assertEqual(self.config().doc_version(), self.config().VERSION)

    def test_source_version_from_explicit_config(self):
        self.set_base(version="9.9.9")
        self.assertEqual(self.config().source_version(), "9.9.9")

    def test_source_version_from_manifest(self):
        tree = os.path.join(self.root, "src-tree")
        os.makedirs(tree, exist_ok=True)
        with open(os.path.join(tree, "Cargo.toml"), "w", encoding="utf-8") as fh:
            fh.write('[package]\nname = "x"\nversion = "0.3.1"\n')
        self.set_base(src_main=tree, languages=["rust"])
        self.set_base(version=None) if False else None
        path = os.path.join(self.root, "data", "config", "base.json")
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        payload["sources"].pop("version", None)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        self.assertEqual(self.config().source_version(), "0.3.1")

    def test_versions_bundle(self):
        bundle = self.config().versions()
        self.assertEqual(set(bundle), {"tool", "source", "doc", "source_digest"})

    def state(self, payload: dict) -> None:
        path = os.path.join(self.root, "data", "state", "source-inventory.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)

    def test_the_bundle_carries_the_identity_the_inventory_recorded(self):
        self.set_base(version="2.5.259-SNAPSHOT")
        self.state({"source_version": "2.5.259-SNAPSHOT", "source_digest": "3f9a1c2e"})
        bundle = self.config().versions()
        self.assertEqual(
            (bundle["source"], bundle["source_digest"]), ("2.5.259-SNAPSHOT", "3f9a1c2e")
        )

    def test_an_inventory_without_the_record_answers_not_known(self):
        self.state({"source_version": "2.5.259-SNAPSHOT"})
        self.assertEqual(self.config().versions()["source_digest"], "")

    def test_an_inventory_that_cannot_be_read_answers_not_known(self):
        path = os.path.join(self.root, "data", "state", "source-inventory.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        self.assertEqual(self.config().versions()["source_digest"], "")

    def test_several_trees_have_no_single_identity_to_report(self):
        self.state({"source_digest": "3f9a1c2e"})
        self.set_base(
            roots=[
                {"label": "main", "path": "src/main"},
                {"label": "test", "path": "src/test"},
            ]
        )
        bundle = self.config().versions()
        self.assertIsInstance(bundle["source"], dict)
        self.assertEqual(bundle["source_digest"], "")

    def test_the_stamp_names_the_version_and_the_digest(self):
        versions = _fixture.load_module(self.root, "_book_versions")
        self.assertEqual(
            versions.source_stamp("2.5.259-SNAPSHOT", "3f9a1c2e"),
            "source=2.5.259-SNAPSHOT@3f9a1c2e",
        )

    def test_a_stamp_without_a_digest_still_names_the_version(self):
        versions = _fixture.load_module(self.root, "_book_versions")
        self.assertEqual(versions.source_stamp("2.5.259-SNAPSHOT"), "source=2.5.259-SNAPSHOT")

    def test_a_stamp_with_no_version_or_several_trees_is_empty(self):
        versions = _fixture.load_module(self.root, "_book_versions")
        self.assertEqual(versions.source_stamp("", "3f9a1c2e"), "")
        self.assertEqual(versions.source_stamp({"main": "1.0"}, "3f9a1c2e"), "")


class TestVersionGate(VersionsCase):
    def gate(self):
        return _fixture.load_module(self.root, "version_consistency")

    def run_gate(self) -> tuple[int, str]:
        return _fixture.run_inproc(self.root, "version_consistency.py")

    def test_gate_passes_when_headers_match(self):
        code, out = self.run_gate()
        self.assertEqual(code, 0, out[-400:])

    def test_gate_flags_mismatched_doc_header(self):
        docs = os.path.join(self.root, "docs", "managements")
        os.makedirs(docs, exist_ok=True)
        with open(os.path.join(docs, "plan.md"), "w", encoding="utf-8") as fh:
            # a version the software is not: the case must not depend on which
            # version the tree happens to carry today
            fh.write("# Plan\n\n> 版本：v9.9\n")
        code, out = self.run_gate()
        self.assertEqual(code, 1, out[-300:])
        self.assertIn("is not the software version", out)

    def test_a_chapter_that_spells_out_the_source_version_is_flagged(self):
        # the number lives on the cover table; a literal in a chapter cannot follow the
        # tree when it moves, and the reader cannot tell which of the two is current.
        # The version is passed in so the case does not depend on what the tree carries.
        gate = self.gate()
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n本书记载的源码版本是 9.9.9。\n")
        problems = gate.source_version_repeats("9.9.9-SNAPSHOT")
        self.assertTrue(any("ch1-test.md" in problem for problem in problems), problems)

    def test_the_cover_is_where_the_number_lives(self):
        gate = self.gate()
        problems = gate.source_version_repeats("9.9.9-SNAPSHOT")
        self.assertEqual([p for p in problems if "cover.md" in p], [])

    def test_gate_reports_tool_version(self):
        _code, out = self.run_gate()
        self.assertIn("tool", out)


if __name__ == "__main__":
    unittest.main()
