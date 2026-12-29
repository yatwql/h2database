#!/usr/bin/env python3
"""Rationale, coordinate-trim and step-dedupe tests split from longform sections."""

from __future__ import annotations

import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


class RationaleBulletTest(unittest.TestCase):
    def test_tradeoff_bullets_carry_comment_level_rationale_and_invariant_text(self):
        from ingest import design_bullets

        evidence = {
            "invariants": [
                {
                    "anchor": "tx.go:20",
                    "text": "IMPORTANT: You must commit or rollback transactions.",
                }
            ],
            "rationales": [
                {"anchor": "tx.go:174", "text": "This will overestimate the size of the freelist."}
            ],
        }
        joined = "\n".join(design_bullets._tradeoff_bullets(evidence))
        self.assertIn("tx.go:174", joined)
        self.assertIn("overestimate the size of the freelist", joined)
        self.assertNotIn("此处不再复述", joined)
        self.assertNotIn("约束与失败清单", joined)

    def test_tradeoff_bullets_emit_structured_design_events_and_constraints(self):
        from ingest import design_bullets, mechanism_dossier

        body = (
            "func (s *Store) Save() error {\n"
            "  // Write dirty pages to disk.\n"
            "  if err := s.flushPages(); err != nil { s.rollback(); return err }\n"
            "  // Write header to disk.\n"
            "  if err := s.flushHeader(); err != nil { s.rollback(); return err }\n"
            "  return nil\n"
            "}\n"
        )
        joined = "\n".join(
            design_bullets._tradeoff_bullets(
                {
                    "mechanisms": [
                        {
                            "entry": "Save",
                            "entry_anchor": "store.go:10",
                            "entry_body": body,
                            "body_analysis": mechanism_dossier.analyze_body(body, "store.go:10"),
                        }
                    ],
                    "invariants": [
                        {"anchor": "store.go:2", "text": "Pages must be flushed before the header."}
                    ],
                    "failures": [
                        {"anchor": "store.go:13", "reason": "flush failed", "type": "error"}
                    ],
                }
            )
        )
        self.assertIn("关键不变量", joined)
        self.assertIn("store.go:2", joined)
        self.assertIn("不变量表", joined)
        self.assertNotIn("Pages must be flushed before the header.", joined)
        self.assertIn("**失败入口**：共 1 条", joined)
        self.assertNotIn("**失效后果**：共 1 条", joined)
        self.assertNotIn("设计取舍", joined)

    def test_risk_and_tradeoff_bullets_do_not_repeat_pointer_or_template_clause(self):
        from ingest import design_bullets, reference_brief
        from lib import chapter_defects

        evidence = {
            "chapter": 3,
            "invariants": [
                {"anchor": "store.go:10", "text": "pages must flush before header"},
                {"anchor": "store.go:11", "text": "transaction must end"},
            ],
            "failures": [
                {"anchor": "store.go:20", "reason": "flush failed", "type": "error"},
            ],
        }
        overview = reference_brief._overview_risks(
            [
                {
                    "kind": "invariant",
                    "anchor": "store.go:10",
                    "text": "pages must flush before header",
                },
                {"kind": "failure", "anchor": "store.go:20", "text": "flush failed"},
            ],
            chapter=3,
        )
        risk = "\n".join(design_bullets._risk_bullets(evidence))
        tradeoff = "\n".join(design_bullets._tradeoff_bullets(evidence))
        combined = "\n".join([overview, risk, tradeoff])
        self.assertEqual(chapter_defects.repeated_pointer_clauses(combined), 0)
        self.assertNotIn("原文见 §", combined)
        self.assertIn("store.go:10", risk)
        self.assertIn("store.go:10", tradeoff)
        self.assertIn("§3.8.6", tradeoff)


class DraftCoordinateTrimTest(unittest.TestCase):
    def test_an_overview_draft_keeps_only_the_budgeted_coordinate_groups(self):
        from ingest import design_sections

        text = "总览。" + " ".join(f"（tx.go:{index}）" for index in range(40)) + "完。"
        trimmed = design_sections.trim_draft_coordinates(text, limit_groups=12)
        self.assertLessEqual(trimmed.count("（tx.go:"), 12)
        self.assertIn("总览。", trimmed)


class StepDedupeTest(unittest.TestCase):
    def test_a_repeated_step_chain_is_dropped_from_the_second_section(self):
        from ingest import design_sections

        ctx: dict = {}
        first = "提交先调用 tx.root.spill（tx.go:163），再调用 tx.write（tx.go:198）写出脏页。"
        second = (
            "提交先调用 tx.root.spill（tx.go:163），再调用 tx.write（tx.go:198）写出脏页。"
            "余下的收尾步骤说明了为什么页必须早于元页落盘的完整理由。"
        )
        self.assertEqual(design_sections.dedupe_step_sentences(ctx, first), first)
        kept = design_sections.dedupe_step_sentences(ctx, second)
        self.assertNotIn("tx.root.spill（tx.go:163）", kept)


if __name__ == "__main__":
    unittest.main()
