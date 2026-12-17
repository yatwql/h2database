#!/usr/bin/env python3
"""cover.py: the source-info table is measured at render time, never written back.

The first page of every artifact repeats the analyzed tree's version and size, so
those numbers come from the digest's inventory and from the trees themselves. The
manuscript carries tokens; this step writes the values to `data/tmp/build/cover-facts.json` and
touches no manuscript file — a build that wrote them back made the source of truth a
build product.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import _fixture
from _cases import Base

TAGS = ("layer:manuscript", "tier:fast")

COVER = """# {{display_title_en}}

> 版本 v{{book_version}} · {{book_date}} · {{book_lines}} 行

## 源代码信息

| 项目 | 数据 |
|------|------|
| 源码版本 | {{source_version}} |
| 编程语言 | 纯 Java |
| 源文件数 | {{source_files}} |
| 源码行数 | {{source_lines}} |
| 测试文件数 | {{test_files}} |
| 测试行数 | {{test_lines}} |
| 代码总规模 | {{source_total}} |
| 源码变更 | {{source_changed}} |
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

    def facts(self) -> dict:
        with open(self.path("data", "tmp", "build", "cover-facts.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def test_the_values_come_from_the_inventory_and_the_trees(self):
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        facts = self.facts()
        self.assertEqual(facts["source_version"], "9.9.9-SNAPSHOT")
        self.assertEqual(facts["source_files"], "7 个 Java 文件")
        self.assertEqual(facts["source_lines"], "700 行")
        self.assertEqual(facts["test_files"], "2 个 Java 测试文件")
        self.assertEqual(facts["test_lines"], "4 行")
        self.assertEqual(facts["source_total"], "9 个文件 · 704 行")
        self.assertIn("（源清单刷新）", facts["source_changed"])

    def test_the_manuscript_is_not_touched(self):
        before = self.cover()
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.cover(), before)
        self.assertIn("构建不改手稿", out)

    def test_rows_the_book_does_not_own_are_left_to_the_manuscript(self):
        self.run_script("manuscript/cover.py")
        self.assertIn("| 编程语言 | 纯 Java |", self.cover())

    def test_an_unknown_source_version_leaves_the_token_unresolved(self):
        os.remove(self.path("data/state/source-inventory.json"))
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        self.assertNotIn("source_version", self.facts())

    def test_an_unreadable_inventory_leaves_the_size_tokens_unresolved(self):
        """No inventory and no configured tree is "not measured", not "measured zero"."""
        self.write("data/state/source-inventory.json", "{not json")
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        self.assertNotIn("source_lines", self.facts())
        self.assertNotIn("source_total", self.facts())

    def test_a_listed_chapter_missing_on_disk_is_skipped_by_the_count(self):
        os.remove(self.path("data", "manuscript", "ch2-test.md"))
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        lines = 0
        for root, _dirs, names in os.walk(self.path("data", "manuscript")):
            for name in names:
                if name.endswith(".md"):
                    with open(os.path.join(root, name), encoding="utf-8") as fh:
                        lines += len(fh.read().splitlines())
        self.assertEqual(self.facts()["book_lines"], f"{lines:,}")

    def test_no_inventory_and_no_source_config_leaves_the_size_tokens_unresolved(self):
        os.remove(self.path("data", "state", "source-inventory.json"))
        path = self.path("data", "config", "base.json")
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        del data["sources"]["src_main"]
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        book_toml = self.path("data", "book", "book.toml")
        with open(book_toml, encoding="utf-8") as fh:
            text = fh.read()
        with open(book_toml, "w", encoding="utf-8") as fh:
            fh.write(text.replace('test_root = "tools/test-tree"\n', ""))
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        facts = self.facts()
        self.assertNotIn("source_files", facts)
        self.assertNotIn("source_lines", facts)
        self.assertNotIn("source_total", facts)

    def test_a_missing_test_tree_leaves_the_test_tokens_unresolved(self):
        path = self.path("data/book/book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.replace('test_root = "tools/test-tree"', 'test_root = "tools/absent"'))
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        facts = self.facts()
        self.assertNotIn("test_files", facts)
        self.assertNotIn("test_lines", facts)


class SourceChangedDateTest(unittest.TestCase):
    """源码变更 answers a question about the source, not about this toolchain's last run.

    The row used to print the inventory file's timestamp, so every re-ingest moved it
    whether or not a line of the source did.
    """

    DAY = "2020-01-02T12:00:00+00:00"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = os.path.join(self.tmp.name, "source")
        os.makedirs(os.path.join(self.repo, "src", "main"), exist_ok=True)
        with open(os.path.join(self.repo, "src", "main", "A.java"), "w") as fh:
            fh.write("class A {}\n")
        env = dict(os.environ, GIT_AUTHOR_DATE=self.DAY, GIT_COMMITTER_DATE=self.DAY)
        for args in (
            ["init", "-q"],
            ["add", "-A"],
            [
                "-c",
                "user.name=cover",
                "-c",
                "user.email=cover@example.invalid",
                "-c",
                "commit.gpgsign=false",
                "commit",
                "-q",
                "-m",
                "fixture",
            ],
        ):
            done = subprocess.run(
                ["git", "-C", self.repo, *args],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(done.returncode, 0, f"git {args}: {done.stderr.strip()}")
        self.module = _fixture.load_module(_fixture.BOOK_ROOT, "cover")

    def test_the_row_reports_the_sources_last_change(self):
        tree = os.path.join(self.repo, "src", "main")
        with mock.patch.object(self.module._config, "source_tree", return_value=tree):
            self.assertEqual(self.module._source_changed_date(), "2020-01-02")

    def test_a_tree_with_no_history_answers_nothing(self):
        unreachable = os.path.join(self.tmp.name, "no-git-here", "src", "main")
        os.makedirs(unreachable)
        with mock.patch.object(self.module._config, "source_tree", return_value=unreachable):
            self.assertEqual(self.module._source_changed_date(), "")

    def test_a_missing_source_config_answers_nothing(self):
        with mock.patch.object(
            self.module._config,
            "source_tree",
            side_effect=self.module._config.ConfigError("missing"),
        ):
            self.assertEqual(self.module._source_changed_date(), "")

    def test_a_git_command_that_cannot_start_answers_nothing(self):
        tree = os.path.join(self.repo, "src", "main")
        with mock.patch.object(self.module._config, "source_tree", return_value=tree):
            with mock.patch.object(self.module.subprocess, "run", side_effect=OSError("no git")):
                self.assertEqual(self.module._source_changed_date(), "")


class ContentsBlockTest(Base):
    """The preface's contents table is regenerated at merge time, not written back."""

    def path(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)

    def test_the_preface_is_not_rewritten_by_this_step(self):
        preface = "# 前言\n\n<!-- generated:contents -->\n| 旧表 |\n<!-- /generated -->\n"
        self.write("data/manuscript/front/preface.md", preface)
        code, out = self.run_script("manuscript/cover.py")
        self.assertEqual(code, 0, out)
        with open(self.path("data", "manuscript", "front", "preface.md"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), preface)


if __name__ == "__main__":
    unittest.main()
