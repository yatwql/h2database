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

    def test_internal_jargon_and_missing_tradeoff_reasoning_are_rejected(self):
        contract = self.module("_llm_contract")
        facts = {"chapter": "第1章", "symbols": "Engine", "anchors": "engine.go:1"}
        text = (
            "`Engine`（`engine.go:1`）的主干调用说明表按 20 行封顶，"
            "完整索引按覆盖矩阵核对，并与候选单元表同源；本章围绕 `Engine` 展开。"
        )
        problems = contract.check("architecture", text, facts)
        self.assertTrue(any("internal generator jargon" in item for item in problems), problems)
        tradeoff_text = (
            "`Engine`（`engine.go:1`）共有 1 个核心单元，覆盖 1 条路径、1 条依赖，"
            "记录 1 条不变量与 1 条失败入口，调用关联为 1 条，本章据此归纳设计证据。"
        )
        tradeoff = contract.check("tradeoffs", tradeoff_text, facts)
        self.assertTrue(
            any("missing design-tradeoff narrative" in item for item in tradeoff), tradeoff
        )

    def test_section_and_architecture_budgets_are_raised_for_deeper_prose(self):
        contract = self.module("_llm_contract")
        self.assertEqual(contract.contract("section")["max_chars"], 1200)
        self.assertEqual(contract.contract("architecture")["min_chars"], 120)
        self.assertEqual(contract.contract("architecture")["max_chars"], 4000)

    def test_longform_flows_and_tradeoffs_have_substantial_budgets(self):
        contract = self.module("_llm_contract")
        for task in ("flows", "tradeoffs"):
            rules = contract.contract(task)
            self.assertGreaterEqual(rules["min_chars"], 400)
            self.assertEqual(rules["max_chars"], 4000)
            self.assertTrue(rules["single_paragraph"])
            self.assertFalse(rules["allow_unknown_digits"])

    def test_longform_budget_can_be_overridden_by_the_book(self):
        self.append_book_toml("[llm_tasks.tasks.flows]\nmax_chars = 1200\n")
        contract = self.module("_llm_contract")
        self.assertEqual(contract.contract("flows")["max_chars"], 1200)
        self.assertEqual(contract.contract("tradeoffs")["max_chars"], 4000)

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
        contract.record("review_technical", "review prompt", "[]", "provider", [])
        with open(contract.ledger_path(), encoding="utf-8") as fh:
            lines = [json.loads(line) for line in fh]
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0]["kind"], "draft")
        self.assertEqual(lines[2]["kind"], "review")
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

    def test_run_ledger_rejections_are_counted_per_attempt_not_masked_by_task(self):
        contract = self.module("_llm_contract")
        runscope = contract._runscope
        ledger = os.path.join(self.root, "data", "tmp", "attempt-ledger.jsonl")
        with runscope.environment(ledger=ledger):
            contract.record("section", "prompt one", "draft one", "provider", ["bad"])
            contract.record("section", "prompt two", "draft two", "provider", ["bad"])
            contract.record("section", "prompt three", "draft three", "provider", [])
            rows = runscope.read_ledger(ledger)
            summary = runscope.summarize(rows)
        self.assertEqual(summary["rejected_drafts"], 2)
        self.assertEqual(summary["rejected_attempts"], 2)
        self.assertEqual(rows[0]["prompt"], contract.digest("prompt one"))
        self.assertEqual(rows[1]["prompt"], contract.digest("prompt two"))

    def test_matching_accepted_repair_resolves_its_rejected_attempt(self):
        contract = self.module("_llm_contract")
        runscope = contract._runscope
        original = "section prompt"
        ledger = os.path.join(self.root, "data", "tmp", "repair-close-ledger.jsonl")
        with runscope.environment(ledger=ledger):
            contract.record("section", original, "draft", "provider", ["bad"])
            contract.record(
                "section",
                "repair prompt",
                "fixed",
                "provider",
                [],
                repair_of=contract.digest(original),
            )
            rows = runscope.read_ledger(ledger)
            summary = runscope.summarize(rows)
        self.assertEqual(summary["rejected_attempts"], 1)
        self.assertEqual(summary["rejected_drafts"], 0)
        self.assertEqual(rows[1]["repair_of"], contract.digest(original))

    def test_dangling_clause_problem_is_repairable_and_repair_draft_links_its_prompt(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Engine.Start",
            "anchors": "src/Engine.java:8",
            "excerpts": "func start() {}",
        }
        dangling = (
            "Engine.Start 打开入口并检查参数，坐标 src/Engine.java:8，说明组件职责与边界条件，"
        )
        self.assertEqual(contract._fragment_problems(dangling), ["ends on a dangling clause"])
        self.assertTrue(contract.repair_needed(["ends on a dangling clause"]))
        self.assertFalse(contract.repair_needed(["contains a dangling clause"]))
        fixed = (
            "Engine.Start 打开入口并检查参数，坐标 src/Engine.java:8，"
            "说明组件职责与边界条件，并沿调用链继续推进。"
        )
        seen: list[str] = []

        def complete(prompt: str) -> str:
            seen.append(prompt)
            return fixed

        ledger = os.path.join(self.root, "data", "tmp", "repair-draft-ledger.jsonl")
        with contract._runscope.environment(ledger=ledger):
            repaired = contract.repair_draft(complete, "section", "原始提示词", dangling, facts)
            rows = contract._runscope.read_ledger(ledger)
        self.assertEqual(repaired, contract.clean_reply(fixed, "section", facts))
        self.assertEqual(len(seen), 1)
        self.assertIn(dangling, seen[0])
        self.assertTrue(rows[-1]["accepted"])
        self.assertEqual(rows[-1]["repair_of"], contract.digest("原始提示词"))
        with open(contract.ledger_path(), encoding="utf-8") as fh:
            book_rows = [json.loads(line) for line in fh if line.strip()]
        linked = next(row for row in book_rows if row.get("repair_of"))
        self.assertEqual(linked["repair_of"], contract.digest("原始提示词"))

    def test_real_rejections_are_repaired_once_with_prompt_guidance(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Engine.Start",
            "anchors": "src/Engine.java:8",
            "excerpts": "func (e *Engine) Start() { e.verify() }",
            "required_facts": "Engine.Start、Engine.verify",
            "counts": "paths=2；mechanisms=1；units=3；packages=2",
        }
        bad = (
            "Engine.Start 在 src/Engine.java:8 打开入口，随后进入 12 个阶段并继续处理请求与状态。"
            " 这段草稿没有写出必含的校验入口。"
        )
        problems = contract.check("section", bad, facts)
        self.assertTrue(any("numbers absent from the facts" in p for p in problems), problems)
        self.assertTrue(any("missing required mechanism facts" in p for p in problems), problems)
        self.assertTrue(contract.repair_needed(problems))
        fixed = (
            "Engine.Start 在 src/Engine.java:8 打开入口，随后调用 Engine.verify 校验状态，"
            "并在失败分支返回错误前完成收尾。"
        )
        seen: list[str] = []

        def complete(prompt: str) -> str:
            seen.append(prompt)
            return fixed

        ledger = os.path.join(self.root, "data", "tmp", "repair-real-ledger.jsonl")
        with contract._runscope.environment(ledger=ledger):
            repaired = contract.repair_draft(complete, "section", "原始提示词", bad, facts)
            rows = contract._runscope.read_ledger(ledger)
        self.assertEqual(len(seen), 1)
        self.assertIn("只使用给定事实中已经出现的数字", seen[0])
        self.assertIn("Engine.Start、Engine.verify", seen[0])
        self.assertEqual(repaired, contract.clean_reply(fixed, "section", facts))
        self.assertTrue(rows[-1]["accepted"])
        self.assertEqual(rows[-1]["repair_of"], contract.digest("原始提示词"))

    def test_universal_cleanup_rejection_guides_concrete_rewrite(self):
        contract = self.module("_llm_contract")
        problems = ["unproven failure-branch cleanup claim: 所有失败路径的统一清理"]
        self.assertTrue(contract.repair_needed(problems))
        prompt = contract.repair_prompt("原始提示词", "草稿正文", problems, {})
        self.assertIn("所有失败路径的统一清理", prompt)
        self.assertIn("具体的一步", prompt)


class ProseContractTest(FixtureCase):
    def test_a_citation_wall_keeps_only_the_budgeted_coordinates(self):
        contract = self.module("_llm_contract")
        text = "步骤：" + " ".join(f"调用（tx.go:{index}）。" for index in range(60))
        trimmed = contract.trim_citation_wall(text)
        self.assertLessEqual(
            len(contract.CITATION_SPAN_RE.findall(trimmed)), max(6, len(text) // 120)
        )
        self.assertIn("tx.go:0", trimmed)
        self.assertNotIn("tx.go:50", trimmed)
        self.assertIn("调用。", trimmed)

    def test_a_range_or_inline_coordinate_is_not_mangled_by_the_wall_trim(self):
        contract = self.module("_llm_contract")
        text = (
            "范围见（tx.go:287–290），其中 tx.go:37 说明默认不设标志，"
            + " ".join(f"（tx.go:{index}）" for index in range(40))
            + "。"
        )
        trimmed = contract.trim_citation_wall(text)
        self.assertIn("（tx.go:287–290）", trimmed)
        self.assertIn("tx.go:37 说明默认不设标志", trimmed)

    def test_excerpt_meta_discourse_in_reader_prose_is_rejected(self):
        contract = self.module("_llm_contract")
        self.assertIn(
            "meta discourse about the excerpt in reader prose",
            contract._fragment_problems("因此其状态变化与调用顺序无法从现有摘录中进一步展开。"),
        )

    def test_a_sentence_with_one_missing_closing_bracket_is_repaired(self):
        contract = self.module("_llm_contract")
        text = (
            "落盘：tx.db.freelist.free(tx.meta.txid, tx.allocate((size / pageSize) + 1) 申请新页。"
        )
        repaired = contract.repair_call_brackets(text)
        self.assertTrue(contract.balanced_text(repaired))
        self.assertTrue(repaired.endswith("申请新页)。"))
        self.assertEqual(contract.repair_call_brackets("正常句子。"), "正常句子。")

    def test_a_call_argument_torn_by_a_space_is_a_broken_boundary(self):
        contract = self.module("_llm_contract")
        self.assertIn(
            "contains a broken token/space boundary",
            contract._fragment_problems("调用 freelist.free(tx.meta.txid. tx.db.page(x))。"),
        )

    def test_the_transaction_word_交易_is_corrected_in_place(self):
        contract = self.module("_llm_contract")
        text = "它们构成交易的基础支撑。"
        # The reply is normalised before the check: the draft the contract sees is the
        # corrected one, and a sentence that still carries 交易 is reported.
        self.assertIn("事务", contract.clean_reply(text, "summary", {}))
        corrected = contract.clean_reply(text, "flows", {})
        self.assertIn("事务", corrected)
        self.assertNotIn("交易", corrected)
        self.assertNotIn(
            "uses 交易 for a transaction; this book writes 事务",
            contract._fragment_problems(corrected),
        )
        self.assertIn(
            "uses 交易 for a transaction; this book writes 事务",
            contract._fragment_problems(text),
        )

    def test_a_dotted_token_split_by_a_space_is_a_broken_boundary(self):
        contract = self.module("_llm_contract")
        self.assertIn(
            "contains a broken token/space boundary",
            contract._fragment_problems("失败时返回 nil. err 后继续。"),
        )

    def test_an_unproven_design_guarantee_claim_is_flagged(self):
        contract = self.module("_llm_contract")
        text = "这一初始化顺序保证了只读事务共享元页快照。"
        self.assertTrue(
            any("unproven design guarantee" in p for p in contract._claim_problems(text, {}))
        )
        backed = "tx.init（tx.go:44）复制元页，随后递增 txid（tx.go:60）。"
        self.assertFalse(
            any("unproven design guarantee" in p for p in contract._claim_problems(backed, {}))
        )

    def test_a_stray_closing_bracket_in_one_sentence_is_rejected(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Tx.Commit",
            "anchors": "tx.go:144",
            "excerpts": "func (tx *Tx) Commit() error { return nil }",
        }
        bad = "Tx.Commit 在 tx.go:144 调用 tx.db.page(tx.meta.freelist)) 释放旧页；随后完成收尾。"
        self.assertIn(
            "unbalanced brackets or code spans (truncated fragment)",
            contract.check("tradeoffs", bad, facts),
        )

    def test_a_negated_universal_cleanup_sentence_is_not_flagged(self):
        contract = self.module("_llm_contract")
        text = "各分支各自对应具体步骤的出错处理，不构成对所有失败路径的统一清理断言。"
        self.assertFalse(
            any("failure-branch cleanup" in p for p in contract._claim_problems(text, {}))
        )
        claim = "所有失败路径的统一清理由单一函数承担。"
        self.assertTrue(
            any("failure-branch cleanup" in p for p in contract._claim_problems(claim, {}))
        )

    def test_a_draft_ending_on_an_operator_is_a_repairable_fragment(self):
        contract = self.module("_llm_contract")
        self.assertIn("ends on a dangling operator", contract._fragment_problems("先以 !"))
        self.assertTrue(contract.repair_needed(["ends on a dangling operator"]))

    def test_an_operator_bang_is_not_a_sentence_boundary_when_truncating(self):
        contract = self.module("_llm_contract")
        text = "(p.flags & branchPageFlag) != 0 时递归调用并继续读完以下步骤与边界。"
        limit = text.index("=") + 1
        self.assertEqual(contract._complete_prefix(text, limit, single_paragraph=True), "")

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

    def test_rejected_response_is_saved_for_offline_replay(self):
        contract = self.module("_llm_contract")
        contract.record("lead", "prompt", "是残句。", "provider", ["subjectless sentence fragment"])
        with open(contract.ledger_path(), encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        rejected = next(row for row in rows if row.get("response_path"))
        self.assertFalse(rejected["accepted"])
        saved = os.path.join(os.path.dirname(contract.ledger_path()), rejected["response_path"])
        with open(saved, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "是残句。")

    def test_offline_replay_fixture_covers_paid_failures(self):
        replay = self.module("_llm_replay")
        first = replay.verify()
        second = replay.verify()
        self.assertEqual(first, [])
        self.assertEqual(first, second)

    def test_accepted_response_is_saved_for_replay_corpus(self):
        contract = self.module("_llm_contract")
        contract.record("lead", "prompt", "完整的接受稿。", "provider", [])
        with open(contract.ledger_path(), encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        accepted = next(row for row in rows if row.get("accepted") and row.get("response_path"))
        self.assertTrue(accepted["response_path"].startswith("llm-responses/"))
        saved = os.path.join(os.path.dirname(contract.ledger_path()), accepted["response_path"])
        with open(saved, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "完整的接受稿。")

    def test_export_corpus_collects_recorded_responses_for_replay(self):
        replay = self.module("_llm_replay")
        contract = self.module("_llm_contract")
        contract.record("lead", "prompt accepted", "接受稿。", "provider", [])
        contract.record("lead", "prompt rejected", "是残句。", "provider", ["subjectless"])
        out = os.path.join(self.root, "corpus.json")
        meta = replay.export_corpus(self.root, out)
        self.assertEqual((meta["accepted"], meta["rejected"]), (1, 1))
        with open(out, encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(len(data["responses"]), 2)
        digests = {row["prompt_digest"] for row in data["responses"]}
        self.assertIn(contract.digest("prompt accepted"), digests)


class EvidenceFaithfulnessTest(FixtureCase):
    """Replies must stay inside facts/excerpts and end as complete sentences."""

    def test_qualified_members_in_fact_namespaces_are_accepted(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "DB.Batch、freelist",
            "anchors": "db.go:660、freelist.go:132",
            "units": "bolt@DB（API：`Batch`、`Begin`）；bolt@freelist",
            "excerpts": "type freelist struct { pending map[int][]int }\nBegin starts a transaction.",
        }
        text = (
            "DB.Begin 与 freelist.pending 在事实给定的命名空间中，"
            "与 DB.Batch 一起说明事务入口与待释放页集合的关系。" * 6
        )
        problems = contract.check("architecture", text, facts)
        self.assertFalse([p for p in problems if "identifiers absent" in p], problems)
        invented = (
            "DB.Begin 说明了事务入口，同时调用 Stats.Sub 的统计差值，与 DB.Batch 一起说明边界。" * 6
        )
        problems = contract.check("architecture", invented, facts)
        self.assertTrue(any("Stats.Sub" in p for p in problems), problems)

    def test_connective_only_and_unproven_failure_cleanup_are_not_false_positives(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Open",
            "anchors": "db.go:150",
            "excerpts": "func Open() { db.close() }",
        }
        connective = "只有项目内包边才进入反向依赖统计，坐标 db.go:150。" + "说明" * 25
        self.assertFalse(
            [p for p in contract.check("architecture", connective, facts) if "absolute" in p]
        )
        only_entry = "Open 的公开入口仅为这四个导出字段，坐标 db.go:150。" + "说明" * 25
        self.assertTrue(
            any("absolute" in p for p in contract.check("architecture", only_entry, facts))
        )
        field_list = (
            "page 类型只有字段 id、flags、count、overflow、ptr，坐标 db.go:150。" + "说明" * 25
        )
        self.assertFalse(
            [p for p in contract.check("section", field_list, facts) if "absolute" in p]
        )
        cleanup = "Open 任一环节失败都走 db.close() 回滚，坐标 db.go:150。" + "说明" * 25
        self.assertTrue(any("cleanup" in p for p in contract.check("architecture", cleanup, facts)))

    def test_unsupported_architecture_concepts_are_rejected_unless_in_facts(self):
        contract = self.module("_llm_contract")
        facts = {"symbols": "Open", "anchors": "db.go:150", "excerpts": "func Open() {}"}
        invented = "本章以事务日志与页面引用计数实现并发安全，坐标 db.go:150。" + "说明" * 25
        self.assertTrue(
            any("architectural concept" in p for p in contract.check("summary", invented, facts))
        )
        grounded = {
            "symbols": "Open",
            "anchors": "db.go:150",
            "excerpts": "Open uses MVCC.",
        }
        prose = "本章通过 MVCC 组织并发读，坐标 db.go:150。" + "说明" * 25
        self.assertFalse(
            [p for p in contract.check("summary", prose, grounded) if "architectural concept" in p]
        )

    def test_summary_tradeoff_claims_require_their_own_coordinate(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Tx、TxStats、txid",
            "anchors": "tx.go:24",
            "excerpts": "type Tx struct { stats TxStats }",
        }
        invented = (
            "本章以 Tx 与 TxStats 为基础支撑。设计上以轻量结构承载职责，"
            "代价是统计与标识能力需由调用方按需组合使用。"
        )
        problems = contract.check("summary", invented, facts)
        self.assertTrue(any("trade-off" in p for p in problems), problems)
        grounded = (
            "本章以 Tx 与 TxStats 为基础支撑，代价是统计归并由调用方触发，见 tx.go:24。"
            + "说明" * 25
        )
        self.assertFalse(
            [p for p in contract.check("summary", grounded, facts) if "trade-off" in p]
        )

    def test_citations_accept_grounded_qualified_symbols_and_excerpt_coordinates(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Engine.start",
            "anchors": "src/Engine.java:8",
            "excerpts": "func (e *Engine) stop() { e.halt() } // src/Engine.java:12",
        }
        text = (
            "Engine.stop 释放资源，源码坐标 src/Engine.java:12 标出调用点，"
            "Engine.start 负责启动流程。" * 6
        )
        problems = contract.check("architecture", text, facts)
        self.assertFalse([p for p in problems if "carries none" in p], problems)

    def test_identifiers_from_facts_excerpts_and_mechanism_anchors_are_accepted(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Tx.Page、sort.Sort、DB.meta",
            "anchors": "tx.go:601、db.go:698",
            "excerpts": (
                "func (tx *Tx) writeMeta() {\n\ttx.meta.write(p)\n\tsort.Sort(m)\n}"
                "\n// meta.pageSize is set above"
            ),
        }
        text = (
            "Tx.Page 读取页结构，meta.pageSize 决定页大小，sort.Interface 约束排序集合，"
            "依据 tx.go:601 与 db.go:698 标注入口。" * 6
        )
        problems = contract.check("architecture", text, facts)
        self.assertFalse([p for p in problems if "identifiers absent" in p], problems)
        self.assertFalse([p for p in problems if "none of the facts" in p], problems)
        invented = "Tx.Page 之外还调用 CompactCommand 与 Stats.Sub，见 tx.go:601。" * 8
        problems = contract.check("architecture", invented, facts)
        self.assertTrue(any("identifiers absent" in p for p in problems), problems)

    def test_unknown_identifiers_are_rejected(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Engine.Start",
            "anchors": "src/Engine.java:8",
            "excerpts": "public void start() { run(); }",
        }
        text = "Engine.Start 先调用 CompactCommand 并复用 BenchResults 完成调度。"
        problems = contract.check("architecture", text, facts)
        self.assertTrue(any("identifiers absent" in p for p in problems), problems)
        self.assertIn("CompactCommand", " ".join(problems))

    def test_an_unclosed_bracket_or_backtick_is_rejected(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Engine.Start",
            "anchors": "src/Engine.java:8",
            "excerpts": "void start() {}",
        }
        unbalanced = "Engine.Start 的处理（见 `src/Engine.java:8` 尚未闭合。"
        problems = contract.check("architecture", unbalanced, facts)
        self.assertTrue(any("unbalanced" in p for p in problems), problems)

    def test_walkthrough_without_an_excerpt_uses_deterministic_facts(self):
        design = self.module("design_sections")
        packages = [
            (
                "pkg.core",
                {
                    "key_classes": [
                        {
                            "name": "Engine",
                            "kind": "type",
                            "lines": 90,
                            "public_methods": 1,
                            "api": ["start"],
                            "api_lines": {"start": 8},
                            "rel": "src/Engine.java",
                            "line": 3,
                            "summary": "核心引擎",
                        }
                    ]
                },
            )
        ]
        called: list[dict] = []

        def fail_prose(*args, **kwargs):
            called.append(kwargs)
            raise AssertionError("LLM must not be called without an excerpt")

        paragraphs = design.walkthrough_paragraphs(
            1, packages, enabled=True, prose_fn=fail_prose, excerpt_fn=lambda _unit: "", limit=2
        )
        self.assertEqual(called, [])
        self.assertTrue(paragraphs)
        self.assertIn("Engine", paragraphs[0])
        self.assertIn("src/Engine.java:3", paragraphs[0])

    def test_truncation_keeps_only_complete_sentences_and_never_cuts_mid_clause(self):
        contract = self.module("_llm_contract")
        facts = {"symbols": "Engine.Start", "anchors": "src/Engine.java:8"}
        sentence = "Engine.Start 打开入口并检查参数，" + "随后沿调用链推进" * 12 + "。"
        raw = sentence * 30
        cleaned = contract.clean_reply(raw, "section", facts)
        self.assertLessEqual(len(cleaned), contract.contract("section")["max_chars"])
        self.assertTrue(cleaned.endswith("。"))
        self.assertTrue(contract.balanced_text(cleaned))
        unbounded = "Engine.Start " + "没有句读的超长片段" * 400
        self.assertEqual(contract.clean_reply(unbounded, "section", facts), "")

    def test_a_subjectless_sentence_fragment_is_rejected(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Engine.Start",
            "anchors": "src/Engine.java:8",
            "excerpts": "void start() {}",
        }
        text = (
            "Engine.Start 说明入口对象。是调用方进入读写路径的入口对象。"
            "Engine.Start 取自 src/Engine.java:8，负责启动流程。" * 5
        )
        problems = contract.check("architecture", text, facts)
        self.assertTrue(any("subjectless" in p for p in problems), problems)
        # Paid-run replay: the exact fragments that escaped the contract before rf-439.
        for fragment in (
            "是键值存储层级中的容器单位。",
            "是调用方进入数据库读写路径的入口对象。",
        ):
            self.assertEqual(
                contract._fragment_problems(fragment), ["contains a subjectless sentence fragment"]
            )
        action = contract.check(
            "architecture",
            "Engine.Start 打开入口并检查参数，随后执行调度。" * 4 + "得到 p。",
            facts,
        )
        self.assertTrue(any("truncated action" in p for p in action), action)

    def test_a_closing_sentence_boundary_is_required(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Engine.Start",
            "anchors": "src/Engine.java:8",
            "excerpts": "void start() {}",
        }
        problems = contract.check("architecture", "Engine.Start 的说明停在半句，没有收尾", facts)
        self.assertTrue(any("sentence boundary" in p for p in problems), problems)

    def test_mechanism_contract_rejects_truncated_quotes_wrong_chapter_counts_and_placeholders(
        self,
    ):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Engine.Start、Engine.write、Engine.rollback",
            "anchors": "src/Engine.java:8",
            "excerpts": "func (e *Engine) Start() { e.write(); e.rollback() }",
            "foreign_symbols": "OtherUnit",
            "counts": "paths=2；mechanisms=1；units=3；packages=2",
            "required_facts": "Engine.Start、e.pending、Engine.rollback",
        }
        base = "Engine.Start 在 src/Engine.java:8 打开入口并写入状态 e.pending，随后按源码顺序调用 Engine.write 与 Engine.rollback。"
        good = base * 10
        problems = contract.check("mechanism", good, facts)
        self.assertFalse(
            [p for p in problems if "required mechanism facts" in p or "another chapter" in p],
            problems,
        )
        truncated = good + "返回「未闭合引用。"
        problems = contract.check("mechanism", truncated, facts)
        self.assertTrue(any("unbalanced quotation marks" in p for p in problems), problems)
        foreign = good + "这里额外调用 OtherUnit.run。"
        problems = contract.check("mechanism", foreign, facts)
        self.assertTrue(any("another chapter" in p for p in problems), problems)
        conflict = good + "本章共 3 条调用路径。"
        problems = contract.check("mechanism", conflict, facts)
        self.assertTrue(any("count conflict" in p for p in problems), problems)
        placeholder = good + "机制细节详见术语表。"
        problems = contract.check("mechanism", placeholder, facts)
        self.assertTrue(any("placeholder" in p for p in problems), problems)
        missing = good.replace("e.pending", "状态字段")
        problems = contract.check("mechanism", missing, facts)
        self.assertTrue(any("required mechanism facts" in p for p in problems), problems)

    def test_required_facts_match_qualified_case_and_plain_foreign_units_are_rejected(self):
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Engine.Start",
            "anchors": "src/Engine.java:8",
            "excerpts": "func (e *Engine) Start() {}",
            "foreign_symbols": "bucket",
            "counts": "paths=1；mechanisms=1",
            "required_facts": "Engine.Start、tx.Check",
        }
        good = (
            "Engine.Start 在 src/Engine.java:8 是入口，调用 Tx.Check 校验状态并保持主路径连贯。" * 4
        )
        problems = contract.check("architecture", good, facts)
        self.assertFalse([p for p in problems if "required mechanism facts" in p], problems)
        foreign = good + " 本章还讨论 bucket 的读写。"
        problems = contract.check("architecture", foreign, facts)
        self.assertTrue(any("another chapter" in p for p in problems), problems)

    def test_count_conflicts_accepts_internal_external_and_package_dependency_wording(self):
        rules = self.module("_prose_rules")
        counts = "packages=1；dependencies=14；dependencies_internal=2；dependencies_external=12"
        self.assertEqual(rules.count_conflicts("本章记录 2 条项目内包依赖。", counts), [])
        self.assertEqual(rules.count_conflicts("本章记录 12 条外部依赖。", counts), [])
        self.assertEqual(rules.count_conflicts("本章记录 2 条包级依赖。", counts), [])
        self.assertEqual(rules.count_conflicts("本章有 2 个包级依赖。", counts), [])
        self.assertEqual(rules.count_conflicts("本章有 2 个包内的模块。", counts), [])
        self.assertEqual(rules.count_conflicts("本章有 2 个包装类型。", counts), [])
        self.assertEqual(
            rules.count_conflicts("本章包含 2 个包的说明。", counts),
            ["count conflict: claimed 2 for packages, facts say 1"],
        )
        self.assertEqual(rules.count_conflicts("本章记录 1 个包。", counts), [])
        problems = rules.count_conflicts("本章记录 9 条项目内包依赖。", counts)
        self.assertTrue(any("dependencies_internal" in item for item in problems), problems)
        problems = rules.count_conflicts("本章记录 9 个包。", counts)
        self.assertTrue(any("claimed 9 for packages" in item for item in problems), problems)

    def test_counted_rejection_falls_back_and_can_be_replayed(self):
        body = self.module("chapter_body")
        replay = self.module("_llm_replay")
        contract = self.module("_llm_contract")
        facts = {
            "symbols": "Engine.Start",
            "anchors": "src/Engine.java:8",
            "excerpts": "func (e *Engine) Start() {}",
            "required_facts": "Engine.Start、e.pending",
            "counts": "paths=1；mechanisms=1",
        }
        body.reset_fallback_counts()
        invalid = "Engine.Start 说明入口但缺少必需事实：" + "说明" * 250 + "。"
        with mock.patch("lib._llm.complete", return_value=invalid):
            text = body.prose("mechanism", "确定性回退。", enabled=True, **facts)
        self.assertEqual(text, "确定性回退。")
        self.assertEqual(body.fallback_counts()["rejected"], 1)
        with open(contract.ledger_path(), encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        rejected = next(row for row in rows if row["accepted"] is False)
        self.assertIn("required mechanism facts", " ".join(rejected["problems"]))
        saved = os.path.join(os.path.dirname(contract.ledger_path()), rejected["response_path"])
        self.assertTrue(os.path.isfile(saved))
        fixture = os.path.join(self.root, "data", "replay-mechanism.json")
        with open(fixture, "w", encoding="utf-8") as fh:
            json.dump(
                {"responses": [{"match": "补充状态", "response": "离线回放机制叙述。"}]},
                fh,
                ensure_ascii=False,
            )
        spec = {"replay_file": fixture}
        first = replay.response("请补充状态并重写机制段", spec, {})
        second = replay.response("请补充状态并重写机制段", spec, {})
        self.assertEqual(first, second)
        self.assertEqual(first, "离线回放机制叙述。")


if __name__ == "__main__":
    unittest.main()
