#!/usr/bin/env python3
"""Reader-side helpers at their edges: no chapter, no section, no sources, no glossary."""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()


class ReaderEdgeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.reader = _fixture.load_module(self.root, "reader")
        self.config = self.reader.settings()

    def test_an_empty_sentence_is_not_a_summary(self):
        self.assertFalse(self.reader._is_summary("", self.config))

    def test_a_book_without_sources_still_judges_its_first_sentence(self):
        error = self.reader._config.ConfigError
        with mock.patch.object(self.reader._config, "source_suffixes",
                               side_effect=error("no sources")):
            self.assertTrue(self.reader._is_summary("先给结论。", self.config))

    def test_a_book_with_no_chapters_has_no_weakest_one(self):
        with mock.patch.object(self.reader._config, "chapter_files", return_value=[]):
            with self.assertRaises(self.reader._errors.ToolError):
                self.reader.chapter_target(None, True)

    def test_an_unknown_title_reads_the_whole_file(self):
        lines = ["# 第1章 测试", "", "正文。"]
        self.assertEqual(self.reader.chapter_block(lines, "第9章 不存在"), lines)

    def test_an_empty_section_name_matches_nothing(self):
        self.assertIsNone(self.reader.section_target(["# 第1章 测试"], "  "))

    def test_a_book_without_a_glossary_has_no_terms(self):
        absent = os.path.join(self.tmp.name, "absent-glossary.md")
        with mock.patch.object(self.reader._config, "glossary_path", return_value=absent):
            self.assertEqual(self.reader._glossary_terms(), [])

    def test_a_book_above_its_floor_reports_no_problem(self):
        rates = {key: 0.0 for key, _label in self.reader.METRICS}
        rows = [dict(rates, chapter="第1章", sections=1)]
        limits = {key: -1.0 for key, _label in self.reader.METRICS}
        self.assertEqual(self.reader.problems(rows, limits), [])


if __name__ == "__main__":
    unittest.main()
