#!/usr/bin/env python3
"""Measurements that a quality comparison quotes: one manuscript, one artifact."""

from __future__ import annotations

import importlib
import json
import os
import tempfile
import unittest
import zipfile
from unittest import mock

import _fixture
from _cases import FixtureCase

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

SAMPLE = """# 第1章 示例

> **本章导读**：一段正文，见 `Widget.java:12` 与 `Widget.build(`。

## 1.1 小节

| 项目 | 值 |
| --- | --- |
| A | 1 |

```java
class A { int x = 1; }
```

**图 1-1: 展示结构**

- 一条列表
- 又一条

> 很短的说明。
"""


class ManuscriptMetricsTest(unittest.TestCase):
    def setUp(self):
        self.metrics = importlib.import_module("lib.metrics")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name: str, text: str) -> str:
        path = os.path.join(self.tmp.name, name)
        os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_caption_vague_suffix_and_missing_verb_are_counted(self):
        text = "# 第1章\n\n**图 1-1: 核心系统架构**\n\n**图 1-2: 随便一个标题**\n"
        row = self.metrics.manuscript(self.write("ch1.md", text))
        self.assertEqual(row["caption_no_verb"], 1)

    def test_one_file_counts_its_structure(self):
        row = self.metrics.manuscript(self.write("ch1.md", SAMPLE))
        self.assertEqual(row["fences"], 1)
        self.assertEqual(row["code_lines"], 1)
        self.assertEqual(row["table_rows"], 3)
        self.assertEqual(row["list_items"], 2)
        self.assertEqual(row["figures"], 1)
        self.assertGreaterEqual(row["coords"], 1)
        self.assertGreaterEqual(row["symbols"], 1)
        self.assertEqual(row["cjk"] > 0, True)

    def test_list_items_are_separate_paragraphs_not_one_long_block(self):
        items = "".join(f"- 第 {index} 条说明，包含足够的文字。\n" for index in range(30))
        row = self.metrics.manuscript(self.write("ch1.md", "# 第1章\n\n" + items))
        self.assertEqual(row["paragraphs"], 30)
        self.assertEqual(row["long_paragraphs"], 0)

    def test_chapters_are_measured_from_the_h1s(self):
        self.write("ch.md", SAMPLE.replace("# 第1章", "# 第7章"))
        tree = self.metrics.manuscript_tree(self.tmp.name)
        self.assertIn(7, tree["chapters"])
        self.assertGreater(tree["chapters"][7]["lines"], 0)

    def test_a_tree_sums_its_files(self):
        self.write("a/ch1.md", SAMPLE)
        self.write("b/ch2.md", SAMPLE.replace("# 第1章", "# 第2章"))
        tree = self.metrics.manuscript_tree(self.tmp.name)
        self.assertEqual(len(tree["files"]), 2)
        self.assertEqual(tree["totals"]["figures"], 2)
        self.assertEqual(sorted(tree["chapters"]), [1, 2])


class ArtifactMetricsTest(unittest.TestCase):
    def setUp(self):
        self.metrics = importlib.import_module("lib.metrics")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_markdown_is_measured_like_a_manuscript(self):
        path = os.path.join(self.tmp.name, "book.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(SAMPLE)
        row = self.metrics.artifact(path)
        self.assertEqual(row["kind"], "md")
        self.assertEqual(row["figures"], 1)

    def test_a_pdf_row_carries_the_prose_leading_the_report_prints(self):
        from pypdf import PdfWriter

        path = os.path.join(self.tmp.name, "row.pdf")
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        with open(path, "wb") as fh:
            writer.write(fh)
        row = self.metrics.artifact(path)
        self.assertIn("prose_pitch_ratio", row)
        self.assertEqual(row["prose_pitch_ratio"], 0.0)

    def test_html_counts_tables_and_anchors(self):
        path = os.path.join(self.tmp.name, "book.html")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                '<h1 id="a">标题</h1><h2 id="b">小节</h2><table><tr><td>1</td></tr></table>'
                '<a href="#a">目录</a>'
            )
        row = self.metrics.artifact(path)
        self.assertEqual(row["tables"], 1)
        self.assertEqual(row["anchors"], 2)
        self.assertEqual(row["toc_links"], 1)

    def test_epub_is_read_from_its_archive(self):
        path = os.path.join(self.tmp.name, "book.epub")
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(
                "content.opf", '<package><spine><itemref idref="a"/></spine></package>'
            )
            archive.writestr("a.xhtml", "<html><body><h1>标题</h1><p>正文</p></body></html>")
        row = self.metrics.artifact(path)
        self.assertEqual(row["xhtml"], 1)
        self.assertEqual(row["spine"], 1)

    def test_pdf_reports_pages_and_fonts(self):
        from pypdf import PdfWriter

        path = os.path.join(self.tmp.name, "book.pdf")
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        with open(path, "wb") as fh:
            writer.write(fh)
        row = self.metrics.artifact(path)
        self.assertEqual(row["pages"], 1)
        self.assertEqual(row["type3"], 0)

    def test_a_pdf_with_fonts_images_and_an_outline_reports_them(self):
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject, NameObject

        path = os.path.join(self.tmp.name, "rich.pdf")
        writer = PdfWriter()
        page = writer.add_blank_page(width=595, height=842)
        font = DictionaryObject({NameObject("/BaseFont"): NameObject("/ABCDEF+DejaVuSans")})
        image = DictionaryObject({NameObject("/Subtype"): NameObject("/Image")})
        form = DictionaryObject({NameObject("/Subtype"): NameObject("/Form")})
        page[NameObject("/Resources")] = DictionaryObject(
            {
                NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
                NameObject("/XObject"): DictionaryObject(
                    {NameObject("/Im1"): image, NameObject("/Im2"): image, NameObject("/Fm1"): form}
                ),
            }
        )
        parent = writer.add_outline_item(title="第1章", page_number=0)
        writer.add_outline_item(title="1.1 小节", page_number=0, parent=parent)
        with open(path, "wb") as fh:
            writer.write(fh)
        row = self.metrics.artifact(path)
        self.assertEqual(row["fonts"], ["DejaVuSans"])
        self.assertEqual(row["images"], 2)
        self.assertEqual(row["outline"], 2)

    def test_a_page_whose_text_cannot_be_extracted_counts_as_empty(self):
        import pypdf
        from pypdf import PdfWriter

        path = os.path.join(self.tmp.name, "broken-text.pdf")
        writer = PdfWriter()
        writer.add_blank_page(width=595, height=842)
        with open(path, "wb") as fh:
            writer.write(fh)
        with mock.patch.object(
            pypdf.PageObject, "extract_text", side_effect=RuntimeError("broken")
        ):
            row = self.metrics.artifact(path)
        self.assertEqual(row["chars"], 0)

    def test_an_unknown_extension_is_refused(self):
        path = os.path.join(self.tmp.name, "book.txt")
        open(path, "w", encoding="utf-8").close()
        with self.assertRaises(ValueError):
            self.metrics.artifact(path)


class CjkSpacingTest(unittest.TestCase):
    """The reading counts spaces between Chinese characters, nothing else."""

    def setUp(self):
        self.metrics = importlib.import_module("lib.metrics")

    def test_a_continuous_run_measures_zero(self):
        self.assertEqual(self.metrics.cjk_spacing(["连续的中文文本"]), 0.0)

    def test_every_gap_separated_is_a_ratio_of_one(self):
        self.assertEqual(self.metrics.cjk_spacing(["是 一 个 纯"]), 1.0)

    def test_spaces_away_from_chinese_do_not_count(self):
        # latin spacing is what both the file and the extractor really carry
        self.assertEqual(self.metrics.cjk_spacing(["H2 Database 与 MVStore"]), 0.0)

    def test_a_line_break_is_not_a_space_between_characters(self):
        self.assertEqual(self.metrics.cjk_spacing(["第一行中", "第二行文"]), 0.0)


class PipeRowTest(unittest.TestCase):
    """A whole table row counts once; a wrapped fragment is not a row of its own."""

    def setUp(self):
        self.mod = __import__("lib.metrics", fromlist=["_complete_rows"])

    def test_a_whole_row_is_counted(self):
        self.assertEqual(self.mod._complete_rows("| 甲 | 乙 | 丙 |"), 1)

    def test_a_wrapped_fragment_is_not(self):
        text = "优先队列排序  | | 类  | 方法\n| 甲 | 乙 | 丙 |"
        self.assertEqual(self.mod._complete_rows(text), 1)

    def test_a_line_without_pipes_at_both_ends_is_ignored(self):
        self.assertEqual(self.mod._complete_rows("a | b | c | d"), 0)


class ManuscriptEdgesTest(unittest.TestCase):
    """The last paragraph, the excerpt and the diagram a chapter may end with."""

    def setUp(self):
        self.metrics = importlib.import_module("lib.metrics")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def measure(self, text: str) -> dict:
        path = os.path.join(self.tmp.name, "ch1.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return self.metrics.manuscript(path)

    def test_a_paragraph_at_the_end_of_the_file_is_counted(self):
        row = self.measure("# 第1章 测试\n\n最后一段没有换行结尾。")
        self.assertGreaterEqual(row["paragraphs"], 1)

    def test_a_fence_with_a_citation_four_lines_above_is_an_excerpt(self):
        row = self.measure("# 第1章 测试\n\n见 `Widget.java:12`\n\n```java\nclass A {}\n```\n")
        self.assertEqual(row["excerpts"], 1)

    def test_a_fence_that_draws_a_box_is_a_diagram(self):
        row = self.measure("# 第1章 测试\n\n```text\n┌───┐\n│ a │\n└───┘\n```\n")
        self.assertEqual(row["diagram_blocks"], 1)

    def test_nested_and_sibling_sections_are_counted_as_thin(self):
        text = (
            "# 第1章 测试\n\n## 1.1 甲\n\n短。\n\n### 1.1.1 乙\n\n也短。\n\n## 1.2 丙\n\n还是短。\n"
        )
        self.assertGreaterEqual(self.measure(text)["thin_sections"], 1)

    def test_a_section_with_long_prose_is_not_thin(self):
        long_prose = "这是一段足够长的正文。" * 30
        text = f"# 第1章 测试\n\n## 1.1 甲\n\n{long_prose}\n\n## 1.2 乙\n\n短。\n"
        self.assertEqual(self.measure(text)["thin_sections"], 1)


class ThinSectionThresholdTest(FixtureCase):
    """How short a section counts as thin is configured, not compiled in."""

    # 84 字的正文：缺省 200 字算单薄，阈值调小之后同一段就不再算
    SECTION = "# 第1章 测试\n\n## 1.1 甲\n\n" + "这是一段正文。" * 12 + "\n"

    def set_thin_section_chars(self, value: int) -> None:
        """Write one number into the fixture book's `[toolchain]`."""
        rel = os.path.join("data", "config", "base.json")
        payload = json.loads(self.read(os.path.join(self.root, rel)))
        payload["toolchain"]["thin_section_chars"] = value
        self.write(rel, json.dumps(payload, ensure_ascii=False))

    def measure(self) -> int:
        _fixture.refresh_config(self.root)
        metrics = importlib.import_module("lib.metrics")
        path = self.write(os.path.join("data", "manuscript", "ch1-thin.md"), self.SECTION)
        return metrics.manuscript(path)["thin_sections"]

    def test_the_reading_moves_when_the_configured_length_moves(self):
        self.assertEqual(self.measure(), 1)
        self.set_thin_section_chars(50)
        self.assertEqual(self.measure(), 0)


class ArtifactTreeTest(unittest.TestCase):
    """The artifact directory may be absent, partial, or unwritable."""

    def setUp(self):
        self.metrics = importlib.import_module("lib.metrics")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_a_missing_directory_measures_nothing(self):
        self.assertEqual(self.metrics.artifact_tree(os.path.join(self.tmp.name, "absent")), {})

    def test_only_measurable_artifacts_are_read(self):
        with open(os.path.join(self.tmp.name, "book.md"), "w", encoding="utf-8") as fh:
            fh.write("# 标题\n\n正文。\n")
        with open(os.path.join(self.tmp.name, "notes.txt"), "w", encoding="utf-8") as fh:
            fh.write("nothing to measure\n")
        tree = self.metrics.artifact_tree(self.tmp.name)
        self.assertEqual(sorted(tree), ["book.md"])

    def test_a_measurement_that_cannot_be_written_says_so(self):
        blocker = os.path.join(self.tmp.name, "blocker")
        with open(blocker, "w", encoding="utf-8") as fh:
            fh.write("not a directory\n")
        self.assertFalse(self.metrics.dump({}, os.path.join(blocker, "out.json")))


if __name__ == "__main__":
    unittest.main()
