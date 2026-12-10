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

import json
import os
import tempfile
import unittest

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

    def delivered(self, *parts: dict, edition: str = "test-book.pdf") -> None:
        """Write the state entry one render leaves: only the parts it shrank."""
        payload = {"editions": {edition: {"parts": list(parts)}}}
        self.write("data/state/pdf-part-scale.json", json.dumps(payload, ensure_ascii=False))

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

    def gate(self, *args: str) -> tuple[int, dict]:
        """Run the gate over this tree; returns (exit code, parsed report)."""
        proc = _fixture.run(self.root, "pdf_part_scale.py", "--json", *args)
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
        proc = _fixture.run(self.root, "pdf_part_scale.py")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("[skip]", proc.stdout)
        self.assertIn("pdf-part-scale.json", proc.stdout)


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


if __name__ == "__main__":
    unittest.main()
