#!/usr/bin/env python3
"""Placing a generated diagram: one block, refreshed in place, nothing else touched."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


class FigureBlockTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        state = os.path.join(self.root, "data", "state")
        os.makedirs(state, exist_ok=True)
        with open(os.path.join(state, "source-inventory.json"), "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "packages": {
                        "org.example": {"files": 2, "depends_on": {"org.example.core": 4}},
                        "org.example.core": {"files": 3, "depends_on": {}},
                    }
                },
                fh,
            )
        self.mod = _fixture.load_module(self.root, "figureblocks")

    def chapter(self, text: str) -> str:
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def read(self, path: str) -> str:
        with open(path, encoding="utf-8") as fh:
            return fh.read()

    def test_the_block_lands_inside_the_declared_section(self):
        path = self.chapter(
            "# 第1章 测试章节\n\n## 1.1 模块版图\n\n说明一句。\n\n## 1.2 其它\n\n正文。\n"
        )
        code, out = _fixture.run_inproc(
            self.root, "ingest/figureblocks.py", "--chapter", "ch1-test.md", "--write"
        )
        self.assertEqual(code, 0, out[-300:])
        text = self.read(path)
        self.assertIn("<!-- generated:figure:deps -->", text)
        self.assertIn("org.example.core", text)
        self.assertLess(text.index("模块版图"), text.index("<!-- generated:figure:deps -->"))
        self.assertLess(text.index("<!-- generated:figure:deps -->"), text.index("## 1.2"))

    def test_a_second_write_is_byte_identical(self):
        path = self.chapter("# 第1章 测试章节\n\n## 1.1 模块版图\n\n说明一句。\n")
        for _ in range(2):
            _fixture.run_inproc(
                self.root, "ingest/figureblocks.py", "--chapter", "ch1-test.md", "--write"
            )
        first = self.read(path)
        _fixture.run_inproc(
            self.root, "ingest/figureblocks.py", "--chapter", "ch1-test.md", "--write"
        )
        self.assertEqual(first, self.read(path))

    def test_without_write_the_chapter_is_untouched(self):
        path = self.chapter("# 第1章 测试章节\n\n## 1.1 模块版图\n\n说明一句。\n")
        before = self.read(path)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(["--chapter", "ch1-test.md"])
        self.assertEqual(code, 0)
        self.assertIn("org.example", buffer.getvalue())
        self.assertEqual(self.read(path), before)

    def test_json_reports_the_owned_packages(self):
        self.chapter("# 第1章 测试章节\n\n## 1.1 模块版图\n\n说明一句。\n")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.mod.main(["--chapter", "ch1-test.md", "--json"])
        payload = json.loads(buffer.getvalue())
        self.assertIn("owned", payload)
        self.assertFalse(payload["written"])

    def test_a_chain_block_is_drawn_from_the_chapters_excerpts(self):
        self.chapter("# 第1章 测试章节\n\n## 1.1 模块版图\n\n```java\n// A.java:1\n"
                     "Widget.run();\n```\n")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(["--chapter", "ch1-test.md", "--kind", "chain", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(buffer.getvalue())["kind"], "chain")

    def test_a_block_without_its_section_is_inserted_after_the_title(self):
        updated = self.mod.place("# 第1章 测试\n\n正文一句。\n",
                                 ["<!-- generated:deps -->", "x", "<!-- /generated -->"])
        self.assertIn("<!-- generated:deps -->", updated)
        self.assertLess(updated.index("# 第1章"), updated.index("generated:deps"))

    def test_a_missing_manuscript_is_a_usage_error(self):
        with self.assertRaises(SystemExit):
            self.mod.main(["--chapter", "ch9-missing.md"])


if __name__ == "__main__":
    unittest.main()
