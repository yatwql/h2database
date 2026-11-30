#!/usr/bin/env python3
"""cover.py: the source-info table is measured, not transcribed.

The first page of every artifact repeats the analyzed tree's version and size, so
those numbers come from the digest's inventory and from the trees themselves; a
hand-edited row is what this suite keeps from coming back.
"""

from __future__ import annotations

import json
import os
import unittest

from _cases import Base

TAGS = ("layer:manuscript", "tier:fast")

COVER = """# 测试之书

> 版本 v0.1 · 2026-01-01 · 1,000 行

## 源代码信息

| 项目 | 数据 |
|------|------|
| 源码版本 | 0.0.0-old |
| 编程语言 | 纯 Java |
| 源文件数 | 1 个 Java 文件 |
| 源码行数 | 1 行 |
| 测试文件数 | 1 个 Java 测试文件 |
| 测试行数 | 1 行 |
| 代码总规模 | 2 个文件 · 2 行 |
| 源码变更 | 2020-01-01（旧记录） |
"""

ROW_LABELS = {
    "version_row": "源码版本",
    "files_row": "源文件数",
    "lines_row": "源码行数",
    "test_files_row": "测试文件数",
    "test_lines_row": "测试行数",
    "total_row": "代码总规模",
    "changed_row": "源码变更",
}


class SourceInfoRowsTest(Base):
    def setUp(self):
        super().setUp()
        self.write("data/manuscript/cover.md", COVER)
        # `[cover]` is its own table, so it can be appended; `[sources]` already
        # exists and a second header would be invalid TOML, so the tree is declared
        # inside it.
        self.append_book_toml(
            "[cover]\n"
            + "\n".join(f'{key} = "{value}"' for key, value in ROW_LABELS.items())
            + "\n"
        )
        path = self.path("data/book/book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.replace("[sources]\n", '[sources]\ntest_root = "tools/test-tree"\n', 1))
        self.write("tools/test-tree/A.java", "class A {\n}\n")
        self.write("tools/test-tree/BTest.java", "class BTest {\n}\n")
        self.write(
            "data/state/source-inventory.json",
            json.dumps(
                {
                    "source_version": "9.9.9-SNAPSHOT",
                    "totals": {"files": 7, "lines": 700},
                }
            ),
        )

    def path(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)

    def cover(self) -> str:
        with open(self.path("data", "manuscript", "cover.md"), encoding="utf-8") as fh:
            return fh.read()

    def test_the_rows_come_from_the_inventory_and_the_trees(self):
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        text = self.cover()
        self.assertIn("| 源码版本 | 9.9.9-SNAPSHOT |", text)
        self.assertIn("| 源文件数 | 7 个 Java 文件 |", text)
        self.assertIn("| 源码行数 | 700 行 |", text)
        self.assertIn("| 测试文件数 | 2 个 Java 测试文件 |", text)
        self.assertIn("| 测试行数 | 4 行 |", text)
        self.assertIn("| 代码总规模 | 9 个文件 · 704 行 |", text)
        self.assertIn("（源清单刷新）", text)
        self.assertNotIn("0.0.0-old", text)

    def test_rows_that_are_not_ordered_by_the_book_are_left_alone(self):
        self.run_script("manuscript/cover.py")
        self.assertIn("| 编程语言 | 纯 Java |", self.cover())

    def test_a_cover_without_the_table_is_not_given_one(self):
        self.write(
            "data/manuscript/cover.md", "# 测试之书\n\n> 版本 v0.1 · 2026-01-01 · 1,000 行\n"
        )
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        self.assertNotIn("源代码信息", self.cover())

    def test_an_unknown_source_version_is_never_written(self):
        os.remove(self.path("data/state/source-inventory.json"))
        self.run_script("manuscript/cover.py")
        self.assertNotIn("unknown", self.cover())

    def test_an_unreadable_inventory_leaves_the_rows_alone(self):
        self.write("data/state/source-inventory.json", "{not json")
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        self.assertIn("| 源码版本 | 0.0.0-old |", self.cover())

    def test_a_preface_with_the_contents_markers_is_rewritten(self):
        self.write(
            "data/manuscript/front/preface.md",
            "# 前言\n\n<!-- generated:contents -->\n| 旧表 |\n<!-- /generated -->\n",
        )
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        with open(self.path("data", "manuscript", "front", "preface.md"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("本书共", text)
        self.assertNotIn("旧表", text)
        self.assertIn("内容概要 1 页重写", out)

    def test_a_missing_test_tree_leaves_the_test_rows_alone(self):
        path = self.path("data/book/book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.replace('test_root = "tools/test-tree"', 'test_root = "tools/absent"'))
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        self.assertIn("| 测试文件数 | 1 个 Java 测试文件 |", self.cover())


if __name__ == "__main__":
    unittest.main()
