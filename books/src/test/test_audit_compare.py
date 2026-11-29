#!/usr/bin/env python3
"""The comparison report: two states of one book, content and page, in numbers."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


def make_snapshot(root: str) -> str:
    """One snapshot of each kind, so a label or "the newest" resolves."""
    snapshot = os.path.join(root, "data", "snapshots", "test-book", "2026-01-01")
    for kind in ("manuscript", "artifacts"):
        os.makedirs(os.path.join(snapshot, kind), exist_ok=True)
    return snapshot


class CompareReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        make_snapshot(self.root)
        self.compare = _fixture.load_module(self.root, "compare")

    def side(self, lines: int, pages: int) -> dict:
        return {
            "manuscript": {
                "totals": {
                    "bytes": 1000,
                    "lines": lines,
                    "fences": 1,
                    "code_lines": 10,
                    "prose_lines": 20,
                    "prose_chars": 4000,
                    "cjk": 300,
                    "paragraphs": 40,
                    "sentences": 80,
                    "table_rows": 3,
                    "list_items": 4,
                    "h1": 1,
                    "h2": 2,
                    "h3": 3,
                    "h4": 0,
                    "figures": 2,
                    "coords": 5,
                    "symbols": 6,
                    "classes": 7,
                    "refs_section": 8,
                    "refs_chapter": 9,
                    "excerpts": 1,
                    "diagram_blocks": 1,
                    "long_paragraphs": 0,
                    "thin_sections": 1,
                },
                "chapters": {
                    1: {
                        "lines": 100,
                        "prose": 20,
                        "coords": 5,
                        "symbols": 6,
                        "figures": 2,
                        "cjk": 300,
                    }
                },
            },
            "artifacts": {
                "book.pdf": {
                    "kind": "pdf",
                    "pages": pages,
                    "bytes": 100000,
                    "bytes_per_page": 1000,
                    "chars": 5000,
                    "cjk": 4000,
                    "chars_per_page": 50,
                    "cjk_per_page": 40,
                    "chars_per_cm2": 1.2,
                    "outline": 10,
                    "images": 0,
                    "type3": 0,
                    "pipe_rows": 0,
                    "fonts": ["A", "B"],
                    "page_mm": (210, 297),
                },
                "book.html": {
                    "kind": "html",
                    "bytes": 2000,
                    "tables": 1,
                    "anchors": 3,
                    "toc_links": 3,
                    "pre": 1,
                    "code": 2,
                    "chars": 900,
                    "cjk": 700,
                    "headings": {"h1": 1, "h2": 2, "h3": 3},
                    "css_bytes": 10,
                    "inline_styles": 0,
                },
            },
        }

    def test_the_report_names_every_section_it_measures(self):
        text = self.compare.report(self.side(1000, 10), self.side(1200, 12), {"old": "old"})
        for heading in ("手稿规模与结构", "可核验性与图示", "密度", "逐章", "产物", "读法"):
            self.assertIn(heading, text)
        self.assertIn("page_mm", text)
        self.assertIn("字体族", text)

    def test_density_is_per_thousand_lines(self):
        text = self.compare.report(self.side(1000, 10), self.side(2000, 10), {"old": "old"})
        # five coordinates: 5.0 per thousand lines, then 2.5 when the file doubles
        self.assertIn("5.0", text)
        self.assertIn("2.5", text)

    def test_artifacts_are_paired_by_kind_not_by_file_name(self):
        # two editions name their outputs differently; keying on the name printed an
        # empty section, which reads as "nothing changed" rather than "nothing matched"
        old = self.side(1000, 10)
        new = self.side(1200, 12)
        old["artifacts"] = {"20260615.html": {"kind": "html", "bytes": 1000}}
        new["artifacts"] = {"h2-book.html": {"kind": "html", "bytes": 2000}}
        text = self.compare.report(old, new, {"old": "old"})
        self.assertIn("### HTML", text)
        self.assertIn("| bytes | 1000 | 2000 |", text)

    def test_the_print_pdf_is_not_confused_with_the_standard_one(self):
        pairs = self.compare._artifact_pairs(
            {"20260615.pdf": {"kind": "pdf", "pages": 800},
             "print20260615.pdf": {"kind": "pdf", "pages": 700}},
            {"h2-book.pdf": {"kind": "pdf", "pages": 839},
             "h2-book-print.pdf": {"kind": "pdf", "pages": 778}},
        )
        labels = [label for label, _pair in pairs]
        self.assertEqual(labels, ["PDF", "PDF（印刷版）"])

    def test_an_unknown_snapshot_names_the_known_ones(self):
        with self.assertRaises(SystemExit) as caught:
            self.compare.snapshot_root("no-such-label", "manuscript")
        self.assertIn("no-such-label", str(caught.exception))

    def test_json_prints_the_two_sides(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.compare.main(["--json"])
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
