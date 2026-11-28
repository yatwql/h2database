#!/usr/bin/env python3
"""Drafting a paragraph: facts go in, a proposal comes out, nothing touches the manuscript."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

# What a compliant draft looks like: a conclusion first, then one real anchor.
REPLY = "先给结论：这段实现的关键在这几行，见 `MVStore.java:10`。"

# Two chapters in one file, the second measurably weaker: a draft that works on the file's
# first chapter instead of the measured one shows up in both the section and the facts.
STRONG_CHAPTER = """# 第1章 强章节

## 1.1 小节

小结。见图 1-1。

**图 1-1: 展示组件的连接方式**
"""

WEAK_CHAPTER = """# 第2章 弱章节

## 2.1 小节

这一节从背景与动机缓缓讲起，读者读到第一句时还不知道这一节究竟要说明哪一件事，必须读到中段才明白。

**图 2-1: 展示组件的差异**

## 2.2 小节

这一节同样从一段冗长的背景开始铺陈，没有在第一句把结论交给读者，结论藏在第三个段落里。

**图 2-2: 展示组件的取舍**
"""

STEADY_CHAPTER = """# 第3章 稳定章节

## 3.1 小节

小结。见图 3-1。

**图 3-1: 展示组件的边界**
"""


class DraftParagraphTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "draft_paragraph")

    def draft(self, *args: str, reply: str = REPLY) -> tuple[int, str]:
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod._llm, "complete", return_value=reply),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def proposals(self) -> list[str]:
        folder = os.path.join(self.root, "data", "tmp", "llm")
        found = []
        for base, _dirs, names in os.walk(folder):
            found += [os.path.join(base, name) for name in names if name.endswith(".json")]
        return found

    def test_a_compliant_reply_becomes_a_proposal(self):
        code, out = self.draft("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        files = self.proposals()
        self.assertEqual(len(files), 1, files)
        with open(files[0], encoding="utf-8") as fh:
            proposal = json.load(fh)
        for field in ("task", "file", "section", "text", "facts"):
            self.assertIn(field, proposal)
        self.assertEqual(proposal["file"], "ch1-test.md")

    def test_the_manuscript_is_not_touched(self):
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "rb") as fh:
            before = fh.read()
        self.draft("--chapter", "ch1-test.md")
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), before)

    def test_an_invented_number_produces_no_proposal(self):
        code, out = self.draft(
            "--chapter", "ch1-test.md", reply="本章覆盖 9999 个包，见 `MVStore.java:10`。"
        )
        self.assertEqual(code, 1)
        self.assertIn("未通过契约", out)
        self.assertEqual(self.proposals(), [])

    def test_the_weakest_chapter_is_chosen_when_asked(self):
        code, out = self.draft("--weakest")
        self.assertEqual(code, 0, out[-300:])
        self.assertTrue(self.proposals())

    def test_no_target_is_a_usage_error(self):
        code, out = _fixture.run_inproc(self.root, "core/draft_paragraph.py")
        self.assertEqual(code, 2)
        self.assertIn("--chapter", out)


class MultiChapterDraftTest(unittest.TestCase):
    """A draft belongs to one chapter: the one that was measured, or the one a section names."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(
            self.tmp.name,
            extra={
                "data/manuscript/ch1-test.md": STRONG_CHAPTER + "\n" + WEAK_CHAPTER,
                "data/manuscript/ch2-test.md": STEADY_CHAPTER,
            },
        )
        self.mod = _fixture.load_module(self.root, "draft_paragraph")

    def draft(self, *args: str, reply: str = REPLY) -> dict:
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod._llm, "complete", return_value=reply),
            redirect_stdout(buffer),
        ):
            code = self.mod.main([*args, "--json"])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        with open(json.loads(buffer.getvalue())["proposal"], encoding="utf-8") as fh:
            return json.load(fh)

    def test_the_default_section_belongs_to_the_weakest_chapter(self):
        proposal = self.draft("--weakest")
        self.assertEqual(proposal["file"], "ch1-test.md")
        self.assertEqual(proposal["section"], "2.1 小节")
        self.assertEqual(proposal["facts"]["title"], "第2章 弱章节")
        self.assertEqual(proposal["facts"]["lines"], len(WEAK_CHAPTER.splitlines()))

    def test_a_named_section_brings_its_own_chapter(self):
        proposal = self.draft("--chapter", "ch1-test.md", "--section", "2.2 小节")
        self.assertEqual(proposal["section"], "2.2 小节")
        self.assertEqual(proposal["facts"]["title"], "第2章 弱章节")

    def test_a_missing_manuscript_is_a_usage_error(self):
        code, out = _fixture.run_inproc(
            self.root, "core/draft_paragraph.py", "--chapter", "ch9-missing.md"
        )
        self.assertEqual(code, 2)
        self.assertIn("no manuscript file", out)

    def test_a_chapter_outside_the_manuscript_is_refused(self):
        code, out = _fixture.run_inproc(
            self.root, "core/draft_paragraph.py", "--chapter", "../config/base.json"
        )
        self.assertEqual(code, 2)
        self.assertIn("not a manuscript file", out)

    def test_a_chapter_and_a_weakest_chapter_together_are_refused(self):
        code, out = _fixture.run_inproc(
            self.root, "core/draft_paragraph.py", "--chapter", "ch1-test.md", "--weakest"
        )
        self.assertEqual(code, 2)
        self.assertIn("not both", out)


if __name__ == "__main__":
    unittest.main()
