#!/usr/bin/env python3
"""Narrative diagram anchors: collaborator declarations and wrapped field entries."""

from __future__ import annotations

import importlib
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

narrative_plan = importlib.import_module("ingest.narrative_plan")
narrative_figures = importlib.import_module("ingest.narrative_figures")
prereq = importlib.import_module("lib._prereq")


class NarrativeAnchorTest(unittest.TestCase):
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

if __name__ == "__main__":
    unittest.main()
