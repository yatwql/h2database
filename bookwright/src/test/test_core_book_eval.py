#!/usr/bin/env python3
"""Unified offline evaluation: manifest validation, deterministic diffing and checks."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")


def _write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


class BookEvalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(_fixture.drop_stale_book_env)
        self.root = _fixture.build_book(os.path.join(self.tmp.name, "fixture"))
        self.source = os.path.join(self.tmp.name, "source-tree")
        _write(os.path.join(self.source, "Main.java"), "class Main {}\n")
        self.usage_path = os.path.join(self.root, "data", "state", "llm-usage.jsonl")
        _write(
            self.usage_path,
            json.dumps({"scenario": "chapter-draft", "model": "demo", "tokens": 10}) + "\n",
        )
        self.module = _fixture.load_module(self.root, "book_eval", sub="core")

    def test_source_work_tree_gets_a_container_layout(self):
        tree = os.path.join(self.tmp.name, "work-tree")
        work_root = self.module._prepare_work_tree(tree)
        self.assertEqual(work_root, os.path.join(tree, "books"))
        self.assertTrue(os.path.isdir(work_root))
        self.assertTrue(os.path.isfile(os.path.join(tree, "data", "config", "base.json")))
        self.assertTrue(os.path.isfile(os.path.join(tree, "data", "config", "style.json")))

    def _manifest(self, entries: list, name: str = "eval-manifest.json") -> tuple[str, str]:
        path = os.path.join(self.tmp.name, name)
        _write(path, json.dumps({"schema": 1, "entries": entries}, ensure_ascii=False, indent=2))
        with open(path, "rb") as handle:
            return path, hashlib.sha256(handle.read()).hexdigest()

    def _report_for(self, command: list[str], run_no: int) -> dict:
        scaffolded = "--scaffold" in command
        if scaffolded:
            work_root = command[command.index("--work-root") + 1]
            source = command[command.index("--source") + 1]
            slug = (
                command[command.index("--slug") + 1]
                if "--slug" in command
                else os.path.basename(source)
            )
            root = os.path.join(work_root, slug)
            preparation = [
                {
                    "step": "scaffold",
                    "ok": True,
                    "exit_code": 0,
                    "seconds": 0.1 * run_no,
                    "summary": f"created 4 file(s) under {root}",
                    "package_prefix": "",
                }
            ]
        else:
            root = command[command.index("--book") + 1]
            source = None
            preparation = []
        mode = command[command.index("--generate") + 1] if "--generate" in command else "none"
        return {
            "schema": 1,
            "generated_at": f"2026-01-01T00:00:0{run_no}+00:00",
            "tool_version": "0.0-test",
            "protocol": {
                "name": "unfamiliar-repository-book-quality",
                "mode": mode,
                "chapter": None,
                "scaffolded": scaffolded,
                "source": source,
                "package_prefix": "",
                "gate_timeout_s": 30.0,
                "preparation": preparation,
            },
            "book": {
                "slug": os.path.basename(root),
                "root": root,
                "title": "fixture",
                "languages": ["java"],
            },
            "scope": {
                "mode": "book",
                "chapter": None,
                "allowed_llm_chapters": None,
                "changed_chapters": [],
                "unchanged_chapters": ["ch1-test.md"],
                "affected_files": [],
                "scope_violations": [],
            },
            "ledger": {
                "rows": 0,
                "calls": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "tokens": 0,
                "cost": 0.0,
                "currency": None,
                "duration_s": 0.5 * run_no,
                "drafts": 0,
                "rejected_drafts": 0,
                "rejected_attempts": 0,
                "refusals": 0,
                "failures": [],
                "gates": [],
            },
            "metrics": {
                "lines": {"total": 12, "nonblank": 10},
                "llm": {
                    "available": True,
                    "rows": 0,
                    "tokens": 0,
                    "cost": 0.0,
                    "usage_path": "data/state/llm-usage.jsonl",
                },
            },
            "gates": {
                "crossrefs": {
                    "ok": True,
                    "exit_code": 0,
                    "seconds": 0.1 * run_no,
                    "summary": "ok",
                    "findings": [],
                    "limit_s": 30.0,
                },
                "book_score": {
                    "ok": True,
                    "exit_code": 0,
                    "seconds": 0.2 * run_no,
                    "summary": "score=100 status=ok",
                    "findings": [],
                    "limit_s": 30.0,
                },
            },
            "runtime": {
                "total_s": 1.0 * run_no,
                "preparation_s": 0.2 * run_no,
                "gates_s": 0.3 * run_no,
                "gates": {"crossrefs": 0.1 * run_no},
            },
            "failures": [],
            "gaps": [],
            "outcome": "ok",
        }

    def _fake_runner(
        self,
        *,
        golden_code: int = 0,
        report_hook=None,
        skip_report_run: int | None = None,
        calls: list | None = None,
    ):
        def fake(command, env, cwd):
            if calls is not None:
                calls.append(command)
            script = os.path.basename(command[1])
            if script == "test_language_inventory_golden.py":
                summary = "OK" if golden_code == 0 else "FAILED (failures=1)"
                return (
                    golden_code,
                    summary if golden_code == 0 else "",
                    "" if golden_code == 0 else summary,
                    0.01,
                )
            if script != "book_benchmark.py":
                return 2, "", f"unexpected command: {command}", 0.0
            out_path = command[command.index("--out") + 1]
            run_no = 2 if os.path.basename(out_path).endswith("-run2.json") else 1
            report = self._report_for(command, run_no)
            if report_hook is not None:
                report_hook(report, run_no, command)
            if skip_report_run == run_no:
                return 0, "", "", 0.01
            _write(out_path, json.dumps(report, ensure_ascii=False, indent=2))
            return 0, "ok", "", 0.01

        return fake

    def _run_cli(self, argv: list[str], fake):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch.object(self.module, "_run", side_effect=fake):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = self.module._errors.run(self.module.main, argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def _report_path(self, output: str) -> str:
        lines = [line.strip() for line in output.splitlines() if line.strip()]
        self.assertTrue(lines and lines[0].startswith("离线评估"), output)
        for line in lines:
            if line.startswith("报告："):
                return line.split("报告：", 1)[1].strip()
        self.fail(f"report path missing from output: {output}")

    def test_consistent_book_and_source_entries_write_report_hashes_and_diffs(self):
        manifest, digest = self._manifest(
            [
                {
                    "id": "fixture-book",
                    "kind": "book",
                    "role": "existing-book",
                    "book_root": self.root,
                },
                {
                    "id": "fixture-source",
                    "kind": "source",
                    "role": "new-repo",
                    "source": self.source,
                    "language": "java",
                },
            ]
        )
        out_dir = os.path.join(self.tmp.name, "out")
        before = _fixture.digest(os.path.join(self.root, "data", "book", "book.toml"))
        code, stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", out_dir, "--json"],
            self._fake_runner(),
        )
        self.assertEqual(code, 0, stdout + stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["manifest_sha256"], digest)
        self.assertEqual(payload["manifest"]["sha256"], digest)
        self.assertEqual(payload["outcome"], "ok")
        self.assertEqual(payload["summary"]["consistent"], 2)
        self.assertTrue(payload["checks"]["language_golden"]["ok"])
        self.assertTrue(payload["checks"]["llm_usage"]["unchanged"])
        self.assertTrue(os.path.isfile(payload["report_path"]))
        self.assertEqual(json.load(open(payload["report_path"], encoding="utf-8")), payload)
        entries = {entry["id"]: entry for entry in payload["entries"]}
        for entry in entries.values():
            self.assertTrue(entry["consistent"], entry)
            self.assertEqual(entry["metrics_sha256"], entry["hashes"]["run2"]["metrics_sha256"])
            self.assertEqual(entry["gates_sha256"], entry["hashes"]["run2"]["gates_sha256"])
            self.assertRegex(entry["metrics_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(entry["gates_sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(os.path.isfile(entry["diff_path"]))
            diff = json.load(open(entry["diff_path"], encoding="utf-8"))
            self.assertEqual(diff["differences"], [])
            self.assertTrue(entry["llm_usage_unchanged"])
        source = entries["fixture-source"]
        self.assertTrue(source["llm_usage_unchanged"])
        first = json.load(open(source["runs"][0]["report_path"], encoding="utf-8"))
        second = json.load(open(source["runs"][1]["report_path"], encoding="utf-8"))
        self.assertNotEqual(first["book"]["root"], second["book"]["root"])
        self.assertNotEqual(first["generated_at"], second["generated_at"])
        self.assertNotIn("<temp-root>", json.dumps(first))
        self.assertEqual(
            before, _fixture.digest(os.path.join(self.root, "data", "book", "book.toml"))
        )

    def test_entry_generate_overrides_default_while_books_require_none(self):
        plain_source = os.path.join(self.tmp.name, "source-plain")
        _write(os.path.join(plain_source, "Plain.java"), "class Plain {}\n")
        manifest, _digest = self._manifest(
            [
                {"id": "fixture-book", "kind": "book", "book_root": self.root},
                {
                    "id": "fixture-source",
                    "kind": "source",
                    "source": self.source,
                    "language": "java",
                    "generate": "deterministic",
                },
                {
                    "id": "plain-source",
                    "kind": "source",
                    "source": plain_source,
                    "language": "java",
                },
            ]
        )
        out_dir = os.path.join(self.tmp.name, "per-entry-generate")
        calls: list = []
        code, stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", out_dir, "--json"],
            self._fake_runner(calls=calls),
        )
        self.assertEqual(code, 0, stdout + stderr)
        payload = json.loads(stdout)
        entries = {entry["id"]: entry for entry in payload["entries"]}
        self.assertEqual(entries["fixture-book"]["generate"], "none")
        self.assertEqual(entries["fixture-source"]["generate"], "deterministic")
        self.assertEqual(entries["plain-source"]["generate"], "none")
        modes: dict[str, set[str]] = {}
        for command in calls:
            if not command[1].endswith("book_benchmark.py"):
                continue
            key = (
                "book"
                if "--book" in command
                else os.path.basename(command[command.index("--source") + 1])
            )
            modes.setdefault(key, set()).add(command[command.index("--generate") + 1])
        self.assertEqual(modes["book"], {"none"})
        self.assertEqual(modes["source-tree"], {"deterministic"})
        self.assertEqual(modes["source-plain"], {"none"})
        rejected_out = os.path.join(self.tmp.name, "cli-deterministic")
        code, _stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", rejected_out, "--generate", "deterministic"],
            self._fake_runner(),
        )
        self.assertEqual(code, 2)
        self.assertIn("existing book entries are read-only", stderr)
        self.assertFalse(os.path.exists(rejected_out))

    def test_inconsistent_metrics_are_reported_with_diff_and_exit_one(self):
        manifest, _digest = self._manifest(
            [
                {
                    "id": "fixture-book",
                    "kind": "book",
                    "book_root": self.root,
                }
            ]
        )
        out_dir = os.path.join(self.tmp.name, "inconsistent")

        def mutate(report, run_no, _command):
            if run_no == 2:
                report["metrics"]["lines"]["nonblank"] += 1

        code, stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", out_dir],
            self._fake_runner(report_hook=mutate),
        )
        self.assertEqual(code, 1, stdout + stderr)
        self.assertIn("fixture-book", stdout)
        self.assertIn("不一致", stdout)
        report_path = self._report_path(stdout)
        payload = json.load(open(report_path, encoding="utf-8"))
        self.assertEqual(payload["outcome"], "failed")
        entry = payload["entries"][0]
        self.assertFalse(entry["consistent"])
        self.assertGreaterEqual(entry["diff_count"], 1)
        diff = json.load(open(entry["diff_path"], encoding="utf-8"))
        paths = {item["path"] for item in diff["differences"]}
        self.assertIn("metrics.lines.nonblank", paths)
        self.assertTrue(any("differ" in item for item in payload["failures"]))

    def test_missing_entry_path_duplicate_and_invalid_manifest_exit_two(self):
        out_dir = os.path.join(self.tmp.name, "invalid-out")
        cases = (
            (
                "missing-path",
                [
                    {
                        "id": "missing",
                        "kind": "book",
                        "book_root": os.path.join(self.tmp.name, "does-not-exist"),
                    }
                ],
                "not found",
            ),
            (
                "duplicate-id",
                [
                    {"id": "same", "kind": "book", "book_root": self.root},
                    {"id": "same", "kind": "source", "source": self.source},
                ],
                "duplicate entry id",
            ),
            (
                "duplicate-path",
                [
                    {"id": "one", "kind": "book", "book_root": self.root},
                    {"id": "two", "kind": "book", "book_root": self.root},
                ],
                "duplicate path",
            ),
            (
                "book-deterministic",
                [
                    {
                        "id": "book-det",
                        "kind": "book",
                        "book_root": self.root,
                        "generate": "deterministic",
                    }
                ],
                "existing book entries are read-only",
            ),
            (
                "invalid-entry-generate",
                [
                    {
                        "id": "bad-gen",
                        "kind": "source",
                        "source": self.source,
                        "generate": "llm",
                    }
                ],
                "generate must be one of",
            ),
            ("empty", [], "no entries"),
        )
        for name, entries, needle in cases:
            with self.subTest(case=name):
                manifest, _digest = self._manifest(entries, f"{name}.json")
                code, stdout, stderr = self._run_cli(
                    ["--manifest", manifest, "--out-dir", out_dir],
                    self._fake_runner(),
                )
                self.assertEqual(code, 2, stdout + stderr)
                self.assertIn(needle, stderr)
                self.assertFalse(os.path.exists(out_dir))

    def test_missing_benchmark_report_fails_entry_and_still_writes_report(self):
        manifest, _digest = self._manifest(
            [{"id": "fixture-book", "kind": "book", "book_root": self.root}]
        )
        out_dir = os.path.join(self.tmp.name, "missing-report")
        code, stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", out_dir],
            self._fake_runner(skip_report_run=2),
        )
        self.assertEqual(code, 1, stdout + stderr)
        payload = json.load(open(self._report_path(stdout), encoding="utf-8"))
        entry = payload["entries"][0]
        self.assertFalse(entry["consistent"])
        self.assertTrue(entry["errors"])
        self.assertIn("missing", " ".join(entry["errors"]))

    def test_llm_usage_change_is_detected_as_zero_change_failure(self):
        manifest, _digest = self._manifest(
            [{"id": "fixture-book", "kind": "book", "book_root": self.root}]
        )
        out_dir = os.path.join(self.tmp.name, "llm-change")

        def mutate_usage(report, run_no, _command):
            if run_no == 2:
                with open(self.usage_path, "a", encoding="utf-8") as handle:
                    handle.write(json.dumps({"scenario": "unexpected", "tokens": 1}) + "\n")

        code, stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", out_dir],
            self._fake_runner(report_hook=mutate_usage),
        )
        self.assertEqual(code, 1, stdout + stderr)
        payload = json.load(open(self._report_path(stdout), encoding="utf-8"))
        entry = payload["entries"][0]
        self.assertFalse(entry["llm_usage_unchanged"])
        self.assertFalse(payload["checks"]["llm_usage"]["unchanged"])
        self.assertNotEqual(
            entry["llm_usage"]["before"]["llm-usage.jsonl"]["sha256"],
            entry["llm_usage"]["after"]["llm-usage.jsonl"]["sha256"],
        )
        self.assertTrue(any("LLM usage changed" in item for item in payload["failures"]))

    def test_language_golden_failure_fails_evaluation(self):
        manifest, _digest = self._manifest(
            [{"id": "fixture-book", "kind": "book", "book_root": self.root}]
        )
        out_dir = os.path.join(self.tmp.name, "golden-fail")
        code, stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", out_dir, "--json"],
            self._fake_runner(golden_code=1),
        )
        self.assertEqual(code, 1, stdout + stderr)
        payload = json.loads(stdout)
        self.assertFalse(payload["checks"]["language_golden"]["ok"])
        self.assertTrue(any("language golden" in item for item in payload["failures"]))

    def test_json_output_and_manifest_sha_are_stable(self):
        manifest, digest = self._manifest(
            [
                {
                    "id": "fixture-book",
                    "kind": "book",
                    "role": "existing-book",
                    "book_root": self.root,
                }
            ]
        )
        out_dir = os.path.join(self.tmp.name, "json-output")
        code, stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", out_dir, "--json"],
            self._fake_runner(),
        )
        self.assertEqual(code, 0, stdout + stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["manifest_sha256"], digest)
        self.assertEqual(
            payload["entries"][0]["metrics_sha256"],
            payload["entries"][0]["hashes"]["run1"]["metrics_sha256"],
        )
        self.assertEqual(
            payload["entries"][0]["gates_sha256"],
            payload["entries"][0]["hashes"]["run1"]["gates_sha256"],
        )
        self.assertEqual(
            payload["entries"][0]["metrics_sha256"],
            payload["entries"][0]["hashes"]["run2"]["metrics_sha256"],
        )

    def _budget(self, payload: object, name: str = "budget.json") -> str:
        path = os.path.join(self.tmp.name, name)
        _write(path, json.dumps(payload, ensure_ascii=False))
        return path

    def test_report_records_per_round_budget_calls_and_rollback_conditions(self):
        manifest, _digest = self._manifest(
            [{"id": "fixture-book", "kind": "book", "book_root": self.root}]
        )
        budget_path = self._budget({"max_calls": 40, "max_cost": 1.0})
        out_dir = os.path.join(self.tmp.name, "policy-ok")

        def record_usage(report, _run_no, _command):
            report["ledger"].update({"calls": 1, "tokens": 120, "cost": 0.25, "currency": "CNY"})
            report["metrics"]["llm"].update(
                {"rows": 5, "tokens": 900, "cost": 2.5, "currency": "CNY"}
            )

        code, stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", out_dir, "--budget", budget_path, "--json"],
            self._fake_runner(report_hook=record_usage),
        )
        self.assertEqual(code, 0, stdout + stderr)
        payload = json.loads(stdout)
        protocol = payload["protocol"]
        self.assertEqual(
            protocol["budget"]["limits"],
            {"max_calls": 40, "max_tokens": None, "max_cost": 1.0},
        )
        self.assertTrue(protocol["budget"]["configured"])
        conditions = {item["id"]: item for item in protocol["rollback_conditions"]}
        self.assertTrue(conditions["inconsistent_runs"]["evaluated"])
        self.assertTrue(conditions["budget_exceeded"]["evaluated"])
        self.assertFalse(conditions["paid_review_regressed"]["evaluated"])
        entry = payload["entries"][0]
        self.assertEqual(entry["usage"]["run1"]["calls"], 1)
        self.assertEqual(entry["usage"]["run2"]["tokens"], 120)
        self.assertEqual(entry["usage"]["book"]["rows"], 5)
        self.assertEqual(entry["usage"]["book"]["cost"], 2.5)
        self.assertEqual(payload["budget"]["rounds"]["run1"]["calls"], 1)
        self.assertEqual(payload["budget"]["rounds"]["run2"]["cost"], 0.25)
        self.assertTrue(payload["budget"]["ok"])
        self.assertFalse(payload["rollback"]["required"])
        self.assertEqual(payload["rollback"]["triggered"], [])

    def test_budget_exceeded_triggers_rollback_and_fails_evaluation(self):
        manifest, _digest = self._manifest(
            [{"id": "fixture-book", "kind": "book", "book_root": self.root}]
        )
        budget_path = self._budget({"max_calls": 1, "max_cost": 0.5}, "budget-tight.json")
        out_dir = os.path.join(self.tmp.name, "policy-budget")

        def over_budget(report, _run_no, _command):
            report["ledger"].update({"calls": 2, "tokens": 10, "cost": 0.75, "currency": "CNY"})

        code, stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", out_dir, "--budget", budget_path],
            self._fake_runner(report_hook=over_budget),
        )
        self.assertEqual(code, 1, stdout + stderr)
        payload = json.load(open(self._report_path(stdout), encoding="utf-8"))
        self.assertEqual(payload["outcome"], "failed")
        self.assertFalse(payload["budget"]["ok"])
        self.assertTrue(payload["budget"]["problems"])
        self.assertEqual(payload["budget"]["rounds"]["run1"]["calls"], 2)
        self.assertIn("budget_exceeded", payload["rollback"]["triggered"])
        self.assertTrue(payload["rollback"]["required"])
        self.assertTrue(any(item.startswith("budget:") for item in payload["failures"]))

    def test_gate_quality_and_run_failures_trigger_rollback(self):
        manifest, _digest = self._manifest(
            [{"id": "fixture-book", "kind": "book", "book_root": self.root}]
        )
        out_dir = os.path.join(self.tmp.name, "policy-rollback")

        def degrade(report, _run_no, _command):
            report["outcome"] = "failed"
            report["failures"] = [{"gate": "crossrefs", "summary": "failed"}]
            report["gates"]["crossrefs"].update({"ok": False, "exit_code": 1})
            report["metrics"]["quality"] = {
                "available": True,
                "exit_code": 1,
                "problems": ["sample quality problem"],
            }

        code, stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", out_dir],
            self._fake_runner(report_hook=degrade),
        )
        self.assertEqual(code, 0, stdout + stderr)
        payload = json.load(open(self._report_path(stdout), encoding="utf-8"))
        self.assertEqual(payload["outcome"], "ok")
        self.assertTrue(payload["rollback"]["required"])
        triggered = payload["rollback"]["triggered"]
        for condition in ("run_failed", "gate_failed", "quality_problems"):
            self.assertIn(condition, triggered)
        entry = payload["entries"][0]
        self.assertTrue(entry["consistent"])
        self.assertTrue(entry["rollback"]["triggered"])
        self.assertEqual(payload["failures"], [])

    def test_invalid_budget_exits_two_and_writes_nothing(self):
        manifest, _digest = self._manifest(
            [{"id": "fixture-book", "kind": "book", "book_root": self.root}]
        )
        bad_budget = self._budget("not-an-object", "budget-bad.json")
        out_dir = os.path.join(self.tmp.name, "policy-bad")
        code, stdout, stderr = self._run_cli(
            ["--manifest", manifest, "--out-dir", out_dir, "--budget", bad_budget],
            self._fake_runner(),
        )
        self.assertEqual(code, 2, stdout + stderr)
        self.assertIn("budget", stderr)
        self.assertFalse(os.path.exists(out_dir))


if __name__ == "__main__":
    unittest.main()
