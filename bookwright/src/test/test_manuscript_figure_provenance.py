#!/usr/bin/env python3
"""The figure-provenance campaign tool, on fixture chapters and a fixture source tree.

The tool writes a claim: `<!-- 源：file:start-end -->` says this drawing renders that
range, and `省略：…` says which members of the range it chose to leave out. A gate later
trusts both and compares the figure against the source, so the cases here are about where
the range comes from — the members the fence itself names, in the file that declares them —
where it must refuse to guess, and the two rows `--apply` writes together.

Whether *this* book's figures are traced is a content question, answered by
`audit/figure_facts.py`.
"""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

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
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


# A book whose only source tree is the one a case writes, and whose only chapter is the one
# it composes: the proposal reads a fence and a tree, so the fixture has to have both.
BOOK_TOML = """
[book]
title = "测试之书"
version = "0.1"
merged_name = "test-book"

[paths]
manuscript = "books/test-book/manuscript"
dist = "dist"
docs = "docs"

[chapters]
files = ["ch1-test.md"]

[sources]
src_main = "src/main"
languages = ["java"]
suffixes = { java = ".java" }
"""


def _book(root: str) -> None:
    """Materialise the book `figure_provenance` reads: config, manifest, empty manuscript."""
    os.makedirs(os.path.join(root, "data", "book"), exist_ok=True)
    os.makedirs(os.path.join(root, "books", "test-book", "manuscript"), exist_ok=True)
    os.makedirs(os.path.join(root, "data", "config"), exist_ok=True)
    _write(os.path.join(root, "data", "book", "book.toml"), BOOK_TOML)
    for name, payload in (("base.json", _fixture.BASE_JSON), ("style.json", _fixture.STYLE_JSON)):
        _write(
            os.path.join(root, "data", "config", name),
            json.dumps(payload, ensure_ascii=False, indent=2),
        )


# One class, two methods and a field between them: the span a drawing of both methods names.
WIDGET = "public class Widget {\n  private int count;\n\n  void run() {}\n\n  void stop() {}\n}\n"
DRAWN = "┌──────────────┐\n│ Widget.run() │\n│ Widget.stop()│\n└──────────────┘"
# A second class, drawn beside the first: a responsibility map, not one file's range.
GADGET = "public class Gadget {\n  void open() {}\n}\n"
MAP = "┌──────────────┐\n│ Widget.run() │\n├──────────────┤\n│ Gadget.open()│\n└──────────────┘"
# A class whose every declaration the drawing shows: nothing to omit.
NODE = "class Node {\n  void link() {}\n}\n"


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
    """The prose range `_mdfigures.candidate_range` reads, on the shapes it reads.

    This is not where the campaign's candidates come from (`--propose` reads the members the
    fence names): it is the range a *generated* fence may adopt
    (`_mdfigures.figure_range`), and it is kept here because a writer and a gate that read
    different shapes of the same claim would disagree about the same figure.
    """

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
    """A stated figure is asked nothing, which is what makes a second run a no-op."""

    def test_a_tagged_figure_reports_declared_and_no_candidate(self):
        lines = _chapter("见 `Widget.java:12-34`。")
        fence = lines.index("```text")
        lines.insert(fence + 1, _mdfigures.source_tag("Widget.java", 12, 34))
        rows = figure_provenance.survey(lines, "ch1.md")
        self.assertEqual(len(rows), 1)
        self.assertIsNotNone(rows[0]["declared"])
        self.assertIsNone(rows[0]["candidate"])
        self.assertEqual(rows[0]["reason"], figure_provenance.ALREADY_TRACED)

    def test_a_sketch_is_not_offered_a_range(self):
        # `示意：` says the drawing renders no single declaration range: a `源：` row beside
        # it would contradict the fence, and the gate reads the sketch claim and skips it
        lines = _chapter("什么都没有。", drawing="<!-- 示意：跨类的责任图 -->\n┌──┐\n└──┘")
        rows = figure_provenance.survey(lines, "ch1.md")
        self.assertIsNone(rows[0]["candidate"])
        self.assertEqual(rows[0]["reason"], figure_provenance.ALREADY_SKETCH)

    def test_counts_separate_writable_traced_sketches_and_unresolved(self):
        rows = [
            {"declared": ("A.java", 1, 2), "candidate": None, "reason": "已有出处"},
            {"declared": None, "candidate": ("B.java", 3, 4), "reason": ""},
            {"declared": None, "candidate": None, "reason": _mdfigures.CANDIDATE_MANY},
            {"declared": None, "candidate": None, "reason": figure_provenance.ALREADY_SKETCH},
        ]
        tally = figure_provenance.counts(rows)
        self.assertEqual(tally["traced"], 1)
        self.assertEqual(tally["writable"], 1)
        self.assertEqual(tally["sketches"], 1)
        self.assertEqual(tally[_mdfigures.CANDIDATE_MANY], 1)

    def test_every_figure_gets_a_row_even_without_prose(self):
        rows = figure_provenance.survey(_chapter("没有任何坐标。"), "ch1.md")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["reason"], _mdfigures.CANDIDATE_NONE)


class SourceCase(unittest.TestCase):
    """A book with one source file and one chapter: the two halves a proposal joins.

    The proposal reads what the fence names and where the tree declares it, so a case needs
    both. The tree is written by the case, one file per test, because the answer depends on
    *which* file declares a name and on nothing else.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        _book(self.root)
        self.mod = _fixture.load_module(self.root, "figure_provenance")

    def source(self, rel: str, text: str) -> None:
        _write(os.path.join(self.root, "src", "main", rel), text)

    def chapter(self, drawing: str, above: str = "") -> str:
        """The chapter with one captioned drawing; returns its path."""
        rows = ["# 第1章 测试", ""]
        if above:
            rows += [above, ""]
        rows += ["**图 1-1: 一张图**", "", "```text", *drawing.split("\n"), "```", ""]
        path = os.path.join(self.root, "books", "test-book", "manuscript", "ch1-test.md")
        _write(path, "\n".join(rows))
        return path

    def survey(self, path: str) -> list[dict]:
        lines = _read(path).split("\n")
        return self.mod.survey(lines, "ch1-test.md", self.mod.SourceDeclarations.of_book())


class DeclarationSpanTest(SourceCase):
    """The candidate is the span of the declarations the fence names, in one file."""

    def test_two_members_of_one_file_are_the_span_between_their_declarations(self):
        self.source("pkg/Widget.java", WIDGET)
        rows = self.survey(self.chapter(DRAWN))
        self.assertEqual(rows[0]["reason"], "")
        self.assertEqual(rows[0]["candidate"], ("pkg/Widget.java", 1, 6))

    def test_a_member_declared_in_two_files_is_left_to_a_human(self):
        # one name each, in two files: nothing about the drawing says which file it renders
        self.source("pkg/First.java", "class First {\n  void run() {}\n}\n")
        self.source("pkg/Second.java", "class Second {\n  void stop() {}\n}\n")
        rows = self.survey(
            self.chapter(
                "┌────────────────┐\n│ First.run()    │\n│ Second.stop()  │\n└────────────────┘"
            )
        )
        self.assertIsNone(rows[0]["candidate"])
        self.assertEqual(rows[0]["reason"], _mdfigures.CANDIDATE_MANY)

    def test_a_drawing_that_names_no_declared_member_has_no_candidate(self):
        self.source("pkg/Widget.java", WIDGET)
        rows = self.survey(self.chapter("┌──────┐\n│ 甲   │\n└──────┘"))
        self.assertIsNone(rows[0]["candidate"])
        self.assertEqual(rows[0]["reason"], _mdfigures.CANDIDATE_NONE)

    def test_a_drawing_across_two_classes_is_not_given_one_files_range(self):
        # a responsibility map renders no single file's range: the gate reports any tag on
        # it, and the row a person writes instead is `示意：`
        self.source("pkg/Widget.java", WIDGET)
        self.source("pkg/Gadget.java", GADGET)
        rows = self.survey(self.chapter(MAP))
        self.assertIsNone(rows[0]["candidate"])
        self.assertEqual(rows[0]["reason"], _mdfigures.CANDIDATE_MANY)


class ApplyTest(SourceCase):
    """`--apply` writes both rows the gate compares a figure against, and writes once."""

    def _apply(self, path: str) -> int:
        return self.mod.apply([path])

    def body(self, path: str) -> list[str]:
        """The rows between the figure's fences."""
        lines = _read(path).split("\n")
        start = lines.index("```text")
        end = lines.index("```", start + 1)
        return lines[start + 1 : end]

    def test_the_range_and_its_omission_are_written_together(self):
        self.source("pkg/Widget.java", WIDGET)
        path = self.chapter(DRAWN)
        self.assertEqual(self._apply(path), 0)
        self.assertEqual(
            self.body(path),
            ["<!-- 源：pkg/Widget.java:1-6 -->", *DRAWN.split("\n"), "省略：count"],
        )

    def test_the_omission_row_names_exactly_the_members_the_drawing_leaves_out(self):
        # the span declares Widget, count, run, stop; the drawing shows Widget, run, stop
        self.source("pkg/Widget.java", WIDGET)
        path = self.chapter(DRAWN)
        self.assertEqual(self._apply(path), 0)
        omissions = [row for row in self.body(path) if _mdfigures.carries_omission(row)]
        self.assertEqual(omissions, ["省略：count"])

    def test_a_range_with_nothing_omitted_gets_no_omission_row(self):
        self.source("pkg/Node.java", NODE)
        path = self.chapter("┌──────────────┐\n│ Node.link()  │\n└──────────────┘")
        self.assertEqual(self._apply(path), 0)
        rows = self.body(path)
        self.assertEqual(rows[0], "<!-- 源：pkg/Node.java:1-2 -->")
        self.assertFalse([row for row in rows if _mdfigures.carries_omission(row)])

    def test_the_figure_gate_passes_the_rows_this_wrote(self):
        self.source("pkg/Widget.java", WIDGET)
        path = self.chapter(DRAWN)
        self.assertEqual(self._apply(path), 0)
        proc = _fixture.run(self.root, "figure_facts.py", "--root", self.root, "--json")
        self.assertEqual(proc.stderr, "", proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(report["missing"], [])
        self.assertEqual(report["unrelated"], [])
        self.assertEqual(report["untraced"], [])
        self.assertEqual(len(report["traced"]), 1)

    def test_a_stale_omission_row_is_refreshed_not_duplicated(self):
        # a row someone wrote before the tag existed says nothing about the range now chosen
        self.source("pkg/Widget.java", WIDGET)
        path = self.chapter("省略：一个早就会变的列表\n" + DRAWN)
        self.assertEqual(self._apply(path), 0)
        omissions = [row for row in self.body(path) if _mdfigures.carries_omission(row)]
        self.assertEqual(omissions, ["省略：count"])

    def test_a_second_run_writes_nothing(self):
        self.source("pkg/Widget.java", WIDGET)
        path = self.chapter(DRAWN)
        self.assertEqual(self._apply(path), 0)
        first = _read(path)
        self.assertEqual(self._apply(path), 0)
        self.assertEqual(_read(path), first)

    def test_a_sketch_is_not_written_into(self):
        self.source("pkg/Widget.java", WIDGET)
        path = self.chapter("<!-- 示意：一张示意图 -->\n" + DRAWN)
        before = _read(path)
        self.assertEqual(self._apply(path), 0)
        self.assertEqual(_read(path), before)

    def test_only_the_figures_that_can_be_inferred_are_written(self):
        self.source("pkg/Widget.java", WIDGET)
        path = self.chapter(DRAWN)
        _write(path, _read(path) + "\n**图 1-2: 无出处的一张图**\n\n```text\n┌──┐\n└──┘\n```\n")
        self.assertEqual(self._apply(path), 0)
        text = _read(path)
        self.assertEqual(text.count("<!-- 源："), 1)
        self.assertIn("pkg/Widget.java:1-6", text)
    def test_a_chapter_that_cannot_be_written_is_reported_and_the_run_fails(self):
        # a chapter that cannot be rewritten is one failure, not a silent skip: the tag it
        # did not get is the claim the gate reads
        self.source("pkg/Widget.java", WIDGET)
        path = self.chapter(DRAWN)
        with (
            mock.patch.object(self.mod._fsutil, "write_text", side_effect=OSError("满磁盘")),
            redirect_stderr(io.StringIO()) as errors,
        ):
            self.assertEqual(self._apply(path), 1)
        self.assertIn("error: ch1-test.md: 满磁盘", errors.getvalue())


class LedgerCase(unittest.TestCase):
    """A fixture book, one chapter and one campaign ledger for the two halves to disagree about."""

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

    def recorded(
        self,
        caption: int,
        fence: int,
        table_caption: int | None = None,
        extra: tuple[tuple[str, int, int], ...] = (),
    ) -> None:
        """A ledger in the campaign's shape: table rows and the json copy at the end.

        `extra` adds `(figure, caption_line, fence_line)` records the manuscript no longer
        answers — the rows `--write` has no measurement to put in.
        """
        cells = [
            f"| 1-1（L{table_caption if table_caption is not None else caption}） | 示意/示例 |"
        ]
        entries = [
            f'  {{"chapter": "ch1-test.md", "figure": "1-1", "caption_line": {caption},'
            f' "fence_line": {fence}, "class": "示意/示例"}}'
        ]
        for figure, line, fence_line in extra:
            cells.append(f"| {figure}（L{line}） | 已移除 |")
            entries.append(
                f'  {{"chapter": "ch1-test.md", "figure": "{figure}",'
                f' "caption_line": {line}, "fence_line": {fence_line}, "class": "已移除"}}'
            )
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
                    *cells,
                    "",
                    "```json",
                    "{",
                    ' "entries": [',
                    ",\n".join(entries),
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

class LedgerCheckTest(LedgerCase):
    """The ledger's `caption_line`/`fence_line` are a copy of the manuscript's — copies drift.

    A campaign document records where each figure's caption and fence sat when the tables
    were written. A paragraph added above them moves every line under it and nothing in the
    document notices, so the recorded number reads like a measurement long after it stopped
    being one. `--check` measures; `--write` rewrites both halves of the document from that
    one measurement.
    """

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

    def test_a_ledger_that_already_agrees_is_not_written_at_all(self):
        # a document with nothing to renumber stays byte-identical: a timestamp is not a change
        self.chapter()
        self.recorded(3, 5)
        before = _read(self.ledger)
        code, output = self.run_action("--write")
        self.assertEqual(code, 0, output)
        self.assertIn("改 0 行（json 0 · 表 0）", output)
        self.assertEqual(_read(self.ledger), before)

    def test_a_figure_the_manuscript_no_longer_has_is_not_given_a_number(self):
        self.chapter()
        self.recorded(3, 5)
        _write(os.path.join(self.root, "data", "manuscript", "ch1-test.md"), "# 第1章 测试\n")
        code, output = self.run_action("--check")
        self.assertEqual(code, 1)
        self.assertIn("手稿里没有这张图", output)


class VetoTest(SourceCase):
    """A range that names a figure without speaking for it is not a candidate (rf-260).

    The review that produced these rules read 11 real proposals and kept one: a hull over
    declarations scattered through a file omits hundreds of members the drawing never
    shows, and a hull far wider than the declarations it encloses is the whole file
    wearing a tag. Both are `示意：` figures, and `--apply` must leave them alone.
    """

    def wide_file(self) -> str:
        """Two methods declared far apart: the hull between them is most of the file."""
        filler = "\n".join(f"  // filler {index}" for index in range(40))
        return "public class Filer {\n  void read() {}\n" + filler + "\n\n  void write() {}\n}\n"

    def sparse_file(self) -> str:
        """Twenty fields, one method: a drawing of that method omits the other twenty."""
        fields = "\n".join(f"  int field{index};" for index in range(20))
        return f"public class Baggage {{\n{fields}\n\n  void consume() {{}}\n}}\n"

    def test_a_hull_far_wider_than_what_it_names_is_vetoed(self):
        self.source("pkg/Filer.java", self.wide_file())
        rows = self.survey(
            self.chapter("┌────────────┐\n│ Filer.read()│\n│ Filer.write()│\n└────────────┘")
        )
        self.assertIsNone(rows[0]["candidate"])
        self.assertEqual(rows[0]["reason"], _mdfigures.CANDIDATE_STRETCHED)

    def test_a_hull_that_omits_far_more_than_it_draws_is_vetoed(self):
        self.source("pkg/Baggage.java", self.sparse_file())
        rows = self.survey(self.chapter("┌──────────────┐\n│ Baggage.consume()│\n└──────────────┘"))
        self.assertIsNone(rows[0]["candidate"])
        self.assertEqual(rows[0]["reason"], _mdfigures.CANDIDATE_OMITTED)

    def test_a_range_the_drawing_fills_is_still_a_candidate(self):
        # the veto is a ratio, not a size: a long method drawn in full says what it omits
        self.source("pkg/Widget.java", WIDGET)
        rows = self.survey(self.chapter(DRAWN))
        self.assertEqual(rows[0]["candidate"], ("pkg/Widget.java", 1, 6))

    def test_the_threshold_comes_from_the_policy_not_the_code(self):
        self.source("pkg/Filer.java", self.wide_file())
        policy = self.mod._config.THRESHOLDS
        before = policy.get("provenance_span_stretch_max")
        policy["provenance_span_stretch_max"] = 1000
        self.addCleanup(
            lambda: (
                policy.update({"provenance_span_stretch_max": before})
                if before is not None
                else policy.pop("provenance_span_stretch_max", None)
            )
        )
        rows = self.survey(
            self.chapter("┌────────────┐\n│ Filer.read()│\n│ Filer.write()│\n└────────────┘")
        )
        self.assertIsNotNone(rows[0]["candidate"])

    def test_apply_leaves_a_vetoed_figure_alone(self):
        self.source("pkg/Filer.java", self.wide_file())
        path = self.chapter("┌────────────┐\n│ Filer.read()│\n│ Filer.write()│\n└────────────┘")
        before = _read(path)
        self.assertEqual(self.mod.apply([path]), 0)
        self.assertEqual(_read(path), before)

    def test_a_drawing_that_names_nothing_is_not_vetoed(self):
        # a veto is a ratio of what the drawing names: with no names there is nothing to
        # compare, and the answer it gets is `无候选` further up, not a veto here
        self.assertEqual(self.mod.veto_reason(["┌──┐", "└──┘"], ("A.java", 1, 2), []), "")

    def test_an_omission_list_for_no_tree_is_empty(self):
        self.assertEqual(self.mod.omitted_names(["┌──┐"], ("pkg/Widget.java", 1, 2), None), [])

    def test_an_omission_list_for_a_path_no_root_has_is_empty(self):
        self.source("pkg/Widget.java", WIDGET)
        tree = self.mod.SourceDeclarations.of_book()
        self.assertEqual(self.mod.omitted_names(["┌──┐"], ("nope/Missing.java", 1, 2), tree), [])


class LookupTest(SourceCase):
    """The two joins a written `源：` path has to satisfy: root-relative out, file back in."""

    def test_a_path_outside_every_root_is_written_as_its_basename(self):
        # nothing about a file the tree does not hold can be said relatively to it
        self.source("pkg/Widget.java", WIDGET)
        tree = self.mod.SourceDeclarations.of_book()
        self.assertEqual(tree.relative(os.path.join(self.root, "elsewhere", "X.java")), "X.java")

    def test_a_written_path_no_root_has_names_no_file(self):
        self.source("pkg/Widget.java", WIDGET)
        tree = self.mod.SourceDeclarations.of_book()
        self.assertIsNone(tree.absolute("nope/Missing.java"))

    def test_a_configuration_that_cannot_be_read_leaves_no_tree(self):
        with mock.patch.object(
            self.mod._config, "source_roots", side_effect=self.mod._config.ConfigError("坏了")
        ):
            self.assertIsNone(self.mod.SourceDeclarations.of_book())

    def test_a_book_whose_roots_are_all_missing_leaves_no_tree(self):
        with mock.patch.object(
            self.mod._config, "source_roots", return_value=[{"label": "main", "path": "gone"}]
        ):
            self.assertIsNone(self.mod.SourceDeclarations.of_book())

    def test_one_name_each_in_two_files_is_left_to_a_human(self):
        # neither name is a declared type, so the cross-class reading stays silent and the
        # tie between two files is the whole answer: `多候选`
        self.source("pkg/Widget.java", "public class Widget {\n  void render() {}\n}\n")
        self.source("pkg/Gadget.java", "public class Gadget {\n  void compute() {}\n}\n")
        rows = self.survey(
            self.chapter("┌──────────┐\n│ render()  │\n│ compute() │\n└──────────┘")
        )
        self.assertIsNone(rows[0]["candidate"])
        self.assertEqual(rows[0]["reason"], _mdfigures.CANDIDATE_MANY)


class ReadingTest(SourceCase):
    """`--report` and `--propose`: what each chapter holds, and what each figure can say.

    Both are readings, not verdicts: the numbers are what the ratchet would find, and an
    untraceable drawing is reported with the row that can answer for it.
    """

    def three_figures(self) -> str:
        """One traced figure, one sketch and one with nothing: the three counts."""
        path = os.path.join(self.root, "books", "test-book", "manuscript", "ch1-test.md")
        _write(
            path,
            "\n".join(
                [
                    "# 第1章 测试",
                    "",
                    "**图 1-1: 有出处的一张图**",
                    "",
                    "```text",
                    _mdfigures.source_tag("pkg/Widget.java", 1, 6),
                    "┌──┐",
                    "└──┘",
                    "```",
                    "",
                    "**图 1-2: 示意的一张图**",
                    "",
                    "```text",
                    "<!-- 示意：跨类的责任图 -->",
                    "┌──┐",
                    "└──┘",
                    "```",
                    "",
                    "**图 1-3: 无出处的一张图**",
                    "",
                    "```text",
                    "┌──┐",
                    "└──┘",
                    "```",
                    "",
                ]
            ),
        )
        return path

    def test_a_chapter_reads_as_its_three_counts(self):
        path = self.three_figures()
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.report([path]), 0)
        self.assertEqual(
            buffer.getvalue().splitlines(),
            [
                "ch1-test.md · 图 3 · 有出处 1 · 示意 1 · 未标注 1",
                "合计 · 图 3 · 有出处 1 · 示意 1 · 未标注 1",
            ],
        )

    def test_propose_lists_every_open_figure_and_the_next_step_of_a_refusal(self):
        self.source("pkg/Widget.java", WIDGET)
        self.source("pkg/Node.java", NODE)
        path = os.path.join(self.root, "books", "test-book", "manuscript", "ch1-test.md")
        _write(
            path,
            "\n".join(
                [
                    "# 第1章 测试",
                    "",
                    "**图 1-1: 画了两个方法**",
                    "",
                    "```text",
                    *DRAWN.split("\n"),
                    "```",
                    "",
                    "**图 1-2: 画了一个方法**",
                    "",
                    "```text",
                    "┌──────────────┐",
                    "│ Node.link()  │",
                    "└──────────────┘",
                    "```",
                    "",
                    "**图 1-3: 什么都没画名字**",
                    "",
                    "```text",
                    "┌──┐",
                    "└──┘",
                    "```",
                    "",
                    "**图 1-4: 一张示意图**",
                    "",
                    "```text",
                    "<!-- 示意：跨类的责任图 -->",
                    "┌──┐",
                    "└──┘",
                    "```",
                    "",
                ]
            ),
        )
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.propose([path]), 0)
        printed = buffer.getvalue()
        self.assertIn("图 1-1 候选 pkg/Widget.java:1-6 · 省略 1", printed)
        self.assertIn("图 1-2 候选 pkg/Node.java:1-2 · 无省略", printed)
        self.assertIn(f"图 1-3 {_mdfigures.CANDIDATE_NONE} {self.mod.SKETCH_HINT}", printed)
        self.assertNotIn("图 1-4", printed)
        self.assertIn(
            "候选 2 · 多候选 0 · 无候选 1 · 省略过多 0 · 跨度过宽 0 · 已有示意 1", printed
        )

    def test_a_stated_figure_is_described_by_its_statement_not_by_a_suggestion(self):
        row = {"candidate": None, "reason": self.mod.ALREADY_TRACED, "omitted": []}
        self.assertEqual(self.mod._describe(row), self.mod.ALREADY_TRACED)


class LimitTest(unittest.TestCase):
    """A mistyped threshold falls back to the calibrated default, never to a crash."""

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "figure_provenance")

    def test_a_number_from_the_configuration_is_taken(self):
        with mock.patch.dict(self.mod._config.THRESHOLDS, {"provenance_span_stretch_max": 4}):
            self.assertEqual(self.mod._limit("provenance_span_stretch_max", 10.0), 4.0)

    def test_a_mistyped_value_falls_back_to_the_default(self):
        with mock.patch.dict(self.mod._config.THRESHOLDS, {"provenance_span_stretch_max": "wide"}):
            self.assertEqual(self.mod._limit("provenance_span_stretch_max", 10.0), 10.0)


class LedgerShapeTest(LedgerCase):
    """A ledger this command cannot compare against stops it, with the reason."""

    def read_failure(self, text: str) -> str:
        os.makedirs(os.path.dirname(self.ledger), exist_ok=True)
        _write(self.ledger, text)
        self.chapter()
        with self.assertRaises(self.mod._errors.ToolError) as caught:
            self.mod.check([], self.ledger)
        return caught.exception.message

    def test_a_ledger_without_the_json_copy_is_not_comparable(self):
        self.assertIn("无从比对行号", self.read_failure("# 台账\n\n### ch1-test.md\n"))

    def test_an_unclosed_json_copy_is_not_comparable(self):
        self.assertIn("没有闭合", self.read_failure("# 台账\n\n```json\n{}\n"))

    def test_json_that_does_not_parse_is_reported_as_such(self):
        self.assertIn("解析不了", self.read_failure("# 台账\n\n```json\n{坏了}\n```\n"))

    def test_a_record_the_manuscript_cannot_confirm_stops_the_write(self):
        # `--write` renumbers what it measured; a figure the manuscript no longer has is a
        # record no measurement can answer, so the document is left as it is
        self.chapter()
        self.recorded(3, 5, extra=(("9-9", 70, 72),))
        before = _read(self.ledger)
        with redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(self.run_action("--write")[0], 1)
        self.assertIn("手稿里没有这张图", self.run_action("--check")[1])
        self.assertIn("写不进去", errors.getvalue())
        self.assertEqual(_read(self.ledger), before)


class RewriteTest(unittest.TestCase):
    """One line of a ledger each: the json entry and the `（L####）` cell."""

    def test_an_entry_for_a_figure_this_run_did_not_measure_is_left_alone(self):
        line = '  {"chapter": "ch9.md", "figure": "9-9", "caption_line": 3}'
        self.assertEqual(figure_provenance._rewrite_entry(line, {}, {"ch1-test.md"}), (line, 0))

    def test_a_cell_for_a_figure_this_run_did_not_measure_is_left_alone(self):
        line = "| 9-9（L3） | 已移除 |"
        self.assertEqual(
            figure_provenance._rewrite_cell(line, "ch1-test.md", {}, {"ch1-test.md"}), (line, 0)
        )

    def test_a_row_outside_the_measured_chapters_is_not_called_stale(self):
        rows = [
            {
                "half": "json",
                "chapter": "ch9.md",
                "figure": "9-9",
                "field": "caption_line",
                "recorded": 3,
            }
        ]
        self.assertEqual(figure_provenance.drift(rows, {}, {"ch1-test.md"}), [])


class MainTest(unittest.TestCase):
    """`main()` is a dispatcher and a usage check; every verdict lives below it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "figure_provenance")

    def action(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = self.mod.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_each_action_is_dispatched_to_its_own_reading(self):
        # each action names its own reading on the first column of a line, so a dispatcher
        # that swapped two of them cannot pass on the exit code alone
        signatures = {
            "--report": "ch1-test.md · 图 ",
            "--propose": "候选 ",
            "--apply": "写 ",
        }
        for action, signature in signatures.items():
            with self.subTest(action=action):
                code, out, _err = self.action(action)
                self.assertEqual(code, 0)
                self.assertTrue(any(line.startswith(signature) for line in out.splitlines()), out)

    def test_a_chapter_the_book_does_not_have_is_a_usage_error(self):
        code, _out, err = self.action("--report", "--chapter", "nope.md")
        self.assertEqual(code, 2)
        self.assertIn("没有这个手稿文件：nope.md", err)

    def test_a_book_listing_no_chapters_is_a_usage_error(self):
        with mock.patch.object(self.mod._config, "chapter_files", lambda **_kwargs: []):
            code, _out, err = self.action("--report")
        self.assertEqual(code, 2)
        self.assertIn("这本书没有列出任何手稿文件", err)

    def test_the_entry_point_exits_with_the_code_main_returned(self):
        # run as `__main__`, so `sys.exit(_errors.run(main))` is the statement under test
        code, out = _fixture.run_inproc(self.root, "figure_provenance.py", "--report")

        self.assertEqual(code, 0)
        self.assertIn("合计 · 图 ", out)


if __name__ == "__main__":
    unittest.main()
