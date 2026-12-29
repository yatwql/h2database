#!/usr/bin/env python3
"""Generated fact sentences keep their condition, entry and coordinate when repeated."""

from __future__ import annotations

import importlib
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

mechanism_dossier = importlib.import_module("ingest.mechanism_dossier")
design_behavior = importlib.import_module("ingest.design_behavior")
design_fallbacks = importlib.import_module("ingest.design_fallbacks")
prose_format = importlib.import_module("lib._prose_format")
content_defects = importlib.import_module("lib.content_defects")


class FactSentenceCoordinateTest(unittest.TestCase):
    def _branch_paragraphs(self) -> tuple[str, str]:
        commit_body = (
            "func (tx *Tx) Commit() error {\n"
            '  if tx.managed { panic("managed") }\n'
            "  if tx.db == nil { return ErrTxClosed }\n"
            "  return nil\n"
            "}\n"
        )
        rollback_body = (
            "func (tx *Tx) Rollback() error {\n"
            "  if tx.db == nil { return ErrTxClosed }\n"
            "  if tx.writable { tx.close() }\n"
            "  return nil\n"
            "}\n"
        )
        commit = mechanism_dossier.analyze_body(commit_body, "tx.go:144")
        rollback = mechanism_dossier.analyze_body(rollback_body, "tx.go:240")
        return (
            design_fallbacks.body_step_paragraph(
                commit,
                label="Tx.Commit",
                anchor="tx.go:144",
                sinks="`freelist.free_count`、`freelist.allocate`",
            ),
            design_fallbacks.body_step_paragraph(
                rollback,
                label="Tx.Rollback",
                anchor="tx.go:240",
                sinks="`freelist.rollback`、`freelist.free_count`",
            ),
        )

    def test_same_branch_outcome_keeps_each_condition_coordinate(self) -> None:
        commit, rollback = self._branch_paragraphs()
        combined = (
            prose_format.split_sentences(commit) + "\n" + prose_format.split_sentences(rollback)
        )
        self.assertNotIn("该条件下", combined)
        self.assertIn("条件 `tx.db == nil` 成立时返回 `ErrTxClosed`", combined)
        self.assertIn("条件 `tx.db == nil`（见 `tx.go:241`）成立时返回 `ErrTxClosed`", combined)
        self.assertEqual(content_defects.repeated_fact_sentences(combined), 0)

    def test_shared_sink_stays_inside_its_mechanism_sentence(self) -> None:
        commit, rollback = self._branch_paragraphs()
        combined = (
            prose_format.split_sentences(commit) + "\n" + prose_format.split_sentences(rollback)
        )
        self.assertIn(
            "`Tx.Commit` 落点为 `freelist.free_count`（另及 `freelist.allocate`）", combined
        )
        self.assertIn(
            "`Tx.Rollback` 落点为 `freelist.rollback`（另及 `freelist.free_count`）", combined
        )
        self.assertNotIn("；另及", combined)
        self.assertEqual(content_defects.repeated_fact_sentences(combined), 0)

    def test_batch_assignment_pattern_expands_in_one_section_only(self) -> None:
        body = (
            "func (s *Stats) Sub(other *Stats) Stats {\n"
            "  diff.A = s.A - other.A\n"
            "  diff.B = s.B - other.B\n"
            "  diff.C = s.C - other.C\n"
            "  diff.D = s.D - other.D\n"
            "  diff.E = s.E - other.E\n"
            "  diff.F = s.F - other.F\n"
            "  return diff\n"
            "}\n"
        )
        analysis = mechanism_dossier.analyze_body(body, "s.go:1")
        summary = design_behavior._behavior_outcome(analysis, "Stats")
        facts = design_fallbacks.body_step_paragraph(analysis, label="Stats.Sub", anchor="s.go:1")
        combined = prose_format.split_sentences(summary + "。" + facts)
        self.assertNotIn("模式为", summary)
        self.assertIn("逐项求差", summary)
        self.assertIn("`s.go:2-7`", summary)
        self.assertEqual(combined.count("模式为"), 1)
        self.assertEqual(content_defects.repeated_fact_sentences(combined), 0)


class FactListSentenceSplitTest(unittest.TestCase):
    def test_field_model_lists_each_field_as_its_own_counted_sentence(self) -> None:
        fields = [
            {"name": f"Field{i}", "type": "int", "anchor": f"db.go:{50 + i}", "comment": ""}
            for i in range(7)
        ]
        evidence = {
            "chapter": 1,
            "packages": [
                {
                    "name": "demo",
                    "role_label": "基础层",
                    "internal_dependencies": 0,
                    "external_dependencies": 0,
                }
            ],
            "units": [
                {
                    "name": "DB",
                    "declaration_anchor": "db.go:45",
                    "anchor": "db.go:45",
                    "lines": 10,
                    "public_api": 2,
                    "kind": "type",
                    "fields": fields,
                }
            ],
            "paths": [],
            "invariants": [],
            "failures": [],
        }
        text = design_fallbacks.synthesis_fallback(evidence)
        sentences = prose_format.split_sentence_list(text)
        self.assertTrue(any("`Field0`: int（`db.go:50`）；" in piece for piece in sentences))
        self.assertIn("`Field5`: int（`db.go:55`）；", sentences)
        self.assertNotIn("`Field0`: int（`db.go:50`）、`Field1", text)

    def test_entry_facts_are_separate_sentences_with_signature_pair_intact(self) -> None:
        record = {
            "name": "DB.Batch",
            "coord": "db.go:660",
            "summary": "Batch calls fn as part of a batch.",
            "inputs": ["fn"],
            "outcome": "状态写入 3 处（`db.batch`），返回 `error`",
            "failures": "失败/边界：条件 `err != nil` 时返回 `err`（`db.go:682`）",
        }
        text = design_behavior._behavior_entry_text(record)
        sentences = prose_format.split_sentence_list(text)
        self.assertIn("参数 `fn`，状态写入 3 处（`db.batch`），返回 `error`；", sentences)
        self.assertIn("失败/边界：条件 `err != nil` 时返回 `err`（`db.go:682`）", sentences)
        self.assertIn("核心入口 `Tx.Commit`", design_behavior._behavior_lead("Tx", "Commit", 18))
        self.assertNotIn("）：", design_behavior._behavior_lead("Tx", "Commit", 18))
