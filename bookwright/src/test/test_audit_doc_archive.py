#!/usr/bin/env python3
"""Docs archive gate: layout, headers, index and stale live sections."""

from __future__ import annotations

import importlib
import io
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

CHANGELOG = """# 变更日志
> 版本：v0.1
---
## [0.1] - 开发中（未发布）
### 变更
- 第一件事
## 归档
"""

PLAN = """# 实施与维护计划
## 概述
在办 1 项。
"""

RF = """# 自我审查问题记录
## 当前待处理问题
| # | 问题 |
| --- | --- |
### 本版本已修复（0.1）
| # | 问题 | 修复 |
| --- | --- | --- |
| rf-1 | 某问题 | 某修复 |
## 归档
"""


def write_docs(root: str) -> None:
    """A miniature docs tree with the three live ledgers."""
    os.makedirs(os.path.join(root, "managements"), exist_ok=True)
    os.makedirs(os.path.join(root, "archive"), exist_ok=True)
    for name, text in (("changelog", CHANGELOG), ("plan", PLAN), ("review-findings", RF)):
        with open(os.path.join(root, "managements", f"{name}.md"), "w", encoding="utf-8") as fh:
            fh.write(text)


class ArchiveGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        write_docs(self.tmp)
        self.mod = importlib.import_module("audit.doc_archive")
        self.root = os.path.join(self.tmp, "archive")

    def archive(
        self, name: str = "v0.1", ledgers=("changelog", "plan", "review-findings"), header=True
    ) -> None:
        directory = os.path.join(self.root, name)
        os.makedirs(directory, exist_ok=True)
        minor = name.lstrip("v")
        for ledger in ledgers:
            text = f"# {ledger}\n"
            if header:
                text += f"> 涵盖版本：{minor}\n> 归档时间：2026-11-22\n"
            with open(
                os.path.join(directory, f"archived_{ledger}.{minor}.md"), "w", encoding="utf-8"
            ) as fh:
                fh.write(text)

    def test_an_empty_archive_is_green(self):
        self.assertEqual(self.mod.check(self.root, self.tmp), [])

    def test_a_version_directory_without_ledgers_is_reported(self):
        os.makedirs(os.path.join(self.root, "v0.1"))
        problems = self.mod.check(self.root, self.tmp)
        self.assertTrue(any("缺少 archived_changelog.0.1.md" in p for p in problems))

    def test_a_missing_header_line_is_reported(self):
        self.archive(header=False)
        problems = self.mod.check(self.root, self.tmp)
        self.assertTrue(any("涵盖版本" in p for p in problems))

    def test_a_bad_version_directory_name_is_reported(self):
        self.archive("0.1")
        problems = self.mod.check(self.root, self.tmp)
        self.assertTrue(any("v<major>.<minor>" in p for p in problems))

    def test_an_unlisted_version_is_reported(self):
        self.archive()
        problems = self.mod.check(self.root, self.tmp)
        self.assertTrue(any("索引里没有 v0.1" in p for p in problems))

    def test_a_released_section_still_live_is_reported(self):
        self.archive()
        path = os.path.join(self.tmp, "managements", "changelog.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                CHANGELOG.replace("## [0.1] - 开发中（未发布）", "## [0.1] — 2026-06-15").replace(
                    "## 归档", "## 归档\n- [x](../archive/v0.1/archived_changelog.0.1.md)"
                )
            )
        problems = self.mod.check(self.root, self.tmp)
        self.assertTrue(any("仍留在主文档" in p for p in problems))

    def test_a_version_still_in_development_keeps_its_live_section(self):
        # iterations are filed away as they close, while the development segment
        # stays live until the release moves it
        self.archive()
        bodies = {
            "changelog": CHANGELOG,
            "plan": PLAN + "## 归档\n",
            "review-findings": RF.replace("### 本版本已修复（0.1）", "### 已修复"),
        }
        for ledger, text in bodies.items():
            link = f"- [x](../archive/v0.1/archived_{ledger}.0.1.md)"
            path = os.path.join(self.tmp, "managements", f"{ledger}.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text.replace("## 归档", f"## 归档\n{link}"))
        self.assertEqual(self.mod.check(self.root, self.tmp), [])

    def test_an_unreleased_version_with_a_filed_iteration_is_green(self):
        # 0.9 还在写：它的三份台账已经随完成的迭代目录归档，活文档仍写开发段。
        # 归档不要求版本已发布，这一侧与 released 那条一样不能变红。
        self.archive("v0.9")
        topic = os.path.join(self.root, "v0.9", "baseline-staleness")
        os.makedirs(topic)
        with open(os.path.join(topic, "design.md"), "w", encoding="utf-8") as fh:
            fh.write("# 设计\n")
        bodies = {
            "changelog": CHANGELOG.replace("## [0.1] - 开发中（未发布）", "## [0.9-dev]"),
            "plan": PLAN + "## 归档\n",
            "review-findings": RF.replace("### 本版本已修复（0.1）", "### 已修复"),
        }
        for ledger, text in bodies.items():
            link = f"- [x](../archive/v0.9/archived_{ledger}.0.9.md)"
            path = os.path.join(self.tmp, "managements", f"{ledger}.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text.replace("## 归档", f"## 归档\n{link}"))
        self.assertEqual(self.mod.check(self.root, self.tmp), [])

    def test_a_live_section_for_an_unarchived_version_is_not_a_problem(self):
        # 0.2 is live and not filed away yet: the ledger legitimately still carries it
        self.archive()
        bodies = {
            "changelog": CHANGELOG.replace("## [0.1] - 开发中（未发布）", "## [0.2] — 2026-06-15"),
            "plan": PLAN + "## 归档\n",
            "review-findings": RF.replace("### 本版本已修复（0.1）", "### 已修复"),
        }
        for ledger, text in bodies.items():
            link = f"- [x](../archive/v0.1/archived_{ledger}.0.1.md)"
            path = os.path.join(self.tmp, "managements", f"{ledger}.md")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text.replace("## 归档", f"## 归档\n{link}"))
        self.assertEqual(self.mod.check(self.root, self.tmp), [])

    def test_a_topic_directory_with_extra_files_is_reported(self):
        self.archive()
        topic = os.path.join(self.root, "v0.1", "diagram-upgrade")
        os.makedirs(topic)
        with open(os.path.join(topic, "design.md"), "w", encoding="utf-8") as fh:
            fh.write("# 设计\n")
        with open(os.path.join(topic, "notes.txt"), "w", encoding="utf-8") as fh:
            fh.write("x\n")
        problems = self.mod.check(self.root, self.tmp)
        self.assertTrue(any("只允许 design.md/plan.md/README.md" in p for p in problems))

    def test_a_topic_directory_with_a_tracker_id_is_reported(self):
        self.archive()
        os.makedirs(os.path.join(self.root, "v0.1", "plan-3-foo"))
        problems = self.mod.check(self.root, self.tmp)
        self.assertTrue(any("迭代目录名不合规" in p for p in problems))

    def test_an_index_out_of_version_order_is_reported(self):
        for name in ("v0.1", "v0.2", "v0.10"):
            os.makedirs(os.path.join(self.tmp, "archive", name), exist_ok=True)
            open(
                os.path.join(self.tmp, "archive", name, f"archived_changelog.{name[1:]}.md"),
                "w",
                encoding="utf-8",
            ).write(f"# c\n> 涵盖版本：{name[1:]}\n> 归档时间：2026-12-24\n")
        path = os.path.join(self.tmp, "managements", "changelog.md")
        text = open(path, encoding="utf-8").read()
        text += (
            "- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — 0.1\n"
            "- [`archived_changelog.0.10.md`](../archive/v0.10/archived_changelog.0.10.md) — 0.10\n"
            "- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — 0.2\n"
        )
        open(path, "w", encoding="utf-8").write(text)
        problems = self.mod._ledger_problems("changelog", self.tmp, ["v0.1", "v0.2", "v0.10"])
        self.assertTrue(any("升序" in problem for problem in problems), problems)

    def test_a_dangling_index_link_is_reported(self):
        self.archive()
        path = os.path.join(self.tmp, "managements", "changelog.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                CHANGELOG.replace(
                    "## 归档", "## 归档\n- [gone](../archive/v0.1/archived_changelog.0.9.md)"
                )
            )
        problems = self.mod.check(self.root, self.tmp)
        self.assertTrue(any("不存在的文件" in p for p in problems))


class ArchiveLayoutCheckTest(unittest.TestCase):
    """Layout problems inside a version directory, and the two CLI verdicts."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "archive")
        self.docs = os.path.join(self.tmp.name, "docs")
        os.makedirs(self.root, exist_ok=True)
        os.makedirs(self.docs, exist_ok=True)
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "doc_archive")

    def version(self, name: str = "v0.1") -> str:
        path = os.path.join(self.root, name)
        os.makedirs(path, exist_ok=True)
        return path

    def write(self, path: str, name: str) -> None:
        with open(os.path.join(path, name), "w", encoding="utf-8") as handle:
            handle.write("x\n")

    def test_an_iteration_directory_without_its_documents_is_reported(self):
        version = self.version()
        topic = os.path.join(version, "diagram-upgrade")
        os.makedirs(topic)
        problems = self.mod.check(self.root, self.docs)
        self.assertTrue(any("缺少 design.md 或 plan.md" in p for p in problems), problems)

    def test_a_stray_file_on_the_version_root_is_reported(self):
        version = self.version()
        self.write(version, "notes.txt")
        problems = self.mod.check(self.root, self.docs)
        self.assertTrue(any("多余文件" in p for p in problems), problems)

    def test_the_cli_reports_problems_and_a_clean_tree(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "check", return_value=["某处不对"]),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main(), 1)
        self.assertIn("某处不对", buffer.getvalue())
        with mock.patch.object(self.mod, "check", return_value=[]), redirect_stdout(buffer):
            self.assertEqual(self.mod.main(), 0)
        self.assertIn("归档布局正常", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
