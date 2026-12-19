#!/usr/bin/env python3
"""Tests for the drafting contract and the call ledger.

The contract exists to keep a model from adding facts, so the cases below check the
rejection, not just the shape: an invented number must be named, a number that came from
the supplied facts must pass, and a rejected draft must be recorded as rejected.
"""

import importlib
import json
import os
import unittest
from unittest import mock

from _cases import FixtureCase

TAGS = ("layer:lib", "tier:fast")


class ContractTest(FixtureCase):
    def test_the_defaults_apply_when_the_book_declares_nothing(self):
        contract = self.module("_llm_contract")
        rules = contract.contract("lead")
        self.assertEqual(rules["max_chars"], 220)
        self.assertFalse(rules["allow_unknown_digits"])

    def test_section_and_architecture_budgets_are_raised_for_deeper_prose(self):
        contract = self.module("_llm_contract")
        self.assertEqual(contract.contract("section")["max_chars"], 1200)
        self.assertEqual(contract.contract("architecture")["min_chars"], 120)
        self.assertEqual(contract.contract("architecture")["max_chars"], 1200)

    def test_longform_flows_and_tradeoffs_have_substantial_budgets(self):
        contract = self.module("_llm_contract")
        for task in ("flows", "tradeoffs"):
            rules = contract.contract(task)
            self.assertGreaterEqual(rules["min_chars"], 400)
            self.assertEqual(rules["max_chars"], 1600)
            self.assertTrue(rules["single_paragraph"])
            self.assertFalse(rules["allow_unknown_digits"])

    def test_longform_budget_can_be_overridden_by_the_book(self):
        self.append_book_toml("[llm_tasks.tasks.flows]\nmax_chars = 1200\n")
        contract = self.module("_llm_contract")
        self.assertEqual(contract.contract("flows")["max_chars"], 1200)
        self.assertEqual(contract.contract("tradeoffs")["max_chars"], 1600)

    def test_a_book_override_wins_over_the_defaults(self):
        self.append_book_toml(
            "[llm_tasks.default]\nmin_chars = 5\n\n[llm_tasks.tasks.lead]\nmax_chars = 40\n"
        )
        contract = self.module("_llm_contract")
        self.assertEqual(contract.contract("lead")["max_chars"], 40)
        self.assertEqual(contract.contract("lead")["min_chars"], 5)
        self.assertEqual(contract.contract("summary")["max_chars"], 220)

    def test_an_invalid_contract_is_reported_rather_than_ignored(self):
        self.append_book_toml("[llm_tasks.default\nbroken\n")
        contract = self.module("_llm_contract")
        # the class lives in a reloaded module, so the message is the contract
        with self.assertRaises(Exception) as caught:
            contract.contract("lead")
        self.assertIn("invalid TOML", str(caught.exception))

    def test_numbers_missing_from_the_facts_are_rejected(self):
        contract = self.module("_llm_contract")
        facts = {"pkgs": 12, "lines": 3}
        problems = contract.check("lead", "本章覆盖 12 个包、3 行实现，导读先给出整体规模。", facts)
        self.assertEqual(problems, [])
        problems = contract.check(
            "lead", "本章覆盖 12 个包、9999 行实现，导读先给出整体规模。", facts
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("9999", problems[0])

    def test_a_task_may_allow_unknown_digits_explicitly(self):
        self.append_book_toml("[llm_tasks.tasks.lead]\nallow_unknown_digits = true\n")
        contract = self.module("_llm_contract")
        self.assertEqual(contract.check("lead", "覆盖 9999 行，导读先给出整体规模。", {}), [])

    def test_length_and_paragraph_bounds_are_enforced(self):
        contract = self.module("_llm_contract")
        short = contract.check("lead", "太短", {})
        self.assertTrue(any("shorter than" in problem for problem in short))
        long_text = "字" * 300
        self.assertTrue(
            any("longer than" in problem for problem in contract.check("lead", long_text, {}))
        )
        two_paragraphs = "一段话。" * 10 + "\n\n" + "另一段。" * 10
        self.assertTrue(
            any(
                "more than one paragraph" in problem
                for problem in contract.check("lead", two_paragraphs, {})
            )
        )

    def test_a_list_draft_may_not_carry_headings_and_must_use_items(self):
        self.append_book_toml(
            "[llm_tasks.tasks.points]\nsingle_paragraph = false\nmax_chars = 600\n"
        )
        contract = self.module("_llm_contract")
        heading = contract.check("points", "## 标题\n一段要点文字，长度够称得上一条。", {})
        self.assertTrue(any("headings or fences" in problem for problem in heading), heading)
        plain = contract.check("points", "一段要点文字，长度够称得上一个条目。", {})
        self.assertTrue(any("must start its lines with" in problem for problem in plain), plain)
        listed = contract.check(
            "points", "- 第一条要点，长度够称得上一个条目。\n- 第二条要点。", {}
        )
        self.assertEqual(listed, [])

    def test_a_book_without_a_source_table_has_no_coordinates_to_strip(self):
        contract = self.module("_llm_contract")
        error = contract._config.ConfigError
        with mock.patch.object(
            contract._config, "source_suffixes", side_effect=error("no sources")
        ):
            problems = contract.check(
                "lead", "本章覆盖 12 个包、3 行实现，导读先给出整体规模。", {"pkgs": 12, "lines": 3}
            )
        self.assertEqual(problems, [])


class LedgerTest(FixtureCase):
    def test_every_attempt_is_appended_with_stable_digests(self):
        contract = self.module("_llm_contract")
        contract.record("lead", "prompt", "response", "provider", [])
        contract.record("lead", "prompt", "response", "provider", ["invented 7"])
        with open(contract.ledger_path(), encoding="utf-8") as fh:
            lines = [json.loads(line) for line in fh]
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0]["accepted"])
        self.assertEqual(lines[1]["problems"], ["invented 7"])
        self.assertEqual(lines[0]["prompt"], lines[1]["prompt"])
        self.assertEqual(lines[0]["prompt"], contract.digest("prompt"))
        self.assertEqual(len(lines[0]["config"]), 12)

    def test_a_ledger_that_cannot_be_written_warns_instead_of_raising(self):
        contract = self.module("_llm_contract")
        blocker = os.path.dirname(contract.ledger_path())
        with open(blocker, "w", encoding="utf-8") as fh:
            fh.write("not a directory")
        contract.record("lead", "p", "r", "provider", [])  # must not raise
        self.assertTrue(os.path.isfile(blocker))


class ProseContractTest(FixtureCase):
    def test_joined_reference_lists_are_checked_one_reference_at_a_time(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Engine.start、Job.run",
            "anchors": "src/Engine.java:8、src/Job.java:3",
        }
        self.assertEqual(
            contract.fact_references(facts),
            ["Engine.start", "Job.run", "src/Engine.java:8", "src/Job.java:3"],
        )
        grounded = "流程由 Engine.start 发起并沿调用路径推进，说明组件协作与边界条件。"
        self.assertEqual(contract.check("flows", grounded * 10, facts), [])
        ungrounded = "流程说明组件协作与边界条件，但不引用任何符号或坐标。"
        problems = contract.check("flows", ungrounded * 20, facts)
        self.assertTrue(any("none of the facts" in problem for problem in problems))

    def test_a_long_reply_whose_citation_is_in_the_tail_keeps_it_when_truncated(self):
        body = self.module("chapter_body")
        reply = "流程叙述说明组件协作与边界，" * 200 + " 依据 Engine.start 与 src/Engine.java:8。"
        facts = {
            "chapter": "第1章 示例",
            "symbols": "Engine.start、Job.run",
            "anchors": "src/Engine.java:8",
        }
        with mock.patch("lib._llm.complete", return_value=reply):
            text = body.prose("flows", "确定性流程回退。", enabled=True, **facts)
        self.assertNotEqual(text, "确定性流程回退。")
        self.assertIn("Engine.start", text)
        self.assertLessEqual(len(text), self.module("_llm_contract").contract("flows")["max_chars"])

    def test_longform_drafts_must_cite_a_symbol_or_coordinate(self):
        body = self.module("chapter_body")
        facts = {
            "chapter": "第1章 示例",
            "symbols": "Engine.start",
            "anchors": "src/Engine.java:8",
        }
        ungrounded = "流程叙述说明组件协作与边界，但不引用任何符号或坐标。" * 20
        with mock.patch("lib._llm.complete", return_value=ungrounded):
            text = body.prose("flows", "确定性流程回退。", enabled=True, **facts)
        self.assertEqual(text, "确定性流程回退。")
        invented = "流程叙述引用 Engine.start 与 src/Engine.java:8，并声称覆盖 9999 条路径。" * 12
        with mock.patch("lib._llm.complete", return_value=invented):
            text = body.prose("tradeoffs", "确定性权衡回退。", enabled=True, **facts)
        self.assertEqual(text, "确定性权衡回退。")
        grounded = (
            "流程叙述引用 Engine.start 与 src/Engine.java:8，说明组件如何沿调用路径协作。" * 10
        )
        with mock.patch("lib._llm.complete", return_value=grounded):
            text = body.prose("flows", "确定性流程回退。", enabled=True, **facts)
        self.assertIn("Engine.start", text)
        self.assertNotEqual(text, "确定性流程回退。")

    def test_a_draft_that_invents_a_number_falls_back_to_the_deterministic_text(self):
        body = self.module("chapter_body")
        reply = "本章覆盖 7 个包、9999 行实现，导读先给出规模。"
        with mock.patch("lib._llm.complete", return_value=reply):
            text = body.prose("lead", "确定性文本。", enabled=True, pkgs=7, lines=1200)
        self.assertEqual(text, "确定性文本。")

    def test_a_draft_within_the_contract_is_used_and_recorded(self):
        body = self.module("chapter_body")
        reply = "本章覆盖 7 个包、1200 行实现，导读先给出整体规模。"
        with mock.patch("lib._llm.complete", return_value=reply):
            text = body.prose("lead", "确定性文本。", enabled=True, pkgs=7, lines=1200)
        self.assertNotEqual(text, "确定性文本。")
        # the same module instance prose() imported, so the ledger path matches
        contract = importlib.import_module("lib._llm_contract")
        with open(contract.ledger_path(), encoding="utf-8") as fh:
            self.assertTrue(json.loads(fh.readline())["accepted"])


if __name__ == "__main__":
    unittest.main()
