#!/usr/bin/env python3
"""Splitting a long sentence: one clause mark becomes a stop and nothing else moves."""

from __future__ import annotations

import importlib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TAGS = ("layer:manuscript", "tier:fast")

SPLIT = importlib.import_module("manuscript.split_long")

LONG = (
    "优化器把全部状态压在两张表上，待优化的过滤器数组与它要满足的条件互相对应，"
    "条件树在每一轮搜索里被反复改写，代价模型只读不改，索引选择按每个过滤器的可用项排序。"
)


class CutTest(unittest.TestCase):
    def test_a_long_sentence_is_cut_at_a_clause_mark(self):
        offset = SPLIT.best_cut(LONG, [])
        self.assertGreater(offset, 0)
        self.assertIn(LONG[offset], "，、；")

    def test_a_colon_is_not_a_cut(self):
        """`comprehension` reads 「：」 as a definition marker, so a cut there loses it."""
        sentence = (
            "三类存储各不相同：日志型按追加写，页面型按页写，内存型不落盘，代价模型只读不改。"
        )
        offset = SPLIT.best_cut(sentence, [])
        self.assertGreater(offset, 0)
        self.assertNotEqual(sentence[offset], "：")

    def test_a_sentence_without_a_clause_mark_is_left_alone(self):
        self.assertEqual(SPLIT.best_cut("这是一句没有任何分句标点的话" * 3, []), -1)

    def test_a_declared_term_is_not_cut_in_two(self):
        term = "待优化的过滤器数组"
        sentence = (
            f"{term}，条件树反复改写，代价模型只读不改，索引选择按可用项排序，整体逻辑清楚明白。"
        )
        offset = SPLIT.best_cut(sentence, [term])
        self.assertGreater(offset, len(term))


class FileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "ch1-test.md")

    def write(self, text: str) -> None:
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_only_the_cut_mark_changes(self):
        self.write(f"# 标题\n\n{LONG}\n")
        before = open(self.path, encoding="utf-8").read()
        rewritten, cuts = SPLIT.split_file(self.path, 40)
        self.assertGreater(cuts, 0)
        self.assertEqual(len(before), len(rewritten))
        changed = [(a, b) for a, b in zip(before, rewritten, strict=True) if a != b]
        self.assertEqual(len(changed), cuts)
        self.assertTrue(all(b == "。" and a in "，、；" for a, b in changed))

    def test_a_fence_and_a_table_are_not_touched(self):
        block = "```text\n" + LONG + "\n```\n\n| a | b |\n|---|---|\n| " + LONG + " | x |\n"
        self.write(block)
        rewritten, cuts = SPLIT.split_file(self.path, 40)
        self.assertEqual((rewritten, cuts), (block, 0))

    def test_a_list_item_is_not_a_block_this_tool_may_cut(self):
        self.assertFalse(SPLIT.rewritable(["- " + LONG]))
        self.assertTrue(SPLIT.rewritable([LONG]))


if __name__ == "__main__":
    unittest.main()
