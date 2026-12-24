#!/usr/bin/env python3
"""Multi-round review: lenses, verbatim quotes, cross-lens dedupe and the report contract."""

from __future__ import annotations

import io
import json
import os
import tempfile
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

FINDING_A = {
    "section": "1.1 小节",
    "quote": "正文一段。",
    "reason": "断言没有解释",
    "evidence": "正文引用 `MVStore.java:10`",
}
FINDING_B = {
    "section": "1.9 本章小结",
    "quote": "小结。",
    "reason": "小结没有回答开头提出的问题",
    "evidence": "缺少呼应",
}
FINDING_C = {
    "section": "1.1 小节",
    "quote": "正文引用 `MVStore.java:10` 与 `MVStore.bumpChunk()`。",
    "reason": "读者找不到这个坐标的来源",
    "evidence": "正文只给了坐标",
}
INVENTED = {
    "section": "1.1 小节",
    "quote": "这句话正文里没有。",
    "reason": "引用不到原文",
    "evidence": "无",
}


def _reply(findings: list[dict]) -> str:
    return json.dumps(findings, ensure_ascii=False)


class ReviewRoundsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "review_rounds")
        self.manuscript = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        self.report = os.path.join(self.root, "data", "state", "review-report.json")

    def run_rounds(self, *args: str, replies: list[object]) -> tuple[int, str, str, list[dict]]:
        remaining = list(replies)
        calls: list[dict] = []

        def complete(prompt: str, scenario: str = "chapter-draft", **kwargs) -> str:
            calls.append({"prompt": prompt, "scenario": scenario, "kwargs": kwargs})
            reply = remaining.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return str(reply)

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(self.mod._llm, "complete", side_effect=complete),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = self.mod.main(list(args))
        return code, out.getvalue(), err.getvalue(), calls

    def read_report(self) -> dict:
        with open(self.report, encoding="utf-8") as fh:
            return json.load(fh)

    def ledger(self) -> list[dict]:
        path = os.path.join(self.root, "data", "state", "llm-ledger.jsonl")
        with open(path, encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]

    def test_lenses_filter_quotes_dedupe_and_write_a_deterministic_report(self):
        before = _fixture.digest(self.manuscript)
        code, out, err, calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--json",
            replies=[
                _reply([FINDING_A, INVENTED]),
                _reply([FINDING_A, FINDING_B]),
                _reply([FINDING_C]),
            ],
        )
        self.assertEqual(code, 0, err or out[-300:])
        self.assertEqual(len(calls), 3)
        self.assertTrue(all(call["scenario"] == "review" for call in calls))
        report = self.read_report()
        self.assertEqual(json.loads(out), report)
        self.assertEqual(
            report["counts"],
            {
                "calls": 3,
                "findings": 3,
                "dropped": 1,
                "duplicates": 1,
                "errors": 0,
            },
        )
        by_quote = {row["quote"]: row for row in report["findings"]}
        self.assertNotIn(INVENTED["quote"], by_quote)
        row_a = by_quote[FINDING_A["quote"]]
        self.assertEqual(row_a["lenses"], ["technical", "structure"])
        self.assertEqual(row_a["rounds"], [1])
        self.assertEqual(row_a["evidence"], FINDING_A["evidence"])
        self.assertEqual(by_quote[FINDING_B["quote"]]["lenses"], ["structure"])
        self.assertEqual(by_quote[FINDING_C["quote"]]["lenses"], ["reader"])
        self.assertEqual(report["lenses"], ["technical", "structure", "reader"])
        self.assertEqual(report["lens_prompts"], self.mod.LENS_PROMPTS)
        self.assertEqual(report["targets"][0]["file"], "ch1-test.md")
        self.assertEqual(_fixture.digest(self.manuscript), before)
        tasks = [row["task"] for row in self.ledger()]
        self.assertEqual(tasks, ["review_technical", "review_structure", "review"])
        first = open(self.report, "rb").read()
        code, _out, _err, _calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            replies=[
                _reply([FINDING_A, INVENTED]),
                _reply([FINDING_A, FINDING_B]),
                _reply([FINDING_C]),
            ],
        )
        self.assertEqual(code, 0)
        self.assertEqual(open(self.report, "rb").read(), first)

    def test_multiple_rounds_repeat_the_lens_and_fold_duplicate_findings(self):
        before = _fixture.digest(self.manuscript)
        code, out, err, calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--lens",
            "reader",
            "--rounds",
            "2",
            replies=[_reply([FINDING_A]), _reply([FINDING_A])],
        )
        self.assertEqual(code, 0, err or out[-300:])
        self.assertEqual(len(calls), 2)
        self.assertIn("多轮评审完成", out)
        report = self.read_report()
        self.assertEqual(report["rounds"], 2)
        self.assertEqual(report["counts"]["calls"], 2)
        self.assertEqual(report["counts"]["duplicates"], 1)
        self.assertEqual(len(report["findings"]), 1)
        self.assertEqual(report["findings"][0]["rounds"], [1, 2])
        self.assertEqual(report["lenses"], ["reader"])
        self.assertEqual(_fixture.digest(self.manuscript), before)

    def test_a_lens_subset_makes_only_the_named_calls(self):
        code, out, err, calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--lens",
            "technical",
            "--json",
            replies=[_reply([FINDING_A])],
        )
        self.assertEqual(code, 0, err or out[-300:])
        self.assertEqual(len(calls), 1)
        report = self.read_report()
        self.assertEqual(report["lenses"], ["technical"])
        self.assertEqual(report["lens_prompts"], {"technical": "review_technical"})
        self.assertEqual(report["calls"][0]["prompt"], "review_technical")

    def test_dry_run_plans_without_calling_the_model_or_writing(self):
        out = io.StringIO()
        with (
            mock.patch.object(
                self.mod._llm, "complete", side_effect=AssertionError("must not call")
            ),
            redirect_stdout(out),
        ):
            code = self.mod.main(["--chapter", "ch1-test.md", "--rounds", "2", "--dry-run"])
        self.assertEqual(code, 0)
        plan = json.loads(out.getvalue())
        self.assertTrue(plan["dry_run"])
        self.assertEqual(plan["lenses"], ["technical", "structure", "reader"])
        self.assertEqual(plan["rounds"], 2)
        self.assertEqual(plan["calls"], 6)
        self.assertFalse(os.path.exists(self.report))

    def test_llm_unavailable_returns_clean_error_without_a_report(self):
        before = _fixture.digest(self.manuscript)
        error = self.mod._llm.LLMError("provider down")
        code, _out, err, calls = self.run_rounds("--chapter", "ch1-test.md", replies=[error])
        self.assertEqual(code, 1)
        self.assertEqual(len(calls), 1)
        self.assertIn("模型调用失败", err)
        self.assertFalse(os.path.exists(self.report))
        self.assertEqual(_fixture.digest(self.manuscript), before)
        code, out, _err, _calls = self.run_rounds(
            "--chapter", "ch1-test.md", "--json", replies=[self.mod._llm.LLMError("down")]
        )
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertIsNone(payload["findings"])
        self.assertIn("模型调用失败", payload["reason"])
        last = self.ledger()[-1]
        self.assertFalse(last["accepted"])
        self.assertIn("model call failed", " ".join(last["problems"]))

    def test_an_unusable_reply_is_recorded_and_the_rest_still_runs(self):
        code, _out, _err, calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            replies=["我说不准。", "我仍说不准。", _reply([]), _reply([])],
        )
        self.assertEqual(code, 1)
        self.assertEqual(len(calls), 4)
        self.assertIn("JSON", calls[1]["prompt"])
        report = self.read_report()
        self.assertEqual(report["counts"]["errors"], 1)
        self.assertEqual(report["counts"]["findings"], 0)
        self.assertEqual(report["errors"][0]["lens"], "technical")
        self.assertIn("finding objects", report["errors"][0]["reason"])

    def test_dropped_review_quote_is_a_review_row_and_does_not_block_a_later_run(self):
        from lib import _runscope

        ledger = os.path.join(self.tmp.name, "run.jsonl")
        with mock.patch.dict(os.environ, {"BOOK_RUN_LEDGER": ledger}):
            code, out, err, _calls = self.run_rounds(
                "--chapter",
                "ch1-test.md",
                replies=[_reply([FINDING_A, INVENTED]), _reply([]), _reply([])],
            )
        self.assertEqual(code, 0, err or out[-300:])
        with open(ledger, encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row["kind"] == "review" for row in rows))
        self.assertEqual([row["accepted"] for row in rows], [False, True, True])
        self.assertEqual(_runscope.prior_failure(rows), "")

    def test_usage_errors_are_reported_as_exit_two(self):
        cases = (
            ("--lens", "nope"),
            ("--rounds", "4"),
            ("--chapter", "ch99-missing.md"),
            ("--chapter", "../config/base.json"),
        )
        for args in cases:
            with self.subTest(args=args):
                code, out = _fixture.run_inproc(self.root, "core/review_rounds.py", *args)
                self.assertEqual(code, 2, out)
                self.assertNotIn("Traceback", out)

    def test_default_targets_every_configured_chapter_with_an_h1(self):
        code, out, err, calls = self.run_rounds(
            "--lens", "reader", "--json", replies=[_reply([]), _reply([])]
        )
        self.assertEqual(code, 0, err or out[-300:])
        self.assertEqual(len(calls), 2)
        report = self.read_report()
        self.assertEqual(report["chapters"], ["ch1-test.md", "ch2-test.md"])
        self.assertEqual(len(report["targets"]), 2)
        self.assertEqual(report["findings"], [])


class ReviewPromptPackTest(unittest.TestCase):
    """The shipped language pack and its packaged copy carry renderable lens prompts."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def prompt_files(self) -> tuple[str, str]:
        base = _fixture.TOOLCHAIN_ROOT
        return (
            os.path.join(base, "data", "language", "zh.json"),
            os.path.join(base, "src", "python", "lib", "_defaults", "language", "zh.json"),
        )

    def test_both_language_packs_carry_the_same_review_prompts(self):
        tree_path, packaged_path = self.prompt_files()
        packs = []
        for path in (tree_path, packaged_path):
            with open(path, encoding="utf-8") as fh:
                packs.append(json.load(fh)["prompts"])
        for kind in ("review", "review_technical", "review_structure"):
            self.assertIn(kind, packs[0])
            self.assertIn(kind, packs[1])
            self.assertEqual(packs[0][kind], packs[1][kind])

    def test_every_lens_prompt_renders_with_the_facts_the_rounds_supply(self):
        module = _fixture.load_module(self.root, "_llm_prompts")
        _tree_path, packaged_path = self.prompt_files()
        with open(packaged_path, encoding="utf-8") as fh:
            prompts = json.load(fh)["prompts"]
        book = types.SimpleNamespace(
            book_section=lambda name: {}, language=lambda: {"prompts": prompts}
        )
        facts = {
            "chapter": "第1章 示例",
            "section": "1.1 小节",
            "measured": "首句结论率 50.0%",
            "below": "无",
            "text": "正文一段。",
            "cut": "",
        }
        with mock.patch("lib._config.current", return_value=book):
            for kind in ("review_technical", "review_structure", "review"):
                with self.subTest(kind=kind):
                    rendered = module.render(kind, facts)
                    for key in facts:
                        self.assertNotIn("{" + key + "}", rendered)
                    self.assertIn("第1章 示例", rendered)
                    self.assertIn("正文一段。", rendered)


if __name__ == "__main__":
    unittest.main()
