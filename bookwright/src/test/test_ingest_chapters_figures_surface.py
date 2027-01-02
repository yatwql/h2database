#!/usr/bin/env python3
"""Chapter architecture figures, book overview, classic design, and reader-surface tests."""

from __future__ import annotations

import importlib
import json
import unittest
from unittest import mock

import _fixture
from test_ingest_chapters_sections import SectionsCase, package

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

narrative_plan = importlib.import_module("ingest.narrative_plan")
narrative_figures = importlib.import_module("ingest.narrative_figures")
figurequality = importlib.import_module("lib.figurequality")


def figure_packages(lines: int = 120) -> dict:
    """A chapter with two packages, two types and a call path for diagram tests."""
    return {
        "org.example.cli": {
            "lines": lines,
            "files": 2,
            "summary": "命令行入口",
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
                }
            ],
        },
        "org.example.core": {
            "lines": lines * 2,
            "files": 3,
            "summary": "核心引擎",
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
        },
    }

    def test_cross_reference_titles_follow_rendered_spacing(self):
        self.assertEqual(
            self.body._cross_target([(1, "TLS 的核心实现"), (2, "Log 的核心实现")], 1),
            ("2", "Log的核心实现"),
        )


class ArchitectureFiguresInChapterTest(SectionsCase):
    def render(self, packages: dict) -> str:
        return self.chapters.render_chapter(
            {"file": "ch1-test.md", "source_lines": 300, "packages": packages}
        )

    def test_generated_chapter_carries_three_captioned_diagrams(self):
        text = self.render(figure_packages())
        for block in ("architecture-map", "data-model", "call-flow"):
            self.assertIn(f"<!-- generated:{block} -->", text)
        self.assertIn("**图 1-1: 标注模块分层与依赖方向**", text)
        self.assertIn("**图 1-2: 梳理核心类型与协作关系**", text)
        self.assertIn("主路径与条件分支**", text)
        for number in (1, 2, 3):
            self.assertIn(f"如图 1-{number} 所示", text)
        for fact in (
            "org.example.cli",
            "org.example.core",
            "Engine",
            "Command.run",
            "org/example/core/Engine.java:8",
            "──3──▶",
        ):
            self.assertIn(fact, text)
        self.assertNotIn("unknown", text)
        self.assertIn("<!-- 示意：", text)
        self.assertIn("<!-- 围栏 ch1:1-1 -->", text)

    def test_the_rendered_diagrams_are_deterministic(self):
        packages = figure_packages()
        self.assertEqual(self.render(packages), self.render(packages))

    def test_single_package_chapter_draws_inbound_dependency_and_internal_groups(self):
        packages = {
            "org.example": {
                **package(80, classes=2),
                "reverse_dependencies": ["org.example.cli"],
            }
        }
        text = self.render(packages)
        self.assertIn("org.example.cli ──入向──▶ org.example", text)
        self.assertNotIn("内部单元分组", text)
        self.assertNotIn("未记录到项目内跨包调用", text)

    def test_the_skeleton_offers_the_new_block_names(self):
        text = self.render(figure_packages())
        names = self.chapters.factblocks.blocks_from_skeleton(text)
        self.assertIn("architecture-map", names)
        self.assertIn("data-model", names)
        self.assertIn("call-flow", names)

    def test_refresh_facts_updates_diagrams_and_keeps_handwritten_prose(self):
        factblocks = _fixture.load_module(self.root, "factblocks")
        old = self.render(figure_packages(120))
        old = old.replace(
            "## 1.6 模块版图", "手写正文，刷新时一个字都不该动。\n\n## 1.6 模块版图", 1
        )
        fresh = self.render(figure_packages(240))
        result = factblocks.refresh_blocks(old, fresh)
        self.assertIsNotNone(result)
        refreshed, removed, added = result
        self.assertGreater(removed + added, 0)
        self.assertIn("手写正文，刷新时一个字都不该动。", refreshed)
        self.assertIn("240 行", refreshed)
        self.assertNotIn(
            "120 行", refreshed.split("generated:architecture-map")[1].split("/generated")[0]
        )
        self.assertIn("<!-- generated:call-flow -->", refreshed)


class BookOverviewSectionTest(SectionsCase):
    """The whole-book architecture overview rendered in the first chapter."""

    def overview(self, packages: dict | None = None) -> dict:
        base = packages or figure_packages()
        return {
            "first_chapter": "ch1-test.md",
            "package_count": len(base),
            "total_lines": sum(info["lines"] for info in base.values()),
            "total_files": sum(info["files"] for info in base.values()),
            "packages": {
                name: {
                    **info,
                    "role": "entry" if "cli" in name else "core",
                    "importance": 9.0 if "core" in name else 5.0,
                    "fan_in": 1 if "core" in name else 0,
                }
                for name, info in base.items()
            },
            "units": [
                {
                    "package": "org.example.core",
                    "name": "Engine",
                    "kind": "type",
                    "lines": 90,
                    "public_methods": 4,
                    "summary": "核心引擎",
                    "rel": "org/example/core/Engine.java",
                    "api": ["start"],
                    "api_lines": {"start": 8},
                    "importance": 12.0,
                    "chapter": 2,
                }
            ],
            "paths": [
                {
                    "package": "org.example.cli",
                    "entry": "Command.run",
                    "entry_rel": "org/example/cli/Command.java",
                    "entry_line": 3,
                    "sink": "Engine.start",
                    "sink_rel": "org/example/core/Engine.java",
                    "sink_line": 8,
                    "hops": 2,
                }
            ],
            "failure_count": 1,
            "invariant_count": 2,
            "failure_modes": {"panic": 1},
            "invariant_kinds": {"assert": 1, "comment": 1},
            "failure_examples": [
                {
                    "package": "org.example.core",
                    "rel": "org/example/core/Engine.java",
                    "line": 20,
                }
            ],
            "invariant_examples": [
                {
                    "package": "org.example.core",
                    "rel": "org/example/core/Engine.java",
                    "line": 22,
                }
            ],
        }

    def render(self, packages: dict | None = None, overview: dict | None = None) -> str:
        return self.chapters.render_chapter(
            {"file": "ch1-test.md", "source_lines": 300, "packages": packages or figure_packages()},
            overview=overview if overview is not None else self.overview(packages),
        )

    def test_first_chapter_renders_all_book_level_blocks(self):
        text = self.render()
        self.assertIn("## 1.11 全书架构总览", text)
        for block in (
            "overview-packages",
            "overview-architecture-map",
            "overview-data-model",
            "overview-call-flow",
            "overview-highlights",
        ):
            self.assertIn(f"<!-- generated:{block} -->", text)
        self.assertIn("**模块责任表**", text)
        self.assertIn("| `org.example.cli` | 入口层 |", text)
        self.assertIn("**架构要点**", text)
        self.assertIn("核心类型", text)
        self.assertIn("第2章", text)
        self.assertIn("不变量主题", text)
        self.assertIn("失败入口主题", text)

    def test_overview_figures_are_numbered_after_the_chapter_figures(self):
        text = self.render()
        self.assertIn("**图 1-4: 展示模块分层与包依赖关系**", text)
        self.assertIn("**图 1-5: 展示核心类型与调用协作关系**", text)
        self.assertIn("**图 1-6: 展示关键入口的调用路径**", text)
        self.assertIn("如图 1-4 所示，全书的 2 个源码包", text)
        self.assertIn("<!-- 示意：", text)
        self.assertIn("<!-- 围栏 ch1:1-4 -->", text)

    def test_overview_section_is_not_rendered_in_later_chapters(self):
        text = self.chapters.render_chapter(
            {
                "file": "ch2-test.md",
                "source_lines": 80,
                "packages": {"org.example.core": package(80)},
            },
            overview=self.overview(),
        )
        self.assertNotIn("全书架构总览", text)
        self.assertNotIn("overview-packages", text)

    def test_single_package_overview_shows_unit_groups_and_external_dependencies(self):
        packages = {
            "org.example": {
                **package(80, classes=2),
                "depends_on": {"java.util": 4},
            }
        }
        text = self.render(packages, overview=self.overview(packages))
        self.assertIn("全书架构总览", text)
        self.assertIn("内部单元分组", text)
        self.assertIn("外部依赖", text)
        self.assertIn("org.example ──4──▶ java.util", text)

    def test_empty_overview_renders_a_safe_sentence(self):
        packages = {"org.example": package(80)}
        empty = {
            "first_chapter": "ch1-test.md",
            "package_count": 0,
            "total_lines": 0,
            "total_files": 0,
            "packages": {},
            "units": [],
            "paths": [],
            "failure_count": 0,
            "invariant_count": 0,
        }
        text = self.render(packages, overview=empty)
        self.assertIn("全书暂无可汇总的源码包。", text)
        self.assertIn("<!-- generated:overview-packages -->", text)

    def test_marker_skeleton_offers_the_overview_and_design_blocks(self):
        text = self.render()
        names = self.chapters.factblocks.blocks_from_skeleton(text)
        for block in (
            "overview-packages",
            "overview-architecture-map",
            "overview-data-model",
            "overview-call-flow",
            "overview-highlights",
            "design-risks",
            "flows-evidence",
            "tradeoffs-evidence",
        ):
            self.assertIn(block, names)

    def test_refresh_facts_replaces_the_overview_blocks_only(self):
        factblocks = _fixture.load_module(self.root, "factblocks")
        old = self.render()
        old = old.replace("## 1.11 全书架构总览", "手写总览正文。\n\n## 1.11 全书架构总览", 1)
        changed = figure_packages(240)
        fresh = self.render(changed, overview=self.overview(changed))
        result = factblocks.refresh_blocks(old, fresh)
        self.assertIsNotNone(result)
        refreshed, removed, added = result
        self.assertGreater(removed + added, 0)
        self.assertIn("手写总览正文。", refreshed)
        body = refreshed.split("generated:overview-packages")[1].split("/generated")[0]
        self.assertIn("480", body)


class ClassicDesignSectionTest(SectionsCase):
    """Evidence-grounded classic-design analysis and risk points."""

    def packages(self, units: int = 2) -> dict:
        base = figure_packages()
        base["org.example.core"]["key_classes"] = [
            {
                "name": f"Engine{index}",
                "kind": "type",
                "lines": 90 - index * 10,
                "public_methods": 4,
                "summary": "核心引擎",
                "rel": f"org/example/core/Engine{index}.java",
                "api": ["start"],
                "api_lines": {"start": 8},
            }
            for index in range(units)
        ]
        base["org.example.core"]["failures"] = [
            {
                "type": "panic",
                "mode": "panic",
                "reason": "checksum mismatch",
                "rel": "org/example/core/Engine0.java",
                "line": 20,
            }
        ]
        base["org.example.core"]["invariants"] = [
            {
                "kind": "assert",
                "text": "count > 0",
                "rel": "org/example/core/Engine0.java",
                "line": 22,
            }
        ]
        base["org.example.core"]["paths"] = [
            {
                "entry": "Engine0.start",
                "entry_rel": "org/example/core/Engine0.java",
                "entry_line": 8,
                "sink": "Job.run",
                "sink_rel": "org/example/core/Job.java",
                "sink_line": 4,
                "hops": 3,
            },
            {
                "entry": "TestEngine.run",
                "entry_rel": "tests/EngineTest.java",
                "entry_line": 2,
                "sink": "Job.run",
                "sink_rel": "org/example/core/Job.java",
                "sink_line": 4,
                "hops": 1,
            },
        ]
        return base

    def render(self, packages: dict | None = None) -> str:
        return self.chapters.render_chapter(
            {
                "file": "ch1-test.md",
                "source_lines": 300,
                "packages": packages or self.packages(),
            }
        )

    def test_evidence_context_carries_units_paths_facts_and_roles(self):
        packages = self.packages()
        ordered = sorted(packages.items(), key=lambda kv: -kv[1]["lines"])
        evidence = self.body._evidence_context(packages, ordered)
        self.assertEqual(evidence["units"][0]["name"], "Engine0")
        self.assertEqual(evidence["units"][0]["anchor"], "org/example/core/Engine0.java:8")
        self.assertEqual(evidence["units"][0]["summary"], "核心引擎")
        self.assertEqual(evidence["units"][0]["rel"], "org/example/core/Engine0.java")
        self.assertEqual(evidence["units"][0]["api_lines"], {"start": 8})
        self.assertEqual(evidence["units"][0]["public_api"], 4)
        self.assertEqual(evidence["paths"][0]["entry"], "Engine0.start")
        self.assertEqual(evidence["paths"][0]["sink_anchor"], "org/example/core/Job.java:4")
        self.assertNotIn("TestEngine", json.dumps(evidence["paths"]))
        self.assertEqual(evidence["invariant_count"], 1)
        self.assertEqual(evidence["failure_count"], 1)
        self.assertEqual(evidence["failures"][0]["anchor"], "org/example/core/Engine0.java:20")
        roles = {row["name"]: row["role_label"] for row in evidence["packages"]}
        self.assertEqual(roles["org.example.cli"], "入口层")
        self.assertEqual(roles["org.example.core"], "基础层")
        self.assertIn("Engine0.start", evidence["symbols"])
        self.assertIn("org/example/core/Engine0.java:8", evidence["anchors"])

    def test_evidence_context_uses_the_configured_walkthrough_depth(self):
        packages = self.packages(units=8)
        ordered = sorted(packages.items(), key=lambda kv: -kv[1]["lines"])
        with mock.patch.object(self.body, "_generation", return_value={}):
            evidence = self.body._evidence_context(packages, ordered)
        self.assertEqual(len(evidence["units"]), 6)

    def test_evidence_paths_keep_distinct_routes_with_same_endpoints(self):
        packages = self.packages()
        base = {
            "entry": "Engine0.start",
            "entry_rel": "org/example/core/Engine0.java",
            "entry_line": 8,
            "sink": "Job.run",
            "sink_rel": "org/example/core/Job.java",
            "sink_line": 4,
            "hops": 2,
        }
        packages["org.example.core"]["paths"] = [
            {
                **base,
                "steps": [{"call": "Job.prepare", "rel": "org/example/core/Job.java", "line": 2}],
            },
            {
                **base,
                "steps": [{"call": "Job.flush", "rel": "org/example/core/Job.java", "line": 3}],
            },
        ]
        ordered = sorted(packages.items(), key=lambda kv: -kv[1]["lines"])
        evidence = self.body._evidence_context(packages, ordered)
        # the cli package path plus both core routes that share the same endpoints
        self.assertEqual(evidence["path_count"], 3)

    def test_evidence_context_attaches_source_excerpts_to_top_units(self):
        packages = self.packages()
        ordered = sorted(packages.items(), key=lambda kv: -kv[1]["lines"])
        with mock.patch.object(self.body, "_source_excerpt", return_value="class Engine0 {}"):
            evidence = self.body._evidence_context(packages, ordered)
        self.assertEqual(evidence["units"][0]["excerpt"], "class Engine0 {}")

    def test_deterministic_section_is_grounded_not_boilerplate(self):
        text = self.render()
        start = text.index("经典设计与风险要点")
        section = text[start:]
        self.assertIn("本章覆盖 2 个包", section)
        self.assertIn("Engine0", section)
        self.assertIn("org/example/core/Engine0.java:8", section)
        self.assertIn("Engine0.start", section)
        self.assertIn("org/example/core/Engine0.java:20", section)
        self.assertIn("checksum mismatch", section)
        self.assertIn("### 1.2.2 核心类型与证据坐标", section)
        self.assertIn("### 1.2.3 关键协作路径", section)
        self.assertIn("### 1.2.4 设计约束与风险要点", section)
        self.assertIn("<!-- generated:design-risks -->", section)

    def test_design_section_is_deterministic_and_does_not_call_the_model(self):
        with mock.patch.object(
            self.body, "prose", return_value="这是架构综述正文，引用 Engine0.start。"
        ) as draft:
            text = self.render()
        # The architecture section no longer asks the model: overview and flows narrate
        # the mechanism and a second rewrite only repeated the same facts.
        kinds = [call.args[0] for call in draft.call_args_list]
        # Overview (mechanism) and flows still ask the model; the architecture and
        # trade-off sections are deterministic now.
        self.assertNotIn("architecture", kinds)
        self.assertNotIn("tradeoffs", kinds)
        self.assertIn("经典设计与风险要点", text)
        self.assertIn("Engine0.start", text)

    def test_excerpt_block_reads_the_unit_file_and_first_api_line(self):
        unit = {"rel": "org/example/core/Engine0.java", "api_lines": {"start": 8}}
        with mock.patch.object(
            self.body.design_sections.design_excerpts,
            "capped_block",
            return_value="```java\n// Engine0.java:1-10\nclass Engine0 {}\n```",
        ) as block:
            lines = self.body.design_sections.excerpt_block(unit)
        block.assert_called_once_with("org/example/core/Engine0.java", 8)
        self.assertIn("// Engine0.java:1-10", "\n".join(lines))

    def test_source_excerpt_is_fenced_and_explained_when_available(self):
        block = ["```python", "// Engine0.java:8-10", "class Engine0:", "    pass", "```"]
        with mock.patch.object(self.body.design_sections, "excerpt_block", return_value=block):
            text = self.render()
        start = text.index("经典设计与风险要点")
        section = text[start:]
        self.assertIn("// Engine0.java:8-10", section)
        self.assertIn("以下摘录对应 `Engine0.java:8-10`", section)
        self.assertIn("`Engine0` 的定义处如下：", section)

    def test_section_numbers_stay_unique_and_sequential(self):
        import re

        text = self.render()
        numbers = re.findall(r"^## 1\.(\d+) ", text, flags=re.MULTILINE)
        self.assertEqual([int(n) for n in numbers], list(range(1, len(numbers) + 1)))


class ReaderSurfaceTemplateTest(SectionsCase):
    """Exercises, checklists and misconceptions follow the chapter's own facts."""

    def rich_package(self, name: str) -> dict:
        info = package(120, summary=f"{name} 的职责")
        info["key_classes"] = [
            {
                "name": name,
                "kind": "type",
                "lines": 90,
                "public_methods": 2,
                "summary": f"{name} 负责处理请求",
                "rel": f"org/example/{name}.java",
                "line": 5,
                "api": ["open", "close"],
                "api_lines": {"open": 10, "close": 20},
            },
            {
                "name": f"{name}State",
                "kind": "type",
                "lines": 20,
                "public_methods": 0,
                "summary": "",
                "rel": f"org/example/{name}State.java",
                "line": 3,
                "api": [],
                "api_lines": {},
            },
        ]
        info["failures"] = [
            {
                "type": "panic",
                "mode": "panic",
                "reason": f"{name} state is invalid",
                "rel": f"org/example/{name}.java",
                "line": 30,
            }
        ]
        info["invariants"] = [
            {
                "kind": "comment",
                "text": f"{name} must stay open",
                "rel": f"org/example/{name}.java",
                "line": 9,
            }
        ]
        info["paths"] = [
            {
                "entry": "open",
                "entry_rel": f"org/example/{name}.java",
                "entry_line": 10,
                "sink": "close",
                "sink_rel": f"org/example/{name}.java",
                "sink_line": 20,
                "hops": 2,
            }
        ]
        return info

    def test_checklist_does_not_demand_examples_when_both_records_are_empty(self):
        packages = {"org.example": package(80)}
        ctx = self.ctx(1, packages)
        ctx["cross"] = ("2", "核心")
        text = "\n".join(self.body._checklist_sections(1, packages, ctx, 4))
        self.assertNotIn("各举一例", text)
        self.assertIn("失败入口与不变量记录都为 0", text)

    def test_checklist_asks_only_for_the_evidence_that_exists(self):
        info = package(80)
        info["failures"] = [
            {
                "type": "panic",
                "mode": "panic",
                "reason": "bad state",
                "rel": "org/example/Widget0.java",
                "line": 12,
            }
        ]
        packages = {"org.example": info}
        ctx = self.ctx(3, packages)
        ctx["cross"] = ("2", "核心")
        text = "\n".join(self.body._checklist_sections(3, packages, ctx, 4))
        self.assertIn("失败路径附录", text)
        self.assertIn("不变量记录为空", text)
        self.assertNotIn("各举一例", text)

    def test_exercises_and_misconceptions_have_no_cross_chapter_template_lines(self):
        first = {"org.example.alpha": self.rich_package("Alpha")}
        second = {"org.example.beta": self.rich_package("Beta")}
        ex1 = [line for line in self.body.exercise_block(1, list(first.items())) if line.strip()]
        ex2 = [line for line in self.body.exercise_block(2, list(second.items())) if line.strip()]
        self.assertFalse(set(ex1) & set(ex2), (set(ex1) & set(ex2)))
        ctx1 = self.ctx(1, first)
        ctx2 = self.ctx(2, second)
        mis1 = [line for line in self.body._pitfalls_sections(1, ctx1, 1) if line.strip()]
        mis2 = [line for line in self.body._pitfalls_sections(2, ctx2, 2) if line.strip()]
        self.assertFalse(set(mis1) & set(mis2), (set(mis1) & set(mis2)))
        self.assertTrue(any("Alpha" in line for line in mis1))
        self.assertTrue(any("Beta" in line for line in mis2))

    def test_misconceptions_cite_failure_and_invariant_coordinates(self):
        packages = {"org.example.alpha": self.rich_package("Alpha")}
        ctx = self.ctx(1, packages)
        text = "\n".join(self.body._pitfalls_sections(1, ctx, 1))
        self.assertIn("第1章", text)
        self.assertTrue(
            "Alpha state is invalid" in text
            or "Alpha must stay open" in text
            or "AlphaState" in text
        )


class CombinedPathTotalTest(SectionsCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(
            self.chapters.CHAPTER_SPEC,
            {"ch2-test.md": [(3, "上半章"), (4, "下半章")]},
            clear=True,
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def chapter(self, packages: dict) -> dict:
        return {"file": "ch2-test.md", "source_lines": 400, "packages": packages}

    def test_path_totals_use_the_whole_chapter_outline_count(self):
        import re

        packages = {"org.example.a": package(300), "org.example.b": package(100)}
        for name, count in (("org.example.a", 2), ("org.example.b", 3)):
            packages[name]["paths"] = [
                {
                    "entry": f"Widget0.run{index}",
                    "entry_rel": "org/example/Widget0.java",
                    "entry_line": 8,
                    "sink": f"WidgetSink.step{index}",
                    "sink_rel": "org/example/WidgetSink.java",
                    "sink_line": 4,
                    "hops": 1,
                }
                for index in range(count)
            ]
        text = self.chapters.render_chapter(self.chapter(packages))
        totals = re.findall(r"共记录\s*(\d+)\s*条调用路径（其中可解析\s*(\d+)\s*条）", text)
        self.assertTrue(totals)
        self.assertEqual(set(totals), {("5", "5")})
        blocks = [
            part.split("<!-- /generated -->", 1)[0]
            for part in text.split("<!-- generated:paths -->")[1:]
        ]
        self.assertEqual(
            sorted(
                sum(1 for line in block.splitlines() if line.startswith("| `")) for block in blocks
            ),
            [2, 3],
        )


class MultiFileLayersTest(unittest.TestCase):
    def test_platform_adapter_file_and_edge_are_labeled_non_business(self):
        boxes = narrative_figures._render_internal_groups(
            [
                {
                    "label": "bolt_linux.go",
                    "lines": 10,
                    "platform_adapter": True,
                    "relations": "协作：入向 ← tx.go（3，平台适配，非业务协作）",
                }
            ],
            100,
            1,
        )
        box_text = "".join("".join(boxes).split())
        self.assertIn("平台适配文件（按目标平台后缀区分，非业务协作边）", box_text)
        edges = narrative_figures._render_file_edges(
            [
                {
                    "from": "tx.go",
                    "to": "bolt_linux.go",
                    "count": 3,
                    "entry": "write",
                    "call": "fdatasync",
                    "anchor": "tx.go:521",
                    "platform": True,
                }
            ],
            120,
        )
        edge_text = "".join("".join(edges).split())
        self.assertIn("平台适配文件，非业务协作边", edge_text)

    def test_multi_file_package_uses_file_blocks_and_caps_collaboration_edges(self):
        file_lines = {
            "tx.go": 300,
            "freelist.go": 250,
            "db.go": 240,
            "bucket.go": 200,
            "node.go": 150,
            "cursor.go": 100,
            "bolt_linux.go": 90,
            "errors.go": 70,
        }
        pairs = [
            ("tx.go", "Tx.Run", "freelist.go", "freelist.free"),
            ("tx.go", "Tx.Close", "freelist.go", "freelist.rollback"),
            ("tx.go", "Tx.Check", "freelist.go", "freelist.count"),
            ("tx.go", "Tx.Grow", "db.go", "DB.grow"),
            ("tx.go", "Tx.Page", "db.go", "DB.page"),
            ("tx.go", "Tx.Cursor", "bucket.go", "Bucket.Cursor"),
            ("tx.go", "Tx.Bucket", "bucket.go", "Bucket.Writable"),
            ("tx.go", "Tx.Sync", "bolt_linux.go", "fdatasync"),
            ("db.go", "removeTx", "tx.go", "TxStats.add"),
            ("cursor.go", "Cursor.First", "node.go", "node.root"),
        ]
        paths = [
            {
                "entry": entry,
                "entry_rel": source,
                "entry_line": 20 + index,
                "sink": sink,
                "sink_rel": target,
                "sink_line": 40 + index,
                "hops": 1,
                "steps": [
                    {
                        "call": sink,
                        "rel": source,
                        "line": 60 + index,
                        "decl_rel": target,
                        "decl_line": 40 + index,
                    }
                ],
            }
            for index, (source, entry, target, sink) in enumerate(pairs)
        ]
        info = {
            "path": ".",
            "files": len(file_lines),
            "lines": sum(file_lines.values()),
            "file_lines": file_lines,
            "selected_files": ["tx.go"],
            "paths": paths,
            "key_classes": [
                {
                    "name": "Tx",
                    "kind": "type",
                    "line": 10,
                    "rel": "tx.go",
                    "lines": 120,
                    "public_methods": 2,
                    "importance": 2.0,
                }
            ],
        }
        layers = next(
            row
            for row in narrative_plan.build_narrative_plan({"bolt": info})["diagrams"]
            if row["kind"] == "layers"
        )
        self.assertFalse(layers["single_file"])
        self.assertEqual(len(layers["internal_groups"]), len(file_lines) - 1)
        self.assertNotIn("errors.go", {group["label"] for group in layers["internal_groups"]})
        self.assertEqual(len(layers["file_edges"]), 5)
        self.assertEqual(layers["file_edge_total"], 6)
        self.assertEqual(
            (
                layers["file_edges"][0]["from"],
                layers["file_edges"][0]["to"],
                layers["file_edges"][0]["count"],
            ),
            ("tx.go", "freelist.go", 3),
        )
        fig = narrative_figures.architecture_figure({"bolt": info}, width=90)
        text = "\n".join(fig.ascii)
        self.assertEqual(
            (fig.title, fig.caption), ("系统地图与协作边界", "标注系统位置、协作方向与依赖边界")
        )
        self.assertNotIn("核心类型（tx.go", text)
        self.assertIn("源码文件方框（按行数降序节选 6 个）：", text)
        self.assertNotIn("无跨文件协作路径", text)
        self.assertNotIn("公开单元", text)
        self.assertNotIn("公开入口合计", text)
        self.assertNotIn("外部依赖（引用次数）", text)
        groups = {group["label"]: group for group in layers["internal_groups"]}
        self.assertEqual(
            groups["tx.go"]["relations"],
            "协作：出向 → freelist.go（3）、→ bucket.go（2）、→ db.go（2）、→ bolt_linux.go（1，平台适配，非业务协作）；入向 ← db.go（1）",
        )
        self.assertEqual(groups["freelist.go"]["relations"], "协作：入向 ← tx.go（3）")
        self.assertNotIn("另 1 条", text)
        self.assertIn(groups["freelist.go"]["relations"], text)
        self.assertIn("每向至多列 4", text)
        self.assertIn("tx.go ──3 条路径──▶ freelist.go", text)
        self.assertIn("另 1 组跨文件协作未列出（共 6 组）", text)
        self.assertIn("tx.go → bolt_linux.go", text)
        self.assertIn("平台适配，非业务协作", "".join(text.split()))
        self.assertIn("来自包内静态调用路径索引的聚合计数", "".join(text.split()))
        self.assertIn("仅统计跨文件调用路径", text)
        self.assertIn("不含同文件类型/字段边", text)
        self.assertIn("箭头由调用方指向被调方", text)
        flat = "".join(text.split())
        self.assertIn("方框行数为源码文件总行数", flat)
        self.assertIn("不等于图中核心类型卡片的单元实现行数", flat)
        self.assertIn("是跨文件调用路径聚合而非依赖边数", flat)
        self.assertIn("同一对文件可因不同调用而双向均有路径", flat)
        self.assertIn("不表示循环依赖", flat)
        self.assertLessEqual(
            max(sum(2 if ord(c) > 0x2E7F else 1 for c in line) for line in fig.ascii), 90
        )
        self.assertEqual(
            figurequality.diagram_block_violations(
                "ch1-test.md", text, "如图 1-1 所示，本章 1 个源码包按职责分层。", [], {}
            ),
            [],
        )

    def test_two_file_package_with_one_key_class_is_not_single_file(self):
        info = {
            "path": ".",
            "files": 2,
            "lines": 120,
            "paths": [],
            "key_classes": [
                {
                    "name": "Engine",
                    "kind": "type",
                    "line": 10,
                    "rel": "engine.go",
                    "lines": 90,
                    "public_methods": 3,
                    "importance": 3,
                }
            ],
        }
        layers = next(
            row
            for row in narrative_plan.build_narrative_plan({"core": info})["diagrams"]
            if row["kind"] == "layers"
        )
        self.assertFalse(layers["single_file"])
        text = "\n".join(narrative_figures.architecture_figure({"core": info}, width=90).ascii)
        self.assertNotIn("核心类型（engine.go", text)
        self.assertNotIn("无跨文件协作路径", text)
        self.assertNotIn("本章未展开其跨文件协作", text)

    def test_relation_row_splits_directions_and_counts_hidden_files(self):
        module = importlib.import_module("ingest.narrative_layers")
        edges = [{"from": "tx.go", "to": f"f{index}.go", "count": 10 - index} for index in range(5)]
        edges.append({"from": "db.go", "to": "tx.go", "count": 2})
        row = module._file_relation_row("tx.go", edges)
        self.assertTrue(row.startswith("协作：出向 "))
        self.assertIn("；入向 ← db.go", row)
        self.assertIn("另 1 个文件（→ f4.go）", row)
        self.assertNotIn("×", row)
        self.assertNotIn("另 1 条", row)


class EntryBehaviorCountTest(unittest.TestCase):
    def test_structure_card_reports_implementation_line_basis(self):
        info = {
            "path": ".",
            "files": 1,
            "lines": 120,
            "file_lines": {"tx.go": 120},
            "selected_files": ["tx.go"],
            "paths": [],
            "key_classes": [
                {
                    "name": "Tx",
                    "kind": "type",
                    "line": 10,
                    "rel": "tx.go",
                    "lines": 517,
                    "public_methods": 19,
                    "api": ["Commit"],
                    "importance": 2.0,
                }
            ],
        }
        structure = next(
            row
            for row in narrative_plan.build_narrative_plan({"bolt": info})["diagrams"]
            if row["kind"] == "structure"
        )
        node = next(item for item in structure["nodes"] if item["label"] == "Tx")
        self.assertTrue(node["detail"].startswith("实现行 517 行"))

    def test_core_entry_is_named_so_public_entry_counts_close(self):
        module = importlib.import_module("ingest.design_behavior")
        lead = module._behavior_lead("Tx", "Commit", 18)
        self.assertIn("其余公开入口行为见下", lead)
        self.assertIn("共 19 个公开入口", lead)
        self.assertIn("核心入口 `Tx.Commit`", lead)
        self.assertEqual(
            module._behavior_lead("", "", 3), "其余公开入口的行为边界如下（共 3 个）："
        )

    def test_tradeoff_failure_bullets_are_labelled_as_failure_entries(self):
        bullets = importlib.import_module("ingest.design_bullets")
        lines = bullets._tradeoff_bullets(
            {
                "chapter": 3,
                "packages": [],
                "units": [],
                "dependencies": [],
                "failures": [{"anchor": "tx.go:145"}],
            }
        )
        text = "\n".join(lines)
        self.assertIn("- **失败入口**：共 1 条", text)
        self.assertNotIn("- **失效后果**：", text)


class FlowBranchStepTest(unittest.TestCase):
    def test_flow_step_and_argument_anchors_follow_body_line_offsets(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [
                [
                    {"call": "Commit", "anchor": "tx.go:144"},
                    {"call": "tx.db.freelist.free", "anchor": "tx.go:999"},
                    {"call": "tx.allocate", "anchor": "tx.go:998"},
                ]
            ],
            "body_analysis": {
                "main": [
                    {"call": "tx.root.rebalance", "line": 12},
                    {"call": "tx.root.spill", "line": 19},
                    {"call": "tx.db.freelist.free", "line": 32},
                    {"call": "tx.db.page", "line": 32, "argument": True},
                    {"call": "tx.allocate", "line": 33},
                    {"call": "tx.db.freelist.size", "line": 33, "argument": True},
                ],
                "conditional": [],
                "conditions": [],
                "loops": [],
                "errors": [],
            },
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        main = {node["label"]: node for node in diagram["nodes"] if node["kind"] == "main"}
        self.assertEqual(
            {label: node["anchor"] for label, node in main.items()},
            {
                "tx.root.rebalance": "tx.go:156",
                "tx.root.spill": "tx.go:163",
                "tx.db.freelist.free": "tx.go:176",
                "tx.allocate": "tx.go:177",
            },
        )
        page = next(node for node in diagram["nodes"] if node["label"] == "tx.db.page")
        size = next(node for node in diagram["nodes"] if node["label"] == "tx.db.freelist.size")
        self.assertEqual(page["anchor"], "tx.go:176")
        self.assertEqual(page["for"], main["tx.db.freelist.free"]["id"])
        self.assertEqual(size["anchor"], "tx.go:177")
        self.assertEqual(size["for"], main["tx.allocate"]["id"])

    def test_flow_does_not_attach_argument_note_across_lines(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [],
            "entry_body": (
                "func (tx *Tx) Commit() {\n"
                "  tx.write()\n"
                "  tx.write(tx.db.page(tx.meta))\n"
                "  tx.close()\n"
                "}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        self.assertEqual(
            [node["label"] for node in diagram["nodes"] if node["kind"] == "main"],
            ["tx.write", "tx.close"],
        )
        self.assertFalse([node for node in diagram["nodes"] if node["kind"] == "argument"])

    def test_flow_branch_detail_names_the_main_step_it_follows(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [],
            "entry_body": (
                "func (tx *Tx) Commit() error {\n"
                "  if tx.db == nil {\n"
                "    return ErrTxClosed\n"
                "  }\n"
                "  tx.root.rebalance()\n"
                "  if err := tx.root.spill(); err != nil {\n"
                "    tx.rollback()\n"
                "    return err\n"
                "  }\n"
                "  tx.db.freelist.free(tx.meta.txid, tx.db.page(tx.meta.freelist))\n"
                "  p, err := tx.allocate((tx.db.freelist.size() / tx.db.pageSize) + 1)\n"
                "  if err != nil {\n"
                "    tx.rollback()\n"
                "    return err\n"
                "  }\n"
                "  tx.db.freelist.write(p)\n"
                "  tx.close()\n"
                "}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        branches = [node for node in diagram["nodes"] if node["kind"] == "conditional"]
        guard = next(node for node in branches if node["anchor"] == "tx.go:145")
        self.assertEqual(guard["category"], "entry-guard")
        self.assertNotIn("main_step", guard)
        self.assertNotIn("对应主干", guard["detail"])
        by_anchor = {
            node["anchor"]: node for node in branches if node.get("category") == "failure-branch"
        }
        spill_branch = by_anchor["tx.go:150"]
        allocate_branch = by_anchor["tx.go:156"]
        self.assertEqual(spill_branch["main_step"], 2)
        self.assertIn("对应主干第 2 步", spill_branch["detail"])
        self.assertEqual(allocate_branch["main_step"], 4)
        self.assertIn("对应主干第 4 步", allocate_branch["detail"])
        fig = narrative_figures._render_flow(diagram, 160)
        text = "\n".join(fig.ascii)
        self.assertIn("对应主干第 2 步", text)
        self.assertIn("对应主干第 4 步", text)
        self.assertIn("主干失败分支（离开主干）", text)
        self.assertNotIn("主干条件步骤（位于主干，条件执行）", text)

    def test_flow_places_condition_branch_between_main_steps(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [],
            "entry_body": (
                "func (tx *Tx) Commit() error {\n"
                "  tx.write()\n"
                "  if tx.flag {\n"
                "    tx.special()\n"
                "  }\n"
                "  if err := tx.sync(); err != nil {\n"
                "    return err\n"
                "  }\n"
                "  tx.close()\n"
                "}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        branches = [node for node in diagram["nodes"] if node["kind"] == "conditional"]
        condition = next(node for node in branches if node["category"] == "condition-branch")
        failure = next(node for node in branches if node["category"] == "failure-branch")
        self.assertIn("位于主干第 1 步与第 2 步之间", condition["detail"])
        self.assertNotIn("对应主干第 1 步", condition["detail"])
        self.assertIn("对应主干第 2 步", failure["detail"])
        fig = narrative_figures._render_flow(diagram, 160)
        text = "\n".join(fig.ascii)
        self.assertIn("主干条件步骤（位于主干，条件执行）", text)
        self.assertIn("主干失败分支（离开主干）", text)
        failure_part, condition_part = text.split("主干条件步骤（位于主干，条件执行）", 1)
        self.assertIn("tx.sync", failure_part)
        self.assertIn("tx.special", condition_part)
        self.assertNotIn("tx.special", failure_part)

    def test_flow_failure_inside_conditional_call_names_that_condition_branch(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [],
            "entry_body": (
                "func (tx *Tx) Commit() error {\n"
                "  tx.db.freelist.write(nil)\n"
                "  if tx.meta.pgid > opgid {\n"
                "    if err := tx.db.grow(1); err != nil {\n"
                "      tx.rollback()\n"
                "      return err\n"
                "    }\n"
                "  }\n"
                "  tx.write()\n"
                "}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        branches = [node for node in diagram["nodes"] if node["kind"] == "conditional"]
        grow = next(node for node in branches if node["label"] == "tx.db.grow")
        rollback = next(node for node in branches if node["label"] == "tx.rollback")
        self.assertEqual(grow["category"], "condition-branch")
        self.assertEqual(rollback["category"], "failure-branch")
        self.assertIn("对应主干条件分支 `tx.db.grow`", rollback["detail"])
        self.assertNotIn("对应主干第", rollback["detail"])
        self.assertNotIn("main_step", rollback)

    def test_flow_panic_exit_is_counted_apart_from_rollback_failure_branches(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:144",
            "path_count": 1,
            "chains": [],
            "entry_body": (
                "func (tx *Tx) Commit() error {\n"
                "  tx.write()\n"
                "  if err := tx.check(); err != nil {\n"
                "    tx.rollback()\n"
                "    return err\n"
                "  }\n"
                "  if len(errs) > 0 {\n"
                '    panic("check fail")\n'
                "  }\n"
                "}\n"
            ),
        }
        diagram = narrative_plan._flow_diagram(item)
        assert diagram is not None
        branches = [node for node in diagram["nodes"] if node["kind"] == "conditional"]
        panic = next(node for node in branches if node["category"] == "panic-branch")
        self.assertEqual(panic["label"], "len(errs) > 0")
        self.assertEqual(diagram["branch_counts"].get("panic-branch"), 1)
        fig = narrative_figures._render_flow(diagram, 160)
        text = "\n".join(fig.ascii)
        self.assertIn("主干 panic 出口（终止提交）", text)
        failure_part, panic_part = text.split("主干 panic 出口（终止提交）", 1)
        self.assertIn("主干失败分支（离开主干）", failure_part)
        self.assertIn("len(errs) > 0", panic_part)

    def test_evidence_row_lists_all_five_coordinates_without_misleading_suffix(self):
        anchors = [f"tx.go:{line}" for line in (144, 156, 176, 190, 221)]
        lines = narrative_figures._evidence_row({"evidence": anchors}, 200)
        text = "\n".join(lines)
        for anchor in anchors:
            self.assertIn(anchor, text)
        self.assertNotIn("等 5 处", text)


class FileEdgeSamplePathTest(unittest.TestCase):
    def test_sample_path_prefers_qualified_call_expression(self):
        module = importlib.import_module("ingest.narrative_figures")
        edges = [
            {
                "from": "tx.go",
                "to": "freelist.go",
                "count": 18,
                "entry": "Commit",
                "sink": "freelist.free",
                "call": "tx.db.freelist.free",
                "anchor": "tx.go:176",
            }
        ]
        text = "\n".join(module._render_file_edges(edges, 160))
        self.assertIn("Commit → tx.db.freelist.free", text)
        self.assertNotIn("→ freelist.free", text.replace("tx.db.freelist.free", ""))


if __name__ == "__main__":
    unittest.main()
