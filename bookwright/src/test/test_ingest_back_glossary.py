#!/usr/bin/env python3
"""Deterministic glossary generation from outline evidence and existing entries."""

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
                        "files": 2,
                        "lines": 120,
                        "summary": "核心引擎包",
                        "key_classes": [
                            {"name": "Engine", "kind": "type", "lines": 50, "summary": "核心引擎"},
                            {"name": "Scheduler", "kind": "type", "lines": 30, "summary": "调度器"},
                            {"name": "Queue", "kind": "type", "lines": 20, "summary": "队列"},
                            {"name": "Worker", "kind": "type", "lines": 10, "summary": ""},
                        ],
                    }
                },
            },
            {
                "file": "ch2-test.md",
                "packages": {
                    "org.example.core": {
                        "files": 3,
                        "lines": 80,
                        "summary": "核心模块",
                        "key_classes": [
                            {"name": "Facade", "kind": "type", "lines": 20, "summary": "门面"},
                            {"name": "Router", "kind": "type", "lines": 20, "summary": "路由"},
                            {"name": "Cache", "kind": "type", "lines": 10, "summary": "缓存"},
                        ],
                    }
                },
            },
        ]
    }


class BackGlossaryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "back_glossary", "ingest")
        state = os.path.join(self.root, "data", "state")
        os.makedirs(state, exist_ok=True)
        with open(os.path.join(state, "outline.json"), "w", encoding="utf-8") as fh:
            json.dump(_outline(), fh, ensure_ascii=False)
        self.ch1 = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        self.ch2 = os.path.join(self.root, "data", "manuscript", "ch2-test.md")
        with open(self.ch1, "w", encoding="utf-8") as fh:
            fh.write(
                "# 第1章 示例\n\n本章介绍 `org.example` 里的 Engine、Scheduler、Queue "
                "和 Worker 等组件。\n"
            )
        with open(self.ch2, "w", encoding="utf-8") as fh:
            fh.write(
                "# 第2章 核心\n\n本章介绍 `org.example.core` 里的 Facade、Router 和 Cache 等组件。\n"
            )
        self.glossary = os.path.join(self.root, "data", "manuscript", "back", "glossary.md")
        os.makedirs(os.path.dirname(self.glossary), exist_ok=True)
        with open(self.glossary, "w", encoding="utf-8") as fh:
            fh.write("# 术语表\n\n## A\n")

    def _terms(self, text: str) -> list[str]:
        import re

        return re.findall(r"^- \*\*([^*]+)\*\*", text, re.MULTILINE)

    def test_latin_term_occurrence_respects_token_boundaries(self):
        self.assertFalse(self.mod._contains("Stats", "TxStats"))
        self.assertFalse(self.mod._contains("Stats", "BucketStats"))
        self.assertTrue(self.mod._contains("Stats", "类型 `Stats` 定义于 db.go:930"))
        self.assertTrue(self.mod._contains("TxStats", "字段 stats: TxStats"))

    def test_generated_entries_are_grounded_bounded_and_cover_each_chapter(self):
        summary = self.mod.write_glossary()
        self.assertTrue(summary["written"])
        text = open(self.glossary, encoding="utf-8").read()
        terms = self._terms(text)
        self.assertGreaterEqual(len(terms), 8)
        self.assertLessEqual(len(terms), 12)
        for term in terms:
            self.assertTrue(
                term in open(self.ch1, encoding="utf-8").read()
                or term in open(self.ch2, encoding="utf-8").read(),
                term,
            )
            self.assertIn(f"- **{term}**", text)
        self.assertIn("- **Engine**", text)
        self.assertIn("核心引擎", text)
        self.assertIn("第1章", text)
        self.assertIn("第2章", text)
        # Every chapter clears the default terms floor through the generated glossary.
        for path in (self.ch1, self.ch2):
            body = open(path, encoding="utf-8").read()
            self.assertGreaterEqual(sum(1 for term in terms if term in body), 5)

    def test_generation_is_idempotent_and_preserves_user_authored_entries(self):
        user_text = "# 术语表\n\n- **人工术语**：这是手写定义（第1章）\n"
        with open(self.glossary, "w", encoding="utf-8") as fh:
            fh.write(user_text)
        self.mod.write_glossary()
        first = open(self.glossary, encoding="utf-8").read()
        self.assertIn("- **人工术语**：这是手写定义（第1章）", first)
        terms = self._terms(first)
        self.assertNotIn("人工术语", [t for t in terms if t != "人工术语"])
        self.mod.write_glossary()
        self.assertEqual(open(self.glossary, encoding="utf-8").read(), first)

    def test_definitions_are_chinese_factual_and_include_public_entry_terms(self):
        outline = _outline()
        engine = outline["chapters"][0]["packages"]["org.example"]["key_classes"][0]
        engine["api"] = ["start", "stop"]
        engine["api_lines"] = {"start": 12, "stop": 20}
        engine["rel"] = "org/example/Engine.java"
        engine["line"] = 5
        outline["chapters"][0]["packages"]["org.example"]["api_surface"] = [
            {
                "unit": "Engine",
                "api": "start",
                "kind": "type",
                "rel": "org/example/Engine.java",
                "line": 12,
            }
        ]
        with open(self.ch1, "w", encoding="utf-8") as fh:
            fh.write(
                "# 第1章 示例\n\n本章介绍 `org.example` 里的 Engine、Scheduler、Queue、Worker "
                "以及 Engine.start 等公开入口。\n"
            )
        entries = self.mod.select_entries(outline)
        by_term = {row["term"]: row["definition"] for row in entries}
        self.assertIn("Engine.start", by_term)
        for definition in by_term.values():
            self.assertRegex(definition, r"[\u4e00-\u9fff]")
            self.assertGreater(len(definition), 12)
        self.assertIn("公开入口", by_term["Engine"])
        self.assertNotEqual(by_term["org.example"].strip(), "`org.example`")
        self.assertIn("生产文件", by_term["org.example"])

    def test_shared_package_definition_counts_whole_package_surface(self):
        outline = {
            "chapters": [
                {
                    "file": "ch1-test.md",
                    "packages": {
                        "org.example": {
                            "files": 2,
                            "lines": 120,
                            "summary": "包注释",
                            "key_classes": [
                                {
                                    "name": "Engine",
                                    "kind": "type",
                                    "lines": 50,
                                    "public": True,
                                    "api": ["run"],
                                }
                            ],
                            "api_surface": [
                                {
                                    "unit": "Engine",
                                    "api": "run",
                                    "kind": "type",
                                    "rel": "E.java",
                                    "line": 1,
                                }
                            ],
                        }
                    },
                },
                {
                    "file": "ch2-test.md",
                    "packages": {
                        "org.example": {
                            "files": 2,
                            "lines": 120,
                            "summary": "包注释",
                            "key_classes": [
                                {
                                    "name": "Job",
                                    "kind": "type",
                                    "lines": 40,
                                    "public": True,
                                    "api": ["go", "stop"],
                                }
                            ],
                            "api_surface": [
                                {
                                    "unit": "Job",
                                    "api": "go",
                                    "kind": "type",
                                    "rel": "J.java",
                                    "line": 1,
                                },
                                {
                                    "unit": "Job",
                                    "api": "stop",
                                    "kind": "type",
                                    "rel": "J.java",
                                    "line": 2,
                                },
                            ],
                        }
                    },
                },
            ]
        }
        entries = self.mod.select_entries(outline)
        package = next(row for row in entries if row["term"] == "org.example")
        self.assertIn("3 个公开入口", package["definition"])
        self.assertIn("第1、2章", package["definition"])
        self.assertEqual(package["chapters"], [1, 2])

    def test_a_function_entry_is_not_defined_as_its_own_public_entry(self):
        outline = {
            "chapters": [
                {
                    "file": "ch1-test.md",
                    "packages": {
                        "org.example": {
                            "files": 1,
                            "lines": 20,
                            "key_classes": [
                                {
                                    "name": "NewMain",
                                    "kind": "function",
                                    "lines": 20,
                                    "api": ["NewMain"],
                                    "api_lines": {"NewMain": 3},
                                    "rel": "main.go",
                                    "line": 3,
                                }
                            ],
                        }
                    },
                }
            ]
        }
        with open(self.ch1, "w", encoding="utf-8") as fh:
            fh.write("# 第1章 示例\n\n本章介绍 `org.example` 里的 NewMain 函数。\n")
        entries = self.mod.select_entries(outline)
        by_term = {row["term"]: row["definition"] for row in entries}
        self.assertIn("NewMain", by_term)
        definition = by_term["NewMain"]
        self.assertNotIn("`NewMain` 是 `NewMain` 的公开入口", definition)
        self.assertIn("公开入口", definition)

    def test_api_entry_definition_carries_source_summary_duty(self):
        with open(self.ch1, "a", encoding="utf-8") as fh:
            fh.write("\n`Engine.start`\n")
        outline = _outline()
        outline["chapters"][0]["packages"]["org.example"]["key_classes"][0].update(
            {
                "api": ["start"],
                "api_lines": {"start": 12},
                "api_summaries": {"start": "Starts the engine loop."},
            }
        )
        with open(
            os.path.join(self.root, "data", "state", "outline.json"), "w", encoding="utf-8"
        ) as fh:
            json.dump(outline, fh, ensure_ascii=False)
        self.mod.write_glossary()
        text = open(self.glossary, encoding="utf-8").read()
        self.assertIn("Engine.start", text)
        self.assertIn("职责：Starts the engine loop", text)

    def test_empty_outline_leaves_existing_skeleton_untouched(self):
        with open(self.glossary, "w", encoding="utf-8") as fh:
            fh.write("# 术语表\n\n## A\n")
        summary = self.mod.write_glossary({"chapters": []})
        self.assertFalse(summary["written"])
        self.assertEqual(open(self.glossary, encoding="utf-8").read(), "# 术语表\n\n## A\n")


class ReferencedInventoryUnitTest(BackGlossaryTest):
    def test_referenced_inventory_unit_is_glossed_even_when_chapter_tables_cap_it(self):
        state = os.path.join(self.root, "data", "state")
        inventory = {
            "packages": {
                "org.example": {
                    "classes": [
                        {
                            "name": "pgid",
                            "kind": "type",
                            "lines": 1,
                            "rel": "page.go",
                            "file": "page.go",
                            "line": 28,
                            "summary": "",
                            "public": False,
                            "api": [],
                        }
                    ]
                }
            }
        }
        with open(os.path.join(state, "source-inventory.json"), "w", encoding="utf-8") as fh:
            json.dump(inventory, fh, ensure_ascii=False)
        with open(self.ch1, "a", encoding="utf-8") as fh:
            fh.write("事实表引用 `pgid`（第1章）。\n")
        entries = {row["term"]: row for row in self.mod.select_entries(_outline())}
        self.assertIn("pgid", entries)
        self.assertIn("page.go:28", entries["pgid"]["definition"])


if __name__ == "__main__":
    unittest.main()
