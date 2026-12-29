#!/usr/bin/env python3
"""Narrative/diagram plan contract: reusable facts become nodes, edges and anchors."""

from __future__ import annotations

import importlib
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

narrative_plan = importlib.import_module("ingest.narrative_plan")
narrative_figures = importlib.import_module("ingest.narrative_figures")
figurequality = importlib.import_module("lib.figurequality")
prereq = importlib.import_module("lib._prereq")


def _packages() -> dict:
    return {
        "core": {
            "path": "core",
            "role": "core",
            "role_label": "核心层",
            "lines": 120,
            "files": 2,
            "key_classes": [
                {
                    "name": "Engine",
                    "kind": "type",
                    "line": 10,
                    "rel": "engine.go",
                    "lines": 90,
                    "public_methods": 3,
                    "importance": 3,
                },
                {
                    "name": "State",
                    "kind": "type",
                    "line": 30,
                    "rel": "state.go",
                    "lines": 30,
                    "public_methods": 1,
                    "importance": 1,
                },
            ],
            "paths": [
                {
                    "entry": "Commit",
                    "entry_anchor": "engine.go:40",
                    "entry_rel": "engine.go",
                    "sink": "Engine.flush",
                    "sink_anchor": "engine.go:80",
                    "hops": 2,
                    "steps": [{"call": "Engine.prepare", "anchor": "engine.go:55"}],
                }
            ],
            "invariants": [
                {
                    "kind": "comment",
                    "text": "pending must drain before flush",
                    "rel": "engine.go",
                    "line": 50,
                }
            ],
            "failures": [
                {
                    "type": "panic",
                    "reason": "flush before prepare",
                    "rel": "engine.go",
                    "line": 60,
                }
            ],
        },
        "store": {
            "path": "store",
            "role": "storage",
            "role_label": "存储层",
            "lines": 80,
            "files": 1,
            "depends_on": {"core": 2},
            "key_classes": [
                {
                    "name": "Store",
                    "kind": "type",
                    "line": 12,
                    "rel": "store.go",
                    "lines": 80,
                    "public_methods": 2,
                    "importance": 2,
                }
            ],
            "paths": [],
            "invariants": [],
            "failures": [],
        },
    }


class NarrativePlanTest(unittest.TestCase):
    def test_plan_has_short_titles_three_diagrams_and_source_anchors(self):
        plan = narrative_plan.build_narrative_plan(
            _packages(), title="引擎机制", blurb="引擎与存储的协作"
        )
        self.assertEqual(plan["title"], "引擎机制")
        self.assertEqual(plan["diagram_kinds"], ["layers", "structure", "flow"])
        for diagram in plan["diagrams"]:
            self.assertTrue(diagram["title"])
            self.assertFalse(str(diagram["title"]).startswith("展示"))
            self.assertTrue(diagram["nodes"])
            self.assertTrue(diagram["caption"])
            self.assertTrue(diagram["legend"])
            for node in diagram["nodes"]:
                self.assertTrue(node["id"] and node["label"] and node["anchor"])
            for edge in diagram["edges"]:
                self.assertTrue(edge["from"] and edge["to"] and edge["anchor"])
        self.assertTrue(plan["mechanisms"])
        self.assertEqual(plan["mechanisms"][0]["name"], "Commit")
        self.assertIn("Engine.flush", plan["mechanisms"][0]["state_effects"])
        self.assertIn("state_changes", plan["mechanisms"][0])

    def test_structure_edges_come_from_real_call_site_rows_only(self):
        packages = _packages()
        packages["core"]["paths"] = [
            {
                "entry": "Commit",
                "entry_rel": "engine.go",
                "entry_anchor": "engine.go:40",
                "sink": "State.flush",
                "sink_rel": "state.go",
                "sink_anchor": "state.go:60",
                "hops": 2,
                "steps": [
                    {"call": "Engine.prepare", "rel": "engine.go", "line": 45},
                    {"call": "State.flush", "rel": "engine.go", "line": 50},
                ],
            }
        ]
        plan = narrative_plan.build_narrative_plan(packages)
        structure = next(row for row in plan["diagrams"] if row["kind"] == "structure")
        edges = [row for row in structure["edges"] if row["kind"] == "calls"]
        self.assertTrue(edges)
        self.assertTrue(all(edge["anchor"].endswith((":45", ":50")) for edge in edges))
        self.assertFalse(
            any(edge["kind"] in ("declares", "implements") for edge in structure["edges"])
        )
        self.assertFalse(any(node["kind"] == "method" for node in structure["nodes"]))

    def test_single_package_layers_diagram_keeps_only_package_nodes(self):
        packages = _packages()
        packages["core"]["paths"] = [
            {
                "entry": "Commit",
                "entry_rel": "engine.go",
                "entry_anchor": "engine.go:40",
                "sink": "State.flush",
                "sink_rel": "state.go",
                "sink_anchor": "state.go:60",
                "hops": 1,
                "steps": [],
            }
        ]
        plan = narrative_plan.build_narrative_plan({"core": packages["core"]})
        layers = next(row for row in plan["diagrams"] if row["kind"] == "layers")
        self.assertEqual([node["id"] for node in layers["nodes"]], ["pkg:core"])
        self.assertEqual(layers["edges"], [])
        self.assertTrue(all(node["kind"] == "package" for node in layers["nodes"]))

    def test_single_package_single_file_layers_keep_dependency_context(self):
        packages = _packages()
        info = packages["core"]
        info["files"] = 1
        info["key_classes"] = [info["key_classes"][0]]
        info["reverse_dependencies"] = ["cli/tool"]
        info["depends_on"] = {"os": 3, "fmt": 1}
        plan = narrative_plan.build_narrative_plan({"core": info})
        self.assertEqual(plan["diagram_kinds"], ["layers", "structure", "flow"])
        fig = narrative_figures.architecture_figure({"core": info}, width=90)
        self.assertTrue(fig.has_data)
        self.assertIn("外部依赖", "\n".join(fig.ascii))

    def test_single_package_layers_add_inbound_nodes_and_internal_groups(self):
        packages = _packages()
        info = packages["core"]
        info["reverse_dependencies"] = ["cli/tool"]
        plan = narrative_plan.build_narrative_plan({"core": info})
        layers = next(row for row in plan["diagrams"] if row["kind"] == "layers")
        self.assertIn("pkg:cli/tool", [node["id"] for node in layers["nodes"]])
        self.assertEqual(
            [(edge["from"], edge["to"], edge["kind"]) for edge in layers["edges"]],
            [("pkg:cli/tool", "pkg:core", "inbound")],
        )
        self.assertTrue(layers["internal_groups"])
        fig = narrative_figures.architecture_figure({"core": info}, width=90)
        text = "\n".join(fig.ascii)
        self.assertIn("cli/tool ──入向──▶ core", text)
        # Per-type cards live in the structure figure; the layer figure no longer repeats them.
        self.assertNotIn("内部单元分组", text)
        self.assertNotIn("未记录到项目内跨包调用", text)
        self.assertEqual(fig.stats["pkgs"], 1)
        self.assertTrue(fig.has_data)
        violations = figurequality.diagram_block_violations(
            "ch1-test.md", text, "如图 1-1 所示，本章 1 个源码包按职责分层。", [], {}
        )
        self.assertEqual(violations, [])

    def test_single_package_layers_render_out_of_chapter_dependencies(self):
        packages = _packages()
        info = packages["core"]
        info["internal_depends_on"] = {"bolt": 2}
        plan = narrative_plan.build_narrative_plan({"core": info})
        layers = next(row for row in plan["diagrams"] if row["kind"] == "layers")
        nodes = {node["id"]: node for node in layers["nodes"]}
        self.assertEqual(nodes["pkg:bolt"]["label"], "bolt（章外）")
        self.assertEqual(
            [(edge["from"], edge["to"], edge["kind"], edge["label"]) for edge in layers["edges"]],
            [("pkg:core", "pkg:bolt", "dependency", "2")],
        )
        fig = narrative_figures.architecture_figure({"core": info}, width=90)
        text = "\n".join(fig.ascii)
        self.assertIn("core ──2──▶ bolt（章外）", text)
        self.assertEqual(fig.stats["pkgs"], 1)
        self.assertTrue(fig.has_data)
        violations = figurequality.diagram_block_violations(
            "ch6-test.md", text, "如图 6-1 所示，本章 1 个源码包按职责分层。", [], {}
        )
        self.assertEqual(violations, [])

    def test_flow_keeps_conditional_branch_out_of_main_path(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [
                [
                    {"call": "Commit", "anchor": "tx.go:144"},
                    {"call": "tx.write", "anchor": "tx.go:210"},
                    {"call": "tx.rollback", "anchor": "tx.go:249"},
                ]
            ],
            "entry_body": (
                "func (tx *Tx) Commit() {\n  tx.write()\n  if tx.failed { tx.rollback() }\n}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        self.assertIsNotNone(diagram)
        assert diagram is not None
        main_labels = [node["label"] for node in diagram["nodes"] if node["kind"] == "main"]
        conditional_labels = [
            node["label"] for node in diagram["nodes"] if node["kind"] == "conditional"
        ]
        self.assertEqual(main_labels, ["tx.write"])
        self.assertEqual(conditional_labels, ["tx.rollback"])
        branch_edges = [edge for edge in diagram["edges"] if edge["kind"] == "conditional"]
        self.assertTrue(branch_edges)
        self.assertEqual(branch_edges[0]["to"], "call:conditional:1:tx.rollback")

    def test_dotted_package_structure_edges_keep_their_real_endpoints(self) -> None:
        info = {
            "path": "src/org/example/core",
            "lines": 80,
            "files": 2,
            "key_classes": [
                {
                    "name": "Engine",
                    "kind": "type",
                    "line": 10,
                    "rel": "Engine.java",
                    "lines": 50,
                    "public_methods": 1,
                    "api": ["run"],
                    "api_lines": {"run": 12},
                    "importance": 2,
                },
                {
                    "name": "State",
                    "kind": "type",
                    "line": 20,
                    "rel": "State.java",
                    "lines": 30,
                    "public_methods": 1,
                    "api": ["flush"],
                    "api_lines": {"flush": 22},
                    "importance": 1,
                },
            ],
            "paths": [
                {
                    "entry": "Engine.run",
                    "entry_rel": "Engine.java",
                    "entry_line": 12,
                    "sink": "State.flush",
                    "sink_rel": "State.java",
                    "sink_line": 22,
                    "hops": 1,
                    "steps": [{"call": "State.flush", "rel": "Engine.java", "line": 14}],
                }
            ],
        }
        plan = narrative_plan.build_narrative_plan({"org.example.core": info})
        structure = next(row for row in plan["diagrams"] if row["kind"] == "structure")
        edges = [row for row in structure["edges"] if row["kind"] == "calls"]
        self.assertTrue(edges)
        self.assertEqual(
            (edges[0]["from"], edges[0]["to"]),
            ("type:org.example.core:Engine", "type:org.example.core:State"),
        )

    def test_flow_without_body_analysis_does_not_invent_main_sequence(self) -> None:
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [
                [
                    {"call": "Commit", "anchor": "tx.go:144"},
                    {"call": "tx.write", "anchor": "tx.go:210"},
                    {"call": "tx.rollback", "anchor": "tx.go:249"},
                ]
            ],
            "entry_body": "",
        }
        diagram = narrative_plan._flow_diagram(item)
        self.assertIsNotNone(diagram)
        assert diagram is not None
        self.assertFalse([n for n in diagram["nodes"] if n["kind"] == "main"])
        self.assertFalse([e for e in diagram["edges"] if e["kind"] == "main"])
        self.assertNotIn("tx.go:249", [n.get("anchor") for n in diagram["nodes"]])

    def test_bare_call_body_does_not_become_main_steps(self) -> None:
        item = {
            "entry": "render",
            "entry_anchor": "render.c:10",
            "path_count": 1,
            "chains": [],
            "entry_body": "int render(int x) {\n  helper(x);\n}\n",
        }
        diagram = narrative_plan._flow_diagram(item)
        self.assertIsNotNone(diagram)
        assert diagram is not None
        self.assertFalse([node for node in diagram["nodes"] if node["kind"] == "main"])

    def test_structure_edges_require_call_site_line_in_anchor(self) -> None:
        info = {
            "lines": 100,
            "files": 2,
            "key_classes": [
                {
                    "name": "Alpha",
                    "kind": "type",
                    "line": 1,
                    "rel": "alpha.go",
                    "lines": 50,
                    "api": ["Do"],
                    "api_lines": {"Do": 5},
                    "importance": 2,
                },
                {
                    "name": "Beta",
                    "kind": "type",
                    "line": 1,
                    "rel": "beta.go",
                    "lines": 50,
                    "api": ["Close"],
                    "api_lines": {"Close": 10},
                    "importance": 1,
                },
            ],
            "paths": [
                {
                    "entry": "Alpha.Do",
                    "entry_rel": "alpha.go",
                    "entry_line": 5,
                    "sink": "Beta.Close",
                    "sink_rel": "beta.go",
                    "sink_line": 10,
                    "hops": 1,
                    "steps": [{"call": "Beta.Close", "rel": "alpha.go", "line": 0}],
                }
            ],
        }
        plan = narrative_plan.build_narrative_plan({"demo": info})
        structure = next(row for row in plan["diagrams"] if row["kind"] == "structure")
        edges = [row for row in structure["edges"] if row["kind"] == "calls"]
        self.assertEqual(edges, [])

    def test_owner_resolution_uses_file_evidence_not_first_same_named_method(self) -> None:
        info = {
            "lines": 100,
            "files": 2,
            "key_classes": [
                {
                    "name": "Alpha",
                    "kind": "type",
                    "line": 1,
                    "rel": "alpha.go",
                    "lines": 50,
                    "api": ["Do", "Close"],
                    "api_lines": {"Do": 5, "Close": 6},
                    "importance": 2,
                },
                {
                    "name": "Beta",
                    "kind": "type",
                    "line": 1,
                    "rel": "beta.go",
                    "lines": 50,
                    "api": ["Close"],
                    "api_lines": {"Close": 10},
                    "importance": 1,
                },
            ],
            "paths": [
                {
                    "entry": "Close",
                    "entry_rel": "beta.go",
                    "entry_line": 10,
                    "sink": "Alpha.Do",
                    "sink_rel": "alpha.go",
                    "sink_line": 5,
                    "hops": 1,
                    "steps": [{"call": "Alpha.Do", "rel": "alpha.go", "line": 12}],
                }
            ],
        }
        plan = narrative_plan.build_narrative_plan({"demo": info})
        structure = next(row for row in plan["diagrams"] if row["kind"] == "structure")
        edges = [row for row in structure["edges"] if row["kind"] == "calls"]
        self.assertTrue(edges)
        self.assertEqual((edges[0]["from"], edges[0]["to"]), ("type:demo:Beta", "type:demo:Alpha"))

    def test_package_path_rows_are_not_replayed_under_other_packages(self) -> None:
        def units(rel: str) -> list[dict]:
            return [
                {
                    "name": "Alpha",
                    "kind": "type",
                    "line": 4,
                    "rel": rel,
                    "lines": 20,
                    "public_methods": 1,
                    "api": ["run"],
                    "api_lines": {"run": 5},
                    "importance": 2.0,
                },
                {
                    "name": "Next",
                    "kind": "type",
                    "line": 8,
                    "rel": rel,
                    "lines": 12,
                    "public_methods": 1,
                    "api": ["sink"],
                    "api_lines": {"sink": 10},
                    "importance": 1.0,
                },
            ]

        packages = {
            "alpha": {
                "path": "alpha",
                "files": 1,
                "lines": 40,
                "depends_on": {"beta": 2},
                "key_classes": units("alpha/alpha.go"),
                "paths": [
                    {
                        "entry": "Alpha.run",
                        "entry_rel": "alpha/alpha.go",
                        "entry_line": 5,
                        "sink": "Next.sink",
                        "sink_rel": "beta/beta.go",
                        "sink_line": 10,
                        "hops": 1,
                        "steps": [{"call": "Next.sink", "rel": "alpha/alpha.go", "line": 7}],
                    }
                ],
            },
            "beta": {"path": "beta", "files": 1, "lines": 30, "key_classes": [], "paths": []},
            "gamma": {
                "path": "gamma",
                "files": 1,
                "lines": 30,
                "depends_on": {"beta": 1},
                "key_classes": units("gamma/gamma.go"),
                "paths": [],
            },
        }
        plan = narrative_plan.build_narrative_plan(packages)
        layers = next(row for row in plan["diagrams"] if row["kind"] == "layers")
        layer_edges = {(edge["from"], edge["to"]): edge for edge in layers["edges"]}
        self.assertEqual(layer_edges[("pkg:alpha", "pkg:beta")]["anchor"], "alpha/alpha.go:7")
        self.assertIn(("pkg:gamma", "pkg:beta"), layer_edges)
        self.assertEqual(layer_edges[("pkg:gamma", "pkg:beta")]["anchor"], "gamma")
        structure = next(row for row in plan["diagrams"] if row["kind"] == "structure")
        structure_edges = {(edge["from"], edge["to"]): edge for edge in structure["edges"]}
        self.assertEqual(
            structure_edges[("type:alpha:Alpha", "type:alpha:Next")]["anchor"],
            "alpha/alpha.go:7",
        )
        self.assertFalse(any(edge["from"].startswith("type:gamma:") for edge in structure["edges"]))


class NarrativeFiguresTest(unittest.TestCase):
    def test_three_plan_diagrams_render_with_captions_anchors_and_legends(self):
        packages = _packages()
        layers = narrative_figures.architecture_figure(packages, width=90)
        structure = narrative_figures.data_model_figure(packages, width=90)
        flow = narrative_figures.call_flow_figure(packages, width=90)
        layer_text = "\n".join(layers.ascii)
        structure_text = "\n".join(structure.ascii)
        flow_text = "\n".join(flow.ascii)
        self.assertEqual(layers.caption, "标注模块分层与依赖方向")
        self.assertEqual(structure.caption, "梳理核心类型与协作关系")
        self.assertIn("Commit 主路径与条件分支", flow.caption)
        self.assertIn("core", layer_text)
        self.assertIn("读图", layer_text)
        self.assertIn("Engine", structure_text)
        self.assertIn("engine.go:10", structure_text)
        self.assertIn("Commit", flow_text)
        self.assertIn("engine.go:40", flow_text)
        self.assertIn("入口：Commit", flow_text)

    def test_structure_references_classify_by_declared_field_types_not_call_labels(self):
        diagram = {
            "title": "核心类型与协作关系",
            "caption": "梳理核心类型与协作关系",
            "nodes": [
                {
                    "id": "type:demo:Tx",
                    "label": "Tx",
                    "kind": "type",
                    "group": "demo",
                    "detail": "100 行 · 1 个公开入口",
                    "anchor": "tx.go:10",
                },
                {
                    "id": "type:demo:DB",
                    "label": "DB",
                    "kind": "type",
                    "group": "demo",
                    "detail": "字段 `db` 的类型引用",
                    "anchor": "tx.go:12",
                    "reference": True,
                },
                {
                    "id": "type:demo:freelist",
                    "label": "freelist",
                    "kind": "type",
                    "group": "demo",
                    "detail": "方法调用协作者",
                    "anchor": "tx.go:386",
                    "reference": True,
                },
                {
                    "id": "type:demo:helper",
                    "label": "helper",
                    "kind": "type",
                    "group": "demo",
                    "detail": "方法调用协作者",
                    "anchor": "tx.go:50",
                    "reference": True,
                },
            ],
            "edges": [
                {
                    "from": "type:demo:Tx",
                    "to": "type:demo:DB",
                    "kind": "field",
                    "label": "字段 db",
                    "anchor": "tx.go:12",
                },
                {
                    "from": "type:demo:Tx",
                    "to": "type:demo:freelist",
                    "kind": "calls",
                    "label": "方法调用",
                    "anchor": "tx.go:386",
                },
                {
                    "from": "type:demo:Tx",
                    "to": "type:demo:helper",
                    "kind": "calls",
                    "label": "方法调用",
                    "anchor": "tx.go:50",
                },
            ],
            "legend": ["分组为所属包"],
            "evidence": ["tx.go:386"],
        }
        packages = {
            "demo": {
                "key_classes": [
                    {"name": "Tx", "fields": [{"name": "db", "type": "*DB", "line": 12}]}
                ]
            }
        }
        inventory = {
            "packages": {
                "demo": {
                    "classes": [
                        {"name": "Tx", "fields": [{"name": "db", "type": "*DB", "line": 12}]},
                        {
                            "name": "DB",
                            "fields": [{"name": "freelist", "type": "*freelist", "line": 20}],
                        },
                        {"name": "freelist", "fields": []},
                        {"name": "helper", "fields": []},
                    ]
                }
            }
        }
        with mock.patch.object(prereq, "inventory", return_value=inventory):
            fig = narrative_figures._render_structure(diagram, 120, packages)
        block = "\n".join(fig.ascii)
        field_section = block.split("字段引用类型：", 1)[1].split("调用协作者：", 1)[0]
        method_section = block.split("调用协作者：", 1)[1].split("类型协作", 1)[0]
        self.assertIn("DB", field_section)
        self.assertNotIn("freelist", field_section)
        self.assertIn("freelist", method_section)
        self.assertIn("helper", method_section)

    def test_structure_field_references_are_direct_fields_without_closure(self):
        diagram = {
            "title": "核心类型与协作关系",
            "caption": "梳理核心类型与协作关系",
            "nodes": [
                {
                    "id": "type:demo:Tx",
                    "label": "Tx",
                    "kind": "type",
                    "group": "demo",
                    "detail": "100 行 · 1 个公开入口",
                    "anchor": "tx.go:24",
                },
                {
                    "id": "type:demo:DB",
                    "label": "DB",
                    "kind": "type",
                    "group": "demo",
                    "detail": "字段 `db` 的类型引用",
                    "anchor": "tx.go:27",
                    "reference": True,
                },
                {
                    "id": "type:demo:freelist",
                    "label": "freelist",
                    "kind": "type",
                    "group": "demo",
                    "detail": "方法调用协作者",
                    "anchor": "tx.go:386",
                    "reference": True,
                },
            ],
            "edges": [
                {
                    "from": "type:demo:Tx",
                    "to": "type:demo:DB",
                    "kind": "field",
                    "label": "字段 db",
                    "anchor": "tx.go:27",
                },
                {
                    "from": "type:demo:Tx",
                    "to": "type:demo:freelist",
                    "kind": "calls",
                    "label": "方法调用",
                    "anchor": "tx.go:386",
                },
            ],
            "legend": ["分组为所属包"],
            "evidence": ["tx.go:386"],
        }
        tx_fields = [
            {"name": "writable", "type": "bool", "line": 25},
            {"name": "db", "type": "*DB", "line": 27},
            {"name": "meta", "type": "*meta", "line": 28},
            {"name": "root", "type": "Bucket", "line": 29},
            {"name": "pages", "type": "map[pgid]*page", "line": 30},
            {"name": "stats", "type": "TxStats", "line": 31},
            {"name": "commitHandlers", "type": "[]func()", "line": 32},
        ]
        packages = {"demo": {"key_classes": [{"name": "Tx", "rel": "tx.go", "fields": tx_fields}]}}
        inventory = {
            "packages": {
                "demo": {
                    "classes": [
                        {"name": "Tx", "rel": "tx.go", "fields": tx_fields},
                        {
                            "name": "DB",
                            "rel": "db.go",
                            "fields": [{"name": "freelist", "type": "*freelist", "line": 20}],
                        },
                        {"name": "meta", "rel": "db.go", "fields": []},
                        {"name": "Bucket", "rel": "bucket.go", "fields": []},
                        {"name": "page", "rel": "page.go", "fields": []},
                        {"name": "pgid", "rel": "page.go", "fields": []},
                        {"name": "TxStats", "rel": "tx.go", "fields": []},
                        {"name": "freelist", "rel": "freelist.go", "fields": []},
                    ]
                }
            }
        }
        with mock.patch.object(prereq, "inventory", return_value=inventory):
            fig = narrative_figures._render_structure(diagram, 120, packages)
        block = "\n".join(fig.ascii)
        field_section = block.split("字段引用类型：", 1)[1].split("调用协作者：", 1)[0]
        method_section = block.split("调用协作者：", 1)[1].split("类型协作", 1)[0]
        for expected in (
            "db: *DB（tx.go:27）",
            "meta: *meta（tx.go:28）",
            "root: Bucket（tx.go:29）",
            "pages: map[pgid]*page（tx.go:30）",
            "stats: TxStats（tx.go:31）",
            "commitHandlers: []func()（tx.go:32）",
        ):
            self.assertIn(expected, field_section)
        self.assertNotIn("writable", field_section)
        self.assertNotIn("freelist", field_section)
        self.assertIn("freelist", method_section)

    def test_structure_field_entry_wraps_long_type_and_anchor_within_width(self):
        diagram = {
            "title": "核心类型与协作关系",
            "caption": "梳理核心类型与协作关系",
            "nodes": [
                {
                    "id": "type:demo:Server",
                    "label": "Server",
                    "kind": "type",
                    "group": "demo",
                    "detail": "100 行 · 1 个公开入口",
                    "anchor": "server.go:50",
                },
                {
                    "id": "type:demo:ResponseMatcher",
                    "label": "ResponseMatcher",
                    "kind": "type",
                    "group": "demo",
                    "detail": "字段 `responseMatchers` 的类型引用",
                    "anchor": "reverseproxy.go:281",
                    "reference": True,
                },
            ],
            "edges": [
                {
                    "from": "type:demo:Server",
                    "to": "type:demo:ResponseMatcher",
                    "kind": "field",
                    "label": "字段 responseMatchers",
                    "anchor": "reverseproxy.go:281",
                }
            ],
            "legend": ["分组为所属包"],
            "evidence": ["reverseproxy.go:281"],
        }
        fields = [
            {
                "name": "responseMatchers",
                "type": "map[string]caddyhttp.ResponseMatcher",
                "line": 281,
            }
        ]
        rel = "modules/caddyhttp/reverseproxy/reverseproxy.go"
        packages = {"demo": {"key_classes": [{"name": "Server", "rel": rel, "fields": fields}]}}
        inventory = {
            "packages": {
                "demo": {
                    "classes": [
                        {"name": "Server", "rel": rel, "fields": fields},
                        {"name": "ResponseMatcher", "rel": rel, "fields": []},
                    ]
                }
            }
        }
        with mock.patch.object(prereq, "inventory", return_value=inventory):
            fig = narrative_figures._render_structure(diagram, 96, packages)
        block = "\n".join(fig.ascii)
        self.assertIn("responseMatchers: map[string]caddyhttp.ResponseMatcher", block)
        self.assertIn("（modules/caddyhttp/reverseproxy/reverseproxy.go:281）", block)
        for line in fig.ascii:
            self.assertLessEqual(narrative_figures._display_width(line), 96, line)

    def test_layers_show_file_and_unit_layering_beyond_the_package_box(self):
        packages = {"core": _packages()["core"]}
        layers = narrative_figures.architecture_figure(packages, width=90)
        structure = narrative_figures.data_model_figure(packages, width=90)
        layer_text = "\n".join(layers.ascii)
        structure_text = "\n".join(structure.ascii)
        # Per-type cards belong to the structure figure; the layer figure keeps the package view.
        self.assertNotIn("内部单元分组", layer_text)
        self.assertIn("Engine", structure_text)
        self.assertIn("90 行 · 3 个公开入口", structure_text)
        self.assertIn("State", structure_text)
        self.assertIn("engine.go:10", structure_text)

    def test_single_file_layers_split_core_types_and_show_external_dependencies(self):
        packages = _packages()
        info = packages["core"]
        info["files"] = 1
        info["reverse_dependencies"] = ["cli/tool"]
        info["depends_on"] = {"os": 3, "fmt": 1}
        info["key_classes"] = [
            {**info["key_classes"][0], "rel": "engine.go"},
            {**info["key_classes"][1], "rel": "engine.go"},
        ]
        layers = narrative_figures.architecture_figure(
            {"core": info}, width=100, include_external=False
        )
        text = "\n".join(layers.ascii)
        self.assertIn("核心类型（engine.go · 2 个单元", text)
        self.assertIn("Engine", text)
        self.assertIn("State", text)
        self.assertIn("外部依赖（引用次数）：os（3）、fmt（1）", text)
        self.assertNotIn("外部依赖见前文章节图示", text)
        self.assertIn("cli/tool ──入向──▶ core", text)

    def test_walkthrough_excerpt_prefers_the_most_substantial_public_method(self):
        design = _fixture.load_module(_fixture.BOOK_ROOT, "design_sections")
        unit = {
            "name": "Thing",
            "rel": "core.go",
            "api": ["Tiny", "Commit"],
            "api_lines": {"Tiny": 3, "Commit": 7},
        }
        bodies = {3: "func Tiny() {}", 7: "func Commit() { check(); write(); flush(); close() }"}
        with mock.patch.object(
            design._excerpt, "complete_text", side_effect=lambda rel, line: bodies.get(line, "")
        ):
            self.assertEqual(design._substantive_line(unit, "core.go"), 7)

    def test_flow_stats_count_the_chain_as_one_path_and_its_steps(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:10",
            "path_count": 1,
            "chains": [],
            "entry_body": (
                "func (tx *Tx) Commit() error {\n  tx.write()\n  tx.close()\n  return nil\n}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        fig = narrative_figures._render_flow(diagram, 90)
        self.assertEqual(fig.stats["paths"], 1)
        self.assertEqual(fig.stats["steps"], 2)

    def test_mutually_exclusive_conditions_are_not_linear_main_steps(self):
        item = {
            "entry": "rebalance",
            "entry_anchor": "node.go:409",
            "path_count": 2,
            "chains": [],
            "entry_body": (
                "func (n *node) rebalance() {\n"
                "  if n.size() > 1 { return }\n"
                "  if n.parent == nil { n.collapse(); return }\n"
                "  if useNext { n.nextSibling() } else { n.prevSibling() }\n"
                "  n.rebalance()\n"
                "}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        main = [node["label"] for node in diagram["nodes"] if node["kind"] == "main"]
        conditional = [node["label"] for node in diagram["nodes"] if node["kind"] == "conditional"]
        self.assertEqual(main, ["n.rebalance"])
        self.assertIn("n.size", conditional)
        self.assertIn("n.collapse", conditional)
        self.assertIn("n.nextSibling", conditional)
        self.assertNotIn("n.size", main)
        self.assertNotIn("n.nextSibling", main)

    def test_flow_anchors_are_call_sites_and_never_backfilled_to_entry(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [],
            "entry_body": ("func (tx *Tx) Commit() {\n\n  tx.root.rebalance()\n}\n"),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        main = next(node for node in diagram["nodes"] if node["kind"] == "main")
        self.assertEqual(main["anchor"], "tx.go:146")

    def test_flow_figure_data_flag_is_zero_without_main_or_branches(self) -> None:
        item = {
            "entry": "render",
            "entry_anchor": "render.c:10",
            "path_count": 1,
            "chains": [],
            "entry_body": "int render(int x) {\n  helper(x);\n}\n",
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        fig = narrative_figures._render_flow(diagram, 90)
        self.assertEqual(fig.stats.get("data"), 0)

    def test_flow_with_recorded_paths_renders_path_samples_not_main_steps(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [],
            "paths": [
                {
                    "entry": "Commit",
                    "entry_rel": "tx.go",
                    "entry_line": 144,
                    "sink": "db.page",
                    "sink_rel": "db.go",
                    "sink_line": 792,
                    "hops": 4,
                }
            ],
            "entry_body": "",
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        self.assertFalse([node for node in diagram["nodes"] if node["kind"] == "main"])
        self.assertTrue([node for node in diagram["nodes"] if node["kind"] == "path"])
        fig = narrative_figures._render_flow(diagram, 90)
        text = "\n".join(fig.ascii)
        self.assertEqual(fig.stats.get("data"), 1)
        self.assertIn("路径样本", text)
        self.assertIn("db.go:792", text)

    def test_long_call_labels_break_at_delimiters_not_mid_token(self):
        item = {
            "entry": "Run",
            "entry_anchor": "bench.go:1",
            "path_count": 1,
            "chains": [],
            "entry_body": "func Run() {\n  stats.BenchResults.ReadOpDuration()\n}\n",
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        fig = narrative_figures._render_flow(diagram, 30)
        text = "\n".join(fig.ascii)
        self.assertIn("ReadOpDuration", text)
        self.assertNotIn("ReadOpDuratio\n", text)
        self.assertNotIn("ReadOpDuratio（", text)

    def test_flow_marks_argument_steps_and_lists_loop_callback(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [],
            "entry_body": (
                "func (tx *Tx) Commit() {\n"
                "  tx.db.freelist.free(tx.meta.txid, tx.db.page(tx.meta.freelist))\n"
                "  for _, fn := range tx.commitHandlers {\n"
                "    fn()\n"
                "  }\n"
                "}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        page = next(node for node in diagram["nodes"] if node["label"] == "tx.db.page")
        free = next(node for node in diagram["nodes"] if node["label"] == "tx.db.freelist.free")
        # Argument evaluation is a step note, never a main-path node or edge.
        self.assertEqual(page["kind"], "argument")
        self.assertEqual(page["detail"], "实参求值")
        self.assertEqual(page["for"], free["id"])
        self.assertFalse(any(edge["to"] == page["id"] for edge in diagram["edges"]))
        self.assertEqual(free["detail"], "第 1 步")
        self.assertLess(
            [node["id"] for node in diagram["nodes"]].index(page["id"]),
            [node["id"] for node in diagram["nodes"]].index(free["id"]),
        )
        self.assertEqual(
            [node["label"] for node in diagram["nodes"] if node["kind"] == "main"],
            ["tx.db.freelist.free"],
        )
        fig = narrative_figures._render_flow(diagram, 90)
        text = "\n".join(fig.ascii)
        self.assertIn("步骤注记：实参求值 tx.db.page", text)
        self.assertNotIn("▼ [实参求值]", text)
        self.assertEqual(fig.stats["steps"], 1)
        loop_nodes = [node["label"] for node in diagram["nodes"] if node["kind"] == "loop"]
        self.assertIn("fn", loop_nodes)
        conditional = [node["label"] for node in diagram["nodes"] if node["kind"] == "conditional"]
        self.assertNotIn("for _, fn := range tx.commitHandlers", conditional)

    def test_flow_render_separates_conditional_branch_from_main_sequence(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [
                [
                    {"call": "Commit", "anchor": "tx.go:144"},
                    {"call": "tx.write", "anchor": "tx.go:210"},
                    {"call": "tx.rollback", "anchor": "tx.go:249"},
                ]
            ],
            "entry_body": (
                "func (tx *Tx) Commit() {\n  tx.write()\n  if tx.failed { tx.rollback() }\n}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        fig = narrative_figures._render_flow(diagram, 90)
        text = "\n".join(fig.ascii)
        self.assertIn("条件/失败分支", text)
        main_part, branch_part = text.split("条件/失败分支（不进入主干）", 1)
        self.assertIn("tx.write", main_part)
        self.assertNotIn("tx.rollback", main_part)
        self.assertIn("tx.rollback", branch_part)


class NarrativeSelectorIsolationTest(unittest.TestCase):
    def test_selected_files_scope_units_paths_and_fact_rows(self):
        packages = _packages()
        core = packages["core"]
        core["selected_files"] = ["engine.go"]
        core["invariants"].append(
            {"kind": "assert", "text": "state rule", "rel": "state.go", "line": 31}
        )
        core["failures"].append(
            {"type": "panic", "reason": "state failure", "rel": "state.go", "line": 32}
        )
        core["paths"].append(
            {
                "entry": "State.flush",
                "entry_rel": "state.go",
                "entry_anchor": "state.go:40",
                "sink": "State.close",
                "sink_rel": "state.go",
                "sink_anchor": "state.go:50",
                "hops": 1,
                "steps": [],
            }
        )
        plan = narrative_plan.build_narrative_plan({"core": core})
        mechanisms = plan["mechanisms"]
        self.assertTrue(mechanisms)
        self.assertTrue(all(item["name"] == "Commit" for item in mechanisms))
        paths = [row for item in mechanisms for row in item["paths"]]
        self.assertTrue(all(row.get("entry_rel") == "engine.go" for row in paths))
        self.assertFalse(any("State.flush" in str(row.get("entry")) for row in paths))
        structure = next(row for row in plan["diagrams"] if row["kind"] == "structure")
        labels = {str(node["label"]) for node in structure["nodes"]}
        self.assertIn("Engine", labels)
        self.assertNotIn("State", labels)

    def test_inbound_out_of_scope_paths_are_dropped_and_explicit_paths_are_deduped(self):
        packages = _packages()
        core = packages["core"]
        core["selected_files"] = ["engine.go"]
        core["paths"].append(
            {
                "entry": "Other.run",
                "entry_rel": "other.go",
                "entry_anchor": "other.go:5",
                "sink": "Engine.flush",
                "sink_rel": "engine.go",
                "sink_anchor": "engine.go:80",
                "hops": 1,
                "steps": [],
            }
        )
        owned = [row for row in core["paths"] if row.get("entry_rel") == "engine.go"]
        plain = narrative_plan.build_narrative_plan({"core": core})
        shared = narrative_plan.build_narrative_plan({"core": core}, paths=owned)

        def rows(plan: dict) -> list[tuple]:
            return sorted(
                (row.get("entry"), row.get("entry_rel"), row.get("sink"), row.get("sink_rel"))
                for item in plan["mechanisms"]
                for row in item["paths"]
            )

        self.assertEqual(rows(plain), rows(shared))
        self.assertTrue(rows(plain))
        self.assertTrue(all(row[1] == "engine.go" for row in rows(plain)))
        self.assertFalse(any(row[0] == "Other.run" for row in rows(plain)))


class NarrativeOwnershipRegressionTest(unittest.TestCase):
    """Field references and condition branches keep the chapter's own scope."""

    def test_field_type_references_add_collaboration_edges_without_importing_other_files(self):
        info = {
            "path": "demo",
            "files": 2,
            "lines": 160,
            "selected_files": ["tx.go"],
            "key_classes": [
                {
                    "name": "Tx",
                    "kind": "type",
                    "line": 10,
                    "rel": "tx.go",
                    "lines": 100,
                    "api": ["Commit"],
                    "api_lines": {"Commit": 11},
                    "importance": 2.0,
                    "fields": [
                        {"name": "db", "type": "*DB", "line": 12},
                        {"name": "root", "type": "Bucket", "line": 13},
                    ],
                },
                {
                    "name": "TxStats",
                    "kind": "type",
                    "line": 50,
                    "rel": "tx.go",
                    "lines": 20,
                    "importance": 1.0,
                    "fields": [],
                },
            ],
            "paths": [
                {
                    "entry": "Tx.Commit",
                    "entry_rel": "tx.go",
                    "entry_line": 11,
                    "sink": "DB.page",
                    "sink_rel": "db.go",
                    "sink_line": 5,
                    "hops": 1,
                    "steps": [{"call": "DB.page", "rel": "tx.go", "line": 15}],
                },
                {
                    "entry": "Tx.Commit",
                    "entry_rel": "tx.go",
                    "entry_line": 11,
                    "sink": "Bucket.Cursor",
                    "sink_rel": "bucket.go",
                    "sink_line": 6,
                    "hops": 1,
                    "steps": [{"call": "Bucket.Cursor", "rel": "tx.go", "line": 16}],
                },
                {
                    "entry": "removeTx",
                    "entry_rel": "db.go",
                    "entry_line": 20,
                    "sink": "TxStats.add",
                    "sink_rel": "tx.go",
                    "sink_line": 60,
                    "hops": 1,
                    "steps": [{"call": "TxStats.add", "rel": "db.go", "line": 21}],
                },
            ],
        }
        plan = narrative_plan.build_narrative_plan({"demo": info})
        structure = next(row for row in plan["diagrams"] if row["kind"] == "structure")
        edges = {(edge["from"], edge["to"]): edge for edge in structure["edges"]}
        self.assertEqual(
            edges[("type:demo:Tx", "type:demo:DB")]["anchor"],
            "tx.go:15",
        )
        self.assertEqual(
            edges[("type:demo:Tx", "type:demo:Bucket")]["anchor"],
            "tx.go:16",
        )
        self.assertNotIn(("type:demo:DB", "type:demo:TxStats"), edges)
        ref_nodes = {node["label"]: node for node in structure["nodes"] if node.get("reference")}
        self.assertEqual(set(ref_nodes), {"DB", "Bucket"})
        self.assertEqual(ref_nodes["DB"]["anchor"], "tx.go:12")

    def test_collaborator_reference_anchors_point_at_target_declaration(self):
        info = {
            "path": "demo",
            "files": 2,
            "lines": 160,
            "key_classes": [
                {
                    "name": "DB",
                    "kind": "type",
                    "line": 45,
                    "rel": "db.go",
                    "lines": 100,
                    "api": ["mmap", "write"],
                    "api_lines": {"mmap": 230, "write": 1000},
                    "importance": 2.0,
                    "fields": [],
                }
            ],
            "paths": [
                {
                    "entry": "DB.mmap",
                    "entry_rel": "db.go",
                    "entry_line": 230,
                    "sink": "Bucket.dereference",
                    "sink_rel": "bucket.go",
                    "sink_line": 693,
                    "hops": 1,
                    "steps": [
                        {
                            "call": "Bucket.dereference",
                            "anchor": "db.go:268",
                            "rel": "db.go",
                            "line": 268,
                            "decl_rel": "bucket.go",
                            "decl_line": 693,
                        }
                    ],
                },
                {
                    "entry": "DB.write",
                    "entry_rel": "db.go",
                    "entry_line": 1000,
                    "sink": "page.meta",
                    "sink_rel": "page.go",
                    "sink_line": 53,
                    "hops": 1,
                    "steps": [
                        {
                            "call": "page.meta",
                            "anchor": "db.go:1014",
                            "rel": "db.go",
                            "line": 1014,
                            "decl_rel": "page.go",
                            "decl_line": 53,
                        }
                    ],
                },
            ],
        }
        inventory = {
            "packages": {
                "demo": {
                    "classes": [
                        {"name": "DB", "rel": "db.go", "line": 45},
                        {"name": "Bucket", "rel": "bucket.go", "line": 36},
                        {"name": "page", "rel": "page.go", "line": 30},
                    ]
                },
                "other": {"classes": [{"name": "page", "rel": "main.go", "line": 1471}]},
            }
        }
        with (
            mock.patch.object(prereq, "inventory", return_value=inventory),
            mock.patch.object(prereq, "owner_map", return_value={"Bucket": [1], "page": [1]}),
        ):
            plan = narrative_plan.build_narrative_plan({"demo": info})
        structure = next(row for row in plan["diagrams"] if row["kind"] == "structure")
        edges = {(edge["from"], edge["to"]): edge for edge in structure["edges"]}
        self.assertEqual(edges[("type:demo:DB", "type:demo:Bucket")]["anchor"], "db.go:268")
        self.assertEqual(edges[("type:demo:DB", "type:demo:page")]["anchor"], "db.go:1014")
        ref_nodes = {node["label"]: node for node in structure["nodes"] if node.get("reference")}
        self.assertEqual(ref_nodes["Bucket"]["anchor"], "bucket.go:36")
        self.assertEqual(ref_nodes["page"]["anchor"], "page.go:30")

    def test_condition_only_guard_is_a_branch_node_and_counts_once(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [],
            "entry_body": (
                "func (tx *Tx) Commit() error {\n"
                "  if tx.closed {\n"
                "    return ErrClosed\n"
                "  }\n"
                "  tx.write()\n"
                "  return nil\n"
                "}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        branches = [node for node in diagram["nodes"] if node["kind"] == "conditional"]
        self.assertEqual(len(branches), 1)
        self.assertEqual(branches[0]["label"], "tx.closed")
        self.assertEqual(branches[0]["anchor"], "tx.go:145")
        self.assertEqual(diagram["branch_count"], 1)


if __name__ == "__main__":
    unittest.main()
