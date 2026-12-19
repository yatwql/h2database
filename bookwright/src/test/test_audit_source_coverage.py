#!/usr/bin/env python3
"""Source coverage matrix: packages, substantive units and APIs against mappings and prose."""

from __future__ import annotations

import json
import tempfile
import time
import unittest

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

CHAPTER_FULL_1 = """# 第1章 测试章节

## 1.1 小节

包 `org.example` 的核心类型 `Widget`：`Widget.render()` 见 `Widget.java:12`，
`Widget.reset()` 见 `Widget.java:25`。
"""

CHAPTER_FULL_2 = """# 第2章 测试章节

## 2.1 小节

包 `org.example.core` 的 `Engine.run()` 见 `Engine.java:5`。
"""


def _unit(
    name: str, kind: str, file_name: str, *, api: list[str] | None = None, lines: int = 20
) -> dict:
    api = api or []
    return {
        "name": name,
        "kind": kind,
        "public": True,
        "lines": lines,
        "file": file_name,
        "rel": f"org/example/{file_name}",
        "api": api,
        "api_lines": {name_: index + 1 for index, name_ in enumerate(api)},
        "summary": f"{name} summary.",
    }


def _inventory(extra_packages: dict | None = None, extra_units: list[dict] | None = None) -> dict:
    packages = {
        "org.example": {
            "lines": 100,
            "files": 1,
            "classes": [
                _unit("Widget", "type", "Widget.java", api=["render", "reset"], lines=40),
                {
                    "name": "Defaults",
                    "kind": "const",
                    "public": True,
                    "lines": 5,
                    "file": "Defaults.java",
                    "rel": "org/example/Defaults.java",
                    "api": [],
                    "api_lines": {},
                },
                {
                    "name": "TestWidget",
                    "kind": "function",
                    "public": True,
                    "lines": 10,
                    "file": "Widget_test.java",
                    "rel": "org/example/Widget_test.java",
                    "api": ["TestWidget"],
                    "api_lines": {"TestWidget": 1},
                },
                *(extra_units or []),
            ],
        },
        "org.example.core": {
            "lines": 50,
            "files": 1,
            "classes": [_unit("Engine", "type", "Engine.java", api=["run"])],
        },
        "org.example.tests": {
            "lines": 99,
            "files": 1,
            "classes": [_unit("TestPackage", "type", "HelperTest.java")],
        },
    }
    if extra_packages:
        packages.update(extra_packages)
    return {"packages": packages}


def _empty_book_toml() -> str:
    return _fixture.BOOK_TOML.replace('["org.example"]', "[]").replace('["org.example.core"]', "[]")


class SourceCoverageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = ""
        self.addCleanup(self._restore_env)

    def _restore_env(self):
        _fixture.drop_stale_book_env()

    def build(self, *, inventory: dict | None, extra: dict | None = None) -> None:
        files = {
            "data/manuscript/ch1-test.md": CHAPTER_FULL_1,
            "data/manuscript/ch2-test.md": CHAPTER_FULL_2,
        }
        if inventory is not None:
            files["data/state/source-inventory.json"] = json.dumps(
                inventory, ensure_ascii=False, indent=2
            )
        files.update(extra or {})
        self.root = _fixture.build_book(self.tmp.name, extra=files)

    def run_json(self, *args: str) -> tuple[int, dict]:
        code, out = _fixture.run_inproc(self.root, "audit/source_coverage.py", "--json", *args)
        return code, json.loads(out)

    def test_full_coverage_passes_and_filters_tests_and_constants(self):
        self.build(inventory=_inventory())
        code, payload = self.run_json()
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["mapping_source"], "book.toml")
        self.assertTrue(payload["summary"]["ok"])
        self.assertEqual(payload["counts"]["packages"]["total"], 2)
        self.assertEqual(payload["counts"]["packages"]["missing"], 0)
        self.assertEqual(payload["counts"]["units"]["total"], 2)
        self.assertEqual(payload["counts"]["apis"]["total"], 3)
        self.assertEqual(payload["missing"], {"packages": [], "units": [], "apis": []})
        names = {f"{row['package']}@{row['unit']}" for row in payload["units"]}
        self.assertEqual(names, {"org.example@Widget", "org.example.core@Engine"})
        packages = {row["package"] for row in payload["packages"]}
        self.assertEqual(packages, {"org.example", "org.example.core"})
        self.assertTrue(all(row["mapped"] and row["evidence"] for row in payload["packages"]))

    def test_missing_package_unit_and_api_are_reported_with_reasons(self):
        inventory = _inventory(
            extra_packages={"org.example.extra": {"lines": 10, "files": 1, "classes": []}},
            extra_units=[_unit("Gadget", "type", "Gadget.java")],
        )
        extra = {
            "data/manuscript/ch1-test.md": CHAPTER_FULL_1.replace(
                "，\n`Widget.reset()` 见 `Widget.java:25`", ""
            )
        }
        self.build(inventory=inventory, extra=extra)
        code, payload = self.run_json()
        self.assertEqual(code, 1)
        self.assertFalse(payload["summary"]["ok"])
        self.assertIn("org.example.extra", payload["missing"]["packages"])
        self.assertIn("org.example@Gadget", payload["missing"]["units"])
        self.assertIn("org.example@Widget.reset", payload["missing"]["apis"])
        self.assertEqual(payload["summary"]["missing_packages"], 1)
        self.assertEqual(payload["summary"]["missing_units"], 1)
        self.assertEqual(payload["summary"]["missing_apis"], 1)
        report_code, _ = _fixture.run_inproc(self.root, "audit/source_coverage.py", "--report-only")
        self.assertEqual(report_code, 0)
        code, out = _fixture.run_inproc(self.root, "audit/source_coverage.py")
        self.assertEqual(code, 1)
        self.assertIn("org.example.extra", out)
        self.assertIn("org.example@Gadget", out)
        self.assertIn("org.example@Widget.reset", out)

    def test_auxiliary_package_paths_are_excluded_from_the_matrix(self):
        inventory = _inventory(
            extra_packages={
                "tests.benchmarks": {
                    "path": "tests/benchmarks",
                    "lines": 99,
                    "files": 1,
                    "classes": [_unit("Bench", "type", "bench.py", api=["run"])],
                },
                "docs_src.tutorial": {
                    "path": "docs_src/tutorial",
                    "lines": 50,
                    "files": 1,
                    "classes": [_unit("Tutorial", "type", "guide.py", api=["main"])],
                },
                "com.example": {
                    "path": "test-shrinker/src/main/java/com/example",
                    "lines": 50,
                    "files": 1,
                    "classes": [_unit("Sample", "type", "Sample.java", api=["run"])],
                },
            }
        )
        self.build(inventory=inventory)
        code, payload = self.run_json()
        self.assertEqual(code, 0, payload)
        packages = {row["package"] for row in payload["packages"]}
        self.assertEqual(packages, {"org.example", "org.example.core"})
        self.assertEqual(payload["counts"]["packages"]["total"], 2)

    def test_python_function_self_api_is_counted_and_checked(self):
        function = {
            "name": "build",
            "kind": "function",
            "public": True,
            "lines": 4,
            "file": "build.py",
            "rel": "org/example/build.py",
            "api": ["build"],
            "api_lines": {"build": 3},
            "summary": "Build a widget.",
        }
        inventory = _inventory(extra_units=[function])
        extra = {
            "data/manuscript/ch1-test.md": CHAPTER_FULL_1
            + "\n入口 `build` 位于 `org/example/build.py:3`。\n"
        }
        self.build(inventory=inventory, extra=extra)
        code, payload = self.run_json()
        self.assertEqual(code, 0, payload)
        apis = {(row["package"], row["unit"], row["api"]) for row in payload["apis"]}
        self.assertIn(("org.example", "build", "build"), apis)
        self.assertEqual(payload["counts"]["apis"]["total"], 4)

    def test_token_and_coordinate_indexes_are_cached(self):
        self.build(inventory=_inventory())
        module = _fixture.load_module(self.root, "source_coverage")
        tokens = module.TokenIndex("Widget.render Engine.run org.example.core")
        self.assertTrue(tokens.has_token("Widget"))
        self.assertTrue(tokens.has_token("Widget"))
        self.assertEqual(len(tokens.cache), 1)
        self.assertFalse(tokens.has_token("Widgets"))
        evidence = module.EvidenceIndex([("ch1.md", CHAPTER_FULL_1)])
        unit = {"name": "Widget", "file": "Widget.java", "rel": "org/example/Widget.java"}
        first = evidence._coord_files(unit)
        second = evidence._coord_files(unit)
        self.assertEqual(first, second)
        self.assertTrue(first)

    def test_large_inventory_matrix_stays_within_bounded_time(self):
        packages = {}
        manuscript = ["# 第1章 大规模\n"]
        selectors = []
        for index in range(200):
            package = f"org.example.p{index:03d}"
            unit = f"Service{index:03d}"
            packages[package] = {
                "path": f"src/p{index:03d}",
                "lines": 100,
                "files": 1,
                "classes": [_unit(unit, "type", f"Service{index:03d}.java", api=["run"])],
            }
            selectors.append(package)
            manuscript.append(
                f"包 `{package}` 的 `{unit}`（`Service{index:03d}.java:1`）提供 `run`。\n"
            )
        outline = {
            "chapters": [{"file": "ch1-test.md", "packages": {name: {} for name in selectors}}]
        }
        extra = {
            "data/book/book.toml": _empty_book_toml(),
            "data/state/outline.json": json.dumps(outline, ensure_ascii=False),
            "data/manuscript/ch1-test.md": "".join(manuscript),
        }
        self.build(
            inventory={"packages": packages},
            extra=extra,
        )
        started = time.perf_counter()
        code, payload = self.run_json()
        elapsed = time.perf_counter() - started
        self.assertEqual(code, 0, payload.get("missing"))
        self.assertEqual(payload["counts"]["packages"]["total"], 200)
        self.assertLess(elapsed, 10.0)

    def test_coordinate_occurrence_counts_as_unit_evidence(self):
        inventory = _inventory(
            extra_units=[
                {
                    "name": "Gadget",
                    "kind": "type",
                    "public": True,
                    "lines": 10,
                    "file": "gadgets.java",
                    "rel": "org/example/gadgets.java",
                    "api": [],
                    "api_lines": {},
                }
            ]
        )
        extra = {
            "data/manuscript/ch1-test.md": (
                "# 第1章 测试章节\n\n## 1.1 小节\n\n"
                "包 `org.example` 的类型见 `gadgets.java:7`。`Widget` 见 `Widget.java:12`，"
                "`Widget.render()` 与 `Widget.reset()`。\n"
            )
        }
        self.build(inventory=inventory, extra=extra)
        code, payload = self.run_json()
        self.assertEqual(code, 0, payload)
        row = next(item for item in payload["units"] if item["unit"] == "Gadget")
        self.assertIn("coordinate", row["evidence_forms"])
        self.assertTrue(row["evidence"])

    def test_outline_supplies_the_chapter_mapping_when_book_toml_declares_none(self):
        outline = {
            "chapters": [
                {
                    "file": "ch1-test.md",
                    "packages": {
                        "org.example": {
                            "lines": 100,
                            "files": 1,
                            "key_classes": [{"name": "Widget"}],
                        }
                    },
                },
                {
                    "file": "ch2-test.md",
                    "packages": {
                        "org.example.core": {
                            "lines": 50,
                            "files": 1,
                            "key_classes": [{"name": "Engine"}],
                        }
                    },
                },
            ]
        }
        extra = {
            "data/book/book.toml": _empty_book_toml(),
            "data/state/outline.json": json.dumps(outline, ensure_ascii=False),
        }
        self.build(inventory=_inventory(), extra=extra)
        code, payload = self.run_json()
        self.assertEqual(code, 0, payload)
        self.assertEqual(payload["mapping_source"], "outline")
        self.assertEqual(payload["counts"]["packages"]["mapped"], 2)

    def test_no_inventory_is_reported_gracefully(self):
        self.build(inventory=None)
        code, payload = self.run_json()
        self.assertEqual(code, 0)
        self.assertEqual(payload["status"], "no-inventory")
        self.assertTrue(payload["summary"]["ok"])
        self.assertEqual(payload["counts"]["packages"]["total"], 0)
        self.assertEqual(payload["missing"], {"packages": [], "units": [], "apis": []})
        text_code, out = _fixture.run_inproc(self.root, "audit/source_coverage.py")
        self.assertEqual(text_code, 0)
        self.assertIn("没有 source inventory", out)
        self.assertIn("跳过", out)

    def test_invalid_inventory_json_is_a_clean_input_error(self):
        self.build(inventory=None, extra={"data/state/source-inventory.json": "{not json"})
        code, out = _fixture.run_inproc(self.root, "audit/source_coverage.py", "--json")
        self.assertEqual(code, 2)
        self.assertIn("invalid inventory", out)


if __name__ == "__main__":
    unittest.main()
