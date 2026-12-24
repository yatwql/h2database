#!/usr/bin/env python3
"""Cost audit: same-config comparison and quarter-cost threshold."""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from _cases import Base

TAGS = ("layer:audit", "tier:fast")


class CostAuditTest(Base):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "book")
        os.makedirs(self.root)
        self.audit = self._module()

    def _module(self):
        import importlib

        return importlib.import_module("audit.cost_audit")

    def _ledger(self, name: str, rows: list[dict]) -> str:
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        return path

    def _call(self, scenario: str, cost: float, tokens: int = 100) -> dict:
        return {
            "kind": "call",
            "scenario": scenario,
            "provider": "mock",
            "model": "mock-model",
            "display_currency": "CNY",
            "cost_display": cost,
            "tokens": tokens,
        }

    def test_breakdown_and_same_config_quarter_comparison(self) -> None:
        chapter = self._ledger(
            "chapter.jsonl",
            [
                self._call("chapter-draft", 0.2, 1000),
                self._call("review", 0.04, 200),
                {"kind": "draft", "accepted": False},
            ],
        )
        whole = self._ledger("whole.jsonl", [self._call("chapter-draft", 1.0, 5000)])
        report = self.audit.audit(chapter, whole)
        self.assertEqual(report["chapter"]["calls"], 2)
        self.assertEqual(report["chapter"]["tokens"], 1200)
        self.assertEqual(report["chapter"]["cost"], 0.24)
        self.assertEqual(report["chapter"]["rejected_drafts"], 1)
        self.assertTrue(report["comparison"]["comparable"])
        self.assertEqual(report["comparison"]["ratio"], 0.24)
        self.assertEqual(report["comparison"]["quarter_bound"], 0.25)
        self.assertTrue(report["comparison"]["within_quarter"])
        self.assertEqual(report["comparison"]["models"], ["mock-model"])
        self.assertRegex(report["ledger_sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(report["whole_book_ledger_sha256"], r"^[0-9a-f]{64}$")

    def test_quarter_boundary_is_inclusive_and_different_model_is_not_comparable(self) -> None:
        chapter = self._ledger("chapter-quarter.jsonl", [self._call("chapter-draft", 0.25)])
        whole = self._ledger("whole-quarter.jsonl", [self._call("chapter-draft", 1.0)])
        report = self.audit.audit(chapter, whole)
        self.assertTrue(report["comparison"]["comparable"])
        self.assertTrue(report["comparison"]["within_quarter"])
        other_model = self._ledger(
            "whole-other-model.jsonl",
            [{**self._call("chapter-draft", 1.0), "model": "other-model"}],
        )
        comparison = self.audit.audit(chapter, other_model)["comparison"]
        self.assertFalse(comparison["comparable"])
        self.assertIn("provider/model configuration differs", comparison["reasons"])
        self.assertFalse(comparison["within_quarter"])
        unpriced = self._ledger(
            "chapter-unpriced.jsonl",
            [{k: v for k, v in self._call("chapter-draft", 0.1).items() if k != "cost_display"}],
        )
        comparison = self.audit.audit(unpriced, whole)["comparison"]
        self.assertFalse(comparison["comparable"])
        self.assertIn("unpriced calls present", " ".join(comparison["reasons"]))

    def test_mismatched_provider_or_currency_is_not_comparable(self) -> None:
        chapter = self._ledger("chapter.jsonl", [self._call("chapter-draft", 0.5)])
        whole = self._ledger(
            "whole.jsonl",
            [{**self._call("chapter-draft", 1.0), "provider": "other"}],
        )
        comparison = self.audit.audit(chapter, whole)["comparison"]
        self.assertFalse(comparison["comparable"])
        self.assertIn("provider/model configuration differs", comparison["reasons"])


if __name__ == "__main__":
    unittest.main()
