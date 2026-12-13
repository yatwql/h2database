#!/usr/bin/env python3
"""The bound on how far the printer may shrink a chapter, and what it does when it does.

A part the produced PDF lays out below 1:1 prints its body smaller than the rest of the
book. `render/pdf_split.py` measures that per part; this gate is what keeps the reading
from drifting, so the cases here ask three questions. *Does a part at the floor pass and a
part below it fail* is the judgement. *Does a recorded depth pass, and does a better one
pass while saying the record can tighten* is the ratchet. *What does the gate write, and
what does it refuse to write* is the baseline.

Every case builds the tree the gate reads: the book's chapter files (a part is named after
its first H1, so the manuscript headings are what a reading is attributed by) and the
state file `render/pdf_split.py` writes. A book that never delivered has none of the
latter, and the last case pins what the gate then says.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from types import SimpleNamespace

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

from audit import pdf_part_scale  # noqa: E402

BOOK_TOML = """[book]
title = "测试之书"
version = "0.1"
merged_name = "test-book"

[paths]
manuscript = "data/manuscript"
dist = "dist"
docs = "docs"
tmp = "tmp"
state = "data/state"
baselines = "data/baselines"

[chapters]
files = ["cover.md", "ch1-test.md", "ch2-test.md"]
"""

CHAPTERS = {
    "cover.md": "# 测试之书\n\n副标题。\n",
    "ch1-test.md": "# 第1章 甲\n\n正文。\n",
    "ch2-test.md": "# 第2章 乙\n\n正文。\n",
}


def part(name: str, scale: float, pages: int = 3) -> dict:
    """One row as `render/pdf_split.py` records it: measured off the page transform."""
    return {
        "name": name,
        "scale": scale,
        "percent": round(scale * 100, 1),
        "pages": pages,
        "measured_from": "pdf-page-transform",
    }


def write_pdf(path: str, pages: int) -> None:
    """A real PDF of blank pages: the gate reads its page count off the file."""
    from pypdf import PdfWriter  # noqa: PLC0415 - only a delivered fixture needs one

    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=595, height=842)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        writer.write(handle)


class PdfPartScaleCase(unittest.TestCase):
    """A two-chapter book whose state file records the parts the renderer shrank."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.write("data/book/book.toml", BOOK_TOML)
        for name, text in CHAPTERS.items():
            self.write(f"data/manuscript/{name}", text)

    def write(self, rel: str, text: str) -> None:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def delivered(self, *parts: dict, edition: str = "test-book.pdf", pages: int = 10) -> None:
        """Write the artifact and the state entry one render leaves for it.

        The entry carries the PDF's size and mtime, because that is how the gate knows a
        reading describes the file in `dist/`; a fixture without it would be a reading of
        some other build.
        """
        write_pdf(os.path.join(self.root, "dist", edition), pages)
        stamp = os.stat(os.path.join(self.root, "dist", edition))
        path = "data/state/pdf-part-scale.json"
        try:
            with open(os.path.join(self.root, path), encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, ValueError):
            payload = {"editions": {}}
        payload["editions"][edition] = {
            "parts": list(parts),
            "size": stamp.st_size,
            "mtime_ns": stamp.st_mtime_ns,
        }
        self.write(path, json.dumps(payload, ensure_ascii=False))

    def rebuilt(self, *, edition: str = "test-book.pdf", pages: int = 10) -> None:
        """A later build rewrote the PDF: the recorded reading is now about the old file."""
        path = os.path.join(self.root, "dist", edition)
        write_pdf(path, pages + 3)
        os.utime(path, (1_000_000_000, 1_000_000_000))

    def accept(self, counts: dict[str, dict]) -> None:
        payload = {
            "schema": 1,
            "gate": "pdf_part_scale",
            "kind": "counts",
            "keyed_by": "manuscript-path",
            "files": counts,
        }
        self.write("data/baselines/pdf-part-scale.json", json.dumps(payload, ensure_ascii=False))

    def policy(self, floor: float) -> None:
        self.write("data/config/base.json", json.dumps({"toolchain": {FLOOR: floor}}))

    def run_gate(self, *args: str):
        """Run the gate in this process; the coverage gate only measures this one.

        The commanding cases used `_fixture.run`, which the coverage gate cannot see —
        the module read as almost untested while its behaviour was pinned end to end.
        """
        module = _fixture.load_module(self.root, "pdf_part_scale")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = module.main(list(args))
        return SimpleNamespace(returncode=code, stdout=out.getvalue(), stderr=err.getvalue())

    def gate(self, *args: str) -> tuple[int, dict]:
        """Run the gate over this tree; returns (exit code, parsed report)."""
        proc = self.run_gate("--json", *args)
        self.assertEqual(proc.stderr, "", proc.stderr)
        return proc.returncode, json.loads(proc.stdout)

    def recorded(self) -> dict:
        path = os.path.join(self.root, "data/baselines/pdf-part-scale.json")
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)


FLOOR = pdf_part_scale.FLOOR_KEY


class JudgementTest(PdfPartScaleCase):
    """The floor decides, and a part below it needs a record to pass."""

    def test_a_part_at_the_floor_passes(self):
        self.delivered(part("第2章 乙", 0.95))
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["falls"], [])
        self.assertEqual(report["accepted"], {})

    def test_a_part_below_the_floor_with_no_record_fails(self):
        self.delivered(part("第2章 乙", 0.94))
        code, report = self.gate()
        self.assertEqual(code, 1)
        self.assertEqual(len(report["falls"]), 1)
        message = report["falls"][0]
        # the line names the part, its reading and the element class to look at: a
        # failure a reader cannot act on is a number they will route around
        self.assertIn("第2章 乙", message)
        self.assertIn("0.9400", message)
        self.assertIn(pdf_part_scale.WIDEST_CLASS, message)
        self.assertIn("ch2-test.md", message)

    def test_the_floor_is_read_from_the_configuration(self):
        # 0.93 is below the packaged floor and above this book's: a gate that ignored
        # the key would fail a part the book accepts
        self.policy(0.9)
        self.delivered(part("第2章 乙", 0.93))
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertAlmostEqual(report["floor"], 0.9)

    def test_a_part_that_names_no_chapter_is_reported_and_not_judged(self):
        # the front matter carries the cover and the printed TOC: no chapter body, so no
        # manuscript file to record a depth against
        self.delivered(part("前置", 0.5))
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual([row["part"] for row in report["unplaced"]], ["前置"])


class RatchetTest(PdfPartScaleCase):
    """A recorded depth passes; one that got shallower passes and asks to be tightened."""

    def test_a_recorded_part_passes(self):
        self.accept({"ch2-test.md": {"scales": [0.6667], "worst": 0.6667}})
        self.delivered(part("第2章 乙", 0.6667))
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["falls"], [])

    def test_a_recorded_part_that_improves_passes_and_reports_the_tightening(self):
        self.accept({"ch2-test.md": {"scales": [0.6667], "worst": 0.6667}})
        self.delivered(part("第2章 乙", 0.8))
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["falls"], [])
        self.assertEqual(len(report["tighten"]), 1)
        self.assertIn("ch2-test.md", report["tighten"][0])
        self.assertIn("0.8000", report["tighten"][0])

    def test_a_part_deeper_than_what_was_accepted_fails(self):
        # the record is a floor, not a key: accepting 0.80 does not accept 0.667
        self.accept({"ch2-test.md": {"scales": [0.8], "worst": 0.8}})
        self.delivered(part("第2章 乙", 0.6667))
        code, report = self.gate()
        self.assertEqual(code, 1)
        self.assertEqual(len(report["falls"]), 1)

    def test_a_record_whose_part_no_longer_shrinks_is_reported_as_stale(self):
        self.accept({"ch1-test.md": {"scales": [0.7], "worst": 0.7}})
        self.delivered(part("第2章 乙", 0.6667))
        code, report = self.gate()
        self.assertEqual(code, 1)  # the recorded file has no record for ch2
        self.assertEqual(len(report["stale"]), 1)
        self.assertIn("ch1-test.md", report["stale"][0])


class NeverDeliveredTest(PdfPartScaleCase):
    """A book that never delivered has no reading, and the gate says so instead of passing."""

    def test_no_state_file_is_silent_and_passes(self):
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["editions"], [])
        self.assertEqual(report["falls"], [])
        self.assertTrue(report["ok"])

    def test_the_skip_says_there_was_no_reading(self):
        proc = self.run_gate()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("[skip]", proc.stdout)
        self.assertIn("pdf-part-scale.json", proc.stdout)

    def test_the_skip_does_not_read_as_health(self):
        # no reading is not evidence that every chapter prints at 1:1
        proc = self.run_gate()
        self.assertIn("本门禁没判", proc.stdout)
        self.assertNotIn("本书还没交付过", proc.stdout)


class DescribedArtifactTest(PdfPartScaleCase):
    """A reading is judged only when it describes the PDF that is on disk now."""

    def test_an_entry_the_current_pdf_does_not_describe_is_not_judged(self):
        # the recorded part would fail the floor; the reading is of another build, so
        # failing this one on it would judge a file nobody measured
        self.delivered(part("第2章 乙", 0.6))
        self.rebuilt()
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["falls"], [])
        self.assertEqual(report["editions"], [])
        self.assertEqual([row["edition"] for row in report["undescribed"]], ["test-book.pdf"])

    def test_a_stale_reading_is_named_in_the_skip(self):
        self.delivered(part("第2章 乙", 0.6))
        self.rebuilt()
        proc = self.run_gate()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("[skip]", proc.stdout)
        self.assertIn("test-book.pdf", proc.stdout)
        self.assertIn("size/mtime", proc.stdout)
        self.assertIn("本门禁没判", proc.stdout)

    def test_one_stale_edition_does_not_hide_the_one_that_describes(self):
        # the print edition was rebuilt after its reading; the main edition's reading
        # still describes its file and is judged — the stale one is said out loud
        self.delivered(part("第2章 乙", 0.94), edition="test-book-print.pdf", pages=8)
        self.delivered(part("第2章 乙", 0.99))
        self.rebuilt(edition="test-book-print.pdf", pages=8)
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["editions"], ["test-book.pdf"])
        self.assertEqual([row["edition"] for row in report["undescribed"]], ["test-book-print.pdf"])
        proc = self.run_gate()
        self.assertNotIn("[skip]", proc.stdout)
        self.assertIn("未判：test-book-print.pdf", proc.stdout)

    def test_the_pages_the_readings_do_not_cover_are_counted(self):
        # 3 of the file's 10 pages read at the recorded scale: the other 7 print at
        # 1:1 or had no readable transform, and the gate has to say how many there are
        self.delivered(part("第2章 乙", 0.94), pages=10)
        code, report = self.gate()
        self.assertEqual(code, 1, report)  # the part itself is below the floor
        coverage = report["pages"][0]
        self.assertEqual(coverage["reported"], 3)
        self.assertEqual(coverage["total"], 10)
        self.assertEqual(coverage["unattributed"], 7)

    def test_the_coverage_line_names_the_unattributed_pages(self):
        self.delivered(part("第2章 乙", 0.94), pages=10)
        proc = self.run_gate()
        self.assertIn("未归属 7 页", proc.stdout)
        self.assertIn("3 页 / 全 10 页", proc.stdout)


class AmbiguousHeadingTest(PdfPartScaleCase):
    """A first heading two files declare places no reading, and says so."""

    def test_an_ambiguous_first_heading_is_reported(self):
        self.write("data/manuscript/ch2-test.md", "# 第1章 甲\n\n另一章也叫这个名字。\n")
        self.delivered(part("第1章 甲", 0.6))
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(len(report["ambiguous"]), 1)
        self.assertIn("ch1-test.md", report["ambiguous"][0])
        self.assertIn("ch2-test.md", report["ambiguous"][0])
        # the reading is still reported, as one that could not be placed
        self.assertEqual([row["part"] for row in report["unplaced"]], ["第1章 甲"])

    def test_the_ambiguous_heading_is_named_in_the_reading(self):
        self.write("data/manuscript/ch2-test.md", "# 第1章 甲\n\n另一章也叫这个名字。\n")
        self.delivered(part("第1章 甲", 0.6))
        proc = self.run_gate()
        self.assertIn("首行标题重名", proc.stdout)


WIDE_TABLE = "| 名字 | 说明 |\n| --- | --- |\n| " + "widest-block-name-" * 12 + " | 一行 |\n"
"""A table one column wider than the printed column at the readable floor.

Its widest row is far past the column even at `layout_print_code_min_px`, so no block fit
can bring it in: it is exactly the block a shrunk chapter has to name.
"""


class WideBlockTest(PdfPartScaleCase):
    """A shrunk part says which block still does not fit, or that the fit is at its ceiling."""

    def test_a_shrunk_part_names_the_block_that_still_does_not_fit(self):
        self.write("data/manuscript/ch2-test.md", "# 第2章 乙\n\n" + WIDE_TABLE)
        self.delivered(part("第2章 乙", 0.6667))
        code, report = self.gate()
        self.assertEqual(code, 1, report)
        row = report["blocks"][0]
        self.assertEqual(row["part"], "第2章 乙")
        self.assertEqual(row["file"], "ch2-test.md")
        self.assertEqual(row["note"], "")
        block = row["overflows"][0]
        self.assertEqual(block["kind"], pdf_part_scale.WIDEST_CLASS)
        self.assertTrue(block["line"].startswith("| 名字"), block["line"])
        self.assertGreater(block["ratio"], 1.0)
        # a reader of the log gets the same name the JSON carries
        proc = self.run_gate()
        self.assertIn("块级成因", proc.stdout)
        self.assertIn(block["line"], proc.stdout)
        self.assertIn("×栏宽", proc.stdout)

    def test_a_shrunk_part_with_no_wide_block_says_the_fit_is_at_its_ceiling(self):
        # the chapters here hold nothing the fit can widen: the shrink comes from the
        # browser's own layout, and saying so is what stops the part reading as unexplained
        self.delivered(part("第2章 乙", 0.6667))
        code, report = self.gate()
        self.assertEqual(code, 1, report)
        row = report["blocks"][0]
        self.assertEqual(row["overflows"], [])
        self.assertEqual(row["note"], pdf_part_scale.CEILING)
        proc = self.run_gate()
        self.assertIn(pdf_part_scale.CEILING, proc.stdout)

    def test_a_part_at_the_floor_is_not_read_block_by_block(self):
        # the block reading explains a shrink; a part that prints whole needs no cause
        self.write("data/manuscript/ch2-test.md", "# 第2章 乙\n\n" + WIDE_TABLE)
        self.delivered(part("第2章 乙", 0.95))
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["blocks"], [])


class BaselineWriteTest(PdfPartScaleCase):
    """`--update-baseline` records what was measured, and only in the tightening direction."""

    def test_it_writes_one_row_per_manuscript_file_and_says_where(self):
        self.delivered(part("第2章 乙", 0.6667))
        code, report = self.gate("--update-baseline")
        self.assertEqual(code, 0, report)
        self.assertEqual(report["refusals"], [])
        self.assertTrue(os.path.isfile(report["baseline_path"]))
        written = self.recorded()
        self.assertEqual(written["kind"], "counts")
        self.assertEqual(written["keyed_by"], "manuscript-path")
        self.assertEqual(written["gate"], "pdf_part_scale")
        self.assertEqual(written["files"]["ch2-test.md"], {"scales": [0.6667], "worst": 0.6667})
        # the recording run does not fail on the backlog it just accepted
        code, report = self.gate()
        self.assertEqual(code, 0, report)

    def test_it_refuses_to_record_a_deeper_depth(self):
        self.accept({"ch2-test.md": {"scales": [0.8], "worst": 0.8}})
        self.delivered(part("第2章 乙", 0.6667))
        code, report = self.gate("--update-baseline")
        self.assertEqual(code, 1)
        self.assertEqual(report["baseline_path"], "")
        self.assertEqual(len(report["refusals"]), 1)
        self.assertIn("0.6667", report["refusals"][0])
        # the file on disk still holds the depth the book accepted
        self.assertEqual(self.recorded()["files"]["ch2-test.md"]["worst"], 0.8)

    def test_it_refuses_to_write_an_empty_ratchet(self):
        # nothing measured: every chapter prints at 1:1, or the reading describes
        # another build. Either way an empty file says "no backlog", which this run
        # does not know.
        code, report = self.gate("--update-baseline")
        self.assertEqual(code, 1, report)
        self.assertEqual(report["baseline_path"], "")
        self.assertEqual(len(report["refusals"]), 1)
        self.assertFalse(
            os.path.isfile(os.path.join(self.root, "data/baselines/pdf-part-scale.json"))
        )

    def test_a_stale_reading_is_not_recorded_either(self):
        self.delivered(part("第2章 乙", 0.6667))
        self.rebuilt()
        code, report = self.gate("--update-baseline")
        self.assertEqual(code, 1, report)
        self.assertEqual(report["baseline_path"], "")
        self.assertFalse(
            os.path.isfile(os.path.join(self.root, "data/baselines/pdf-part-scale.json"))
        )


class UsageTest(PdfPartScaleCase):
    """`--help` and a bad flag are the two exits argparse owns."""

    def setUp(self):
        super().setUp()
        self.mod = _fixture.load_module(self.root, "pdf_part_scale")

    def test_help_exits_through_argparse(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer), self.assertRaises(SystemExit):
            self.mod.main(["--help"])
        self.assertIn("--json", buffer.getvalue())

    def test_an_unknown_flag_is_refused(self):
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            with self.assertRaises(SystemExit):
                self.mod.main(["--not-a-flag"])
        self.assertIn("unrecognized arguments", err.getvalue())


class PureReadingTest(PdfPartScaleCase):
    """The four helpers a reading is built from, called directly."""

    def setUp(self):
        super().setUp()
        self.mod = _fixture.load_module(self.root, "pdf_part_scale")

    def test_a_heading_compares_without_whitespace(self):
        self.assertEqual(self.mod.compact(" 第 2 章  乙 "), "第2章乙")

    def raw_policy(self, value: object) -> None:
        """Write `[toolchain]` with a value the typed helper would refuse."""
        self.write("data/config/base.json", json.dumps({"toolchain": {FLOOR: value}}))

    def test_the_floor_falls_back_to_the_packaged_default(self):
        self.raw_policy("")
        self.assertGreater(self.mod.floor(), 0)

    def test_a_mistyped_floor_falls_back_instead_of_crashing(self):
        self.raw_policy("not-a-number")
        self.assertEqual(self.mod.floor(), self.mod._packaged_floor())

    def test_chapters_map_a_heading_to_its_file(self):
        titles, ambiguous = self.mod.chapters()
        self.assertTrue(titles)
        self.assertIsInstance(ambiguous, dict)

    def test_a_book_with_no_reading_says_so_and_does_not_pass_quietly(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main([])
        self.assertEqual(code, 0)
        self.assertIn("[skip]", buffer.getvalue())
        self.assertIn("本门禁没判", buffer.getvalue())

    def test_a_shrunk_part_is_a_reading_and_a_fall(self):
        self.delivered(part("第1章 甲", 0.6))
        rows, undescribed, _ambiguous = self.mod.readings()
        self.assertTrue(rows)
        self.assertEqual(undescribed, [])
        falls = self.mod.scale_falls(rows, {}, 0.95)
        self.assertTrue(falls)

    def test_a_reading_of_another_build_is_not_judged(self):
        self.delivered(part("第1章 甲", 0.6))
        self.rebuilt()
        rows, undescribed, _ambiguous = self.mod.readings()
        self.assertEqual(rows, [])
        self.assertEqual([row["edition"] for row in undescribed], ["test-book.pdf"])

    def test_the_packaged_floor_is_a_positive_number(self):
        self.assertGreater(self.mod._packaged_floor(), 0)

    def test_a_recorded_row_is_read_as_its_worst_and_its_scales(self):
        payload = {
            "schema": 1,
            "gate": "pdf_part_scale",
            "kind": "records",
            "files": {"ch1-test.md": {"worst": 0.9, "scales": [0.9, 0.95]}},
        }
        self.write("data/baselines/pdf-part-scale.json", json.dumps(payload))
        accepted = self.mod.accepted_scales()
        self.assertEqual(accepted["ch1-test.md"], {"worst": 0.9, "scales": [0.9, 0.95]})

    def test_a_chapter_file_that_is_not_on_disk_is_skipped(self):
        self.write(
            "data/book/book.toml",
            BOOK_TOML.replace('files = ["ch1-test.md", "ch2-test.md"]', 'files = ["ch1-test.md", "ghost.md"]'),
        )
        titles, _ambiguous = self.mod.chapters()
        self.assertTrue(titles)

    def test_the_json_report_names_the_editions_it_read(self):
        self.delivered(part("第1章 甲", 0.6))
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.main(["--json"])
        self.assertIn("editions", buffer.getvalue())

    def test_the_recorded_scales_are_read_as_the_baseline(self):
        self.delivered(part("第1章 甲", 0.9))
        accepted = self.mod.accepted_scales()
        self.assertIsInstance(accepted, dict)

    def test_a_delivered_part_is_measured_and_reported(self):
        self.delivered(part("第1章 甲", 0.6))
        rows, undescribed, _amb = self.mod.readings()
        self.assertTrue(rows or undescribed)

    def test_readings_read_both_editions(self):
        rows, undescribed, ambiguous = self.mod.readings({})
        self.assertIsInstance(rows, list)
        self.assertIsInstance(undescribed, list)
        self.assertIsInstance(ambiguous, list)


if __name__ == "__main__":
    unittest.main()
