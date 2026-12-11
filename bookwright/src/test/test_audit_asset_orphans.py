#!/usr/bin/env python3
"""孤儿图片资产：没有图片行认领的资产要被点名，认领过的、记过账的不判。

The cases build a fixture book with one asset and one chapter, then move the picture line
and the baseline: a claimed asset passes, an unclaimed one fails, an accepted orphan
passes and stays accepted (a second run changes nothing), and the three kinds of orphan
(`PAIRED_FENCE` / `LOST` / `HAND_DRAWN`) are told apart by the one comparison the drift
gate also reads.
"""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

TOOLS_DIR = _fixture.TOOLS_DIR
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

CHAPTER = (
    "# 第1章 示例\n\n"
    "本节的判断来自 `Widget.run()`，见 `Widget.java:12-20`。\n\n"
    "**图 1-1: 开与关的次序**\n\n"
    "![图 1-1 开与关的次序](assets/diagrams/fig-1-1.svg)\n"
    "<!-- ascii-fallback -->\n"
    "```text\n"
    "<!-- 围栏 ch1:1-1 -->\n"
    "开 ──▶ 关\n"
    "```\n"
)
GENERATED = "<!-- Generated from the manuscript figure -->\n<svg><text>开 ──▶ 关</text></svg>\n"
HAND_DRAWN = "<svg><text>画出来的</text></svg>\n"


class AssetOrphansTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "asset_orphans")
        self.chapter = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        self.asset_dir = os.path.join(self.root, "data", "manuscript", "assets", "diagrams")
        os.makedirs(self.asset_dir, exist_ok=True)
        self.write_chapter(CHAPTER)

    def write_chapter(self, text: str) -> None:
        with open(self.chapter, "w", encoding="utf-8") as handle:
            handle.write(text)

    def write_asset(self, name: str, payload: str) -> str:
        path = os.path.join(self.asset_dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(payload)
        return path

    def run_gate(self, *args: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.mod.main(list(args))
        return code, buffer.getvalue()

    def baseline_path(self) -> str:
        return self.mod._baseline.path_for(self.mod.BASELINE)

    def test_an_asset_with_a_picture_line_passes(self):
        self.write_asset("fig-1-1.svg", GENERATED)
        code, out = self.run_gate()
        self.assertEqual(code, 0, out)
        self.assertIn("没人认领的 0 个", out)

    def test_an_asset_with_no_picture_line_fails(self):
        self.write_asset("fig-9-99.svg", GENERATED)
        code, out = self.run_gate()
        self.assertEqual(code, 1, out)
        self.assertIn("fig-9-99.svg", out)
        self.assertIn("记过账之外的孤儿", out)

    def test_an_accepted_orphan_passes_and_the_second_run_changes_nothing(self):
        self.write_asset("fig-9-99.svg", GENERATED)
        self.assertEqual(self.run_gate("--update-baseline")[0], 0)
        with open(self.baseline_path(), encoding="utf-8") as handle:
            first = handle.read()
        self.assertEqual(self.run_gate()[0], 0)
        self.assertEqual(self.run_gate()[0], 0)
        with open(self.baseline_path(), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), first)
        self.assertEqual(json.loads(first)["files"], {"fig-9-99.svg": 1})

    def test_a_new_orphan_beside_an_accepted_one_fails(self):
        self.write_asset("fig-9-99.svg", GENERATED)
        self.assertEqual(self.run_gate("--update-baseline")[0], 0)
        self.write_asset("fig-9-98.svg", GENERATED)
        code, out = self.run_gate()
        self.assertEqual(code, 1, out)
        self.assertIn("fig-9-98.svg", out)

    def test_accepting_a_new_orphan_over_the_recorded_stock_is_refused(self):
        self.write_asset("fig-9-99.svg", GENERATED)
        self.assertEqual(self.run_gate("--update-baseline")[0], 0)
        self.write_asset("fig-9-98.svg", GENERATED)
        code, out = self.run_gate("--update-baseline")
        self.assertEqual(code, 1, out)
        self.assertIn("拒绝重记", out)

    def test_the_kinds_name_what_can_be_done_about_the_orphan(self):
        body = "开 ──▶ 关\n"
        rendered = self.mod._mdfigures.rendered_body(body)
        self.assertEqual(self.mod.classify(rendered, [body]), "PAIRED_FENCE")
        self.assertEqual(self.mod.classify(rendered, ["别的图画的东西\n"]), "LOST")
        self.assertEqual(self.mod.classify(HAND_DRAWN, [body]), "HAND_DRAWN")

    def test_json_output_reports_the_assets_and_the_orphans(self):
        self.write_asset("fig-9-99.svg", GENERATED)
        code, out = self.run_gate("--json")
        payload = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(payload["assets"], 1)
        self.assertEqual([item["asset"] for item in payload["orphans"]], ["fig-9-99.svg"])


if __name__ == "__main__":
    unittest.main()
