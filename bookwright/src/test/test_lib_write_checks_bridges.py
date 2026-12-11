#!/usr/bin/env python3
"""桥接句的词表按 `[clusters].min_figures` 生成，与写出这句话的命令共用一处定义。

判定侧（`audit/figure_clusters.py`）和写出侧（`manuscript/figures.py --derive`）问的是同一个
问题，本来的词表却是两份：判定只枚举三张、四张的说法，而图簇规则接受任意 ≥ `min_figures`
的张数，写出侧一律发「这 N 张图…」。这里钉住三件事——词表从配置的张数生成、计数词与量词
只有一个定义、写出侧在任何张数下都被判定读作桥接。
"""

from __future__ import annotations

import importlib
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

write_checks = importlib.import_module("lib.write_checks")


def cluster_lines(sentence: str) -> list[str]:
    """One chapter holding a bridge sentence and the first figure of the group it introduces."""
    return ["# 第一章", "", sentence, "", "**图 1-1: 展示三层结构**", ""]


def written_bridge(count: int) -> str:
    """The sentence `manuscript/figures.py` emits for a group of `count` figures."""
    return f"{write_checks.bridge_lead(count)}{write_checks.BRIDGE_VERB}三层结构：图 1-1。"


class TestBridgeHints(unittest.TestCase):
    def test_the_counted_hints_are_generated_from_the_configured_minimum(self):
        hints = write_checks.bridge_hints(5)
        for expected in (
            "以下五张图",
            "下面五张图",
            "五张图共同",
            "五张图分别",
            "这五张",
            "从五个视角",
        ):
            self.assertIn(expected, hints)
        # the minimum is what a cluster is measured against: a count below it is not a
        # cluster at all, so its counted forms are not generated
        self.assertNotIn("以下三张图", hints)
        self.assertNotIn("三张图共同", hints)

    def test_the_default_minimum_is_the_book_cluster_policy(self):
        with mock.patch.object(write_checks, "cluster_limits", return_value=(5, 40)):
            self.assertEqual(write_checks.bridge_hints(), write_checks.bridge_hints(5))
            self.assertIn("以下五张图", write_checks.bridge_hints())

    def test_the_count_word_and_the_unit_have_one_definition(self):
        self.assertEqual(
            [write_checks.bridge_count_word(n) for n in (3, 10, 12, 23, 100)],
            ["三", "十", "十二", "二十三", "100"],
        )
        self.assertEqual(write_checks.bridge_lead(4), "这四张图")
        self.assertEqual(write_checks.bridge_lead(11), "这十一张图")

    def test_every_count_the_cluster_rule_accepts_is_read_as_a_bridge(self):
        least = 3
        for count in range(least, 130):
            bridged, _hint = write_checks.has_bridge(cluster_lines(written_bridge(count)), 3, least)
            self.assertTrue(bridged, f"{count} 张图写出的话没有被读作桥接")

    def test_the_count_free_half_is_what_carries_a_count_past_the_generated_span(self):
        # 两百张图是列举，不是介绍一组图：词表不再为它造计数词，靠「张图共同」读它
        bridged, hint = write_checks.has_bridge(cluster_lines(written_bridge(200)), 3, 3)
        self.assertTrue(bridged)
        self.assertEqual(hint, "张图共同")

    def test_a_sentence_that_counts_below_the_minimum_is_still_read_where_it_names_the_set(self):
        # 「张图共同」 carries no count, so a five-figure bridge reads even under a
        # three-figure minimum — which is right: that group is a cluster as well
        self.assertTrue(write_checks.has_bridge(cluster_lines(written_bridge(5)), 3, 3)[0])


if __name__ == "__main__":
    unittest.main()
