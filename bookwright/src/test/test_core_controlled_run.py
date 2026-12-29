#!/usr/bin/env python3
"""Controlled single-chapter runs: scope, budget gate, zero-call refusals and batch."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

CH1 = """# 第1章 示例总览

> **本章导读**: 本章说明示例包的输入处理。

## 1.1 模块版图

包 `org.example` 有类型 `Widget`。
入口见 `Widget.java:1`。

## 1.2 核心类型

类型 `Widget` 把输入转为输出。
详见第2章《核心模块》。

## 1.3 关键 API 与源码坐标

`Widget.render()` 见 `Widget.java:1`。
`Widget.reset()` 见 `Widget.java:2`。
实现还见 `Widget.java:3` 与 `Widget.java:4`。

**图 1-1: 展示 Widget 的处理路径**

```text
┌────┐
│Widget│
└────┘
```

## 1.4 阅读路径

先读本章。
再读第2章《核心模块》。
"""

CH2 = """# 第2章 核心模块

## 2.1 模块版图

包 `org.example.core` 有类型 `Widget1`。
入口见 `Widget1.java:1`。
详见第1章《示例总览》。

## 2.2 核心类型

类型 `Widget1` 承接输入。
结果在下一节说明。

## 2.3 关键 API 与源码坐标

`Widget1.run()` 见 `Widget1.java:1`。
其入口见 `Widget1.java:2`。
实现还见 `Widget1.java:3` 与 `Widget1.java:4`。

**图 2-1: 展示 Widget1 的运行过程**

```text
┌────┐
│Widget1│
└────┘
```

## 2.4 阅读路径

本章读完再回看第1章。
详见第1章《示例总览》的坐标表。
"""

INVENTORY = {
    "packages": {
        "org.example": {
            "path": "org/example",
            "lines": 80,
            "files": 1,
            "classes": [
                {
                    "name": "Widget",
                    "kind": "type",
                    "public": True,
                    "file": "Widget.java",
                    "rel": "org/example/Widget.java",
                    "api": ["render", "reset"],
                    "api_lines": {"render": 1, "reset": 2},
                }
            ],
        },
        "org.example.core": {
            "path": "org/example/core",
            "lines": 90,
            "files": 1,
            "classes": [
                {
                    "name": "Widget1",
                    "kind": "type",
                    "public": True,
                    "file": "Widget1.java",
                    "rel": "org/example/core/Widget1.java",
                    "api": ["run"],
                    "api_lines": {"run": 1},
                }
            ],
        },
    }
}


def _write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


class ControlledBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(_fixture.drop_stale_book_env)
        self.root = _fixture.build_book(os.path.join(self.tmp.name, "clean"))
        self._make_clean()

    def _make_clean(self) -> None:
        _write(os.path.join(self.root, "data", "manuscript", "ch1-test.md"), CH1)
        _write(os.path.join(self.root, "data", "manuscript", "ch2-test.md"), CH2)
        _write(os.path.join(self.root, "dist", "test-book.md"), "# 测试之书\n\n正文。\n")
        _write(
            os.path.join(self.root, "data", "state", "source-inventory.json"),
            json.dumps(INVENTORY),
        )

    def _budget(self, payload: dict, name: str = "budget.json") -> str:
        path = os.path.join(self.tmp.name, name)
        _write(path, json.dumps(payload))
        return path

    def _ledger_rows(self, path: str) -> list[dict]:
        if not os.path.isfile(path):
            return []
        with open(path, encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]


class PaidGateScopeBudgetTest(ControlledBase):
    def _gate(self, *args: str) -> tuple[int, dict]:
        code, out = _fixture.run_inproc(self.root, "audit/paid_gate.py", *args, "--json")
        return code, json.loads(out)

    def test_chapter_scope_is_reported_and_unknown_chapter_is_refused(self) -> None:
        code, allowed = self._gate("--chapter", "ch2-test.md")
        self.assertEqual(code, 0, allowed)
        self.assertTrue(allowed["allowed"])
        self.assertEqual(
            allowed["scope"],
            {
                "mode": "chapter",
                "chapter": "ch2-test.md",
                "allowed_chapters": ["ch2-test.md"],
                "other_chapters": "unchanged",
            },
        )
        self.assertTrue(allowed["budget"]["ok"])
        code, refused = self._gate("--chapter", "nope.md")
        self.assertEqual(code, 1, refused)
        self.assertFalse(refused["allowed"])
        self.assertIn("unknown chapter: nope.md", "\n".join(refused["missing"]))

    def test_zero_budget_and_prior_failure_refuse_without_any_model_call(self) -> None:
        budget = self._budget({"max_calls": 0})
        code, refused = self._gate("--chapter", "ch2-test.md", "--budget", budget)
        self.assertEqual(code, 1, refused)
        self.assertFalse(refused["allowed"])
        self.assertFalse(refused["budget"]["ok"])
        self.assertIn("max_calls=0", "\n".join(refused["missing"]))
        usage = os.path.join(self.root, "data", "state", "llm-usage.jsonl")
        self.assertFalse(os.path.exists(usage))

        ledger = os.path.join(self.tmp.name, "prior.jsonl")
        _write(
            ledger,
            json.dumps({"at": "2026-01-01T00:00:00+00:00", "kind": "failure", "error": "boom"})
            + "\n",
        )
        budget = self._budget({"max_calls": 5}, "budget-five.json")
        code, refused = self._gate(
            "--chapter", "ch2-test.md", "--budget", budget, "--ledger", ledger
        )
        self.assertEqual(code, 1, refused)
        self.assertIn("prior controlled run failed: boom", "\n".join(refused["missing"]))

    def test_budget_comes_from_llm_settings_when_no_budget_flag_is_given(self) -> None:
        settings = os.path.join(self.root, "data", "config", "llm_settings.json")
        with open(settings, encoding="utf-8") as handle:
            payload = json.load(handle)
        payload["budget"] = {"max_tokens": 0}
        _write(settings, json.dumps(payload))
        code, refused = self._gate("--chapter", "ch2-test.md")
        self.assertEqual(code, 1, refused)
        self.assertIn("max_tokens=0", "\n".join(refused["missing"]))

    def test_refusal_and_rejected_draft_ledger_rows_block_the_paid_gate(self) -> None:
        budget = self._budget({"max_calls": 5}, "budget-five-blocking.json")
        cases = (
            (
                {"kind": "refusal", "error": "budget refused: max_calls exhausted"},
                "budget refused: max_calls exhausted",
            ),
            (
                {"kind": "draft", "accepted": False, "problems": ["too short"]},
                "prior draft rejected: too short",
            ),
        )
        for index, (row, expected) in enumerate(cases):
            ledger = os.path.join(self.tmp.name, f"prior-blocking-{index}.jsonl")
            _write(
                ledger,
                json.dumps({"at": "2026-01-01T00:00:00+00:00", **row}) + "\n",
            )
            code, refused = self._gate(
                "--chapter", "ch2-test.md", "--budget", budget, "--ledger", ledger
            )
            self.assertEqual(code, 1, refused)
            self.assertIn(expected, "\n".join(refused["missing"]))

    def test_review_ledger_rows_do_not_block_the_paid_gate(self) -> None:
        budget = self._budget({"max_calls": 5}, "budget-five-review.json")
        ledger = os.path.join(self.tmp.name, "prior-review.jsonl")
        _write(
            ledger,
            json.dumps(
                {
                    "at": "2026-01-01T00:00:00+00:00",
                    "kind": "review",
                    "task": "review_technical",
                    "accepted": False,
                    "problems": ["1 finding(s) quoted text that is not in the draft"],
                }
            )
            + "\n",
        )
        code, allowed = self._gate(
            "--chapter", "ch2-test.md", "--budget", budget, "--ledger", ledger
        )
        self.assertEqual(code, 0, allowed)
        self.assertTrue(allowed["allowed"])


class RuntimeGuardTest(ControlledBase):
    def _llm(self):
        return _fixture.load_module(self.root, "_llm")

    def test_call_outside_chapter_scope_is_refused_before_the_provider(self) -> None:
        llm = self._llm()
        ledger = os.path.join(self.tmp.name, "run.jsonl")
        env = {
            "BOOK_RUN_SCOPE_CHAPTER": "ch2-test.md",
            "BOOK_CONTROLLED_RUN": "1",
            "BOOK_RUN_LEDGER": ledger,
        }
        with mock.patch.dict(os.environ, env, clear=False):
            os.environ.pop("BOOK_BUDGET_FILE", None)
            attempts: list[tuple] = []

            def fake_attempt(*args, **kwargs):
                attempts.append(args)
                return "[mock] ok"

            with mock.patch.object(llm, "_attempt", side_effect=fake_attempt):
                with self.assertRaises(llm.LLMError):
                    llm.complete("先写别的章", chapter="ch1-test.md")
                self.assertEqual(attempts, [])
                self.assertIn("ok", llm.complete("只写目标章", chapter="ch2-test.md"))
                self.assertEqual(len(attempts), 1)
        rows = self._ledger_rows(ledger)
        self.assertEqual([row["kind"] for row in rows], ["refusal", "call"])
        self.assertEqual(rows[1]["scope"], "chapter")
        self.assertEqual(rows[1]["chapter"], "ch2-test.md")
        self.assertGreater(rows[1]["prompt_tokens"], 0)

    def test_budget_is_checked_before_the_provider_call(self) -> None:
        llm = self._llm()
        ledger = os.path.join(self.tmp.name, "budget-run.jsonl")
        budget = self._budget({"max_calls": 0})
        env = {
            "BOOK_RUN_SCOPE_CHAPTER": "ch2-test.md",
            "BOOK_CONTROLLED_RUN": "1",
            "BOOK_RUN_LEDGER": ledger,
            "BOOK_BUDGET_FILE": budget,
        }
        with mock.patch.dict(os.environ, env, clear=False):
            calls = 0

            def fake_attempt(*args, **kwargs):
                nonlocal calls
                calls += 1
                return "[mock] ok"

            with mock.patch.object(llm, "_attempt", side_effect=fake_attempt):
                with self.assertRaises(llm.LLMError) as caught:
                    llm.complete("hi", chapter="ch2-test.md")
            self.assertEqual(calls, 0)
            self.assertIn("budget refused", str(caught.exception))
        rows = self._ledger_rows(ledger)
        self.assertEqual([row["kind"] for row in rows], ["refusal"])

    def test_single_provider_failure_is_not_retried_and_blocks_follow_up_calls(self) -> None:
        llm = self._llm()
        ledger = os.path.join(self.tmp.name, "failure.jsonl")
        table = {
            "providers": {"primary": {"kind": "mock"}, "backup": {"kind": "mock"}},
            "default_provider": "primary",
            "routing": {"scenario": {"summary": "primary"}, "book": {}, "chapter": {}},
        }
        env = {
            "BOOK_RUN_SCOPE_CHAPTER": "ch2-test.md",
            "BOOK_CONTROLLED_RUN": "1",
            "BOOK_RUN_LEDGER": ledger,
        }
        with (
            mock.patch.dict(os.environ, env, clear=False),
            mock.patch.object(llm, "providers", return_value=table),
        ):
            os.environ.pop("BOOK_BUDGET_FILE", None)
            providers_tried: list[str] = []

            def fail(*args, **kwargs):
                providers_tried.append(args[1])
                raise llm.LLMError("provider down")

            with mock.patch.object(llm, "_attempt", side_effect=fail):
                with self.assertRaises(llm.LLMError):
                    llm.complete("一次失败", chapter="ch2-test.md")
                self.assertEqual(providers_tried, ["primary"])
                with self.assertRaises(llm.LLMError) as caught:
                    llm.complete("不自动重试", chapter="ch2-test.md")
                self.assertIn("prior failure", str(caught.exception))
                self.assertEqual(providers_tried, ["primary"])
        rows = self._ledger_rows(ledger)
        self.assertEqual([row["kind"] for row in rows], ["failure", "refusal"])
        self.assertEqual(rows[0]["error"], "provider down")


class BenchmarkScopeTest(ControlledBase):
    def test_benchmark_records_scope_affected_files_and_violations(self) -> None:
        out = os.path.join(self.tmp.name, "bench.json")
        code, text = _fixture.run_inproc(
            self.root,
            "core/book_benchmark.py",
            "--book",
            self.root,
            "--chapter",
            "ch2-test.md",
            "--out",
            out,
        )
        self.assertIn(code, (0, 1), text)
        with open(out, encoding="utf-8") as handle:
            report = json.load(handle)
        scope = report["scope"]
        self.assertEqual(scope["mode"], "chapter")
        self.assertEqual(scope["chapter"], "ch2-test.md")
        self.assertEqual(scope["allowed_llm_chapters"], ["ch2-test.md"])
        self.assertEqual(scope["affected_files"], [])
        self.assertEqual(scope["unchanged_chapters"], ["ch1-test.md", "ch2-test.md"])
        self.assertEqual(report["ledger"]["calls"], 0)

        config = _fixture.load_module(self.root, "_config")
        runscope = _fixture.load_module(self.root, "_runscope")
        cfg = config.Config(self.root)
        before = runscope.chapter_snapshot(cfg)
        with open(
            os.path.join(self.root, "data", "manuscript", "ch1-test.md"), "a", encoding="utf-8"
        ) as handle:
            handle.write("\n意外改动\n")
        report_scope = runscope.chapter_scope_report(cfg, before, "ch2-test.md")
        self.assertEqual(report_scope["scope_violations"], ["ch1-test.md"])
        self.assertEqual(report_scope["affected_files"], ["ch1-test.md"])

    def test_whole_book_budget_refusal_without_explicit_ledger_uses_auto_ledger(self) -> None:
        out = os.path.join(self.tmp.name, "whole.json")
        ledger = f"{out}.ledger.jsonl"
        _write(
            ledger,
            json.dumps(
                {
                    "at": "2026-01-01T00:00:00+00:00",
                    "kind": "call",
                    "scope": "book",
                    "chapter": "",
                    "prompt_tokens": 10,
                    "completion_tokens": 5,
                    "cost": 0.01,
                    "cost_display": 0.01,
                    "display_currency": "CNY",
                }
            )
            + "\n",
        )
        budget = self._budget({"max_calls": 1}, "whole-budget.json")
        code, text = _fixture.run_inproc(
            self.root,
            "core/book_benchmark.py",
            "--book",
            self.root,
            "--generate",
            "llm",
            "--allow-write",
            "--out",
            out,
            "--budget",
            budget,
        )
        self.assertEqual(code, 2, text)
        self.assertIn("max_calls", text)
        self.assertFalse(
            os.path.exists(os.path.join(self.root, "data", "state", "llm-usage.jsonl"))
        )


class BatchRefusalTest(ControlledBase):
    def _run_batch(self, out_name: str, *extra: str) -> tuple[int, dict]:
        out_dir = os.path.join(self.tmp.name, out_name)
        code, out = _fixture.run_inproc(
            self.root,
            "core/controlled_run.py",
            "--book",
            self.root,
            "--chapter",
            "ch2-test.md",
            "--out-dir",
            out_dir,
            "--json",
            *extra,
        )
        payload = json.loads(out) if out.strip().startswith("{") else {}
        return code, payload

    def test_offline_gate_refusal_runs_no_paid_call_and_is_repeatable(self) -> None:
        with open(
            os.path.join(self.root, "data", "manuscript", "ch1-test.md"),
            "a",
            encoding="utf-8",
        ) as handle:
            handle.write("\n`NewMain` 是 `NewMain` 的公开入口。\n")
        before = _fixture.digest(os.path.join(self.root, "data", "manuscript", "ch2-test.md"))
        first_code, first = self._run_batch("refused-a")
        second_code, second = self._run_batch("refused-b")
        self.assertEqual((first_code, second_code), (1, 1))
        self.assertEqual(first["outcome"], "refused")
        self.assertEqual(first["paid_calls"], 0)
        self.assertEqual(second["paid_calls"], 0)
        self.assertEqual(first["failures"], second["failures"])
        self.assertEqual(first["offline_gate"]["allowed"], second["offline_gate"]["allowed"])
        out_dir = os.path.join(self.tmp.name, "refused-a")
        self.assertFalse(os.path.exists(os.path.join(out_dir, "benchmark.json")))
        self.assertFalse(os.path.exists(os.path.join(out_dir, "review-packet.md")))
        rows = self._ledger_rows(os.path.join(out_dir, "ledger.jsonl"))
        self.assertEqual([row["kind"] for row in rows], ["offline_gate"])
        self.assertFalse(
            os.path.exists(os.path.join(self.root, "data", "state", "llm-usage.jsonl"))
        )
        self.assertEqual(
            before, _fixture.digest(os.path.join(self.root, "data", "manuscript", "ch2-test.md"))
        )

    def test_zero_budget_refusal_has_zero_calls_and_no_outputs(self) -> None:
        budget = self._budget({"max_calls": 0})
        code, report = self._run_batch("refused-budget", "--budget", budget)
        self.assertEqual(code, 1)
        self.assertEqual(report["outcome"], "refused")
        self.assertEqual(report["paid_calls"], 0)
        self.assertIn("max_calls=0", "\n".join(report["failures"]))
        self.assertFalse(
            os.path.exists(os.path.join(self.tmp.name, "refused-budget", "benchmark.json"))
        )

    def test_uncreatable_out_dir_exits_two(self) -> None:
        blocker = os.path.join(self.tmp.name, "not-a-directory")
        _write(blocker, "file\n")
        code, out = _fixture.run_inproc(
            self.root,
            "core/controlled_run.py",
            "--book",
            self.root,
            "--chapter",
            "ch2-test.md",
            "--out-dir",
            blocker,
        )
        self.assertEqual(code, 2, out)
        self.assertIn("cannot create", out)


class BatchSuccessTest(ControlledBase):
    def _fake_run(self, command: list[str], env: dict, cwd: str):
        """Deterministic stand-in for the three child scripts, with ledger side effects."""
        script = os.path.basename(command[1])
        if script == "paid_gate.py":
            payload = {
                "allowed": True,
                "missing": [],
                "scope": {"mode": "chapter", "chapter": "ch2-test.md"},
                "budget": {"ok": True, "limits": {"max_calls": 24, "max_tokens": 120000}},
            }
            return 0, json.dumps(payload), "", 0.01
        if script == "book_benchmark.py":
            out_path = command[command.index("--out") + 1]
            ledger_path = command[command.index("--ledger") + 1]
            gates = {
                name: {"ok": True, "summary": "ok"}
                for name in (
                    "crossrefs",
                    "figure_facts",
                    "diagrams",
                    "placeholders",
                    "baselines",
                    "config_schema",
                    "style_schema",
                    "book_score",
                    "source_coverage",
                    "source_refs",
                    "book_consistency",
                    "longform_rounds",
                )
            }
            report = {
                "outcome": "ok",
                "failures": [],
                "gates": gates,
                "scope": {
                    "mode": "chapter",
                    "chapter": "ch2-test.md",
                    "allowed_llm_chapters": ["ch2-test.md"],
                    "changed_chapters": ["ch2-test.md"],
                    "unchanged_chapters": ["ch1-test.md"],
                    "affected_files": ["ch2-test.md"],
                    "scope_violations": [],
                },
            }
            _write(out_path, json.dumps(report))
            rows = [
                {
                    "at": "2026-01-01T00:00:00+00:00",
                    "kind": "call",
                    "scope": "chapter",
                    "chapter": "ch2-test.md",
                    "prompt_tokens": 100,
                    "completion_tokens": 50,
                    "tokens": 150,
                    "cost": 0.02,
                    "cost_display": 0.02,
                    "display_currency": "CNY",
                    "duration_s": 1.5,
                },
                {
                    "at": "2026-01-01T00:00:01+00:00",
                    "kind": "draft",
                    "scope": "chapter",
                    "chapter": "ch2-test.md",
                    "accepted": not getattr(self, "_reject_draft", False),
                    "problems": ["too short"] if getattr(self, "_reject_draft", False) else [],
                },
            ]
            with open(ledger_path, "a", encoding="utf-8") as handle:
                for row in rows:
                    handle.write(json.dumps(row) + "\n")
            return 0, "ok", "", 0.2
        if script == "review_packet.py":
            if "--json" in command:
                return 0, json.dumps({"chapter": "ch2-test.md", "inputs": ["target"]}), "", 0.01
            return 0, "# 单章评审包\n\n内容\n", "", 0.02
        return None, "", f"unexpected command {command}", 0.0

    def test_mid_batch_budget_refusal_fails_batch_exit_one(self) -> None:
        module = _fixture.load_module(self.root, "controlled_run", sub="core")
        budget = self._budget({"max_calls": 1}, "mid-budget.json")
        args = module._parser().parse_args(
            [
                "--book",
                self.root,
                "--chapter",
                "ch2-test.md",
                "--out-dir",
                "unused",
                "--budget",
                budget,
            ]
        )
        out_dir = os.path.join(self.tmp.name, "mid-refusal")
        os.makedirs(out_dir, exist_ok=True)
        fake_run = self._fake_run

        def refused_run(command, env, cwd):
            result = fake_run(command, env, cwd)
            if os.path.basename(command[1]) == "book_benchmark.py":
                ledger_path = command[command.index("--ledger") + 1]
                row = {
                    "at": "2026-01-01T00:00:02+00:00",
                    "kind": "refusal",
                    "scope": "chapter",
                    "chapter": "ch2-test.md",
                    "scenario": "chapter-draft",
                    "error": "budget refused: max_calls exhausted",
                    "duration_s": 0.0,
                }
                with open(ledger_path, "a", encoding="utf-8") as handle:
                    handle.write(json.dumps(row) + "\n")
            return result

        with mock.patch.object(module, "_run", side_effect=refused_run):
            code, report = module._run_batch(self.root, "ch2-test.md", args, out_dir)
        self.assertEqual(code, 1, report.get("failures"))
        self.assertEqual(report["outcome"], "failed")
        self.assertEqual(report["ledger"]["refusals"], 1)
        self.assertIn("budget refused", "\n".join(report["failures"]))

    def test_batch_is_repeatable_and_records_report_packet_gates_and_ledger(self) -> None:
        module = _fixture.load_module(self.root, "controlled_run", sub="core")
        budget = self._budget({"max_calls": 5}, "batch-budget.json")
        args = module._parser().parse_args(
            [
                "--book",
                self.root,
                "--chapter",
                "ch2-test.md",
                "--out-dir",
                "unused",
                "--budget",
                budget,
            ]
        )
        reports = []
        for name in ("run-a", "run-b"):
            out_dir = os.path.join(self.tmp.name, name)
            os.makedirs(out_dir, exist_ok=True)
            with mock.patch.object(module, "_run", side_effect=self._fake_run):
                code, report = module._run_batch(self.root, "ch2-test.md", args, out_dir)
            self.assertEqual(code, 0, report.get("failures"))
            reports.append(report)
        first, second = reports
        for report in reports:
            self.assertEqual(report["outcome"], "ok")
            self.assertEqual(report["gates"]["passed"], 12)
            self.assertTrue(report["gates"]["all_ok"])
            self.assertEqual(report["paid_calls"], 1)
            self.assertEqual(report["ledger"]["tokens"], 150)
            self.assertEqual(report["ledger"]["rejected_drafts"], 0)
            self.assertTrue(all(report["acceptance"].values()))
            self.assertEqual(report["ledger"]["duration_s"], 1.5)
            self.assertEqual(report["review_packet"]["chapter"], "ch2-test.md")
            self.assertGreater(report["review_packet"]["bytes"], 0)
        self.assertEqual(first["gates"], second["gates"])
        first_ledger = {key: value for key, value in first["ledger"].items() if key != "path"}
        second_ledger = {key: value for key, value in second["ledger"].items() if key != "path"}
        self.assertEqual(first_ledger, second_ledger)
        self.assertEqual(first["review_packet"]["sha256"], second["review_packet"]["sha256"])
        out_dir = os.path.join(self.tmp.name, "run-a")
        rows = self._ledger_rows(os.path.join(out_dir, "ledger.jsonl"))
        kinds = [row["kind"] for row in rows]
        self.assertIn("offline_gate", kinds)
        self.assertIn("call", kinds)
        self.assertIn("draft", kinds)
        self.assertEqual(kinds.count("gate"), 12)
        self.assertTrue(all(row.get("chapter") == "ch2-test.md" for row in rows))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "report.json")))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "review-packet.md")))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "review-packet.manifest.json")))

    def test_batch_without_budget_is_refused_before_provider_calls(self) -> None:
        module = _fixture.load_module(self.root, "controlled_run", sub="core")
        args = module._parser().parse_args(
            ["--book", self.root, "--chapter", "ch2-test.md", "--out-dir", "unused"]
        )
        out_dir = os.path.join(self.tmp.name, "no-budget")
        os.makedirs(out_dir, exist_ok=True)
        with (
            mock.patch.object(
                module,
                "_offline_gate",
                return_value=({"allowed": True, "missing": []}, 0, 0.01),
            ),
            mock.patch.object(module, "_run", side_effect=AssertionError("provider call")),
        ):
            code, report = module._run_batch(self.root, "ch2-test.md", args, out_dir)
        self.assertEqual(code, 1)
        self.assertEqual(report["outcome"], "refused")
        self.assertEqual(report["paid_calls"], 0)
        self.assertFalse(report["budget_policy"]["ok"])
        self.assertIn("no budget configured", "\n".join(report["failures"]))

    def test_rejected_draft_fails_batch_acceptance(self) -> None:
        module = _fixture.load_module(self.root, "controlled_run", sub="core")
        budget = self._budget({"max_calls": 5}, "reject-budget.json")
        args = module._parser().parse_args(
            [
                "--book",
                self.root,
                "--chapter",
                "ch2-test.md",
                "--out-dir",
                "unused",
                "--budget",
                budget,
            ]
        )
        out_dir = os.path.join(self.tmp.name, "rejected-draft")
        os.makedirs(out_dir, exist_ok=True)
        self._reject_draft = True
        with mock.patch.object(module, "_run", side_effect=self._fake_run):
            code, report = module._run_batch(self.root, "ch2-test.md", args, out_dir)
        self.assertEqual(code, 1)
        self.assertEqual(report["outcome"], "failed")
        self.assertFalse(report["acceptance"]["zero_rejected_drafts"])
        self.assertIn("rejected drafts", "\n".join(report["failures"]))

    def test_gate_summary_requires_all_twelve_and_batch_exits_one_when_short(self) -> None:
        module = _fixture.load_module(self.root, "controlled_run", sub="core")
        gates = {f"g{index}": {"ok": True} for index in range(11)}
        summary = module._gate_summary({"gates": gates})
        self.assertEqual(summary["passed"], 11)
        self.assertFalse(summary["all_ok"])

    def test_acceptance_summary_and_failures_cover_every_criterion(self) -> None:
        module = _fixture.load_module(self.root, "controlled_run", sub="core")
        self.assertEqual(
            module.ACCEPTANCE_KEYS,
            (
                "zero_rejected_drafts",
                "gates_12_of_12",
                "scope_clean",
                "review_packet_complete",
                "zero_refusals",
            ),
        )
        ledger = {
            "rejected_drafts": 0,
            "refusals": 0,
        }
        gates = {"all_ok": True, "passed": 12, "expected": 12}
        acceptance = module.acceptance_summary(ledger, gates, [], True)
        self.assertTrue(all(acceptance[key] for key in module.ACCEPTANCE_KEYS))
        self.assertEqual(module.acceptance_failures(acceptance, ledger, gates), [])
        broken = module.acceptance_summary(
            {"rejected_drafts": 2, "refusals": 1},
            {"all_ok": False, "passed": 11, "expected": 12},
            ["ch2-test.md"],
            False,
        )
        failures = " ".join(
            module.acceptance_failures(
                broken,
                {"rejected_drafts": 2, "refusals": 1},
                {"all_ok": False, "passed": 11, "expected": 12},
            )
        )
        for token in (
            "rejected drafts",
            "benchmark gates 11/12",
            "chapter scope changed",
            "review packet is missing",
            "budget/scope refusals",
        ):
            self.assertIn(token, failures)

    def test_plan_148_and_149_acceptance_bindings_match_the_contract(self) -> None:
        import os

        root = _fixture.TOOLCHAIN_ROOT
        quality = open(
            os.path.join(root, "docs", "archive", "v0.10", "review-quality-loop", "plan.md"),
            encoding="utf-8",
        ).read()
        cost = open(
            os.path.join(root, "docs", "archive", "v0.10", "cost-scale", "plan.md"),
            encoding="utf-8",
        ).read()
        for phrase in ("≥80/100", "无维度 <2", "架构/覆盖/样板均 ≥3", "当前基线", "acceptance"):
            self.assertIn(phrase, quality)
        for phrase in (
            "provider",
            "model",
            "display_currency",
            "未定价",
            "≤ 整书成本 × 1/4",
            "quarter_bound",
        ):
            self.assertIn(phrase, cost)

    def test_verdict_lines_are_recognized_by_run_long_status(self) -> None:
        import contextlib
        import io

        module = _fixture.load_module(self.root, "controlled_run", sub="core")
        run_long = _fixture.load_module(self.root, "run_long", sub="core")
        reports = (
            {
                "outcome": "ok",
                "chapter": "ch2-test.md",
                "gates": {"passed": 12, "expected": 12},
                "ledger": {"calls": 1, "tokens": 150, "cost": 0.02, "currency": "CNY"},
                "duration_s": 1.0,
                "report_path": "report.json",
            },
            {
                "outcome": "refused",
                "chapter": "ch2-test.md",
                "failures": ["offline gate refused"],
                "report_path": "report.json",
            },
        )
        for report in reports:
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                module._print_verdict(report)
            line = buffer.getvalue().strip()
            self.assertRegex(line, run_long.VERDICT_RE)


if __name__ == "__main__":
    unittest.main()
