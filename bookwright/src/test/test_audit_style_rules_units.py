#!/usr/bin/env python3
"""Style rules gate: terminology, spacing, headings, list punctuation."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = _fixture.BOOK_ROOT


class StyleRulesUnitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "style_rules")

    def doc(self, text: str) -> str:
        path = os.path.join(self.tmp.name, "doc.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def findings(self, text: str, rules: dict | None = None) -> list[dict]:
        settings = rules if rules is not None else {}
        with mock.patch.object(self.mod, "RULES", settings):
            return self.mod.check_file(self.doc(text))

    def test_clean_document_has_no_findings(self):
        rules = {
            "terminology": [],
            "banned_link_text": [],
            "heading": {},
            "cjk_latin_spacing": True,
        }
        self.assertEqual(
            self.findings("# 标题\n\n正文一段，中文与 English 之间留空格。\n", rules), []
        )

    def test_cjk_latin_spacing_is_reported(self):
        findings = self.findings(
            "# 标题\n\n使用 KVStore存储 的实现。\n", {"cjk_latin_spacing": True}
        )
        self.assertEqual(findings[0]["kind"], "CJK_SPACE")

    def test_terminology_synonyms_are_reported(self):
        rules = {"terminology": [["缓冲池", "缓冲区域"]]}
        findings = self.findings("# 标题\n\n缓冲池与缓冲区域并存。\n", rules)
        self.assertEqual(findings[0]["kind"], "TERM")

    def test_banned_link_text_is_reported(self):
        rules = {"banned_link_text": ["点这里"]}
        findings = self.findings("# 标题\n\n见[点这里](../x.md)。\n", rules)
        self.assertEqual(findings[0]["kind"], "LINK")

    def test_heading_rule_checks_trailing_punctuation(self):
        rules = {"heading": {"no_trailing_punctuation": True}}
        findings = self.findings("## 小节标题。\n", rules)
        self.assertEqual(findings[0]["kind"], "HEADING")

    def test_findings_have_a_stable_key(self):
        rules = {"terminology": [["缓冲池", "缓冲区域"]]}
        findings = self.findings("# 标题\n\n缓冲池与缓冲区域并存。\n", rules)
        key = self.mod._key(findings[0])
        self.assertIn("TERM", key)

    def test_baseline_round_trip(self):
        path = os.path.join(self.tmp.name, "baseline.json")
        with mock.patch.object(self.mod, "baseline_path", lambda: path):
            self.assertEqual(self.mod.load_baseline(), set())
            self.mod.save_baseline(
                [{"file": "a.md", "line": 1, "kind": "TERM", "detail": "mixed spellings"}]
            )
            self.assertTrue(self.mod.load_baseline())
            self.assertEqual(self.mod.baseline_path(), path)
            with open(path, encoding="utf-8") as handle:
                envelope = json.load(handle)
            self.assertEqual(envelope["gate"], "style_rules")
            self.assertEqual(envelope["kind"], "accepted")
            self.assertEqual(envelope["keyed_by"], "manuscript-path::rule::detail")

    def test_json_output_reports_findings(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(["--json"])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(code, 0)
        self.assertIn("findings", payload)


class AdjacentPunctuationTest(unittest.TestCase):
    """Two sentence marks in a row: not a typographic choice, so not a config one."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "style_rules")

    def findings(self, text: str) -> list[dict]:
        path = os.path.join(self.tmp.name, "doc.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        with mock.patch.object(self.mod, "RULES", {}):
            return self.mod.check_file(path)

    def test_a_colon_closed_by_a_full_stop_is_its_own_message(self):
        # a split that stopped halfway: the colon promised a clause and a full stop
        # closed the sentence without one, so this shape reads apart from a repetition
        found = self.findings("以下三类核心类：。（如图 1-1 所示）\n")
        self.assertEqual([item["kind"] for item in found], ["PUNCT"])
        self.assertIn("colon followed by a sentence-final mark", found[0]["detail"])

    def test_a_mark_written_twice_is_reported(self):
        found = self.findings("这段循环慢得离谱。。\n")
        self.assertIn("doubled sentence mark", found[0]["detail"])

    def test_a_comma_after_a_sentence_mark_is_reported(self):
        found = self.findings("先读到这时；，再往下看。\n")
        self.assertIn("comma right after a sentence mark", found[0]["detail"])

    def test_a_sentence_final_mark_followed_by_another_mark_is_reported(self):
        # 一句已经收尾，后面紧跟的顿逗、分号或另一句的收尾标记都是重写
        for text in (
            "这一节讲完了。，下一句从这里起。\n",
            "先记住这一条。；忘了就翻回去。\n",
            "这里只说一件事。！\n",
            "真的只有这一条吗。？\n",
        ):
            with self.subTest(text=text):
                found = self.findings(text)
                self.assertEqual([item["kind"] for item in found], ["PUNCT"])
                self.assertIn("sentence-final mark followed by another mark", found[0]["detail"])

    def test_an_ellipsis_written_twice_stays_legal(self):
        self.assertEqual(self.findings("停了一下……然后继续写入。\n"), [])

    def test_layout_lines_are_not_read_as_sentences(self):
        document = (
            "# 标题：。\n\n"
            "| 列甲 | 列乙：。 |\n| --- | --- |\n"
            "**图 1-1: 总览：。**\n\n"
            "```text\n示例：。\n```\n"
        )
        self.assertEqual(self.findings(document), [])


class StyleRulesCliTest(unittest.TestCase):
    """Bare-label headings, mixed list punctuation, baseline update and the exits."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "style_rules")

    def test_a_bare_label_heading_is_reported(self):
        found = self.mod._heading_findings(1, "注意", {"forbid_bare": ["注意"]})
        self.assertEqual(found, [("HEADING", "bare label heading: 注意")])

    def test_a_list_that_mixes_endings_is_one_finding(self):
        path = os.path.join(self.tmp.name, "ch1-test.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("# 第1章\n\n- 第一项。\n- 第二项\n\n- 甲。\n- 乙。\n")
        with mock.patch.dict(self.mod.RULES, {"list_punctuation": "consistent"}):
            kinds = [item["kind"] for item in self.mod.check_file(path)]
        self.assertIn("LIST", kinds)

    def test_a_mixed_list_that_ends_the_file_is_still_one_finding(self):
        path = os.path.join(self.tmp.name, "ch1-tail.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("# 第1章\n\n- 甲。\n- 乙")
        with mock.patch.dict(self.mod.RULES, {"list_punctuation": "consistent"}):
            found = [item for item in self.mod.check_file(path) if item["kind"] == "LIST"]
        self.assertEqual([item["detail"] for item in found], ["1 list(s) mix ending punctuation"])

    def test_updating_the_baseline_reports_the_path(self):
        path = os.path.join(self.tmp.name, "style-rules.json")
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "files", return_value=[]),
            mock.patch.object(self.mod, "save_baseline") as saved,
            mock.patch.object(self.mod, "baseline_path", lambda: path),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main(["--update-baseline"]), 0)
        saved.assert_called_once()
        self.assertIn("baseline updated", buffer.getvalue())

    def test_new_findings_are_listed_and_the_gate_exits_one(self):
        finding = {"file": "ch1-test.md", "line": 2, "kind": "TERM", "detail": "mixed"}
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "files", return_value=["ch1-test.md"]),
            mock.patch.object(self.mod, "check_file", return_value=[finding]),
            mock.patch.object(self.mod, "load_baseline", return_value=set()),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main([]), 1)
        self.assertIn("TERM", buffer.getvalue())

    def test_an_all_accepted_run_passes(self):
        finding = {"file": "ch1-test.md", "line": 2, "kind": "TERM", "detail": "mixed"}
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "files", return_value=["ch1-test.md"]),
            mock.patch.object(self.mod, "check_file", return_value=[finding]),
            mock.patch.object(self.mod, "load_baseline", return_value={self.mod._key(finding)}),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("风格规则通过", buffer.getvalue())


class ParagraphRangeTest(unittest.TestCase):
    """`min_paragraph_chars` is how a book says what a fragment looks like."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.module = _fixture.load_module(self.root, "style_rules")

    def rules(self, **overrides) -> dict:
        merged = dict(self.module.RULES)
        merged.update(overrides)
        return merged

    def test_a_short_paragraph_is_ignored_unless_the_book_sets_a_floor(self):
        with mock.patch.object(self.module, "RULES", self.rules(min_paragraph_chars=0)):
            self.assertEqual(self.module._paragraph_findings(["如图 1-1 所示。", ""]), [])

    def test_a_short_paragraph_is_reported_under_the_floor(self):
        with mock.patch.object(self.module, "RULES", self.rules(min_paragraph_chars=20)):
            problems = self.module._paragraph_findings(["如图 1-1 所示。", ""])
        self.assertEqual(len(problems), 1)
        self.assertIn("< 20", problems[0])

    def test_a_normal_paragraph_passes(self):
        with mock.patch.object(self.module, "RULES", self.rules(min_paragraph_chars=20)):
            self.assertEqual(
                self.module._paragraph_findings(["这一段有足够的长度，说明了一个完整的判断。", ""]),
                [],
            )


if __name__ == "__main__":
    unittest.main()
