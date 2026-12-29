#!/usr/bin/env python3
"""Causal mechanism notes and rationale grounding regressions."""

from __future__ import annotations

import importlib
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


class CausalNotesTest(unittest.TestCase):
    def setUp(self):
        _fixture.ensure_tools_path()
        self.rationale = importlib.import_module("ingest.design_rationale")

    def test_mechanism_design_notes_explain_order_rotation_and_channel_contract(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        body = (
            "func (tx *Tx) Commit() error {\n"
            "  // Rebalance nodes which have had deletions.\n"
            "  tx.rebalance()\n"
            "  tx.meta.root = tx.root\n"
            "  // Write dirty pages to disk.\n"
            "  if err := tx.write(); err != nil { tx.rollback(); return err }\n"
            "  if tx.strict {\n"
            "    ch := tx.Check()\n"
            "    err := <-ch\n"
            '    if err != nil { panic("check fail") }\n'
            "  }\n"
            "  // Write meta to disk.\n"
            "  if err := tx.writeMeta(); err != nil { tx.rollback(); return err }\n"
            "  tx.close()\n"
            "  return nil\n"
            "}\n"
        )
        check_body = (
            "func (tx *Tx) Check() <-chan error {\n"
            "  ch := make(chan error)\n"
            "  go tx.check(ch)\n"
            "  return ch\n"
            "}\n"
        )
        meta_write_body = (
            "func (m *meta) write(p *page) {\n"
            "  // Page id is either going to be 0 or 1 determined by the transaction ID.\n"
            "  p.id = pgid(m.txid % 2)\n"
            "}\n"
        )
        db_meta_body = (
            "func (db *DB) meta() *meta {\n"
            "  // We have to return the meta with the highest txid which doesn't fail validation.\n"
            "  if db.meta1.txid > db.meta0.txid { return db.meta1 }\n"
            "  return db.meta0\n"
            "}\n"
        )
        commit = {
            "entry": "Commit",
            "entry_anchor": "tx.go:10",
            "entry_body": body,
            "body_analysis": dossier.analyze_body(body, "tx.go:10"),
        }
        evidence = {
            "mechanisms": [commit],
            "core_mechanisms": [
                {
                    "symbol": "Tx.Check",
                    "anchor": "tx.go:67",
                    "entry_body": check_body,
                    "body_analysis": dossier.analyze_body(check_body, "tx.go:67"),
                }
            ],
            "source_notes": [
                {
                    "call": "meta.write",
                    "anchor": "db.go:10",
                    "body": meta_write_body,
                    "body_analysis": dossier.analyze_body(meta_write_body, "db.go:10"),
                },
                {
                    "call": "DB.meta",
                    "anchor": "db.go:20",
                    "body": db_meta_body,
                    "body_analysis": dossier.analyze_body(db_meta_body, "db.go:20"),
                },
            ],
        }
        joined = "\n".join(self.rationale.mechanism_design_notes(evidence))
        self.assertIn("写盘顺序", joined)
        self.assertIn("tx.write", joined)
        self.assertIn("tx.writeMeta", joined)
        self.assertIn("tx.meta.root", joined)
        self.assertIn("双 meta 页轮换", joined)
        self.assertIn("meta.write", joined)
        self.assertIn("p.id", joined)
        self.assertIn("highest txid", joined)
        self.assertIn("并发契约", joined)
        self.assertIn("<-chan error", joined)
        self.assertIn("go tx.check", joined)
        self.assertIn("panic", joined)

    def test_mechanism_notes_do_not_invent_meta_or_channel_claims(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        body = "func (x *Thing) Run() {\n  x.step()\n}\n"
        item = {
            "entry": "Run",
            "entry_anchor": "thing.go:1",
            "entry_body": body,
            "body_analysis": dossier.analyze_body(body, "thing.go:1"),
        }
        joined = "\n".join(
            self.rationale.mechanism_design_notes(
                {"mechanisms": [item], "core_mechanisms": [], "source_notes": []}
            )
        )
        self.assertNotIn("双 meta 页轮换", joined)
        self.assertNotIn("并发契约", joined)
        self.assertNotIn("写盘顺序", joined)

    def test_plain_rationale_is_a_constraint_note_not_a_fabricated_tradeoff(self):
        rationale = importlib.import_module("ingest.design_comment_rationale")
        points = rationale.tradeoff_points(
            [
                {
                    "kind": "comment",
                    "text": "Clear out page cache early.",
                    "rel": "x.go",
                    "line": 10,
                }
            ],
            limit=4,
        )
        self.assertEqual(len(points), 1)
        self.assertIn("约束注释", points[0])
        self.assertIn("Clear out page cache early.", points[0])
        self.assertNotIn("约束→取舍→代价", points[0])
        self.assertNotIn("取舍是", points[0])

    def test_rationale_first_sentence_keeps_an_abbreviation_inside_parentheses(self):
        text = "When isolating, copy the headers it set (e.g. Authorization) to the new store."
        self.assertEqual(self.rationale._first_sentence(text), text)

    def test_tradeoff_quote_balances_an_unbalanced_source_comment(self):
        comment = importlib.import_module("ingest.design_comment_rationale")
        points = comment.tradeoff_points(
            [
                {
                    "kind": "comment",
                    "text": "expand glob expressions, but not on Windows because Glob() lacks escaping due to separator)",
                    "rel": "x.go",
                    "line": 10,
                }
            ],
            limit=4,
        )
        self.assertEqual(len(points), 1)
        self.assertIn("separator", points[0])
        self.assertEqual(points[0].count("("), points[0].count(")"))

    def test_substantive_rationale_frames_source_sentences_verbatim(self):
        rationale = importlib.import_module("ingest.design_comment_rationale")
        text = (
            "It can be safely run concurrently on a writable transaction. However, this "
            "incurs a high cost for large databases and databases with a lot of subbuckets "
            "because of caching."
        )
        points = rationale.tradeoff_points(
            [{"kind": "comment", "text": text, "rel": "tx.go", "line": 372}], limit=4
        )
        self.assertEqual(len(points), 1)
        self.assertIn("取舍结论", points[0])
        self.assertIn("结论：写事务上可并发执行该检查", points[0])
        self.assertIn("理由：", points[0])
        self.assertIn("大库或子桶很多时会因缓存产生较高开销", points[0])
        self.assertNotIn("约束→取舍→代价", points[0])
        self.assertNotIn("However, this incurs a high cost", points[0])


class CausalContractQuoteTest(unittest.TestCase):
    def test_comment_claim_is_quoted_without_unsupported_contradiction(self):
        causal = importlib.import_module("ingest.design_causal")
        producer = (
            "func (tx *Tx) Check() <-chan error {\n"
            "  ch := make(chan error)\n"
            "  go tx.check(ch)\n"
            "  return ch\n"
            "}\n"
        )
        consumer = (
            "func (tx *Tx) Commit() error {\n"
            "  // If strict mode is enabled then perform a consistency check. Only the first consistency error is reported in the panic.\n"
            "  if tx.db.StrictMode {\n"
            "    ch := tx.Check()\n"
            "    var errs []string\n"
            "    for {\n"
            "      err, ok := <-ch\n"
            "      if !ok { break }\n"
            "      errs = append(errs, err.Error())\n"
            "    }\n"
            "    if len(errs) > 0 {\n"
            '      panic("check fail: " + strings.Join(errs, "\\n"))\n'
            "    }\n"
            "  }\n"
            "  return nil\n"
            "}\n"
        )
        evidence = {
            "core_mechanisms": [
                {"symbol": "Tx.Check", "anchor": "tx.go:377", "entry_body": producer}
            ],
            "mechanisms": [
                {"entry": "Commit", "entry_anchor": "tx.go:144", "entry_body": consumer}
            ],
        }
        note = causal.concurrency_contract_note(evidence)
        self.assertIn("注释写明", note)
        self.assertNotIn("注释称只报告首个错误", note)
        self.assertNotIn("注释与实际实现不一致", note)


if __name__ == "__main__":
    unittest.main()
