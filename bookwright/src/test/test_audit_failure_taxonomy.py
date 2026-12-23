#!/usr/bin/env python3
"""Failure taxonomy over frozen real-shaped rejection samples (offline)."""

from __future__ import annotations

import contextlib
import importlib
import io
import json
import os
import tempfile
import unittest

TAGS = ("layer:audit", "tier:fast")

HERE = os.path.dirname(os.path.abspath(__file__))


FROZEN_SAMPLES = r"""[
  {
    "at": "2026-01-01T00:00:00+00:00",
    "task": "mechanism",
    "problems": [
      "missing required mechanism facts: Step, a.go:10, state.Value"
    ],
    "response_text": "Entity a.go:10 carries state across the lifecycle.",
    "completion_tokens": 2046,
    "stop_reason": ""
  },
  {
    "at": "2026-01-01T00:00:10+00:00",
    "task": "architecture",
    "problems": [
      "missing required mechanism facts: helper, verify"
    ],
    "response_text": "Architecture summary with most of the required narrative present but two tokens absent.",
    "completion_tokens": 1806,
    "stop_reason": ""
  },
  {
    "at": "2026-01-01T00:00:20+00:00",
    "task": "architecture",
    "problems": [
      "citations absent from the evidence: a.go:164"
    ],
    "response_text": "Architecture summary citing a coordinate that is not in the supplied evidence.",
    "completion_tokens": 1486,
    "stop_reason": ""
  },
  {
    "at": "2026-01-01T00:00:30+00:00",
    "task": "flows",
    "problems": [
      "missing required mechanism facts: verify"
    ],
    "response_text": "Flow narrative with a missing fact.",
    "completion_tokens": 1794,
    "stop_reason": ""
  },
  {
    "at": "2026-01-01T00:00:40+00:00",
    "task": "tradeoffs",
    "problems": [
      "citations absent from the evidence: a.go:147, a.go:149"
    ],
    "response_text": "Trade-offs citing coordinates absent from evidence.",
    "completion_tokens": 1775,
    "stop_reason": ""
  }
]"""


class FailureTaxonomyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.run_dir = os.path.join(self.tmp.name, "run")
        self.state_dir = os.path.join(self.tmp.name, "state")
        os.makedirs(self.run_dir)
        os.makedirs(os.path.join(self.state_dir, "llm-rejected"))
        self.samples = json.loads(FROZEN_SAMPLES)
        run_rows = []
        state_rows = []
        usage_rows = []
        for index, sample in enumerate(self.samples):
            response_file = f"llm-rejected/sample-{index}.txt"
            with open(
                os.path.join(self.state_dir, response_file), "w", encoding="utf-8"
            ) as handle:
                handle.write(sample["response_text"])
            run_rows.append(
                {
                    "kind": "draft",
                    "accepted": False,
                    "task": sample["task"],
                    "problems": sample["problems"],
                    "at": sample["at"],
                }
            )
            state_rows.append(
                {
                    "task": sample["task"],
                    "problems": sample["problems"],
                    "response_path": response_file,
                    "stop_reason": sample.get("stop_reason", ""),
                }
            )
            usage_rows.append(
                {"at": sample["at"], "completion_tokens": sample["completion_tokens"]}
            )
        self._write_jsonl(os.path.join(self.run_dir, "ledger.jsonl"), run_rows)
        self._write_jsonl(os.path.join(self.state_dir, "llm-ledger.jsonl"), state_rows)
        self._write_jsonl(os.path.join(self.state_dir, "llm-usage.jsonl"), usage_rows)
        self.taxonomy = importlib.import_module("audit.failure_taxonomy")

    def _write_jsonl(self, path: str, rows: list[dict]) -> None:
        with open(path, "w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    def test_classifies_all_frozen_samples_and_routes_them(self) -> None:
        report = self.taxonomy.characterize(self.run_dir, self.state_dir)
        self.assertEqual(report["rejected"], 5)
        self.assertEqual(report["categories"].get("missing_required_facts"), 3)
        self.assertEqual(report["categories"].get("missing_citations"), 2)
        self.assertEqual({item["route"] for item in report["items"]}, {"plan-146"})
        first = report["items"][0]
        self.assertEqual(first["response_bytes"], len(self.samples[0]["response_text"]))
        self.assertEqual(first["completion_tokens"], 2046)
        self.assertIn("provider_billed_many_tokens", first["diagnosis"])

    def test_stop_reason_max_tokens_is_classified_as_provider_truncation(self) -> None:
        self.assertEqual(
            self.taxonomy._diagnose(["missing_required_facts"], 400, 2046, "max_tokens"),
            "provider_truncated_at_token_limit",
        )

    def test_cli_prints_json_for_a_run_directory(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.taxonomy.main(
                ["--run-dir", self.run_dir, "--state-dir", self.state_dir, "--json"]
            )
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["rejected"], 5)


if __name__ == "__main__":
    unittest.main()
