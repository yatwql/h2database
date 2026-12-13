#!/usr/bin/env python3
"""The chapter KPI ledger: one row per chapter, every column from the reading that owns it.

A rich chapter and a thin one side by side, so both directions of the low mark and the
"shown but never judged" column can be stated against a book whose numbers are known.
"""

from __future__ import annotations

import importlib
import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

# A chapter that carries coordinates, a figure, four exercises, glossary terms defined in
# the paragraph that first names them, and long sentences.
RICH_CHAPTER = """# 第1章 示例总览

> **本章导读**: ACID 是指事务特性，MVStore 是指存储引擎，读者先看整体再看细节。

## 1.1 小节

正文一段，说明整体结构与阅读顺序，读者可以按小节顺序推进，每一节都给出源码位置与图示。

正文引用 `MVStore.java:10` 与 `MVStore.java:20` 两处坐标，也提到 `MVStore.bumpChunk()`。

**图 1-1: 展示组件 A 的连接方式**

## 1.9 延伸思考

**1. 🟢★ 练习一**

- 提示：看 §1.1

**2. 🟢★★ 练习二**

- 提示：看 §1.1

**3. 🔵★ 练习三**

- 提示：看 §1.1

**4. 🔵★★ 练习四**

- 提示：看 §1.1
"""

# A chapter with no coordinate, no figure, no exercise, glossary terms that nothing
# defines, and sentences short enough that the average would be far below the book's.
THIN_CHAPTER = """# 第2章 核心模块

## 2.1 小节

ACID 是事务特性。MVStore 是存储引擎。详见第1章。

## 2.9 延伸总结

小结一段。再看图。又一段。
"""

APPENDIX_CHAPTER = """# 附录 A：补充材料

## A.1 案例

案例正文一段，用来证明没有编号的章也在表里。
"""


class ChapterKpiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(
            self.tmp.name,
            extra={
                "data/manuscript/ch1-test.md": RICH_CHAPTER,
                "data/manuscript/ch2-test.md": THIN_CHAPTER,
            },
        )
        # loading the module for this book rebinds the process config: put it back after
        previous = importlib.import_module("lib._config").current()
        self.addCleanup(importlib.import_module("lib._config").reset, previous)
        self.kpi = _fixture.load_module(self.root, "chapter_kpi")

    def rows(self) -> list[dict]:
        from lib import reader

        blocks, measured = self.kpi.collect()
        return self.kpi.chapter_rows(blocks, measured, reader.settings())

    def row(self, rows: list[dict], title: str) -> dict:
        return next(row for row in rows if row["chapter"].startswith(title))

    def rewrite_book_toml_files(self, files: str) -> None:
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        start = text.index("files = [")
        end = text.index("]", start) + 1
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text[:start] + f"files = {files}" + text[end:])

    # -- every column is the reading that owns it -------------------------------------

    def test_the_two_densities_are_the_metrics_per_chapter_reading(self):
        from lib import metrics

        measured = metrics.manuscript_tree(os.path.join(self.root, "data", "manuscript"))
        row = self.row(self.rows(), "第1章")
        self.assertEqual(row["lines"], measured["chapters"][1]["lines"])
        self.assertEqual(
            row["coords_per_k"],
            round(measured["chapters"][1]["coords"] / measured["chapters"][1]["lines"] * 1000, 2),
        )
        self.assertEqual(
            row["figures_per_k"],
            round(measured["chapters"][1]["figures"] / measured["chapters"][1]["lines"] * 1000, 2),
        )

    def test_the_term_rate_is_the_reader_chapter_reading(self):
        from lib import _fsutil, reader

        lines = _fsutil.read_lines(
            os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        )
        rates = reader.measure_chapter("第1章 示例总览", lines, reader.settings())
        self.assertEqual(self.row(self.rows(), "第1章")["term_defined_rate"], rates["term_defined_rate"])

    def test_the_exercise_count_is_the_shared_exercise_shape(self):
        from lib import _fsutil, _mdutil

        text = _fsutil.read_text(os.path.join(self.root, "data", "manuscript", "ch1-test.md"))
        self.assertEqual(self.row(self.rows(), "第1章")["exercises"], len(_mdutil.EXERCISE_RE.findall(text)))

    def test_the_average_sentence_is_the_library_sentence_reading(self):
        from lib import _fsutil, _sentences

        text = _fsutil.read_text(os.path.join(self.root, "data", "manuscript", "ch2-test.md"))
        sentences = _sentences.prose_sentences(text)
        expected = round(sum(map(len, sentences)) / len(sentences), 1)
        self.assertEqual(self.row(self.rows(), "第2章")["avg_sentence"], expected)

    # -- the low mark, in both directions ----------------------------------------------

    def test_a_chapter_below_half_the_column_mean_is_marked(self):
        payload = self.kpi.report(self.rows())
        thin = self.row(payload["chapters"], "第2章")
        self.assertEqual(sorted(thin["low"]), ["coords_per_k", "exercises", "figures_per_k", "term_defined_rate"])

    def test_a_chapter_above_half_the_column_mean_carries_no_mark(self):
        payload = self.kpi.report(self.rows())
        rich = self.row(payload["chapters"], "第1章")
        self.assertEqual(rich["low"], [])

    def test_the_mark_is_half_of_each_columns_own_mean(self):
        payload = self.kpi.report(self.rows())
        for column in payload["judged"]:
            mean = payload["means"][column]
            for row in payload["chapters"]:
                if row[column] is None:
                    continue
                self.assertEqual(column in row["low"], row[column] < mean * self.kpi.LOW_RATIO)

    def test_the_rule_and_the_means_are_printed_under_the_table(self):
        text = self.kpi.table(self.kpi.report(self.rows()))
        self.assertIn("50%", text)
        self.assertIn(f"{self.kpi.LOW_RATIO:.0%}", text)
        self.assertIn("均值：", text)
        self.assertIn("↓", text)

    # -- the average sentence is shown and never judged --------------------------------

    def test_a_short_average_sentence_is_shown_but_never_marked(self):
        payload = self.kpi.report(self.rows())
        rich = self.row(payload["chapters"], "第1章")
        thin = self.row(payload["chapters"], "第2章")
        self.assertLess(thin["avg_sentence"] * 2, rich["avg_sentence"])
        self.assertNotIn("avg_sentence", payload["judged"])
        self.assertEqual(payload["display_only"], ["avg_sentence"])
        self.assertNotIn("avg_sentence", thin["low"])

    # -- every chapter, and a reading that does not cover one -------------------------

    def test_every_chapter_of_the_book_gets_a_row(self):
        with open(os.path.join(self.root, "data", "manuscript", "ch3-test.md"), "w", encoding="utf-8") as fh:
            fh.write(APPENDIX_CHAPTER)
        self.rewrite_book_toml_files('["cover.md", "ch1-test.md", "ch2-test.md", "ch3-test.md"]')
        payload = self.kpi.report(self.rows())
        titles = [row["chapter"] for row in payload["chapters"]]
        self.assertEqual(len(titles), 3)
        self.assertTrue(titles[2].startswith("附录 A"))

    def test_a_chapter_the_metrics_reading_does_not_number_keeps_empty_cells(self):
        with open(os.path.join(self.root, "data", "manuscript", "ch3-test.md"), "w", encoding="utf-8") as fh:
            fh.write(APPENDIX_CHAPTER)
        self.rewrite_book_toml_files('["cover.md", "ch1-test.md", "ch2-test.md", "ch3-test.md"]')
        payload = self.kpi.report(self.rows())
        appendix = payload["chapters"][2]
        self.assertIsNone(appendix["coords_per_k"])
        self.assertIsNone(appendix["figures_per_k"])
        # an appendix carries no exercise, which is a reading of zero rather than a gap
        self.assertEqual(appendix["low"], ["exercises"])
        self.assertIn("—", self.kpi.table(payload))

    # -- the command line --------------------------------------------------------------

    def test_json_carries_the_same_rows_the_rule_and_the_sources(self):
        code, output = _fixture.run_inproc(self.root, "chapter_kpi.py", "--json")
        self.assertEqual(code, 0, output)
        payload = json.loads(output)
        self.assertEqual(payload["low_ratio"], 0.5)
        self.assertEqual(payload["judged"], list(self.kpi.JUDGED))
        self.assertEqual(payload["display_only"], ["avg_sentence"])
        self.assertEqual(sorted(payload["sources"]), sorted(self.kpi.SOURCES))
        self.assertEqual([row["chapter"] for row in payload["chapters"]][:2], ["第1章 示例总览", "第2章 核心模块"])
        self.assertEqual(sorted(payload["means"]), sorted(self.kpi.JUDGED))
        self.assertEqual(len(payload["chapters"]), 2)

    def test_the_table_prints_every_column_and_every_source(self):
        code, output = _fixture.run_inproc(self.root, "chapter_kpi.py")
        self.assertEqual(code, 0, output)
        for _key, label in self.kpi.COLUMNS:
            self.assertIn(label, output)
        for line in output.splitlines():
            if line.startswith("来源："):
                self.assertIn(line.split("←")[1].strip(), self.kpi.SOURCES.values())

    def test_a_book_whose_chapters_all_look_thin_still_exits_zero(self):
        # both chapters are below the mean of the two: the report says so and judges nothing
        payload = self.kpi.report(
            [
                {**row, "coords_per_k": 0.0} if row["chapter"].startswith("第2章") else row
                for row in self.rows()
            ]
        )
        self.assertTrue(self.row(payload["chapters"], "第2章")["low"])
        code, output = _fixture.run_inproc(self.root, "chapter_kpi.py")
        self.assertEqual(code, 0, output)


if __name__ == "__main__":
    unittest.main()
