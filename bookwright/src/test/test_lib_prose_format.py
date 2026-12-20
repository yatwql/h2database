#!/usr/bin/env python3
"""Deterministic prose sentence splitting and paragraph wrapping."""

from __future__ import annotations

import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

from lib import _llm_contract, _prose_format, _sentences  # noqa: E402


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
        sentences = "".join(f"第{i}句说明这个机制的状态归属与调用顺序，不能跨越源码边界推断。" for i in range(12))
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

    def test_chapter_cross_refs_are_not_split(self):
        text = "跨章衔接详见第2章《示例，标题：子标题》中的说明，以及 `src/a.go:3` 的坐标。"
        out = _prose_format.split_sentences(text)
        self.assertIn("第2章《示例，标题：子标题》", out)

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
