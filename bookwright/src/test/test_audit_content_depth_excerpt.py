#!/usr/bin/env python3
"""Content depth: code excerpts must still match the source they cite."""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


class ExcerptFreshnessTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.depth = _fixture.load_module(self.root, "content_depth")
        self.source_root = os.path.join(self.root, "h2", "src", "main")
        os.makedirs(os.path.join(self.source_root, "org", "example"), exist_ok=True)
        self.chapter = os.path.join(self.root, "data", "manuscript", "ch1-test.md")

    def write_source(self, rel: str, body: str) -> None:
        path = os.path.join(self.source_root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)

    def append(self, text: str) -> None:
        with open(self.chapter, encoding="utf-8") as fh:
            body = fh.read()
        with open(self.chapter, "w", encoding="utf-8") as fh:
            fh.write(body + "\n" + text + "\n")

    def check(self) -> list[dict]:
        self.depth._config.source_tree = lambda _key: self.source_root
        return self.depth.check_excerpts([self.chapter])

    def test_matching_excerpt_is_accepted(self):
        self.write_source("org/example/Widget.java", "class Widget {\n    void run() {}\n}\n")
        self.append("// Widget.java:2\n```java\nvoid run() {}\n```")
        self.assertEqual(self.check(), [])

    def test_drifted_excerpt_is_reported(self):
        self.write_source("org/example/Widget.java", "class Widget {\n    void stop() {}\n}\n")
        self.append("// Widget.java:2\n```java\nvoid run() {}\n```")
        findings = self.check()
        self.assertTrue(findings)
        self.assertIn("drifted", findings[0]["detail"])

    def test_missing_source_file_is_reported(self):
        self.append("// Ghost.java:1\n```java\nvoid x() {}\n```")
        findings = self.check()
        self.assertTrue(findings)
        self.assertIn("not found", findings[0]["detail"])

    def test_basename_match_finds_the_file_in_another_package(self):
        self.write_source("org/other/Widget.java", "class Widget {\n    void run() {}\n}\n")
        self.append("// Widget.java:2\n```java\nvoid run() {}\n```")
        self.assertEqual(self.check(), [])

    def test_excerpt_without_a_header_is_ignored(self):
        self.append("```java\nvoid run() {}\n```")
        self.assertEqual(self.check(), [])

    def test_an_exact_relative_hit_does_not_consult_the_basename_glob(self):
        self.write_source("Widget.java", "class Widget {\n    void run() {}\n}\n")
        self.append("// Widget.java:2\n```java\nvoid run() {}\n```")
        with mock.patch.object(
            self.depth.glob, "glob", side_effect=AssertionError("basename glob consulted")
        ):
            self.assertEqual(self.check(), [])


class MethodHeadExcerptTest(unittest.TestCase):
    """A case study heads its fence with a method, not with a line range.

    The head names the extent (`content_depth` resolves it against the tree), so the
    fence is checked instead of counted as an unreadable comment.
    """

    SOURCE = (
        "class Widget {\n"
        "    void run() {\n"
        "        int a = 1;\n"
        "        int b = 2;\n"
        "    }\n"
        "\n"
        "    void stop() {\n"
        "        int c = 3;\n"
        "    }\n"
        "}\n"
    )

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.depth = _fixture.load_module(self.root, "content_depth")
        self.source_root = os.path.join(self.root, "h2", "src", "main")
        self.chapter = os.path.join(self.root, "data", "manuscript", "appendix-a-cases.md")
        path = os.path.join(self.source_root, "org", "example", "Widget.java")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.SOURCE)

    def write_fence(self, head: str, body: str) -> None:
        with open(self.chapter, "w", encoding="utf-8") as fh:
            fh.write(f"# 附录 A\n\n```java\n{head}\n{body}\n```\n")

    def check(self) -> list[dict]:
        self.depth._config.source_tree = lambda _key: self.source_root
        return self.depth.check_excerpts([self.chapter])

    def test_a_method_head_is_resolved_to_that_method(self):
        self.write_fence("// org/example/Widget.java:run", "int a = 1;")
        self.assertEqual(self.check(), [])

    def test_a_body_the_method_no_longer_carries_is_reported(self):
        self.write_fence("// org/example/Widget.java:run", "int a = 1;")
        self.assertEqual(self.check(), [])
        self.write_fence("// org/example/Widget.java:run", "int a = 99;")
        findings = self.check()
        self.assertEqual(len(findings), 1, findings)
        self.assertIn("drifted", findings[0]["detail"])

    def test_a_line_from_another_method_does_not_pass_as_the_cited_one(self):
        self.write_fence("// org/example/Widget.java:stop", "int a = 1;")
        findings = self.check()
        self.assertEqual(len(findings), 1, findings)
        self.assertIn("drifted", findings[0]["detail"])

    def test_a_method_name_the_file_does_not_declare_is_reported(self):
        self.write_fence("// org/example/Widget.java:pause", "int a = 1;")
        findings = self.check()
        self.assertEqual(len(findings), 1, findings)
        self.assertIn("method not found", findings[0]["detail"])

    def test_an_elision_lets_the_fence_go_on_into_another_member(self):
        # a case study quotes the entry method, then the member it delegates to
        self.write_fence("// org/example/Widget.java:run", "int a = 1;\n// ...\nint c = 3;")
        self.assertEqual(self.check(), [])

    def test_a_trailing_annotation_after_the_method_name_is_read(self):
        self.write_fence("// org/example/Widget.java:run 关键片段", "int b = 2;")
        self.assertEqual(self.check(), [])


class InventoryFallbackTest(unittest.TestCase):
    """A missing or unreadable inventory degrades to {} instead of raising."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.depth = _fixture.load_module(self.root, "content_depth")
        self.path = os.path.join(self.root, "data", "state", "source-inventory.json")

    def test_a_missing_inventory_reads_as_empty(self):
        if os.path.exists(self.path):
            os.remove(self.path)
        self.assertEqual(self.depth.inventory(), {})

    def test_a_corrupt_inventory_reads_as_empty(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        self.assertEqual(self.depth.inventory(), {})


if __name__ == "__main__":
    unittest.main()
