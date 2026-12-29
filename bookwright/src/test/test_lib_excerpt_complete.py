#!/usr/bin/env python3
"""Complete source excerpts: full method/declaration spans, never unclosed fragments."""

from __future__ import annotations

import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

from lib import _excerpt  # noqa: E402


class CompleteExcerptTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.go = os.path.join(self.root, "sample.go")
        with open(self.go, "w", encoding="utf-8") as fh:
            fh.write(
                "package p\n\n"
                "// Foo does work.\n"
                "func Foo(a int) int {\n"
                "\tif a > 0 {\n"
                "\t\treturn a\n"
                "\t}\n"
                "\treturn 0\n"
                "}\n\n"
                "func Bar() {}\n"
            )
        self.py = os.path.join(self.root, "sample.py")
        with open(self.py, "w", encoding="utf-8") as fh:
            fh.write(
                "class Widget:\n    def run(self):\n        if True:\n            return 1\n\n    def stop(self):\n        pass\n"
            )

    def test_go_method_span_covers_the_whole_body(self):
        span = _excerpt.complete_span("sample.go", 4, root=self.root)
        self.assertEqual(span, (4, 9))
        text = _excerpt.complete_text("sample.go", 4, root=self.root)
        self.assertIn("func Foo(a int) int {", text)
        self.assertTrue(text.rstrip().endswith("}"))
        self.assertEqual(text.count("{"), text.count("}"))
        block = _excerpt.complete_block("sample.go", 4, root=self.root)
        self.assertIn("```go", block)
        self.assertIn("// sample.go:4-9", block)
        self.assertTrue(block.rstrip().endswith("```"))

    def test_a_capped_excerpt_does_not_cite_a_trailing_blank_line(self):
        block = _excerpt.build(self.go, 4, 10)
        self.assertIn("// sample.go:4-9", block)
        self.assertEqual(block.splitlines()[-2], "}")
        self.assertIn("}\n```", block)

    def test_python_method_span_follows_indentation(self):
        span = _excerpt.complete_span("sample.py", 2, root=self.root)
        self.assertEqual(span, (2, 5))
        text = _excerpt.complete_text("sample.py", 2, root=self.root)
        self.assertIn("def run(self):", text)
        self.assertNotIn("def stop", text)
        self.assertEqual(
            text.splitlines(),
            ["    def run(self):", "        if True:", "            return 1"],
        )
        self.assertNotIn("\n\n", text)

    def test_an_unclosed_brace_returns_no_fragment_instead_of_a_partial_body(self):
        broken = os.path.join(self.root, "broken.go")
        with open(broken, "w", encoding="utf-8") as fh:
            fh.write("package p\n\nfunc Broken() {\n\tif true {\n\t\treturn\n")
        self.assertIsNone(_excerpt.complete_span("broken.go", 3, root=self.root))
        self.assertEqual(_excerpt.complete_text("broken.go", 3, root=self.root), "")

    def test_missing_file_and_out_of_range_line_return_none(self):
        self.assertIsNone(_excerpt.complete_span("absent.go", 1, root=self.root))
        self.assertIsNone(_excerpt.complete_span("sample.go", 99, root=self.root))

    def test_a_duplicate_basename_head_keeps_its_tree_relative_path(self):
        nested_dir = os.path.join(self.root, "modules", "foo")
        os.makedirs(nested_dir, exist_ok=True)
        with open(os.path.join(nested_dir, "sample.go"), "w", encoding="utf-8") as fh:
            fh.write("package p\n\nfunc Baz() int {\n\treturn 1\n}\n")
        block = _excerpt.complete_block("modules/foo/sample.go", 3, root=self.root)
        self.assertIn("// modules/foo/sample.go:3-5", block)
        self.assertNotIn("// sample.go:3-5", block)


if __name__ == "__main__":
    unittest.main()
