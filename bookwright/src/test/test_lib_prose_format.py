#!/usr/bin/env python3
"""Deterministic prose sentence splitting and paragraph wrapping."""

from __future__ import annotations

import importlib
import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

from lib import _llm_contract, _prose_format, _sentences  # noqa: E402


class CallArgumentSplitTest(unittest.TestCase):
    def test_a_comma_inside_a_call_never_splits_the_sentence(self):
        mod = importlib.import_module("lib._prose_format")
        text = "落盘：tx.db.freelist.free(tx.meta.txid, tx.db.page(tx.meta.freelist)) 释放旧空闲列表页。"
        out = mod.normalize_text(text)
        self.assertIn("free(tx.meta.txid, tx.db.page(tx.meta.freelist))", out)
        self.assertNotIn("txid.", out)

    def test_repair_argument_dots_keeps_a_dotted_initialism_inside_parentheses(self):
        mod = importlib.import_module("lib._prose_format")
        text = "The val parameter must encode into a map[string]any (i.e. it must be a struct)."
        self.assertEqual(mod.repair_argument_dots(text), text)
        self.assertEqual(
            mod.repair_argument_dots("free(tx.meta.txid. tx.db.page)"),
            "free(tx.meta.txid, tx.db.page)",
        )


class ConditionGlueTest(unittest.TestCase):
    def test_a_negation_glued_to_the_previous_sentence_becomes_a_clause(self):
        mod = importlib.import_module("lib._prose_format")
        text = "检查 tx.db == nil 返回 ErrTxClosed!tx.writable 返回 ErrTxNotWritable。"
        fixed = mod.repair_condition_glue(text)
        self.assertIn("ErrTxClosed，若 !tx.writable", fixed)
        self.assertNotIn("ErrTxClosed!tx", fixed)

    def test_an_inline_negation_after_a_space_is_left_alone(self):
        mod = importlib.import_module("lib._prose_format")
        text = "返回 !tx.writable 与 StrictMode 检查。"
        self.assertEqual(mod.repair_condition_glue(text), text)


class ProseFormatTest(unittest.TestCase):
    def test_long_chinese_sentence_splits_at_clause_marks_and_keeps_code(self):
        text = (
            "本章覆盖 2 个包，依赖形态分布为 `DB` 与 `Bucket`，"
            "`bucket.go:12` 处的约束把实现自由度换成可验证的边界，也增加了修改时要维护的条件。"
        )
        out = _prose_format.split_sentences(text)
        self.assertGreaterEqual(out.count("。"), 2)
        self.assertIn("`DB`", out)
        self.assertIn("`bucket.go:12`", out)
        self.assertIn("`Bucket`", out)

    def test_latin_comma_splits_without_cutting_coordinates_or_identifiers(self):
        text = (
            "A very long generated sentence explains how the component boundary works, "
            "and it cites `src/pkg/file.go:42` plus `Engine.Start` without changing them."
        )
        out = _prose_format.split_sentences(text, limit=40)
        self.assertIn(". ", out)
        self.assertIn("`src/pkg/file.go:42`", out)
        self.assertIn("`Engine.Start`", out)

    def test_tables_fences_headings_and_captions_are_not_rewritten(self):
        text = "\n".join(
            [
                "# 第1章 长标题保持原样，不做句子切分",
                "",
                "| 列一 | 列二 |",
                "| --- | --- |",
                "| `A，B` | 很长很长的表格单元格，保持原样，不做句子切分 |",
                "",
                "```text",
                "A ──▶ B，保持原样，不做句子切分",
                "```",
                "",
                "这一段足够长，会被拆成更短的句子，因为它的字数超过了阈值很多，并且带有多个分句标点、",
                "例如逗号与顿号，拆完之后每个分句都更便于阅读，也不会丢掉任何原有信息，同时保持表格与围栏原样不动。",
            ]
        )
        out = _prose_format.normalize_markdown(text)
        self.assertIn("# 第1章 长标题保持原样，不做句子切分", out)
        self.assertIn("| `A，B` | 很长很长的表格单元格，保持原样，不做句子切分 |", out)
        self.assertIn("A ──▶ B，保持原样，不做句子切分", out)
        self.assertIn("也不会丢掉任何原有信息。同时保持表格与围栏原样不动。", out)
        self.assertGreaterEqual(out.count("。"), 2)

    def test_long_paragraph_splits_at_sentences_and_list_endings_are_consistent(self):
        sentences = "".join(
            f"第{i}句说明这个机制的状态归属与调用顺序，不能跨越源码边界推断。" for i in range(12)
        )
        out = _prose_format.normalize_markdown(sentences, paragraph_limit=120)
        blocks = [b for b in out.split("\n\n") if b.strip()]
        self.assertGreater(len(blocks), 1)
        for block in blocks:
            text = "".join(line.strip() for line in block.splitlines())
            self.assertLessEqual(len(text), 120)
        listed = "\n".join(["- 第一项结束。", "- 第二项以冒号：", "- 第三项结束。"])
        normalized = _prose_format.normalize_markdown(listed)
        endings = [line.rstrip().endswith("。") for line in normalized.splitlines()]
        self.assertEqual(len(set(endings)), 1)

    def test_long_prose_line_wraps_and_list_continuation_stays_in_the_item(self):
        line = (
            "这一行是用于验证折行的生成正文，它包含足够多的分句标点，"
            "也包含 `src/pkg/file.go:42` 这样的坐标与 `Engine.Start` 这样的符号，"
            "同时还有更多用于说明边界条件的文字，"
            "在超过行宽之后必须被拆成多行但所有字符都保留，并且不能把坐标或符号从中间切开。"
        )
        lines = _prose_format.wrap_line(line)
        self.assertGreater(len(lines), 1)
        self.assertTrue(all(len(piece) <= _prose_format.WRAP_WIDTH for piece in lines))
        self.assertEqual("".join(lines), line)
        self.assertIn("`src/pkg/file.go:42`", "".join(lines))
        item = "- " + line
        wrapped = _prose_format.wrap_line(item)
        self.assertGreater(len(wrapped), 1)
        self.assertTrue(wrapped[0].startswith("- "))
        self.assertTrue(all(piece.startswith("  ") for piece in wrapped[1:]))

    def test_curly_quoted_source_sentence_is_not_split_or_wrapped(self):
        text = (
            "只读观测：限制与分支：`Begin`（`db.go:442-460`）：“Transactions should not be dependent on one another. "
            "Opening a read transaction and a write transaction in the same goroutine can cause the "
            "writer to deadlock.”；分支 条件 `writable` 时返回 `db.beginRWTx()`（`db.go:460-461`）。"
        )
        out = _prose_format.normalize_markdown(text, paragraph_limit=120)
        self.assertEqual(out.count("“"), out.count("”"))
        self.assertIn("one another. Opening a read", out)
        self.assertNotIn("one another.\n\nOpening a read", out)

    def test_glossary_term_line_stays_on_one_line_below_hard_width(self):
        line = (
            "- **pages**（第1章）：第5章涉及的类型 `pages`，定义于 `page.go:90`，"
            "实现行 4 行（不含注释与空行），公开入口 3 个（如 `Len`、`Less`、`Swap`）"
            "（[术语表](back/glossary.md)）。"
        )
        out = _prose_format.normalize_markdown(line)
        self.assertEqual(len(out.splitlines()), 1)
        self.assertIn("[术语表](back/glossary.md)", out)

    def test_chapter_cross_refs_are_not_split(self):
        text = "跨章衔接详见第2章《示例，标题：子标题》中的说明，以及 `src/a.go:3` 的坐标。"
        out = _prose_format.split_sentences(text)
        self.assertIn("第2章《示例，标题：子标题》", out)

    def test_call_chain_dot_is_not_a_sentence_stop_or_a_space(self):
        text = (
            "随后 db.mmap 映射、newFreelist 建表并 db.freelist.read(db.page(db.meta().freelist)) "
            "读入空闲页，再继续核对页映射与事务状态。"
        )
        out = _prose_format.normalize_markdown(text)
        self.assertIn("db.meta().freelist", out)
        self.assertNotIn("db.meta(). freelist", out)
        repaired = _prose_format.normalize_markdown(
            "随后 db.freelist.read(db.page(db.meta(). freelist)) 读入空闲页，并核对页映射。"
        )
        self.assertIn("db.meta().freelist", repaired)
        self.assertNotIn("db.meta(). freelist", repaired)

    def test_enumeration_and_colon_marks_do_not_become_sentence_periods(self):
        text = "本章范围包含 `A`、`B`、`C` 三类职责：读取、写入与清理，并在超过阈值时切分、回收与重排。"
        out = _prose_format.split_sentences(text, limit=14)
        self.assertIn("`A`、`B`、`C`", out)
        self.assertIn("职责：读取、写入与清理", out)
        self.assertNotIn("。`B`", out)
        self.assertNotIn("。读取", out)

    def test_call_dot_repair_keeps_a_sentence_boundary_before_a_capital(self):
        text = "Call Close(). Then return."
        self.assertEqual(_prose_format.repair_call_dots(text), text)
        self.assertEqual(
            _prose_format.repair_call_dots("db.meta(). freelist"), "db.meta().freelist"
        )

    def test_common_sentence_opener_may_start_a_split_sentence(self):
        text = "说明入口如何读取配置并在超过阈值或超出预算时切分回收，在运行时入口保持不可变。"
        out = _prose_format.split_sentences(text, limit=20)
        self.assertNotEqual(out, text)
        self.assertIn("在运行时入口保持不可变。", out)

    def test_a_clause_starting_with_shi_is_not_split_into_a_subjectless_sentence(self):
        text = (
            "Tx 位于 bolt 包中，代表数据库上的只读或读写事务，是调用方按事务边界访问数据库的入口。"
        )
        out = _prose_format.split_sentences(text, limit=36)
        self.assertNotIn("。是", out)
        self.assertIn("是调用方按事务边界访问数据库的入口。", out)

    def test_continuation_clause_is_not_split_into_a_dangling_sentence(self):
        text = (
            "它调用 c.bucket.pageNode(pgid) 得到 p，再沿 c.stack 回退到父节点并更新遍历位置，"
            "然后返回下一个键值对。"
        )
        out = _prose_format.split_sentences(text, limit=18)
        self.assertNotIn("得到 p。", out)
        self.assertIn("再沿 c.stack", out)

    def test_a_label_prefixed_condition_keeps_its_main_clause(self):
        text = (
            "失效后果：若把回调放在 `tx.close` 之前，锁尚未释放，回调重入同一存储会被阻塞或死锁。"
        )
        out = _prose_format.split_sentences(text, limit=24)
        self.assertNotIn("之前。", out)
        self.assertIn("之前，锁尚未释放", out)

    def test_a_subjectless_consequence_clause_is_not_cut_into_its_own_sentence(self):
        text = (
            "失效后果：若 meta 页先落盘或中途崩溃，恢复时会按 meta 页读到尚未写出的数据页，"
            "留下指向未写完数据的悬空引用。"
        )
        out = _prose_format.split_sentences(text, limit=30)
        self.assertNotIn("数据页。", out)
        self.assertIn("数据页，留下指向", out)

    def test_a_label_prefixed_argument_condition_is_not_a_dangling_sentence(self):
        text = "方法本身不校验：若接收者某字段小于 other 对应字段，diff 中该字段会得到负值，方法会继续计算。"
        out = _prose_format.split_sentences(text, limit=24)
        self.assertNotIn("字段。", out)
        self.assertIn("字段，diff", out)

    def test_prose_sentences_treat_each_list_item_as_its_own_unit(self):
        text = "\n".join(
            [
                "- `A` 负责读取配置",
                "- `B` 负责写入结果",
                "- `C` 负责清理临时文件",
                "",
                "普通段落第一行，接第二行。",
            ]
        )
        sentences = _sentences.prose_sentences(text, min_chars=3)
        self.assertIn("- `A` 负责读取配置。", sentences)
        self.assertIn("- `B` 负责写入结果。", sentences)
        self.assertIn("- `C` 负责清理临时文件。", sentences)

    def test_sentence_join_groups_fact_lists_and_keeps_every_coordinate(self):
        fields = [f"`Field{i}`: int（`src/a.go:{i}`）" for i in range(1, 7)]
        joined = _prose_format.sentence_join(fields)
        self.assertIn("`Field1`: int（`src/a.go:1`）", joined)
        self.assertIn("`Field6`: int（`src/a.go:6`）", joined)
        self.assertGreaterEqual(joined.count("。"), 1)
        self.assertTrue(
            all(
                len(piece) <= _prose_format.MANUSCRIPT_SENTENCE_LIMIT
                for piece in joined.split("。")
                if piece
            )
        )
        listed = _prose_format.sentence_join(fields, end="；")
        self.assertNotIn("。", listed)
        self.assertEqual(len(_sentences.prose_sentences(listed + "。", min_chars=3)), len(fields))
        grouped = _prose_format.sentence_join(f"type{i} 1 项" for i in range(8))
        self.assertIn("、", grouped)
        self.assertIn("。", grouped)

    def test_clean_reply_splits_long_sentence_and_keeps_anchor(self):
        facts = {"symbols": ["Engine.Start"], "anchors": ["src/a.go:3"], "lines": "10"}
        raw = (
            "Engine.Start 打开入口并把请求交给内部状态机，这个动作会在配置错误时返回失败，"
            "调用方需要立即检查返回值并沿 `src/a.go:3` 核对清理顺序，否则后续步骤会读到中间状态。"
        )
        cleaned = _llm_contract.clean_reply(raw, "section", facts)
        self.assertIn("Engine.Start", cleaned)
        self.assertIn("src/a.go:3", cleaned)
        self.assertGreaterEqual(cleaned.count("。"), 2)
        self.assertEqual(_llm_contract.check("section", cleaned, facts), [])


if __name__ == "__main__":
    unittest.main()
