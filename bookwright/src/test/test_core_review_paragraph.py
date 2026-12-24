#!/usr/bin/env python3
"""Reviewing a section: findings need a quote from the text, and the manuscript stays put."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

QUOTE = "正文一段。"
FINDING = {
    "section": "1.1 小节",
    "quote": QUOTE,
    "reason": "断言没有解释",
    "evidence": "正文引用 `MVStore.java:10`",
}

# One file, two chapters, the second measurably weaker: no opening sentence carries a
# conclusion and neither figure is referred to by the prose.
STRONG_CHAPTER = """# 第1章 强章节

## 1.1 小节

小结。见图 1-1。

**图 1-1: 展示组件的连接方式**

## 1.2 小节

小结。见图 1-2。

**图 1-2: 展示组件的调用方向**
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


class ReviewParagraphTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "review_paragraph")
        self.manuscript = os.path.join(self.root, "data", "manuscript", "ch1-test.md")

    def review(
        self, *args: str, findings: list[dict] | None = None, reply: str = ""
    ) -> tuple[int, str]:
        body = reply or json.dumps(
            findings if findings is not None else [FINDING], ensure_ascii=False
        )
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod._llm, "complete", return_value=body),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def reviews(self) -> list[str]:
        folder = os.path.join(self.root, "data", "tmp", "llm", "review")
        if not os.path.isdir(folder):
            return []
        return sorted(
            os.path.join(folder, name) for name in os.listdir(folder) if name.endswith(".json")
        )

    def written(self) -> dict:
        files = self.reviews()
        self.assertEqual(len(files), 1, files)
        with open(files[0], encoding="utf-8") as fh:
            return json.load(fh)

    def ledger(self) -> list[dict]:
        path = os.path.join(self.root, "data", "state", "llm-ledger.jsonl")
        with open(path, encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]

    def test_a_quoted_finding_is_kept_and_written(self):
        code, out = self.review("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        payload = self.written()
        self.assertEqual(payload["file"], "ch1-test.md")
        self.assertEqual(payload["findings"], [FINDING])
        self.assertEqual(payload["dropped"], 0)

    def test_a_finding_without_a_verbatim_quote_is_dropped(self):
        invented = {**FINDING, "quote": "这句话正文里没有。"}
        code, out = self.review("--chapter", "ch1-test.md", findings=[FINDING, invented])
        self.assertEqual(code, 0, out[-300:])
        payload = self.written()
        self.assertEqual(payload["findings"], [FINDING])
        self.assertEqual(payload["dropped"], 1)

    def test_a_quote_with_extra_whitespace_still_matches(self):
        spaced = {**FINDING, "quote": "正文一段。 详见第2章"}
        code, out = self.review("--chapter", "ch1-test.md", findings=[spaced])
        self.assertEqual(code, 0, out[-300:])
        self.assertEqual(self.written()["findings"], [spaced])

    def test_the_ledger_accepts_a_run_only_when_every_finding_verified(self):
        self.review("--chapter", "ch1-test.md")
        self.assertTrue(self.ledger()[-1]["accepted"])
        invented = {**FINDING, "quote": "这句话正文里没有。"}
        self.review("--chapter", "ch1-test.md", findings=[FINDING, invented])
        last = self.ledger()[-1]
        self.assertFalse(last["accepted"], last)
        self.assertIn("not in the chapter", " ".join(last["problems"]))

    def test_the_weakest_chapter_is_reviewed_when_asked(self):
        code, out = self.review("--weakest")
        self.assertEqual(code, 0, out[-300:])
        payload = self.written()
        self.assertIn(payload["file"], ("ch1-test.md", "ch2-test.md"))
        self.assertEqual([item["quote"] for item in payload["findings"]], [QUOTE])

    def test_a_named_section_is_reviewed_alone(self):
        finding = {**FINDING, "section": "1.9 本章小结", "quote": "小结。"}
        code, out = self.review(
            "--chapter", "ch1-test.md", "--section", "1.9 本章小结", findings=[finding]
        )
        self.assertEqual(code, 0, out[-300:])
        payload = self.written()
        self.assertEqual(payload["section"], "1.9 本章小结")
        self.assertEqual(payload["chapter"], "第1章 测试章节")
        self.assertEqual(payload["findings"], [finding])

    def test_an_object_reply_is_read_through_its_findings_key(self):
        reply = json.dumps({"findings": [FINDING]}, ensure_ascii=False)
        code, out = self.review("--chapter", "ch1-test.md", reply=reply)
        self.assertEqual(code, 0, out[-300:])
        self.assertEqual(self.written()["findings"], [FINDING])

    def test_json_output_carries_the_findings_and_the_file(self):
        buffer = io.StringIO()
        reply = json.dumps([FINDING], ensure_ascii=False)
        with (
            mock.patch.object(self.mod._llm, "complete", return_value=reply),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(["--chapter", "ch1-test.md", "--json"])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["section"], "第1章 测试章节")
        self.assertEqual(payload["findings"], [FINDING])
        self.assertEqual(payload["dropped"], 0)
        self.assertTrue(os.path.isfile(payload["output"]))

    def test_json_output_stays_a_json_object_when_the_reply_is_unusable(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod._llm, "complete", return_value="我说不准。"),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(["--chapter", "ch1-test.md", "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(buffer.getvalue())
        self.assertIsNone(payload["findings"])
        self.assertIn("findings", payload["reason"])

    def test_the_manuscript_is_byte_identical_afterwards(self):
        before = _fixture.digest(self.manuscript)
        code, out = self.review("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        self.assertEqual(_fixture.digest(self.manuscript), before)

    def test_an_unreadable_reply_exits_one_and_writes_nothing(self):
        code, _out = self.review("--chapter", "ch1-test.md", reply="我说不准，也许可以更好。")
        self.assertEqual(code, 1)
        self.assertEqual(self.reviews(), [])

    def test_a_missing_chapter_is_a_usage_error(self):
        code, out = _fixture.run_inproc(
            self.root, "core/review_paragraph.py", "--chapter", "ch9-missing.md"
        )
        self.assertEqual(code, 2)
        self.assertIn("no manuscript file", out)

    def test_a_chapter_outside_the_manuscript_is_refused(self):
        code, out = _fixture.run_inproc(
            self.root, "core/review_paragraph.py", "--chapter", "../config/base.json"
        )
        self.assertEqual(code, 2)
        self.assertIn("not a manuscript file", out)

    def test_no_target_is_a_usage_error(self):
        code, out = _fixture.run_inproc(self.root, "core/review_paragraph.py")
        self.assertEqual(code, 2)
        self.assertIn("--chapter", out)

    def test_a_chapter_and_a_weakest_chapter_together_are_refused(self):
        code, out = _fixture.run_inproc(
            self.root, "core/review_paragraph.py", "--chapter", "ch1-test.md", "--weakest"
        )
        self.assertEqual(code, 2)
        self.assertIn("not both", out)

    def test_an_array_without_a_finding_object_is_an_unusable_reply(self):
        code, _out = self.review("--chapter", "ch1-test.md", reply="[1, 2, 3]")
        self.assertEqual(code, 1)
        self.assertEqual(self.reviews(), [])
        last = self.ledger()[-1]
        self.assertFalse(last["accepted"], last)
        self.assertIn("finding objects", " ".join(last["problems"]))

    def test_an_empty_array_is_a_valid_review_with_no_findings(self):
        code, out = self.review("--chapter", "ch1-test.md", reply="[]")
        self.assertEqual(code, 0, out[-300:])
        self.assertEqual(self.written()["findings"], [])
        self.assertTrue(self.ledger()[-1]["accepted"])


class WeakestChapterTest(unittest.TestCase):
    """`--weakest` names a chapter, not merely the file that happens to hold it."""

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
        self.mod = _fixture.load_module(self.root, "review_paragraph")

    def test_the_review_lands_on_the_weak_chapter_of_the_picked_file(self):
        finding = {**FINDING, "section": "2.2 小节", "quote": "结论藏在第三个段落里。"}
        buffer = io.StringIO()
        with (
            mock.patch.object(
                self.mod._llm, "complete", return_value=json.dumps([finding], ensure_ascii=False)
            ),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(["--weakest", "--json"])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["file"], "ch1-test.md")
        self.assertEqual(payload["chapter"], "第2章 弱章节")
        self.assertEqual(payload["section"], "第2章 弱章节")
        self.assertEqual(payload["findings"], [finding])

    def test_a_section_of_the_second_chapter_is_reachable_by_name(self):
        finding = {**FINDING, "section": "2.2 小节", "quote": "结论藏在第三个段落里。"}
        buffer = io.StringIO()
        with (
            mock.patch.object(
                self.mod._llm, "complete", return_value=json.dumps([finding], ensure_ascii=False)
            ),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(["--chapter", "ch1-test.md", "--section", "2.2 小节", "--json"])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["chapter"], "第2章 弱章节")
        self.assertEqual(payload["findings"], [finding])

    def test_each_chapter_of_one_file_keeps_its_own_review(self):
        """Keyed on the file alone, the second chapter's review overwrote the first."""
        weak = {**FINDING, "section": "2.2 小节", "quote": "结论藏在第三个段落里。"}
        strong = {**FINDING, "section": "1.1 小节", "quote": "小结。见图 1-1。"}
        for args, finding in (
            (["--weakest", "--json"], weak),
            (["--chapter", "ch1-test.md", "--json"], strong),
        ):
            buffer = io.StringIO()
            with (
                mock.patch.object(
                    self.mod._llm,
                    "complete",
                    return_value=json.dumps([finding], ensure_ascii=False),
                ),
                redirect_stdout(buffer),
            ):
                code = self.mod.main(args)
            self.assertEqual(code, 0, buffer.getvalue()[-300:])
        folder = os.path.join(self.root, "data", "tmp", "llm", "review")
        self.assertEqual(
            sorted(os.listdir(folder)), ["ch1-test.第1章-强章节.json", "ch1-test.第2章-弱章节.json"]
        )

    def test_a_quote_from_a_sibling_chapter_is_dropped(self):
        sibling = {**FINDING, "section": "1.1 小节", "quote": "结论藏在第三个段落里。"}
        buffer = io.StringIO()
        with (
            mock.patch.object(
                self.mod._llm, "complete", return_value=json.dumps([sibling], ensure_ascii=False)
            ),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(["--chapter", "ch1-test.md", "--section", "1.1 小节", "--json"])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["chapter"], "第1章 强章节")
        self.assertEqual(payload["findings"], [])
        self.assertEqual(payload["dropped"], 1)


class LongChapterTest(unittest.TestCase):
    """A chapter longer than one prompt is cut, and a quote past the cut still verifies."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        body = "".join(
            f"第 {index} 段正文，用来把一节撑过单次评审的字数预算。\n\n" for index in range(400)
        )
        self.root = _fixture.build_book(
            self.tmp.name,
            extra={
                "data/manuscript/ch1-test.md": "# 第1章 长章节\n\n## 1.1 小节\n\n" + body,
            },
        )
        self.mod = _fixture.load_module(self.root, "review_paragraph")

    def test_the_text_is_cut_and_a_quote_past_the_cut_is_still_kept(self):
        finding = {**FINDING, "quote": "第 399 段正文，用来把一节撑过单次评审的字数预算。"}
        buffer = io.StringIO()
        with (
            mock.patch.object(
                self.mod._llm, "complete", return_value=json.dumps([finding], ensure_ascii=False)
            ),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(["--chapter", "ch1-test.md", "--json"])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["findings"], [finding])
        with open(payload["output"], encoding="utf-8") as fh:
            self.assertTrue(json.load(fh)["truncated"])


class ReviewHelperEdgesTest(unittest.TestCase):
    """A missing section, a chapter without a title, and a reply the model wrapped in prose."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "review_paragraph")

    def test_a_named_section_that_does_not_exist_is_a_usage_error(self):
        with self.assertRaises(self.mod._errors.ToolError):
            self.mod.target_text(
                "ch1-test.md", ["# 第1章 测试", "", "正文。"], "第1章 测试", "9.9 不存在"
            )

    def test_a_chapter_without_a_title_reads_the_whole_file(self):
        lines = ["## 1.1 小节", "", "正文。"]
        self.assertEqual(self.mod._chapter_bounds(lines, ""), (0, len(lines)))

    def test_a_malformed_array_is_skipped_for_the_next_one(self):
        reply = 'prose [not json] then [{"section": "1.1", "quote": "q"}]'
        self.assertEqual(len(self.mod.parse_findings(reply) or []), 1)

    def test_a_reply_that_is_not_findings_has_no_objects(self):
        self.assertIsNone(self.mod._finding_objects({"a": 1}))

    def test_an_unreadable_reply_is_asked_once_more_with_the_shape_reminder(self):
        asked: list[str] = []

        def ask(text: str) -> str:
            asked.append(text)
            return '美文' if len(asked) == 1 else '[{"section": "1.1", "quote": "正文一段。"}]'

        used, _reply, found, repaired = self.mod.findings_with_repair(ask, "原提示")
        self.assertTrue(repaired)
        self.assertEqual(len(asked), 2)
        self.assertEqual(used, "原提示" + self.mod.REPAIR_NOTE)
        self.assertEqual(len(found or []), 1)

    def test_a_second_unreadable_reply_stays_none(self):
        asked: list[str] = []
        used, _reply, found, repaired = self.mod.findings_with_repair(
            lambda text: asked.append(text) or "美文", "原提示"
        )
        self.assertEqual(len(asked), 2)
        self.assertTrue(repaired)
        self.assertEqual(used, "原提示" + self.mod.REPAIR_NOTE)
        self.assertIsNone(found)

    def test_a_provider_failure_is_recorded_and_reported(self):
        stderr = io.StringIO()
        with (
            mock.patch.object(
                self.mod._llm, "complete", side_effect=self.mod._llm.LLMError("down")
            ),
            mock.patch.object(self.mod._llm_contract, "record") as record,
            redirect_stdout(io.StringIO()),
            redirect_stderr(stderr),
        ):
            code = self.mod.main(["--chapter", "ch1-test.md"])
        self.assertEqual(code, 1)
        record.assert_called_once()
        self.assertIn("模型调用失败", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
