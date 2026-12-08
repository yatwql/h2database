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

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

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


def _pictured_chapter(above: str) -> list[str]:
    """A chapter whose prose sits above the caption, a picture line and marker below it.

    This is the shape the manuscript has: the sentence introducing the figure is the
    paragraph above the caption, and the gap under the caption holds the picture, not
    prose.
    """
    return [
        "# 第1章 测试",
        "",
        above,
        "",
        "**图 1-1: 一张图**",
        "",
        "![图 1-1: 一张图](assets/diagrams/fig-1-1.svg)",
        "<!-- ascii-fallback -->",
        "",
        "```text",
        "┌──┐",
        "└──┘",
        "```",
    ]


class ChaptersTest(unittest.TestCase):
    """The sweep is the book's chapter list: the set the provenance ratchet can name."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "figure_provenance")

    def test_the_book_sweep_skips_front_matter_the_cover_and_back_matter(self):
        # a `源：` row written outside the chapter list is a claim no ratchet entry started
        names = [os.path.basename(path) for path in self.mod.chapters()]
        self.assertEqual(names, ["ch1-test.md", "ch2-test.md"])

    def test_a_named_file_is_read_even_outside_the_chapter_list(self):
        self.assertEqual(
            [os.path.basename(path) for path in self.mod.chapters("front/reading-guide.md")],
            ["reading-guide.md"],
        )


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

    def test_the_paragraph_above_the_caption_is_read(self):
        # a picture line stands between the caption and the fence, so the sentence that
        # introduces the figure can only be the paragraph above it
        text = "\n".join(_pictured_chapter("这个方法见 `Widget.java:12-34`。"))
        found, reason = self._candidate(text)
        self.assertEqual(reason, "")
        self.assertEqual(found, ("Widget.java", 12, 34))

    def test_the_same_range_twice_is_one_candidate(self):
        lines = _chapter("如图 1-1 所示，`Widget.java:12-34` 是两个入口。")
        lines[2] = "**图 1-1: `Widget.java:12-34` 一张图**"
        found, reason = self._candidate("\n".join(lines))
        self.assertEqual(reason, "")
        self.assertEqual(found, ("Widget.java", 12, 34))

    def test_two_places_that_name_different_ranges_are_left_to_a_human(self):
        lines = _pictured_chapter("见 `Gadget.java:7-9`。")
        lines[4] = "**图 1-1: `Widget.java:12-34` 一张图**"
        found, reason = self._candidate("\n".join(lines))
        self.assertIsNone(found)
        self.assertEqual(reason, _mdfigures.CANDIDATE_MANY)

    def test_a_coordinate_elsewhere_in_the_section_is_not_read(self):
        # another sentence of the same `###` section cites another figure's range: it is
        # not this figure's, and a tag taken from it would be a claim nobody checked
        text = "\n".join(
            [
                "# 第1章 测试",
                "",
                "### 1.1 小节",
                "",
                "本节的另一张图渲染 `Other.java:3-9`。",
                "",
                "这一段讲的是结构。",
                "",
                "**图 1-1: 一张图**",
                "",
                "```text",
                "┌──┐",
                "└──┘",
                "```",
            ]
        )
        found, reason = self._candidate(text)
        self.assertIsNone(found)
        self.assertEqual(reason, _mdfigures.CANDIDATE_NONE)

    def test_a_book_that_declares_no_source_language_has_no_candidate(self):
        text = "\n".join(_chapter("这个方法见 `Widget.java:12-34`。"))
        lines = text.split("\n")
        caption = next(i for i, line in enumerate(lines) if line.startswith("**图 "))
        fence = next(i for i in range(caption, len(lines)) if lines[i].startswith("```"))
        self.assertEqual(
            _mdfigures.candidate_range(lines, caption, fence, ()),
            (None, _mdfigures.CANDIDATE_NONE),
        )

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


class LedgerCheckTest(unittest.TestCase):
    """The ledger's `caption_line`/`fence_line` are a copy of the manuscript's — copies drift.

    A campaign document records where each figure's caption and fence sat when the tables
    were written. A paragraph added above them moves every line under it and nothing in the
    document notices, so the recorded number reads like a measurement long after it stopped
    being one. `--check` measures; `--write` rewrites both halves of the document from that
    one measurement.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.ledger = os.path.join(self.root, "docs", "plan", "figure-provenance", "README.md")
        self.mod = _fixture.load_module(self.root, "figure_provenance")

    def chapter(self, above: int = 0) -> None:
        """The chapter, with `above` paragraphs inserted over the figure."""
        rows = ["# 第1章 测试", "", "**图 1-1: 一张图**", "", "```text", "┌──┐", "└──┘", "```"]
        rows[2:2] = ["空行。", ""] * above
        _write(os.path.join(self.root, "data", "manuscript", "ch1-test.md"), "\n".join(rows))

    def recorded(self, caption: int, fence: int, table_caption: int | None = None) -> None:
        """A ledger in the campaign's shape: one table row and the json copy at the end."""
        os.makedirs(os.path.dirname(self.ledger), exist_ok=True)
        _write(
            self.ledger,
            "\n".join(
                [
                    "# 台账",
                    "",
                    "### ch1-test.md",
                    "",
                    "| 图 | 类 |",
                    "| --- | --- |",
                    f"| 1-1（L{table_caption if table_caption is not None else caption}） | 示意/示例 |",
                    "",
                    "```json",
                    "{",
                    ' "entries": [',
                    f'  {{"chapter": "ch1-test.md", "figure": "1-1", "caption_line": {caption},'
                    f' "fence_line": {fence}, "class": "示意/示例"}}',
                    " ]",
                    "}",
                    "```",
                    "",
                ]
            ),
        )

    def run_action(self, *args: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def test_a_ledger_that_matches_the_manuscript_passes(self):
        self.chapter()
        self.recorded(3, 5)
        code, output = self.run_action("--check")
        self.assertEqual(code, 0, output)
        self.assertIn("一致", output)

    def test_a_shifted_caption_is_reported_with_both_numbers(self):
        self.chapter(above=1)
        self.recorded(3, 5)
        code, output = self.run_action("--check")
        self.assertEqual(code, 1)
        self.assertIn("图 1-1: caption 记 L3 实测 L5", output)
        self.assertIn("图 1-1: fence 记 L5 实测 L7", output)

    def test_the_table_cell_is_a_record_too(self):
        # the json copy agreeing does not excuse a `（L####）` cell that does not
        self.chapter(above=1)
        self.recorded(5, 7, table_caption=3)
        code, output = self.run_action("--check")
        self.assertEqual(code, 1, output)
        self.assertIn("图 1-1: caption 记 L3 实测 L5", output)

    def test_write_then_check_is_clean_and_both_halves_move(self):
        self.chapter(above=1)
        self.recorded(3, 5)
        self.assertEqual(self.run_action("--write")[0], 0)
        text = _read(self.ledger)
        self.assertIn("| 1-1（L5）", text)
        self.assertIn('"caption_line": 5, "fence_line": 7', text)
        code, output = self.run_action("--check")
        self.assertEqual(code, 0, output)

    def test_a_figure_the_manuscript_no_longer_has_is_not_given_a_number(self):
        self.chapter()
        self.recorded(3, 5)
        _write(os.path.join(self.root, "data", "manuscript", "ch1-test.md"), "# 第1章 测试\n")
        code, output = self.run_action("--check")
        self.assertEqual(code, 1)
        self.assertIn("手稿里没有这张图", output)


if __name__ == "__main__":
    unittest.main()
