#!/usr/bin/env python3
"""The wide reading, judged in this process.

The commanding tests run `figure_members.py` as a child, so the module's own statements
were invisible to the coverage gate: a subprocess is not measured. These cases call the
same functions in process — same fixture layout, same expectations — and they also pin the
two pure helpers the reading rests on.
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _fixture

TAGS = ("layer:audit", "tier:fast")

CUT = "┌────────────────┐\n│ ValueInt       │\n│ ColverResolver │\n└────────────────┘"
TREE = "class ValueInteger {}\nclass ColumnResolver {}\nclass ValueLong {}\n"
BOOK_TOML = """[book]
title = "测试之书"
version = "0.1"
merged_name = "test-book"

[paths]
manuscript = "data/manuscript"
dist = "dist"
docs = "docs"
tools = "tools"

[chapters]
files = ["ch1-test.md"]

[sources]
src_main = "src/main"
languages = ["java"]
suffixes = {java = ".java"}
"""


def chapter(figure: str, drawing: str, sketch: bool = False) -> str:
    rows = [f"**图 {figure}: 一张图**", "", "```text"]
    if sketch:
        rows.append("<!-- 示意：盒宽切断的那一类只在这条宽判据里看得见 -->")
    rows += [*drawing.split("\n"), "```", ""]
    return "\n".join(rows)


class WideCase(unittest.TestCase):
    """A tree that spells the names, and one chapter drawn too narrow to hold them."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.write("src/main/pkg/Widget.java", TREE)
        self.write("data/book/book.toml", BOOK_TOML)
        self.manuscript(chapter("1-1", CUT))
        self.mod = _fixture.load_module(self.root, "figure_members")

    def write(self, rel: str, text: str) -> None:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def manuscript(self, text: str) -> None:
        self.write("data/manuscript/ch1-test.md", text)

    def known(self) -> set[str]:
        return self.mod.source_names([os.path.join(self.root, "src", "main")])

    def chapter_path(self) -> str:
        return os.path.join(self.root, "data", "manuscript", "ch1-test.md")


class WideCheckTest(WideCase):
    def test_wide_check_counts_wide_and_truncated_apart(self):
        report = self.mod.wide_check([self.chapter_path()], self.known())
        self.assertEqual(report["files"]["ch1-test.md"], {"wide": 2, "truncated": 1})

    def test_wide_check_skips_a_sketch_figure(self):
        self.manuscript(chapter("1-1", CUT, sketch=True))
        report = self.mod.wide_check([self.chapter_path()], self.known())
        self.assertEqual(report["files"]["ch1-test.md"], {"wide": 0, "truncated": 0})


class RatchetTest(WideCase):
    def test_a_rise_is_reported_and_a_fall_is_not(self):
        counts = {"ch1-test.md": {"wide": 2, "truncated": 1}}
        self.assertEqual(
            self.mod.wide_rises(counts, {"ch1-test.md": {"wide": 2, "truncated": 1}}), []
        )
        rises = self.mod.wide_rises(counts, {"ch1-test.md": {"wide": 1, "truncated": 0}})
        self.assertEqual(len(rises), 2)

    def test_save_wide_refuses_a_tree_with_no_names(self):
        self.assertIsNone(self.mod.save_wide({"ch1-test.md": {"wide": 1, "truncated": 0}}, set()))

    def test_no_record_reads_as_no_acceptance(self):
        self.assertEqual(self.mod.accepted_wide(), {})


class PureHelperTest(WideCase):
    def test_a_name_that_ends_at_a_wall_is_cut(self):
        self.assertTrue(self.mod.ends_at_wall("│ ValueInt │", len("│ ValueInt")))
        self.assertFalse(self.mod.ends_at_wall("│ ValueInt ", len("│ ValueInt")))
        self.assertFalse(self.mod.ends_at_wall("ValueInt", len("ValueInt")))

    def test_a_cut_word_that_heads_a_spelled_name_is_found(self):
        found = self.mod.prefix_cuts(["│ Value │"], sorted(self.known()), self.known())
        self.assertIn("Value", found)

    def test_a_complete_label_is_not_a_cut(self):
        found = self.mod.prefix_cuts(["│ ValueInteger │"], sorted(self.known()), self.known())
        self.assertEqual(found, set())


class NarrowReadingTest(WideCase):
    """The default reading sees calls, dotted members and backticked names only."""

    def test_the_narrow_reading_ignores_a_cut_name(self):
        report = self.mod.check([self.chapter_path()], self.known())
        self.assertEqual(report["rows"], [])

    def test_an_invented_name_is_reported_by_the_narrow_reading(self):
        self.manuscript(chapter("1-1", "┌────────────┐\n│ drawBox() │\n└────────────┘"))
        report = self.mod.check([self.chapter_path()], self.known())
        self.assertEqual(len(report["rows"]), 1)
        self.assertEqual(report["rows"][0]["absent"], ["drawBox"])


class MainTest(WideCase):
    def test_the_wide_gate_writes_then_passes(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--wide", "--update-baseline"]), 0)
            self.assertEqual(self.mod.main(["--wide", "--gate"]), 0)

    def test_the_default_reading_runs_and_prints(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main([]), 0)
        self.assertTrue(buffer.getvalue())

    def test_the_gate_flag_needs_the_wide_reading(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.main(["--gate"]), 2)

    def test_json_reports_the_counts(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.main(["--wide", "--json"])
        self.assertIn("ch1-test.md", buffer.getvalue())


class GatePathTest(WideCase):
    """`--gate` judges against the record: a clean record passes, a rise fails."""

    def test_the_gate_passes_once_the_reading_is_recorded(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.main(["--wide", "--update-baseline"]), 0)
            self.assertEqual(self.mod.main(["--wide", "--gate"]), 0)

    def test_the_gate_fails_on_a_name_the_tree_cannot_spell(self):
        with redirect_stdout(io.StringIO()):
            self.mod.main(["--wide", "--update-baseline"])
        self.manuscript(
            chapter("1-1", "┌────────────────┐\n│ newPrepared()  │\n└────────────────┘")
        )
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.main(["--wide", "--gate"])
        self.assertIn("newPrepared", buffer.getvalue())


class UsageTest(WideCase):
    """`--help` and a bad flag are the two exits argparse owns."""

    def test_help_exits_through_argparse(self):
        with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            self.mod.main(["--help"])

    def test_an_unknown_flag_is_refused(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                self.mod.main(["--no-such-flag"])


class AbsentNameTest(WideCase):
    """A humped name the tree cannot spell is `wide`; a cut one is `truncated`."""

    def test_a_name_the_tree_never_spells_is_counted_as_wide(self):
        self.manuscript(
            chapter("1-1", "┌───────────────────┐\n│ MissingThing      │\n└───────────────────┘")
        )
        report = self.mod.wide_check([self.chapter_path()], self.known())
        self.assertEqual(report["files"]["ch1-test.md"], {"wide": 1, "truncated": 0})

    def test_more_than_forty_figures_say_where_to_look(self):
        drawings = "\n".join(
            chapter(f"1-{index}", "┌──────────────┐\n│ MissingThing │\n└──────────────┘")
            for index in range(1, 43)
        )
        self.manuscript(drawings)
        report = self.mod.wide_check([self.chapter_path()], self.known())
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod._print_wide(report)
        self.assertIn("其余", buffer.getvalue())


class RefusalTest(unittest.TestCase):
    """Three refusals: no tree, no names, and a flag that needs `--wide`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.mod = _fixture.load_module(self.root, "figure_members")

    def write(self, rel: str, text: str) -> None:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_update_baseline_exits_two_when_tree_has_no_names(self):
        self.write(
            "data/book/book.toml",
            '[book]\ntitle = "测试之书"\nversion = "0.1"\nmerged_name = "b"\n\n'
            '[paths]\nmanuscript = "data/manuscript"\ndist = "dist"\ndocs = "docs"\ntools = "tools"\n\n'
            '[chapters]\nfiles = ["ch1-test.md"]\n\n'
            '[sources]\nsrc_main = "src/main"\nlanguages = ["java"]\nsuffixes = {java = ".java"}\n',
        )
        self.write("src/main/empty.txt", "")
        self.write("data/manuscript/ch1-test.md", chapter("1-1", CUT))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(self.mod.main(["--wide", "--update-baseline"]), 2)



class TextReportTest(WideCase):
    """The text reading names the counts, so a person can read a run without `--json`."""

    def test_the_wide_report_prints_its_counts(self):
        """The text reading is what a person sees; the exit code is the gate's business."""
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.main(["--wide"])
        report = buffer.getvalue()
        self.assertIn("ch1-test.md", report)
        self.assertIn("宽   2", report)
        self.assertIn("其中疑似切断   1", report)
        self.assertIn("被盒宽切断的 1 个", report)
if __name__ == "__main__":
    unittest.main()
