#!/usr/bin/env python3
"""RF-485 source-derived facts: call arguments, field types, recovery conditions."""

from __future__ import annotations

import importlib
import unittest

TAGS = ("layer:ingest", "tier:fast")


class MechanismFactSourceEvidenceTest(unittest.TestCase):
    """RF-485: call events, field types and recovery conditions stay source-derived."""

    def test_call_facts_carry_open_arguments_and_signature(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        body = (
            "func (tx *Tx) WriteTo(w io.Writer) (n int64, err error) {\n"
            "  f, err := os.OpenFile(tx.db.path, os.O_RDONLY|tx.WriteFlag, 0)\n"
            "  if err != nil { return 0, err }\n"
            "  defer func() { _ = f.Close() }()\n"
            "  w.Write(buf)\n"
            "  return 0, nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:304")
        evidence = {
            "core_mechanisms": [
                {
                    "symbol": "Tx.WriteTo",
                    "anchor": "tx.go:304",
                    "body_analysis": analysis,
                }
            ]
        }
        fact = facts.facts(evidence)
        order = fact["persistence_order"]
        self.assertIn("os.OpenFile", order)
        self.assertIn("tx.db.path", order)
        self.assertIn("os.O_RDONLY|tx.WriteFlag", order)
        self.assertIn("`w.Write`(buf)", order)
        self.assertIn("func (tx *Tx) WriteTo(w io.Writer)", fact["declarations"])
        paragraph = fallbacks.body_step_paragraph(analysis, label="Tx.WriteTo", anchor="tx.go:304")
        self.assertIn("os.OpenFile", paragraph)
        self.assertIn("tx.db.path", paragraph)
        self.assertNotIn("打开目标", paragraph)

    def test_public_and_private_rollback_rows_are_both_kept(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        public = (
            "func (tx *Tx) Rollback() error {\n"
            '  _assert(!tx.managed, "managed tx rollback not allowed")\n'
            "  if tx.db == nil { return ErrTxClosed }\n"
            "  tx.rollback()\n"
            "  return nil\n"
            "}\n"
        )
        private = (
            "func (tx *Tx) rollback() {\n"
            "  if tx.db == nil { return }\n"
            "  if tx.writable { tx.db.freelist.rollback(tx.meta.txid) }\n"
            "  tx.close()\n"
            "}\n"
        )
        commit = (
            "func (tx *Tx) Commit() error {\n"
            "  if err := tx.write(); err != nil {\n"
            "    tx.rollback()\n"
            "    return err\n"
            "  }\n"
            "  return nil\n"
            "}\n"
        )
        evidence = {
            "mechanisms": [
                {
                    "entry": "Commit",
                    "entry_anchor": "tx.go:144",
                    "body_analysis": dossier.analyze_body(commit, "tx.go:144"),
                }
            ],
            "core_mechanisms": [
                {
                    "symbol": "Tx.Rollback",
                    "anchor": "tx.go:240",
                    "body_analysis": dossier.analyze_body(public, "tx.go:240"),
                },
                {
                    "symbol": "Tx.rollback",
                    "anchor": "tx.go:249",
                    "body_analysis": dossier.analyze_body(private, "tx.go:249"),
                },
            ],
        }
        labels = [label for label, _row in facts._mechanism_rows(evidence)]
        self.assertIn("Tx.Rollback", labels)
        self.assertIn("Tx.rollback", labels)
        fact = facts.facts(evidence)
        self.assertNotIn("只读事务回滚入口", fact["persistence_order"])
        self.assertIn("Tx.Rollback", fact["persistence_order"])
        self.assertIn("Tx.rollback", fact["persistence_order"])
        self.assertIn("条件 `err != nil` 下调用 `tx.rollback`", fact["failure_recovery"])

    def test_field_type_breakdown_comes_from_declared_types(self):
        facts = importlib.import_module("ingest.mechanism_facts")
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        fields = [
            {"name": f"Counter{i}", "type": "int", "anchor": f"m.go:{i + 2}"} for i in range(9)
        ] + [
            {"name": f"Elapsed{i}", "type": "time.Duration", "anchor": f"m.go:{i + 11}"}
            for i in range(3)
        ]
        evidence = {
            "units": [],
            "data_models": [{"name": "Metrics", "anchor": "m.go:1", "fields": fields}],
        }
        joined = "".join(facts.data_model_lines(evidence))
        self.assertIn("int 9 项", joined)
        self.assertIn("time.Duration 3 项", joined)
        self.assertNotIn("12 个计数器", joined)
        synthesis = fallbacks.synthesis_fallback(evidence)
        self.assertIn("int 9 项", synthesis)
        self.assertIn("time.Duration 3 项", synthesis)

    def test_nested_grow_failure_binds_rollback_to_error_condition(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        fallbacks = importlib.import_module("ingest.design_fallbacks")
        body = (
            "func (tx *Tx) Commit() error {\n"
            "  if tx.meta.pgid > opgid {\n"
            "    if err := tx.db.grow(int(tx.meta.pgid+1) * tx.db.pageSize); err != nil {\n"
            "      tx.rollback()\n"
            "      return err\n"
            "    }\n"
            "  }\n"
            "  return nil\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:100")
        sites, _nested = dossier.branch_sites(analysis)
        grow_site = next(
            site for site in sites if any(call["call"] == "tx.db.grow" for call in site["calls"])
        )
        self.assertEqual(grow_site["condition"], "tx.meta.pgid > opgid")
        self.assertEqual(grow_site["anchor"], "tx.go:101")
        self.assertEqual(grow_site["calls"][0]["anchor"], "tx.go:102")
        rollback_site = next(
            site for site in sites if any(call["call"] == "tx.rollback" for call in site["calls"])
        )
        self.assertEqual(rollback_site["condition"], "err != nil")
        self.assertEqual(rollback_site["anchor"], "tx.go:102")
        self.assertEqual(rollback_site["calls"][0]["anchor"], "tx.go:103")
        recovery = facts._recovery_lines("Commit", analysis)
        self.assertEqual(len(recovery), 1)
        self.assertIn("条件 `err != nil`", recovery[0])
        self.assertIn("tx.go:103", recovery[0])
        self.assertNotIn("pgid > opgid", recovery[0])
        paragraph = fallbacks.body_step_paragraph(analysis, label="Commit", anchor="tx.go:100")
        self.assertIn("`tx.db.grow`", paragraph)
        self.assertIn("`tx.rollback`", paragraph)
        self.assertIn("err != nil", paragraph)

    def test_receiver_and_root_assignment_facts_are_source_derived(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        facts = importlib.import_module("ingest.mechanism_facts")
        commit = (
            "func (tx *Tx) Commit() error {\n"
            "  // Free the old root bucket.\n"
            "  tx.meta.root.root = tx.root.root\n"
            "  return nil\n"
            "}\n"
        )
        close = (
            "func (tx *Tx) close() {\n"
            "  if tx.writable {\n"
            "    tx.db.stats.FreePageN = 1\n"
            "    tx.db.stats.TxStats.add(&tx.stats)\n"
            "  }\n"
            "}\n"
        )
        commit_analysis = dossier.analyze_body(commit, "tx.go:144")
        close_analysis = dossier.analyze_body(close, "tx.go:260")
        evidence = {
            "mechanisms": [
                {"entry": "Commit", "entry_anchor": "tx.go:144", "body_analysis": commit_analysis}
            ],
            "core_mechanisms": [
                {"symbol": "Tx.close", "anchor": "tx.go:260", "body_analysis": close_analysis}
            ],
        }
        fact = facts.facts(evidence)
        self.assertIn("tx.meta.root.root = tx.root.root", fact["state_changes"])
        self.assertNotIn("释放旧根桶", fact["state_changes"])
        branches = "；".join(facts._branch_lines("Tx.close", close_analysis))
        self.assertIn("tx.db.stats.TxStats.add", branches)
        self.assertIn("(&tx.stats)", branches)
        order = facts._ordered_steps(commit_analysis)
        self.assertTrue(any("tx.meta.root.root = tx.root.root" in item for item in order))


if __name__ == "__main__":
    unittest.main()
