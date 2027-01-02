#!/usr/bin/env python3
"""Chapter-loop plateau progress and defect digest contract."""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

from ops import chapter_digest, chapter_supervisor  # noqa: E402


def _write(path: str, payload: object) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False)


class ChapterDigestTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = self.tmp.name

    def _summary(self, iteration: int, mean: float, defects: list[dict] | None = None) -> None:
        reviews = []
        if mean > 0:
            reviews = [
                {
                    "reviewer": 1,
                    "converted": mean,
                    "dimensions": {"architecture": 4, "coverage": 4},
                    "defects": defects or [],
                    "factual_errors": [],
                    "parsed": True,
                },
                {
                    "reviewer": 2,
                    "converted": mean,
                    "dimensions": {"architecture": 4, "coverage": 4},
                    "defects": [],
                    "factual_errors": [],
                    "parsed": True,
                },
            ]
        _write(
            os.path.join(self.out, f"iter-{iteration:02d}", "summary.json"),
            {
                "iteration": iteration,
                "passed": False,
                "scores": {"mean": mean, "median": mean, "factual_errors": 0},
                "reviews": reviews,
                "validation": {"ok": True, "problems": []},
                "gates": {"book_quality": {"returncode": 0}},
            },
        )

    def test_progress_tracks_best_and_no_improvement_streak(self):
        self._summary(1, 70.0)
        self._summary(2, 75.0)
        self._summary(3, 75.0)
        self._summary(4, 74.5)
        progress = chapter_digest.load_progress(self.out)
        self.assertEqual(progress["best_score"], 75.0)
        self.assertEqual(progress["best_iteration"], 2)
        self.assertEqual(progress["stall_streak"], 2)
        self.assertEqual(progress["last_iteration"], 4)

    def test_progress_counts_dimension_gain_and_focus_dimensions(self):
        base_dims = {
            "architecture": 4.0,
            "coverage": 4.0,
            "diagrams": 2.0,
            "traceability": 4.0,
            "depth": 4.0,
            "readability": 4.0,
            "boilerplate": 3.0,
        }
        better_dims = dict(base_dims, diagrams=3.0)
        progress = chapter_digest.update_progress({}, 1, {"mean": 75.0, "dimension_min": base_dims})
        self.assertEqual(
            chapter_digest.weak_dimensions({"dimension_min": base_dims}),
            ["diagrams", "boilerplate", "architecture"],
        )
        progress = chapter_digest.update_progress(
            progress, 2, {"mean": 74.8, "dimension_min": better_dims}
        )
        self.assertEqual(progress["stall_streak"], 0)
        self.assertEqual(progress["best_score"], 75.0)
        self.assertEqual(progress["best_dimensions"]["diagrams"], 3.0)
        self.assertEqual(
            chapter_digest.weak_dimensions({"dimension_min": better_dims}),
            ["boilerplate", "diagrams", "architecture"],
        )
        progress = chapter_digest.update_progress(
            progress, 3, {"mean": 74.8, "dimension_min": better_dims}
        )
        self.assertEqual(progress["stall_streak"], 1)

    def test_digest_focus_falls_back_to_best_dimensions_when_latest_is_zero(self):
        base_dims = {
            "architecture": 4.0,
            "coverage": 4.0,
            "diagrams": 2.0,
            "traceability": 4.0,
            "depth": 4.0,
            "readability": 4.0,
            "boilerplate": 3.0,
        }
        progress = chapter_digest.update_progress({}, 1, {"mean": 78.0, "dimension_min": base_dims})
        zero = dict.fromkeys(base_dims, 0.0)
        ctx = {
            "out_dir": self.out,
            "chapter_file": "ch1-test.md",
            "args": argparse.Namespace(
                book="books/demo",
                chapter="ch1-test.md",
                stall_patience=1,
            ),
        }
        paths = chapter_digest.write_digest(ctx, 2, {"mean": 0.0, "dimension_min": zero}, progress)
        payload = json.load(open(paths["json"], encoding="utf-8"))
        self.assertEqual(payload["focus_dimensions"][:2], ["diagrams", "boilerplate"])
        self.assertNotEqual(payload["focus_dimensions"][0], "architecture")

    def test_write_digest_classifies_defects_and_names_best_sample(self):
        defects = [
            {
                "severity": "medium",
                "dimension": "diagrams",
                "evidence": "图 1-1 计数不一致",
                "issue": "图示缺陷",
                "fix": "同源计数",
            },
            {
                "severity": "low",
                "dimension": "depth",
                "evidence": "§1.2 缺少取舍",
                "issue": "深度不足",
                "fix": "补取舍",
            },
        ]
        self._summary(1, 72.0, defects)
        self._summary(2, 72.0)
        ctx = {
            "out_dir": self.out,
            "chapter_file": "ch1-test.md",
            "args": argparse.Namespace(
                book="books/demo",
                chapter="ch1-test.md",
                stall_patience=1,
            ),
            "totals": {"calls": 3, "cost_display": 1.0},
        }
        progress = chapter_digest.load_progress(self.out)
        paths = chapter_digest.write_digest(ctx, 2, {"mean": 72.0}, progress)
        self.assertTrue(os.path.isfile(paths["json"]))
        self.assertTrue(os.path.isfile(paths["markdown"]))
        payload = json.load(open(paths["json"], encoding="utf-8"))
        self.assertEqual(payload["best"]["iteration"], 1)
        self.assertIn("focus_dimensions", payload)
        surfaces = {row["dimension"]: row["surface"] for row in payload["defects"]}
        self.assertEqual(surfaces, {"diagrams": "pipeline", "depth": "llm"})
        self.assertIn("--stall-patience", payload["agent_entry"]["resume_command"])
        self.assertIn("iter-01", payload["agent_entry"]["best_sample"]["chapter"])
        markdown = open(paths["markdown"], encoding="utf-8").read()
        self.assertIn("图示缺陷", markdown)
        self.assertIn("Agent 介入", markdown)
        prompt = chapter_supervisor.agent_prompt(self.out)
        self.assertIn("defect_digest.json", prompt)
        self.assertIn("最多可开 5 个互不重叠", prompt)
        self.assertIn("iter-01", prompt)


if __name__ == "__main__":
    unittest.main()
