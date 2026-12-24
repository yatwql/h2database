#!/usr/bin/env python3
"""Offline golden corpus gate for the LLM drafting contract."""

from __future__ import annotations

import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

from lib import _llm_golden  # noqa: E402


class LlmGoldenTest(unittest.TestCase):
    def test_golden_corpus_passes_and_rejects_wrong_shapes(self):
        self.assertEqual(_llm_golden.verify(), [])

    def test_paid_gate_refuses_when_golden_corpus_breaks(self):
        import importlib

        gate = importlib.import_module("audit.paid_gate")
        with (
            mock.patch.object(gate.book_proxy, "build_report", return_value={"passed": True, "missing": [], "dimensions": [], "overall": {}, "offline_gates": {}}),
            mock.patch.object(gate._llm_replay, "verify", return_value=[]),
            mock.patch.object(gate._llm_golden, "verify", return_value=["case broken"]),
            mock.patch.object(gate._runscope, "load_budget", return_value={"configured": False, "source": None, "max_calls": None, "max_tokens": None, "max_cost": None}),
            mock.patch.object(gate._runscope, "read_ledger", return_value=[]),
            mock.patch.object(gate._runscope, "prior_failure", return_value=""),
            mock.patch.object(gate._runscope, "budget_reasons", return_value=[]),
            mock.patch.object(gate._runscope, "budget_report", return_value={"ok": True, "problems": []}),
        ):
            decision = gate.evaluate()
        self.assertFalse(decision["allowed"])
        self.assertTrue(any("offline LLM golden" in item for item in decision["missing"]))


if __name__ == "__main__":
    unittest.main()
