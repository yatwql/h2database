#!/usr/bin/env python3
"""归档口径：台账行跟着迭代目录走，变更条目跟着台账行走。

`--topic` 以前只搬目录、台账一个字不动，于是「目录归档了、行还在主文档里」。
现在按编号搬行：`plan-N` 的已完成行、`rf-N` 的已修复行，以及点名叫这几个编号的
变更条目，一起进 `docs/archive/<版本>/`。
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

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
            with open(
                os.path.join(self.docs, "managements", f"{name}.md"), "w", encoding="utf-8"
            ) as fh:
                fh.write(body)
        self.mod = __import__("core.docs_archive", fromlist=["x"])

    def live(self, name):
        with open(os.path.join(self.docs, "managements", f"{name}.md"), encoding="utf-8") as fh:
            return fh.read()

    def archived(self, name):
        with open(
            os.path.join(self.docs, "archive", "v0.9", f"archived_{name}.0.9.md"), encoding="utf-8"
        ) as fh:
            return fh.read()

    def archive(self, items):
        plan = self.mod.build_plan(
            "0.9", self.docs, [], "2026-12-14", cut_ledgers=False, items=items
        )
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
        plan = self.mod.build_plan(
            "0.9", self.docs, [], "2026-12-14", cut_ledgers=False, items={"plan-73"}
        )
        self.assertEqual(plan.cut_rows, True)
        self.mod.apply_plan(plan, [])
        self.assertEqual(self.archived("plan").count("plan-73"), 1)

    def _topic_docs(self):
        os.makedirs(os.path.join(self.docs, "archive"), exist_ok=True)
        topic = os.path.join(self.docs, "plan", "demo")
        os.makedirs(topic, exist_ok=True)
        with open(os.path.join(topic, "design.md"), "w", encoding="utf-8") as fh:
            fh.write("# 设计\n\n`plan-73` 与 `rf-385`。\n")
        return ["--topic", "demo", "--date", "2026-12-14", "--docs", self.docs]

    def test_a_topic_cli_moves_rows_collected_from_its_documents(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "current_version", return_value="0.9"),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(self._topic_docs())
        self.assertEqual(code, 0, buffer.getvalue())
        self.assertNotIn("plan-73", self.live("plan"))
        self.assertNotIn("rf-385", self.live("review-findings"))
        self.assertNotIn("`plan-73`", self.live("changelog"))
        self.assertIn("plan-73", self.archived("plan"))
        self.assertIn("rf-385", self.archived("review-findings"))
        self.assertIn("`plan-73`", self.archived("changelog"))
        self.assertIn("台账行与变更条目一并迁出", buffer.getvalue())

    def test_no_ledger_topic_cli_leaves_rows_and_entries_in_place(self):
        argv = self._topic_docs() + ["--no-ledger"]
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "current_version", return_value="0.9"),
            redirect_stdout(buffer),
        ):
            code = self.mod.main(argv)
        self.assertEqual(code, 0, buffer.getvalue())
        self.assertIn("plan-73", self.live("plan"))
        self.assertIn("rf-385", self.live("review-findings"))
        self.assertIn("`plan-73`", self.live("changelog"))
        self.assertFalse(
            os.path.exists(os.path.join(self.docs, "archive", "v0.9", "archived_plan.0.9.md"))
        )
        self.assertTrue(
            os.path.isfile(os.path.join(self.docs, "archive", "v0.9", "demo", "design.md"))
        )
        self.assertIn("台账未动", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
