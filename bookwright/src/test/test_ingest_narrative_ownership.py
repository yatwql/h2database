#!/usr/bin/env python3
"""Narrative ownership regressions: field references and condition branches stay in scope."""

from __future__ import annotations

import importlib
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

narrative_plan = importlib.import_module("ingest.narrative_plan")


class NarrativeOwnershipRegressionTest(unittest.TestCase):
    """Field references keep the chapter's scope; direct field calls fold into field edges."""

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
        tx_db = edges[("type:demo:Tx", "type:demo:DB")]
        tx_bucket = edges[("type:demo:Tx", "type:demo:Bucket")]
        self.assertEqual((tx_db["kind"], tx_db["anchor"]), ("field", "tx.go:12"))
        self.assertEqual((tx_bucket["kind"], tx_bucket["anchor"]), ("field", "tx.go:13"))
        self.assertNotIn(("type:demo:DB", "type:demo:TxStats"), edges)
        ref_nodes = {node["label"]: node for node in structure["nodes"] if node.get("reference")}
        self.assertEqual(set(ref_nodes), {"DB", "Bucket"})
        self.assertEqual(ref_nodes["DB"]["anchor"], "tx.go:12")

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
