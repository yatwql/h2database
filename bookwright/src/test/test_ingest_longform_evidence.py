#!/usr/bin/env python3
"""Longform evidence carries mechanism dossier anchors and symbols into its tasks."""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


def _outline() -> dict:
    return {
        "chapters": [
            {
                "file": "ch1-test.md",
                "packages": {
                    "org.example": {
                        "lines": 240,
                        "files": 3,
                        "summary": "入口与核心引擎",
                        "depends_on": {},
                        "invariants": [
                            {
                                "kind": "assert",
                                "text": "count > 0",
                                "rel": "org/example/core/Engine.java",
                                "line": 22,
                            }
                        ],
                        "failures": [
                            {
                                "type": "panic",
                                "mode": "panic",
                                "reason": "checksum mismatch",
                                "rel": "org/example/core/Engine.java",
                                "line": 20,
                            }
                        ],
                        "paths": [
                            {
                                "entry": "Engine.start",
                                "entry_rel": "org/example/core/Engine.java",
                                "entry_line": 8,
                                "sink": "Job.run",
                                "sink_rel": "org/example/core/Job.java",
                                "sink_line": 4,
                                "hops": 2,
                                "broken_at": "",
                                "steps": [
                                    {
                                        "call": "Engine.allocate",
                                        "rel": "org/example/core/Alloc.java",
                                        "line": 15,
                                    }
                                ],
                            }
                        ],
                        "key_classes": [
                            {
                                "name": "Engine",
                                "kind": "type",
                                "public": True,
                                "lines": 90,
                                "summary": "核心引擎",
                                "public_methods": 4,
                                "rel": "org/example/core/Engine.java",
                                "api": ["start"],
                                "api_lines": {"start": 8},
                            }
                        ],
                    }
                },
                "missing_packages": [],
                "source_lines": 240,
                "invariant_words": ["assert"],
            }
        ]
    }


class LongformEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        state = os.path.join(self.root, "data", "state")
        os.makedirs(state, exist_ok=True)
        with open(os.path.join(state, "outline.json"), "w", encoding="utf-8") as fh:
            json.dump(_outline(), fh, ensure_ascii=False)
        self.mod = _fixture.load_module(self.root, "longform_evidence", sub="ingest")
        self.apply = _fixture.load_module(self.root, "longform_apply", sub="core")

    def test_mechanism_terms_collect_steps_chains_sinks_and_excerpts(self):
        anchors, symbols = self.mod._mechanism_terms(
            [
                {
                    "entry": "Commit",
                    "entry_anchor": "tx.go:144",
                    "entry_names": ["Commit", "rollback"],
                    "entries": [{"name": "rollback", "anchor": "tx.go:249"}],
                    "flow": [
                        {"call": "Commit", "anchor": "tx.go:144"},
                        {"call": "Tx.allocate", "anchor": "tx.go:457"},
                    ],
                    "chains": [
                        [{"call": "Tx.allocate", "anchor": "tx.go:457"}],
                        [{"call": "freelist.reindex", "anchor": "freelist.go:242"}],
                    ],
                    "sinks": [{"name": "freelist.allocate", "anchor": "freelist.go:67"}],
                    "invariants": [{"anchor": "tx.go:16"}],
                    "failures": [{"anchor": "tx.go:216"}],
                    "excerpts": [{"call": "writeMeta", "anchor": "tx.go:547"}],
                }
            ]
        )
        self.assertEqual(
            set(anchors),
            {
                "tx.go:144",
                "tx.go:249",
                "tx.go:457",
                "freelist.go:242",
                "freelist.go:67",
                "tx.go:16",
                "tx.go:216",
                "tx.go:547",
            },
        )
        self.assertEqual(
            set(symbols),
            {
                "Commit",
                "rollback",
                "Tx.allocate",
                "freelist.reindex",
                "freelist.allocate",
                "writeMeta",
            },
        )

    def test_draft_citing_a_mechanism_step_anchor_and_symbol_is_accepted(self):
        payload = self.mod.build_evidence("ch1-test.md")
        task = next(item for item in payload["tasks"] if item["kind"] == "flows")
        self.assertIn("org/example/core/Alloc.java:15", task["anchors"])
        self.assertIn("Engine.allocate", task["symbols"])
        draft = (
            "机制链由 Engine.start 经 Engine.allocate"
            "（org/example/core/Alloc.java:15）推进到 Job.run，"
            "落点坐标为 org/example/core/Job.java:4。"
        ) * 6
        self.assertEqual(self.apply._citation_problems(draft, task), [])
        self.assertEqual(self.apply._validate_draft({"draft": draft}, task), [])


if __name__ == "__main__":
    unittest.main()
