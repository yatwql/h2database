#!/usr/bin/env python3
"""Chapter consistency: unit classification, global roles, and grounded walkthroughs."""

from __future__ import annotations

import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


def _unit(name: str, kind: str, lines: int = 40, rel: str = "") -> dict:
    return {
        "name": name,
        "kind": kind,
        "lines": lines,
        "public_methods": 1 if kind != "const" else 0,
        "summary": f"{name} 的职责",
        "rel": rel or f"src/{name.lower()}.java",
        "line": 5,
        "api": ["run"] if kind != "const" else [],
        "api_lines": {"run": 8} if kind != "const" else {},
    }


class ClassificationAndSectionsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.body = _fixture.load_module(self.root, "chapter_body")

    def _ctx(self, packages: dict, overview: dict | None = None) -> dict:
        ordered = sorted(packages.items(), key=lambda kv: -kv[1]["lines"])
        total = sum(info["lines"] for info in packages.values()) or 1
        ctx = self.body._chapter_context(1, packages, ordered, total)
        ctx["cross"] = ("2", "核心")
        ctx["chapter_title"] = "示例"
        ctx["chapter_file"] = "ch1-test.md"
        ctx["overview"] = overview
        return ctx

    def test_type_function_and_constant_units_get_separate_tables(self):
        packages = {
            "org.example": {
                "lines": 200,
                "files": 2,
                "summary": "示例包",
                "key_classes": [
                    _unit("Widget", "type", 60),
                    _unit("Open", "function", 20),
                    _unit("DefaultSize", "const", 4),
                ],
                "unit_surface": [],
                "api_surface": [],
            }
        }
        text = "\n".join(self.body._map_sections(1, packages, self._ctx(packages)))
        type_block = text.split("generated:types-1")[1].split("/generated")[0]
        func_block = text.split("generated:functions-1")[1].split("/generated")[0]
        const_block = text.split("generated:constants-1")[1].split("/generated")[0]
        self.assertIn("Widget", type_block)
        self.assertNotIn("Open", type_block)
        self.assertNotIn("DefaultSize", type_block)
        self.assertIn("| 函数 |", func_block)
        self.assertIn("Open", func_block)
        self.assertIn("| 常量/错误变量 |", const_block)
        self.assertIn("DefaultSize", const_block)

    def test_guide_uses_role_wording_without_placeholder_and_walkthrough_covers_head_unit(self):
        packages = {
            "org.example": {
                "lines": 200,
                "files": 2,
                "summary": "示例包",
                "role": "foundation",
                "key_classes": [
                    _unit("Engine", "type", 100),
                    _unit("Job", "type", 60),
                ],
                "unit_surface": [
                    {"unit": "Engine", "kind": "type", "rel": "src/engine.java", "line": 5},
                    {"unit": "Job", "kind": "type", "rel": "src/job.java", "line": 9},
                ],
                "api_surface": [
                    {
                        "unit": "Engine",
                        "api": "run",
                        "kind": "type",
                        "rel": "src/engine.java",
                        "line": 8,
                    }
                ],
                "internal_depends_on": {},
                "external_depends_on": {"os": 2},
                "paths": [],
                "failures": [],
                "invariants": [],
            }
        }
        ctx = self._ctx(packages)
        text = "\n".join(
            self.body._map_sections(1, packages, ctx)
            + self.body._api_sections(1, ctx)
            + self.body._deep_dive_sections(1, ctx, 2)
        )
        self.assertNotIn("职责一句话", text)
        self.assertNotIn("职责见 §", text)
        self.assertIn("Engine 的职责", text)
        start = text.index("源码精读")
        walkthrough = text[start:]
        self.assertIn("Engine", walkthrough)
        self.assertIn("src/engine.java:5", walkthrough)

    def test_old_template_misreading_claims_are_gone(self):
        packages = {
            "org.example": {
                "lines": 200,
                "files": 2,
                "summary": "示例包",
                "key_classes": [_unit("Engine", "type", 100)],
                "file_lines": {"src/engine.java": 100, "src/job.java": 100},
                "internal_depends_on": {},
                "external_depends_on": {"os": 2},
            }
        }
        text = "\n".join(self.body._tradeoff_sections(1, self._ctx(packages), 2))
        self.assertNotIn("其中多为类型族与样板", text)
        self.assertNotIn("前者偏实现，后者偏编排", text)
        self.assertIn("最大文件", text)


class GlobalRoleEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.design = _fixture.load_module(self.root, "design_sections")
        self.chapters = _fixture.load_module(self.root, "chapters")

    def test_chapter_evidence_uses_global_package_map_for_roles_and_reverse_deps(self):
        packages = {
            "cmd/bolt": {
                "lines": 100,
                "files": 1,
                "key_classes": [_unit("Main", "function", 20, "cmd/main.go")],
                "unit_surface": [],
                "paths": [],
            }
        }
        overview = {
            "packages": {
                "bolt": {
                    "path": ".",
                    "lines": 500,
                    "files": 3,
                    "depends_on": {"fmt": 2},
                    "key_classes": [_unit("DB", "type", 200, "db.go")],
                },
                "cmd/bolt": {
                    "path": "cmd/bolt",
                    "lines": 100,
                    "files": 1,
                    "depends_on": {"github.com/acme/x/bolt": 1, "fmt": 1},
                    "key_classes": [_unit("Main", "function", 20, "cmd/main.go")],
                },
            }
        }
        ctx = {
            "packages": packages,
            "pkgs_sorted": [("cmd/bolt", packages["cmd/bolt"])],
            "chapter_file": "",
            "overview": overview,
        }
        evidence = self.design.chapter_evidence_for(ctx, {})
        cmd = evidence["packages"][0]
        self.assertEqual(cmd["role"], "entry")
        self.assertEqual(cmd["role_label"], "入口层")
        self.assertEqual(cmd["fan_in"], 0)
        self.assertEqual(cmd["internal_dependencies"], 1)
        self.assertEqual(cmd["depends_on"], ["bolt"])
        internal = [row for row in evidence["dependencies"] if row["internal"]]
        external = [row for row in evidence["dependencies"] if not row["internal"]]
        self.assertEqual(
            [(row["source"], row["target"]) for row in internal], [("cmd/bolt", "bolt")]
        )
        self.assertEqual({row["target"] for row in external}, {"fmt"})

    def test_generated_chapter_has_consistent_roles_and_no_contradictory_zero_dep_claim(self):
        packages = {
            "cmd/bolt": {
                "lines": 100,
                "files": 1,
                "summary": "CLI",
                "role": "entry",
                "key_classes": [_unit("Main", "function", 20, "cmd/main.go")],
                "unit_surface": [],
                "api_surface": [],
                "internal_depends_on": {"bolt": 1},
                "external_depends_on": {"fmt": 1},
                "paths": [],
                "failures": [],
                "invariants": [],
            }
        }
        with mock.patch.dict(
            self.chapters.CHAPTER_SPEC, {"ch1-test.md": [(1, "示例")]}, clear=True
        ):
            text = self.chapters.render_chapter(
                {"file": "ch1-test.md", "source_lines": 100, "packages": packages}
            )
        self.assertIn("入口层", text)
        self.assertIn("| `cmd/bolt` | `bolt` |", text)
        self.assertNotIn("被依赖 0 处", text)


if __name__ == "__main__":
    unittest.main()
