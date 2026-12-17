#!/usr/bin/env python3
"""The `BODY` reading: a caption has to share a word with the figure beside it."""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


class CaptionBodyTest(unittest.TestCase):
    """What counts as the figure's own words, and what does not."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "captions")

    def chapter(self, caption: str, body: str, picture: str = "") -> tuple[str, list[str]]:
        """One captioned drawing; `picture` is an asset path to name above the fence."""
        rows = "# 第1章 测试章节\n\n## 1.1 小节\n\n"
        rows += f"**图 1-1: {caption}**\n\n"
        if picture:
            rows += f"![{caption}]({picture})\n<!-- ascii-fallback -->\n\n"
        rows += f"```text\n{body}\n```\n"
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(rows)
        return path, rows.splitlines(keepends=True)

    def titles(self, caption: str, body: str) -> list[str]:
        path, lines = self.chapter(caption, body)
        return [item.title for item in self.mod.body_violations(path, lines)]

    def test_a_caption_naming_another_figure_is_reported(self):
        # 红：图注说存储层，图体画的是查询层，两者没有一个共同的实词
        found = self.titles("展示存储层的写入路径", "┌────────┐\n│ 查询   │\n└────────┘")
        self.assertEqual(found, ["展示存储层的写入路径"])

    def test_one_shared_word_is_enough(self):
        # 绿：只要图注点名了图体里的东西就算在说同一张图
        self.assertEqual(
            self.titles("展示存储层的写入路径", "┌────────┐\n│ 存储   │\n└────────┘"), []
        )

    def test_the_sketch_row_counts_as_the_figure_s_words(self):
        # `示意：` 行是图对自己的说明，读者在图下看得到，所以它能证明图注说的是这张图
        body = "<!-- 示意：存储层的写入路径 -->\n┌────────┐\n│ A      │\n└────────┘"
        self.assertEqual(self.titles("展示存储层的写入路径", body), [])

    def test_the_provenance_row_does_not_count(self):
        # `源：` 行只说出处；图注只和它对得上时正是 rf-332 那类错位（图注还没跟图一起搬）
        body = "<!-- 源：org/x/TransactionMap.java:10-20 -->\n┌────────┐\n│ A      │\n└────────┘"
        self.assertEqual(
            self.titles("展示 TransactionMap 的写入", body), ["展示 TransactionMap 的写入"]
        )

    def test_the_svg_text_counts_as_the_figure_s_words(self):
        # 图体的词还包括从围栏画出来的 SVG 里的 <text>
        asset = os.path.join(self.root, "data", "manuscript", "assets", "diagrams", "fig-1-1.svg")
        os.makedirs(os.path.dirname(asset), exist_ok=True)
        with open(asset, "w", encoding="utf-8") as fh:
            fh.write('<svg><text x="1">存储层</text></svg>')
        path, lines = self.chapter("展示存储层的写入路径", "│ A │", "assets/diagrams/fig-1-1.svg")
        self.assertEqual(self.mod.body_violations(path, lines), [])

    def test_the_leading_verb_is_not_a_word_to_match_on(self):
        # 「展示」是体例要求的动词，不是图注点名的对象：只靠它对上不算同一张图
        self.assertEqual(self.titles("展示存储层", "│ 展示 │"), ["展示存储层"])


class CaptionBodyBaselineTest(unittest.TestCase):
    """A recorded mismatch stays accepted; the next one does not get in under it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def test_the_baseline_exempts_only_the_figure_it_names(self):
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        text = (
            "# 第1章 测试章节\n\n## 1.1 小节\n\n"
            "**图 1-1: 展示存储层的写入路径**\n\n```text\n│ 查询 │\n```\n\n"
            "**图 1-2: 展示游标的移动过程**\n\n```text\n│ 隔离 │\n```\n"
        )
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        module = _fixture.load_module(self.root, "captions")
        recorded = [
            key
            for key in module._violation_keys(module.scan(module.thresholds()["normal"]))
            if key.endswith("::BODY")
        ]
        self.assertEqual(len(recorded), 2, recorded)
        accepted = f"ch1-test.md::{module.caption_identity('展示存储层的写入路径')}::BODY"
        self.assertIn(accepted, recorded)
        baseline = os.path.join(self.root, "data", "baselines", "captions.json")
        os.makedirs(os.path.dirname(baseline), exist_ok=True)
        with open(baseline, "w", encoding="utf-8") as fh:
            json.dump(
                {"schema": 1, "gate": "captions", "kind": "accepted", "accepted": [accepted]}, fh
            )
        code, out = _fixture.run_inproc(self.root, "captions.py")
        self.assertIn("图 1-2", out)
        self.assertNotIn("图 1-1", out)
        self.assertEqual(code, 0, out[-300:])


if __name__ == "__main__":
    unittest.main()
