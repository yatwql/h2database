#!/usr/bin/env python3
"""Mechanism fact and depth regressions split from the large ingest suites."""

from __future__ import annotations

import importlib
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

mechanism_dossier = importlib.import_module("ingest.mechanism_dossier")
design_fallbacks = importlib.import_module("ingest.design_fallbacks")


class MechanismRegressionTest(unittest.TestCase):
    def test_distinct_types_sharing_method_name_keep_branch_fact_rows(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        defects = importlib.import_module("lib.chapter_defects")

        def body(owner: str, branches: int) -> str:
            lines = [f"func (x *{owner}) Run() error {{"]
            for index in range(branches):
                lines += [f"  if x.v{index} > 0 {{", "    return err", "  }"]
            return "\n".join([*lines, "  return nil", "}"]) + "\n"

        def analysis(owner: str, anchor: str, branches: int) -> dict:
            return dossier.analyze_body(body(owner, branches), anchor)

        core = [
            ("Main.Run", "cmd/bolt/main.go:89", 2),
            ("BenchCommand.Run", "cmd/bolt/main.go:901", 6),
            ("DumpCommand.Run", "cmd/bolt/main.go:306", 10),
            ("DB.allocate", "db.go:827", 1),
            ("freelist.allocate", "freelist.go:67", 1),
        ]
        evidence = {
            "mechanisms": [
                {
                    "entry": "Run",
                    "entry_anchor": "cmd/bolt/main.go:1558",
                    "body_analysis": analysis("CompactCommand", "cmd/bolt/main.go:1558", 3),
                }
            ],
            "core_mechanisms": [
                {
                    "symbol": symbol,
                    "anchor": anchor,
                    "body_analysis": analysis(symbol.split(".", 1)[0], anchor, branches),
                }
                for symbol, anchor, branches in core
            ],
        }
        labels = [label for label, _row in facts._mechanism_rows(evidence)]
        for symbol, _anchor, _branches in core:
            self.assertIn(symbol, labels)
        row_labels = [
            label for label, _anchor, _kind, _detail in facts.core_evidence_rows(evidence)
        ]
        for symbol, _anchor, _branches in core:
            self.assertIn(symbol, row_labels)
        section = "\n".join(fallbacks.core_mechanism_section(6, 5, evidence))
        cost_lines = "\n\n".join(
            f"`{symbol}` 代价与边界：主干 0 步、分支 {branches} 个、0 写入、无循环。"
            for symbol, _anchor, branches in core
        )
        self.assertEqual(defects.branch_count_mismatches(cost_lines + "\n\n" + section), 0)

    def test_pointer_deref_assignment_counts_as_state_write(self):
        self.assertEqual(
            mechanism_dossier.state_changes("func (m *meta) copy(dest *meta) { *dest = *m }"),
            [{"target": "*dest", "operator": "="}],
        )

    def test_expression_body_and_loop_walker_get_concrete_depth(self):
        write_checks = importlib.import_module("lib.write_checks")
        len_body = "func (s nodes) Len() int { return len(s) }"
        len_analysis = mechanism_dossier.analyze_body(len_body, "node.go:590")
        len_paragraph = design_fallbacks.body_step_paragraph(
            len_analysis, label="nodes.Len", anchor="node.go:590"
        )
        self.assertIn("步骤 1 返回 `len(s)`", len_paragraph)
        self.assertIn("无主干调用", len_paragraph)
        details = write_checks.mechanism_depth_details(len_paragraph, ["Len"])
        self.assertEqual(details["covered"], ["Len"])
        loop_body = (
            "func (b *Bucket) rebalance() {\n  for _, n := range b.nodes { n.rebalance() }\n}"
        )
        loop_analysis = mechanism_dossier.analyze_body(loop_body, "bucket.go:633")
        loop_paragraph = design_fallbacks.body_step_paragraph(
            loop_analysis, label="Bucket.rebalance", anchor="bucket.go:633"
        )
        self.assertIn("循环 `for _, n := range b.nodes` 时依次调用", loop_paragraph)
        self.assertIn("无主干调用", loop_paragraph)
        self.assertEqual(
            write_checks.mechanism_depth_details(loop_paragraph, ["rebalance"])["covered"],
            ["rebalance"],
        )

    def test_short_unbalanced_source_excerpts_are_balanced_not_returned_verbatim(self):
        mdutil = importlib.import_module("lib._mdutil")
        self.assertEqual(
            mdutil.clip_complete("copying the field atomically)", 80),
            "copying the field atomically",
        )
        self.assertEqual(
            mdutil.clip_complete("headers set (e.g. Authorization", 80),
            "headers set",
        )


if __name__ == "__main__":
    unittest.main()
