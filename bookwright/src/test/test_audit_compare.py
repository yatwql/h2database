#!/usr/bin/env python3
"""The comparison report: two states of one book, content and page, in numbers."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from unittest import mock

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
        # loading a module for this book rebinds the process config: put it back after
        config = __import__("lib._config", fromlist=["current"])
        previous = config.current()
        self.addCleanup(lambda: __import__("lib._config", fromlist=["reset"]).reset(previous))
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
        self.assertIn("页面尺寸 mm", text)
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
        self.assertIn("| 字节 | 1000 | 2000 |", text)

    def test_the_prose_leading_row_needs_the_measurement_to_carry_it(self):
        old = self.side(1000, 10)
        new = self.side(1200, 12)
        old["artifacts"] = {"a.pdf": {"kind": "pdf", "prose_pitch_ratio": 1.2}}
        new["artifacts"] = {"b.pdf": {"kind": "pdf", "prose_pitch_ratio": 1.45}}
        text = self.compare.report(old, new, {"old": "old"})
        self.assertIn("行距/字号（正文）", text)
        self.assertIn("| 1.2 | 1.45 |", text)

    def test_each_artifact_is_reported_in_groups(self):
        # a reader scans an artifact by group (scale, layout, text layer), not as one
        # flat list of thirty rows
        text = self.compare.report(self.side(1000, 10), self.side(1200, 12), {"old": "old"})
        for group in ("**规模**", "**页面与版心**", "**文本层**", "**字体**"):
            self.assertIn(group, text)
        old = self.side(1000, 10)
        new = self.side(1200, 12)
        old["artifacts"] = {"a.md": {"kind": "md", "bytes": 10, "wide_blocks": 3}}
        new["artifacts"] = {"b.md": {"kind": "md", "bytes": 20, "wide_blocks": 4}}
        text = self.compare.report(old, new, {"old": "old"})
        self.assertIn("**图示与代码宽度**", text)

    def test_the_text_layer_keeps_its_own_rows(self):
        # searchability is a property of the PDF, not of the page count: the report shows
        # the spacing ratio and the Type3 count next to each other
        old = self.side(1000, 10)
        new = self.side(1200, 12)
        old["artifacts"] = {"20260615.pdf": {"kind": "pdf", "cjk_spacing": 0.0, "type3": 5}}
        new["artifacts"] = {"h2-book.pdf": {"kind": "pdf", "cjk_spacing": 0.62, "type3": 0}}
        text = self.compare.report(old, new, {"old": "old"})
        self.assertIn("汉字间插空格比", text)
        self.assertIn("| 0.0 | 0.62 |", text)
        self.assertIn("| 5 | 0 | -100.0% |", text)

    def test_a_nested_measurement_is_rendered_compactly(self):
        # headings and outline depth arrive as dicts; a report that prints a Python dict
        # stops being a table
        old = self.side(1000, 10)
        new = self.side(1200, 12)
        old["artifacts"] = {"a.html": {"kind": "html", "headings": {"h1": 1, "h2": 2}}}
        new["artifacts"] = {"b.html": {"kind": "html", "headings": {"h1": 2, "h2": 3}}}
        text = self.compare.report(old, new, {"old": "old"})
        self.assertIn("h1:1, h2:2", text)

    def test_the_print_pdf_is_not_confused_with_the_standard_one(self):
        pairs = self.compare._artifact_pairs(
            {
                "20260615.pdf": {"kind": "pdf", "pages": 800},
                "print20260615.pdf": {"kind": "pdf", "pages": 700},
            },
            {
                "h2-book.pdf": {"kind": "pdf", "pages": 839},
                "h2-book-print.pdf": {"kind": "pdf", "pages": 778},
            },
        )
        labels = [label for label, _pair in pairs]
        self.assertEqual(labels, ["PDF", "PDF（印刷版）"])

    def test_an_unknown_snapshot_names_the_known_ones(self):
        with self.assertRaises(SystemExit) as caught:
            self.compare.snapshot_root("no-such-label", "manuscript")
        self.assertIn("no-such-label", str(caught.exception))

    def test_json_prints_the_two_sides(self):
        sides = [self.side(1000, 10), self.side(1200, 12)]
        buffer = io.StringIO()
        with (
            mock.patch.object(self.compare, "measure_side", side_effect=sides),
            redirect_stdout(buffer),
        ):
            code = self.compare.main(["--json"])
        self.assertEqual(code, 0)
        self.assertIn('"labels"', buffer.getvalue())

    def test_a_label_matching_the_snapshot_basename_resolves(self):
        path = self.compare.snapshot_root("2026-01-01", "manuscript")
        self.assertTrue(path.endswith(os.path.join("2026-01-01", "manuscript")))

    def test_the_snapshot_tree_is_the_one_the_configuration_names(self):
        """`[paths] snapshots` is a registered key: the report lists that tree alone."""
        policy_path = os.path.join(self.root, "data", "config", "base.json")
        with open(policy_path, encoding="utf-8") as handle:
            policy = json.load(handle)
        policy.setdefault("paths", {})["snapshots"] = "data/archive/snaps"
        with open(policy_path, "w", encoding="utf-8") as handle:
            json.dump(policy, handle)
        moved = os.path.join(self.root, "data", "archive", "snaps", "test-book", "2026-02-02")
        for kind in ("manuscript", "artifacts"):
            os.makedirs(os.path.join(moved, kind), exist_ok=True)
        compare = _fixture.load_module(self.root, "compare")
        self.assertEqual(sorted(compare._snapshot_paths()), ["test-book/2026-02-02"])
        self.assertTrue(compare.snapshot_root("2026-02-02", "manuscript").startswith(moved))

    def test_a_kind_no_snapshot_carries_is_an_error(self):
        empty = os.path.join(self.tmp.name, "empty-snapshot")
        os.makedirs(empty, exist_ok=True)
        with mock.patch.object(self.compare, "_snapshot_paths", return_value={"label": empty}):
            with self.assertRaises(SystemExit):
                self.compare._newest("manuscript")

    def test_two_values_that_are_not_numbers_move_without_a_delta(self):
        self.assertEqual(
            self.compare._row("语言", "Java", "Java 21"), "| 语言 | Java | Java 21 | — |"
        )

    def test_a_chapter_only_the_old_snapshot_has_is_marked(self):
        old = self.side(1000, 10)
        new = self.side(1200, 12)
        new["manuscript"]["chapters"] = {}
        text = self.compare.report(old, new, {"old": "old"})
        self.assertIn("旧稿独有", text)

    def test_the_human_report_is_printed_when_json_is_off(self):
        sides = [self.side(1000, 10), self.side(1200, 12)]
        buffer = io.StringIO()
        with (
            mock.patch.object(self.compare, "measure_side", side_effect=sides),
            redirect_stdout(buffer),
        ):
            code = self.compare.main([])
        self.assertEqual(code, 0)
        self.assertIn("逐章", buffer.getvalue())

    def test_a_side_without_a_readable_root_measures_nothing(self):
        self.assertEqual(self.compare.measure_side("/no/such/manuscript", "/no/such/artifacts"), {})

    def test_a_report_without_manuscript_totals_starts_at_the_artifacts(self):
        text = self.compare.report(
            {"manuscript": {"chapters": {1: {"lines": 1}}}},
            {"manuscript": {"chapters": {2: {"lines": 1}}}},
            {"old": "old"},
        )
        self.assertNotIn("手稿规模与结构", text)
        self.assertIn("逐章", text)

    def test_a_report_without_chapters_skips_the_chapter_section(self):
        old = self.side(1000, 10)
        new = self.side(1200, 12)
        old["manuscript"]["chapters"] = new["manuscript"]["chapters"] = {}
        text = self.compare.report(old, new, {"old": "old"})
        self.assertNotIn("## 4. 逐章", text)


class BatchTest(unittest.TestCase):
    """A batch of work, judged between the snapshot before it and the one after.

    The four readings are what a stretch of manuscript work moves while every baseline
    stays green, so the question is not `how does this compare to the record` but `how
    far did these two snapshots move it` — and the answer has to name an artifact a
    snapshot does not carry instead of reading it as zero.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        config = __import__("lib._config", fromlist=["current"])
        previous = config.current()
        self.addCleanup(lambda: __import__("lib._config", fromlist=["reset"]).reset(previous))
        self.compare = _fixture.load_module(self.root, "compare")

    def artifacts(self, label: str) -> str:
        folder = os.path.join(self.root, "data", "snapshots", "test-book", label, "artifacts")
        os.makedirs(folder, exist_ok=True)
        return folder

    def pdf(self, folder: str, name: str, pages: int) -> None:
        from pypdf import PdfWriter

        writer = PdfWriter()
        for _ in range(pages):
            writer.add_blank_page(width=595, height=842)
        with open(os.path.join(folder, name), "wb") as handle:
            writer.write(handle)

    def text_file(self, folder: str, name: str, body: str) -> None:
        with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
            handle.write(body)

    def epub(self, folder: str, name: str, body: str) -> None:
        with zipfile.ZipFile(os.path.join(folder, name), "w") as archive:
            archive.writestr("content.opf", "<package><spine/></package>")
            archive.writestr("text/chapter.xhtml", f"<html><body>{body}</body></html>")

    def two_snapshots(self) -> tuple[str, str]:
        before, after = self.artifacts("2026-01-01"), self.artifacts("2026-01-02")
        self.pdf(before, "book.pdf", 2)
        self.pdf(after, "book.pdf", 3)
        self.pdf(before, "book-print.pdf", 3)
        self.pdf(after, "book-print.pdf", 4)
        self.text_file(before, "book.html", "<p>甲</p>" * 10)
        self.text_file(after, "book.html", "<p>甲</p>" * 20)
        self.epub(before, "book.epub", "甲" * 10)
        self.epub(after, "book.epub", "甲" * 20)
        return before, after

    def test_a_batch_states_the_four_readings_two_snapshots_moved(self):
        self.two_snapshots()
        text = self.compare.batch_table("2026-01-01", "2026-01-02")
        self.assertIn("批次增量：2026-01-01 → 2026-01-02", text)
        self.assertIn("标准版页数：2 → 3", text)
        self.assertIn("印刷版页数：3 → 4", text)
        self.assertIn("HTML 字节：", text)
        self.assertIn("+100.0%", text)

    def test_an_artifact_a_snapshot_does_not_carry_is_named(self):
        before = self.artifacts("2026-01-01")
        after = self.artifacts("2026-01-02")
        self.text_file(before, "book.html", "<p>甲</p>")
        self.text_file(after, "book.html", "<p>甲</p>")
        self.pdf(after, "book.pdf", 2)
        text = self.compare.batch_table("2026-01-01", "2026-01-02")
        # a reading one snapshot lacks is named, not read as zero
        self.assertIn("HTML 字节：10 → 10", text)
        self.assertIn("标准版页数：2026-01-01 的快照里没有这项读数", text)
        self.assertIn("EPUB 字节：2026-01-01 的快照里没有这项读数", text)
        self.assertNotIn("标准版页数：0 → 2", text)

    def test_the_flag_prints_the_batch_and_writes_no_report(self):
        self.two_snapshots()
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.compare.main(["--between", "2026-01-01", "2026-01-02"])
        self.assertEqual(code, 0)
        self.assertIn("批次增量：", buffer.getvalue())

    def test_json_carries_the_four_readings(self):
        self.two_snapshots()
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.compare.main(["--between", "2026-01-01", "2026-01-02", "--json"])
        self.assertEqual(code, 0)
        batch = json.loads(buffer.getvalue())["batch"]
        self.assertEqual(batch["labels"], {"before": "2026-01-01", "after": "2026-01-02"})
        readings = {row["label"]: (row["before"], row["after"]) for row in batch["rows"]}
        self.assertEqual(sorted(readings), ["EPUB 字节", "HTML 字节", "印刷版页数", "标准版页数"])
        self.assertEqual(readings["标准版页数"], (2.0, 3.0))
        self.assertEqual(readings["印刷版页数"], (3.0, 4.0))
        self.assertEqual(batch["missing"], [])

    def test_the_table_is_rendered_from_that_structure(self):
        self.two_snapshots()
        batch = self.compare.batch_report("2026-01-01", "2026-01-02")
        text = self.compare.batch_table("2026-01-01", "2026-01-02")
        self.assertTrue(batch["rows"])
        for row in batch["rows"]:
            self.assertIn(
                f"{row['label']}：{row['before']:,.0f} → {row['after']:,.0f}（{row['change']}）",
                text,
            )

    def test_a_missing_reading_is_in_the_structure_it_is_printed_from(self):
        before = self.artifacts("2026-01-01")
        after = self.artifacts("2026-01-02")
        self.text_file(before, "book.html", "<p>甲</p>")
        self.text_file(after, "book.html", "<p>甲</p>")
        self.pdf(after, "book.pdf", 2)
        batch = self.compare.batch_report("2026-01-01", "2026-01-02")
        self.assertEqual(
            [item["label"] for item in batch["missing"]], ["标准版页数", "印刷版页数", "EPUB 字节"]
        )
        self.assertEqual(
            {item["label"]: item["snapshot"] for item in batch["missing"]},
            {"标准版页数": "2026-01-01", "印刷版页数": "2026-01-01", "EPUB 字节": "2026-01-01"},
        )
        text = self.compare.batch_table("2026-01-01", "2026-01-02")
        for item in batch["missing"]:
            self.assertIn(f"{item['label']}：{item['snapshot']} 的快照里没有这项读数", text)


if __name__ == "__main__":
    unittest.main()
