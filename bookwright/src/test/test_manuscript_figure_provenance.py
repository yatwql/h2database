#!/usr/bin/env python3
"""The figure-provenance campaign tool, on fixture chapters.

The tool writes a claim: `<!-- 源：file:start-end -->` says this drawing renders that
range. A gate later trusts the claim and compares the drawing against the source, so the
cases here are about the two ways it could lie — writing a tag where the text states no
range, and writing one where the text states several — plus the promise that a second run
writes nothing.

Whether *this* book's figures are traced is a content question, answered by
`audit/figure_facts.py`.
"""

from __future__ import annotations

import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:manuscript", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from lib import _mdfigures  # noqa: E402
from manuscript import figure_provenance  # noqa: E402

SUFFIXES = (".java",)


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _chapter(caption_lead: str, drawing: str = "┌──┐\n└──┘") -> list[str]:
    """A one-figure chapter: a caption, the prose the drawing follows, its fence."""
    return [
        "# 第1章 测试",
        "",
        "**图 1-1: 一张图**",
        "",
        caption_lead,
        "",
        "```text",
        drawing,
        "```",
        "",
        "如图 1-1 所示。",
    ]


class CandidateRangeTest(unittest.TestCase):
    """What the tool is willing to infer from the prose around a figure."""

    def _candidate(self, text: str):
        lines = text.split("\n")
        caption = next(i for i, line in enumerate(lines) if line.startswith("**图 "))
        fence = next(i for i in range(caption, len(lines)) if lines[i].startswith("```"))
        return _mdfigures.candidate_range(lines, caption, fence, SUFFIXES)

    def test_the_lead_in_states_one_range_that_is_the_candidate(self):
        text = "\n".join(_chapter("这个方法见 `Widget.java:12-34`。"))
        found, reason = self._candidate(text)
        self.assertEqual(reason, "")
        self.assertEqual(found, ("Widget.java", 12, 34))

    def test_two_coordinates_in_the_lead_in_are_left_to_a_human(self):
        text = "\n".join(_chapter("见 `Widget.java:12-34` 与 `Gadget.java:7-9`。"))
        found, reason = self._candidate(text)
        self.assertIsNone(found)
        self.assertEqual(reason, _mdfigures.CANDIDATE_MANY)

    def test_no_coordinate_anywhere_is_no_candidate(self):
        text = "\n".join(_chapter("这一节讲的是结构。"))
        found, reason = self._candidate(text)
        self.assertIsNone(found)
        self.assertEqual(reason, _mdfigures.CANDIDATE_NONE)

    def test_a_single_line_citation_becomes_a_one_line_range(self):
        text = "\n".join(_chapter("入口在 `Widget.java:88`。"))
        found, _reason = self._candidate(text)
        self.assertEqual(found, ("Widget.java", 88, 88))


class SurveyTest(unittest.TestCase):
    """A tagged figure is asked nothing, which is what makes a second run a no-op."""

    def test_a_tagged_figure_reports_declared_and_no_candidate(self):
        lines = _chapter("见 `Widget.java:12-34`。")
        fence = lines.index("```text")
        lines.insert(fence + 1, _mdfigures.source_tag("Widget.java", 12, 34))
        rows = figure_provenance.survey(lines, "ch1.md")
        self.assertEqual(len(rows), 1)
        self.assertIsNotNone(rows[0]["declared"])
        self.assertIsNone(rows[0]["candidate"])
        self.assertEqual(rows[0]["reason"], figure_provenance.ALREADY_TRACED)

    def test_counts_separate_writable_traced_and_unresolved(self):
        rows = [
            {"declared": ("A.java", 1, 2), "candidate": None, "reason": "已有出处"},
            {"declared": None, "candidate": ("B.java", 3, 4), "reason": ""},
            {"declared": None, "candidate": None, "reason": _mdfigures.CANDIDATE_MANY},
        ]
        tally = figure_provenance.counts(rows)
        self.assertEqual(tally["traced"], 1)
        self.assertEqual(tally["writable"], 1)
        self.assertEqual(tally[_mdfigures.CANDIDATE_MANY], 1)

    def test_every_figure_gets_a_row_even_without_prose(self):
        rows = figure_provenance.survey(_chapter("没有任何坐标。"), "ch1.md")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["reason"], _mdfigures.CANDIDATE_NONE)


class ApplyTest(unittest.TestCase):
    """`--apply` writes the candidate inside the fence, and writes it only once."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = f"{self.tmp.name}/ch1.md"
        _write(self.path, "\n".join(_chapter("见 `Widget.java:12-34`。")))

    def _apply(self) -> int:
        return figure_provenance.apply([self.path])

    def test_the_tag_lands_on_the_first_line_inside_the_fence(self):
        self.assertEqual(self._apply(), 0)
        lines = _read(self.path).split("\n")
        fence = lines.index("```text")
        self.assertEqual(lines[fence + 1].strip(), "<!-- 源：Widget.java:12-34 -->")
        self.assertEqual(lines[fence + 2], "┌──┐")

    def test_a_second_run_writes_nothing(self):
        self.assertEqual(self._apply(), 0)
        first = _read(self.path)
        self.assertEqual(self._apply(), 0)
        self.assertEqual(_read(self.path), first)

    def test_an_ambiguous_figure_is_left_untouched(self):
        _write(
            self.path,
            "\n".join(_chapter("见 `Widget.java:12-34` 与 `Gadget.java:7-9`。")),
        )
        before = _read(self.path)
        self.assertEqual(self._apply(), 0)
        self.assertEqual(_read(self.path), before)

    def test_only_the_figures_that_can_be_inferred_are_written(self):
        lines = _chapter("见 `Widget.java:12-34`。")
        lines += ["", "**图 1-2: 无出处的一张图**", "", "```text", "┌──┐", "└──┘", "```"]
        _write(self.path, "\n".join(lines))
        self.assertEqual(self._apply(), 0)
        text = _read(self.path)
        self.assertEqual(text.count("<!-- 源："), 1)
        self.assertIn("Widget.java:12-34", text)


if __name__ == "__main__":
    unittest.main()
