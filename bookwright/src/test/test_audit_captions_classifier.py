#!/usr/bin/env python3
"""Tests for the markdown parsers the audits rely on.

Fixtures are inline strings written to a temporary file so the tests never
depend on the current manuscript contents.
"""

import importlib
import unittest

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

_audit_captions = importlib.import_module("captions")


class TestCaptionClassifier(unittest.TestCase):
    threshold = _audit_captions.thresholds()["normal"]

    def classify(self, title: str) -> str | None:
        kind, _hint = _audit_captions._classify(title, self.threshold)
        return kind

    def test_verb_leading_caption_passes(self):
        self.assertIsNone(self.classify("展示 B-Tree 的页面分裂与根节点替换"))

    def test_short_caption_flagged(self):
        # Length is checked before the verb gate, so a 4-char noun phrase
        # reports TOO_SHORT rather than NO_VERB.
        self.assertEqual(self.classify("页面分裂"), "TOO_SHORT")

    def test_bare_noun_has_no_verb(self):
        self.assertEqual(self.classify("MVStore 架构"), "NO_VERB")

    def test_vague_suffix_flagged(self):
        # Trailing vague noun with a <=4-char prefix is flagged as VAGUE.
        self.assertEqual(self.classify("页面分裂过程"), "VAGUE")

    def test_qualified_suffix_passes(self):
        self.assertIsNone(self.classify("展示 MVStore 四层架构与写入路径对比"))


class TestCaptionLineShape(unittest.TestCase):
    """A caption line carries the caption and nothing else."""

    def test_a_caption_alone_has_no_trailing_text(self):
        self.assertEqual(_audit_captions.trailing_text("**图 6-84: 对比两种种子选择**"), "")

    def test_prose_after_the_closing_bold_is_trailing_text(self):
        # the shape rf-200 was filed for: the citation ended up on the caption's line,
        # where neither the caption checks nor the figure audits can see it
        line = "**图 6-84: 对比两种种子选择** 如图 6-85 所示。"
        self.assertEqual(_audit_captions.trailing_text(line), "如图 6-85 所示。")

    def test_a_parenthetical_annotation_belongs_to_the_caption(self):
        # 图 8-45 carries （字段与访问器见 …）: an annotation, not prose after the caption
        line = "**图 8-45: `PlanItem` 结构**（字段与访问器见 `PlanItem.java:19-38`）"
        self.assertEqual(_audit_captions.trailing_text(line), "")

    def test_prose_after_a_parenthetical_is_still_trailing(self):
        line = "**图 8-45: `PlanItem` 结构**（注释）如图 8-46 所示。"
        self.assertNotEqual(_audit_captions.trailing_text(line), "")

    def test_a_line_that_is_not_a_caption_has_no_trailing_text(self):
        self.assertEqual(_audit_captions.trailing_text("如图 6-84 所示。"), "")
        self.assertEqual(_audit_captions.trailing_text("## 6.7 小结"), "")


if __name__ == "__main__":
    unittest.main()
