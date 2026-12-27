#!/usr/bin/env python3
"""Mechanism count/claim regressions: direct paths, entry totals, excerpts and zero-entry units."""

from __future__ import annotations

import importlib
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

chapter_sections = importlib.import_module("ingest.chapter_sections")
design_fallbacks = importlib.import_module("ingest.design_fallbacks")
mechanism_dossier = importlib.import_module("ingest.mechanism_dossier")
reference_brief = importlib.import_module("ingest.reference_brief")


class MechanismClaimTest(unittest.TestCase):
    def test_distinct_path_rows_keep_the_direct_call_and_rendered_counts(self) -> None:
        rows = [
            {
                "entry": "Commit",
                "entry_anchor": "a.go:1",
                "sink": "store.free_count",
                "sink_anchor": "b.go:4",
                "hops": 4,
                "steps": [{"call": f"s{i}"} for i in range(4)],
            },
            {
                "entry": "Commit",
                "entry_anchor": "a.go:1",
                "sink": "store.free_count",
                "sink_anchor": "b.go:4",
                "hops": 1,
                "steps": [{"call": "s0"}],
            },
            {
                "entry": "Commit",
                "entry_anchor": "a.go:1",
                "sink": "store.free_count",
                "sink_anchor": "b.go:4",
                "hops": 3,
                "steps": [{"call": f"s{i}"} for i in range(3)],
            },
        ]
        unique = mechanism_dossier.distinct_path_rows(rows, 10)
        self.assertEqual(len(unique), 1)
        self.assertEqual(unique[0]["hops"], 1)
        self.assertEqual(design_fallbacks._distinct_path_rows(rows, 10)[0]["hops"], 1)

    def test_dossier_entry_and_sink_counts_use_the_full_selected_rows(self) -> None:
        item = {
            "entry": "Commit",
            "entry_anchor": "a.go:1",
            "path_count": 5,
            "entry_count": 15,
            "entry_names": [f"entry{i}" for i in range(15)],
            "entries": [{"name": f"entry{i}"} for i in range(12)],
            "sinks": [
                {"name": "A.x"},
                {"name": "A.y"},
                {"name": "B.z"},
                {"name": "C.w"},
                {"name": "D.v"},
                {"name": "E.u"},
            ],
            "flow": [],
            "entry_body": "",
        }
        self.assertEqual(mechanism_dossier.entry_count(item), 15)
        paragraph = reference_brief._mechanism_paragraph(item)
        self.assertIn("15 个同簇入口", paragraph)
        self.assertNotIn("12 个同簇入口", paragraph)
        summary = mechanism_dossier.summarize_sinks(item["sinks"], max_owners=1, sample=1)
        self.assertIn("另有 4 个落点", summary)
        self.assertIn("4 个实现单元", summary)
        topology = design_fallbacks._mechanism_topology_paragraph(item)
        self.assertIn("另有 2 个落点", topology)

    def test_excerpt_counts_and_citations_do_not_claim_complete_bodies(self) -> None:
        item = {
            "entry": "Commit",
            "entry_anchor": "a.go:1",
            "path_count": 1,
            "entry_names": ["Commit"],
            "entries": [{"name": "Commit"}],
            "sinks": [],
            "flow": [],
            "entry_body": "",
            "excerpts": [{"call": f"call{i}", "anchor": f"a.go:{i + 2}"} for i in range(14)],
            "invariants": [{"kind": "comment", "text": "must commit", "anchor": "a.go:1"}],
            "failures": [],
        }
        topology = design_fallbacks._mechanism_topology_paragraph(item)
        self.assertNotIn("14 个实现片段", topology)
        self.assertNotIn("源码摘录覆盖", topology)
        self.assertNotIn("实现示例", topology)
        constraint = design_fallbacks._mechanism_constraint_paragraph(item)
        self.assertNotIn("实现摘录见", constraint)
        self.assertNotIn("完整方法体", constraint)
        self.assertNotIn("前置约束的动机", constraint)
        self.assertIn("must commit", constraint)

    def test_topology_paragraph_does_not_claim_unrendered_excerpt_count(self) -> None:
        item = {
            "entry": "Merge",
            "entry_anchor": "node.go:40",
            "path_count": 2,
            "entry_names": ["Merge", "mergeChild"],
            "entries": [{"name": "Merge"}],
            "sinks": [],
            "flow": [],
            "entry_body": "",
            "excerpts": [{"call": f"merge{i}", "anchor": f"node.go:{i + 45}"} for i in range(14)],
        }
        topology = design_fallbacks._mechanism_topology_paragraph(item)
        self.assertIn("机制 `Merge`", topology)
        self.assertNotIn("实现片段", topology)
        self.assertNotIn("源码摘录", topology)

    def test_zero_entry_unit_without_paths_is_not_claimed_in_call_paths(self) -> None:
        ledger = {
            "name": "Ledger",
            "kind": "type",
            "lines": 40,
            "public_methods": 1,
            "public_api": 1,
            "api": ["run"],
            "api_lines": {"run": 10},
            "rel": "demo.go",
            "line": 2,
            "summary": "账本",
        }
        marker = {
            "name": "Marker",
            "kind": "type",
            "lines": 2,
            "public_methods": 0,
            "rel": "demo.go",
            "line": 44,
            "summary": "标识",
        }
        path = {
            "entry": "Ledger.run",
            "entry_rel": "demo.go",
            "entry_line": 10,
            "sink": "Ledger.flush",
            "sink_rel": "demo.go",
            "sink_line": 20,
            "hops": 1,
        }
        info = {
            "key_classes": [ledger, marker],
            "paths": [path],
            "failures": [],
            "invariants": [],
            "file_lines": {"demo.go": 50},
        }
        ctx = {
            "top_pkg": "demo",
            "top_info": info,
            "big": ledger,
            "pkgs_sorted": [("demo", info)],
        }
        _claim, why = chapter_sections._coverage_misreading(1, ctx, "把")
        self.assertNotIn("调用路径都引用", why)
        self.assertIn("未把它列为入口或调用终点", why)
        rows = chapter_sections._pg_exercises("demo", info, "Ledger", 40, "§1.3", "§1.2")
        joined = "\n".join(row[0] for row in rows)
        self.assertNotIn("哪些路径被调用", joined)
        self.assertIn("包内类型/标识符声明", joined)
        self.assertIn("为何只被字段与参数引用", joined)
        items = chapter_sections._checklist_tail(
            1,
            ctx,
            "demo",
            info,
            ledger,
            "Ledger",
            info["key_classes"],
            "Marker",
            "公开入口",
            "demo.go",
            50,
            None,
            [marker],
            [],
            "§1.3",
            "§1.2",
        )
        checklist = "\n".join(items)
        self.assertNotIn("仍出现在第1章的调用路径里", checklist)
        self.assertIn("作为包内类型/标识符的角色", checklist)
        self.assertIn("第1章调用路径表未收录它的原因", checklist)
        info_with_path = {**info, "paths": [{**path, "entry": "Marker.open"}]}
        ctx_with_path = {
            "top_pkg": "demo",
            "top_info": info_with_path,
            "big": ledger,
            "pkgs_sorted": [("demo", info_with_path)],
        }
        _claim, referenced = chapter_sections._coverage_misreading(1, ctx_with_path, "把")
        self.assertIn("调用路径表共 1 处引用", referenced)
        rows_with_path = chapter_sections._pg_exercises(
            "demo", info_with_path, "Ledger", 40, "§1.3", "§1.2"
        )
        joined_with_path = "\n".join(row[0] for row in rows_with_path)
        self.assertIn("哪些路径被调用", joined_with_path)


class SameFileUnitShareTest(unittest.TestCase):
    """File-level share uses one line basis and names the units it compares."""

    def tx_info(self) -> tuple[dict, dict]:
        tx = {
            "name": "Tx",
            "kind": "type",
            "lines": 517,
            "api": ["Commit"],
            "api_lines": {"Commit": 144},
            "rel": "tx.go",
            "line": 24,
        }
        stats = {
            "name": "TxStats",
            "kind": "type",
            "lines": 55,
            "api": ["Sub"],
            "api_lines": {"Sub": 671},
            "rel": "tx.go",
            "line": 627,
        }
        txid = {
            "name": "txid",
            "kind": "type",
            "lines": 1,
            "api": [],
            "api_lines": {},
            "rel": "tx.go",
            "line": 14,
        }
        info = {
            "key_classes": [tx, stats, txid],
            "file_lines": {"tx.go": 686},
            "paths": [],
            "failures": [],
            "invariants": [],
        }
        return info, tx

    def test_exercise_points_to_declaration_scale_without_repeating_numbers(self) -> None:
        info, _tx = self.tx_info()
        rows = chapter_sections._pg_exercises("bolt", info, "Tx", 517, "§3.8", "§3.7")
        stem = rows[0][0]
        self.assertIn("§3.7", stem)
        self.assertIn("`TxStats`", stem)
        self.assertIn("`txid`", stem)
        for repeated in ("517", "573", "90%", "55 行", "1 行", "686"):
            self.assertNotIn(repeated, stem)
        self.assertNotIn("其余实现", stem)

    def test_single_unit_file_does_not_ask_about_other_implementations(self) -> None:
        info, tx = self.tx_info()
        solo = {**info, "key_classes": [tx]}
        rows = chapter_sections._pg_exercises("bolt", solo, "Tx", 517, "§3.8", "§3.7")
        self.assertFalse(any("其余实现" in row[0] for row in rows))
        ctx = {
            "top_pkg": "bolt",
            "top_info": solo,
            "big": tx,
            "pkgs_sorted": [("bolt", solo)],
        }
        items = chapter_sections._checklist_tail(
            3,
            ctx,
            "bolt",
            solo,
            tx,
            "Tx",
            [tx],
            "同章其余单元",
            "公开入口",
            "tx.go",
            686,
            None,
            [],
            [],
            "§3.8",
            "§3.7",
        )
        self.assertIn("只列出它这一个抽取单元", items[0])
        self.assertNotIn("其余实现", items[0])

    def test_checklist_names_same_file_siblings_instead_of_other_implementations(self) -> None:
        info, tx = self.tx_info()
        ctx = {
            "top_pkg": "bolt",
            "top_info": info,
            "big": tx,
            "pkgs_sorted": [("bolt", info)],
        }
        items = chapter_sections._checklist_tail(
            3,
            ctx,
            "bolt",
            info,
            tx,
            "Tx",
            info["key_classes"],
            "`TxStats`、`txid`",
            "公开入口",
            "tx.go",
            686,
            None,
            [],
            [],
            "§3.8",
            "§3.7",
        )
        self.assertIn("`TxStats`", items[0])
        self.assertIn("`txid`", items[0])
        self.assertNotIn("其余实现", items[0])
        for repeated in ("517", "55 行", "1 行", "686", "23 个生产文件"):
            self.assertNotIn(repeated, items[0])


class CountOwnershipRegressionTest(unittest.TestCase):
    """Shared counts and cross-unit attribution render the same numbers everywhere."""

    def test_inbound_evidence_renders_call_site_coordinate(self) -> None:
        design_sections = importlib.import_module("ingest.design_sections")
        mechanism_facts = importlib.import_module("ingest.mechanism_facts")
        evidence = {
            "paths": [],
            "mechanisms": [],
            "dependencies": [],
            "inbound_paths": [
                {
                    "entry": "removeTx",
                    "entry_anchor": "db.go:545",
                    "sink": "TxStats.add",
                    "sink_anchor": "tx.go:653",
                    "hops": 1,
                    "steps": [
                        {
                            "call": "TxStats.add",
                            "anchor": "db.go:570",
                            "declaration_anchor": "tx.go:653",
                        }
                    ],
                }
            ],
        }
        lines = "\n".join(design_sections._flow_evidence_lines(3, evidence))
        self.assertIn("调用点 `db.go:570`", lines)
        self.assertIn("调用点 `db.go:570`", mechanism_facts.facts(evidence)["inbound"])

    def test_chapter_scope_prefers_selected_lines_and_files(self) -> None:
        source_model = importlib.import_module("ingest.source_model")
        scope = source_model.chapter_scope(
            {
                "p": {
                    "lines": 4541,
                    "files": 23,
                    "selected_lines": 573,
                    "selected_files": ["tx.go"],
                    "key_classes": [
                        {"name": "A", "kind": "type", "lines": 517, "public": True},
                        {"name": "B", "kind": "type", "lines": 55, "public": True},
                    ],
                }
            }
        )
        self.assertTrue(scope["scoped"])
        self.assertEqual(scope["lines"], 573)
        self.assertEqual(scope["files"], 1)
        self.assertEqual(scope["units"], 2)
        self.assertEqual(scope["package_lines"], 4541)


class ZeroEntryUnitEvidenceTest(unittest.TestCase):
    def test_zero_entry_unit_renders_substantive_declaration_evidence(self) -> None:
        brief = {
            "domains": [
                {"name": "demo", "role_label": "基础层", "fan_in": 0, "lines": 100, "files": 2}
            ],
            "scope": {"scoped": True, "units": 1, "files": 1, "lines": 20},
            "data_structures": [
                {
                    "name": "Marker",
                    "anchor": "demo.go:14",
                    "kind": "type",
                    "lines": 2,
                    "public_api": 0,
                    "summary": "Marker identifies an internal value.",
                }
            ],
            "mechanisms": [],
            "risks": [],
            "risk_counts": {"invariants": 0, "failures": 0},
            "key_flows": [
                {
                    "entry": "Run",
                    "entry_anchor": "demo.go:1",
                    "sink": "Run.end",
                    "sink_anchor": "demo.go:9",
                    "hops": 1,
                }
            ],
        }
        text = "\n".join(reference_brief.format_overview(1, "Demo", brief))
        self.assertIn("包内类型声明", text)
        self.assertIn("0 个公开方法", text)
        self.assertIn("不构成对外 API 入口", text)


if __name__ == "__main__":
    unittest.main()
