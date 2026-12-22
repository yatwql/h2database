#!/usr/bin/env python3
"""Fresh-book chapter planning: deterministic grouping, LLM plan validation, TOML write."""

from __future__ import annotations

import contextlib
import glob
import importlib
import io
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

    def _write_inventory(self, packages: dict | None = None):
        state = os.path.join(self.root, "data", "state")
        os.makedirs(state, exist_ok=True)
        payload = _packages() if packages is None else packages
        with open(os.path.join(state, "source-inventory.json"), "w", encoding="utf-8") as fh:
            json.dump({"packages": payload}, fh)
        config = importlib.import_module("lib._config")
        self.addCleanup(config.reset, config.current())
        config.reset(config.Config(self.root))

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

    def test_duplicate_slug_chain_gets_unique_prefixes(self):
        plan = self.mod._validate_plan(
            [
                {"slug": "same", "title": "A", "packages": ["a"]},
                {"slug": "same", "title": "B", "packages": ["b"]},
                {"slug": "2-same", "title": "C", "packages": ["c"]},
            ],
            {"a", "b", "c"},
        )
        self.assertEqual([item["slug"] for item in plan], ["same", "2-same", "3-2-same"])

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

    def test_zero_unit_wrapper_packages_do_not_get_their_own_chapter(self):
        packages = {
            "core": {
                "files": 1,
                "lines": 300,
                "summary": "core",
                "classes": [{"name": "Engine", "lines": 300}],
            },
            "cmd/tool": {
                "files": 1,
                "lines": 120,
                "summary": "cli",
                "classes": [{"name": "Main", "lines": 120}],
            },
            "core.wrapper": {"files": 1, "lines": 1, "summary": "wrapper", "classes": []},
        }
        plan = self.mod._deterministic_plan(packages)
        selectors = [selector for item in plan for selector in item["packages"]]
        self.assertEqual(sorted(selectors), sorted(packages))
        self.assertEqual(len(selectors), len(set(selectors)))
        self.assertFalse(any(item["packages"] == ["core.wrapper"] for item in plan))
        host = next(item for item in plan if "core.wrapper" in item["packages"])
        self.assertIn("core", {selector.split("@", 1)[0] for selector in host["packages"]})
        self.assertEqual(
            self.mod._empty_host(
                "core.wrapper", packages["core.wrapper"], ["cmd/tool", "core"], packages
            ),
            "core",
        )

    def test_a_single_body_chapter_is_not_collapsed_by_an_empty_wrapper(self):
        packages = {
            "core": {
                "files": 1,
                "lines": 200,
                "classes": [{"name": "Engine", "lines": 200}],
            },
            "core.wrapper": {"files": 1, "lines": 1, "classes": []},
        }
        plan = self.mod._deterministic_plan(packages)
        self.assertEqual(len(plan), 2)
        self.assertEqual([item["packages"] for item in plan], [["core"], ["core.wrapper"]])

    def test_an_empty_wrapper_prefers_a_package_it_depends_on(self):
        packages = {
            "util": {"classes": [{"name": "U", "lines": 10}]},
            "core": {"classes": [{"name": "C", "lines": 10}]},
            "core.empty": {"classes": [], "depends_on": {"util": 1}},
        }
        self.assertEqual(
            self.mod._empty_host("core.empty", packages["core.empty"], ["util", "core"], packages),
            "util",
        )

    def test_leftover_packages_after_a_dominant_split_are_clustered_by_dependency(self):
        packages = {
            "bolt": {
                "files": 10,
                "lines": 500,
                "summary": "core",
                "classes": [
                    {"name": f"C{i}", "lines": 100 - i, "summary": f"c{i}"} for i in range(4)
                ],
            },
            "util": {"files": 1, "lines": 40, "summary": "util", "depends_on": {}},
            "cmd/bolt": {
                "files": 1,
                "lines": 30,
                "summary": "cli",
                "depends_on": {"util": 1},
            },
        }
        plan = self.mod._deterministic_plan(packages)
        groups = [set(item["packages"]) for item in plan]
        self.assertTrue(any({"util", "cmd/bolt"} <= group for group in groups))

    def test_a_lone_package_with_one_named_class_keeps_the_bare_package(self):
        packages = {
            "bolt": {
                "files": 1,
                "lines": 100,
                "classes": [{"name": "DB", "lines": 100, "summary": "db"}],
            }
        }
        plan = self.mod._deterministic_plan(packages)
        self.assertEqual([item["packages"] for item in plan], [["bolt"]])
        reply = json.dumps([{"slug": "bolt", "title": "Bolt", "packages": ["bolt"]}])
        with mock.patch("lib._llm.complete", return_value=reply) as complete:
            llm_plan = self.mod._llm_plan(packages)
        self.assertEqual([item["packages"] for item in llm_plan], [["bolt"]])
        self.assertNotIn("bolt@DB", complete.call_args.args[0])

    def test_llm_plan_validates_unit_selectors_for_a_single_package(self):
        packages = {
            "bolt": {
                "classes": [
                    {"name": "DB", "lines": 10, "summary": "db"},
                    {"name": "Tx", "lines": 5, "summary": "tx"},
                    {"lines": 1, "summary": "nameless"},
                ]
            }
        }
        reply = json.dumps(
            [
                {"slug": "db", "title": "DB", "packages": ["bolt@DB"]},
                {"slug": "tx", "title": "TX", "packages": ["bolt@Tx"]},
            ]
        )
        with mock.patch("lib._llm.complete", return_value=reply) as complete:
            plan = self.mod._llm_plan(packages)
        self.assertEqual([item["packages"] for item in plan], [["bolt@DB"], ["bolt@Tx"]])
        self.assertNotIn("bolt@None", complete.call_args.args[0])

    def test_duplicate_selectors_in_one_llm_item_are_dropped(self):
        plan = self.mod._validate_plan(
            [{"slug": "all", "title": "A", "packages": ["a", "a", "b"]}], {"a", "b"}
        )
        self.assertEqual(plan[0]["packages"], ["a", "b"])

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
        self.assertFalse(os.path.exists(os.path.join(self.root, "data", "tmp", "generated-backup")))

    def test_unit_chapters_split_a_path_connected_component_by_file(self):
        info = {
            "classes": [
                {
                    "name": f"C{i}",
                    "lines": 100 - i * 10,
                    "file": "shared.go" if i >= 4 else f"c{i}.go",
                    "summary": f"c{i}",
                }
                for i in range(6)
            ],
            "paths": [{"entry": "C0.Open", "sink": f"C{i}.Run"} for i in range(1, 6)],
        }
        plan = self.mod._unit_chapters("bolt", info)
        self.assertIsNotNone(plan)
        self.assertGreaterEqual(len(plan), 2)
        self.assertLessEqual(len(plan), 4)
        selectors = {selector for item in plan for selector in item["packages"]}
        self.assertEqual(selectors, {f"bolt@C{i}" for i in range(6)})
        shared = next(item["packages"] for item in plan if "bolt@C4" in item["packages"])
        self.assertIn("bolt@C5", shared)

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
        db_group = next(group for group in selectors if "bolt@DB" in group)
        self.assertTrue({"bolt@DB", "bolt@Tx", "bolt@ConstX"} <= db_group)
        self.assertNotIn("bolt@Bucket", db_group)

    def test_a_small_unit_does_not_become_its_own_chapter(self):
        info = {
            "classes": [
                {"name": "DB", "lines": 100, "file": "db.go", "summary": "db"},
                {"name": "Open", "lines": 80, "file": "open.go", "summary": "open"},
                {"name": "Close", "lines": 60, "file": "close.go", "summary": "close"},
                {"name": "ConstX", "lines": 1, "file": "const.go", "summary": "const"},
            ],
        }
        plan = self.mod._unit_chapters("bolt", info)
        self.assertIsNotNone(plan)
        groups = [item["packages"] for item in plan]
        selectors = {selector for group in groups for selector in group}
        self.assertEqual(selectors, {"bolt@DB", "bolt@Open", "bolt@Close", "bolt@ConstX"})
        self.assertNotIn(["bolt@ConstX"], groups)
        const_group = next(group for group in groups if "bolt@ConstX" in group)
        self.assertGreater(len(const_group), 1)

    def test_real_path_rows_resolve_methods_by_file_and_api(self):
        info = {
            "classes": [
                {
                    "name": "DB",
                    "lines": 100,
                    "file": "db.java",
                    "rel": "db.java",
                    "api": ["Open"],
                    "api_lines": {"Open": 10},
                },
                {
                    "name": "Bucket",
                    "lines": 90,
                    "file": "bucket.java",
                    "rel": "bucket.java",
                    "api": ["Get"],
                    "api_lines": {"Get": 7},
                },
                {
                    "name": "Tx",
                    "lines": 80,
                    "file": "tx.java",
                    "rel": "tx.java",
                    "api": ["Begin"],
                    "api_lines": {"Begin": 5},
                },
            ],
            "paths": [
                {
                    "entry": "Open",
                    "entry_rel": "db.java",
                    "entry_line": 10,
                    "sink": "Tx.Begin",
                    "sink_rel": "tx.java",
                    "sink_line": 5,
                    "hops": 1,
                    "broken_at": "",
                }
            ],
        }
        plan = self.mod._unit_chapters("bolt", info)
        self.assertIsNotNone(plan)
        groups = [set(item["packages"]) for item in plan]
        db_group = next(group for group in groups if "bolt@DB" in group)
        self.assertIn("bolt@Tx", db_group)
        self.assertNotIn("bolt@Bucket", db_group)

    def test_a_small_dependent_package_cluster_splits_for_the_two_chapter_floor(self):
        packages = {
            "bolt": {"files": 2, "lines": 120, "summary": "core", "depends_on": {}},
            "cmd/bolt": {
                "files": 2,
                "lines": 100,
                "summary": "cli",
                "depends_on": {"bolt": 1},
            },
        }
        plan = self.mod._deterministic_plan(packages)
        self.assertEqual(len(plan), 2)
        self.assertEqual({p for item in plan for p in item["packages"]}, {"bolt", "cmd/bolt"})

    def test_a_connected_multi_package_book_never_collapses_to_one_chapter(self):
        packages = {
            "core": {
                "files": 1,
                "lines": 120,
                "summary": "core",
                "depends_on": {"cli": 1},
                "classes": [{"name": "Engine", "kind": "type", "lines": 120}],
            },
            "cli": {
                "files": 1,
                "lines": 100,
                "summary": "cli",
                "depends_on": {"core": 1},
                "classes": [{"name": "Main", "kind": "function", "lines": 100}],
            },
        }
        plan = self.mod._deterministic_plan(packages)
        self.assertGreaterEqual(len(plan), 2)
        self.assertEqual({p for item in plan for p in item["packages"]}, set(packages))

    def test_dependency_star_does_not_collapse_into_one_chapter(self):
        packages = {
            "core": {"files": 1, "lines": 100, "summary": "core", "depends_on": {"core": 1}}
        }
        for index in range(1, 7):
            packages[f"pkg{index}"] = {
                "files": 1,
                "lines": 50 + index,
                "summary": f"pkg{index}",
                "depends_on": {"core": 1},
            }
        plan = self.mod._deterministic_plan(packages)
        self.assertGreaterEqual(len(plan), 2)
        self.assertEqual({p for item in plan for p in item["packages"]}, set(packages))

    def test_main_backs_up_old_book_toml_before_rewriting(self):
        self._write_inventory()
        book_toml = os.path.join(self.root, "data", "book", "book.toml")
        with open(book_toml, encoding="utf-8") as fh:
            before = fh.read()
        self.assertEqual(self.mod.main([]), 0)
        backups = glob.glob(
            os.path.join(self.root, "data", "tmp", "generated-backup", "*", "book.toml")
        )
        self.assertEqual(len(backups), 1, backups)
        with open(backups[0], encoding="utf-8") as fh:
            self.assertEqual(fh.read(), before)

    def test_backup_failure_warns_and_still_writes_the_plan(self):
        self._write_inventory()
        book_toml = os.path.join(self.root, "data", "book", "book.toml")
        stderr = io.StringIO()
        with (
            mock.patch.object(
                self.mod._fsutil,
                "ensure_dir",
                side_effect=self.mod._errors.ToolError("error: cannot create directory"),
            ),
            contextlib.redirect_stderr(stderr),
        ):
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("备份失败", stderr.getvalue())
        with open(book_toml, encoding="utf-8") as fh:
            self.assertIn("ch-1-bolt.md", fh.read())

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

    def test_unit_chapter_title_and_blurb_come_from_substantive_unit_not_constant(self):
        info = {
            "classes": [
                {
                    "name": "MaxSize",
                    "kind": "const",
                    "lines": 120,
                    "file": "core.go",
                    "summary": "constant value",
                },
                {
                    "name": "Engine",
                    "kind": "type",
                    "lines": 100,
                    "file": "core.go",
                    "summary": "engine docs",
                    "api": ["Open"],
                    "api_lines": {"Open": 12},
                    "public_methods": 1,
                },
            ],
            "paths": [],
        }
        plan = self.mod._unit_chapters("pkg", info)
        self.assertEqual(len(plan), 1)
        self.assertIn("Engine", plan[0]["title"])
        self.assertIn("组件实现", plan[0]["title"])
        self.assertNotIn("MaxSize", plan[0]["title"])
        self.assertIn("engine docs", plan[0]["blurb"])
        self.assertIn("Engine", plan[0]["blurb"])
        self.assertIn("2 个单元", plan[0]["blurb"])
        self.assertNotIn("constant value", plan[0]["blurb"])
        self.assertEqual(set(plan[0]["packages"]), {"pkg@Engine", "pkg@MaxSize"})

    def test_deterministic_unit_title_and_blurb_name_both_leading_units(self):
        info = {
            "classes": [
                {
                    "name": "Engine",
                    "kind": "type",
                    "lines": 100,
                    "file": "core.go",
                    "summary": "engine docs",
                    "api": ["Open"],
                    "api_lines": {"Open": 12},
                    "public_methods": 1,
                },
                {
                    "name": "Tx",
                    "kind": "type",
                    "lines": 80,
                    "file": "core.go",
                    "summary": "transaction docs",
                    "api": ["Commit"],
                    "api_lines": {"Commit": 22},
                    "public_methods": 1,
                },
                {
                    "name": "MaxSize",
                    "kind": "const",
                    "lines": 10,
                    "file": "core.go",
                    "summary": "constant",
                },
            ],
            "paths": [],
        }
        plan = self.mod._unit_chapters("pkg", info)
        self.assertEqual(len(plan), 1)
        title = plan[0]["title"]
        self.assertIn("Engine", title)
        self.assertIn("Tx", title)
        self.assertNotIn("MaxSize", title)
        blurb = plan[0]["blurb"]
        self.assertIn("engine docs", blurb)
        self.assertIn("transaction docs", blurb)
        self.assertIn("3 个单元", blurb)
        self.assertEqual(blurb, blurb[:160])

    def test_deterministic_titles_use_themes_without_raw_et_cetera(self):
        info = {
            "lines": 500,
            "files": 3,
            "classes": [
                {
                    "name": "DB",
                    "kind": "type",
                    "lines": 200,
                    "file": "db.go",
                    "summary": "database",
                    "api": ["Open"],
                    "api_lines": {"Open": 10},
                    "public_methods": 1,
                },
                {
                    "name": "Tx",
                    "kind": "type",
                    "lines": 120,
                    "file": "tx.go",
                    "summary": "transaction",
                    "api": ["Commit"],
                    "api_lines": {"Commit": 20},
                    "public_methods": 1,
                },
                {
                    "name": "OpenDB",
                    "kind": "function",
                    "lines": 40,
                    "file": "open.go",
                    "summary": "open",
                },
            ],
        }
        plan = self.mod._deterministic_plan({"pkg": info})
        for item in plan:
            self.assertNotIn(" 等", item["title"])
            self.assertNotIn(" 等", item["blurb"])
            self.assertRegex(item["title"], r"(模块|组件|核心|入口|基础|类型|函数|协作|枢纽)")
        self.assertEqual(len({item["slug"] for item in plan}), len(plan))
        self.assertEqual(len({item["title"] for item in plan}), len(plan))

    def test_split_chapter_slugs_stay_unique_when_stems_collide(self):
        plan = [
            {"slug": "same", "title": "A", "packages": ["p@A"]},
            {"slug": "same", "title": "B", "packages": ["p@B"]},
        ]
        self.mod._ensure_unique_slugs(plan)
        self.assertEqual([item["slug"] for item in plan], ["same", "same-2"])

    def test_package_titles_and_blurbs_are_explanatory_with_role_and_units(self):
        single = {
            "core": {
                "files": 2,
                "lines": 180,
                "summary": "Core package",
                "classes": [
                    {"name": "Engine", "kind": "type", "lines": 100, "summary": "engine docs"},
                    {"name": "Tx", "kind": "type", "lines": 80, "summary": "transaction docs"},
                ],
            }
        }
        model = self.mod.source_model.SourceModel(single)
        entry = self.mod._package_entry(1, ["core"], single, model)
        self.assertIn("core：", entry["title"])
        self.assertIn("组件实现", entry["title"])
        self.assertIn("`Engine`（engine docs）", entry["blurb"])
        self.assertIn("`Tx`（transaction docs）", entry["blurb"])
        grouped = {
            "core": {
                "files": 1,
                "lines": 10,
                "summary": "core",
                "classes": [{"name": "Engine", "kind": "type", "lines": 10}],
            },
            "cli": {
                "files": 1,
                "lines": 10,
                "summary": "cli",
                "depends_on": {"core": 2},
                "classes": [],
            },
        }
        plan = self.mod._deterministic_plan(grouped)
        self.assertEqual(len(plan), 1)
        self.assertIn("相关包", plan[0]["title"])
        self.assertIn("2 个包", plan[0]["blurb"])
        self.assertIn("基础支撑", plan[0]["title"])

    def test_brief_and_split_prompt_carry_roles_apis_paths_dependencies_and_facts(self):
        packages = {
            "core": {
                "files": 2,
                "lines": 220,
                "summary": "Core storage",
                "depends_on": {"util": 3},
                "classes": [
                    {
                        "name": "Engine",
                        "kind": "type",
                        "lines": 140,
                        "summary": "engine docs",
                        "api": ["Open", "Run"],
                        "api_lines": {"Open": 12},
                        "rel": "core/engine.go",
                        "public_methods": 2,
                    },
                    {
                        "name": "Tx",
                        "kind": "type",
                        "lines": 60,
                        "summary": "tx docs",
                        "api": ["Commit"],
                        "api_lines": {"Commit": 20},
                        "rel": "core/tx.go",
                        "public_methods": 1,
                    },
                ],
                "paths": [
                    {
                        "entry": "Engine.Open",
                        "entry_rel": "core/engine.go",
                        "entry_line": 12,
                        "sink": "Tx.Commit",
                        "sink_rel": "core/tx.go",
                        "sink_line": 20,
                        "hops": 2,
                    }
                ],
                "invariants": [
                    {"kind": "assert", "text": "count > 0", "rel": "core/engine.go", "line": 18}
                ],
                "failures": [
                    {
                        "type": "panic",
                        "mode": "panic",
                        "reason": "checksum mismatch",
                        "rel": "core/engine.go",
                        "line": 22,
                    }
                ],
            },
            "util": {
                "files": 1,
                "lines": 40,
                "summary": "Utilities",
                "classes": [
                    {"name": "Helper", "kind": "function", "lines": 40, "summary": "helper"}
                ],
            },
        }
        brief = {row["package"]: row for row in self.mod._brief(packages)}
        core = brief["core"]
        self.assertEqual(core["role_label"], "入口层")
        self.assertEqual(core["public_api"], 3)
        self.assertEqual(core["invariants"]["count"], 1)
        self.assertEqual(core["failures"]["count"], 1)
        self.assertEqual(core["paths"][0]["entry"], "Engine.Open")
        self.assertEqual(core["paths"][0]["entry_anchor"], "core/engine.go:12")
        self.assertEqual(core["depends_on"][0]["role_label"], "基础层")
        self.assertEqual(core["units"][0]["name"], "Engine")
        self.assertIn("Open", core["units"][0]["api"])
        self.assertEqual(core["units"][0]["anchor"], "core/engine.go:12")

        reply = json.dumps(
            [
                {
                    "slug": "core",
                    "title": "核心与工具",
                    "blurb": "Engine 与 Tx",
                    "packages": ["core"],
                },
                {"slug": "util", "title": "工具函数", "blurb": "Helper", "packages": ["util"]},
            ],
            ensure_ascii=False,
        )
        with mock.patch("lib._llm.complete", return_value=reply) as complete:
            self.mod._llm_plan(packages)
        prompt = complete.call_args.args[0]
        for token in (
            "public_api",
            "role_label",
            "paths",
            "depends_on",
            "invariants",
            "failures",
            "core/engine.go:12",
            "Engine",
        ):
            self.assertIn(token, prompt)
        self.assertNotIn("core@Engine", prompt)

    def test_single_package_prompt_carries_context_and_unit_evidence(self):
        packages = {
            "core": {
                "files": 2,
                "lines": 200,
                "summary": "Core storage",
                "classes": [
                    {
                        "name": "Engine",
                        "kind": "type",
                        "lines": 120,
                        "summary": "engine docs",
                        "api": ["Open"],
                        "api_lines": {"Open": 12},
                        "rel": "core/engine.go",
                        "public_methods": 1,
                    },
                    {
                        "name": "Tx",
                        "kind": "type",
                        "lines": 80,
                        "summary": "tx docs",
                        "api": ["Commit"],
                        "api_lines": {"Commit": 20},
                        "rel": "core/tx.go",
                        "public_methods": 1,
                    },
                ],
                "paths": [
                    {
                        "entry": "Engine.Open",
                        "entry_rel": "core/engine.go",
                        "entry_line": 12,
                        "sink": "Tx.Commit",
                        "sink_rel": "core/tx.go",
                        "sink_line": 20,
                        "hops": 1,
                    }
                ],
            }
        }
        reply = json.dumps(
            [
                {"slug": "engine", "title": "引擎", "blurb": "Engine", "packages": ["core@Engine"]},
                {"slug": "tx", "title": "事务", "blurb": "Tx", "packages": ["core@Tx"]},
            ]
        )
        with mock.patch("lib._llm.complete", return_value=reply) as complete:
            self.mod._llm_plan(packages)
        prompt = complete.call_args.args[0]
        self.assertIn('"mode": "split"', prompt)
        self.assertIn('"context"', prompt)
        self.assertIn('"units"', prompt)
        self.assertIn("core@Engine", prompt)
        self.assertIn("core@Tx", prompt)
        self.assertIn("public_api", prompt)
        self.assertIn("core/engine.go:12", prompt)

    def test_llm_plan_prompt_asks_for_architecture_narrative_and_keeps_validation_robust(self):
        packages = {
            "core": {"files": 1, "lines": 100, "classes": [{"name": "Engine"}]},
            "cli": {"files": 1, "lines": 30, "classes": []},
        }
        reply = json.dumps(
            [
                {
                    "slug": "core",
                    "title": "核心",
                    "blurb": "不引用证据的简介",
                    "packages": ["core"],
                },
                {"slug": "cli", "title": "入口", "blurb": "入口", "packages": ["cli"]},
            ],
            ensure_ascii=False,
        )
        with mock.patch("lib._llm.complete", return_value=reply) as complete:
            plan = self.mod._llm_plan(packages)
        self.assertEqual([item["packages"] for item in plan], [["core"], ["cli"]])
        prompt = complete.call_args.args[0]
        self.assertIn("architectural narrative", prompt)
        self.assertIn("evidence", prompt)
        with mock.patch("lib._llm.complete", return_value=reply):
            plan = self.mod._llm_plan(packages)
        self.assertEqual([item["packages"] for item in plan], [["core"], ["cli"]])
        dropped = json.dumps(
            [
                {"slug": "core", "title": "核心", "packages": ["core", "nope"]},
                {"slug": "cli", "title": "入口", "packages": ["cli"]},
            ]
        )
        with mock.patch("lib._llm.complete", return_value=dropped) as complete:
            plan = self.mod._llm_plan(packages)
        self.assertEqual([item["packages"] for item in plan], [["core"], ["cli"]])
        self.assertIn("architectural narrative", complete.call_args.args[0])
        bad = json.dumps([{"slug": "core", "title": "核心", "packages": ["core"]}])
        with mock.patch("lib._llm.complete", return_value=bad):
            self.assertIsNone(self.mod._llm_plan(packages))

    def test_test_units_are_excluded_from_unit_chapters(self):
        info = {
            "classes": [
                {
                    "name": "Engine",
                    "kind": "type",
                    "lines": 60,
                    "file": "engine.go",
                    "summary": "engine",
                    "api": ["Open"],
                    "api_lines": {"Open": 4},
                    "public_methods": 1,
                },
                {
                    "name": "Helper",
                    "kind": "function",
                    "lines": 40,
                    "file": "helper.go",
                    "summary": "helper",
                },
                {
                    "name": "TestEngine",
                    "kind": "function",
                    "lines": 900,
                    "file": "engine_test.go",
                    "summary": "test",
                    "public_methods": 5,
                },
            ],
            "paths": [],
        }
        plan = self.mod._unit_chapters("pkg", info)
        selectors = [selector for item in plan for selector in item["packages"]]
        self.assertEqual(set(selectors), {"pkg@Engine", "pkg@Helper"})
        self.assertTrue(all("TestEngine" not in item["title"] for item in plan))
        self.assertNotIn("pkg@TestEngine", self.mod._scope({"pkg": info}))

    def test_package_chapters_rank_importance_above_raw_line_count(self):
        packages = {
            "flat": {
                "files": 1,
                "lines": 5000,
                "summary": "",
                "classes": [{"name": "Bulk", "kind": "const", "lines": 4000, "file": "bulk.go"}],
            },
            "core": {
                "files": 1,
                "lines": 800,
                "summary": "Core API",
                "classes": [
                    {
                        "name": "Engine",
                        "kind": "type",
                        "lines": 700,
                        "file": "engine.go",
                        "summary": "engine docs",
                        "api": ["Open", "Run", "Close"],
                        "api_lines": {"Open": 10},
                        "public_methods": 3,
                    }
                ],
            },
        }
        plan = self.mod._deterministic_plan(packages)
        self.assertEqual(plan[0]["packages"], ["core"])
        self.assertIn("role", plan[0])
        self.assertNotIn("section_hints", plan[0])
        self.assertEqual([item["slug"] for item in plan], ["1-core", "2-flat"])

    def test_brief_and_llm_prompt_read_classes_not_only_key_classes(self):
        packages = {
            "bolt": {
                "files": 2,
                "lines": 100,
                "summary": "core",
                "classes": [{"name": "DB"}, {"name": "Tx"}],
            },
            "cmd/bolt": {
                "files": 1,
                "lines": 80,
                "summary": "cli",
                "key_classes": [{"name": "Main"}],
            },
        }
        brief = {row["package"]: row for row in self.mod._brief(packages)}
        self.assertEqual(brief["bolt"]["classes"], ["DB", "Tx"])
        self.assertEqual(brief["cmd/bolt"]["classes"], ["Main"])
        reply = json.dumps(
            [
                {"slug": "core", "title": "核心", "packages": ["bolt"]},
                {"slug": "cli", "title": "命令行", "packages": ["cmd/bolt"]},
            ]
        )
        with mock.patch("lib._llm.complete", return_value=reply) as complete:
            self.mod._llm_plan(packages)
        prompt = complete.call_args.args[0]
        self.assertIn("DB", prompt)
        self.assertIn("Tx", prompt)
        self.assertIn("Main", prompt)

    def test_a_valid_llm_plan_is_not_recomputed_or_mislabelled(self):
        self._write_inventory()
        plan = [
            {"slug": "core", "title": "核心", "blurb": "核心", "packages": ["bolt"]},
            {"slug": "cli", "title": "命令行", "blurb": "命令行", "packages": ["cmd/bolt"]},
        ]
        output = io.StringIO()
        with (
            mock.patch.object(self.mod, "_llm_plan", return_value=plan),
            mock.patch.object(
                self.mod, "_deterministic_plan", side_effect=AssertionError("not needed")
            ) as deterministic,
            contextlib.redirect_stdout(output),
        ):
            self.assertEqual(self.mod.main(["--llm", "--dry-run"]), 0)
        deterministic.assert_not_called()
        self.assertIn("章节规划预览（LLM，未写入）", output.getvalue())

    def test_unparseable_llm_replies_also_warn_and_fall_back(self):
        self._write_inventory()
        for reply in ("not json at all", "[not, valid, json]"):
            with self.subTest(reply=reply):
                output, errors = io.StringIO(), io.StringIO()
                with (
                    mock.patch("lib._llm.complete", return_value=reply),
                    contextlib.redirect_stdout(output),
                    contextlib.redirect_stderr(errors),
                ):
                    self.assertEqual(self.mod.main(["--llm", "--dry-run"]), 0)
                self.assertIn("LLM chapter plan rejected", errors.getvalue())
                self.assertIn("章节规划预览（确定性分组，未写入）", output.getvalue())

    def test_a_rejected_llm_plan_warns_and_falls_back_to_deterministic_grouping(self):
        self._write_inventory()
        reply = json.dumps([{"slug": "core", "title": "核心", "packages": ["bolt"]}])
        output, errors = io.StringIO(), io.StringIO()
        with (
            mock.patch("lib._llm.complete", return_value=reply),
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(errors),
        ):
            self.assertEqual(self.mod.main(["--llm", "--dry-run"]), 0)
        self.assertIn("LLM chapter plan rejected", errors.getvalue())
        self.assertIn("章节规划预览（确定性分组，未写入）", output.getvalue())

    def test_large_single_package_scales_chapters_and_enriches_titles(self):
        info = {
            "lines": 6400,
            "files": 64,
            "classes": [
                {
                    "name": f"Unit{i}",
                    "kind": "type",
                    "lines": 100,
                    "file": f"unit{i}.go",
                    "summary": f"unit {i} responsibilities",
                    "api": ["Run"],
                    "api_lines": {"Run": 3},
                    "public_methods": 1,
                }
                for i in range(64)
            ],
            "paths": [],
        }
        plan = self.mod._unit_chapters("big", info)
        self.assertIsNotNone(plan)
        self.assertEqual(len(plan), 8)
        selectors = {selector for item in plan for selector in item["packages"]}
        self.assertEqual(selectors, {f"big@Unit{i}" for i in range(64)})
        titles = [item["title"] for item in plan]
        self.assertEqual(len(set(titles)), len(plan))
        for title, item in zip(titles, plan, strict=True):
            units = [selector.split("@", 1)[1] for selector in item["packages"]]
            self.assertTrue(any(unit in title for unit in units), title)
            self.assertIn("big", title)
        self.assertEqual(plan, self.mod._unit_chapters("big", info))

    def test_large_multi_package_scales_to_the_cap_and_keeps_titles_unique(self):
        packages = {}
        for index in range(58):
            packages[f"domain{index:02d}"] = {
                "files": 10,
                "lines": 4000,
                "summary": f"domain {index} overview",
                "depends_on": {},
                "classes": [
                    {
                        "name": f"Service{index:02d}Part{part}",
                        "kind": "type",
                        "lines": 100,
                        "file": f"domain{index:02d}/part{part}.go",
                        "summary": f"service {index} part {part}",
                        "api": ["Serve"],
                        "api_lines": {"Serve": 4},
                        "public_methods": 1,
                    }
                    for part in range(6)
                ],
            }
        plan = self.mod._deterministic_plan(packages)
        self.assertGreater(len(plan), 12)
        self.assertLessEqual(len(plan), self.mod.PACKAGE_CHAPTER_CAP)
        selectors = [selector for item in plan for selector in item["packages"]]
        self.assertEqual(sorted(selectors), sorted(packages))
        self.assertEqual(len(selectors), len(set(selectors)))
        titles = [item["title"] for item in plan]
        self.assertEqual(len(set(titles)), len(plan))
        unit_names = {unit["name"] for info in packages.values() for unit in info["classes"]}
        for item in plan:
            self.assertTrue(any(name in item["title"] for name in unit_names), item["title"])
            self.assertIn("`", item["blurb"])
            self.assertLessEqual(len(item["blurb"]), 160)
        self.assertEqual(plan, self.mod._deterministic_plan(packages))

    def test_path_aware_auxiliary_packages_are_excluded_from_chapter_planning(self):
        packages = {
            "fastapi": {
                "path": "fastapi",
                "lines": 1000,
                "classes": [{"name": "App", "lines": 90}],
            },
            "cmd": {"path": "cmd", "lines": 100, "classes": [{"name": "Main", "lines": 20}]},
            "tests.benchmarks": {"path": "tests/benchmarks", "lines": 9000, "classes": []},
            "docs_src.tutorial": {"path": "docs_src/tutorial", "lines": 9000, "classes": []},
            "com.example": {
                "path": "test-shrinker/src/main/java/com/example",
                "lines": 9000,
                "classes": [{"name": "Sample", "lines": 500}],
            },
        }
        plan = self.mod._deterministic_plan(packages)
        selectors = {selector for item in plan for selector in item["packages"]}
        self.assertTrue(selectors <= {"fastapi", "cmd", "fastapi@App", "cmd@Main"})
        self.assertTrue({"fastapi", "cmd"} <= selectors)
        self.assertTrue(any("fastapi" in selector for selector in selectors))
        self.assertFalse(
            any("tests" in selector or "docs_src" in selector for selector in selectors)
        )
        joined = " ".join(selector for item in plan for selector in item["packages"])
        self.assertNotIn("tests.benchmarks", joined)
        self.assertNotIn("docs_src.tutorial", joined)
        self.assertNotIn("com.example", joined)

    def test_hundreds_of_packages_scale_past_twelve_without_cramming(self):
        for count in (200, 600):
            with self.subTest(count=count):
                packages = {}
                for index in range(count):
                    name = f"domain{index:03d}"
                    packages[name] = {
                        "path": f"pkg/{name}",
                        "files": 2,
                        "lines": 100,
                        "summary": f"domain {index} overview",
                        "depends_on": {},
                        "classes": [
                            {
                                "name": f"Service{index:03d}",
                                "kind": "type",
                                "lines": 80,
                                "file": f"{name}/service.go",
                                "summary": f"service {index}",
                                "api": ["Serve"],
                                "api_lines": {"Serve": 4},
                                "public_methods": 1,
                            }
                        ],
                    }
                plan = self.mod._deterministic_plan(packages)
                self.assertGreater(len(plan), 12)
                self.assertLessEqual(len(plan), self.mod.PACKAGE_CHAPTER_CAP)
                selectors = [selector for item in plan for selector in item["packages"]]
                self.assertEqual(sorted(selectors), sorted(packages))
                self.assertLessEqual(max(len(item["packages"]) for item in plan), 12)
                titles = [item["title"] for item in plan]
                self.assertEqual(len(set(titles)), len(plan))
                for item in plan:
                    dominant = item["packages"][0]
                    expected_unit = "Service" + dominant.split("domain", 1)[1]
                    self.assertIn(expected_unit, item["title"], (dominant, item["title"]))

    def test_tiny_packages_and_units_do_not_create_empty_chapters(self):
        tiny_packages = {
            f"pkg{index}": {
                "files": 1,
                "lines": 2,
                "classes": [
                    {"name": f"T{index}", "kind": "type", "lines": 2, "file": f"t{index}.go"}
                ],
            }
            for index in range(12)
        }
        plan = self.mod._deterministic_plan(tiny_packages)
        self.assertEqual(len(plan), 1)
        self.assertEqual(set(plan[0]["packages"]), set(tiny_packages))
        tiny_info = {
            "lines": 20,
            "files": 12,
            "classes": [
                {
                    "name": f"U{index}",
                    "kind": "type",
                    "lines": 1,
                    "file": f"u{index}.go",
                    "summary": f"unit {index}",
                }
                for index in range(12)
            ],
        }
        split = self.mod._unit_chapters("tiny", tiny_info)
        self.assertIsNotNone(split)
        self.assertEqual(len(split), 1)
        self.assertEqual(
            {selector for item in split for selector in item["packages"]},
            {f"tiny@U{index}" for index in range(12)},
        )
        self.assertEqual(self.mod.unit_chapter_budget(tiny_info), 1)


if __name__ == "__main__":
    unittest.main()
