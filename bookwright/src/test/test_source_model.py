#!/usr/bin/env python3
"""The language-agnostic source model: nodes, edges, ranking, tests and evidence."""

from __future__ import annotations

import copy
import datetime
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

from ingest import source_model  # noqa: E402 - ensured by the path above


def _inventory() -> dict:
    return {
        "core": {
            "lines": 800,
            "files": 4,
            "summary": "Core API",
            "depends_on": {},
            "failures": [{"type": "panic", "line": 10}],
            "invariants": [{"kind": "comment", "text": "must stay open"}],
            "paths": [
                {
                    "entry": "Engine.Open",
                    "sink": "Engine.Run",
                }
            ],
            "classes": [
                {
                    "name": "Engine",
                    "kind": "type",
                    "lines": 40,
                    "public": True,
                    "file": "engine.go",
                    "rel": "core/engine.go",
                    "summary": "Engine starts a session.",
                    "public_methods": 3,
                    "api": ["Open", "Run", "Close"],
                    "api_lines": {"Open": 12, "Run": 30},
                },
                {
                    "name": "Helper",
                    "kind": "function",
                    "lines": 25,
                    "public": False,
                    "file": "helper.go",
                    "rel": "core/helper.go",
                    "summary": "",
                    "api": [],
                    "api_lines": {},
                },
                {
                    "name": "TestEngine",
                    "kind": "function",
                    "lines": 900,
                    "public": True,
                    "file": "engine_test.go",
                    "rel": "core/engine_test.go",
                    "summary": "tests",
                    "public_methods": 4,
                    "api": ["TestOpen", "TestRun"],
                    "api_lines": {},
                },
            ],
        },
        "flat": {
            "lines": 5000,
            "files": 1,
            "summary": "",
            "depends_on": {},
            "classes": [
                {
                    "name": "Bulk",
                    "kind": "const",
                    "lines": 4000,
                    "file": "bulk.go",
                    "rel": "flat/bulk.go",
                    "summary": "bulk data",
                }
            ],
        },
        "core/util": {
            "lines": 200,
            "files": 1,
            "summary": "Helpers",
            "depends_on": {"core": 2},
            "classes": [],
        },
        "core_test": {
            "lines": 9000,
            "files": 3,
            "summary": "tests",
            "classes": [],
        },
    }


class UnitRankingTest(unittest.TestCase):
    def test_importance_ranks_public_api_and_calls_above_raw_line_count(self):
        info = _inventory()["core"]
        ranked = source_model.ranked_units(info)
        names = [unit["name"] for unit in ranked]
        self.assertEqual(names[0], "Engine")
        self.assertIn("Helper", names)
        self.assertNotIn("TestEngine", names)
        self.assertGreater(ranked[0]["importance"], ranked[1]["importance"])

    def test_a_large_constant_never_outranks_a_substantive_unit(self):
        info = {
            "classes": [
                {
                    "name": "HugeConst",
                    "kind": "const",
                    "lines": 500,
                    "file": "consts.go",
                    "summary": "constant table",
                },
                {
                    "name": "Service",
                    "kind": "type",
                    "lines": 30,
                    "file": "service.go",
                    "rel": "svc/service.go",
                    "api": ["Start", "Stop"],
                    "api_lines": {"Start": 8},
                    "public_methods": 2,
                    "summary": "Service runs work.",
                },
            ]
        }
        self.assertEqual(source_model.ranked_units(info)[0]["name"], "Service")
        self.assertEqual(source_model.substantive_units(info)[0]["name"], "Service")

    def test_test_units_are_classified_from_paths_of_any_language(self):
        cases = [
            ("widget_test.go", "pkg/widget_test.go"),
            ("test_widget.py", "tests/test_widget.py"),
            ("widget.spec.ts", "web/__tests__/widget.spec.ts"),
            ("helper.go", "tests/helper.go"),
            ("Widget.java", "src/main/Widget.java"),
            ("tutorial.py", "docs_src/tutorial.py"),
            ("tests.rs", "src/parser/tests.rs"),
            ("bench.rs", "benches/bench.rs"),
        ]
        results = [source_model.is_test_unit({"file": file, "rel": rel}) for file, rel in cases]
        self.assertEqual(results, [True, True, True, True, False, True, True, True])
        self.assertTrue(source_model.is_test_package("pkg/bolt_test"))
        self.assertFalse(source_model.is_test_package("pkg/bolt"))

    def test_a_test_prefix_in_a_production_path_is_not_a_test_module(self):
        self.assertFalse(source_model.is_test_unit({"file": "test_report.py", "rel": "test_report.py"}))
        self.assertFalse(
            source_model.is_test_unit(
                {"file": "test_redundancy.py", "rel": "audit/test_redundancy.py"}
            )
        )
        self.assertTrue(
            source_model.is_test_unit({"file": "test_widget.py", "rel": "tests/test_widget.py"})
        )

    def test_test_example_and_scaffold_packages_are_excluded_by_path_segment(self):
        cases = [
            ("tests.benchmarks", "tests/benchmarks", True),
            ("docs_src.tutorial", "docs_src/tutorial", True),
            ("scripts.playwright", "scripts/playwright", True),
            ("tests.gis_tests.gdal_tests", "tests/gis_tests/gdal_tests", True),
            ("com.google.gson.functional", "gson/src/test/java/com/google/gson/functional", True),
            (
                "com.google.gson.jpms_test.opened",
                "test-jpms/src/test/java/com/google/gson/jpms_test",
                True,
            ),
            ("com.example", "test-shrinker/src/main/java/com/example", True),
            ("com.google.gson", "gson/src/main/java/com/google/gson", False),
            ("fastapi.routing", "fastapi/routing", False),
            ("django.db.models", "django/db/models", False),
        ]
        for name, path, expected in cases:
            with self.subTest(name=name, path=path):
                self.assertEqual(source_model.is_test_package(name, path), expected)

    def test_source_model_excludes_auxiliary_packages_from_chapter_candidates(self):
        model = source_model.SourceModel(
            {
                "fastapi": {"path": "fastapi", "lines": 1000, "classes": []},
                "tests.benchmarks": {"path": "tests/benchmarks", "lines": 9000, "classes": []},
                "com.example": {
                    "path": "test-shrinker/src/main/java/com/example",
                    "lines": 9000,
                    "classes": [],
                },
            }
        )
        self.assertEqual([row["name"] for row in model.chapter_candidates()], ["fastapi"])
        self.assertTrue(model.packages["tests.benchmarks"]["test"])
        self.assertTrue(model.packages["com.example"]["test"])


class SourceModelTest(unittest.TestCase):
    def setUp(self):
        self.model = source_model.SourceModel(_inventory())

    def test_model_builds_package_and_unit_nodes_with_fact_counts(self):
        core = self.model.package_node("core")
        self.assertEqual(core["failures"], 1)
        self.assertEqual(core["invariants"], 1)
        self.assertEqual(core["fan_in"], 1)
        self.assertEqual(core["role"], "foundation")
        self.assertEqual(self.model.stats["failures"], 1)
        self.assertEqual(self.model.stats["invariants"], 1)
        self.assertEqual(self.model.stats["test_units"], 1)
        self.assertTrue(self.model.packages["core_test"]["test"])

    def test_call_edges_resolve_to_unit_ids_and_dependency_edges_are_internal(self):
        self.assertIn(("core@Engine", "core@Engine"), self.model.call_edges)
        internal = [edge for edge in self.model.dependency_edges if edge["internal"]]
        self.assertEqual(
            [(edge["source"], edge["target"]) for edge in internal],
            [("core/util", "core")],
        )

    def test_chapter_candidates_rank_importance_and_skip_test_packages(self):
        candidates = source_model.chapter_candidates(_inventory())
        names = [node["name"] for node in candidates]
        self.assertNotIn("core_test", names)
        self.assertEqual(names[0], "core")
        self.assertNotIn("section_hints", candidates[0])

    def test_evidence_for_unit_carries_symbol_coordinate_and_summary(self):
        engine = next(unit for unit in self.model.units.values() if unit["name"] == "Engine")
        evidence = source_model.evidence_for_unit(engine, package="core")
        self.assertEqual(evidence["symbol"], "Engine.Open")
        self.assertEqual(evidence["anchor"], "core/engine.go:12")
        self.assertEqual(evidence["kind"], "type")
        self.assertEqual(evidence["summary"], "Engine starts a session.")
        self.assertIn("core/engine.go:12", evidence["anchors"])

    def test_evidence_anchor_pairs_method_symbols_with_their_own_lines(self):
        engine = copy.deepcopy(
            next(unit for unit in self.model.units.values() if unit["name"] == "Engine")
        )
        engine["line"] = 7
        evidence = source_model.evidence_for_unit(engine, package="core")
        self.assertEqual(evidence["symbol"], "Engine.Open")
        self.assertEqual(evidence["anchor"], "core/engine.go:12")
        self.assertEqual(evidence["declaration_anchor"], "core/engine.go:7")
        self.assertIn("core/engine.go:12", evidence["anchors"])
        self.assertIn("core/engine.go:7", evidence["anchors"])
        self.assertEqual(evidence["api_anchors"]["Run"], "core/engine.go:30")

    def test_dependency_edges_resolve_full_module_paths_and_skip_test_packages(self):
        model = source_model.SourceModel(
            {
                "bolt": {
                    "path": ".",
                    "lines": 100,
                    "depends_on": {"testing": 3, "github.com/acme/bolt/cmd/tool": 2},
                    "classes": [],
                },
                "cmd/tool": {
                    "path": "cmd/tool",
                    "lines": 20,
                    "depends_on": {"github.com/acme/bolt": 4},
                    "classes": [],
                },
                "bolt_test": {
                    "path": ".",
                    "lines": 5,
                    "depends_on": {"github.com/acme/bolt": 1, "testing": 1},
                    "classes": [],
                },
            }
        )
        internal = [
            (edge["source"], edge["target"]) for edge in model.dependency_edges if edge["internal"]
        ]
        self.assertIn(("bolt", "cmd/tool"), internal)
        self.assertIn(("cmd/tool", "bolt"), internal)
        self.assertNotIn("bolt_test", [edge["source"] for edge in model.dependency_edges])
        self.assertEqual(model.packages["bolt"]["fan_in"], 1)

    def test_a_short_external_name_does_not_suffix_match_the_importing_package(self):
        packages = {
            "src.python": {"path": "src/python", "lines": 10, "classes": []},
            "acme/widget": {"path": "acme/widget", "lines": 10, "classes": []},
        }
        self.assertEqual(
            source_model.resolve_dependency("python", packages, exclude="src.python"),
            ("python", False),
        )
        self.assertEqual(
            source_model.resolve_dependency("widget", packages, exclude="acme/widget"),
            ("widget", False),
        )
        model = source_model.SourceModel(
            {
                "src.python": {
                    "path": "src/python",
                    "lines": 10,
                    "depends_on": {"python": 1},
                    "classes": [],
                }
            }
        )
        self.assertEqual([edge for edge in model.dependency_edges if edge["internal"]], [])
        self.assertEqual(
            [(edge["source"], edge["target"]) for edge in model.dependency_edges],
            [("src.python", "python")],
        )

    def test_activity_bonus_is_bounded_and_zero_when_missing(self):
        self.assertEqual(source_model.activity_score(None), 0.0)
        self.assertEqual(source_model.activity_score({}), 0.0)
        self.assertEqual(source_model.activity_score({"commits": 0}), 0.0)
        self.assertEqual(
            source_model.activity_score({"commits": 1, "last_change": "not-a-date"}),
            0.3,
        )
        reference = datetime.date(2026, 1, 1)
        active = source_model.activity_score(
            {"commits": 200, "last_change": "2026-01-01"}, latest=reference
        )
        stale = source_model.activity_score(
            {"commits": 200, "last_change": "2024-01-01"}, latest=reference
        )
        self.assertLess(stale, active)
        self.assertLess(active, 3.5)

    def test_activity_raises_package_and_unit_importance_and_is_exposed(self):
        plain = source_model.SourceModel(
            {
                "core": {
                    "lines": 120,
                    "files": 1,
                    "summary": "Core",
                    "classes": copy.deepcopy(_inventory()["core"]["classes"]),
                }
            }
        )
        active = source_model.SourceModel(
            {
                "core": {
                    "lines": 120,
                    "files": 1,
                    "summary": "Core",
                    "activity": {"commits": 12, "last_change": "2026-01-01"},
                    "classes": copy.deepcopy(_inventory()["core"]["classes"]),
                }
            }
        )
        self.assertEqual(active.package_node("core")["activity"]["commits"], 12)
        self.assertGreater(
            active.package_node("core")["importance"],
            plain.package_node("core")["importance"],
        )
        active_unit = next(unit for unit in active.units.values() if unit["name"] == "Engine")
        plain_unit = next(unit for unit in plain.units.values() if unit["name"] == "Engine")
        self.assertEqual(active_unit["activity"]["last_change"], "2026-01-01")
        self.assertGreater(active_unit["importance"], plain_unit["importance"])
        ranked = source_model.ranked_units(
            {
                "activity": {"commits": 12, "last_change": "2026-01-01"},
                "classes": copy.deepcopy(_inventory()["core"]["classes"]),
            }
        )
        self.assertEqual(ranked[0]["activity"]["commits"], 12)

    def test_newer_activity_outranks_an_otherwise_identical_package(self):
        def package(last_change: str) -> dict:
            return {
                "lines": 100,
                "files": 1,
                "summary": "Same shape",
                "activity": {"commits": 5, "last_change": last_change},
                "classes": [
                    {
                        "name": "Service",
                        "kind": "type",
                        "lines": 40,
                        "file": "service.go",
                        "rel": "svc/service.go",
                        "api": ["Run"],
                        "api_lines": {"Run": 8},
                        "public_methods": 1,
                        "summary": "Service runs work.",
                    }
                ],
            }

        model = source_model.SourceModel(
            {
                "fresh": package("2026-01-01"),
                "stale": package("2024-01-01"),
            }
        )
        self.assertGreater(
            model.package_node("fresh")["importance"],
            model.package_node("stale")["importance"],
        )
        self.assertEqual(
            model.package_node("fresh")["activity"],
            {"commits": 5, "last_change": "2026-01-01"},
        )


if __name__ == "__main__":
    unittest.main()
