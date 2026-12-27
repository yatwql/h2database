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


class CrossSectionFactDedupeTest(unittest.TestCase):
    def _structured_write_order(self) -> str:
        return (
            "写盘顺序：问题：恢复时只能按 meta 页定位已写出的数据页，因此数据页必须先于 meta 页落盘；"
            "选择：`tx.write`（`tx.go:198`）先于 `tx.writeMeta`（`tx.go:221`）执行；"
            "不变量：`tx.writeMeta` 落盘时其指向的数据页已经写出；"
            "失效后果：若 meta 页先落盘，恢复时会读到尚未写出的数据页；"
            "坐标：`tx.go:198`、`tx.go:221`。"
        )

    def test_repeated_structured_design_sentence_is_dropped_whole_with_coordinates_kept(self):
        sentence = self._structured_write_order()
        lines = [
            "## 3.1 机制总览",
            sentence,
            "本节其余说明独立成句。",
            "## 3.4 经典设计与权衡",
            sentence,
            "收尾句保留。",
        ]
        out = _prose_dedupe.dedupe_cross_section_clauses(lines)
        joined = "\n".join(out)
        self.assertEqual(joined.count("写盘顺序：问题："), 1)
        self.assertEqual(joined.count("选择："), 1)
        self.assertEqual(joined.count("不变量："), 1)
        self.assertEqual(joined.count("失效后果："), 1)
        self.assertEqual(joined.count("坐标："), 1)
        self.assertIn("tx.go:198", joined)
        self.assertIn("tx.go:221", joined)
        self.assertIn("本节其余说明独立成句。", joined)
        self.assertIn("收尾句保留。", joined)
        for coord in ("tx.go:198", "tx.go:221"):
            self.assertIn(coord, joined)

    def test_repeated_fact_sentence_with_new_coordinate_stays_whole(self):
        sentence = self._structured_write_order()
        extended = sentence.replace(
            "坐标：`tx.go:198`、`tx.go:221`。",
            "坐标：`tx.go:198`、`tx.go:221`、`tx.go:225`。",
        )
        lines = [
            "## 3.1 机制总览",
            sentence,
            "## 3.4 经典设计与权衡",
            extended,
        ]
        out = _prose_dedupe.dedupe_cross_section_clauses(lines)
        joined = "\n".join(out)
        self.assertEqual(joined.count("写盘顺序：问题："), 2)
        self.assertIn("tx.go:198", joined)
        self.assertIn("tx.go:221", joined)
        self.assertIn("tx.go:225", joined)
        self.assertNotIn("坐标：)\n", joined)

    def test_repeated_quoted_evidence_tables_and_fences_are_preserved(self):
        quote_line = "源码注释写明「Write dirty pages to disk before meta」并给出解释。"
        lines = [
            "## 3.1 机制总览",
            "> 引用证据：`tx.go:198` 写盘顺序说明。",
            "| 机制 | 坐标 | 事实 |",
            "| Commit | tx.go:144 | 写盘顺序见 tx.go:198 |",
            "```text",
            "写盘顺序：问题：示例",
            "```",
            quote_line,
            "## 3.4 经典设计与权衡",
            "> 引用证据：`tx.go:198` 写盘顺序说明。",
            "| 机制 | 坐标 | 事实 |",
            "| Commit | tx.go:144 | 写盘顺序见 tx.go:198 |",
            "```text",
            "写盘顺序：问题：示例",
            "```",
            quote_line,
        ]
        out = _prose_dedupe.dedupe_cross_section_clauses(lines)
        joined = "\n".join(out)
        self.assertEqual(joined.count("> 引用证据："), 2)
        self.assertEqual(joined.count("| Commit |"), 2)
        self.assertEqual(joined.count("```"), 4)
        self.assertEqual(joined.count("Write dirty pages to disk before meta"), 2)

    def test_wrapped_repeated_fact_sentence_is_deduped_without_fragments(self):
        first = [
            "## 3.1 机制总览",
            "写盘顺序：问题：数据页必须先于 meta 页落盘，",
            "因此恢复时不会读到未写出的数据页；选择：`tx.write` 先于 `tx.writeMeta` 执行；",
            "失效后果：崩溃后 meta 指向未写完的数据页；坐标：`tx.go:198`、`tx.go:221`。",
        ]
        second = [
            "## 3.4 经典设计与权衡",
            "写盘顺序：问题：数据页必须先于 meta 页落盘，因此恢复时不会读到未写出的数据页；",
            "选择：`tx.write` 先于 `tx.writeMeta` 执行；失效后果：崩溃后 meta 指向未写完的数据页；",
            "坐标：`tx.go:198`、`tx.go:221`。",
            "其余说明保留。",
        ]
        out = _prose_dedupe.dedupe_cross_section_clauses(first + second)
        joined = "\n".join(out)
        self.assertEqual(joined.count("写盘顺序：问题："), 1)
        self.assertEqual(joined.count("选择："), 1)
        self.assertEqual(joined.count("失效后果："), 1)
        self.assertEqual(joined.count("坐标："), 1)
        self.assertIn("其余说明保留。", joined)
        self.assertIn("tx.go:198", joined)
        self.assertIn("tx.go:221", joined)
        second_body = joined.split("## 3.4 经典设计与权衡", 1)[1]
        self.assertNotIn("写盘顺序：", second_body)
        self.assertNotIn("选择：", second_body)
        self.assertNotIn("失效后果：", second_body)

    def test_spaced_operator_bang_in_repeated_fact_sentence_stays_intact(self):
        sentence = (
            "锁契约：问题：写锁在 ! tx.writable 时不需要释放；选择：`Tx.close` 条件释放；"
            "失效后果：漏放会阻塞后续写事务；坐标：`tx.go:272`。"
        )
        lines = [
            "## 3.4.1 设计取舍",
            sentence,
            "## 3.5.1 源码精读",
            sentence,
            "本节其余说明独立成句。",
        ]
        out = _prose_dedupe.dedupe_cross_section_clauses(lines)
        joined = "\n".join(out)
        self.assertEqual(joined.count("锁契约：问题："), 1)
        self.assertIn("! tx.writable", joined)
        self.assertNotIn("= tx.writable", joined)
        self.assertIn("本节其余说明独立成句。", joined)


class StepChainDedupeTest(unittest.TestCase):
    def test_a_later_section_restating_the_same_call_chain_drops_that_sentence(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 先调用 tx.root.rebalance，再调用 tx.root.spill，最后 tx.writeMeta 落盘。",
            "## 3.5.1 深读",
            "提交路径先对 tx.root 调用 tx.root.rebalance，随后调用 tx.root.spill 与 tx.writeMeta。边界记录见附录。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertIn("边界记录见附录。", text)
        self.assertNotIn("随后调用 tx.root.spill 与 tx.writeMeta", text)

    def test_coordinate_carrying_step_chain_is_kept_in_later_section(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 依次经过 tx.root.rebalance、tx.root.spill 与 tx.writeMeta（tx.go:221）。",
            "## 3.3.1 机制综述",
            "Commit 依次经过 tx.root.rebalance、tx.root.spill 与 tx.writeMeta（tx.go:221）。",
            "本节其余说明独立成句。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertEqual(text.count("tx.go:221"), 2)
        self.assertIn("本节其余说明独立成句。", text)

    def test_two_symbol_step_sentence_is_kept_to_avoid_over_deletion(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 先调用 tx.root.rebalance 与 tx.writeMeta 完成收尾。",
            "## 3.3.1 机制综述",
            "提交路径经 tx.root.rebalance 与 tx.writeMeta 完成收尾。",
            "本节其余说明独立成句。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertEqual(text.count("tx.root.rebalance"), 2)
        self.assertIn("本节其余说明独立成句。", text)

    def test_fact_count_block_is_not_trimmed_when_it_repeats_a_step_chain(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 先调用 tx.root.rebalance 与 tx.writeMeta 完成收尾。",
            "## 3.3.1 机制综述",
            "完整见下表：提交路径经 tx.root.rebalance 与 tx.writeMeta 完成收尾。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertEqual(text.count("tx.root.rebalance"), 2)
        self.assertEqual(text.count("完整见下表"), 1)

    def test_fact_clause_sentence_is_not_trimmed_when_it_repeats_a_step_chain(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 先调用 tx.root.rebalance 与 tx.writeMeta 完成收尾。",
            "## 3.3.1 机制综述",
            "状态变化写入 tx.root.rebalance 与 tx.writeMeta 之后收尾。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertEqual(text.count("tx.root.rebalance"), 2)

    def test_dependent_sentence_keeps_predecessor_when_step_chain_has_two_symbols(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 先调用 tx.root.rebalance 与 tx.writeMeta 完成收尾。",
            "## 3.3.1 机制综述",
            "提交路径经 tx.root.rebalance 与 tx.writeMeta 完成收尾。",
            "从而确认这条提交链路与前一节一致。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertEqual(text.count("tx.root.rebalance"), 2)
        self.assertIn("从而确认", text)

    def test_connective_or_pronoun_led_sentences_and_the_sentence_before_them_survive(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        for lead in ("从而", "它", "因此"):
            with self.subTest(lead=lead):
                lines = [
                    "## 3.1 机制总览",
                    "Commit 先调用 tx.root.rebalance，再调用 tx.root.spill 与 tx.writeMeta。",
                    "## 3.3.1 机制综述",
                    "Commit 先调用 tx.root.rebalance，再调用 tx.root.spill 与 tx.writeMeta。",
                    f"{lead}在 tx.root.rebalance、tx.root.spill 与 tx.writeMeta 各步保持一致。",
                ]
                out = mod.dedupe_step_chains(lines)
                text = "\n".join(out)
                self.assertEqual(text.count("Commit 先调用"), 2)
                self.assertIn(lead, text)

    def test_standalone_openers_do_not_protect_repeated_chains(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 先调用 tx.root.rebalance，再调用 tx.root.spill 与 tx.writeMeta。",
            "## 3.3.1 机制综述",
            "随后调用 tx.root.rebalance、tx.root.spill 与 tx.writeMeta 落盘。",
            "失败时 tx.root.rebalance、tx.root.spill 与 tx.writeMeta 各步调用 tx.rollback。",
            "边界记录见附录。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertNotIn("随后调用", text)
        self.assertNotIn("失败时", text)
        self.assertIn("边界记录见附录。", text)

    def test_block_level_step_set_drops_low_symbol_repeats_but_keeps_new_notes(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 依次调用 tx.root.rebalance、tx.root.spill 与 tx.writeMeta，最后 tx.close 收尾。",
            "## 3.5.1 源码精读",
            "随后 tx.root.rebalance 处理删除。",
            "tx.root.spill 把数据写入脏页。",
            "失败时 tx.writeMeta 写元页并 tx.close 清理。",
            "增量说明补充单元字段与注释摘要。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertNotIn("随后 tx.root.rebalance 处理删除", text)
        self.assertNotIn("tx.root.spill 把数据写入脏页", text)
        self.assertNotIn("失败时 tx.writeMeta", text)
        self.assertIn("增量说明补充单元字段与注释摘要。", text)

    def test_block_level_step_set_keeps_whole_block_when_every_sentence_repeats(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 依次调用 tx.root.rebalance、tx.root.spill、tx.writeMeta 与 tx.close。",
            "## 3.5.1 源码精读",
            "提交路径先经 tx.root.rebalance 与 tx.root.spill。",
            "之后 tx.writeMeta 写元页并 tx.close 释放。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertEqual(text.count("tx.root.rebalance"), 2)
        self.assertEqual(text.count("tx.writeMeta"), 2)

    def test_block_level_step_set_keeps_fact_count_block_whole(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 依次调用 tx.root.rebalance、tx.root.spill 与 tx.writeMeta。",
            "## 3.5.2 核心机制事实",
            "`Commit` 代价与边界：主干 3 步、分支 2 个、0 写入、无循环。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertIn("代价与边界：主干 3 步、分支 2 个", text)

    def test_block_level_step_set_keeps_coordinate_and_dependent_sentences(self):
        import importlib

        mod = importlib.import_module("lib._prose_dedupe")
        lines = [
            "## 3.1 机制总览",
            "Commit 依次调用 tx.root.rebalance、tx.root.spill 与 tx.writeMeta。",
            "## 3.5.1 源码精读",
            "先把 tx.root.rebalance 处理删除（tx.go:156）。",
            "它随后调用 tx.root.spill。",
            "tx.writeMeta 写元页。",
        ]
        out = mod.dedupe_step_chains(lines)
        text = "\n".join(out)
        self.assertIn("tx.go:156", text)
        self.assertIn("它随后调用 tx.root.spill。", text)
        self.assertNotIn("tx.writeMeta 写元页。", text)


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
