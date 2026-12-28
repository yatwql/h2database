#!/usr/bin/env python3
"""Outline: inventory -> chapter plan, conflicts, missing packages and CLI."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


class OutlineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "outline")

    def inventory(self, payload: dict) -> None:
        data = {"root": "h2/src/main", "totals": {"lines": 200, "packages": 2}, **payload}
        path = os.path.join(self.root, "data", "state", "source-inventory.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)

    def packages(self) -> dict:
        return {
            "org.example": {
                "lines": 120,
                "files": 3,
                "summary": "示例",
                "depends_on": {},
                "classes": [
                    {
                        "name": "Widget",
                        "lines": 40,
                        "public_methods": 2,
                        "summary": "组件",
                        "rel": "org/example/Widget.java",
                        "api": ["run"],
                    }
                ],
            },
            "org.example.core": {
                "lines": 80,
                "files": 2,
                "summary": "核心",
                "depends_on": {},
                "classes": [],
            },
        }

    def test_outline_maps_packages_to_chapters(self):
        self.inventory({"packages": self.packages()})
        outline = self.mod.build_outline()
        self.assertTrue(outline["chapters"])
        mapped = {ch["file"]: ch["packages"] for ch in outline["chapters"]}
        self.assertIn("ch1-test.md", mapped)

    def test_empty_chapter_mapping_assigns_all_packages_to_the_first_chapter(self):
        self.inventory({"packages": self.packages()})
        with mock.patch.object(
            self.mod._config, "chapter_packages", return_value={"ch1-test.md": []}
        ):
            outline = self.mod.build_outline()
        first = outline["chapters"][0]
        self.assertEqual(set(first["packages"]), {"org.example", "org.example.core"})

    def test_test_file_call_paths_stay_out_of_the_outline(self):
        payload = self.packages()
        payload["org.example"]["paths"] = [
            {
                "entry": "Widget.run",
                "entry_rel": "org/example/Widget.java",
                "sink": "Widget.run",
                "sink_rel": "org/example/Widget.java",
            },
            {
                "entry": "TestWidget.run",
                "entry_rel": "org/example/widget_test.go",
                "sink": "Widget.run",
                "sink_rel": "org/example/Widget.java",
            },
            {
                "entry": "TestWidget.other",
                "entry_rel": "test/widget_test.go",
                "sink": "Widget.run",
                "sink_rel": "org/example/Widget.java",
            },
        ]
        self.inventory({"packages": payload})
        outline = self.mod.build_outline()
        chapter = next(ch for ch in outline["chapters"] if ch["file"] == "ch1-test.md")
        paths = chapter["packages"]["org.example"]["paths"]
        self.assertEqual([row["entry"] for row in paths], ["Widget.run"])

    def test_missing_package_is_recorded(self):
        payload = self.packages()
        payload.pop("org.example.core")
        self.inventory({"packages": payload})
        outline = self.mod.build_outline()
        missing = [pkg for ch in outline["chapters"] for pkg in ch["missing_packages"]]
        self.assertIn("org.example.core", missing)

    def test_ownership_conflicts_are_reported(self):
        self.inventory({"packages": self.packages()})
        with mock.patch.object(
            self.mod._config,
            "chapter_packages",
            return_value={"ch1-test.md": ["org.example"], "ch2-test.md": ["org.example"]},
        ):
            outline = self.mod.build_outline()
        self.assertTrue(outline["ownership_conflicts"])

    def test_unit_selectors_split_one_package_across_chapters(self):
        payload = {
            "bolt": {
                "lines": 100,
                "files": 1,
                "summary": "core",
                "classes": [
                    {
                        "name": "DB",
                        "lines": 60,
                        "summary": "db",
                        "public_methods": 1,
                        "rel": "bolt/db.go",
                        "api": ["Open"],
                        "api_lines": {"Open": 10},
                        "api_summaries": {"Open": "Open prepares the store."},
                    },
                    {
                        "name": "Tx",
                        "lines": 40,
                        "summary": "tx",
                        "public_methods": 1,
                        "rel": "bolt/tx.go",
                        "api": ["Commit"],
                        "api_lines": {"Commit": 20},
                    },
                ],
                "failures": [{"type": "panic", "line": 1}],
                "invariants": [],
                "paths": [],
            }
        }
        self.inventory({"packages": payload})
        claims = {"ch1-test.md": ["bolt@DB"], "ch2-test.md": ["bolt@Tx"]}
        with mock.patch.object(self.mod._config, "chapter_packages", return_value=claims):
            outline = self.mod.build_outline()
        first, second = outline["chapters"]
        self.assertEqual(set(first["packages"]), {"bolt"})
        self.assertEqual([c["name"] for c in first["packages"]["bolt"]["key_classes"]], ["DB"])
        self.assertEqual([c["name"] for c in second["packages"]["bolt"]["key_classes"]], ["Tx"])
        # A unit-split chapter keeps the package's real size; the selected span is
        # recorded separately so chapters and the overview agree on 100 lines/1 file.
        self.assertEqual(first["packages"]["bolt"]["lines"], 100)
        self.assertEqual(second["packages"]["bolt"]["lines"], 100)
        self.assertEqual(first["packages"]["bolt"]["files"], 1)
        self.assertEqual(first["packages"]["bolt"]["selected_lines"], 60)
        self.assertEqual(second["packages"]["bolt"]["selected_lines"], 40)
        self.assertEqual(len(first["packages"]["bolt"]["failures"]), 1)
        self.assertEqual(second["packages"]["bolt"]["failures"], [])
        self.assertEqual(outline["ownership_conflicts"], {})

    def test_api_surface_lists_every_public_production_api_and_skips_tests(self):
        payload = {
            "org.example": {
                "lines": 120,
                "files": 2,
                "summary": "core",
                "classes": [
                    {
                        "name": "DB",
                        "lines": 100,
                        "public": True,
                        "summary": "db",
                        "public_methods": 1,
                        "kind": "type",
                        "rel": "pkg/db.go",
                        "api": ["Open"],
                        "api_lines": {"Open": 10},
                        "api_summaries": {"Open": "Open prepares the store."},
                    },
                    {
                        "name": "helper",
                        "lines": 10,
                        "public": False,
                        "summary": "",
                        "public_methods": 1,
                        "kind": "type",
                        "rel": "pkg/db.go",
                        "api": ["run"],
                        "api_lines": {"run": 20},
                    },
                    {
                        "name": "TestDB",
                        "lines": 10,
                        "public": True,
                        "summary": "",
                        "public_methods": 1,
                        "kind": "function",
                        "rel": "pkg/db_test.go",
                        "api": ["TestDB"],
                        "api_lines": {"TestDB": 5},
                    },
                ],
            }
        }
        self.inventory({"packages": payload})
        outline = self.mod.build_outline()
        chapter = next(ch for ch in outline["chapters"] if "org.example" in ch["packages"])
        entry = chapter["packages"]["org.example"]
        self.assertEqual(
            [(row["unit"], row["api"], row["rel"], row["line"]) for row in entry["api_surface"]],
            [("DB", "Open", "pkg/db.go", 10)],
        )
        self.assertEqual(entry["api_surface"][0]["summary"], "Open prepares the store.")
        self.assertEqual(
            [(row["unit"], row["rel"], row["line"]) for row in entry["unit_surface"]],
            [("DB", "pkg/db.go", 10)],
        )

    def test_unit_surface_lists_all_public_substantive_units_beyond_key_classes(self):
        classes = [
            {
                "name": f"Unit{index:02d}",
                "kind": "type",
                "public": True,
                "lines": 50 - index,
                "summary": f"unit {index}",
                "public_methods": 1,
                "rel": f"pkg/Unit{index:02d}.java",
                "api": ["run"],
                "api_lines": {"run": index + 1},
            }
            for index in range(10)
        ]
        classes.append(
            {
                "name": "Defaults",
                "kind": "const",
                "public": True,
                "lines": 5,
                "rel": "pkg/Defaults.java",
                "api": [],
                "api_lines": {},
            }
        )
        payload = {
            "org.example": {
                "lines": 600,
                "files": 11,
                "summary": "core",
                "classes": classes,
            }
        }
        self.inventory({"packages": payload})
        outline = self.mod.build_outline()
        chapter = next(ch for ch in outline["chapters"] if "org.example" in ch["packages"])
        entry = chapter["packages"]["org.example"]
        self.assertEqual(len(entry["key_classes"]), 8)
        names = {row["unit"] for row in entry["unit_surface"]}
        self.assertEqual(names, {f"Unit{index:02d}" for index in range(10)})
        self.assertNotIn("Defaults", names)

    def test_test_file_rows_are_excluded_from_failures_invariants_and_paths(self):
        payload = self.packages()
        payload["org.example"].update(
            {
                "failures": [
                    {
                        "type": "panic",
                        "mode": "panic",
                        "reason": "prod",
                        "rel": "org/example/Widget.java",
                        "line": 1,
                    },
                    {
                        "type": "panic",
                        "mode": "panic",
                        "reason": "test",
                        "rel": "tests/helper.go",
                        "line": 2,
                    },
                ],
                "invariants": [
                    {
                        "kind": "assert",
                        "text": "prod",
                        "rel": "org/example/Widget.java",
                        "line": 3,
                    },
                    {
                        "kind": "comment",
                        "text": "test",
                        "rel": "tests/helper.go",
                        "line": 4,
                    },
                ],
                "paths": [
                    {
                        "entry": "Widget.run",
                        "entry_rel": "org/example/Widget.java",
                        "sink": "Widget.run",
                        "sink_rel": "org/example/Widget.java",
                    },
                    {
                        "entry": "helper",
                        "entry_rel": "tests/helper.go",
                        "sink": "Widget.run",
                        "sink_rel": "org/example/Widget.java",
                    },
                    {
                        "entry": "Widget.run",
                        "entry_rel": "org/example/Widget.java",
                        "sink": "helper",
                        "sink_rel": "tests/helper.go",
                    },
                ],
            }
        )
        self.inventory({"packages": payload})
        outline = self.mod.build_outline()
        chapter = next(ch for ch in outline["chapters"] if ch["file"] == "ch1-test.md")
        entry = chapter["packages"]["org.example"]
        self.assertEqual([row["reason"] for row in entry["failures"]], ["prod"])
        self.assertEqual([row["text"] for row in entry["invariants"]], ["prod"])
        self.assertEqual(
            [(row["entry_rel"], row["sink_rel"]) for row in entry["paths"]],
            [("org/example/Widget.java", "org/example/Widget.java")],
        )

    def test_unit_chapters_get_their_own_package_facts_without_test_rows(self):
        payload = {
            "bolt": {
                "lines": 100,
                "files": 2,
                "summary": "core",
                "classes": [
                    {
                        "name": "DB",
                        "lines": 60,
                        "summary": "db",
                        "public_methods": 1,
                        "file": "db.go",
                        "rel": "bolt/db.go",
                        "api": ["Open"],
                        "api_lines": {"Open": 10},
                        "api_summaries": {"Open": "Open prepares the store."},
                    },
                    {
                        "name": "Tx",
                        "lines": 40,
                        "summary": "tx",
                        "public_methods": 1,
                        "file": "tx.go",
                        "rel": "bolt/tx.go",
                        "api": ["Commit"],
                        "api_lines": {"Commit": 20},
                    },
                ],
                "failures": [
                    {"type": "panic", "mode": "panic", "rel": "bolt/db.go", "line": 1},
                    {"type": "panic", "mode": "panic", "rel": "bolt/tx.go", "line": 2},
                    {"type": "panic", "mode": "panic", "rel": "bolt/db_test.go", "line": 3},
                    {"type": "panic", "mode": "panic", "rel": "", "line": 4},
                ],
                "invariants": [
                    {"kind": "assert", "text": "db", "rel": "bolt/db.go", "line": 5},
                    {"kind": "assert", "text": "tx", "rel": "bolt/tx.go", "line": 6},
                    {"kind": "comment", "text": "test", "rel": "bolt/db_test.go", "line": 7},
                ],
                "paths": [
                    {
                        "entry": "DB.Open",
                        "entry_rel": "bolt/db.go",
                        "sink": "DB.Open",
                        "sink_rel": "bolt/db.go",
                    },
                    {
                        "entry": "DB.Open",
                        "entry_rel": "bolt/db.go",
                        "sink": "Tx.Commit",
                        "sink_rel": "bolt/tx.go",
                    },
                    {
                        "entry": "Tx.Commit",
                        "entry_rel": "bolt/tx.go",
                        "sink": "Tx.Commit",
                        "sink_rel": "bolt/tx.go",
                    },
                    {
                        "entry": "TestDB",
                        "entry_rel": "bolt/db_test.go",
                        "sink": "DB.Open",
                        "sink_rel": "bolt/db.go",
                    },
                ],
            }
        }
        self.inventory({"packages": payload})
        claims = {"ch1-test.md": ["bolt@DB"], "ch2-test.md": ["bolt@Tx"]}
        with mock.patch.object(self.mod._config, "chapter_packages", return_value=claims):
            outline = self.mod.build_outline()
        first, second = outline["chapters"]
        db = first["packages"]["bolt"]
        tx = second["packages"]["bolt"]
        self.assertEqual([row["rel"] for row in db["failures"]], ["bolt/db.go", ""])
        self.assertEqual([row["rel"] for row in tx["failures"]], ["bolt/tx.go"])
        self.assertEqual([row["text"] for row in db["invariants"]], ["db"])
        self.assertEqual([row["text"] for row in tx["invariants"]], ["tx"])
        self.assertEqual(
            [(row["entry_rel"], row["sink_rel"]) for row in db["paths"]],
            [("bolt/db.go", "bolt/db.go"), ("bolt/db.go", "bolt/tx.go")],
        )
        self.assertEqual(
            [(row["entry_rel"], row["sink_rel"]) for row in tx["paths"]],
            [("bolt/db.go", "bolt/tx.go"), ("bolt/tx.go", "bolt/tx.go")],
        )

    def test_a_full_package_and_a_unit_selector_overlap_as_a_conflict(self):
        self.inventory({"packages": self.packages()})
        claims = {"ch1-test.md": ["org.example"], "ch2-test.md": ["org.example@Widget"]}
        with mock.patch.object(self.mod._config, "chapter_packages", return_value=claims):
            outline = self.mod.build_outline()
        self.assertIn("org.example@Widget", outline["ownership_conflicts"])

    def test_invalid_inventory_json_is_reported(self):
        path = os.path.join(self.root, "data", "state", "source-inventory.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        with self.assertRaises(SystemExit):
            self.mod.build_outline()

    def test_main_without_an_inventory_returns_two(self):
        path = os.path.join(self.root, "data", "state", "source-inventory.json")
        if os.path.exists(path):
            os.remove(path)
        code, out = _fixture.run_inproc(self.root, "outline.py")
        self.assertEqual(code, 2, out[-300:])
        self.assertIn("digest.py", out)

    def test_main_writes_the_outline(self):
        self.inventory({"packages": self.packages()})
        code, out = _fixture.run_inproc(self.root, "outline.py")
        self.assertEqual(code, 0, out[-300:])
        self.assertTrue(os.path.isfile(os.path.join(self.root, "data", "state", "outline.json")))

    def test_json_mode_prints_instead_of_writing(self):
        self.inventory({"packages": self.packages()})
        code, out = _fixture.run_inproc(self.root, "outline.py", "--json")
        self.assertEqual(code, 0)
        self.assertIn("chapters", json.loads(out[out.index("{") :]))

    def test_main_warns_about_packages_claimed_by_several_chapters(self):
        self.inventory({"packages": self.packages()})
        claims = {"ch1-test.md": ["org.example"], "ch2-test.md": ["org.example"]}
        out = io.StringIO()
        with (
            mock.patch.object(self.mod._config, "chapter_packages", return_value=claims),
            redirect_stdout(out),
        ):
            code = self.mod.main([])
        self.assertEqual(code, 0)
        self.assertIn("packages claimed by several chapters", out.getvalue())
        self.assertIn("org.example: ch1-test.md, ch2-test.md", out.getvalue())


class OverviewTest(unittest.TestCase):
    """Whole-book overview attached to the outline."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "outline")

    def inventory(self, packages: dict) -> dict:
        data = {
            "root": "src",
            "totals": {"lines": 10, "packages": len(packages)},
            "packages": packages,
        }
        path = os.path.join(self.root, "data", "state", "source-inventory.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        return self.mod.build_outline()

    def unit(self, name: str, lines: int, kind: str = "type", rel: str = "") -> dict:
        return {
            "name": name,
            "kind": kind,
            "lines": lines,
            "public_methods": 1,
            "summary": f"{name} summary",
            "rel": rel or f"src/{name}.py",
            "api": ["run"],
            "api_lines": {"run": 4},
        }

    def packages(self) -> dict:
        return {
            "app.core": {
                "lines": 300,
                "files": 4,
                "summary": "core summary",
                "depends_on": {"app.api": 2, "json": 1},
                "classes": [
                    self.unit("Engine", 180),
                    self.unit("Job", 60),
                    self.unit("Const", 999, kind="const"),
                    self.unit("TestEngine", 900, rel="tests/test_engine.py"),
                ],
                "failures": [
                    {
                        "type": "panic",
                        "mode": "panic",
                        "reason": "boom",
                        "rel": "src/Engine.py",
                        "line": 7,
                    },
                    {
                        "type": "panic",
                        "mode": "panic",
                        "reason": "test",
                        "rel": "tests/test_engine.py",
                        "line": 8,
                    },
                ],
                "invariants": [
                    {"kind": "assert", "text": "x > 0", "rel": "src/Engine.py", "line": 9},
                    {"kind": "comment", "text": "never null", "rel": "src/Engine.py", "line": 10},
                ],
                "paths": [
                    {
                        "entry": "Engine.run",
                        "entry_rel": "src/Engine.py",
                        "entry_line": 4,
                        "sink": "Job.run",
                        "sink_rel": "src/Job.py",
                        "sink_line": 6,
                        "hops": 2,
                    },
                    {
                        "entry": "Engine.run",
                        "entry_rel": "src/Engine.py",
                        "entry_line": 4,
                        "sink": "Job.skip",
                        "sink_rel": "src/Job.py",
                        "sink_line": 12,
                        "hops": 1,
                    },
                    {
                        "entry": "Engine.broken",
                        "entry_rel": "src/Engine.py",
                        "entry_line": 5,
                        "sink": "Job.run",
                        "sink_rel": "src/Job.py",
                        "sink_line": 6,
                        "hops": 1,
                        "broken_at": "Job.missing",
                    },
                    {
                        "entry": "TestEngine.run",
                        "entry_rel": "tests/test_engine.py",
                        "entry_line": 2,
                        "sink": "Job.run",
                        "sink_rel": "src/Job.py",
                        "sink_line": 6,
                        "hops": 1,
                    },
                ],
            },
            "app.api": {
                "lines": 100,
                "files": 2,
                "summary": "api summary",
                "depends_on": {},
                "classes": [self.unit("Command", 50)],
                "paths": [],
            },
            "app.test": {
                "lines": 9999,
                "files": 9,
                "summary": "test package",
                "depends_on": {},
                "classes": [self.unit("TestOnly", 9000)],
            },
        }

    def test_overview_lists_non_test_packages_totals_and_summaries(self):
        outline = self.inventory(self.packages())
        overview = outline["overview"]
        self.assertEqual(overview["first_chapter"], "ch1-test.md")
        self.assertEqual(overview["package_count"], 2)
        self.assertEqual(overview["total_lines"], 400)
        self.assertEqual(overview["total_files"], 6)
        self.assertEqual(set(overview["packages"]), {"app.api", "app.core"})
        self.assertEqual(overview["packages"]["app.core"]["summary"], "core summary")
        self.assertEqual(overview["packages"]["app.core"]["depends_on"]["app.api"], 2)
        self.assertNotIn("TestOnly", json.dumps(overview))
        self.assertNotIn("tests/test_engine.py", json.dumps(overview["packages"]))

    def test_overview_ranks_substantive_units_globally(self):
        outline = self.inventory(self.packages())
        overview = outline["overview"]
        names = [unit["name"] for unit in overview["units"]]
        self.assertEqual(names[:2], ["Engine", "Command"])
        self.assertNotIn("Const", names)
        self.assertNotIn("TestEngine", names)
        self.assertEqual(overview["units"][0]["package"], "app.core")
        self.assertGreaterEqual(
            overview["units"][0]["importance"], overview["units"][1]["importance"]
        )

    def test_overview_keeps_representative_production_paths_only(self):
        outline = self.inventory(self.packages())
        paths = outline["overview"]["paths"]
        self.assertEqual(len(paths), 1)
        self.assertEqual(paths[0]["entry"], "Engine.run")
        self.assertEqual(paths[0]["sink"], "Job.skip")
        self.assertEqual(paths[0]["package"], "app.core")
        self.assertEqual(paths[0]["entry_line"], 4)
        self.assertEqual(outline["overview"]["path_count"], 2)

    def test_overview_counts_invariants_and_failures_by_theme(self):
        outline = self.inventory(self.packages())
        overview = outline["overview"]
        self.assertEqual(overview["failure_count"], 1)
        self.assertEqual(overview["invariant_count"], 2)
        self.assertEqual(overview["failure_modes"], {"panic": 1})
        self.assertEqual(overview["failure_types"], {"panic": 1})
        self.assertEqual(overview["invariant_kinds"], {"assert": 1, "comment": 1})
        self.assertEqual(overview["failure_examples"][0]["package"], "app.core")
        self.assertEqual(overview["failure_examples"][0]["line"], 7)

    def test_overview_of_an_empty_inventory_is_safe(self):
        outline = self.inventory({})
        overview = outline["overview"]
        self.assertEqual(overview["package_count"], 0)
        self.assertEqual(overview["total_lines"], 0)
        self.assertEqual(overview["packages"], {})
        self.assertEqual(overview["units"], [])
        self.assertEqual(overview["paths"], [])
        self.assertEqual(overview["failure_count"], 0)

    def test_chapter_path_total_matches_the_consistency_gate(self):
        from lib import book_claims

        packages = {
            "org.example": {
                "selected_files": ["org/example/Widget.java"],
                "paths": [
                    {
                        "entry": "run",
                        "entry_rel": "org/example/Widget.java",
                        "entry_line": 3,
                        "sink": "Store.put",
                        "sink_rel": "org/example/Store.java",
                        "sink_line": 4,
                        "hops": 1,
                    },
                    {
                        "entry": "run",
                        "entry_rel": "org/example/Other.java",
                        "entry_line": 3,
                        "sink": "Store.put",
                        "sink_rel": "org/example/Store.java",
                        "sink_line": 4,
                        "hops": 1,
                    },
                    {
                        "entry": "stop",
                        "entry_rel": "org/example/Widget.java",
                        "entry_line": 8,
                        "sink": "Missing.go",
                        "sink_rel": "",
                        "sink_line": 0,
                        "hops": 0,
                        "broken_at": "Missing.go",
                    },
                ],
            },
            "org.example.core": {
                "selected_files": ["org/example/core/Core.java"],
                "paths": [
                    {
                        "entry": "go",
                        "entry_rel": "org/example/core/Core.java",
                        "entry_line": 3,
                        "sink": "Store.put",
                        "sink_rel": "org/example/Store.java",
                        "sink_line": 4,
                        "hops": 1,
                    },
                    {
                        "entry": "go",
                        "entry_rel": "org/example/core/Other.java",
                        "entry_line": 3,
                        "sink": "Store.put",
                        "sink_rel": "org/example/Store.java",
                        "sink_line": 4,
                        "hops": 1,
                    },
                ],
            },
        }
        expected = book_claims._outline_chapter_path_counts(
            {"chapters": [{"file": "ch1-test.md", "packages": packages}]}
        )
        self.assertEqual(self.mod.chapter_path_total(packages), expected["ch1-test.md"])

    def test_active_boltdb_overview_has_a_valid_shape(self):
        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "books",
            "boltdb-source-code-analysis",
            "state",
            "source-inventory.json",
        )
        if not os.path.isfile(path):
            self.skipTest("active boltdb inventory is not available")
        with open(path, encoding="utf-8") as fh:
            inventory = json.load(fh)
        overview = self.mod.overview_of(inventory["packages"])
        self.assertGreater(overview["package_count"], 0)
        self.assertGreater(overview["unit_count"], 0)
        self.assertNotIn("bolt_test", overview["packages"])
        self.assertTrue(all(unit["name"] for unit in overview["units"]))


if __name__ == "__main__":
    unittest.main()
