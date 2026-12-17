#!/usr/bin/env python3
"""Per-chapter whitelist of generated blocks (`[chapters.generated_blocks]`).

The skeleton decides which blocks a chapter could carry; the book decides which of
them it wants. A declared chapter inserts only the blocks it names (an empty list:
none), an undeclared chapter keeps the whole set it had before the table existed, and
a declared name the skeleton does not offer fails loudly instead of inserting nothing.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

PROSE = """# 第1章 示例总览

## 1.1 模块版图

手写的模块版图，一个字都不该被改动。

## 1.3 关键 API 与源码坐标

手写的入口表。
"""


class ChapterWhitelistTest(unittest.TestCase):
    """What a chapter declares decides which generated blocks reach it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.book_toml = os.path.join(self.root, "data", "book", "book.toml")
        with open(self.book_toml, encoding="utf-8") as handle:
            self.undeclared_toml = handle.read()
        self.chapters = _fixture.load_module(self.root, "chapters")
        self.name = next(iter(self.chapters.CHAPTER_SPEC))
        self.path = os.path.join(self.root, "data", "manuscript", self.name)
        self.outline = {"chapters": [{"file": self.name, "packages": {}, "source_lines": 10}]}
        skeleton = self.chapters.render_chapter(self.outline["chapters"][0])
        self.block_names = list(self.chapters.factblocks.blocks_from_skeleton(skeleton))
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(PROSE)

    def declare(self, table: dict[str, list[str]]) -> None:
        """Write `[chapters.generated_blocks]` into the fixture book and reload it."""
        text = (
            self.undeclared_toml
            + "\n[chapters.generated_blocks]\n"
            + "".join(f'"{name}" = {json.dumps(blocks)}\n' for name, blocks in table.items())
        )
        with open(self.book_toml, "w", encoding="utf-8") as handle:
            handle.write(text)
        self.chapters = _fixture.load_module(self.root, "chapters")

    def args(
        self,
        *,
        insert: bool = False,
        apply: bool = False,
        block: str | None = None,
        at: str | None = None,
    ) -> argparse.Namespace:
        return argparse.Namespace(
            only=None,
            check_markers=not insert,
            insert_markers=insert,
            apply=apply,
            block=block,
            at=at,
        )

    def run_mode(self, **kwargs) -> str:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.chapters._marker_mode(self.outline, self.args(**kwargs))
        return buffer.getvalue()

    def marked(self) -> str:
        with open(self.path, encoding="utf-8") as handle:
            return handle.read()

    def test_the_whitelist_is_read_from_the_chapter_table(self):
        self.declare({self.name: ["api"], "ch2-test.md": []})
        self.assertEqual(
            self.chapters._config.chapter_generated_blocks(),
            {self.name: ["api"], "ch2-test.md": []},
        )

    def test_a_declared_chapter_inserts_only_the_blocks_it_names(self):
        self.assertIn("packages", self.block_names)
        self.assertIn("api", self.block_names)
        self.declare({self.name: ["packages"]})
        out = self.run_mode(insert=True, apply=True)
        self.assertIn("markers inserted", out)
        self.assertIn("白名单：packages", out)
        after = self.marked()
        self.assertIn("<!-- generated:packages -->", after)
        for other in self.block_names:
            if other != "packages":
                self.assertNotIn(f"<!-- generated:{other} -->", after)
        self.assertIn("手写的模块版图，一个字都不该被改动。", after)

    def test_an_empty_whitelist_inserts_nothing(self):
        self.declare({self.name: []})
        before = self.marked()
        out = self.run_mode(insert=True, apply=True)
        self.assertNotIn("markers inserted", out)
        self.assertEqual(self.marked(), before)

    def test_an_empty_whitelist_stops_the_check_from_suggesting_blocks(self):
        self.declare({self.name: []})
        out = self.run_mode()
        self.assertIn("标记 0/0", out)
        self.assertIn("（空，本章不插生成块）", out)
        self.assertNotIn("+ packages", out)
        self.assertNotIn("+ api", out)
        self.assertNotIn("  + ", out)

    def test_an_undeclared_chapter_keeps_the_whole_set(self):
        out = self.run_mode()
        self.assertIn("白名单未声明，按全量", out)
        self.assertIn(f"标记 0/{len(self.block_names)}", out)
        for name in self.block_names:
            self.assertIn(f"+ {name} ", out)

    def test_a_declared_name_the_skeleton_lacks_fails_loudly(self):
        self.declare({self.name: ["packages", "nosuchblock"]})
        before = self.marked()
        with self.assertRaises(SystemExit) as raised:
            self.run_mode(insert=True, apply=True, block="nosuchblock")
        self.assertEqual(getattr(raised.exception, "exit_code", None), 2)
        message = str(raised.exception)
        self.assertIn("nosuchblock", message)
        self.assertIn(self.name, message)
        self.assertEqual(self.marked(), before)

    def test_the_selector_cannot_widen_a_declared_chapter(self):
        self.declare({self.name: []})
        before = self.marked()
        out = self.run_mode(insert=True, apply=True, block="packages")
        self.assertNotIn("markers inserted", out)
        self.assertNotIn("<!-- generated:packages -->", out)
        self.assertEqual(self.marked(), before)
