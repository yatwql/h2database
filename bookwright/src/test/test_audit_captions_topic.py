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
        flagged = topics(
            ("锁竞争与退避的次序", "锁竞争与退避的次序"),
            ("锁竞争与退避的次序", "空闲页回收与磁盘刷写"),
        )
        self.assertEqual(flagged, ["1-2"])

    def test_caption_with_no_topic_words_is_left_alone(self):
        # Nothing to compare: a caption that is all connective words is not a topic claim.
        self.assertEqual(topics(("的与和及", "任意内容")), [])


if __name__ == "__main__":
    unittest.main()
