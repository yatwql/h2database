#!/usr/bin/env python3
"""Plan coverage gate: every design directory has exactly one owner."""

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

PLAN = """# 实施与维护计划
> **编号源**：`plan-next = 12`
## 概述
在办 2 项：P1 1 项（**plan-11**）、P2 1 项（**plan-4**）。
## 当前迭代待办
### P1 — 当前待办（立即执行）
#### `plan-11` 多书并行维护
**状态**：待办。
**现状**：一件事。
**动作**：做它。
**验收**：判据。
**前置**：无。
**事实位**：设计与步骤在 `docs/plan/multi-book/plan.md`。
### P2 — 下一阶段就绪（条件满足即开工）
#### `plan-4` 语言包
**状态**：待办。
**现状**：一件事。
**动作**：做它。
**验收**：判据。
**前置**：无。
**事实位**：见 `docs/plan/language-pack/design.md`。
## 已完成
| 迭代目录 | 结论出处 |
| --- | --- |
| `docs/plan/figure-chapter-plumbing/` | `rf-35` |
"""


class PlanCoverageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        os.makedirs(os.path.join(self.tmp, "managements"))
        for topic in ("multi-book", "language-pack", "figure-chapter-plumbing"):
            os.makedirs(os.path.join(self.tmp, "plan", topic))
        self.write_plan(PLAN)
        self.mod = importlib.import_module("audit.plan_coverage")

    def write_plan(self, text: str) -> None:
        with open(os.path.join(self.tmp, "managements", "plan.md"), "w", encoding="utf-8") as fh:
            fh.write(text)

    def check(self) -> list[str]:
        return self.mod.check(self.tmp)

    def test_a_consistent_plan_is_green(self):
        self.assertEqual(self.check(), [])

    def test_an_item_marked_in_progress_is_clean(self):
        # the fourth word: part of the work has landed, the rest is still open, and
        # the row belongs in the queue either way
        self.write_plan(PLAN.replace("**状态**：待办。", "**状态**：进行中。", 1))
        self.assertEqual(self.check(), [])

    def test_a_missing_status_line_is_reported(self):
        self.write_plan(PLAN.replace("**状态**：待办。\n", "", 1))
        self.assertTrue(any("缺少「状态」行" in p and "plan-11" in p for p in self.check()))

    def test_a_completed_item_left_in_the_queue_is_reported(self):
        found = PLAN.replace("**状态**：待办。", "**状态**：已完成。", 1)
        self.write_plan(found)
        self.assertTrue(any("plan-11" in p and "移进已完成" in p for p in self.check()))

    def test_a_design_directory_nobody_claims_is_reported(self):
        os.makedirs(os.path.join(self.tmp, "plan", "orphan-topic"))
        problems = self.check()
        self.assertTrue(any("orphan-topic" in p and "没有计划项认领" in p for p in problems))

    def test_an_item_without_a_design_directory_is_reported(self):
        self.write_plan(PLAN.replace("设计与步骤在 `docs/plan/multi-book/plan.md`。", "还没想好。"))
        self.assertTrue(any("事实位没有指向" in p for p in self.check()))

    def test_a_missing_block_is_reported(self):
        self.write_plan(PLAN.replace("**验收**：判据。\n", "", 1))
        self.assertTrue(any("缺少" in p for p in self.check()))

    def test_blocks_out_of_order_are_reported(self):
        self.write_plan(
            PLAN.replace(
                "**现状**：一件事。\n**动作**：做它。", "**动作**：做它。\n**现状**：一件事。", 1
            )
        )
        self.assertTrue(any("顺序" in p for p in self.check()))

    def test_a_duplicate_identifier_is_reported(self):
        self.write_plan(PLAN.replace("`plan-4` 语言包", "`plan-11` 语言包", 1))
        self.assertTrue(any("编号重复" in p for p in self.check()))

    def test_a_stale_next_number_is_reported(self):
        self.write_plan(PLAN.replace("plan-next = 12", "plan-next = 9", 1))
        self.assertTrue(any("plan-next" in p for p in self.check()))

    def test_a_wrong_overview_count_is_reported(self):
        self.write_plan(
            PLAN.replace(
                "在办 2 项：P1 1 项（**plan-11**）、P2 1 项（**plan-4**）。",
                "在办 3 项：P1 1 项（**plan-11**）、P2 1 项（**plan-4**）。",
                1,
            )
        )
        self.assertTrue(any("在办" in p for p in self.check()))

    def test_a_wrong_tier_breakdown_is_reported(self):
        self.write_plan(PLAN.replace("P2 1 项（**plan-4**）", "P2 2 项（**plan-4**）", 1))
        self.assertTrue(any("分档数字" in p for p in self.check()))

    def test_a_directory_claimed_twice_is_reported(self):
        self.write_plan(
            PLAN.replace(
                "| `docs/plan/figure-chapter-plumbing/` | `rf-35` |",
                "| `docs/plan/multi-book/` | `rf-35` |",
                1,
            )
        )
        self.assertTrue(any("同时认领" in p for p in self.check()))

    def test_two_items_claiming_one_directory_are_reported(self):
        self.write_plan(
            PLAN.replace(
                "见 `docs/plan/language-pack/design.md`。",
                "见 `docs/plan/multi-book/design.md`。",
                1,
            )
        )
        problems = self.check()
        self.assertIn("multi-book：被 plan-11 与 plan-4 同时认领", problems)

    def test_a_completed_item_keeps_the_numbering_baseline(self):
        """A finished item leaves the todo table but its number is never reused."""
        self.write_plan(
            PLAN.replace(
                "| `docs/plan/figure-chapter-plumbing/` | `rf-35` |",
                "| `docs/plan/figure-chapter-plumbing/` | 已完成（plan-9） |",
                1,
            )
        )
        self.assertEqual([p for p in self.check() if "plan-next" in p], [])

    def test_a_reference_to_a_missing_directory_is_reported(self):
        shutil.rmtree(os.path.join(self.tmp, "plan", "language-pack"))
        self.assertTrue(any("不存在的目录" in p for p in self.check()))

    def test_a_completed_row_for_a_missing_directory_is_reported(self):
        self.write_plan(
            PLAN.replace("`docs/plan/figure-chapter-plumbing/`", "`docs/plan/already-deleted/`", 1)
        )
        self.assertTrue(any("已完成" in p and "不存在的目录" in p for p in self.check()))


class LedgerShapeTest(unittest.TestCase):
    """A row with the wrong cell count silently moves content into the next column."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "plan_coverage")
        self.docs = os.path.join(self.tmp.name, "managements")
        os.makedirs(self.docs, exist_ok=True)

    def write(self, name: str, rows: list[str]) -> None:
        with open(os.path.join(self.docs, name), "w", encoding="utf-8") as handle:
            handle.write("\n".join(rows) + "\n")

    def test_a_row_of_the_right_shape_is_quiet(self):
        self.write(
            "plan.md", ["| # | 项 | 状态 |", "| --- | --- | --- |", "| plan-1 | 甲 | 待处理 |"]
        )
        self.assertEqual(self.mod.table_shape_problems(os.path.dirname(self.docs)), [])

    def test_a_row_that_swallowed_the_next_is_named_by_line(self):
        self.write(
            "review-findings.md",
            [
                "| # | 问题 | 状态 |",
                "| --- | --- | --- |",
                "| rf-1 | 甲 | 待处理 || rf-2 | 乙 | 待处理 |",
            ],
        )
        found = self.mod.table_shape_problems(os.path.dirname(self.docs))
        self.assertEqual(len(found), 1)
        self.assertIn("review-findings.md:3", found[0])

    def test_a_missing_ledger_is_not_a_problem(self):
        self.assertEqual(self.mod.table_shape_problems(os.path.dirname(self.docs)), [])


class PlanCoverageSurfacesTest(unittest.TestCase):
    """The gate's own surfaces: configured path, two missing markers, exit codes."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.mod = importlib.import_module("audit.plan_coverage")

    def test_the_plan_directory_comes_from_the_configured_docs_dir(self):
        self.assertEqual(self.mod.plan_dir(), os.path.join(self.mod._config.DOCS_DIR, "plan"))

    def test_a_plan_without_its_numbering_source_is_reported(self):
        problems = self.mod._numbering_problems(
            "## P1（4 项）\n\n- `plan-3` 某件事\n", os.path.join(self.tmp, "archive")
        )
        self.assertEqual(problems, ["缺少 `plan-next` 编号源"])

    def test_a_plan_without_its_overview_line_is_reported(self):
        text = "## P1（1 项）\n\n- `plan-3` 某件事\n"
        problems = self.mod._count_problems(text, {"plan-3": {"tier": "P1"}})
        self.assertIn("缺少「在办 N 项」概述行", problems)

    def test_main_prints_the_problems_and_exits_one(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "check", return_value=["某处不一致"]),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.mod.main(), 1)
        self.assertIn("某处不一致", buffer.getvalue())

    def test_main_reports_a_clean_plan(self):
        buffer = io.StringIO()
        with mock.patch.object(self.mod, "check", return_value=[]), redirect_stdout(buffer):
            self.assertEqual(self.mod.main(), 0)
        self.assertIn("计划覆盖正常", buffer.getvalue())


class LedgerStatusTest(unittest.TestCase):
    """A row's words must agree with the section it sits in.

    Doing the work and rewriting the cell is half the job; the row also has to move
    out of the queue. When it does not, the ledger says the debt is open while the
    row says it is closed — and whoever reads the queue next re-does the work.
    """

    LEDGER = """# 自我审查问题记录

### H1 — 高风险

| # | 问题 | 修复方向 |
| --- | --- | --- |

### H2 — 价值明确

| # | 问题 | 修复方向 |
| --- | --- | --- |
{open_rows}
## 已修复

| # | 问题 | 修复与证据 |
| --- | --- | --- |
{fixed_rows}
"""

    def ledger(self, open_rows: str = "", fixed_rows: str = "") -> str:
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        os.makedirs(os.path.join(folder, "managements"), exist_ok=True)
        with open(
            os.path.join(folder, "managements", "review-findings.md"), "w", encoding="utf-8"
        ) as fh:
            fh.write(self.LEDGER.format(open_rows=open_rows, fixed_rows=fixed_rows))
        return folder

    def problems(self, **kwargs) -> list[str]:
        return self.mod._ledger_status_problems(self.ledger(**kwargs))

    def setUp(self):
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "plan_coverage")

    def test_a_finished_row_left_in_the_queue_is_reported(self):
        found = self.problems(open_rows="| rf-9 | **已修复**：改了 |\n")
        self.assertEqual(len(found), 1)
        self.assertIn("rf-9", found[0])
        self.assertIn("移进已修复", found[0])

    def test_a_row_moved_without_evidence_is_reported(self):
        found = self.problems(fixed_rows="| rf-9 | 某问题 | 改了 |\n")
        self.assertEqual(len(found), 1)
        self.assertIn("证据栏", found[0])

    def test_a_status_cell_that_says_fixed_while_the_row_stays_is_reported(self):
        # the cell can say 已修复 while the problem text still reads as open, and a queue
        # that only reads the text would report finished work as outstanding
        found = self.problems(open_rows="| rf-9 | 某问题 | 改了 | 依据：读代码 | 已修复 |\n")
        self.assertEqual(len(found), 1)
        self.assertIn("rf-9", found[0])
        self.assertIn("移进已修复", found[0])

    def test_an_open_row_whose_status_says_open_is_clean(self):
        found = self.problems(open_rows="| rf-9 | 某问题 | 改了 | 依据：读代码 | 待处理 |\n")
        self.assertEqual(found, [])

    def test_an_open_row_marked_in_progress_is_clean(self):
        # part of the work landed and the rest is open: the row stays in the queue, and
        # reading 进行中 as a closed status would move a live finding out of it
        found = self.problems(open_rows="| rf-9 | 某问题 | 改了 | 依据：读代码 | 进行中 |\n")
        self.assertEqual(found, [])

    def test_a_fixed_row_left_in_the_open_table_is_still_reported(self):
        found = self.problems(
            open_rows="| rf-9 | 某问题 | 改了 | 依据：读代码 | 进行中 |\n"
            "| rf-8 | 某问题 | 改了 | 依据：读代码 | 已修复 |\n"
        )
        self.assertEqual(len(found), 1)
        self.assertIn("rf-8", found[0])
        self.assertIn("移进已修复", found[0])

    def test_a_bolded_status_cell_is_read_the_same_way(self):
        # the column is written both ways; a reader that knows only the plain spelling
        # lets a closed row sit in the queue unnoticed
        found = self.problems(open_rows="| rf-9 | 某问题 | 改了 | 依据：读代码 | **已修复** |\n")
        self.assertEqual(len(found), 1)
        self.assertIn("rf-9", found[0])
        self.assertIn("移进已修复", found[0])
        self.assertEqual(
            self.problems(open_rows="| rf-9 | 某问题 | 改了 | 依据：读代码 | **待处理** |\n"), []
        )

    def test_a_consistent_ledger_is_clean(self):
        found = self.problems(
            open_rows="| rf-9 | **某问题**：待处理 |\n",
            fixed_rows="| rf-8 | 某问题 | **已修复**：改了用例 |\n",
        )
        self.assertEqual(found, [])


class PrerequisiteTest(unittest.TestCase):
    """A P1 item that waits on a later tier is a schedule that cannot start."""

    def build(self, prereq: str) -> str:
        return PLAN.replace(
            "**前置**：无。\n**事实位**：设计与步骤在 `docs/plan/multi-book/plan.md`。",
            f"**前置**：{prereq}。\n**事实位**：设计与步骤在 `docs/plan/multi-book/plan.md`。",
        )

    def problems(self, text: str) -> list[str]:
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        docs = os.path.join(tmp, "docs")
        os.makedirs(os.path.join(docs, "managements"))
        for slug in ("multi-book", "language-pack"):
            os.makedirs(os.path.join(docs, "plan", slug))
            for name in ("design.md", "plan.md"):
                open(os.path.join(docs, "plan", slug, name), "w", encoding="utf-8").close()
        with open(os.path.join(docs, "managements", "plan.md"), "w", encoding="utf-8") as fh:
            fh.write(text)
        return importlib.import_module("audit.plan_coverage").check(docs)

    def test_a_p1_item_waiting_on_p2_is_reported(self):
        found = self.problems(self.build("`plan-4` 先落地"))
        self.assertTrue([p for p in found if "plan-11" in p and "P2" in p], found)

    def test_a_same_tier_prerequisite_is_allowed(self):
        found = self.problems(self.build("`plan-11` 的产物"))
        self.assertFalse([p for p in found if "排在 P1" in p], found)


class LedgerOrderTest(unittest.TestCase):
    """Finished rows record completion time by their order: tail-append only."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = os.path.join(self.tmp.name, "docs")
        os.makedirs(os.path.join(self.base, "managements"))
        self.mod = _fixture.load_module(_fixture.BOOK_ROOT, "plan_coverage")

    def write(self, name: str, rows: list[str]) -> None:
        with open(os.path.join(self.base, "managements", name), "w", encoding="utf-8") as fh:
            fh.write(
                "## 已完成\n\n" + "\n".join(rows) + "\n\n## 已修复\n\n" + "\n".join(rows) + "\n"
            )

    def test_appending_at_the_tail_is_quiet(self):
        self.assertEqual(
            self.mod.append_only_problems("plan.md", ["plan-1"], ["plan-1", "plan-2"]), []
        )

    def test_removing_a_row_is_quiet(self):
        self.assertEqual(
            self.mod.append_only_problems("plan.md", ["plan-1", "plan-2"], ["plan-2"]), []
        )

    def test_reordering_old_rows_is_reported(self):
        found = self.mod.append_only_problems("plan.md", ["plan-1", "plan-2"], ["plan-2", "plan-1"])
        self.assertEqual(len(found), 1)
        self.assertIn("相对顺序", found[0])

    def test_inserting_in_the_middle_is_reported(self):
        found = self.mod.append_only_problems("plan.md", ["plan-1"], ["plan-1", "plan-2", "plan-3"])
        self.assertEqual(found, [])
        found = self.mod.append_only_problems(
            "plan.md", ["plan-1", "plan-3"], ["plan-1", "plan-2", "plan-3"]
        )
        self.assertEqual(len(found), 1)
        self.assertIn("中间", found[0])

    def test_a_ledger_outside_the_repository_is_skipped(self):
        self.write("plan.md", ["| plan-1 | 甲 | 已完成 |"])
        self.assertEqual(self.mod.ledger_order_problems(self.base), [])

    def test_the_committed_text_is_compared_with_the_working_copy(self):
        self.write("plan.md", ["| plan-1 | 甲 | 已完成 |", "| plan-2 | 乙 | 已完成 |"])
        before = "## 已完成\n\n| plan-2 | 乙 | 已完成 |\n| plan-1 | 甲 | 已完成 |\n"
        found = self.mod.ledger_order_problems(self.base, previous={"plan.md": before})
        self.assertEqual(len(found), 1)
        self.assertIn("plan.md", found[0])

    def test_a_missing_order_ledger_is_not_a_problem(self):
        self.assertEqual(self.mod.ledger_order_problems(self.base, previous={}), [])

    def test_a_ledger_without_a_previous_version_is_skipped(self):
        self.write("review-findings.md", ["| rf-1 | 甲 | 改了 | 已修复 |"])
        self.assertEqual(self.mod.ledger_order_problems(self.base, previous={}), [])

    def test_the_head_version_comes_from_git(self):
        path = os.path.join(self.mod._config.DOCS_DIR, "managements", "plan.md")
        done = mock.Mock(returncode=0, stdout="## 已完成\n")
        with mock.patch.object(self.mod.subprocess, "run", return_value=done):
            self.assertEqual(self.mod.committed_text(path), "## 已完成\n")
        failed = mock.Mock(returncode=1, stdout="")
        with mock.patch.object(self.mod.subprocess, "run", return_value=failed):
            self.assertIsNone(self.mod.committed_text(path))
        with mock.patch.object(self.mod.subprocess, "run", side_effect=OSError("no git")):
            self.assertIsNone(self.mod.committed_text(path))


if __name__ == "__main__":
    unittest.main()
