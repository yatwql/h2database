#!/usr/bin/env python3
"""Unit checks for cross-section claim matching in lib.book_claims."""

from __future__ import annotations

import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

from lib import book_claims  # noqa: E402


def _inventory(*units: dict) -> dict:
    return {"packages": {"demo": {"classes": list(units)}}}


def _unit(name: str, public: int) -> dict:
    api = [f"Entry{index}" for index in range(public)]
    return {
        "name": name,
        "kind": "type",
        "lines": 50,
        "public": True,
        "api": api,
        "public_methods": public,
    }


class ReaderMarkerTest(unittest.TestCase):
    def test_a_longform_marker_counts_as_a_reader_view_marker(self):
        self.assertIsNotNone(book_claims.READER_MARKER_RE.search("正文<!-- /longform:flows -->"))


class PublicProseClaimTest(unittest.TestCase):
    def _violations(self, text: str, inventory: dict) -> list[dict]:
        violations: list[dict] = []
        book_claims._check_public_prose([("ch1-demo.md", 1, text)], inventory, violations)
        return violations

    def test_list_aggregate_counts_are_not_attributed_to_the_previous_bullet(self):
        inventory = _inventory(_unit("batch", 0), _unit("BenchResults", 4))
        text = (
            "- **batch**（第1章）：第1章涉及的类型 `batch`。50 行、0 个公开入口。\n"
            "- **demo**（第1章）：第 1、2 章主责源码包。清单列出 11 个公开单元、58 个公开入口。\n"
            "- **BenchResults**（第2章）：第2章涉及的类型 `BenchResults`。32 行、4 个公开入口。\n"
            "\n本章范围内共 32 个公开入口，分布在 14 个类型或函数中。\n"
        )
        self.assertEqual(self._violations(text, inventory), [])

    def test_recent_unit_claim_in_the_next_sentence_is_still_checked(self):
        inventory = _inventory(_unit("batch", 0), _unit("BenchResults", 4))
        text = (
            "`batch`（`demo`，type）。50 行、58 个公开入口。\n`BenchResults` 的公开入口为 32 个。\n"
        )
        violations = self._violations(text, inventory)
        messages = [item["message"] for item in violations]
        self.assertTrue(any("batch" in message for message in messages), messages)
        self.assertTrue(any("BenchResults" in message for message in messages), messages)

    def test_nearest_unit_before_the_count_wins(self):
        inventory = _inventory(_unit("batch", 0), _unit("BenchResults", 4))
        text = "`batch` 与 `BenchResults` 共 4 个公开入口。\n"
        self.assertEqual(self._violations(text, inventory), [])

    def test_unit_name_inside_a_source_path_is_not_a_mention(self):
        inventory = _inventory(_unit("manuscript", 1), _unit("SourceDeclarations", 5))
        text = (
            "承载状态的核心类型包括 `SourceDeclarations`"
            "（`manuscript/figure_provenance.py:92`，88 行、5 个公开入口）。\n"
        )
        self.assertEqual(self._violations(text, inventory), [])

    def test_bare_unit_name_claim_is_still_checked(self):
        inventory = _inventory(_unit("manuscript", 1))
        text = "`manuscript` 有 5 个公开入口。\n"
        violations = self._violations(text, inventory)
        self.assertEqual([item["code"] for item in violations], ["unit-public-count"])


class FactCoordinateTest(unittest.TestCase):
    def _violations(self, text: str, root: str) -> list[dict]:
        inventory = {"root": root, "invariant_words": ["must"]}
        violations: list[dict] = []
        book_claims._check_fact_coordinates([("ch1-demo.md", 1, text)], inventory, violations)
        return violations

    def _root(self) -> tempfile.TemporaryDirectory:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = os.path.join(tmp.name, "tx.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "package bolt\n"
                "// 1\n"
                "func f() {\n"
                "\tif tx.ready == false {\n"
                "\t\treturn ErrClosed\n"
                "\t}\n"
                "\t// callers must close it\n"
                "}\n"
            )
        return tmp

    def test_condition_coordinate_must_land_on_the_if_line(self):
        tmp = self._root()
        good = "条件 `tx.ready == false`（见 `tx.go:4`）。"
        bad = "条件 `tx.ready == false`（见 `tx.go:5`）。"
        self.assertEqual(self._violations(good, tmp.name), [])
        violations = self._violations(bad, tmp.name)
        self.assertEqual([item["code"] for item in violations], ["fact-coordinate"])

    def test_invariant_coordinate_must_land_on_the_rule_word_line(self):
        tmp = self._root()
        good = "| 注释 | `callers must close it` | `tx.go:7` |"
        bad = "| 注释 | `callers must close it` | `tx.go:3` |"
        self.assertEqual(self._violations(good, tmp.name), [])
        violations = self._violations(bad, tmp.name)
        self.assertEqual([item["code"] for item in violations], ["fact-coordinate"])


class CrossSectionTemplateTest(unittest.TestCase):
    def test_plain_repeated_clause_is_counted_but_quoted_evidence_is_not(self):
        quoted = "「source comment repeated as evidence in two sections」"
        template = "这一句模板说明重复出现在多个小节中以示范模板句问题。"
        text = (
            f"## 1.1 第一节\n\n{quoted}\n\n{template}\n\n## 1.2 第二节\n\n{quoted}\n\n{template}\n"
        )
        self.assertEqual(book_claims.cross_section_template_lines(text), 1)

    def test_quoted_source_clause_with_internal_period_is_not_a_template_repeat(self):
        quote = '「Remove path if "-work" is not set. Otherwise keep path.」'
        text = (
            f"## 1.1 第一节\n\n- **约束注释**（`main.go:908`）：源码注释写明{quote}；该注释紧邻条件。\n\n"
            f"## 1.2 第二节\n\n- **依据**：`main.go:908`{quote}；\n"
        )
        self.assertEqual(book_claims.cross_section_template_lines(text), 0)

    def test_excerpt_lead_with_coordinate_is_not_a_template_repeat(self):
        lead = "以下摘录对应 `demo/file.go:40`，用于核对实现与职责摘要是否一致："
        text = f"## 1.1 第一节\n\n{lead}\n\n## 1.2 第二节\n\n{lead}\n"
        self.assertEqual(book_claims.cross_section_template_lines(text), 0)


if __name__ == "__main__":
    unittest.main()
