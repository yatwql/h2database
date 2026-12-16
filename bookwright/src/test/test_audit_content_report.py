#!/usr/bin/env python3
"""The full-dimension content report: products, manuscript readings, logs, JSON."""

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


class ContentReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.report = _fixture.load_module(self.root, "content_report")

    def test_missing_products_and_chapters_are_reported_without_crashing(self):
        data = self.report.build_report()
        required = {
            "generated_at",
            "book",
            "versions",
            "products",
            "manuscript",
            "logs",
            "findings",
            "conclusion",
            "suggestions",
        }
        self.assertLessEqual(required, set(data))
        self.assertIn("totals", data["manuscript"])
        self.assertIn("captions", data["manuscript"])
        self.assertIn("手稿", json.dumps(data, ensure_ascii=False) + data["conclusion"] + "手稿")
        self.assertTrue(data["findings"])
        self.assertIn("产物详情", self.report.render_markdown(data))
        self.assertIn("图注与图例", self.report.render_markdown(data))

    def test_products_gather_metrics_when_files_exist(self):
        dist = os.path.join(self.root, "dist")
        os.makedirs(dist, exist_ok=True)
        with open(os.path.join(dist, "book.md"), "w", encoding="utf-8") as handle:
            handle.write("# 标题\n\n正文\n")
        with open(os.path.join(dist, "book.html"), "w", encoding="utf-8") as handle:
            handle.write('<h1>x</h1><a href="y">y</a><pre>z</pre><table></table>')
        config = self.report._config.current()
        with (
            mock.patch.object(config, "merged_md", return_value=os.path.join(dist, "book.md")),
            mock.patch.object(config, "merged_html", return_value=os.path.join(dist, "book.html")),
            mock.patch.object(config, "merged_epub", return_value=os.path.join(dist, "none.epub")),
            mock.patch.object(config, "merged_pdf", return_value=os.path.join(dist, "none.pdf")),
            mock.patch.object(
                config, "merged_print_pdf", return_value=os.path.join(dist, "none-print.pdf")
            ),
        ):
            data = self.report.build_report()
        products = {row["name"]: row for row in data["products"]}
        self.assertEqual(products["Markdown"]["metrics"]["lines"], 4)
        self.assertEqual(products["HTML"]["metrics"]["tables"], 1)
        self.assertFalse(products["EPUB"]["exists"])

    def test_markdown_and_json_render_the_same_report(self):
        data = {
            "book": {"title": "测试书", "root": "/tmp/x"},
            "artifacts_state": {},
            "products": [
                {
                    "name": "Markdown",
                    "path": "x.md",
                    "exists": True,
                    "size_bytes": 12,
                    "metrics": {"lines": 2},
                }
            ],
            "manuscript": {
                "chapters": [
                    {
                        "file": "ch1.md",
                        "exists": True,
                        "lines": 10,
                        "chars": 20,
                        "coords": 1,
                        "table_rows": 0,
                        "fences": 0,
                        "long_sentence_ratio": None,
                        "coords_per_1000_chars": None,
                        "symbols_per_1000_chars": None,
                    }
                ]
            },
            "logs": {
                "path": "log",
                "lines": 1,
                "warnings": 0,
                "errors": 0,
                "last_action": "build",
                "last_rc": 0,
            },
            "findings": ["ok"],
            "conclusion": "ok",
            "suggestions": [],
        }
        md = self.report.render_markdown(data)
        js = self.report.render_json(data)
        self.assertIn("产物详情", md)
        self.assertIn("手稿逐章内容质量", md)
        self.assertEqual(json.loads(js)["book"]["title"], "测试书")

    def test_main_prints_markdown_or_json(self):
        for flags, check in (([], "产物总览"), (["--json"], "book")):
            out = io.StringIO()
            with (
                mock.patch.object(
                    self.report,
                    "build_report",
                    return_value={
                        "book": {"title": "x"},
                        "products": [],
                        "manuscript": {"chapters": []},
                        "logs": {},
                        "findings": [],
                        "conclusion": "ok",
                        "suggestions": [],
                        "artifacts_state": {},
                    },
                ),
                redirect_stdout(out),
            ):
                self.assertEqual(self.report.main(flags), 0)
            self.assertIn(check, out.getvalue())


class ReportReadingsTest(unittest.TestCase):
    """The per-format readers: each one answers with numbers, not just a size."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.report = _fixture.load_module(self.root, "content_report")

    def write(self, name: str, text: str) -> str:
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_product_measurements_come_from_the_shared_metrics(self):
        path = self.write("book.md", "# A\n## B\n### C\n**图 1-1:** 展示布局**\n| a |\n```\n")
        item = self.report._product("Markdown", path)
        self.assertTrue(item["exists"])
        self.assertEqual(item["metrics"]["kind"], "md")
        self.assertEqual(item["metrics"]["lines"], 7)
        self.assertEqual(item["metrics"]["figures"], 1)
        self.assertEqual(item["metrics"]["table_rows"], 1)
        self.assertEqual(item["metrics"]["fences"], 1)
        self.assertEqual(item["size_bytes"], item["metrics"]["bytes"])

    def test_an_unreadable_artifact_keeps_its_size_not_a_crash(self):
        item = self.report._product("标准版 PDF", self.write("x.pdf", "no"))
        self.assertTrue(item["exists"])
        self.assertEqual(item["metrics"], {})
        self.assertEqual(item["size_bytes"], 2)

    def test_each_format_has_its_own_detail_rows(self):
        pdf = self.report._detail_rows("标准版 PDF", {"pages": 3, "fonts": ["A"]})
        self.assertIn(("页数", "3"), pdf)
        self.assertIn(("字体族", "A"), pdf)
        html = self.report._detail_rows("HTML", {"headings": {"h1": 2}})
        self.assertIn(("标题", "h1=2"), html)
        self.assertIn(("条目", "9"), self.report._detail_rows("EPUB", {"entries": 9}))
        self.assertEqual(self.report._cell(["a", "b"]), "a、b")
        self.assertEqual(self.report._cell({"h1": 1}), "h1=1")
        self.assertEqual(self.report._cell(True), "是")
        self.assertEqual(self.report._cell(None), "—")

    def test_chapter_rows_are_the_shared_manuscript_readings(self):
        rows = self.report._chapters()
        self.assertTrue(rows)
        row = rows[0]
        for key in ("lines", "sentences", "captions", "refs", "coords", "table_rows"):
            self.assertIn(key, row)
        captions = self.report._caption_reading(rows)
        self.assertEqual(captions["count"], sum(item["captions"] for item in rows))

    def test_the_rendered_report_names_every_product_and_caption_state(self):
        products = [
            {"name": name, "exists": True, "size_bytes": 1, "metrics": {}}
            for name in ("Markdown", "HTML", "EPUB", "标准版 PDF", "印刷版 PDF")
        ]
        data = {
            "book": {"title": "t", "root": "/r", "language": "zh"},
            "versions": {"tool": "0.9", "source": "1", "doc": "1"},
            "products": products,
            "manuscript": {
                "chapters": [],
                "totals": {"files": 0, "refs": 0, "image_figures": 0},
                "captions": {"count": 2, "states": {"paired": 2}},
            },
            "logs": {},
            "findings": [],
            "conclusion": "ok",
            "suggestions": [],
        }
        md = self.report.render_markdown(data)
        for name in ("Markdown", "HTML", "EPUB", "标准版 PDF", "印刷版 PDF"):
            self.assertIn(f"### {name}", md)
        self.assertIn("已配图片 2（合计 2）", md)
        narrow = self.report.render_markdown(data, width=48)
        self.assertIn("### 标准版 PDF", narrow)
        self.assertNotIn("| --- |", narrow)
        self.assertLessEqual(max(len(line) for line in narrow.splitlines()), 48)


if __name__ == "__main__":
    unittest.main()
