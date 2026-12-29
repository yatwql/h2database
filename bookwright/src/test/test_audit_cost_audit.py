#!/usr/bin/env python3
"""Cost audit: same-config comparison and quarter-cost threshold."""

from __future__ import annotations

import contextlib
import io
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

    def _usage(self, scenario: str, cost: float, tokens: int = 1000) -> dict:
        return {
            "scenario": scenario,
            "provider": "mock",
            "model": "mock-model",
            "display_currency": "CNY",
            "cost_display": cost,
            "tokens": tokens,
        }

    def _budget(self, payload: dict, name: str = "budget.json") -> str:
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
        return path

    def _report(self, ledger_path: str, budget: str, **overrides) -> str:
        payload = {
            "schema": 1,
            "chapter": "ch1-demo.md",
            "outcome": "ok",
            "paid_calls": 2,
            "ledger": {
                "path": ledger_path,
                "calls": 2,
                "rejected_drafts": 0,
                "refusals": 0,
            },
            "acceptance": {
                "zero_rejected_drafts": True,
                "gates_12_of_12": True,
                "scope_clean": True,
                "review_packet_complete": True,
                "zero_refusals": True,
            },
            "gates": {"expected": 12, "total": 12, "passed": 12, "all_ok": True},
            "scope": {"mode": "chapter", "chapter": "ch1-demo.md", "scope_violations": []},
            "offline_gate": {"allowed": True},
            "budget_policy": {
                "ok": True,
                "source": budget,
                "limits": {"max_calls": 5, "max_tokens": None, "max_cost": 1.0},
                "problems": [],
            },
        }
        payload.update(overrides)
        path = os.path.join(self.tmp.name, f"report-{len(os.listdir(self.tmp.name))}.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
        return path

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

    def test_usage_rows_without_kind_count_as_whole_book_calls(self) -> None:
        chapter = self._ledger(
            "chapter.jsonl",
            [
                self._call("chapter-draft", 0.15, 400),
                self._call("review", 0.05, 100),
            ],
        )
        whole = self._ledger(
            "whole-usage.jsonl",
            [
                self._usage("chapter-draft", 0.8, 600),
                self._usage("review", 0.2, 200),
                {"kind": "draft", "accepted": True},
            ],
        )
        report = self.audit.audit(chapter, whole)
        self.assertEqual(report["whole_book"]["calls"], 2)
        self.assertEqual(report["whole_book"]["tokens"], 800)
        self.assertEqual(report["whole_book"]["cost"], 1.0)
        self.assertTrue(report["comparison"]["comparable"])
        self.assertTrue(report["comparison"]["within_quarter"])

    def test_evidence_recomputes_proof_from_report_ledger_budget_and_scale(self) -> None:
        chapter = self._ledger(
            "chapter.jsonl",
            [
                {**self._call("chapter-draft", 0.2, 1000), "chapter": "ch1-demo.md"},
                {**self._call("review", 0.04, 200), "chapter": "ch1-demo.md"},
            ],
        )
        whole = self._ledger(
            "whole-usage.jsonl",
            [
                self._usage("chapter-draft", 0.6, 6000),
                self._usage("review", 0.4, 4000),
            ],
        )
        budget = self._budget({"max_calls": 5, "max_cost": 0.5})
        report = self._report(chapter, budget)
        payload = self.audit.evidence(report, whole, budget)
        self.assertTrue(payload["ok"], payload["reasons"])
        self.assertEqual(payload["comparison"]["ratio"], 0.24)
        self.assertEqual(payload["comparison"]["quarter_bound"], 0.25)
        self.assertTrue(payload["comparison"]["within_quarter"])
        self.assertEqual(payload["scale"]["calls_ratio"], 1.0)
        self.assertEqual(payload["scale"]["cost_ratio"], 0.24)
        self.assertTrue(payload["budget_check"]["ok"])
        for key in ("chapter_report", "chapter_ledger", "whole_book_ledger", "budget"):
            self.assertRegex(payload["inputs"][key]["sha256"], r"^[0-9a-f]{64}$")

    def test_evidence_rejects_budget_acceptance_quarter_and_ledger_mismatch(self) -> None:
        chapter = self._ledger(
            "chapter.jsonl",
            [
                {**self._call("chapter-draft", 0.2, 1000), "chapter": "ch1-demo.md"},
                {**self._call("review", 0.04, 200), "chapter": "ch1-demo.md"},
            ],
        )
        whole = self._ledger(
            "whole-usage.jsonl",
            [self._usage("chapter-draft", 1.0, 5000)],
        )
        tight_budget = self._budget({"max_calls": 1, "max_cost": 1.0}, "tight.json")
        payload = self.audit.evidence(self._report(chapter, tight_budget), whole, tight_budget)
        self.assertFalse(payload["ok"])
        self.assertFalse(payload["budget_check"]["ok"])
        self.assertIn("max_calls exceeded", " ".join(payload["reasons"]))

        good_budget = self._budget({"max_calls": 5, "max_cost": 1.0}, "good.json")
        rejected = self._report(
            chapter,
            good_budget,
            acceptance={
                "zero_rejected_drafts": False,
                "gates_12_of_12": True,
                "scope_clean": True,
                "review_packet_complete": True,
                "zero_refusals": True,
            },
        )
        payload = self.audit.evidence(rejected, whole, good_budget)
        self.assertFalse(payload["ok"])
        self.assertFalse(payload["checks"]["acceptance_all_true"])

        heavy = self._ledger("heavy-chapter.jsonl", [self._call("chapter-draft", 0.3)])
        payload = self.audit.evidence(
            self._report(heavy, good_budget, paid_calls=1), whole, good_budget
        )
        self.assertFalse(payload["ok"])
        self.assertFalse(payload["comparison"]["within_quarter"])

        other = self._ledger(
            "other.jsonl", [{**self._call("chapter-draft", 0.24, 1200), "chapter": "ch1-demo.md"}]
        )
        mismatched = self._report(
            chapter,
            good_budget,
            ledger={"path": other, "calls": 2},
        )
        payload = self.audit.evidence(mismatched, whole, good_budget, chapter_ledger=chapter)
        self.assertFalse(payload["ok"])
        self.assertFalse(payload["checks"]["ledger_matches_report"])

    def test_cli_evidence_mode_writes_json_and_returns_verdict_code(self) -> None:
        chapter = self._ledger(
            "chapter.jsonl",
            [
                {**self._call("chapter-draft", 0.2, 1000), "chapter": "ch1-demo.md"},
                {**self._call("review", 0.04, 200), "chapter": "ch1-demo.md"},
            ],
        )
        whole = self._ledger("whole-usage.jsonl", [self._usage("chapter-draft", 1.0, 5000)])
        budget = self._budget({"max_calls": 5, "max_cost": 1.0})
        report = self._report(chapter, budget)
        out = os.path.join(self.tmp.name, "evidence.json")
        argv = [
            "--report",
            report,
            "--whole-book-ledger",
            whole,
            "--budget",
            budget,
            "--out",
            out,
        ]
        with contextlib.redirect_stdout(io.StringIO()) as buffer:
            code = self.audit.main(argv)
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(buffer.getvalue())["ok"])
        self.assertTrue(json.loads(open(out, encoding="utf-8").read())["ok"])
        tight = self._budget({"max_calls": 1, "max_cost": 1.0}, "tight-cli.json")
        with contextlib.redirect_stdout(io.StringIO()):
            code = self.audit.main(
                [
                    "--report",
                    self._report(chapter, tight),
                    "--whole-book-ledger",
                    whole,
                    "--budget",
                    tight,
                ]
            )
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
