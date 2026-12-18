#!/usr/bin/env python3
"""Fresh-book chapter planning: deterministic grouping, LLM plan validation, TOML write."""

from __future__ import annotations

import importlib
import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


def _packages() -> dict:
    return {
        "bolt": {"files": 26, "lines": 4953, "summary": "core", "key_classes": []},
        "bolt_test": {"files": 6, "lines": 5409, "summary": "tests", "key_classes": []},
        "cmd/bolt": {"files": 2, "lines": 2098, "summary": "cli", "key_classes": []},
    }


class ChapterPlanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "chapter_plan")

    def test_deterministic_plan_skips_test_packages_and_splits_by_package(self):
        plan = self.mod._deterministic_plan(_packages())
        self.assertEqual(len(plan), 2)
        self.assertEqual([item["packages"] for item in plan], [["bolt"], ["cmd/bolt"]])
        self.assertEqual([item["slug"] for item in plan], ["1-bolt", "2-cmd-bolt"])

    def test_llm_plan_accepts_valid_json_and_rejects_unassigned_packages(self):
        reply = json.dumps(
            [
                {"slug": "core", "title": "核心", "blurb": "存储核心", "packages": ["bolt"]},
                {"slug": "cli", "title": "命令行", "blurb": "工具入口", "packages": ["cmd/bolt"]},
            ],
            ensure_ascii=False,
        )
        with mock.patch("lib._llm.complete", return_value=reply):
            plan = self.mod._llm_plan(_packages())
        self.assertEqual([item["slug"] for item in plan], ["core", "cli"])
        bad = json.dumps([{"slug": "core", "title": "核心", "packages": ["bolt"]}])
        with mock.patch("lib._llm.complete", return_value=bad):
            self.assertIsNone(self.mod._llm_plan(_packages()))

    def test_write_plan_replaces_the_chapters_block_and_keeps_the_rest(self):
        book_toml = os.path.join(self.root, "data", "book", "book.toml")
        with open(book_toml, encoding="utf-8") as fh:
            before = fh.read()
        plan = [
            {"slug": "core", "title": "核心", "blurb": "存储核心", "packages": ["bolt"]},
            {"slug": "cli", "title": "命令行", "blurb": "工具入口", "packages": ["cmd/bolt"]},
        ]
        files = self.mod.write_plan(plan, book_toml)
        self.assertEqual(files, ["ch-core.md", "ch-cli.md"])
        with open(book_toml, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn('"ch-core.md" = ["bolt"]', text)
        self.assertIn('"ch-cli.md" = ["cmd/bolt"]', text)
        self.assertNotIn("ch1-topic.md", text)
        self.assertIn("[sources]", text)
        self.assertIn("[sections]", text)
        self.assertEqual(before.count("[chapters]"), 1)

    def test_duplicate_llm_slugs_are_suffixed_and_ladder_is_preserved(self):
        plan = self.mod._validate_plan(
            [
                {"slug": "same", "title": "A", "packages": ["a"]},
                {"slug": "same", "title": "B", "packages": ["b"]},
            ],
            {"a", "b"},
        )
        self.assertEqual([item["slug"] for item in plan], ["same", "2-same"])
        book_toml = os.path.join(self.root, "data", "book", "book.toml")
        with open(book_toml, encoding="utf-8") as fh:
            text = fh.read()
        text = text.replace("[chapters]\n", '[chapters]\nladder = ["L1", "L2"]\n', 1)
        with open(book_toml, "w", encoding="utf-8") as fh:
            fh.write(text)
        self.mod.write_plan(
            [{"slug": "a", "title": "A", "blurb": "a", "packages": ["a"]}], book_toml
        )
        with open(book_toml, encoding="utf-8") as fh:
            self.assertIn('ladder = ["L1", "L2"]', fh.read())

    def test_a_single_package_splits_into_unit_chapters(self):
        packages = {
            "bolt": {
                "files": 10,
                "lines": 500,
                "summary": "core",
                "classes": [
                    {"name": "DB", "lines": 200, "summary": "database"},
                    {"name": "Bucket", "lines": 150, "summary": "bucket"},
                    {"name": "Tx", "lines": 100, "summary": "tx"},
                ],
            },
            "bolt_test": {"files": 2, "lines": 100, "classes": []},
        }
        plan = self.mod._deterministic_plan(packages)
        self.assertEqual(len(plan), 3)
        self.assertEqual(plan[0]["packages"], ["bolt@DB"])
        self.assertEqual(plan[1]["packages"], ["bolt@Bucket"])
        self.assertIn("bolt", plan[0]["title"])

    def test_a_dominant_package_splits_while_a_small_package_stays_a_chapter(self):
        packages = {
            "bolt": {
                "files": 10,
                "lines": 500,
                "summary": "core",
                "classes": [
                    {"name": f"C{i}", "lines": 100 - i, "summary": f"c{i}"} for i in range(4)
                ],
            },
            "cmd/bolt": {"files": 1, "lines": 50, "summary": "cli", "classes": []},
        }
        plan = self.mod._deterministic_plan(packages)
        self.assertGreaterEqual(len(plan), 4)
        selectors = [p for item in plan for p in item["packages"]]
        self.assertIn("bolt@C0", selectors)
        self.assertIn("cmd/bolt", selectors)

    def test_llm_plan_validates_unit_selectors_for_a_single_package(self):
        packages = {
            "bolt": {
                "classes": [
                    {"name": "DB", "lines": 10, "summary": "db"},
                    {"name": "Tx", "lines": 5, "summary": "tx"},
                ]
            }
        }
        reply = json.dumps(
            [
                {"slug": "db", "title": "DB", "packages": ["bolt@DB"]},
                {"slug": "tx", "title": "TX", "packages": ["bolt@Tx"]},
            ]
        )
        with mock.patch("lib._llm.complete", return_value=reply):
            plan = self.mod._llm_plan(packages)
        self.assertEqual([item["packages"] for item in plan], [["bolt@DB"], ["bolt@Tx"]])

    def test_dry_run_prints_without_writing(self):
        state = os.path.join(self.root, "data", "state")
        os.makedirs(state, exist_ok=True)
        with open(os.path.join(state, "source-inventory.json"), "w", encoding="utf-8") as fh:
            json.dump({"packages": _packages()}, fh)
        importlib.import_module("lib._config").reset(
            importlib.import_module("lib._config").Config(self.root)
        )
        book_toml = os.path.join(self.root, "data", "book", "book.toml")
        before = open(book_toml, encoding="utf-8").read()
        self.assertEqual(self.mod.main(["--dry-run"]), 0)
        self.assertEqual(open(book_toml, encoding="utf-8").read(), before)

    def test_unit_chapters_cluster_related_and_same_file_units(self):
        info = {
            "classes": [
                {"name": "DB", "lines": 50, "file": "db.go"},
                {"name": "Tx", "lines": 30, "file": "tx.go"},
                {"name": "Bucket", "lines": 20, "file": "bucket.go"},
                {"name": "ConstX", "lines": 1, "file": "db.go"},
            ],
            "paths": [{"entry": "DB.Open", "sink": "Tx.Begin"}],
        }
        plan = self.mod._unit_chapters("bolt", info)
        selectors = [set(item["packages"]) for item in plan]
        self.assertTrue(any({"bolt@DB", "bolt@Tx", "bolt@ConstX"} <= group for group in selectors))

    def test_main_without_inventory_reports_error(self):
        with mock.patch.object(
            self.mod, "_inventory_path", return_value=os.path.join(self.root, "missing.json")
        ):
            self.assertEqual(self.mod.main([]), 2)

    def test_main_writes_the_plan_from_fixture_inventory(self):
        state = os.path.join(self.root, "data", "state")
        os.makedirs(state, exist_ok=True)
        with open(os.path.join(state, "source-inventory.json"), "w", encoding="utf-8") as fh:
            json.dump({"packages": _packages()}, fh)
        importlib.import_module("lib._config").reset(
            importlib.import_module("lib._config").Config(self.root)
        )
        self.assertEqual(self.mod.main([]), 0)
        with open(os.path.join(self.root, "data", "book", "book.toml"), encoding="utf-8") as fh:
            self.assertIn("ch-1-bolt.md", fh.read())


if __name__ == "__main__":
    unittest.main()
