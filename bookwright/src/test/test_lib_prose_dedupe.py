#!/usr/bin/env python3
"""Deterministic deduplication of generated prose paragraphs and markdown lines."""

from __future__ import annotations

import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

from lib import _llm_contract, _prose_dedupe  # noqa: E402


class ProseDedupeTest(unittest.TestCase):
    def test_repeated_sentences_inside_a_paragraph_keep_only_the_first_copy(self):
        text = (
            "核心入口位于 `DB.Open`，负责打开数据文件并建立事务锁边界。"
            "核心入口位于 `DB.Open`，负责打开数据文件并建立事务锁边界。"
            "失败路径返回错误并关闭句柄。"
        )
        cleaned = _prose_dedupe.dedupe_sentences(text)
        self.assertEqual(cleaned.count("核心入口位于 `DB.Open`"), 1)
        self.assertIn("失败路径返回错误并关闭句柄。", cleaned)

    def test_adjacent_sections_share_a_seen_set_and_drop_repeated_boilerplate(self):
        lines = [
            "## 1.1 模块版图",
            "",
            "本章覆盖 2 个包、120 行实现，主干类型为 `DB` 与 `Bucket`。",
            "",
            "## 1.2 核心类型",
            "",
            "本章覆盖 2 个包、120 行实现，主干类型为 `DB` 与 `Bucket`。",
            "新的类型说明指向 `Bucket` 的页内布局与事务协作。",
            "",
            "## 1.3 关键流程",
            "",
            "新的类型说明指向 `Bucket` 的页内布局与事务协作。",
        ]
        out = _prose_dedupe.dedupe_markdown_lines(lines)
        joined = "\n".join(out)
        self.assertEqual(joined.count("本章覆盖 2 个包、120 行实现"), 1)
        self.assertEqual(joined.count("新的类型说明指向"), 1)
        self.assertIn("## 1.2 核心类型", joined)
        self.assertIn("## 1.3 关键流程", joined)

    def test_cross_chapter_dedupe_only_removes_the_later_repeat(self):
        seen: set[str] = set()
        sentence = "重复的章节开场句指向 `DB` 的事务入口与数据文件实现。"
        first = _prose_dedupe.dedupe_markdown_lines(["## 1.1 模块版图", "", sentence], seen=seen)
        second = _prose_dedupe.dedupe_markdown_lines(["## 2.1 模块版图", "", sentence], seen=seen)
        self.assertIn(sentence, "\n".join(first))
        self.assertNotIn(sentence, "\n".join(second))
        self.assertIn("## 2.1 模块版图", "\n".join(second))

    def test_unique_trailing_sentence_survives_a_dropped_repeat(self):
        seen: set[str] = set()
        repeat = "重复的章节开场句指向 `DB` 的事务入口与数据文件实现。"
        first = _prose_dedupe.dedupe_markdown_lines([repeat], seen=seen)
        second = _prose_dedupe.dedupe_markdown_lines(
            [repeat + "在 `DB` 中，写入先落日志。"], seen=seen
        )
        self.assertIn(repeat, "\n".join(first))
        self.assertNotIn(repeat, "\n".join(second))
        self.assertIn("在 `DB` 中，写入先落日志。", "\n".join(second))

    def test_multiline_fence_blocks_do_not_hide_later_prose(self):
        lines = [
            "```go\nfunc Open() {}\n```",
            "",
            "本章覆盖 2 个包、120 行实现，主干类型为 `DB` 与 `Bucket`。",
            "本章覆盖 2 个包、120 行实现，主干类型为 `DB` 与 `Bucket`。",
        ]
        out = _prose_dedupe.dedupe_markdown_lines(lines)
        joined = "\n".join(out)
        self.assertIn("func Open() {}", joined)
        self.assertEqual(joined.count("本章覆盖 2 个包、120 行实现"), 1)

    def test_structural_lines_tables_fences_and_blockquotes_are_preserved(self):
        lines = [
            "## 1.1 小节",
            "",
            "| 类型 | 职责 |",
            "| --- | --- |",
            "| `DB` | 打开数据文件 |",
            "",
            "```text",
            "DB ──▶ Bucket",
            "```",
            "",
            "> **术语参考**: 本章涉及的专业术语详见书末[术语表](back/glossary.md)。",
            "",
            "重复句只保留第一次出现并指向 `DB` 的事务入口与数据文件实现。",
            "重复句只保留第一次出现并指向 `DB` 的事务入口与数据文件实现。",
        ]
        out = _prose_dedupe.dedupe_markdown_lines(lines)
        joined = "\n".join(out)
        self.assertIn("| `DB` | 打开数据文件 |", joined)
        self.assertIn("DB ──▶ Bucket", joined)
        self.assertIn("> **术语参考**", joined)
        self.assertEqual(joined.count("重复句只保留第一次出现"), 1)

    def test_a_list_item_that_was_only_a_repeat_disappears_but_unique_list_items_stay(self):
        lines = [
            "- `DB` 打开数据文件并管理事务边界，同时负责错误路径清理。",
            "- `DB` 打开数据文件并管理事务边界，同时负责错误路径清理。",
            "- `DB` 打开数据文件并管理事务边界，同时负责错误路径清理；`Bucket` 负责页内布局。",
        ]
        out = _prose_dedupe.dedupe_markdown_lines(lines)
        self.assertEqual(sum(1 for line in out if line.startswith("- ")), 2)
        self.assertTrue(any("`Bucket` 负责页内布局" in line for line in out))

    def test_bold_exercise_lines_survive_shared_seen_dedupe(self):
        seen: set[str] = set()
        first = "**1.🟢★ 说明 `draw_text` 与 `save_image` 的分工差异。给出调用方向。**"
        second = "**1.🟢★ 说明 `draw_text` 与 `save_image` 的分工差异。给出调用方向。**"
        out_first = _prose_dedupe.dedupe_markdown_lines([first], seen=seen)
        out_second = _prose_dedupe.dedupe_markdown_lines([second], seen=seen)
        self.assertIn(first, out_first)
        self.assertIn(second, out_second)

    def test_split_clause_tail_of_a_template_line_is_deduped_across_chapters(self):
        first = (
            "如图 1-2 所示，3 个核心类型按调用协作关系排列，"
            "标注规模与公开入口数，作为数据结构说明的支撑图。"
        )
        second = (
            "如图 2-2 所示，2 个核心类型按调用协作关系排列，"
            "标注规模与公开入口数，作为数据结构说明的支撑图。"
        )
        seen: set[str] = set()
        out_first = "\n".join(_prose_dedupe.dedupe_markdown_lines([first], seen=seen))
        out_second = "\n".join(_prose_dedupe.dedupe_markdown_lines([second], seen=seen))
        self.assertIn("作为数据结构说明的支撑图", out_first)
        self.assertIn("如图 2-2 所示", out_second)
        self.assertNotIn("作为数据结构说明的支撑图", out_second)

    def test_dropping_a_leading_repeat_does_not_leave_a_dangling_clause(self):
        line = (
            "读 `bolt` 的 23 个生产文件时，先看机制叙事里的主调用链，再按项目内依赖与调用坐标下钻。"
        )
        seen: set[str] = set()
        first = _prose_dedupe.dedupe_markdown_lines([line], seen=seen)
        second = _prose_dedupe.dedupe_markdown_lines([line], seen=seen)
        self.assertIn("主调用链", "\n".join(first))
        self.assertNotIn("再按项目内依赖与调用坐标下钻。", "\n".join(second))

    def test_dropped_continuation_fragment_is_not_added_to_seen(self):
        repeat = "这是前文已经出现过的重复句子用来触发去重逻辑进入集合。"
        fragment = "再按项目内依赖关系与调用坐标逐层下钻核对实现。"
        seen: set[str] = set()
        first = _prose_dedupe.dedupe_markdown_lines([repeat], seen=seen)
        second = _prose_dedupe.dedupe_markdown_lines([repeat + fragment], seen=seen)
        self.assertIn(repeat, "\n".join(first))
        self.assertNotIn(fragment, "\n".join(second))
        self.assertNotIn(_prose_dedupe.sentence_key(fragment), seen)
        third = _prose_dedupe.dedupe_markdown_lines([fragment], seen=seen)
        self.assertIn(fragment, "\n".join(third))

    def test_dropped_repeat_does_not_suppress_later_unique_clauses(self):
        repeat = "这是前文已经出现过的重复句子用来触发去重逻辑进入集合。"
        fragment = "再按项目内依赖关系与调用坐标逐层下钻核对实现。"
        unique_a = "这里记录一个全新的状态机切换规则与失败回退顺序。"
        unique_b = "并且补充一个新的不变量约束与恢复路径的详细说明。"
        seen: set[str] = set()
        first = _prose_dedupe.dedupe_markdown_lines([repeat], seen=seen)
        second = _prose_dedupe.dedupe_markdown_lines(
            [repeat + fragment + unique_a + unique_b], seen=seen
        )
        joined = "\n".join(second)
        self.assertIn(repeat, "\n".join(first))
        self.assertNotIn(repeat, joined)
        self.assertIn(unique_a, joined)
        self.assertIn(unique_b, joined)

    def test_short_whole_line_repeat_is_dropped_across_chapters(self):
        seen: set[str] = set()
        line = "本章源码清单未记录可解析的生产调用路径。"
        first = _prose_dedupe.dedupe_markdown_lines([line], seen=seen)
        second = _prose_dedupe.dedupe_markdown_lines([line], seen=seen)
        self.assertIn(line, "\n".join(first))
        self.assertNotIn(line, "\n".join(second))

    def test_protected_coordinate_line_survives_cross_chapter_whole_line_dedupe(self):
        seen: set[str] = set()
        line = "`DB.Open`（`db.go:20`）记录的数据文件打开边界。"
        _prose_dedupe.dedupe_markdown_lines([line], seen=seen)
        second = _prose_dedupe.dedupe_markdown_lines([line], seen=seen)
        self.assertIn(line, "\n".join(second))

    def test_quoted_source_sentence_is_not_split_or_truncated(self):
        line = (
            "不变量 `node.go:358` 约束了「Split nodes into appropriate sizes. "
            "The first node will always be n.」并提供对照。"
        )
        out = "\n".join(_prose_dedupe.dedupe_markdown_lines([line]))
        self.assertEqual(out.count("「"), 1)
        self.assertEqual(out.count("」"), 1)
        self.assertIn("Split nodes into appropriate sizes. The first node will always be n.", out)

    def test_long_generated_paragraph_splits_at_sentence_boundaries(self):
        from lib import _config  # noqa: PLC0415

        rules = _config.STYLE_POLICY.get("style_rules") or {}
        limit = int(rules.get("max_paragraph_chars") or 420)
        paragraph = "".join(
            f"第{index}句说明这个机制的状态归属与调用顺序，不能跨越源码边界推断。"
            for index in range(20)
        )
        self.assertGreater(len(paragraph), limit)
        out = "\n".join(_prose_dedupe.dedupe_markdown_lines([paragraph]))
        blocks = [block.strip() for block in out.split("\n\n") if block.strip()]
        self.assertGreater(len(blocks), 1)
        for block in blocks:
            self.assertLessEqual(len("".join(block.splitlines())), limit)
            for line in block.splitlines():
                self.assertLessEqual(len(line), limit)
        for index in range(20):
            self.assertIn(f"第{index}句", out)

    def test_clean_reply_dedupes_before_the_contract_and_keeps_the_reference(self):
        facts = {"symbols": ["DB.Open"], "anchors": ["db.go:10"], "lines": "10"}
        raw = (
            "DB.Open 打开数据文件并建立锁边界，这是本节最值得注意的设计取舍。"
            "DB.Open 打开数据文件并建立锁边界，这是本节最值得注意的设计取舍。"
            "失败路径返回错误并关闭句柄，调用方需要同步检查锁的释放时机。"
        )
        cleaned = _llm_contract.clean_reply(raw, "section", facts)
        self.assertEqual(cleaned.count("DB.Open 打开数据文件并建立锁边界"), 1)
        self.assertIn("DB.Open", cleaned)
        with mock.patch.object(_llm_contract, "task_table", return_value={}):
            self.assertEqual(_llm_contract.check("section", cleaned, facts), [])


class CrossSectionClauseDedupeSpanTest(unittest.TestCase):
    def test_a_spaced_operator_bang_does_not_split_a_clause(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Tx.page 在 tx.pages != nil 时优先取事务页缓存。否则回落到 tx.db.page，读取页数据。",
            "## 3.3.1 机制综述",
            "把可达页记入 reachable[id]，并递归检查子桶。Tx.page 在 tx.pages != nil 时从 tx.pages 取页。否则调用 tx.db.page（db.go:792）。",
        ]
        out = mod.dedupe_cross_section_clauses(lines)
        text = "\n".join(out)
        self.assertNotIn("\n= nil 时从 tx.pages", text)
        self.assertIn("!= nil 时从 tx.pages 取页", text)

    def test_semicolon_or_bang_inside_inline_code_is_not_split(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 4.2 机制",
            "条件 `(flags & uint32(bucketLeafFlag)) != 0`（见 `cursor.go:64`）；落点为 `DB.page`；",
            "## 4.5 流程",
            "条件 `(flags & uint32(bucketLeafFlag)) != 0`（见 `cursor.go:64`）；落点为 `DB.page`；",
        ]
        out = mod.dedupe_cross_section_clauses(lines)
        self.assertTrue(any("!= 0" in line for line in out))
        self.assertFalse(any("= 0`" in line and "!= 0" not in line for line in out))


class StepChainDedupeTest(unittest.TestCase):
    def test_a_later_section_restating_the_same_call_chain_drops_that_sentence(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 先调用 tx.root.rebalance，再调用 tx.root.spill，最后 tx.writeMeta 落盘。",
            "## 3.5.1 深读",
            "提交路径先对 tx.root 调用 tx.root.rebalance，随后调用 tx.root.spill 与 tx.writeMeta。其余边界见附录。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertIn("其余边界见附录。", text)
        self.assertNotIn("随后调用 tx.root.spill 与 tx.writeMeta", text)


class TermLineDedupeTest(unittest.TestCase):
    def test_glossary_term_line_keeps_its_link_when_another_term_shares_a_tail(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.12 术语对照",
            "- **Stats**（第3章）：公开入口 1 个（如 `Sub`）（[术语表](back/glossary.md)）。",
            "- **TxStats**（第3章）：公开入口 1 个（如 `Sub`）（[术语表](back/glossary.md)）。",
        ]
        out = "\n".join(mod.dedupe_markdown_lines(lines))
        self.assertEqual(out.count("[术语表](back/glossary.md)"), 2)
        self.assertIn("- **TxStats**（第3章）：", out)


if __name__ == "__main__":
    unittest.main()
