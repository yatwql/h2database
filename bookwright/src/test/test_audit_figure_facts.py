#!/usr/bin/env python3
"""The figure-content gate: what it compares, and which chapters the ratchet reaches.

Two questions are asked here and they are separate. *Is a traced figure still equal to
the source it names* is always asked, over every manuscript. *Must this chapter's figures
be traced at all* is asked only for the chapters `book.toml [figures].provenance_required`
names, so a book mid-campaign cannot fail a run over a chapter nobody has reached yet.

Each case builds the tree `figure_facts` reads — the book's own `data/manuscript` beside a
source root — because the gate compares a drawing against a file, and the shared fixture
book carries no source tree. A case with two books in one container pins the other half:
the gate reads the active book only, with that book's ratchet list and that book's tree.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

from audit import figure_facts  # noqa: E402
from lib import _mdfigures  # noqa: E402

SOURCE = "public class Widget {\n  private int count;\n  void run() {}\n}\n"
# A drawing that carries every name the range declares, and one that has lost a field:
# the second is the defect the gate exists for.
DRAWN = "┌─────────────┐\n│ Widget      │\n│ count       │\n│ run()       │\n└─────────────┘"
LOST = "┌─────────────┐\n│ Widget      │\n│ run()       │\n└─────────────┘"
# One class, drawn: the range and the picture are about the same declaration.
DRAWN_ONE_CLASS = "┌─────────────────┐\n│ Widget.run()    │\n└─────────────────┘"
# A responsibility map across three classes: what `示意：` is for.
MAP = (
    "┌────────────────┐\n│ Widget.run()   │\n│ count          │\n├────────────────┤\n"
    "│ Gadget.open()  │\n├────────────────┤\n│ Sprocket.close │\n└────────────────┘"
)
SKETCH = "<!-- 示意：三个组件的职责与委派关系 -->\n"
# The 6-68 shape: one class's method, whose printed signature mentions another type.
SIGNATURE = "┌──────────────────────────────┐\n│ run(Filter[] filters)        │\n└──────────────────────────────┘"


def chapter(figure: str, drawing: str, tag: str | None = None) -> str:
    """One captioned `text` figure, traced when `tag` names a range.

    The row is written by `_mdfigures.source_tag`, not spelled out here: the gate has to
    read the line the writer emits, and a case that typed the marker itself would go on
    passing after the two spellings parted.
    """
    rows = [f"**图 {figure}: 一张图**", "", "```text"]
    if tag:
        path, span = tag.split(":")
        start, end = span.split("-")
        rows.append(_mdfigures.source_tag(path, int(start), int(end)))
    rows += [*drawing.split("\n"), "```", ""]
    return "\n".join(rows)


class FigureFactsCase(unittest.TestCase):
    """A two-chapter book over one source file; the ratchet list is the class's."""

    required: list[str] | None = None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.write("src/main/pkg/Widget.java", SOURCE)
        self.write_book(self.required)
        # every chapter the book lists exists, as it does in a real book: the gate reads
        # the book's files, and a case that writes only the one it is about must not be
        # judged on a file that is missing by construction
        for name in ("ch1-test.md", "ch2-test.md"):
            self.manuscript(name, "# 一章\n\n正文。\n")

    def write(self, rel: str, text: str) -> None:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def write_book(self, required: list[str] | None) -> None:
        """The book the gate loads: no `[figures]` table when nothing is required."""
        rows = [
            "[book]",
            'title = "测试之书"',
            'version = "0.1"',
            'merged_name = "test-book"',
            "",
            "[paths]",
            'manuscript = "data/manuscript"',
            'dist = "dist"',
            'docs = "docs"',
            'tools = "tools"',
            "",
            "[chapters]",
            'files = ["ch1-test.md", "ch2-test.md"]',
            "",
            "[sources]",
            'src_main = "src/main"',
            'languages = ["java"]',
            'suffixes = {java = ".java"}',
            "",
        ]
        if required is not None:
            listed = ", ".join(f'"{name}"' for name in required)
            rows += ["[figures]", f"provenance_required = [{listed}]", ""]
        self.write("data/book/book.toml", "\n".join(rows))

    def manuscript(self, name: str, *figures: str) -> None:
        self.write(f"data/manuscript/{name}", "\n".join(figures))

    def gate(self, *args: str) -> tuple[int, dict]:
        """Run `figure_facts` over this tree; returns (exit code, parsed report).

        In process, not as a child: the coverage gate measures this process, and a gate
        exercised only through `_fixture.run` reads as untested code.
        """
        module = _fixture.load_module(self.root, "figure_facts")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = module.main(["--json", *args])
        return code, json.loads(buffer.getvalue())


class UntracedChapterTest(FigureFactsCase):
    """The ratchet: a chapter on the list must be traced, and one off it must not."""

    required = ["ch1-test.md"]

    def test_a_listed_chapter_with_an_untraced_figure_fails(self):
        self.manuscript("ch1-test.md", chapter("1-1", DRAWN))
        self.manuscript("ch2-test.md", chapter("2-1", DRAWN))
        code, report = self.gate("--require-provenance")
        self.assertEqual(code, 1)
        self.assertFalse(report["ok"])
        self.assertEqual([row["path"] for row in report["required_untraced"]], ["ch1-test.md"])

    def test_the_same_figure_passes_when_the_flag_is_not_given(self):
        # the list is the whole of the requirement, and the flag is what asks it
        self.manuscript("ch1-test.md", chapter("1-1", DRAWN))
        self.manuscript("ch2-test.md", chapter("2-1", DRAWN))
        code, report = self.gate()
        self.assertEqual(code, 0)
        self.assertTrue(report["ok"])
        self.assertEqual(len(report["untraced"]), 2)

    def test_a_chapter_off_the_list_is_exempt(self):
        self.manuscript("ch1-test.md", chapter("1-1", DRAWN, "pkg/Widget.java:1-4"))
        self.manuscript("ch2-test.md", chapter("2-1", DRAWN))
        code, report = self.gate("--require-provenance")
        self.assertEqual(code, 0)
        self.assertEqual(report["required_untraced"], [])
        self.assertEqual([row["path"] for row in report["untraced"]], ["ch2-test.md"])

    def test_a_listed_chapter_that_does_not_exist_is_stale_and_fails(self):
        # a gate nothing can reach: the chapter was renamed, and the ratchet would
        # otherwise report green over a chapter it never read
        self.manuscript("ch1-test.md", chapter("1-1", DRAWN, "pkg/Widget.java:1-4"))
        self.manuscript("ch2-test.md", chapter("2-1", DRAWN))
        self.write_book(["gone-test.md"])
        code, report = self.gate("--require-provenance")
        self.assertEqual(code, 1)
        self.assertEqual(report["stale_chapters"], ["gone-test.md"])


class TraceStillCheckedTest(FigureFactsCase):
    """No list is not no check: a traced drawing is compared either way."""

    required = []

    def test_an_empty_list_requires_nothing(self):
        self.manuscript("ch1-test.md", chapter("1-1", DRAWN))
        self.manuscript("ch2-test.md", chapter("2-1", DRAWN))
        code, report = self.gate("--require-provenance")
        self.assertEqual(code, 0)
        self.assertEqual(report["required"], [])
        self.assertEqual(len(report["untraced"]), 2)

    def test_a_traced_figure_that_lost_a_field_still_fails(self):
        self.manuscript("ch1-test.md", chapter("1-1", LOST, "pkg/Widget.java:1-4"))
        self.manuscript("ch2-test.md", chapter("2-1", DRAWN))
        code, report = self.gate("--require-provenance")
        self.assertEqual(code, 1)
        self.assertEqual([row["missing"] for row in report["missing"]], [["count"]])


class NoListTest(FigureFactsCase):
    """An absent list is the same answer as an empty one: nothing is required."""

    required = None

    def test_a_book_without_the_table_requires_nothing_and_still_checks(self):
        self.manuscript("ch1-test.md", chapter("1-1", DRAWN))
        self.manuscript("ch2-test.md", chapter("2-1", LOST, "pkg/Widget.java:1-4"))
        code, report = self.gate("--require-provenance")
        self.assertEqual(code, 1)
        self.assertEqual(report["required"], [])
        self.assertEqual([row["path"] for row in report["untraced"]], ["ch1-test.md"])
        self.assertEqual([row["path"] for row in report["missing"]], ["ch2-test.md"])


class OneDrawingManyTypesTest(FigureFactsCase):
    """A `源：` row speaks for the drawing: one file's range, or a sketch, not both.

    The content check above asks whether the members a figure names still exist. This one
    asks the other half of the same question: does the range the figure declares have
    anything to do with it? A responsibility map across three classes renders no range of
    the source, so it carries `示意：` — a single range on such a map is a fact about one
    box that reads as a fact about the whole figure.

    The accepted counts are a baseline (`baselines/figure-ranges.json`), so a case that
    expects a finding writes the book's own accepted table; a book with none accepts 0.
    """

    required = []

    def setUp(self):
        super().setUp()
        self.write("src/main/pkg/Gadget.java", SOURCE.replace("Widget", "Gadget"))
        self.write("src/main/pkg/Sprocket.java", SOURCE.replace("Widget", "Sprocket"))
        # a type the 6-68 shape only mentions: `Filter[]` is a signature, not a box
        self.write("src/main/pkg/Filter.java", "public class Filter {\n  int size;\n}\n")

    def accept(self, counts: dict[str, int], figures: list[str] | None = None) -> None:
        """The book's accepted multi-type tags, in the shape the baseline file holds."""
        payload = {
            "schema": 1,
            "gate": "figure_facts",
            "kind": "counts",
            "keyed_by": "manuscript-path",
            "files": counts,
        }
        if figures is not None:
            payload["figures"] = figures
        self.write("data/baselines/figure-ranges.json", json.dumps(payload, ensure_ascii=False))

    def test_a_range_that_declares_what_the_drawing_shows_passes(self):
        self.manuscript("ch1-test.md", chapter("1-1", DRAWN_ONE_CLASS, "pkg/Widget.java:3-3"))
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["unrelated"], [])

    def test_a_single_range_on_a_three_class_map_fails_for_the_multi_type_reason(self):
        # the 7-2 shape: one `源：` row on a map of three classes. The range does declare a
        # name the drawing shows, so the floor is satisfied — the failure has to come from
        # the drawing spanning files, not from a missing member.
        self.manuscript("ch1-test.md", chapter("1-1", MAP, "pkg/Widget.java:1-2"))
        code, report = self.gate()
        self.assertEqual(code, 1)
        self.assertEqual(
            [row["reason"] for row in report["unrelated"]],
            [figure_facts.TAG_SPANS_TYPES],
        )
        self.assertEqual(report["missing"], [])

    def test_a_range_that_declares_nothing_the_drawing_names_fails_the_floor(self):
        self.manuscript("ch1-test.md", chapter("1-1", DRAWN_ONE_CLASS, "pkg/Widget.java:2-2"))
        code, report = self.gate()
        self.assertEqual(code, 1)
        self.assertEqual(
            [row["reason"] for row in report["unrelated"]], [figure_facts.TAG_IS_ANOTHER_FIGURE]
        )

    def test_a_declared_sketch_is_not_judged(self):
        self.manuscript("ch1-test.md", chapter("1-1", SKETCH + MAP, "pkg/Widget.java:1-2"))
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["unrelated"], [])
        self.assertEqual(len(report["sketches"]), 1)

    def test_one_type_mentioned_in_a_signature_is_not_a_second_drawing(self):
        # 6-68's shape, pinned: the range renders one class's method and the signature it
        # prints mentions another type. A mention is not a drawing, and calling it one
        # would demand `示意：` of a figure that is a faithful single-class rendering.
        self.manuscript("ch1-test.md", chapter("1-1", SIGNATURE, "pkg/Widget.java:3-3"))
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["unrelated"], [])

    def test_the_accepted_count_is_what_passes_and_a_rise_is_what_fails(self):
        self.manuscript("ch1-test.md", chapter("1-1", MAP, "pkg/Widget.java:1-2"))
        self.accept({})
        code, report = self.gate()
        self.assertEqual(code, 1)
        self.assertEqual(report["range_rises"], ["ch1-test.md 1 张 > 已接受 0 张"])
        self.accept({"ch1-test.md": 1})
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["range_rises"], [])
        self.assertEqual(len(report["unrelated"]), 1)

    def test_accepting_more_than_was_found_passes(self):
        # a count may fall and never rise: the recorded number is a ceiling, so fixing a
        # figure and leaving the baseline alone cannot turn the gate red
        self.manuscript("ch1-test.md", chapter("1-1", MAP, "pkg/Widget.java:1-2"))
        self.accept({"ch1-test.md": 4})
        code, report = self.gate()
        self.assertEqual(code, 0, report)

    def test_a_baseline_whose_halves_disagree_is_reported(self):
        # the counts drive the gate while the id list is what a reviewer reads: after a
        # renumbering the two named different figures and nothing said so
        self.manuscript("ch1-test.md", chapter("1-1", MAP, "pkg/Widget.java:1-2"))
        self.accept({"ch1-test.md": 1}, ["1-1", "1-2"])
        code, report = self.gate()
        self.assertEqual(code, 1)
        self.assertIn("基线自相矛盾", report["baseline_drift"])

    def test_halves_that_agree_are_not_drift(self):
        self.manuscript("ch1-test.md", chapter("1-1", MAP, "pkg/Widget.java:1-2"))
        self.accept({"ch1-test.md": 1}, ["1-1"])
        code, report = self.gate()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["baseline_drift"], "")


class TwoBooksInOneContainerTest(unittest.TestCase):
    """Two books in one container: the reading is the active book's, and only its.

    The gate used to collect `books/*/manuscript` off the toolchain directory and judge
    every book it found against one book's `[figures].provenance_required` and one book's
    source tree: the second book's drawings were compared against files it never cites,
    and its chapters were required or exempt by another book's decision. Both halves are
    pinned here — the two books differ in what they require *and* in what their trees
    declare — and the run is the second book, so a leak of either would show.
    """

    # One `Widget.java` per book, and the two disagree about `size`: read against the
    # first book's tree, the second book's traced figure has lost a member it never drew.
    FIRST = "public class Widget {\n  int count;\n  void run() {}\n}\n"
    SECOND = "public class Widget {\n  int size;\n}\n"
    SIZE = "┌─────────────┐\n│ Widget      │\n│ size        │\n└─────────────┘"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.book("book-a", tree="src-a", source=self.FIRST, required="ch1.md")
        self.manuscript("book-a", "ch1.md", chapter("1-1", DRAWN))
        self.book("book-b", tree="src-b", source=self.SECOND, required=None)
        self.manuscript("book-b", "ch1.md", chapter("1-1", DRAWN))
        self.manuscript("book-b", "ch2.md", chapter("2-1", self.SIZE, "pkg/Widget.java:1-2"))

    def write(self, rel: str, text: str) -> str:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def book(self, name: str, tree: str, source: str, required: str | None) -> None:
        """One book of the container: its identity, its own tree, its own ratchet."""
        rows = [
            "[book]",
            f'title = "{name}"',
            'version = "0.1"',
            f'merged_name = "{name}"',
            "",
            "[paths]",
            'manuscript = "manuscript"',
            'dist = "dist"',
            'docs = "docs"',
            "",
            "[chapters]",
            'files = ["ch1.md", "ch2.md"]',
            "",
            "[sources]",
            f'src_main = "{tree}"',
            'languages = ["java"]',
            'suffixes = {java = ".java"}',
            "",
        ]
        if required:
            rows += ["[figures]", f'provenance_required = ["{required}"]', ""]
        self.write(f"books/{name}/meta/book.toml", "\n".join(rows))
        self.write(f"books/{name}/{tree}/pkg/Widget.java", source)

    def manuscript(self, book: str, name: str, *figures: str) -> None:
        self.write(f"books/{book}/manuscript/{name}", "\n".join(figures))

    def gate(self, *args: str) -> tuple[int, dict]:
        """Run `figure_facts` on the second book, as a process bound to it would."""
        proc = _fixture.run(
            os.path.join(self.root, "books", "book-b"), "figure_facts.py", "--json", *args
        )
        self.assertEqual(proc.stderr, "", proc.stderr)
        return proc.returncode, json.loads(proc.stdout)

    def test_only_the_active_books_manuscripts_are_read(self):
        # the first book's chapter is a figure too, and it must not be counted here
        _code, report = self.gate()
        self.assertEqual(report["figures"], 2)
        self.assertEqual([row["path"] for row in report["untraced"]], ["ch1.md"])

    def test_the_ratchet_list_is_the_active_books(self):
        # the first book requires `ch1.md`, which is exactly the chapter that is untraced
        # here; the second book requires nothing, so the flag has nothing to fail
        code, report = self.gate("--require-provenance")
        self.assertEqual(report["required"], [])
        self.assertEqual(report["required_untraced"], [])
        self.assertEqual(code, 0, report)

    def test_a_traced_figure_is_judged_against_the_active_books_tree(self):
        # `size` is declared in the second book's tree and nowhere in the first's: the
        # same range read against the first book would report the drawing as incomplete
        code, report = self.gate()
        self.assertEqual(len(report["traced"]), 1)
        self.assertEqual(report["missing"], [])
        self.assertEqual(report["unreadable"], [])
        self.assertEqual(code, 0, report)


class PureReadingTest(FigureFactsCase):
    """The four helpers the gate is built from, called directly."""

    def test_figures_reads_the_caption_and_the_tag(self):
        text = chapter("1-1", DRAWN, tag="pkg/Widget.java:1-4")
        found = figure_facts.figures(text, "ch1-test.md")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["figure"], "1-1")
        self.assertEqual(found[0]["range"], (1, 4))

    def test_an_omission_row_is_read_as_its_text(self):
        self.assertEqual(figure_facts.omissions("省略：count、run()"), "count、run()")
        self.assertEqual(figure_facts.omissions(DRAWN), "")

    def test_range_counts_groups_by_path(self):
        rows = [{"path": "a.md"}, {"path": "a.md"}, {"path": "b.md"}]
        self.assertEqual(figure_facts.range_counts(rows), {"a.md": 2, "b.md": 1})

    def test_the_recorded_ranges_are_read_as_two_views_of_one_file(self):
        ranges = figure_facts.accepted_ranges()
        self.assertIsInstance(ranges, dict)
        self.assertIsInstance(figure_facts.accepted_range_figures(), set)


class ReportLinesTest(unittest.TestCase):
    """The human reading names each defect by its kind."""

    def report(self, **overrides):
        base = {
            "figures": 2,
            "traced": [{"figure": "1-1"}],
            "untraced": [{"figure": "1-2"}],
            "required": {"ch1-test.md"},
            "missing": [{"path": "ch1-test.md", "line": 3, "figure": "1-1", "missing": ["run"]}],
            "unreadable": [{"path": "ch1-test.md", "figure": "1-2", "source": "nope.java"}],
            "unrelated": [{"path": "ch1-test.md", "line": 9, "figure": "1-2", "reason": "跨类型"}],
            "accepted_ranges": {"ch1-test.md": 1},
            "accepted_figures": {"1-2"},
            "range_rises": ["ch1-test.md：3 > 已接受 1"],
        }
        base.update(overrides)
        return base

    def test_every_kind_gets_a_line(self):
        text = "\n".join(figure_facts.report_lines(self.report(), [], []))
        for fragment in ("丢内容", "源不可读", "出处无关", "出处必填章节", "多类型出处"):
            self.assertIn(fragment, text)

    def test_a_clean_report_is_one_line(self):
        clean = self.report(
            untraced=[], missing=[], unreadable=[], unrelated=[], accepted_ranges={}
        )
        text = "\n".join(figure_facts.report_lines(clean, [], []))
        self.assertIn("图 2 张", text)
        self.assertNotIn("丢内容", text)


class TextReportMainTest(FigureFactsCase):
    """`main` without `--json` prints the reading a person reads."""

    def test_the_text_reading_names_the_figures_it_judged(self):
        self.manuscript("ch1-test.md", chapter("1-1", DRAWN))
        module = _fixture.load_module(self.root, "figure_facts")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = module.main([])
        self.assertIn(code, (0, 1))
        self.assertIn("图 1 张", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
