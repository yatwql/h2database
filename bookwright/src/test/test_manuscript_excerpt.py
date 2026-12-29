#!/usr/bin/env python3
"""The excerpt tool: print a block from the tree, check it, repair its citation.

The value of the command is that its rules are the gate's rules, so a block it prints must
pass and a drift it reports must be one the gate would report. The cases below hold it to
that: printed output is re-checked, a changed line is drift, and a repair retargets the
citation with elisions instead of rewriting the code.
"""

import importlib
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from _cases import FixtureCase

TAGS = ("layer:manuscript", "tier:fast")

SOURCE = (
    "package org.demo;\n"  # 1
    "\n"  # 2
    "class Thing {\n"  # 3
    "    int size;\n"  # 4
    "    /** doc */\n"  # 5
    "    int count;\n"  # 6
    "    void run() {\n"  # 7
    "        size++;\n"  # 8
    "    }\n"  # 9
    "}\n"  # 10
)


class ExcerptToolTest(FixtureCase):
    def setUp(self):
        super().setUp()
        self.source = os.path.join(self.tmp.name, "src", "org", "demo")
        os.makedirs(self.source, exist_ok=True)
        with open(os.path.join(self.source, "Thing.java"), "w", encoding="utf-8") as fh:
            fh.write(SOURCE)
        self.tool = self.module("excerpt")
        self.tool._config.source_tree = lambda *_args: os.path.dirname(os.path.dirname(self.source))

    def manuscript(self, text: str) -> str:
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_a_printed_block_is_ready_to_paste(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.tool.main(["--file", "org/demo/Thing.java", "--lines", "7-9"]), 0)
        block = out.getvalue()
        self.assertIn("// org/demo/Thing.java:7-9", block)
        self.assertIn("```java", block)
        self.assertIn("        size++;", block)

    def test_a_printed_block_passes_the_checker(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.tool.main(["--file", "org/demo/Thing.java", "--lines", "7-9"])
        path = self.manuscript(out.getvalue())
        self.assertEqual(self.tool.check(path), [])

    def test_a_cited_span_that_lost_its_code_is_reported(self):
        path = self.manuscript("```java\n// Thing.java:7-9\nvoid run() { size++; }\n```\n")
        problems = self.tool.check(path)
        self.assertEqual(len(problems), 1)
        self.assertIn("not the cited span", problems[0])

    def test_an_elision_makes_the_body_a_subsequence(self):
        path = self.manuscript(
            "```java\n// Thing.java:3-9\nclass Thing {\n// ...\n    void run() {\n"
            "        size++;\n    }\n```\n"
        )
        self.assertEqual(self.tool.check(path), [])

    def test_an_annotation_does_not_count_as_a_change(self):
        path = self.manuscript(
            "```java\n// Thing.java:7-9\nvoid run() {  // 入口\n"
            "        size++;  // 自增\n    }\n```\n"
        )
        self.assertEqual(self.tool.check(path), [])

    def test_repair_retargets_the_citation_and_marks_the_gap(self):
        # the head promises seven lines and the body shows four of them elsewhere, so the
        # retarget moves it to those lines without widening or narrowing what it claims
        path = self.manuscript(
            "```java\n// Thing.java:1-7\nclass Thing {\n"
            "    void run() {\n        size++;\n    }\n```\n"
        )
        self.assertEqual(len(self.tool.check(path)), 1)
        self.assertEqual(self.tool.repair(path), (1, 0))
        self.assertEqual(self.tool.check(path), [])
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("// Thing.java:3-9", text)
        self.assertIn("// ...", text)

    def test_repair_preserves_the_files_line_breaks(self):
        path = self.manuscript(
            "```java\n// Thing.java:1-7\nclass Thing {\n"
            "    void run() {\n        size++;\n    }\n```\n"
        )
        self.assertEqual(self.tool.repair(path), (1, 0))
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("class Thing {\n// ...\n    void run() {", text)
        self.assertNotIn("\n\n", text)

    def test_repair_keeps_a_tree_relative_head_path(self):
        path = self.manuscript(
            "```java\n// org/demo/Thing.java:1-7\nclass Thing {\n"
            "    void run() {\n        size++;\n    }\n```\n"
        )
        self.assertEqual(self.tool.repair(path), (1, 0))
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("// org/demo/Thing.java:3-9", text)
        self.assertEqual(self.tool.check(path), [])

    def test_a_shown_line_that_is_not_in_the_file_is_not_retargeted(self):
        path = self.manuscript("```java\n// Thing.java:7-9\nvoid stop() {}\n```\n")
        self.assertEqual(self.tool.repair(path), (0, 1))
        self.assertTrue(self.tool.check(path))

    def test_a_blank_line_inside_the_span_compares_equal(self):
        """Two methods separated by a blank line are one honest block."""
        path = self.manuscript(
            "```java\n// Thing.java:5-9\n    /** doc */\n"
            "    int count;\n    void run() {\n        size++;\n    }\n```\n"
        )
        self.assertEqual(self.tool.check(path), [])

    def test_a_method_head_is_left_to_the_depth_audit(self):
        """The head names no line span, so there is no citation here to check or move."""
        path = self.manuscript("```java\n// org/demo/Thing.java:run\n        size++;\n```\n")
        self.assertEqual(self.tool.check(path), [])
        self.assertEqual(self.tool.repair(path), (0, 0))


class ExcerptEdgeTest(FixtureCase):
    def setUp(self):
        super().setUp()
        self.source = os.path.join(self.tmp.name, "src")
        os.makedirs(os.path.join(self.source, "a", "b"), exist_ok=True)
        with open(os.path.join(self.source, "a", "b", "Thing.java"), "w", encoding="utf-8") as fh:
            fh.write(SOURCE)
        self.tool = self.module("excerpt")
        self.tool._config.source_tree = lambda *_args: self.source

    def manuscript(self, text: str) -> str:
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_a_bare_basename_finds_the_file_in_a_subpackage(self):
        self.assertTrue(self.tool.locate("Thing.java").endswith("a/b/Thing.java"))

    def test_a_missing_file_is_an_error_not_a_traceback(self):
        with self.assertRaises(SystemExit) as caught:
            self.tool.locate("Ghost.java")
        self.assertIn("not found", str(caught.exception))

    def test_quoting_outside_the_file_is_refused(self):
        with self.assertRaises(SystemExit) as caught:
            self.tool.block("Thing.java", 9, 99)
        self.assertIn("cannot quote", str(caught.exception))

    def test_a_single_line_quote_has_no_range_in_the_head(self):
        block = self.tool.block("Thing.java", 4)
        self.assertIn("// a/b/Thing.java:4-4", block)
        self.assertIn("int size;", block)

    def test_the_body_reader_skips_an_opening_fence(self):
        lines = ["```java", "// Thing.java:4", "int size;", "```"]
        body, _last = self.tool.bodies(lines, 1)
        self.assertEqual(body, ["int size;"])

    def test_a_fence_with_no_body_yields_an_empty_span(self):
        self.assertEqual(self.tool.bodies(["```java", "```"], 0), ([], 2))

    def test_blank_lines_before_the_closing_fence_are_dropped(self):
        lines = ["```java", "// Thing.java:4", "int size;", "", "```"]
        body, _last = self.tool.bodies(lines, 1)
        self.assertEqual(body, ["int size;"])

    def test_a_head_with_no_range_that_matches_is_not_drift(self):
        self.assertEqual(self.tool.drift_of("Thing.java", 4, None, ["int size;"]), "")

    def test_an_elided_body_line_outside_the_span_is_drift(self):
        reason = self.tool.drift_of("Thing.java", 3, 5, ["class Thing {", "// ...", "notInSpan();"])
        self.assertIn("not inside the cited span", reason)

    def test_a_short_head_that_does_not_match_the_start_is_drift(self):
        path = self.manuscript("```java\n// Thing.java:4\nvoid run() {}\n```\n")
        self.assertIn("does not match", self.tool.check(path)[0])

    def test_a_span_beyond_the_file_is_drift(self):
        path = self.manuscript("```java\n// Thing.java:9-99\nvoid run() {}\n```\n")
        self.assertIn("outside the file", self.tool.check(path)[0])

    def test_a_clean_manuscript_repairs_nothing(self):
        path = self.manuscript(
            "```java\n// Thing.java:7-9\nvoid run() {\n        size++;\n    }\n```\n"
        )
        self.assertEqual(self.tool.repair(path), (0, 0))

    def test_repair_marks_a_gap_between_shown_lines(self):
        path = self.manuscript(
            "```java\n// Thing.java:3-9\nclass Thing {\n"
            "    void run() {\n        size++;\n    }\n```\n"
        )
        self.assertEqual(len(self.tool.check(path)), 1)
        self.assertEqual(self.tool.repair(path), (1, 0))
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("// ...", text)
        self.assertEqual(self.tool.check(path), [])

    def test_repair_keeps_a_comment_only_row(self):
        path = self.manuscript(
            "```java\n// Thing.java:3-9\nclass Thing {\n    // 记一句\n    void run() {\n    }\n```\n"
        )
        self.tool.repair(path)
        with open(path, encoding="utf-8") as fh:
            self.assertIn("// 记一句", fh.read())

    def test_check_mode_exits_one_with_problems_and_zero_without(self):
        bad = self.manuscript("```java\n// Thing.java:7-9\nvoid stop() {}\n```\n")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.tool.main(["--check", bad]), 1)
        good = self.manuscript(
            "```java\n// Thing.java:7-9\nvoid run() {\n        size++;\n    }\n```\n"
        )
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.tool.main(["--check", good]), 0)

    def test_repair_mode_reports_what_it_changed(self):
        path = self.manuscript(
            "```java\n// Thing.java:3-9\nclass Thing {\n    void run() {\n    }\n```\n"
        )
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.tool.main(["--repair", path]), 0)
        self.assertIn("repaired 1", out.getvalue())

    def test_repair_mode_exits_one_when_an_excerpt_cannot_be_retargeted(self):
        """A repair that left something behind is not a clean run, and says so."""
        path = self.manuscript("```java\n// Thing.java:7-9\nvoid stop() {}\n```\n")
        before = open(path, encoding="utf-8").read()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.tool.main(["--repair", path]), 1)
        self.assertIn("cannot retarget", out.getvalue())
        self.assertIn("could not retarget 1 excerpt(s)", out.getvalue())
        self.assertEqual(open(path, encoding="utf-8").read(), before)

    def test_no_arguments_is_a_usage_error(self):
        with self.assertRaises(SystemExit):
            with redirect_stdout(io.StringIO()):
                self.tool.main([])


OPEN_METHOD = [
    "    static Store open(String name) {",
    "        return new Store(name);",
    "    }",
]


def store_source(at: tuple[int, ...], total: int) -> str:
    """A synthetic source of `total` lines, holding `OPEN_METHOD` at each 1-based start."""
    rows = [f"    int field{index};" for index in range(1, total + 1)]
    for start in at:
        rows[start - 1 : start - 1 + len(OPEN_METHOD)] = OPEN_METHOD
    return "\n".join(rows) + "\n"


class RepairRetargetTest(FixtureCase):
    """A retarget starts next to the cited span, and keeps the length the head promised."""

    def setUp(self):
        super().setUp()
        self.tree = os.path.join(self.tmp.name, "src")
        os.makedirs(os.path.join(self.tree, "org", "demo"), exist_ok=True)
        self.tool = self.module("excerpt")
        self.tool._config.source_tree = lambda *_args: self.tree

    def source(self, text: str) -> None:
        path = os.path.join(self.tree, "org", "demo", "Store.java")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def manuscript(self, head: str, body: list[str]) -> str:
        text = "```java\n" + head + "\n" + "".join(row + "\n" for row in body) + "```\n"
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def read(self, path: str) -> str:
        with open(path, encoding="utf-8") as fh:
            return fh.read()

    def test_a_shown_line_that_is_nowhere_in_the_source_is_refused(self):
        """首行在源里有、后一行没有：整段不算命中，文件不动。"""
        self.source("class Store {\n    void gone() {\n    }\n")
        path = self.manuscript(
            "// Store.java:1-2", ["void gone() {", "throw new IllegalStateException();"]
        )
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.tool.repair(path), (0, 1))
        self.assertIn("void gone()", self.read(path))

    def test_the_retarget_refuses_an_empty_body_and_a_missing_anchor(self):
        """两条防御分支：没有展示行、或首行在源里根本找不到。"""
        self.assertEqual(
            self.tool._retarget([], ["a"], 1, 1), ([], "shown lines are not in the file")
        )
        self.assertEqual(
            self.tool._retarget(["void gone() {"], ["a", "b"], 1, 1),
            ([], "shown lines are not in the file"),
        )

    def test_a_copy_at_the_wrong_length_everywhere_is_refused(self):
        """每处副本都比声明的跨度长，宁可不改，也不改成一个对不上的引用。"""
        self.source(store_source((4, 44), 60))
        path = self.manuscript("// Store.java:40-40", OPEN_METHOD)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.tool.repair(path), (0, 1))
        self.assertIn("Store.java:40-40", self.read(path))

    def test_a_line_shown_twice_is_retargeted_to_the_copy_near_the_span(self):
        self.source(store_source((4, 44), 60))
        path = self.manuscript("// Store.java:40-42", OPEN_METHOD)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.tool.repair(path), (1, 0))
        text = self.read(path)
        self.assertIn("// Store.java:44-46", text)
        self.assertNotIn("// Store.java:4-6", text)
        self.assertEqual(self.tool.check(path), [])

    def test_a_copy_outside_the_window_is_found_in_the_whole_file(self):
        self.source(store_source((6,), 120))
        path = self.manuscript("// Store.java:90-92", OPEN_METHOD)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(self.tool.repair(path), (1, 0))
        text = self.read(path)
        self.assertIn("// Store.java:6-8", text)
        self.assertEqual(self.tool.check(path), [])

    def test_a_retarget_that_would_change_the_span_length_is_refused(self):
        self.source(store_source((6,), 120))
        path = self.manuscript("// Store.java:60-71", OPEN_METHOD)
        before = self.read(path)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.tool.repair(path), (0, 1))
        self.assertEqual(self.read(path), before)
        self.assertIn("without changing its length", out.getvalue())

    def test_a_body_whose_lines_are_missing_is_left_alone_and_reported(self):
        self.source(store_source((4,), 60))
        path = self.manuscript(
            "// Store.java:40-42", ["    static Store close() {", *OPEN_METHOD[1:]]
        )
        before = self.read(path)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.tool.repair(path), (0, 1))
        self.assertEqual(self.read(path), before)
        self.assertIn("shown lines are not in the file", out.getvalue())

    def test_an_elided_excerpt_matches_source_lines_that_carry_comments(self):
        """A trailing source comment is not a different line; nor is a comment row."""
        self.source(
            "class Store {\n"
            "    int size;  // cached size\n"
            "    // count keeps the entries\n"
            "    int count;  // number of entries\n"
            "}\n"
        )
        path = self.manuscript(
            "// Store.java:1-5",
            ["class Store {", "    int size;", "// ...", "}"],
        )
        self.assertEqual(self.tool.check(path), [])
        self.assertEqual(self.tool.repair(path), (0, 0))

    def test_a_retarget_matches_source_lines_that_carry_trailing_comments(self):
        self.source(
            "class Store {\n"
            "    int size;  // cached size\n"
            "    void run() {\n"
            "        size++;  // bump\n"
            "    }\n"
            "}\n"
        )
        path = self.manuscript(
            "// Store.java:1-5",
            ["class Store {", "    void run() {", "        size++;", "    }"],
        )
        self.assertEqual(self.tool.repair(path), (1, 0))
        self.assertIn("// Store.java:1-5", self.read(path))
        self.assertEqual(self.tool.check(path), [])

    def test_a_short_head_matches_a_source_line_that_carries_a_trailing_comment(self):
        self.source("class Store {\n    int size;  // cached size\n}\n")
        path = self.manuscript("// Store.java:2", ["    int size;"])
        self.assertEqual(self.tool.check(path), [])


class SuffixLangTest(unittest.TestCase):
    """The fence language follows the book's declared suffix map, not a builtin table."""

    def setUp(self):
        self.excerpt = importlib.import_module("lib._excerpt")

    def test_a_declared_suffix_gets_its_declared_language(self):
        self.assertEqual(self.excerpt.lang_of("org/demo/Thing.sc", {"c": ".sc"}), "c")

    def test_an_undeclared_suffix_falls_back_to_the_builtin_table(self):
        self.assertEqual(self.excerpt.lang_of("org/demo/Thing.kt", {"c": ".sc"}), "kotlin")

    def test_a_book_declaring_nothing_falls_back_for_known_suffixes(self):
        self.assertEqual(self.excerpt.lang_of("org/demo/Thing.java", {}), "java")

    def test_an_unknown_suffix_gets_no_label_rather_than_a_wrong_one(self):
        self.assertEqual(self.excerpt.lang_of("notes.xyz", {}), "")

    def test_an_unreadable_suffix_map_falls_back_to_the_builtin_table(self):
        error = self.excerpt._config.ConfigError
        sources = mock.Mock()
        sources.get.side_effect = error("no book")
        stub = mock.Mock(SOURCES=sources, ConfigError=error)
        with mock.patch.object(self.excerpt, "_config", stub):
            self.assertEqual(self.excerpt.lang_of("org/demo/Thing.java"), "java")


class SpanResolutionTest(unittest.TestCase):
    """A span outside the file is refused; inside it, the window is clamped."""

    def setUp(self):
        self.excerpt = importlib.import_module("lib._excerpt")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "Thing.java")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("one\ntwo\nthree\n")

    def test_a_span_past_the_end_builds_nothing(self):
        self.assertEqual(self.excerpt.build(self.path, 2, 9), "")

    def test_a_file_that_is_not_there_builds_nothing(self):
        with mock.patch.object(self.excerpt, "locate", side_effect=FileNotFoundError("x")):
            self.assertEqual(self.excerpt.block("nope.java", 1), "")

    def test_a_line_past_the_end_has_no_span(self):
        with mock.patch.object(self.excerpt, "locate", return_value=self.path):
            self.assertIsNone(self.excerpt.first_span("Thing.java", 9))

    def test_a_span_is_clamped_to_the_file(self):
        with mock.patch.object(self.excerpt, "locate", return_value=self.path):
            self.assertEqual(self.excerpt.first_span("Thing.java", 3, span=2), (2, 3))

    def test_a_located_name_produces_its_block(self):
        with mock.patch.object(self.excerpt, "locate", return_value=self.path):
            block = self.excerpt.block("Thing.java", 1, 2)
        self.assertEqual(block.splitlines()[0], "```java")
        self.assertIn("two", block)

    def test_python_excerpt_uses_a_python_comment_for_its_citation(self):
        path = os.path.join(self.tmp.name, "Thing.py")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("one = 1\ntwo = 2\n")
        block = self.excerpt.build(path, 1, 2)
        self.assertEqual(block.splitlines()[0], "```python")
        self.assertEqual(block.splitlines()[1], "# Thing.py:1-2")


if __name__ == "__main__":
    unittest.main()
