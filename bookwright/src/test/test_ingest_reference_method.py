#!/usr/bin/env python3
"""Reference-calibrated, mechanism-first chapter generation and its fast checks."""

from __future__ import annotations

import re
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


def _packages() -> dict:
    return {
        "org.example.cli": {
            "lines": 120,
            "files": 2,
            "summary": "命令行入口",
            "role": "entry",
            "depends_on": {"org.example.core": 3},
            "key_classes": [
                {
                    "name": "Command",
                    "kind": "type",
                    "lines": 30,
                    "public_methods": 2,
                    "summary": "命令行入口",
                    "rel": "org/example/cli/Command.java",
                    "api": ["run"],
                    "api_lines": {"run": 3},
                }
            ],
            "paths": [
                {
                    "entry": "Command.run",
                    "entry_rel": "org/example/cli/Command.java",
                    "entry_line": 3,
                    "sink": "Engine.start",
                    "sink_rel": "org/example/core/Engine.java",
                    "sink_line": 8,
                    "hops": 2,
                    "steps": [
                        {
                            "call": "Engine.start",
                            "rel": "org/example/core/Engine.java",
                            "line": 8,
                        }
                    ],
                }
            ],
        },
        "org.example.core": {
            "lines": 240,
            "files": 3,
            "summary": "核心引擎",
            "role": "foundation",
            "depends_on": {},
            "key_classes": [
                {
                    "name": "Engine",
                    "kind": "type",
                    "lines": 90,
                    "public_methods": 4,
                    "summary": "核心引擎",
                    "rel": "org/example/core/Engine.java",
                    "api": ["start"],
                    "api_lines": {"start": 8},
                },
                {
                    "name": "Job",
                    "kind": "type",
                    "lines": 40,
                    "public_methods": 1,
                    "summary": "作业",
                    "rel": "org/example/core/Job.java",
                    "api": ["run"],
                    "api_lines": {"run": 4},
                },
            ],
            "paths": [
                {
                    "entry": "Engine.start",
                    "entry_rel": "org/example/core/Engine.java",
                    "entry_line": 8,
                    "sink": "Job.run",
                    "sink_rel": "org/example/core/Job.java",
                    "sink_line": 4,
                    "hops": 1,
                }
            ],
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
        },
    }


class ReferenceBriefTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.brief = _fixture.load_module(self.root, "reference_brief")
        self.body = _fixture.load_module(self.root, "chapter_body")

    def _brief(self) -> dict:
        packages = _packages()
        ordered = sorted(packages.items(), key=lambda kv: -int(kv[1]["lines"]))
        evidence = self.body._evidence_context(packages, ordered)
        return self.brief.build_brief(packages, ordered, evidence=evidence)

    def test_brief_prioritizes_mechanisms_data_structures_flows_and_risks(self):
        brief = self._brief()
        self.assertTrue(brief["mechanisms"])
        self.assertEqual(brief["mechanisms"][0]["entry"], "Command.run")
        self.assertEqual(brief["mechanisms"][0]["entry_anchor"], "org/example/cli/Command.java:3")
        self.assertTrue(brief["data_structures"])
        self.assertEqual(brief["data_structures"][0]["name"], "Engine")
        self.assertTrue(brief["key_flows"])
        anchors = {row["anchor"] for row in brief["risks"]}
        self.assertIn("org/example/core/Engine.java:22", anchors)
        self.assertIn("org/example/core/Engine.java:20", anchors)
        self.assertEqual(brief["risk_counts"], {"invariants": 1, "failures": 1})
        self.assertTrue(brief["designs"])
        self.assertTrue(brief["priorities"])

    def test_expected_chapter_structure_is_narrative_first_with_supporting_appendices(self):
        structure = self.brief.expected_sections(include_book_overview=True)
        roles = [row["role"] for row in structure]
        narrative = [row["role"] for row in structure if row["kind"] == "narrative"]
        self.assertEqual(
            narrative,
            ["mechanism_overview", "design", "flows", "tradeoffs", "deep_dive"],
        )
        self.assertLess(roles.index("deep_dive"), roles.index("module_map"))
        self.assertLess(roles.index("module_map"), roles.index("core_types"))
        self.assertLess(roles.index("core_types"), roles.index("api_coords"))
        self.assertLess(roles.index("api_coords"), roles.index("reading_path"))
        labels = [row["label"] for row in structure]
        for label in ("机制总览", "模块版图", "核心类型", "关键 API 与源码坐标", "阅读路径"):
            self.assertIn(label, labels)
        diagram_roles = {row["role"] for row in self.brief.diagram_types()}
        self.assertIn("mechanism_overview", diagram_roles)
        self.assertNotIn("module_map", diagram_roles)
        self.assertNotIn("core_types", diagram_roles)
        self.assertNotIn("reading_path", diagram_roles)

    def test_overview_narrative_cites_symbols_and_coordinates_without_boilerplate(self):
        brief = self._brief()
        text = "\n\n".join(self.brief.format_overview(1, "示例章", brief))
        for token in (
            "Command.run",
            "org/example/cli/Command.java:3",
            "Engine.start",
            "org/example/core/Engine.java:8",
            "org/example/core/Engine.java:20",
            "checksum mismatch",
        ):
            self.assertIn(token, text)
        self.assertNotIn("…", text)
        for banned in (
            "共同构成",
            "职责摘要与接口是理解",
            "设计取舍与风险集中在",
            "流程约束与失败点落在",
            "唯一",
            "最大",
            "之首",
        ):
            self.assertNotIn(banned, text)
        self.assertNotIn("共记录不变量", text)
        self.assertNotIn("本节先给出", text)


class MechanismFirstChapterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.chapters = _fixture.load_module(self.root, "chapters")

    def render(self) -> str:
        return self.chapters.render_chapter(
            {"file": "ch1-test.md", "source_lines": 360, "packages": _packages()}
        )

    def test_chapter_leads_with_mechanism_narrative_before_appendices(self):
        text = self.render()
        headings = re.findall(r"^## 1\.(\d+) (.+)$", text, flags=re.MULTILINE)
        self.assertEqual([int(n) for n, _title in headings], list(range(1, len(headings) + 1)))
        self.assertEqual(headings[0], ("1", "机制总览"))
        titles = [title for _n, title in headings]
        narrative_end = max(
            titles.index(label)
            for label in ("机制总览", "经典设计与风险要点", "关键流程与协作机制", "经典设计与权衡")
        )
        for appendix in ("模块版图", "核心类型", "关键 API 与源码坐标", "阅读路径"):
            self.assertGreater(titles.index(appendix), narrative_end)
        overview = text.split("## 1.1 机制总览", 1)[1].split("\n## ", 1)[0]
        for token in (
            "Command.run",
            "org/example/cli/Command.java:3",
            "Engine.start",
            "org/example/core/Engine.java:8",
            "count > 0",
            "checksum mismatch",
        ):
            self.assertIn(token, overview)
        self.assertGreater(len(overview), 600)

    def test_mechanism_sections_and_supporting_appendix_balance(self):
        text = self.render()
        quality = _fixture.load_module(self.root, "book_quality")
        narrative = quality.narrative_metrics(text)
        self.assertGreaterEqual(narrative["narrative_ratio"], 0.45)
        self.assertGreater(narrative["narrative_lines"], narrative["table_lines"])
        self.assertGreaterEqual(quality._mechanism_section_count(text), 4)
        for marker in ("flows-evidence", "tradeoffs-evidence", "design-risks"):
            self.assertIn(f"<!-- generated:{marker} -->", text)
        self.assertNotIn("职责一句话", text)
        self.assertNotIn("…", text)
        self.assertNotRegex(text, r"\{[a-z_]+\}")

    def test_deterministic_render_never_calls_the_model(self):
        with mock.patch("lib._llm.complete", side_effect=AssertionError("LLM must not run")):
            text = self.render()
        self.assertIn("## 1.1 机制总览", text)

    def test_mechanism_flow_uses_chains_and_keeps_quoted_source_text_intact(self):
        text = self.render()
        flows = text[text.index("关键流程与协作机制") : text.index("经典设计与权衡")]
        self.assertIn("源码解析路径样本为 `Command.run`", flows)
        self.assertIn("源码解析路径样本为 `Engine.start`", flows)
        self.assertIn("「count > 0」", text)
        self.assertIn("org/example/core/Engine.java:22", flows)
        self.assertIn("§1.2.1", flows)
        self.assertEqual(text.count("「"), text.count("」"))
        for placeholder in ("源码未提供职责摘要", "源码未给出职责注释", "源码没有给出职责注释"):
            self.assertNotIn(placeholder, text)

    def test_uncommented_unit_gets_grounded_declaration_facts_not_a_placeholder(self):
        packages = _packages()
        packages["org.example.core"]["key_classes"][0]["summary"] = ""
        packages["org.example.core"]["key_classes"][0].pop("api", None)
        text = self.chapters.render_chapter(
            {"file": "ch1-test.md", "source_lines": 360, "packages": packages}
        )
        self.assertIn("源码未附注释，按声明为", text)
        self.assertIn("Engine", text)

    def test_deterministic_chapter_quality_readings_pass_mechanism_floor(self):
        text = self.render()
        quality = _fixture.load_module(self.root, "book_quality")
        metrics = quality.narrative_metrics(text)
        self.assertGreaterEqual(metrics["narrative_ratio"], 0.45)
        self.assertGreaterEqual(quality._mechanism_section_count(text), 4)
        self.assertNotIn("…", text)
        self.assertNotRegex(text, r"\{\w+\}")
        sentences = quality._measured_sentences(text)
        keys = quality._duplicate_keys(sentences)
        repeated = sorted(key for key in set(keys) if keys.count(key) > 1)
        for key in repeated:
            self.assertLessEqual(
                keys.count(key),
                2,
                f"template sentence repeated more than twice: {key}",
            )

    def test_plan_evidence_exposes_the_reference_brief(self):
        plan = _fixture.load_module(self.root, "chapter_plan")
        evidence = plan._plan_evidence(_packages(), plan.source_model.SourceModel(_packages()))
        brief = evidence["reference_brief"]
        self.assertEqual(brief["priorities"][0]["focus"], "mechanism")
        self.assertIn("expected_sections", brief)
        self.assertIn("diagram_types", brief)
        self.assertTrue(
            any(row["role"] == "mechanism_overview" for row in brief["expected_sections"])
        )


class NarrativeQualityMetricTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.quality = _fixture.load_module(self.root, "book_quality")

    def test_narrative_metric_separates_structure_from_prose(self):
        text = (
            "# 标题\n\n"
            "## 1.1 机制总览\n\n"
            "这是一段解释机制的正文。\n\n"
            "| 列 | 值 |\n| --- | --- |\n| a | b |\n\n"
            "```text\n图块\n```\n"
        )
        metrics = self.quality.narrative_metrics(text)
        self.assertEqual(metrics["narrative_lines"], 1)
        self.assertEqual(metrics["table_lines"], 3)
        self.assertEqual(metrics["fence_lines"], 3)
        self.assertEqual(metrics["heading_lines"], 2)
        self.assertAlmostEqual(metrics["narrative_ratio"], round(1 / 9, 3), places=3)
        self.assertEqual(self.quality._mechanism_section_count(text), 1)

    def test_reviewer_readiness_reports_checks_and_problem_score(self):
        report = {
            "totals": {"narrative_ratio": 0.6, "mechanism_sections": 5},
            "per_file": {
                "ch1-test.md": {
                    "lines": 100,
                    "narrative_ratio": 0.6,
                    "mechanism_sections": 5,
                }
            },
        }
        with mock.patch.dict(
            self.quality._config.POLICY,
            {"quality": {"narrative_ratio_min": 0, "mechanism_sections_min": 0}},
        ):
            ready = self.quality.reviewer_readiness(report, [])
            blocked = self.quality.reviewer_readiness(report, ["chapter_coords: min 2"])
        self.assertTrue(ready["ready"])
        self.assertEqual(ready["score"], 100.0)
        self.assertTrue(ready["checks"]["narrative_ratio"])
        self.assertTrue(ready["checks"]["mechanism_sections"])
        self.assertFalse(blocked["ready"])
        self.assertLess(blocked["score"], ready["score"])


class AppendixPointerSectionRefTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.chapters = _fixture.load_module(self.root, "chapters")

    def _packages(self, *, with_paths: bool) -> dict:
        package = {
            "lines": 80,
            "files": 2,
            "summary": "示例包",
            "depends_on": {},
            "key_classes": [
                {
                    "name": "Widget0",
                    "lines": 20,
                    "public_methods": 1,
                    "summary": "示例类型",
                    "rel": "org/example/Widget0.java",
                    "api": ["run"],
                    "api_lines": {"run": 8},
                }
            ],
            "invariants": [
                {
                    "kind": "comment",
                    "text": "must stay positive",
                    "rel": "org/example/Widget0.java",
                    "line": 9,
                }
            ],
        }
        if with_paths:
            package["paths"] = [
                {
                    "entry": "run",
                    "entry_rel": "org/example/Widget0.java",
                    "entry_line": 3,
                    "sink": "Store.commit",
                    "sink_rel": "org/example/Store.java",
                    "sink_line": 9,
                    "hops": 2,
                }
            ]
        return {"org.example": package}

    def _render(self, *, with_paths: bool) -> str:
        return self.chapters.render_chapter(
            {
                "file": "ch1-test.md",
                "source_lines": 80,
                "packages": self._packages(with_paths=with_paths),
            }
        )

    def test_invariant_table_pointer_tracks_whether_the_path_table_exists(self):
        no_path_text = self._render(with_paths=False)
        path_text = self._render(with_paths=True)
        self.assertIn("§1.8.5 不变量表", no_path_text)
        self.assertNotIn("§1.8.6", no_path_text)
        self.assertIn("§1.8.6 不变量表", path_text)


if __name__ == "__main__":
    unittest.main()
