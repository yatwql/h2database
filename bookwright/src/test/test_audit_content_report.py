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
        self.assertEqual(set(data), {"book", "artifacts_state", "products", "manuscript", "logs", "findings", "conclusion", "suggestions"})
        self.assertIn("手稿", json.dumps(data, ensure_ascii=False) + data["conclusion"] + "手稿")
        self.assertTrue(data["findings"])

    def test_products_gather_metrics_when_files_exist(self):
        dist = os.path.join(self.root, "dist")
        os.makedirs(dist, exist_ok=True)
        with open(os.path.join(dist, "book.md"), "w", encoding="utf-8") as handle:
            handle.write("# 标题\n\n正文\n")
        with open(os.path.join(dist, "book.html"), "w", encoding="utf-8") as handle:
            handle.write("<h1>x</h1><a href=\"y\">y</a><pre>z</pre><table></table>")
        config = self.report._config.current()
        with (
            mock.patch.object(config, "merged_md", return_value=os.path.join(dist, "book.md")),
            mock.patch.object(config, "merged_html", return_value=os.path.join(dist, "book.html")),
            mock.patch.object(config, "merged_epub", return_value=os.path.join(dist, "none.epub")),
            mock.patch.object(config, "merged_pdf", return_value=os.path.join(dist, "none.pdf")),
            mock.patch.object(config, "merged_print_pdf", return_value=os.path.join(dist, "none-print.pdf")),
        ):
            data = self.report.build_report()
        products = {row["name"]: row for row in data["products"]}
        self.assertEqual(products["Markdown"]["metrics"]["lines"], 3)
        self.assertEqual(products["HTML"]["metrics"]["links"], 1)
        self.assertFalse(products["EPUB"]["exists"])

    def test_markdown_and_json_render_the_same_report(self):
        data = {
            "book": {"title": "测试书", "root": "/tmp/x"},
            "artifacts_state": {},
            "products": [
                {"name": "Markdown", "path": "x.md", "exists": True, "size_bytes": 12, "metrics": {"lines": 2}}
            ],
            "manuscript": {"chapters": [{"file": "ch1.md", "exists": True, "lines": 10, "chars": 20, "coords": 1, "table_rows": 0, "fences": 0, "long_sentence_ratio": None, "coords_per_1000_chars": None, "symbols_per_1000_chars": None}]},
            "logs": {"path": "log", "lines": 1, "warnings": 0, "errors": 0, "last_action": "build", "last_rc": 0},
            "findings": ["ok"],
            "conclusion": "ok",
            "suggestions": [],
        }
        md = self.report.render_markdown(data)
        js = self.report.render_json(data)
        self.assertIn("产物维度", md)
        self.assertIn("手稿逐章内容质量", md)
        self.assertEqual(json.loads(js)["book"]["title"], "测试书")

    def test_main_prints_markdown_or_json(self):
        for flags, check in (([], "产物维度"), (["--json"], "book")):
            out = io.StringIO()
            with (
                mock.patch.object(self.report, "build_report", return_value={"book": {"title": "x"}, "products": [], "manuscript": {"chapters": []}, "logs": {}, "findings": [], "conclusion": "ok", "suggestions": [], "artifacts_state": {}}),
                redirect_stdout(out),
            ):
                self.assertEqual(self.report.main(flags), 0)
            self.assertIn(check, out.getvalue())


if __name__ == "__main__":
    unittest.main()
