#!/usr/bin/env python3
"""Docs archive: mechanical moves into docs/archive."""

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

TAGS = ("layer:core", "tier:fast")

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
## 已完成
### 本版本已完成（0.1）
| 迭代目录 | 结论出处 |
| --- | --- |
| `docs/plan/demo`（**plan-1**） | 某结论 |
## 归档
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

# The live documents while the version is still being written: the changelog heading
# carries `-dev`, and the two ledgers name no version at all yet.
DEV_CHANGELOG = """# 变更日志
> 版本：v0.9-dev
---
## [0.9-dev]
### 变更
- 开发中的第一件事
## 归档
"""

DEV_PLAN = """# 实施与维护计划
## 概述
在办 1 项。
## 已完成
| 迭代目录 | 结论出处 |
| --- | --- |
| `docs/plan/demo`（**plan-1**） | 某结论 |
## 归档
"""

DEV_RF = """# 自我审查问题记录
## 当前待处理问题
| # | 问题 |
| --- | --- |
## 已修复
| # | 问题 | 修复 |
| --- | --- | --- |
| rf-1 | 某问题 | 某修复 |
## 归档
"""


def write_docs(
    root: str, changelog: str = CHANGELOG, plan: str = PLAN, review_findings: str = RF
) -> None:
    """A miniature docs tree with the three live ledgers."""
    os.makedirs(os.path.join(root, "managements"), exist_ok=True)
    os.makedirs(os.path.join(root, "archive"), exist_ok=True)
    for name, text in (
        ("changelog", changelog),
        ("plan", plan),
        ("review-findings", review_findings),
    ):
        with open(os.path.join(root, "managements", f"{name}.md"), "w", encoding="utf-8") as fh:
            fh.write(text)


def live_ledger(root: str, name: str) -> str:
    """One live ledger's text."""
    with open(os.path.join(root, "managements", f"{name}.md"), encoding="utf-8") as fh:
        return fh.read()


def archived_ledger(root: str, version: str, name: str) -> str:
    """One archived ledger's text, e.g. ``archive/v0.9/archived_plan.0.9.md``."""
    path = os.path.join(root, "archive", f"v{version}", f"archived_{name}.{version}.md")
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def seed_archived_version(root: str, version: str = "0.9") -> None:
    """A version directory already filed and indexed while the version is in flight.

    This is the state 0.9 is in: finished iterations and their ledger snapshots are
    under ``archive/v<version>``, the live documents still write the dev sections.
    """
    directory = os.path.join(root, "archive", f"v{version}")
    os.makedirs(directory, exist_ok=True)
    for name in ("changelog", "plan", "review-findings"):
        with open(
            os.path.join(directory, f"archived_{name}.{version}.md"), "w", encoding="utf-8"
        ) as fh:
            fh.write(f"# 旧记录\n> 涵盖版本：{version}\n> 归档时间：2026-12-01\n")
        entry = f"- [`archived_{name}.{version}.md`](../archive/v{version}/archived_{name}.{version}.md) — {version}"
        path = os.path.join(root, "managements", f"{name}.md")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.replace("## 归档\n", f"## 归档\n{entry}\n", 1))


class ArchiveHelpersTest(unittest.TestCase):
    def setUp(self):
        self.mod = importlib.import_module("core.docs_archive")

    def test_a_patch_version_belongs_to_its_minor(self):
        self.assertEqual(self.mod.minor_of("0.1.3"), "0.1")
        self.assertEqual(self.mod.version_dir_name("v0.1"), "v0.1")
        self.assertEqual(self.mod.archive_names("0.1")["changelog"], "archived_changelog.0.1.md")

    def test_a_version_without_a_minor_is_rejected(self):
        with self.assertRaises(self.mod.ArchiveError):
            self.mod.minor_of("7")

    def test_the_default_date_is_beijing_time(self):
        beijing = self.mod.BEIJING_TZ
        fixed = self.mod.datetime.datetime(
            2026, 12, 31, 23, 30, tzinfo=self.mod.datetime.timezone.utc
        )
        fake = mock.Mock()
        fake.now.return_value = fixed.astimezone(beijing)
        with mock.patch.object(self.mod.datetime, "datetime", fake):
            self.assertEqual(self.mod.today_beijing(), "2027-01-01")

    def test_the_header_is_written_once_and_then_rewritten(self):
        once = self.mod.apply_header("正文\n", "0.1", "2026-11-22")
        self.assertIn("> 涵盖版本：0.1", once)
        self.assertIn("> 归档时间：2026-11-22", once)
        twice = self.mod.apply_header(once, "0.2", "2026-12-01")
        self.assertEqual(twice.count("> 涵盖版本："), 1)
        self.assertIn("> 涵盖版本：0.2", twice)

    def test_the_release_section_leaves_the_live_changelog(self):
        rest, section = self.mod.split_version_section(CHANGELOG, "0.1")
        self.assertIn("第一件事", section)
        self.assertNotIn("第一件事", rest)
        self.assertIn("## 归档", rest)

    def test_a_missing_release_section_is_reported(self):
        with self.assertRaises(self.mod.ArchiveError):
            self.mod.split_version_section(CHANGELOG, "9.9")

    def test_the_fixed_issue_table_leaves_the_live_ledger(self):
        rest, block = self.mod.split_rf_block(RF, "0.1")
        self.assertIn("rf-1", block)
        self.assertNotIn("rf-1", rest)

    def test_the_finished_plan_block_leaves_the_live_plan_intact(self):
        # the block is the last `###` of its section: a trailing `## 归档` belongs to
        # the live document's index and must stay where it is
        rest, block = self.mod.split_plan_block(PLAN, "0.1")
        self.assertIn("本版本已完成", block)
        self.assertIn("plan-1", block)
        self.assertNotIn("本版本已完成", rest)
        self.assertNotIn("plan-1", rest)
        self.assertIn("## 概述", rest)
        self.assertIn("## 归档", rest)

    def test_a_plan_block_for_another_version_is_skipped(self):
        text = (
            "# 计划\n"
            "### 本版本已完成（9.9）\n| plan-0 | 旧 |\n"
            "### 本版本已完成（0.1）\n| plan-1 | 新 |\n"
        )
        rest, block = self.mod.split_plan_block(text, "0.1")
        self.assertIn("plan-0", rest)
        self.assertNotIn("plan-0", block)
        self.assertIn("plan-1", block)

    def test_a_plan_without_any_finished_block_is_reported(self):
        with self.assertRaises(self.mod.ArchiveError):
            self.mod.split_plan_block("# 计划\n\n## 概述\n在办。\n", "0.1")

    def test_collect_items_ignores_paths_that_are_not_files(self):
        self.assertEqual(self.mod.collect_items(["/nonexistent-path-for-archive-test"]), set())

    def test_a_topic_directory_that_cannot_be_listed_yields_no_ids(self):
        self.assertEqual(self.mod._topic_items("/nonexistent-docs-root", ["missing-topic"]), set())

    def test_the_index_is_added_once(self):
        line = self.mod.index_line("archived_changelog.0.1.md", "v0.1", "0.1")
        once = self.mod.ensure_index("# x\n", [line])
        twice = self.mod.ensure_index(once, [line])
        self.assertEqual(once, twice)
        self.assertEqual(once.count("## 归档"), 1)


class ArchiveFlowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        write_docs(self.tmp)
        self.mod = importlib.import_module("core.docs_archive")

    def read(self, *parts: str) -> str:
        with open(os.path.join(self.tmp, *parts), encoding="utf-8") as fh:
            return fh.read()

    def test_a_missing_docs_directory_is_reported(self):
        missing = os.path.join(self.tmp, "no-such-docs")
        plan = self.mod.build_plan("0.1", missing, [], "2026-11-22")
        self.assertTrue(any("文档目录不存在" in error for error in plan.errors), plan.errors)

    def test_a_missing_section_on_a_first_run_is_refused(self):
        path = os.path.join(self.tmp, "managements", "changelog.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("# 变更日志\n\n## 归档\n")
        plan = self.mod.build_plan("0.1", self.tmp, [], "2026-11-22")
        with self.assertRaises(self.mod.ArchiveError):
            self.mod.apply_plan(plan, [])

    def test_a_first_run_without_the_finished_plan_block_is_refused(self):
        path = os.path.join(self.tmp, "managements", "plan.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("# 实施与维护计划\n\n## 概述\n在办。\n")
        plan = self.mod.build_plan("0.1", self.tmp, [], "2026-11-22")
        with self.assertRaises(self.mod.ArchiveError):
            self.mod.apply_plan(plan, [])

    def test_appending_rows_already_recorded_changes_nothing(self):
        path = os.path.join(self.tmp, "rows.md")
        heading = "### 本版本已完成（0.1）"
        rows = ["| plan-1 | 项 | 验收 |"]
        header = "| # | 项 | 验收 |\n| --- | --- | --- |"
        self.mod._append_rows(path, heading, rows, header, "2026-11-22", "0.1")
        with open(path, encoding="utf-8") as fh:
            once = fh.read()
        self.mod._append_rows(path, heading, rows, header, "2026-11-22", "0.1")
        with open(path, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), once)

    def test_rows_append_to_an_existing_heading_before_the_next_section(self):
        path = os.path.join(self.tmp, "rows.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "# 记录\n\n### 本版本已完成（0.1）\n\n"
                "| # | 项 | 验收 |\n| --- | --- | --- |\n"
                "| plan-1 | 旧 | 已验 |\n\n## 归档\n"
            )
        self.mod._append_rows(
            path,
            "### 本版本已完成（0.1）",
            ["| plan-2 | 新 | 待验 |"],
            "| # | 项 | 验收 |\n| --- | --- | --- |",
            "2026-11-22",
            "0.1",
        )
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertLess(text.index("plan-1"), text.index("plan-2"))
        self.assertLess(text.index("plan-2"), text.index("## 归档"))

    def test_a_second_run_appends_the_new_plan_block_to_the_snapshot(self):
        snapshot = os.path.join(self.tmp, "archive", "v0.1", "archived_plan.0.1.md")
        os.makedirs(os.path.dirname(snapshot), exist_ok=True)
        with open(snapshot, "w", encoding="utf-8") as fh:
            fh.write("# 旧记录\n> 涵盖版本：0.1\n> 归档时间：2026-11-01\n")
        plan = self.mod.build_plan("0.1", self.tmp, [], "2026-11-22")
        self.mod.apply_plan(plan, [])
        archived = self.read("archive", "v0.1", "archived_plan.0.1.md")
        self.assertIn("旧记录", archived)
        self.assertIn("plan-1", archived)

    def test_a_second_run_keeps_a_plan_block_already_in_the_snapshot(self):
        os.makedirs(os.path.join(self.tmp, "archive", "v0.1"), exist_ok=True)
        _rest, block = self.mod.split_plan_block(PLAN, "0.1")
        snapshot = os.path.join(self.tmp, "archive", "v0.1", "archived_plan.0.1.md")
        with open(snapshot, "w", encoding="utf-8") as fh:
            fh.write("# 旧记录\n> 涵盖版本：0.1\n> 归档时间：2026-11-22\n\n" + block.strip() + "\n")
        before = self.read("archive", "v0.1", "archived_plan.0.1.md")
        plan = self.mod.build_plan("0.1", self.tmp, [], "2026-11-22")
        self.mod.apply_plan(plan, [])
        self.assertEqual(self.read("archive", "v0.1", "archived_plan.0.1.md"), before)

    def test_dry_run_writes_nothing(self):
        plan = self.mod.build_plan("0.1", self.tmp, [], "2026-11-22")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "archive", "v0.1")))
        self.assertTrue(any("迁出变更日志" in step for step in plan.describe()))

    def test_apply_moves_every_ledger_and_keeps_the_live_files(self):
        plan = self.mod.build_plan("0.1", self.tmp, [], "2026-11-22")
        self.mod.apply_plan(plan, [])
        for name in ("changelog", "plan", "review-findings"):
            archived = self.read("archive", "v0.1", f"archived_{name}.0.1.md")
            self.assertIn("> 涵盖版本：0.1", archived)
        self.assertNotIn("第一件事", self.read("managements", "changelog.md"))
        self.assertNotIn("rf-1", self.read("managements", "review-findings.md"))
        for name in ("changelog", "plan", "review-findings"):
            self.assertIn("archived_", self.read("managements", f"{name}.md"))

    def test_the_live_plan_keeps_its_overview_and_its_archive_index(self):
        self.mod.apply_plan(self.mod.build_plan("0.1", self.tmp, [], "2026-11-22"), [])
        live = self.read("managements", "plan.md")
        self.assertIn("## 概述", live)
        self.assertIn("## 归档", live)
        self.assertNotIn("本版本已完成", live)
        self.assertNotIn("plan-1", live)

    def test_running_twice_changes_nothing(self):
        self.mod.apply_plan(self.mod.build_plan("0.1", self.tmp, [], "2026-11-22"), [])
        snapshot = {
            name: self.read("managements", f"{name}.md")
            for name in ("changelog", "plan", "review-findings")
        }
        self.mod.apply_plan(self.mod.build_plan("0.1", self.tmp, [], "2026-11-22"), [])
        for name, before in snapshot.items():
            self.assertEqual(self.read("managements", f"{name}.md"), before)

    def test_a_finished_iteration_directory_moves_whole(self):
        topic = os.path.join(self.tmp, "plan", "diagram-upgrade")
        os.makedirs(topic)
        with open(os.path.join(topic, "design.md"), "w", encoding="utf-8") as fh:
            fh.write("# 设计\n")
        plan = self.mod.build_plan("0.1", self.tmp, ["diagram-upgrade"], "2026-11-22")
        self.mod.apply_plan(plan, ["diagram-upgrade"])
        self.assertTrue(
            os.path.isfile(
                os.path.join(self.tmp, "archive", "v0.1", "diagram-upgrade", "design.md")
            )
        )
        self.assertFalse(os.path.exists(topic))

    def test_an_unknown_iteration_directory_is_an_error(self):
        plan = self.mod.build_plan("0.1", self.tmp, ["no-such-topic"], "2026-11-22")
        self.assertTrue(plan.errors)

    def test_missing_live_ledgers_are_reported(self):
        empty = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, empty, True)
        plan = self.mod.build_plan("0.1", empty, [], "2026-11-22")
        self.assertEqual(len(plan.errors), 3)


class DocsArchiveInFlightTest(unittest.TestCase):
    """归档开发中已完成的内容：不要求版本已发布，也不动活台账。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        write_docs(self.tmp, DEV_CHANGELOG, DEV_PLAN, DEV_RF)
        self.mod = importlib.import_module("core.docs_archive")
        os.makedirs(os.path.join(self.tmp, "plan", "demo"))
        with open(os.path.join(self.tmp, "plan", "demo", "design.md"), "w", encoding="utf-8") as fh:
            fh.write("# 设计\n")

    def test_archiving_the_in_development_version_is_accepted(self):
        # 0.9-dev is in flight: heading_version() drops the suffix, so the records file
        # under v0.9 and the archived ledgers are stamped 0.9, not 0.9-dev
        plan = self.mod.build_plan("0.9", self.tmp, [], "2026-12-13")
        self.assertEqual(plan.errors, [])
        self.mod.apply_plan(plan, [])
        changelog = archived_ledger(self.tmp, "0.9", "changelog")
        self.assertIn("> 涵盖版本：0.9", changelog)
        self.assertIn("## [0.9]", changelog)
        self.assertIn("开发中的第一件事", changelog)
        self.assertNotIn("开发中的第一件事", live_ledger(self.tmp, "changelog"))
        findings = archived_ledger(self.tmp, "0.9", "review-findings")
        self.assertIn("### 本版本已修复（0.9）", findings)
        self.assertIn("rf-1", findings)
        self.assertNotIn("rf-1", live_ledger(self.tmp, "review-findings"))
        self.assertIn("plan-1", archived_ledger(self.tmp, "0.9", "plan"))

    def test_a_topics_only_run_leaves_the_live_ledgers_alone(self):
        seed_archived_version(self.tmp)
        before = {
            name: live_ledger(self.tmp, name) for name in ("changelog", "plan", "review-findings")
        }
        plan = self.mod.build_plan("0.9", self.tmp, ["demo"], "2026-12-13", cut_ledgers=False)
        self.assertEqual(plan.errors, [])
        self.mod.apply_plan(plan, ["demo"])
        self.assertTrue(
            os.path.isfile(os.path.join(self.tmp, "archive", "v0.9", "demo", "design.md"))
        )
        self.assertFalse(os.path.isdir(os.path.join(self.tmp, "plan", "demo")))
        for name, text in before.items():
            self.assertEqual(live_ledger(self.tmp, name), text, name)

    def test_a_topics_only_plan_names_only_the_iteration_directory(self):
        steps = "\n".join(
            self.mod.build_plan(
                "0.9", self.tmp, ["demo"], "2026-12-13", cut_ledgers=False
            ).describe()
        )
        self.assertIn("移动迭代目录 demo", steps)
        self.assertNotIn("迁出变更日志", steps)
        self.assertNotIn("本版本已修复", steps)
        self.assertNotIn("快照计划文件", steps)
        whole = "\n".join(self.mod.build_plan("0.9", self.tmp, [], "2026-12-13").describe())
        self.assertIn("迁出变更日志 [0.9] 段", whole)

    def test_the_cli_archives_topics_without_a_version(self):
        seed_archived_version(self.tmp)
        before = live_ledger(self.tmp, "changelog")
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "current_version", return_value="0.9"),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(["--topic", "demo", "--date", "2026-12-13", "--docs", self.tmp])
        self.assertEqual(code, 0, buffer.getvalue())
        self.assertEqual(live_ledger(self.tmp, "changelog"), before)
        self.assertTrue(
            os.path.isfile(os.path.join(self.tmp, "archive", "v0.9", "demo", "design.md"))
        )
        self.assertIn("台账未动", buffer.getvalue())

    def test_the_cli_needs_a_version_or_a_topic(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--docs", self.tmp]), 2)
        self.assertIn("error:", buffer.getvalue())

    def test_a_topic_already_filed_under_the_version_is_not_an_error(self):
        archived = os.path.join(self.tmp, "archive", "v0.9", "demo")
        os.makedirs(os.path.dirname(archived), exist_ok=True)
        shutil.move(os.path.join(self.tmp, "plan", "demo"), archived)
        plan = self.mod.build_plan("0.9", self.tmp, ["demo"], "2026-12-13")
        self.assertEqual(plan.errors, [])
        self.assertIn("已在归档中", "\n".join(plan.describe()))

    def test_the_current_version_drops_the_development_suffix(self):
        with mock.patch.object(self.mod._config, "tool_version", return_value="1.2-dev"):
            self.assertEqual(self.mod.current_version(), "1.2")
        with mock.patch.object(self.mod._config, "tool_version", return_value=""):
            with self.assertRaises(self.mod.ArchiveError):
                self.mod.current_version()


class DocsArchiveFailurePathsTest(unittest.TestCase):
    """Move/refresh failures become ArchiveError; the CLI turns them into exit 2."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "docs_archive")

    def plan(self, **overrides) -> mock.Mock:
        plan = mock.Mock()
        plan.errors = overrides.get("errors", [])
        plan.docs = self.tmp.name
        plan.target = os.path.join(self.tmp.name, "archive", "v0.1")
        plan.version = "0.1"
        plan.names = {"changelog": "changelog-0.1.md"}
        plan.live = lambda name: os.path.join(self.tmp.name, "live", name)
        plan.path = lambda name: os.path.join(self.tmp.name, "snapshots", name)
        plan.describe = lambda: ["move changelog"]
        return plan

    def test_an_index_without_entries_is_left_untouched(self):
        self.assertEqual(self.mod.ensure_index("# 变更日志\n", []), "# 变更日志\n")

    def test_a_destination_that_already_exists_is_not_moved_again(self):
        plan = self.plan()
        topic = "topic-a"
        os.makedirs(os.path.join(plan.target, topic), exist_ok=True)
        os.makedirs(os.path.join(plan.docs, "plan", topic), exist_ok=True)
        self.mod._move_topics(plan, [topic])
        self.assertTrue(os.path.isdir(os.path.join(plan.docs, "plan", topic)))

    def test_a_move_that_fails_is_an_archive_error(self):
        plan = self.plan()
        os.makedirs(os.path.join(plan.docs, "plan", "topic-b"), exist_ok=True)
        with mock.patch.object(self.mod.shutil, "move", side_effect=OSError("busy")):
            with self.assertRaises(self.mod.ArchiveError) as raised:
                self.mod._move_topics(plan, ["topic-b"])
        self.assertIn("topic-b", str(raised.exception))

    def test_an_unreadable_archive_directory_is_an_archive_error(self):
        plan = self.plan()
        with mock.patch.object(self.mod.os, "listdir", side_effect=OSError("denied")):
            with self.assertRaises(self.mod.ArchiveError):
                self.mod._refresh_indexes(plan)

    def test_a_plan_with_errors_refuses_to_apply(self):
        plan = self.plan(errors=["目录名不合规"])
        with self.assertRaises(self.mod.ArchiveError):
            self.mod.apply_plan(plan, [])

    def test_the_cli_reports_a_bad_plan_and_a_failed_apply(self):
        plan = self.plan(errors=["目录名不合规"])
        buffer = io.StringIO()
        with mock.patch.object(self.mod, "build_plan", return_value=plan), redirect_stdout(buffer):
            self.assertEqual(self.mod.main(["--version", "0.1"]), 2)
        self.assertIn("目录名不合规", buffer.getvalue())

        clean = self.plan()
        with (
            mock.patch.object(self.mod, "build_plan", return_value=clean),
            mock.patch.object(
                self.mod, "apply_plan", side_effect=self.mod.ArchiveError("无法移动")
            ),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main(["--version", "0.1"]), 2)
        self.assertIn("无法移动", buffer.getvalue())

    def test_the_cli_reports_the_archived_version(self):
        clean = self.plan()
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "build_plan", return_value=clean),
            mock.patch.object(self.mod, "apply_plan"),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main(["--version", "0.1"]), 0)
        self.assertIn("已归档 0.1", buffer.getvalue())


class DocsArchiveEdgeCaseTest(unittest.TestCase):
    """The entries an archive tree accumulates that do not belong to a release."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "docs_archive")
        self.docs = os.path.join(self.tmp.name, "docs")
        write_docs(self.docs)

    def test_a_fixed_issue_block_for_another_version_is_skipped(self):
        ledger = (
            "# 问题记录\n"
            "### 本版本已修复（9.9）\n| rf-0 | 旧问题 |\n\n"
            "### 本版本已修复（0.1）\n| rf-1 | 新问题 |\n"
        )
        rest, block = self.mod.split_rf_block(ledger, "0.1")
        self.assertIn("rf-0", rest)
        self.assertIn("rf-1", block)
        self.assertNotIn("rf-1", rest)

    def test_an_iteration_directory_with_an_irregular_name_is_an_error(self):
        os.makedirs(os.path.join(self.docs, "plan", "2024 旧计划"))
        plan = self.mod.build_plan("0.1", self.docs, ["2024 旧计划"], "2026-01-01")
        self.assertTrue(any("不合规" in error for error in plan.errors), plan.errors)

    def test_a_stray_entry_in_the_archive_directory_gets_no_index_line(self):
        os.makedirs(os.path.join(self.docs, "archive", "v0.1"))
        with open(os.path.join(self.docs, "archive", "notes.md"), "w", encoding="utf-8") as fh:
            fh.write("随手笔记\n")
        plan = self.mod.build_plan("0.2", self.docs, [], "2026-01-01")
        self.mod._refresh_indexes(plan)
        with open(os.path.join(self.docs, "managements", "changelog.md"), encoding="utf-8") as fh:
            changelog = fh.read()
        self.assertIn("v0.1", changelog)
        self.assertNotIn("notes", changelog)

    def test_archive_index_lists_versions_in_numeric_order(self):
        for name in ("v0.1", "v0.2", "v0.10"):
            os.makedirs(os.path.join(self.docs, "archive", name), exist_ok=True)
        plan = self.mod.build_plan("0.10", self.docs, [], "2026-01-01")
        self.mod._refresh_indexes(plan)
        with open(os.path.join(self.docs, "managements", "changelog.md"), encoding="utf-8") as fh:
            changelog = fh.read()
        self.assertLess(changelog.index("v0.1"), changelog.index("v0.2"))
        self.assertLess(changelog.index("v0.2"), changelog.index("v0.10"))

    def test_the_cli_reports_a_version_it_cannot_archive(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(["--version", "7", "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("error:", buffer.getvalue())

    def test_the_docs_archive_script_reports_through_the_error_wrapper(self):
        code, out = _fixture.run_inproc(self.root, "docs_archive.py", "--version", "7")
        self.assertEqual(code, 2, out[-300:])
        self.assertIn("error:", out)


if __name__ == "__main__":
    unittest.main()
