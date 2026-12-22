#!/usr/bin/env python3
"""Deterministic hierarchical index generation from outline and chapter text."""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


def _outline() -> dict:
    return {
        "chapters": [
            {
                "file": "ch1-test.md",
                "packages": {
                    "org.example": {
                        "lines": 200,
                        "files": 2,
                        "key_classes": [
                            {
                                "name": "Engine",
                                "kind": "type",
                                "lines": 120,
                                "public_methods": 2,
                                "rel": "org/example/Engine.java",
                                "line": 10,
                                "api": ["start", "stop"],
                                "api_lines": {"start": 12, "stop": 30},
                            }
                        ],
                    }
                },
            },
            {
                "file": "ch2-test.md",
                "packages": {
                    "org.example.core": {
                        "lines": 80,
                        "files": 1,
                        "key_classes": [
                            {
                                "name": "Scheduler",
                                "kind": "type",
                                "lines": 40,
                                "public_methods": 1,
                                "rel": "org/example/Scheduler.java",
                                "line": 8,
                                "api": ["run"],
                                "api_lines": {"run": 9},
                            }
                        ],
                    }
                },
            },
        ]
    }


class BackIndexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "back_index")
        state = os.path.join(self.root, "data", "state")
        os.makedirs(state, exist_ok=True)
        with open(os.path.join(state, "outline.json"), "w", encoding="utf-8") as fh:
            json.dump(_outline(), fh, ensure_ascii=False)
        for name, body in (
            (
                "ch1-test.md",
                "# 第1章 示例\n\n## 1.1 模块版图\n\nEngine 是入口。\n\n"
                "## 1.7 核心类型\n\n类型表。\n\n## 1.8 关键 API 与源码坐标\n\n"
                "### 1.8.3 源码坐标明细\n\n入口坐标表。\n",
            ),
            (
                "ch2-test.md",
                "# 第2章 核心\n\n## 2.1 模块版图\n\nScheduler 负责调度。\n\n"
                "## 2.7 核心类型\n\n类型表。\n\n## 2.8 关键 API 与源码坐标\n\n"
                "### 2.8.3 源码坐标明细\n\n入口坐标表。\n",
            ),
        ):
            with open(
                os.path.join(self.root, "data", "manuscript", name), "w", encoding="utf-8"
            ) as fh:
                fh.write(body)
        self.index = os.path.join(self.root, "data", "manuscript", "back", "index.md")
        os.makedirs(os.path.dirname(self.index), exist_ok=True)
        with open(self.index, "w", encoding="utf-8") as fh:
            fh.write("# 索引\n\n## A\n")

    def test_generated_index_has_main_sub_see_also_and_chapter_refs(self):
        summary = self.mod.write_index()
        self.assertTrue(summary["written"])
        text = open(self.index, encoding="utf-8").read()
        self.assertIn("<!-- auto-index:start -->", text)
        self.assertIn("- Engine —— §1.7", text)
        self.assertIn("  - Engine.start —— §1.8.3", text)
        self.assertIn("  - Scheduler.run —— §2.8.3", text)
        self.assertIn("参见： org.example", text)
        self.assertIn("第1章", text)
        self.assertIn("第2章", text)
        self.assertNotEqual(text.strip(), "# 索引\n\n## A")
        # Every main entry has a letter group and resolves through the xref parser.
        xrefs = _fixture.load_module(self.root, "index_xrefs")
        main, subs, see_alsos, sections = xrefs.parse_index(self.index)
        self.assertIn("Engine", main)
        self.assertGreaterEqual(len(subs), 3)
        self.assertTrue(see_alsos)
        self.assertTrue(sections)

    def test_generation_is_idempotent_and_preserves_user_entries(self):
        self.mod.write_index()
        first = open(self.index, encoding="utf-8").read()
        self.mod.write_index()
        self.assertEqual(open(self.index, encoding="utf-8").read(), first)
        with open(self.index, "w", encoding="utf-8") as fh:
            fh.write("# 索引\n\n- 人工条目 —— 第1章\n")
        self.mod.write_index()
        text = open(self.index, encoding="utf-8").read()
        self.assertIn("- 人工条目 —— 第1章", text)
        self.assertIn("Engine", text)

    def test_api_surface_rows_are_sub_entries_not_duplicate_main_entries(self):
        outline = _outline()
        outline["chapters"][0]["packages"]["org.example"]["api_surface"] = [
            {
                "unit": "Engine",
                "api": "start",
                "kind": "type",
                "rel": "org/example/Engine.java",
                "line": 12,
            }
        ]
        entries = self.mod.collect_entries(outline)
        terms = [row["term"] for row in entries]
        self.assertNotIn("Engine.start", terms)
        engine = next(row for row in entries if row["term"] == "Engine")
        labels = [row["label"] for row in engine["sub_entries"]]
        self.assertEqual(labels.count("Engine.start"), 1)
        self.assertEqual(
            engine["refs"],
            sorted(
                engine["refs"],
                key=lambda value: [
                    int(p) for p in value.replace("§", "").split(".") if p.isdigit()
                ],
            ),
        )

    def test_method_sub_entries_follow_the_declaration_section_of_their_chapter(self):
        outline = _outline()
        outline["chapters"][0]["file"] = "ch1-test.md"
        with open(
            os.path.join(self.root, "data", "manuscript", "ch1-test.md"),
            "w",
            encoding="utf-8",
        ) as fh:
            fh.write(
                "# 第1章 示例\n\n## 1.4 模块版图\n\nEngine 是入口。\n\n"
                "## 1.9 核心类型\n\n类型表。\n\n## 1.10 关键 API 与源码坐标\n\n"
                "### 1.10.4 源码坐标明细\n\n入口坐标表。\n"
            )
        entries = self.mod.collect_entries(outline)
        engine = next(row for row in entries if row["term"] == "Engine")
        self.assertEqual(engine["refs"], ["§1.9"])
        start = next(row for row in engine["sub_entries"] if row["label"] == "Engine.start")
        self.assertEqual(start["ref"], "§1.10.4")

    def test_method_named_like_its_type_keeps_a_distinct_sub_label(self):
        outline = _outline()
        unit = outline["chapters"][0]["packages"]["org.example"]["key_classes"][0]
        unit["api"].append("Engine")
        unit["api_lines"]["Engine"] = 99
        entries = self.mod.collect_entries(outline)
        engine = next(row for row in entries if row["term"] == "Engine")
        labels = [row["label"] for row in engine["sub_entries"]]
        self.assertIn("Engine.Engine", labels)
        self.assertNotIn("Engine", labels)


if __name__ == "__main__":
    unittest.main()
