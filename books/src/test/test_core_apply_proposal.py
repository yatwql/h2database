#!/usr/bin/env python3
"""The proposal valve: contract, fact anchor and re-measurement decide what gets written."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

CHAPTER = """# 第1章 测试章节

## 1.1 小节

正文一段。

## 1.9 本章小结

小结一句话，见 `MVStore.java:10`。
"""

# Two chapters in one file, and only the first refers to its figure: measuring the wrong
# chapter is visible in the rate, which is what the MEASURE gate compares.
MULTI_CHAPTER = """# 第1章 前章

## 1.1 小节

小结。见图 1-1。

**图 1-1: 展示组件的连接方式**

# 第2章 后章

## 2.1 小节

正文一段。

**图 2-1: 展示组件的调用方向**
"""


class ApplyProposalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        with open(
            os.path.join(self.root, "data", "manuscript", "ch1-test.md"), "w", encoding="utf-8"
        ) as fh:
            fh.write(CHAPTER)
        self.mod = _fixture.load_module(self.root, "apply_proposal")

    def proposal(self, **fields) -> str:
        payload = {
            "task": "lead",
            "file": "ch1-test.md",
            "section": "1.9 本章小结",
            "text": "小结改成一句，见 `MVStore.java:10`。",
            "facts": {"pkgs": 1},
        }
        payload.update(fields)
        path = os.path.join(self.root, "data", "tmp", "proposal.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
        return path

    def run_main(self, *args: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def manuscript(self) -> str:
        with open(
            os.path.join(self.root, "data", "manuscript", "ch1-test.md"), encoding="utf-8"
        ) as fh:
            return fh.read()

    def test_a_proposal_with_an_anchor_is_applied(self):
        code, out = self.run_main(self.proposal())
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("小结改成一句", self.manuscript())
        self.assertTrue(
            os.path.isfile(os.path.join(self.root, "data", "tmp", "proposal-backup", "ch1-test.md"))
        )

    def test_a_dry_run_changes_nothing(self):
        code, out = self.run_main(self.proposal(), "--dry-run")
        self.assertEqual(code, 0, out[-300:])
        self.assertIn("MVStore.java:10", out)
        self.assertNotIn("小结改成一句", self.manuscript())

    def test_a_proposal_without_an_anchor_is_refused(self):
        code, out = self.run_main(self.proposal(text="小结改成一句，没有出处。"))
        self.assertEqual(code, 1)
        self.assertIn("fact anchor", out)
        self.assertNotIn("小结改成一句", self.manuscript())

    def test_a_proposal_that_breaks_the_contract_is_refused(self):
        code, out = self.run_main(self.proposal(text="短"))
        self.assertEqual(code, 1)
        self.assertIn("shorter", out)

    def test_a_proposal_outside_the_manuscript_is_refused(self):
        code, out = _fixture.run_inproc(
            self.root, "core/apply_proposal.py", self.proposal(file="../config/base.json")
        )
        self.assertEqual(code, 2)
        self.assertIn("not a manuscript file", out)

    def test_an_unknown_section_is_a_usage_error(self):
        code, out = _fixture.run_inproc(
            self.root, "core/apply_proposal.py", self.proposal(section="9.9 不存在")
        )
        self.assertEqual(code, 2)
        self.assertIn("not found", out)

    def test_a_missing_proposal_is_a_usage_error(self):
        code, out = _fixture.run_inproc(
            self.root, "core/apply_proposal.py", os.path.join(self.root, "data", "tmp", "nope.json")
        )
        self.assertEqual(code, 2)
        self.assertIn("no proposal at", out)

    def test_the_measured_chapter_is_the_one_that_owns_the_section(self):
        lines = MULTI_CHAPTER.splitlines()
        rates = self.mod.chapter_rates(lines, "2.1 小节")
        self.assertEqual(rates["chapter"], "第2章 后章")
        self.assertEqual(rates["figure_referenced_rate"], 0.0)

    def test_a_file_without_a_chapter_heading_is_measured_whole(self):
        rates = self.mod.chapter_rates(["## 1.1 小节", "", "正文一段。"], "1.1 小节")
        self.assertEqual(rates["chapter"], "")
        self.assertEqual(rates["sections"], 1)


class ProposalLoadEdgesTest(unittest.TestCase):
    """The proposal file's own errors, and the section that has no paragraph yet."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "apply_proposal")

    def write(self, text: str) -> str:
        path = os.path.join(self.root, "data", "tmp", "proposal.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_a_proposal_that_is_not_json_is_a_usage_error(self):
        with self.assertRaises(self.mod._errors.ToolError) as caught:
            self.mod.load(self.write("{not json"))
        self.assertIn("not valid JSON", str(caught.exception))

    def test_a_proposal_without_its_text_is_a_usage_error(self):
        path = self.write(json.dumps({"task": "lead", "file": "ch1-test.md"}))
        with self.assertRaises(self.mod._errors.ToolError) as caught:
            self.mod.load(path)
        self.assertIn("missing", str(caught.exception))

    def test_a_section_that_has_no_paragraph_yet_starts_at_its_body(self):
        lines = ["# 第1章 测试", "", "## 1.1 小节", "", "### 1.1.1 子节", ""]
        start, end = self.mod.paragraph_span(lines, "1.1 小节")
        self.assertEqual(start, end)

    def test_a_gated_rate_that_falls_is_named(self):
        key = self.mod.reader.GATED[0]
        before = dict.fromkeys(self.mod.reader.GATED, 50.0)
        after = dict(before, **{key: 10.0})
        dropped = self.mod.measure_drop(before, after)
        self.assertTrue(any("→" in item for item in dropped), dropped)

    def test_json_mode_reports_the_problems_it_refused(self):
        path = self.write(
            json.dumps(
                {
                    "task": "lead",
                    "file": "ch1-test.md",
                    "section": "1.1 小节",
                    "text": "小结改成一句，没有出处。",
                    "facts": {},
                }
            )
        )
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main([path, "--json"])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(code, 1)
        self.assertFalse(payload["applied"])
        self.assertTrue(payload["problems"])


if __name__ == "__main__":
    unittest.main()
