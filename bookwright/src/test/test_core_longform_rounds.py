#!/usr/bin/env python3
"""Longform draft→review→repair orchestration: contracts, lenses, bounded repair, report."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from collections.abc import Sequence
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

ANCHOR = "org/example/core/Engine.java:8"
FINDING_A = {
    "section": "经典设计与风险要点",
    "quote": "组件协作沿调用路径展开",
    "reason": "结论出现前没有说明调用方向",
    "evidence": "正文只给了坐标",
}
FINDING_B = {
    "section": "经典设计与风险要点",
    "quote": "并核对公开入口与失败路径",
    "reason": "这段没有承接前文的职责判断",
    "evidence": "缺少桥接句",
}
INVENTED = {
    "section": "经典设计与风险要点",
    "quote": "这句话草稿里没有",
    "reason": "引用不到原文",
    "evidence": "无",
}


def _outline() -> dict:
    return {
        "chapters": [
            {
                "file": "ch1-test.md",
                "packages": {
                    "org.example": {
                        "lines": 240,
                        "files": 3,
                        "summary": "入口与核心引擎",
                        "depends_on": {},
                        "invariants": [
                            {
                                "kind": "assert",
                                "text": "count > 0",
                                "rel": "org/example/core/Engine.java",
                                "line": 22,
                            }
                        ],
                        "failures": [
                            {
                                "type": "panic",
                                "mode": "panic",
                                "reason": "checksum mismatch",
                                "rel": "org/example/core/Engine.java",
                                "line": 20,
                            }
                        ],
                        "paths": [
                            {
                                "entry": "Engine.start",
                                "entry_rel": "org/example/core/Engine.java",
                                "entry_line": 8,
                                "sink": "Job.run",
                                "sink_rel": "org/example/core/Job.java",
                                "sink_line": 4,
                                "hops": 1,
                                "broken_at": "",
                            }
                        ],
                        "key_classes": [
                            {
                                "name": "Engine",
                                "kind": "type",
                                "public": True,
                                "lines": 90,
                                "summary": "核心引擎",
                                "public_methods": 4,
                                "rel": "org/example/core/Engine.java",
                                "api": ["start"],
                                "api_lines": {"start": 8},
                            },
                            {
                                "name": "Job",
                                "kind": "type",
                                "public": True,
                                "lines": 40,
                                "summary": "作业调度",
                                "public_methods": 1,
                                "rel": "org/example/core/Job.java",
                                "api": ["run"],
                                "api_lines": {"run": 4},
                            },
                        ],
                    }
                },
                "missing_packages": [],
                "source_lines": 240,
                "invariant_words": ["assert"],
            },
            {
                "file": "ch2-test.md",
                "packages": {
                    "org.example.core": {
                        "lines": 120,
                        "files": 2,
                        "summary": "核心模块",
                        "depends_on": {"org.example": 1},
                        "failures": [],
                        "invariants": [],
                        "paths": [],
                        "key_classes": [
                            {
                                "name": "Facade",
                                "kind": "type",
                                "public": True,
                                "lines": 60,
                                "summary": "门面",
                                "public_methods": 2,
                                "rel": "org/example/core/Facade.java",
                                "api": ["call"],
                                "api_lines": {"call": 4},
                            }
                        ],
                    }
                },
                "missing_packages": [],
                "source_lines": 120,
                "invariant_words": [],
            },
        ]
    }


def _draft(anchor: str = ANCHOR, length: int = 400) -> str:
    labels = "甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥"
    sentences: list[str] = []
    while sum(len(item) for item in sentences) < length:
        label = labels[len(sentences) % len(labels)]
        sentences.append(
            f"第{label}段写下组件协作沿调用路径展开，说明职责边界与约束条件，并核对公开入口与失败路径。"
        )
    body = "".join(sentences)[:length].rstrip("，。；")
    return f"{body}。依据 {anchor}。"


def _reply(findings: list[dict]) -> str:
    return json.dumps(findings, ensure_ascii=False)


class LongformRoundsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "longform_rounds")
        self._write_outline(_outline())
        self.report = os.path.join(self.root, "data", "state", "longform-report.json")
        self.ch1 = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        self.ch2 = os.path.join(self.root, "data", "manuscript", "ch2-test.md")

    def _write_outline(self, data: dict) -> None:
        state = os.path.join(self.root, "data", "state")
        os.makedirs(state, exist_ok=True)
        with open(os.path.join(state, "outline.json"), "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)

    def run_rounds(self, *args: str, replies: Sequence[object]) -> tuple[int, str, str, list[dict]]:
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

    def test_an_unknown_coordinate_is_rejected_even_with_known_symbols(self):
        task = {"anchors": ["tx.go:585"]}
        problems = self.mod._citation_problems(
            "经 Tx.forEachPage（tx.go:488）到 Tx.page（tx.go:585）。", task
        )
        self.assertTrue(any("tx.go:488" in p for p in problems), problems)

    def test_a_citation_present_in_the_task_facts_is_accepted(self):
        task = {
            "anchors": ["tx.go:585"],
            "facts": {"failure_recovery": "tx.rollback（tx.go:164）"},
        }
        self.assertEqual(self.mod._citation_problems("经 tx.rollback（tx.go:164）清理。", task), [])
        self.assertTrue(
            any(
                "tx.go:999" in problem
                for problem in self.mod._citation_problems("经 tx.go:999 清理。", task)
            )
        )

    def test_a_fabricated_citation_is_rejected_and_falls_back_without_review(self):
        before = _fixture.digest(self.ch1)
        code, out, _err, calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--section",
            "flows",
            "--rounds",
            "1",
            "--json",
            replies=[
                _draft("org/example/core/Engine.java:999"),
                _draft("org/example/core/Engine.java:999"),
            ],
        )
        self.assertEqual(code, 0, out[-400:])
        self.assertEqual(len(calls), 2)
        report = self.read_report()
        self.assertEqual(json.loads(out), report)
        self.assertEqual(report["counts"]["calls"], len(calls))
        self.assertEqual(report["counts"]["calls"], len(self.ledger()))
        self.assertEqual(report["counts"]["draft_calls"], 1)
        self.assertEqual(report["counts"]["repair_calls"], 1)
        self.assertEqual(report["counts"]["review_calls"], 0)
        self.assertEqual(report["counts"]["rejected_drafts"], 2)
        self.assertEqual(report["counts"]["errors"], 0)
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["errors"], [])
        task = report["tasks"][0]
        self.assertEqual(task["status"], "rejected")
        self.assertEqual(task["source"], "deterministic")
        self.assertTrue(any("citations absent from the evidence" in p for p in task["problems"]))
        self.assertNotIn("Engine.java:999", task["draft"])
        self.assertFalse(self.ledger()[-1]["accepted"])
        self.assertEqual(_fixture.digest(self.ch1), before)
        self.assertTrue(report["read_only"])

    def test_invented_number_draft_is_repaired_once_before_acceptance(self):
        invented = _draft().replace("依据", "共经历 9999 个阶段，依据", 1)
        code, out, err, calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--section",
            "flows",
            "--rounds",
            "1",
            "--json",
            replies=[invented, _draft(), _reply([]), _reply([]), _reply([])],
        )
        self.assertEqual(code, 0, err or out[-300:])
        self.assertEqual(len(calls), 5)
        self.assertIn("只使用给定事实中已经出现的数字", calls[1]["prompt"])
        report = self.read_report()
        self.assertEqual(report["counts"]["calls"], 5)
        self.assertEqual(report["counts"]["draft_calls"], 1)
        self.assertEqual(report["counts"]["repair_calls"], 1)
        self.assertEqual(report["counts"]["review_calls"], 3)
        self.assertEqual(report["counts"]["accepted_drafts"], 1)
        self.assertEqual(report["counts"]["rejected_drafts"], 1)
        self.assertEqual(report["tasks"][0]["status"], "accepted")
        linked = [row for row in self.ledger() if row.get("repair_of")]
        self.assertEqual(len(linked), 1)
        self.assertTrue(linked[0]["accepted"])
        self.assertEqual(linked[0]["repair_of"], self.mod._llm_contract.digest(calls[0]["prompt"]))

    def test_contract_repair_records_the_original_prompt_digest(self):
        dangling = _draft().rstrip("。") + "，"
        code, out, err, calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--section",
            "flows",
            "--rounds",
            "1",
            "--json",
            replies=[dangling, _draft(), _reply([]), _reply([]), _reply([])],
        )
        self.assertEqual(code, 0, err or out[-300:])
        self.assertEqual(len(calls), 5)
        report = self.read_report()
        self.assertEqual(report["counts"]["calls"], 5)
        self.assertEqual(report["counts"]["draft_calls"], 1)
        self.assertEqual(report["counts"]["repair_calls"], 1)
        self.assertEqual(report["counts"]["review_calls"], 3)
        self.assertEqual(report["counts"]["accepted_drafts"], 1)
        self.assertEqual(report["counts"]["rejected_drafts"], 1)
        self.assertEqual(report["tasks"][0]["status"], "accepted")
        linked = [row for row in self.ledger() if row.get("repair_of")]
        self.assertEqual(len(linked), 1)
        self.assertTrue(linked[0]["accepted"])
        self.assertEqual(linked[0]["repair_of"], self.mod._llm_contract.digest(calls[0]["prompt"]))

    def test_review_lenses_aggregate_dedupe_and_repair_retry_is_bounded(self):
        before = _fixture.digest(self.ch1)
        before2 = _fixture.digest(self.ch2)
        repaired = _draft(length=420) + " 修复后补充承接句。"
        args = (
            "--chapter",
            "ch1-test.md",
            "--section",
            "flows",
            "--rounds",
            "2",
            "--json",
        )
        replies = [
            _draft(),
            _reply([FINDING_A, INVENTED]),
            _reply([FINDING_A, FINDING_B]),
            _reply([]),
            repaired,
            _reply([]),
            _reply([]),
            _reply([]),
        ]
        code, out, err, calls = self.run_rounds(*args, replies=list(replies))
        self.assertEqual(code, 0, err or out[-400:])
        self.assertEqual(len(calls), 8)
        self.assertEqual(
            [call["scenario"] for call in calls],
            ["chapter-draft", "review", "review", "review", "chapter-draft"]
            + ["review", "review", "review"],
        )
        report = self.read_report()
        self.assertEqual(json.loads(out), report)
        self.assertEqual(
            report["counts"],
            {
                "tasks": 1,
                "calls": 8,
                "draft_calls": 1,
                "repair_calls": 1,
                "review_calls": 6,
                "accepted_drafts": 2,
                "rejected_drafts": 0,
                "findings": 2,
                "dropped": 1,
                "duplicates": 1,
                "errors": 0,
            },
        )
        by_quote = {row["quote"]: row for row in report["findings"]}
        self.assertEqual(by_quote[FINDING_A["quote"]]["lenses"], ["technical", "structure"])
        self.assertEqual(by_quote[FINDING_A["quote"]]["rounds"], [1])
        self.assertEqual(by_quote[FINDING_B["quote"]]["lenses"], ["structure"])
        self.assertNotIn(INVENTED["quote"], by_quote)
        task = report["tasks"][0]
        self.assertEqual(task["status"], "repaired")
        self.assertEqual(task["source"], "repair")
        self.assertIn("修复后补充承接句", task["draft"])
        repair_prompt = calls[4]["prompt"]
        self.assertIn(FINDING_A["reason"], repair_prompt)
        self.assertIn(FINDING_B["reason"], repair_prompt)
        self.assertEqual(report["lens_prompts"]["technical"], "review_technical")
        self.assertEqual(_fixture.digest(self.ch1), before)
        self.assertEqual(_fixture.digest(self.ch2), before2)
        first = open(self.report, "rb").read()
        code, _out, _err, _calls = self.run_rounds(*args, replies=list(replies))
        self.assertEqual(code, 0)
        self.assertEqual(open(self.report, "rb").read(), first)

    def test_repair_is_bounded_by_rounds_and_rejected_repair_keeps_previous_draft(self):
        replies = [
            _draft(),
            _reply([FINDING_A]),
            _reply([]),
            _reply([]),
            _draft("org/example/core/Engine.java:777"),
        ]
        code, out, _err, calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--section",
            "flows",
            "--rounds",
            "2",
            "--json",
            replies=replies,
        )
        self.assertEqual(code, 0, out[-400:])
        self.assertEqual(len(calls), 5)
        report = self.read_report()
        self.assertEqual(report["counts"]["repair_calls"], 1)
        self.assertEqual(report["counts"]["rejected_drafts"], 1)
        self.assertEqual(report["counts"]["errors"], 0)
        task = report["tasks"][0]
        self.assertEqual(task["status"], "accepted")
        self.assertEqual(task["draft"], _draft())
        self.assertEqual(task["history"][-1]["stage"], "repair")
        self.assertTrue(any("citations absent" in p for p in task["history"][-1]["problems"]))

    def test_section_task_uses_the_walkthrough_prompt_and_contract(self):
        draft = _draft(length=90)
        code, out, err, calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--section",
            "源码精读 · Engine",
            "--rounds",
            "1",
            "--json",
            replies=[draft, _reply([]), _reply([]), _reply([])],
        )
        self.assertEqual(code, 0, err or out[-300:])
        self.assertEqual(len(calls), 4)
        self.assertIn("Engine", calls[0]["prompt"])
        report = self.read_report()
        self.assertEqual(report["targets"][0]["kind"], "section")
        self.assertEqual(report["tasks"][0]["prompt_kind"], "section")
        self.assertEqual(report["counts"]["accepted_drafts"], 1)

    def test_a_long_draft_with_its_citation_in_the_tail_is_still_accepted(self):
        replies = [_draft(length=2000), _reply([]), _reply([]), _reply([])]
        code, out, err, _calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--section",
            "flows",
            "--rounds",
            "1",
            "--json",
            replies=replies,
        )
        self.assertEqual(code, 0, err or out[-300:])
        report = self.read_report()
        self.assertEqual(report["counts"]["accepted_drafts"], 1)
        self.assertEqual(report["counts"]["errors"], 0)
        self.assertIn(ANCHOR, report["tasks"][0]["draft"])

    def test_dry_run_plans_without_calling_the_model_or_writing(self):
        before = _fixture.digest(self.ch1)
        out = io.StringIO()
        with (
            mock.patch.object(
                self.mod._llm, "complete", side_effect=AssertionError("must not call")
            ),
            redirect_stdout(out),
        ):
            code = self.mod.main(
                ["--chapter", "ch1-test.md", "--rounds", "2", "--dry-run", "--json"]
            )
        self.assertEqual(code, 0)
        plan = json.loads(out.getvalue())
        self.assertTrue(plan["dry_run"])
        self.assertEqual(plan["rounds"], 2)
        self.assertEqual(
            plan["sections"],
            ["flows", "section", "section"],
        )
        self.assertEqual(len(plan["targets"]), 3)
        self.assertEqual(plan["targets"][0]["file"], "ch1-test.md")
        self.assertFalse(os.path.exists(self.report))
        self.assertEqual(_fixture.digest(self.ch1), before)

    def test_provider_failure_is_a_clean_exit_without_a_report(self):
        before = _fixture.digest(self.ch1)
        code, out, err, calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--section",
            "flows",
            replies=[self.mod._llm.LLMError("provider down")],
        )
        self.assertEqual(code, 1)
        self.assertEqual(len(calls), 1)
        self.assertIn("模型调用失败", err)
        self.assertFalse(os.path.exists(self.report))
        code, out, _err, _calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--section",
            "flows",
            "--json",
            replies=[self.mod._llm.LLMError("down")],
        )
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertIsNone(payload["drafts"])
        self.assertIsNone(payload["findings"])
        self.assertIn("模型调用失败", payload["reason"])
        last = self.ledger()[-1]
        self.assertFalse(last["accepted"])
        self.assertIn("model call failed", " ".join(last["problems"]))
        self.assertEqual(_fixture.digest(self.ch1), before)

    def _write_marked_chapter(self, suffix: str = "") -> None:
        text = (
            "# 第1章 示例总览\n\n"
            "人工撰写的导入段落。\n\n"
            "## 1.5 关键流程与协作机制\n\n"
            "<!-- longform:flows -->\n"
            "旧草稿正文，等待审稿后的新文本替换。\n"
            "<!-- /longform:flows -->\n\n"
            "**核心类型与证据坐标**\n\n"
            "- `Engine`。\n"
            f"{suffix}"
        )
        with open(self.ch1, "w", encoding="utf-8") as fh:
            fh.write(text)

    def test_apply_is_off_by_default_and_reports_read_only(self):
        self._write_marked_chapter()
        before = _fixture.digest(self.ch1)
        code, _out, _err, _calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--section",
            "flows",
            "--rounds",
            "1",
            "--json",
            replies=[_draft(), _reply([]), _reply([]), _reply([])],
        )
        self.assertEqual(code, 0)
        report = self.read_report()
        self.assertTrue(report["read_only"])
        self.assertFalse(report["apply"]["requested"])
        self.assertEqual(report["apply"]["applied"], [])
        self.assertEqual(_fixture.digest(self.ch1), before)

    def test_apply_writes_accepted_draft_into_marked_section_with_backup(self):
        self._write_marked_chapter()
        with mock.patch.object(self.mod, "_post_edit_gates", return_value=[]):
            code, out, err, _calls = self.run_rounds(
                "--chapter",
                "ch1-test.md",
                "--section",
                "flows",
                "--rounds",
                "1",
                "--apply",
                "--json",
                replies=[_draft(), _reply([]), _reply([]), _reply([])],
            )
        self.assertEqual(code, 0, err or out[-300:])
        report = self.read_report()
        self.assertFalse(report["read_only"])
        self.assertEqual(report["apply"]["status"], "applied")
        self.assertEqual(len(report["apply"]["applied"]), 1)
        applied = report["apply"]["applied"][0]
        self.assertEqual(applied["file"], "ch1-test.md")
        self.assertEqual(applied["section"], "关键流程与协作机制")
        self.assertEqual(applied["method"], "marker")
        backup = os.path.join(self.root, report["apply"]["backups"][0])
        self.assertTrue(os.path.isfile(backup))
        text = open(self.ch1, encoding="utf-8").read()
        self.assertIn("人工撰写的导入段落", text)
        self.assertIn("<!-- longform:flows -->", text)
        self.assertIn("<!-- /longform:flows -->", text)
        self.assertIn("Engine.java:8", text)
        self.assertNotIn("旧草稿正文", text)
        self.assertIn("旧草稿正文", open(backup, encoding="utf-8").read())

    def test_apply_rejects_an_invalid_citation_and_leaves_manuscript_untouched(self):
        self._write_marked_chapter()
        before = _fixture.digest(self.ch1)
        with mock.patch.object(self.mod, "_post_edit_gates", return_value=[]):
            code, _out, _err, _calls = self.run_rounds(
                "--chapter",
                "ch1-test.md",
                "--section",
                "flows",
                "--rounds",
                "1",
                "--apply",
                "--json",
                replies=[
                    _draft("org/example/core/Engine.java:999"),
                    _draft("org/example/core/Engine.java:999"),
                ],
            )
        self.assertEqual(code, 0)
        report = self.read_report()
        self.assertEqual(report["apply"]["applied"], [])
        self.assertEqual(report["apply"]["backups"], [])
        self.assertEqual(_fixture.digest(self.ch1), before)
        self.assertEqual(report["counts"]["rejected_drafts"], 2)

    def test_apply_rolls_back_and_records_gate_failure(self):
        self._write_marked_chapter()
        before = _fixture.digest(self.ch1)
        with mock.patch.object(self.mod, "_post_edit_gates", return_value=["source_refs: invalid"]):
            code, out, _err, _calls = self.run_rounds(
                "--chapter",
                "ch1-test.md",
                "--section",
                "flows",
                "--rounds",
                "1",
                "--apply",
                "--json",
                replies=[_draft(), _reply([]), _reply([]), _reply([])],
            )
        self.assertEqual(code, 1, out[-300:])
        report = self.read_report()
        self.assertEqual(report["apply"]["status"], "rolled_back")
        self.assertEqual(report["apply"]["applied"], [])
        self.assertEqual(_fixture.digest(self.ch1), before)
        self.assertTrue(os.path.isfile(os.path.join(self.root, report["apply"]["backups"][0])))
        self.assertIn("post-edit gates failed", report["errors"][-1]["reason"])

    def test_an_unusable_review_reply_is_recorded_and_other_lenses_still_run(self):
        code, out, _err, calls = self.run_rounds(
            "--chapter",
            "ch1-test.md",
            "--section",
            "flows",
            "--rounds",
            "1",
            "--json",
            replies=[_draft(), "我说不准。", "我仍说不准。", _reply([]), _reply([])],
        )
        self.assertEqual(code, 1, out[-300:])
        self.assertEqual(len(calls), 5)
        self.assertIn("JSON", calls[2]["prompt"])
        report = self.read_report()
        self.assertEqual(report["counts"]["errors"], 1)
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["errors"][0]["lens"], "technical")
        self.assertIn("finding objects", report["errors"][0]["reason"])

    def bounded_complete(self, calls: list[dict]):
        def complete(prompt: str, scenario: str = "chapter-draft", **kwargs) -> str:
            calls.append({"prompt": prompt, "scenario": scenario})
            if scenario == "chapter-draft":
                found = self.mod.CITATION_RE.findall(prompt)
                return _draft(found[0] if found else ANCHOR, length=500)
            return _reply([])

        return complete

    def test_bounded_review_caps_chapters_and_tasks_and_writes_report(self):
        before1 = _fixture.digest(self.ch1)
        before2 = _fixture.digest(self.ch2)
        calls: list[dict] = []
        with mock.patch.object(self.mod._llm, "complete", side_effect=self.bounded_complete(calls)):
            report, path = self.mod.bounded_review(None, 1)
        self.assertEqual(report["chapters"], ["ch1-test.md", "ch2-test.md"])
        # Two chapters: one flows task each plus the section walkthroughs (3 + 2 = 5).
        self.assertEqual(report["counts"]["tasks"], 5)
        self.assertEqual(report["counts"]["calls"], 5 * 4)
        self.assertEqual(len(report["targets"]), 5)
        # Task kinds are the one model-written section (flows) plus the section
        # walkthroughs; architecture and trade-offs are deterministic and not targeted.
        self.assertNotIn("architecture", [t["kind"] for t in report["targets"]])
        self.assertNotIn("tradeoffs", [t["kind"] for t in report["targets"]])
        self.assertEqual(sorted({t["kind"] for t in report["targets"]}), ["flows", "section"])
        self.assertEqual(path, self.report)
        self.assertTrue(os.path.isfile(path))
        self.assertEqual(_fixture.digest(self.ch1), before1)
        self.assertEqual(_fixture.digest(self.ch2), before2)

    def test_bounded_review_honours_smaller_chapter_and_task_limits(self):
        calls: list[dict] = []
        with (
            mock.patch.object(self.mod, "POST_CHAPTER_LIMIT", 1),
            mock.patch.object(self.mod, "POST_TASK_LIMIT", 2),
            mock.patch.object(self.mod, "POST_TASKS_PER_CHAPTER", 1),
            mock.patch.object(self.mod._llm, "complete", side_effect=self.bounded_complete(calls)),
        ):
            report, path = self.mod.bounded_review(None, 1)
        self.assertEqual(report["chapters"], ["ch1-test.md"])
        self.assertEqual(report["counts"]["tasks"], 1)
        self.assertEqual(report["counts"]["calls"], 4)
        self.assertTrue(os.path.isfile(path))

    def test_default_cli_is_bounded_like_the_authorized_action(self):
        calls: list[dict] = []
        out = io.StringIO()
        with (
            mock.patch.object(self.mod, "POST_CHAPTER_LIMIT", 1),
            mock.patch.object(self.mod, "POST_TASK_LIMIT", 2),
            mock.patch.object(self.mod, "POST_TASKS_PER_CHAPTER", 1),
            mock.patch.object(self.mod._llm, "complete", side_effect=AssertionError("dry run")),
            redirect_stdout(out),
        ):
            code = self.mod.main(["--dry-run", "--rounds", "1", "--json"])
        self.assertEqual(code, 0)
        plan = json.loads(out.getvalue())
        self.assertEqual(plan["chapters"], ["ch1-test.md"])
        self.assertEqual(len(plan["targets"]), 1)
        self.assertEqual(plan["max_calls"], 5)
        with (
            mock.patch.object(self.mod, "POST_CHAPTER_LIMIT", 1),
            mock.patch.object(self.mod, "POST_TASK_LIMIT", 2),
            mock.patch.object(self.mod, "POST_TASKS_PER_CHAPTER", 1),
            mock.patch.object(self.mod._llm, "complete", side_effect=self.bounded_complete(calls)),
            redirect_stdout(io.StringIO()),
        ):
            code = self.mod.main(["--rounds", "1", "--json"])
        self.assertEqual(code, 0)
        report = self.read_report()
        self.assertEqual(report["chapters"], ["ch1-test.md"])
        self.assertEqual(report["counts"]["tasks"], 1)
        self.assertEqual(report["counts"]["calls"], len(calls))

    def test_usage_errors_and_missing_evidence_are_exit_two(self):
        cases = (
            ("--chapter", "ch1-test.md", "--section", "nope"),
            ("--chapter", "ch1-test.md", "--rounds", "4"),
            ("--chapter", "ch99-missing.md"),
            ("--chapter", "../config/base.json"),
        )
        for args in cases:
            with self.subTest(args=args):
                code, out = _fixture.run_inproc(self.root, "core/longform_rounds.py", *args)
                self.assertEqual(code, 2, out)
                self.assertNotIn("Traceback", out)
        os.remove(os.path.join(self.root, "data", "state", "outline.json"))
        code, out = _fixture.run_inproc(
            self.root, "core/longform_rounds.py", "--chapter", "ch1-test.md", "--dry-run"
        )
        self.assertEqual(code, 2, out)
        self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()
