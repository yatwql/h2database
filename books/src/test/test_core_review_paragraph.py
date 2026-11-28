#!/usr/bin/env python3
"""Reviewing a section: findings need a quote from the text, and the manuscript stays put."""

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

QUOTE = "正文一段。"
FINDING = {"section": "1.1 小节", "quote": QUOTE,
           "reason": "断言没有解释", "evidence": "正文引用 `MVStore.java:10`"}


class ReviewParagraphTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "review_paragraph")
        self.manuscript = os.path.join(self.root, "data", "manuscript", "ch1-test.md")

    def review(self, *args: str, findings: list[dict] | None = None,
               reply: str = "") -> tuple[int, str]:
        body = reply or json.dumps(findings if findings is not None else [FINDING],
                                   ensure_ascii=False)
        buffer = io.StringIO()
        with mock.patch.object(self.mod._llm, "complete", return_value=body), \
                redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def reviews(self) -> list[str]:
        folder = os.path.join(self.root, "data", "tmp", "llm", "review")
        if not os.path.isdir(folder):
            return []
        return sorted(os.path.join(folder, name) for name in os.listdir(folder)
                      if name.endswith(".json"))

    def written(self) -> dict:
        files = self.reviews()
        self.assertEqual(len(files), 1, files)
        with open(files[0], encoding="utf-8") as fh:
            return json.load(fh)

    def test_a_quoted_finding_is_kept_and_written(self):
        code, out = self.review("--chapter", "ch1-test.md")
        self.assertEqual(code, 0, out[-300:])
        payload = self.written()
        self.assertEqual(payload["file"], "ch1-test.md")
        self.assertEqual(payload["findings"], [FINDING])
        self.assertEqual(payload["dropped"], 0)

    def test_a_finding_without_a_verbatim_quote_is_dropped(self):
        invented = {**FINDING, "quote": "这句话正文里没有。"}
        code, out = self.review("--chapter", "ch1-test.md",
                                findings=[FINDING, invented])
        self.assertEqual(code, 0, out[-300:])
        payload = self.written()
        self.assertEqual(payload["findings"], [FINDING])
        self.assertEqual(payload["dropped"], 1)

    def test_the_weakest_chapter_is_reviewed_when_asked(self):
        code, out = self.review("--weakest")
        self.assertEqual(code, 0, out[-300:])
        payload = self.written()
        self.assertIn(payload["file"], ("ch1-test.md", "ch2-test.md"))
        self.assertEqual([item["quote"] for item in payload["findings"]], [QUOTE])

    def test_json_output_carries_the_findings_and_the_file(self):
        buffer = io.StringIO()
        reply = json.dumps([FINDING], ensure_ascii=False)
        with mock.patch.object(self.mod._llm, "complete", return_value=reply), \
                redirect_stdout(buffer):
            code = self.mod.main(["--chapter", "ch1-test.md", "--json"])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["section"], "第1章 测试章节")
        self.assertEqual(payload["findings"], [FINDING])
        self.assertEqual(payload["dropped"], 0)
        self.assertTrue(os.path.isfile(payload["output"]))

    def test_the_manuscript_is_byte_identical_afterwards(self):
        before = _fixture.digest(self.manuscript)
        self.review("--chapter", "ch1-test.md")
        self.assertEqual(_fixture.digest(self.manuscript), before)

    def test_an_unreadable_reply_exits_one_and_writes_nothing(self):
        code, _out = self.review("--chapter", "ch1-test.md", reply="我说不准，也许可以更好。")
        self.assertEqual(code, 1)
        self.assertEqual(self.reviews(), [])

    def test_no_target_is_a_usage_error(self):
        code, out = _fixture.run_inproc(self.root, "core/review_paragraph.py")
        self.assertEqual(code, 2)
        self.assertIn("--chapter", out)


if __name__ == "__main__":
    unittest.main()
