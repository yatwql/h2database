#!/usr/bin/env python3
"""Design-choice paragraph tests split from longform sections."""

from __future__ import annotations

import importlib
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


class DesignChoiceTest(unittest.TestCase):
    def setUp(self):
        _fixture.ensure_tools_path()
        self.rationale = importlib.import_module("ingest.design_rationale")
        self.fallbacks = importlib.import_module("ingest.design_fallbacks")

    def _design_event_evidence(self) -> dict:
        dossier = importlib.import_module("ingest.mechanism_dossier")
        save_body = (
            "func (s *Store) Save() error {\n"
            "  // Write dirty pages to disk.\n"
            "  if err := s.flushPages(); err != nil { s.rollback(); return err }\n"
            "  // Write header to disk.\n"
            "  if err := s.flushHeader(); err != nil { s.rollback(); return err }\n"
            "  s.close()\n"
            "  // Execute commit handlers now that the locks have been removed.\n"
            "  for _, fn := range s.callbacks { fn() }\n"
            "  return nil\n"
            "}\n"
        )
        init_body = (
            "func (s *Store) init(db *Backing) {\n"
            "  // Copy the header since it can be changed by the writer.\n"
            "  db.header().copy(s.header)\n"
            "}\n"
        )
        close_body = (
            "func (s *Store) close() {\n"
            "  if s.writable {\n"
            "    // Remove transaction ref & writer lock.\n"
            "    s.db.rwlock.Unlock()\n"
            "  }\n"
            "}\n"
        )
        remove_body = "func (b *Backing) remove(s *Store) {\n  b.mmaplock.RUnlock()\n}\n"
        header_write = (
            "func (m *header) write(p *page) {\n"
            "  // Page id is either going to be 0 or 1 determined by the transaction ID.\n"
            "  p.id = pgid(m.txid % 2)\n"
            "}\n"
        )
        header_read = (
            "func (s *Store) header() *header {\n"
            "  // We have to return the header with the highest txid which doesn't fail validation.\n"
            "  if s.header1.txid > s.header0.txid { return s.header1 }\n"
            "  if err := s.header0.validate(); err == nil { return s.header0 }\n"
            "  return s.header1\n"
            "}\n"
        )
        return {
            "mechanisms": [
                {
                    "entry": "Save",
                    "entry_anchor": "store.go:10",
                    "entry_body": save_body,
                    "body_analysis": dossier.analyze_body(save_body, "store.go:10"),
                }
            ],
            "core_mechanisms": [
                {
                    "symbol": "Store.init",
                    "anchor": "store.go:1",
                    "entry_body": init_body,
                    "body_analysis": dossier.analyze_body(init_body, "store.go:1"),
                },
                {
                    "symbol": "Store.close",
                    "anchor": "store.go:30",
                    "entry_body": close_body,
                    "body_analysis": dossier.analyze_body(close_body, "store.go:30"),
                },
                {
                    "symbol": "Backing.remove",
                    "anchor": "back.go:20",
                    "entry_body": remove_body,
                    "body_analysis": dossier.analyze_body(remove_body, "back.go:20"),
                },
            ],
            "source_notes": [
                {
                    "call": "header.write",
                    "anchor": "head.go:5",
                    "body": header_write,
                    "body_analysis": dossier.analyze_body(header_write, "head.go:5"),
                },
                {
                    "call": "Store.header",
                    "anchor": "store.go:50",
                    "body": header_read,
                    "body_analysis": dossier.analyze_body(header_read, "store.go:50"),
                },
            ],
        }

    def test_design_choice_paragraphs_cover_write_order_meta_copy_rollback_lock_and_callback(self):
        evidence = self._design_event_evidence()
        notes = self.rationale.mechanism_design_notes(evidence)
        narrative = self.fallbacks.tradeoffs_fallback(evidence)
        expected = {
            "写盘顺序": ("崩溃", "s.flushPages", "s.flushHeader", "store.go:12", "store.go:14"),
            "双 meta 页轮换": ("txid", "highest txid", "validate", "head.go:7", "store.go:51"),
            "初始化边界": ("Copy the header", "写者", "独立视图", "store.go:3"),
            "回滚": ("半完成状态", "s.rollback", "store.go:12"),
            "锁契约": ("后续写事务", "mmap 重映射", "阻塞", "rwlock.Unlock", "mmaplock.RUnlock"),
            "回调时机": ("s.close", "之后执行", "锁已释放", "s.callbacks"),
        }
        for lead, tokens in expected.items():
            paragraph = next(note for note in notes if lead in note)
            for label in ("要解决的是", "做法是", "必须满足的不变量", "否则", "坐标："):
                self.assertIn(label, paragraph)
            for token in tokens:
                self.assertIn(token, paragraph)
            self.assertIn(paragraph, narrative)

    def test_design_facts_stay_full_once_and_other_sections_point_with_coordinates(self):
        evidence = self._design_event_evidence()
        evidence["chapter"] = 3
        evidence["invariants"] = [
            {
                "kind": "comment",
                "text": "IMPORTANT: You must commit or rollback transactions.",
                "anchor": "store.go:40",
            }
        ]
        evidence["failures"] = [
            {"type": "error", "reason": "flush failed", "anchor": "store.go:13"}
        ]
        synthesis = self.fallbacks.synthesis_fallback(evidence)
        flows = self.fallbacks.flows_fallback(evidence)
        tradeoffs = self.fallbacks.tradeoffs_fallback(evidence)
        combined = "\n\n".join([synthesis, flows, tradeoffs])
        self.assertEqual(combined.count("写盘顺序：要解决的是"), 1)
        self.assertEqual(combined.count("双 meta 页轮换：要解决的是"), 1)
        self.assertEqual(combined.count("锁契约：要解决的是"), 1)
        self.assertIn("写盘顺序：要解决的是", tradeoffs)
        self.assertIn("§3.4.1", flows)
        self.assertIn("store.go:12", flows)
        self.assertIn("store.go:14", flows)
        self.assertEqual(combined.count("IMPORTANT: You must commit or rollback transactions"), 1)
        self.assertIn("store.go:40", flows)
        self.assertIn("§3.2.1", flows)
        self.assertIn("§3.8.6", flows)
        self.assertIn("store.go:40", tradeoffs)
        self.assertNotIn("「flush failed」", flows)
        self.assertIn("store.go:13", flows)


class LifecycleFieldResponsibilityTest(unittest.TestCase):
    def setUp(self):
        _fixture.ensure_tools_path()
        self.rationale = importlib.import_module("ingest.design_rationale")

    def test_non_page_map_field_is_not_called_a_dirty_page_cache(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        rationale = importlib.import_module("ingest.design_rationale")
        evidence = {
            "data_models": [
                {
                    "name": "Store",
                    "fields": [
                        {
                            "name": "buckets",
                            "type": "map[string]*Bucket",
                            "comment": "cache of sub-buckets",
                            "anchor": "store.go:12",
                        }
                    ],
                }
            ],
            "core_mechanisms": [
                {
                    "symbol": "Store.get",
                    "anchor": "store.go:20",
                    "body_analysis": dossier.analyze_body(
                        "func (s *Store) get(k string) *Bucket {\n  if s.buckets != nil { return s.buckets[k] }\n  return nil\n}\n",
                        "store.go:20",
                    ),
                }
            ],
        }
        notes = "\n".join(rationale.lifecycle_and_read_path_notes(evidence))
        self.assertNotIn("脏页缓存", notes)

    def test_help_only_branch_is_not_error_cleanup(self):
        item = {
            "entry": "Run",
            "entry_anchor": "main.go:89",
            "body_analysis": {
                "errors": [
                    {
                        "condition": "*help",
                        "text": "fmt.Fprintln(cmd.Stderr, cmd.Usage()); return ErrUsage",
                        "recovery": [
                            {"call": "fmt.Fprintln", "anchor": "main.go:170"},
                            {"call": "cmd.Usage", "anchor": "main.go:170"},
                        ],
                    }
                ]
            },
        }
        self.assertEqual(self.rationale.failure_motivation(item), "")
        self.assertEqual(self.rationale.tradeoff_motivation(item), "")

    def test_non_flag_field_is_not_a_managed_marker_or_dirty_cache(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        evidence = {
            "data_models": [
                {
                    "name": "Cursor",
                    "fields": [
                        {"name": "bucket", "type": "*Bucket", "anchor": "cursor.go:20"},
                        {
                            "name": "ids",
                            "type": "[]pgid",
                            "comment": "all free and available free page ids",
                            "anchor": "freelist.go:12",
                        },
                    ],
                }
            ],
            "core_mechanisms": [
                {
                    "symbol": "Cursor.seek",
                    "anchor": "cursor.go:359",
                    "body_analysis": dossier.analyze_body(
                        'func (c *Cursor) seek(seg, idx int) { _assert(c.bucket.tx.db != nil, "tx closed") }\n',
                        "cursor.go:359",
                    ),
                },
                {
                    "symbol": "Freelist.write",
                    "anchor": "freelist.go:191",
                    "body_analysis": dossier.analyze_body(
                        "func (f *Freelist) write() { if f.ids != nil { f.count() } }\n",
                        "freelist.go:191",
                    ),
                },
            ],
        }
        notes = "\n".join(self.rationale.lifecycle_and_read_path_notes(evidence))
        self.assertNotIn("受管标记", notes)
        self.assertNotIn("脏页缓存", notes)
