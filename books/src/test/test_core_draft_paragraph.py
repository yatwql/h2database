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

    def test_a_named_section_that_does_not_exist_is_a_usage_error(self):
        code, out = _fixture.run_inproc(
            self.root,
            "core/draft_paragraph.py",
            "--chapter",
            "ch1-test.md",
            "--section",
            "9.9 不存在",
        )
        self.assertEqual(code, 2)
        self.assertIn("not found", out)

    def test_a_chapter_without_sections_has_nothing_to_draft_for(self):
        with self.assertRaises(self.mod._errors.ToolError):
            self.mod.section_lines(
                ["# 第1章 测试\n", "\n", "正文。\n"], "ch1.md", "第1章 测试", None
            )

    def test_a_section_without_its_own_text_is_drafted_from_scratch(self):
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("# 第1章 测试\n\n## 1.1 小节\n\n## 1.2 小节\n\n正文。\n")
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod._llm, "complete", return_value=REPLY) as complete,
            redirect_stdout(buffer),
        ):
            code = self.mod.main(["--chapter", "ch1-test.md"])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        self.assertNotIn("现有文字", complete.call_args.args[0])

    def test_a_rejected_reply_is_reported_as_json_when_asked(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod._llm, "complete", return_value="没有出处的一句。"),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(["--chapter", "ch1-test.md", "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(buffer.getvalue().strip().splitlines()[-1])
        self.assertIsNone(payload["proposal"])

    def test_the_facts_count_a_package_once_per_mention(self):
        facts = self.mod.chapter_facts(["a.b.C 与 a.b.C"], "第1章")
        self.assertEqual((facts["pkgs"], facts["top"]), (1, "C"))

    def test_anchors_stop_at_the_limit(self):
        self.assertEqual(self.mod.anchors(["见 `A.java:1` 与 `B.java:2`"], limit=1), ["A.java:1"])

    def test_a_prose_only_chapter_has_no_default_section(self):
        self.assertEqual(self.mod._default_section(["正文，没有标题。"], "lead"), "")

    def test_a_summary_goes_to_the_section_the_language_pack_names(self):
        wanted = str((self.mod._config.language().get("sections") or {}).get("summary") or "小结")
        lines = ["# 第1章 测试", "", f"## 1.1 {wanted}", "", "正文。"]
        self.assertEqual(self.mod._default_section(lines, "summary"), f"1.1 {wanted}")

    def test_a_summary_without_its_section_falls_back_to_the_first_subsection(self):
        lines = ["# 第1章 测试", "", "## 1.1 甲", "", "正文。"]
        self.assertEqual(self.mod._default_section(lines, "summary"), "1.1 甲")

    def test_the_wanted_section_is_found_after_a_heading_that_does_not_match(self):
        lines = ["# 第1章 测试", "", "## 1.1 甲", "", "正文。", "", "## 1.2 小结", "", "小结。"]
        with mock.patch.object(
            self.mod._config, "language", return_value={"sections": {"summary": "小结"}}
        ):
            title = self.mod.section_lines(lines, "ch1.md", "第1章 测试", None, "summary")[1]
        self.assertEqual(title, "1.2 小结")

    def test_a_repeated_anchor_does_not_stop_the_scan(self):
        lines = ["见 `A.java:1` 与 `A.java:1`", "再 `B.java:2`"]
        self.assertEqual(self.mod.anchors(lines, limit=2), ["A.java:1", "B.java:2"])


if __name__ == "__main__":
    unittest.main()
