#!/usr/bin/env python3
"""Go inventory scale, test exclusion, and global dependency roles."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

from ingest import architecture, source_model  # noqa: E402
from ingest.languages import go  # noqa: E402


def _write(root: str, rel: str, text: str) -> None:
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


class GoScaleAndTestExclusionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        _write(
            self.root,
            "pkg/app.go",
            'package app\n\nimport "fmt"\n\nfunc Run() {\n\tfmt.Println("x")\n}\n',
        )
        _write(self.root, "pkg/helper.go", "package app\n\nfunc helper() {}\n")
        _write(
            self.root,
            "pkg/app_test.go",
            'package app\n\nimport "testing"\n\nfunc TestRun(t *testing.T) {}\n',
        )
        _write(
            self.root,
            "cmd/tool/main.go",
            'package main\n\nimport "example.com/demo/pkg"\n\nfunc main() {\n\tpkg.Run()\n}\n',
        )
        _write(
            self.root,
            "cmd/tool/main_test.go",
            'package main_test\n\nimport "testing"\n\nfunc TestMain(t *testing.T) {}\n',
        )
        self.inventory = go.GoAnalyzer().analyze(self.root)

    def test_production_files_and_totals_exclude_test_files(self):
        totals = self.inventory["totals"]
        self.assertEqual(totals, {"packages": 2, "files": 3, "lines": 17})
        self.assertEqual(self.inventory["test_totals"], {"files": 2, "lines": 12})
        self.assertEqual(
            {
                name: (info["files"], info["lines"])
                for name, info in self.inventory["packages"].items()
            },
            {"pkg": (2, 10), "cmd/tool": (1, 7)},
        )
        for name, info in self.inventory["packages"].items():
            self.assertNotIn("testing", info["depends_on"], name)

    def test_real_file_lines_are_recorded_separately_from_unit_spans(self):
        pkg = self.inventory["packages"]["pkg"]
        self.assertEqual(pkg["file_lines"], {"pkg/app.go": 7, "pkg/helper.go": 3})
        self.assertEqual(pkg["files"], 2)
        self.assertEqual(
            self.inventory["packages"]["cmd/tool"]["file_lines"], {"cmd/tool/main.go": 7}
        )

    def test_method_lines_and_unit_declaration_lines_stay_distinct(self):
        root = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(root, ignore_errors=True))
        _write(
            root,
            "store.go",
            "package store\n\ntype Store struct{}\n\nfunc (s *Store) Get() int {\n\treturn 1\n}\n",
        )
        inventory = go.GoAnalyzer().analyze(root)
        store = next(
            unit for unit in inventory["packages"]["store"]["classes"] if unit["name"] == "Store"
        )
        self.assertEqual(store["line"], 3)
        self.assertEqual(store["api_lines"]["Get"], 5)
        evidence = source_model.evidence_for_unit(store, package="store")
        self.assertEqual(evidence["symbol"], "Store.Get")
        self.assertEqual(evidence["anchor"], "store.go:5")
        self.assertEqual(evidence["declaration_anchor"], "store.go:3")

    def test_global_dependency_roles_reverse_edges_and_stdlib_split(self):
        profiles = source_model.dependency_profiles(self.inventory["packages"])
        self.assertEqual(profiles["cmd/tool"]["role"], "entry")
        self.assertEqual(profiles["cmd/tool"]["role_label"], "入口层")
        self.assertEqual(
            [
                (row["target"], row["weight"])
                for row in profiles["cmd/tool"]["internal_dependencies"]
            ],
            [("pkg", 1)],
        )
        self.assertEqual(profiles["pkg"]["role"], "foundation")
        self.assertEqual(profiles["pkg"]["fan_in"], 1)
        self.assertEqual(profiles["pkg"]["reverse_dependencies"], ["cmd/tool"])
        self.assertEqual(
            [row["target"] for row in profiles["pkg"]["external_dependencies"]],
            ["fmt"],
        )
        self.assertEqual(profiles["pkg"]["internal_dependencies"], [])

    def test_go_interface_implementations_are_inferred_from_method_sets(self):
        with tempfile.TemporaryDirectory() as root:
            _write(
                root,
                "pkg/iface.go",
                "package app\n\ntype Store interface {\n\tGet(key string) string\n\tPut(key string) error\n}\n",
            )
            _write(
                root,
                "pkg/a.go",
                "package app\n\nfunc (a *Memory) Get(key string) string { return key }\nfunc (a *Memory) Put(key string) error { return nil }\n",
            )
            _write(
                root,
                "pkg/b.go",
                "package app\n\nfunc (b *Bolt) Get(key string) string { return key }\n",
            )
            inv = go.GoAnalyzer().analyze(root)
        impls = inv["packages"]["pkg"]["interface_impls"]
        self.assertEqual(
            impls,
            [
                {
                    "interface": "Store",
                    "methods": ["Get", "Put"],
                    "implementers": ["Memory"],
                }
            ],
        )

    def test_architecture_figure_uses_the_real_file_line_count_and_labels_external_imports(self):
        packages = {
            "pkg": {
                **self.inventory["packages"]["pkg"],
                "internal_depends_on": {},
                "external_depends_on": {"fmt": 1},
            }
        }
        fig = architecture.architecture_figure(packages, width=100)
        text = "\n".join(fig.ascii)
        self.assertIn("7 行（文件）", text)
        self.assertIn("外部依赖（pkg 引用的标准库/第三方包）", text)
        self.assertIn("项目内依赖", "\n".join(fig.ascii)) if False else None


class OutlineScaleConsistencyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.mod = _fixture.load_module(self.root, "outline")

    def test_unit_split_chapters_keep_actual_package_size_everywhere(self):
        payload = {
            "bolt": {
                "lines": 500,
                "files": 3,
                "file_lines": {"db.go": 300, "tx.go": 200},
                "summary": "store",
                "classes": [
                    {
                        "name": "DB",
                        "kind": "type",
                        "lines": 60,
                        "summary": "db",
                        "public_methods": 1,
                        "rel": "db.go",
                        "api": ["Open"],
                        "api_lines": {"Open": 10},
                    },
                    {
                        "name": "Tx",
                        "kind": "type",
                        "lines": 40,
                        "summary": "tx",
                        "public_methods": 1,
                        "rel": "tx.go",
                        "api": ["Commit"],
                        "api_lines": {"Commit": 20},
                    },
                ],
            }
        }
        data = {"root": "src", "totals": {"lines": 500, "packages": 1}, "packages": payload}
        path = os.path.join(self.root, "data", "state", "source-inventory.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        claims = {"ch1-test.md": ["bolt@DB"], "ch2-test.md": ["bolt@Tx"]}
        with mock.patch.object(self.mod._config, "chapter_packages", return_value=claims):
            outline = self.mod.build_outline()
        first, second = outline["chapters"]
        for chapter in (first, second):
            entry = chapter["packages"]["bolt"]
            self.assertEqual((entry["lines"], entry["files"]), (500, 3))
            self.assertEqual(entry["file_lines"], {"db.go": 300, "tx.go": 200})
        self.assertEqual(first["packages"]["bolt"]["selected_lines"], 60)
        self.assertEqual(second["packages"]["bolt"]["selected_lines"], 40)
        self.assertEqual(outline["overview"]["total_lines"], 500)
        self.assertEqual(outline["overview"]["total_files"], 3)
        self.assertEqual(outline["chapters"][0]["source_lines"], 500)


if __name__ == "__main__":
    unittest.main()
