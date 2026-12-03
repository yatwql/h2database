#!/usr/bin/env python3
"""Identity facts: the tokens a page may use instead of copying a version by hand."""

from __future__ import annotations

import importlib
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()


class TemplateTokensTest(unittest.TestCase):
    """Whole paragraphs the book keeps in `templates.toml [tokens]`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.facts = _fixture.load_module(self.root, "_facts")

    def write_tokens(self, body: str) -> None:
        path = os.path.join(self.root, "data", "templates", "templates.toml")
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\n[tokens]\n" + body)

    def test_the_tool_names_come_from_the_version_module(self):
        self.write_tokens('ack = "由 {tool}（{tool_zh}）产出。"\n')
        resolved = self.facts.template_facts()
        self.assertIn("bookwright", resolved["ack"])
        self.assertIn("源码分析成书工具", resolved["ack"])

    def test_a_broken_placeholder_leaves_the_text_visible(self):
        self.write_tokens('ack = "由 {nope} 产出。"\n')
        self.assertEqual(self.facts.template_facts()["ack"], "由 {nope} 产出。")

    def test_a_non_string_entry_is_skipped(self):
        self.write_tokens('ack = 42\n')
        self.assertEqual(self.facts.template_facts(), {})

    def test_no_tokens_table_means_no_template_facts(self):
        self.assertEqual(self.facts.template_facts(), {})

    def test_the_manuscript_token_is_filled_from_the_template(self):
        self.write_tokens('ack = "由 {tool} 产出。"\n')
        self.assertEqual(self.facts.fill("前{{ack}}后"), "前由 bookwright 产出。后")


class FactsTest(unittest.TestCase):
    def setUp(self):
        self.facts = importlib.import_module("lib._facts")

    def test_a_token_becomes_the_configured_value(self):
        filled = self.facts.fill(
            "H2 {{source_version}} · v{{book_version}}",
            {"source_version": "2.5.259-SNAPSHOT", "book_version": "6.6"},
        )
        self.assertEqual(filled, "H2 2.5.259-SNAPSHOT · v6.6")

    def test_an_unknown_token_stays_visible(self):
        # blanking it would hide the mistake; leaving it makes the gate report it
        self.assertEqual(self.facts.fill("{{nope}}", {}), "{{nope}}")

    def test_a_known_token_without_a_value_stays_visible(self):
        self.assertEqual(self.facts.fill("{{book_date}}", {"book_date": ""}), "{{book_date}}")

    def test_remaining_lists_each_token_once(self):
        self.assertEqual(self.facts.remaining("{{a}} {{b}} {{a}}"), ["a", "b"])

    def test_the_measured_counts_come_from_the_build(self):
        # `cover.py` measures them into dist/; the manuscript keeps only the tokens
        measured = {"book_lines": "1,234", "book_figures": "7", "book_refs": "89"}
        with mock.patch.object(self.facts, "measurement_facts", return_value=measured):
            self.assertEqual(
                self.facts.fill("{{book_lines}} 行 · {{book_figures}} 幅 · {{book_refs}} 处"),
                "1,234 行 · 7 幅 · 89 处",
            )

    def test_the_supplied_facts_win_over_the_measured_ones(self):
        with mock.patch.object(self.facts, "measurement_facts", return_value={"book_lines": "1"}):
            self.assertEqual(self.facts.fill("{{book_lines}}", {"book_lines": "2"}), "2")

    def test_an_unreadable_measurement_file_measures_nothing(self):
        with mock.patch.object(self.facts._fsutil, "read_text", return_value="{not json"):
            self.assertEqual(self.facts.measurement_facts(), {})

    def test_the_facts_read_the_configuration_and_the_digest(self):
        with (
            mock.patch.object(self.facts._config, "VERSION", "9.9"),
            mock.patch.object(
                self.facts._source_state, "source_version", return_value="1.2.3-SNAPSHOT"
            ),
            mock.patch.object(self.facts._config, "book_updated", return_value="2026-01-01"),
        ):
            facts = self.facts.version_facts()
        self.assertEqual(facts["book_version"], "9.9")
        self.assertEqual(facts["book_date"], "2026-01-01")
        self.assertEqual(facts["source_version"], "1.2.3-SNAPSHOT")


class ContentsBlockTest(unittest.TestCase):
    """The preface table: labels and titles from the H1s, descriptions from config."""

    def setUp(self):
        import tempfile

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.facts = _fixture.load_module(self.root, "_facts")
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write('\n[chapters.blurbs]\n"1" = "第一章的说明"\n"2" = "第二章的说明"\n')

    def test_rows_follow_the_manuscript_headings(self):
        rows = self.facts.contents_rows()
        self.assertEqual([row[1] for row in rows], ["第1章", "第2章"])
        self.assertEqual([row[0] for row in rows], ["1", "2"])

    def test_the_block_counts_and_tabulates(self):
        block = self.facts.contents_block()
        self.assertIn("本书共 2 章 + 0 附录", block)
        self.assertIn("| 第1章 | 测试章节 | 第一章的说明 |", block)
        self.assertTrue(block.startswith(self.facts.CONTENTS_BEGIN))

    def test_a_missing_description_leaves_the_cell_empty(self):
        block = self.facts.contents_block()
        self.assertIn("| 第2章 | 测试章节 | 第二章的说明 |", block)

    def test_the_block_is_replaced_in_place(self):
        text = f"前言\n{self.facts.CONTENTS_BEGIN}\nold\n{self.facts.CONTENTS_END}\n后记\n"
        out = self.facts.replace_contents(text)
        self.assertNotIn("old", out)
        self.assertIn("本书共 2 章", out)
        self.assertTrue(out.startswith("前言\n"))
        self.assertTrue(out.endswith("\n后记\n"))

    def test_text_without_markers_is_untouched(self):
        self.assertEqual(self.facts.replace_contents("无块"), "无块")

    def test_an_appendix_heading_becomes_its_own_row(self):
        path = os.path.join(self.root, "data", "manuscript", "back", "appendix-a.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("# 附录 A：术语表\n")
        self.assertEqual(self.facts.contents_rows()[-1], ("A", "附录 A", "术语表"))


if __name__ == "__main__":
    unittest.main()
