#!/usr/bin/env python3
"""Mechanism fact edge cases: parsing, deduplication and summary prompt facts."""

from __future__ import annotations

import importlib
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")


class MechanismFactEdgeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.chapters = _fixture.load_module(self.root, "chapters")
        self.body = self.chapters.chapter_body
        self.design = self.body.design_sections

    def _packages(self) -> dict:
        return {
            "org.example": {
                "lines": 160,
                "files": 2,
                "summary": "核心引擎",
                "depends_on": {},
                "key_classes": [
                    {
                        "name": "Engine",
                        "kind": "type",
                        "lines": 120,
                        "public_methods": 2,
                        "summary": "核心引擎",
                        "rel": "Engine.java",
                        "line": 10,
                        "api": ["Commit", "Rollback"],
                        "api_lines": {"Commit": 20, "Rollback": 40},
                    }
                ],
                "paths": [],
            }
        }

    _BODIES = {
        "Engine.Commit": (
            "func (e *Engine) Commit() error {\n"
            "  e.pending = append(e.pending, 1)\n"
            "  e.flush()\n"
            "  return nil\n"
            "}\n"
        )
    }

    def test_method_free_call_is_not_reported_as_builtin_state_write(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        text = (
            "func (tx *Tx) Commit() {\n"
            "  tx.db.freelist.free(tx.meta.txid, tx.db.page(tx.meta.freelist))\n"
            "}\n"
        )
        changes = dossier.state_changes(text)
        self.assertNotIn(("tx.meta.txid", "free()"), [(c["target"], c["operator"]) for c in changes])

    def test_errors_keep_string_literals_and_exclude_return_nil(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        text = (
            "func (tx *Tx) write() error {\n"
            '  if bad { return fmt.Errorf("bad %d", n) }\n'
            '  panic("boom")\n'
            "  return nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(text, "tx.go:10")
        texts = [row["text"] for row in analysis["errors"]]
        self.assertTrue(any('fmt.Errorf("bad %d", n)' in line for line in texts), texts)
        self.assertTrue(any('panic("boom")' in line for line in texts), texts)
        self.assertFalse(any(line.strip() == "return nil" for line in texts), texts)

    def test_core_mechanism_rows_deduplicate_call_site_aliases_by_short_name(self):
        facts = importlib.import_module("ingest.mechanism_facts")
        evidence = {
            "mechanisms": [
                {"entry": "Commit", "entry_anchor": "tx.go:144", "body_analysis": {}}
            ],
            "core_mechanisms": [
                {"symbol": "Tx.Commit", "anchor": "tx.go:144"},
                {"symbol": "tx.write", "anchor": "tx.go:182"},
            ],
        }
        labels = [label for label, _row in facts._mechanism_rows(evidence)]
        self.assertEqual(labels, ["Commit", "tx.write"])

    def test_summary_prompt_carries_chapter_units_and_foreign_symbols(self):
        packages = self._packages()
        ordered = [("org.example", packages["org.example"])]
        ctx = self.body._chapter_context(1, packages, ordered, 160)
        ctx["chapter_file"] = "ch1-test.md"
        ctx["chapter_title"] = "核心机制"
        captured: dict = {}

        def fake_prose(kind, fallback, enabled=None, **facts):
            if kind == "summary":
                captured.update(facts)
            return fallback

        with (
            mock.patch.object(self.body, "prose", side_effect=fake_prose),
            mock.patch.object(
                self.design,
                "_method_excerpt",
                side_effect=lambda call, _anchor: self._BODIES.get(call, ""),
            ),
        ):
            self.body._summary_sections(1, packages, ctx, 10)
        self.assertEqual(captured["chapter"], "核心机制")
        self.assertIn("Engine", captured["required_facts"])
        self.assertIn("Engine", captured["symbols"])
        self.assertIn("foreign_symbols", captured)



if __name__ == "__main__":
    unittest.main()
