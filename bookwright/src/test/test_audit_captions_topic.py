#!/usr/bin/env python3
"""The caption/drawing topic check: a caption has to name what its own figure draws.

Fixtures are inline manuscripts written to a temporary file, so the tests never depend on
the book's current contents.
"""

import importlib
import tempfile
import unittest
from pathlib import Path

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

_audit_captions = importlib.import_module("captions")


def manuscript(*figures: tuple[str, str]) -> str:
    """One file: (caption, drawing) pairs, in order."""
    parts = ["# 第一章", ""]
    for number, (caption, drawing) in enumerate(figures, start=1):
        parts += [f"**图 1-{number}: {caption}**", "", "```text", drawing, "```", ""]
    return "\n".join(parts)


def topics(*figures: tuple[str, str]) -> list[str]:
    text = manuscript(*figures)
    with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as fh:
        fh.write(text)
        path = fh.name
    try:
        return [v.fig_id for v in _audit_captions.topic_violations(path, text.splitlines())]
    finally:
        Path(path).unlink()


def sectioned(*sections: tuple[str, list[tuple[str, str]]]) -> str:
    """One file: (heading, [(caption, drawing)]) per `###` section, in order."""
    parts = ["# 第一章", ""]
    number = 0
    for heading, figures in sections:
        parts += [heading, ""]
        for caption, drawing in figures:
            number += 1
            parts += [f"**图 1-{number}: {caption}**", "", "```text", drawing, "```", ""]
    return "\n".join(parts)


def flagged(text: str) -> list[str]:
    """The figures the topic check flags in one inline manuscript."""
    with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as fh:
        fh.write(text)
        path = fh.name
    try:
        return [v.fig_id for v in _audit_captions.topic_violations(path, text.splitlines())]
    finally:
        Path(path).unlink()


class TestTopicTokens(unittest.TestCase):
    def test_identifiers_are_whole_words(self):
        self.assertIn("mvstore.commit", _audit_captions.topic_tokens("MVStore.commit 的次序"))

    def test_connective_bigrams_are_not_topics(self):
        self.assertEqual(_audit_captions.topic_tokens("的和与"), set())


class TestCaptionTopic(unittest.TestCase):
    def test_caption_echoed_by_its_own_drawing_passes(self):
        self.assertEqual(
            topics(("页面分裂时的键提升", "分裂把中间键提升到父页\n兄弟页同步更新")), []
        )

    def test_caption_that_fits_the_neighbour_is_flagged(self):
        # The caption belongs to the first drawing; the pair is written one figure late.
        flagged_figs = topics(
            ("锁竞争与退避的次序", "锁竞争与退避的次序"),
            ("锁竞争与退避的次序", "空闲页回收与磁盘刷写"),
        )
        self.assertEqual(flagged_figs, ["1-2"])

    def test_caption_with_no_topic_words_is_left_alone(self):
        # Nothing to compare: a caption that is all connective words is not a topic claim.
        self.assertEqual(topics(("的与和及", "任意内容")), [])


class TestSectionHeading(unittest.TestCase):
    def test_the_heading_of_the_section_the_caption_sits_in(self):
        lines = [
            "## 1.1 上一节",
            "### 1.1.1 本小节",
            "**图 1-1: 展示本小节的图**",
        ]
        self.assertEqual(_audit_captions.section_heading(lines, 2), "1.1.1 本小节")

    def test_a_deeper_heading_belongs_to_the_section_above_it(self):
        lines = ["### 1.2.1 本小节", "#### 细节", "**图 1-1: 展示细节的图**"]
        self.assertEqual(_audit_captions.section_heading(lines, 2), "1.2.1 本小节")

    def test_a_caption_under_a_chapter_heading_has_no_section(self):
        lines = ["## 1.2 章内一级", "**图 1-1: 展示章内一斑的图**"]
        self.assertEqual(_audit_captions.section_heading(lines, 1), "")


class TestCaptionVersusSection(unittest.TestCase):
    """The heading is corroboration: it needs the neighbour evidence to fire."""

    def test_a_caption_its_own_drawing_echoes_but_the_wrong_drawing_fits_better(self):
        text = sectioned(
            (
                "### 1.1 空闲页回收",
                [
                    ("MVStore 提交次序", "MVStore 提交"),
                    ("页分裂的键提升", "MVStore 提交次序 的完整链路与兄弟页跟进"),
                ],
            )
        )
        # 图 1-1: its own body echoes half its words, the neighbour echoes all of them, and
        # the section it sits in is about neither — the heading is what breaks the tie.
        self.assertEqual(flagged(text), ["1-1"])

    def test_a_caption_the_section_names_steers_the_same_pair_the_other_way(self):
        text = sectioned(
            (
                "### 1.1 MVStore 提交次序",
                [
                    ("MVStore 提交次序", "MVStore 提交"),
                    ("页分裂的键提升", "MVStore 提交次序 的完整链路与兄弟页跟进"),
                ],
            )
        )
        self.assertEqual(flagged(text), [])

    def test_a_lone_heading_disagreement_is_not_enough(self):
        # Own body and heading both disagree, no neighbour echoes the caption: that is a
        # caption written in other words, not a caption on the wrong figure.
        text = sectioned(
            (
                "### 1.1 空闲页回收",
                [
                    ("锁竞争的退避次序", "空闲页回收与磁盘刷写"),
                    ("页分裂的键提升", "兄弟页跟进与父页更新"),
                ],
            )
        )
        self.assertEqual(flagged(text), [])


if __name__ == "__main__":
    unittest.main()
