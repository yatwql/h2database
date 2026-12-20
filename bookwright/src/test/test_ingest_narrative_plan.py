#!/usr/bin/env python3
"""Narrative/diagram plan contract: reusable facts become nodes, edges and anchors."""

from __future__ import annotations

import importlib
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

narrative_plan = importlib.import_module("ingest.narrative_plan")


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
                "func (tx *Tx) Commit() {\n"
                "  tx.write()\n"
                "  if tx.failed { tx.rollback() }\n"
                "}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        self.assertIsNotNone(diagram)
        assert diagram is not None
        main_labels = [
            node["label"] for node in diagram["nodes"] if node["kind"] == "main"
        ]
        conditional_labels = [
            node["label"] for node in diagram["nodes"] if node["kind"] == "conditional"
        ]
        self.assertEqual(main_labels, ["tx.write"])
        self.assertEqual(conditional_labels, ["tx.rollback"])
        branch_edges = [edge for edge in diagram["edges"] if edge["kind"] == "conditional"]
        self.assertTrue(branch_edges)
        self.assertEqual(branch_edges[0]["to"], "call:conditional:1:tx.rollback")


if __name__ == "__main__":
    unittest.main()
