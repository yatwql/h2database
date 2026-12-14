#!/usr/bin/env python3
"""归档口径：台账行跟着迭代目录走，变更条目跟着台账行走。

`--topic` 以前只搬目录、台账一个字不动，于是「目录归档了、行还在主文档里」。
现在按编号搬行：`plan-N` 的已完成行、`rf-N` 的已修复行，以及点名叫这几个编号的
变更条目，一起进 `docs/archive/<版本>/`。
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


TAGS = ("layer:core", "tier:fast")

PLAN = """# 计划

## 已完成

| # | 项 | 验收 |
| --- | --- | --- |
| plan-73 | 归档副本：列与删 | 已完成 · 三处入口 |
| plan-74 | 补齐事实块标记 | 已完成 · 预览 |
"""

RF = """# 问题

## 已修复

| # | 问题 | 修复方向 | 证据 |
| --- | --- | --- | --- |
| `rf-385` | 合并稿重复句没有判据 | 把读数延伸到合并稿 | 已修复：`MergedProseDuplicateTest` |
| `rf-386` | 重定位跨度过冲 | 就近搜索 | 已修复：`RepairRetargetTest` |
"""

LOG = """# 变更日志

## [0.9-dev]

- **归档副本可列可删**（`plan-73`）：三个入口都有。
- **合并稿重复句**（`rf-385`）：延伸读数。
- **与归档无关的一条**：留在当前段。
"""


class ItemArchiveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.docs = self.tmp.name
        os.makedirs(os.path.join(self.docs, "managements"))
        for name, body in (("plan", PLAN), ("review-findings", RF), ("changelog", LOG)):
            with open(os.path.join(self.docs, "managements", f"{name}.md"), "w", encoding="utf-8") as fh:
                fh.write(body)
        self.mod = __import__("core.docs_archive", fromlist=["x"])

    def live(self, name):
        with open(os.path.join(self.docs, "managements", f"{name}.md"), encoding="utf-8") as fh:
            return fh.read()

    def archived(self, name):
        with open(os.path.join(self.docs, "archive", "v0.9", f"archived_{name}.0.9.md"), encoding="utf-8") as fh:
            return fh.read()

    def archive(self, items):
        plan = self.mod.build_plan("0.9", self.docs, [], "2026-12-14", cut_ledgers=False, items=items)
        self.assertEqual(plan.errors, [])
        self.assertTrue(plan.cut_rows)
        self.mod.apply_plan(plan, [])

    def test_a_closed_plan_row_and_its_entry_move_together(self):
        self.archive({"plan-73"})
        self.assertNotIn("plan-73", self.live("plan"))
        self.assertIn("plan-74", self.live("plan"))
        self.assertIn("plan-73", self.archived("plan"))
        self.assertNotIn("plan-73", self.live("changelog"))
        self.assertIn("plan-73", self.archived("changelog"))

    def test_a_fixed_finding_row_moves_with_its_evidence(self):
        self.archive({"rf-385"})
        self.assertNotIn("rf-385", self.live("review-findings"))
        self.assertIn("rf-386", self.live("review-findings"))
        self.assertIn("MergedProseDuplicateTest", self.archived("review-findings"))

    def test_an_entry_that_names_no_archived_id_stays_put(self):
        self.archive({"plan-73", "rf-385"})
        self.assertIn("与归档无关的一条", self.live("changelog"))
        self.assertNotIn("与归档无关的一条", self.archived("changelog"))

    def test_archiving_the_same_items_twice_changes_nothing(self):
        self.archive({"plan-73"})
        plan = self.mod.build_plan("0.9", self.docs, [], "2026-12-14", cut_ledgers=False, items={"plan-73"})
        self.assertEqual(plan.cut_rows, True)
        self.mod.apply_plan(plan, [])
        self.assertEqual(self.archived("plan").count("plan-73"), 1)


if __name__ == "__main__":
    unittest.main()
