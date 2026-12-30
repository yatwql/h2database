#!/usr/bin/env python3
"""Longform evidence-grounded sections: flows/collaboration and classic-design trade-offs."""

from __future__ import annotations

import importlib
import os
import re
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


def figure_packages() -> dict:
    """A chapter with two packages, two types and call paths for longform tests."""
    return {
        "org.example.cli": {
            "lines": 120,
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
            "lines": 240,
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


class LongformSectionsTest(unittest.TestCase):
    """Flows/collaboration and classic-design trade-off sections."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.chapters = _fixture.load_module(self.root, "chapters")
        self.body = self.chapters.chapter_body

    def packages(self) -> dict:
        base = figure_packages()
        base["org.example.core"]["failures"] = [
            {
                "type": "panic",
                "mode": "panic",
                "reason": "checksum mismatch",
                "rel": "org/example/core/Engine.java",
                "line": 20,
            }
        ]
        base["org.example.core"]["invariants"] = [
            {
                "kind": "assert",
                "text": "count > 0",
                "rel": "org/example/core/Engine.java",
                "line": 22,
            }
        ]
        return base

    def render(self, packages: dict | None = None) -> str:
        return self.chapters.render_chapter(
            {
                "file": "ch1-test.md",
                "source_lines": 300,
                "packages": self.packages() if packages is None else packages,
            }
        )

    def test_deterministic_flows_and_tradeoffs_sections_are_grounded(self):
        text = self.render()
        start = text.index("关键流程与协作机制")
        flow_text = text[start : text.index("经典设计与权衡", start)]
        trade_tail = text[text.index("经典设计与权衡") :]
        self.assertIn("本节沿 2 条代表性生产调用路径", flow_text)
        self.assertIn("本章选取 2 条代表性生产调用路径", flow_text)
        self.assertIn("`Command.run`", flow_text)
        self.assertIn("org/example/cli/Command.java:3", flow_text)
        self.assertIn("`Engine.start`", flow_text)
        self.assertIn("org/example/core/Engine.java:8", flow_text)
        self.assertIn("`org.example.cli` → `org.example.core`", flow_text)
        self.assertIn("基础层", flow_text)
        self.assertNotIn("不变量共 1 条", flow_text)
        self.assertIn("不变量示例", flow_text)
        self.assertIn("org/example/core/Engine.java:22", flow_text)
        self.assertIn("§1.2.1", flow_text)
        self.assertIn("§1.8.6", flow_text)
        self.assertIn("**代表性调用路径**", flow_text)
        self.assertIn("**依赖协作关系**", flow_text)
        self.assertIn("**流程约束与失败点**", flow_text)
        self.assertIn("<!-- generated:flows-evidence -->", flow_text)
        self.assertIn("### 1.4.2 权衡与约束要点", trade_tail)
        self.assertNotIn("核心设计证据", trade_tail)
        self.assertIn("<!-- generated:tradeoffs-evidence -->", trade_tail)
        self.assertIn("`Engine`", trade_tail)
        self.assertIn("org/example/core/Engine.java:8", trade_tail)
        self.assertNotIn("调用关联见类型协作图", trade_tail)
        self.assertIn("checksum mismatch", trade_tail)
        self.assertLess(start, text.index("经典设计与权衡"))
        self.assertLess(
            text.index("## 1.2 经典设计与风险要点"), text.index("## 1.3 关键流程与协作机制")
        )

    def test_tradeoff_bullets_keep_choice_and_cost_across_chapters(self):
        rationale = importlib.import_module("ingest.design_comment_rationale")
        dedupe = importlib.import_module("lib._prose_dedupe")
        quotes = [
            "Ignore if there is not a materialized root node.",
            "Ignore if the page does not have enough nodes.",
        ]
        lines = [
            (
                f"- **约束→取舍→代价**（`x.go:{index}`）："
                f"源码注释写明「{quote}」。" + rationale._rationale_frame(quote, f"x.go:{index}")
            )
            for index, quote in enumerate(quotes, start=1)
        ]
        seen: set[str] = set()
        rendered = ["\n".join(dedupe.dedupe_markdown_lines([line], seen=seen)) for line in lines]
        for text in rendered:
            self.assertIn("取舍", text)
            self.assertIn("代价", text)

    def test_shared_package_dependencies_are_not_relisted_in_later_chapters(self):
        packages = self.packages()
        chapters_packages = {
            "ch1-test.md": ["org.example.cli", "org.example.core"],
            "ch2-test.md": ["org.example.cli", "org.example.core"],
        }
        numbering = {"ch1-test.md": [1], "ch2-test.md": [2]}
        config = self.body.design_sections._config
        seen: set[str] = set()
        with (
            mock.patch.object(config, "chapter_packages", return_value=chapters_packages),
            mock.patch.object(config, "chapter_numbering", return_value=numbering),
        ):
            first = self.chapters.render_chapter(
                {"file": "ch1-test.md", "source_lines": 300, "packages": packages}, seen=seen
            )
            second = self.chapters.render_chapter(
                {"file": "ch2-test.md", "source_lines": 300, "packages": packages}, seen=seen
            )
        self.assertIn("第1章记录的包级依赖共 1 条，以下为引用次数最高的 1 条：", first)
        self.assertIn("`org.example.cli` → `org.example.core`", first)
        flow = second[second.index("关键流程与协作机制") : second.index("经典设计与权衡")]
        self.assertIn("**依赖协作关系**", flow)
        self.assertIn("与第1章所列相同", flow)
        self.assertIn("引用次数最高的是 `org.example.cli` → `org.example.core`", flow)
        self.assertNotIn("明细不在本章重复展开", flow)
        self.assertNotIn("详情见第1章", flow)
        self.assertNotRegex(flow, r"\*\*依赖协作关系\*\*[^\n]*\n+\s*\n?\*\*流程约束与失败点\*\*")

    def test_pointer_only_subsections_are_replaced_with_evidence(self):
        text = self.render()
        for pointer in (
            "本节不重复列出",
            "明细不在本章重复展开",
            "不在此重复计数",
            "不在此重复列举",
            "见不变量表",
            "见失败路径表",
            "此处不再复述",
        ):
            self.assertNotIn(pointer, text)
        paths_sec = text[text.index("### 1.2.3 关键协作路径") : text.index("### 1.2.4")]
        self.assertIn("`Command.run`", paths_sec)
        self.assertIn("跳", paths_sec)
        trade_start = text.index("### 1.4.2 权衡与约束要点")
        trade_end = text.find("\n## ", trade_start)
        trade_sec = text[trade_start : trade_end if trade_end >= 0 else len(text)]
        self.assertNotIn("此处不再复述", trade_sec)
        self.assertNotIn("约束与失败清单", trade_sec)
        self.assertIn("核心单元", trade_sec)

    def test_type_summary_is_quoted_once_in_the_type_table_without_pointer_stutter(self):
        packages = self.packages()
        summary = "Engine coordinates parsing, planning and execution for every request."
        packages["org.example.core"]["key_classes"][0]["summary"] = summary
        text = self.render(packages)
        self.assertEqual(text.count(summary), 1)
        self.assertNotIn("职责见 §", text)
        table = text[text.index("| 类型 | 行数 | 公开方法 | 职责 |") :]
        self.assertIn(summary, table)

    def test_flows_and_tradeoffs_use_their_own_llm_tasks_with_citation_facts(self):
        with mock.patch.object(
            self.body, "prose", return_value="这是综述正文，引用 Engine.start。"
        ) as draft:
            text = self.render()
        kinds = [call.args[0] for call in draft.call_args_list]
        self.assertIn("flows", kinds)
        # Trade-offs are deterministic now: the flows section is the one model narrative.
        self.assertNotIn("tradeoffs", kinds)
        self.assertIn("设计取舍综述", text)
        for kind in ("flows",):
            call = next(c for c in draft.call_args_list if c.args[0] == kind)
            for key in (
                "symbols",
                "anchors",
                "units",
                "paths",
                "dependencies",
                "invariants",
                "failures",
                "excerpts",
            ):
                self.assertIn(key, call.kwargs)
            self.assertIn("Engine.start", call.kwargs["symbols"])
            self.assertIn("org/example/core/Engine.java:8", call.kwargs["anchors"])
            self.assertIn("org.example.cli", call.kwargs["dependencies"])
            self.assertIn("Engine", call.kwargs["units"])
        self.assertIn("这是综述正文，引用 Engine.start。", text)

    def test_deep_read_renders_step_level_core_mechanism_paragraphs(self):
        packages = self.packages()
        core = packages["org.example.core"]
        core["key_classes"][0]["api"] = ["start", "Commit", "Rollback"]
        core["key_classes"][0]["api_lines"] = {"start": 8, "Commit": 30, "Rollback": 50}
        core["paths"] = [
            {
                "entry": "Engine.Commit",
                "entry_rel": "org/example/core/Engine.java",
                "entry_line": 30,
                "sink": "Engine.write",
                "sink_rel": "org/example/core/Engine.java",
                "sink_line": 70,
                "hops": 1,
                "steps": [
                    {
                        "call": "Engine.write",
                        "rel": "org/example/core/Engine.java",
                        "line": 32,
                    }
                ],
            },
            {
                "entry": "Engine.Rollback",
                "entry_rel": "org/example/core/Engine.java",
                "entry_line": 50,
                "sink": "Engine.release",
                "sink_rel": "org/example/core/Engine.java",
                "sink_line": 80,
                "hops": 1,
                "steps": [
                    {
                        "call": "Engine.release",
                        "rel": "org/example/core/Engine.java",
                        "line": 52,
                    }
                ],
            },
        ]
        bodies = {
            "Engine.Commit": (
                "func (e *Engine) Commit() error {\n"
                "  e.pending = nil\n"
                "  if err := e.write(); err != nil { e.release(); return err }\n"
                "  return nil\n"
                "}\n"
            ),
            "Engine.Rollback": (
                "func (e *Engine) Rollback() {\n  e.pending = nil\n  e.release()\n}\n"
            ),
            "Engine.write": "func (e *Engine) write() error { return nil }\n",
            "Engine.release": "func (e *Engine) release() {}\n",
        }
        with mock.patch.object(
            self.body.design_sections,
            "_method_excerpt",
            side_effect=lambda call, _anchor: bodies.get(call, ""),
        ):
            text = self.render(packages)
        deep = text[text.index("深读要点") :]
        self.assertIn("核心机制事实", deep)
        self.assertIn("Engine.Commit", deep)
        self.assertIn("Engine.Rollback", deep)
        self.assertIn("状态变化", deep)
        self.assertIn("条件分支", deep)
        self.assertIn("恢复/清理", deep)
        self.assertIn("源码顺序", deep)

    def test_excerpt_lead_and_subhead_use_block_span_not_unit_header(self):
        design_excerpts = self.body.design_sections.design_excerpts
        unit = {"name": "Widget", "declaration_anchor": "demo/widget.go:1"}
        block = ["```go", "// demo/widget.go:12-14", "func Widget() {}", "```"]
        ctx: dict = {}
        with mock.patch.object(design_excerpts, "excerpt_block", return_value=block):
            text = "\n".join(
                design_excerpts.excerpt_lines(
                    1,
                    3,
                    3,
                    [unit],
                    subheading_fn=lambda *_args: "### 1.3.3 源码摘录",
                    ctx=ctx,
                )
            )
        self.assertIn("以下摘录对应 `demo/widget.go:12-14`", text)
        self.assertNotIn("以下摘录对应 `demo/widget.go:1`", text)

    def test_mechanism_excerpt_label_uses_the_rendered_span(self):
        design_excerpts = self.body.design_sections.design_excerpts
        evidence = {
            "mechanisms": [{"excerpts": [{"call": "Widget.run", "anchor": "demo/widget.go:20"}]}]
        }
        block = "```go\n// demo/widget.go:20-25\nfunc (w *Widget) run() {}\n```"
        ctx: dict = {}
        with mock.patch.object(design_excerpts, "capped_block", return_value=block):
            text = "\n".join(
                design_excerpts.mechanism_excerpt_lines(
                    1,
                    3,
                    3,
                    evidence,
                    subheading_fn=lambda *_args: "### 1.3.3 源码摘录",
                    ctx=ctx,
                )
            )
        self.assertIn("Widget.run（demo/widget.go:20-25）", text)

    def test_unit_and_mechanism_excerpt_subsections_have_distinct_headings(self):
        design_excerpts = self.body.design_sections.design_excerpts
        evidence = {
            "units": [{"name": "Widget", "declaration_anchor": "demo.go:1"}],
            "mechanisms": [{"excerpts": [{"call": "Widget.run", "anchor": "demo.go:10"}]}],
        }
        unit_block = ["```go", "// demo.go:3-5", "func Widget() {}", "```"]
        mech_block = "```go\n// demo.go:10-12\nfunc (w *Widget) run() {}\n```"
        with (
            mock.patch.object(design_excerpts, "excerpt_block", return_value=unit_block),
            mock.patch.object(design_excerpts, "capped_block", return_value=mech_block),
        ):
            text = "\n".join(
                design_excerpts.excerpt_subsections(
                    1,
                    4,
                    4,
                    evidence,
                    subheading_fn=lambda c, n, i, _k, d: f"### {c}.{n}.{i} {d}",
                    ctx={},
                )
            )
        self.assertIn("### 1.4.4 源码摘录", text)
        self.assertIn("### 1.4.5 机制源码摘录", text)

    def test_skipped_unit_excerpts_keep_subsection_numbers_continuous(self):
        evidence = {
            "units": [],
            "mechanisms": [
                {
                    "entry": "Commit",
                    "entry_anchor": "tx.go:2",
                    "excerpts": [
                        {"call": "Commit", "anchor": "tx.go:2", "text": "func Commit() {}"}
                    ],
                    "entries": [],
                    "sinks": [],
                    "invariants": [],
                    "failures": [],
                }
            ],
            "packages": [],
            "dependencies": [],
            "invariants": [],
            "failures": [],
            "paths": [],
        }
        block = "```go\nfunc Commit() {}\n```"
        with mock.patch.object(
            self.body.design_sections.design_excerpts, "capped_block", return_value=block
        ):
            lines = self.body.design_sections.tradeoffs_section(
                1,
                4,
                {"cn": 1, "facts": {}, "packages": {}},
                evidence=evidence,
                prose_fn=lambda _kind, fallback, **_kw: fallback,
                mark=lambda _name, value: value,
                table=lambda _headers, _rows: [],
            )
        text = "\n".join(lines)
        self.assertIn("### 1.4.3 源码摘录", text)
        self.assertNotIn("### 1.4.5", text)

    def test_empty_chapter_keeps_safe_longform_sections(self):
        text = self.render({})
        self.assertIn("关键流程与协作机制", text)
        self.assertIn("经典设计与权衡", text)
        self.assertIn("本章源码清单未记录可解析的生产调用路径", text)
        self.assertIn("本章未记录可列出的实质单元", text)
        for block in ("flows-evidence", "tradeoffs-evidence"):
            self.assertIn(f"<!-- generated:{block} -->", text)
        numbers = re.findall(r"^## 1\.(\d+) ", text, flags=re.MULTILINE)
        self.assertEqual([int(n) for n in numbers], list(range(1, len(numbers) + 1)))

    def test_core_mechanism_section_keeps_step_prose_and_caps_each_table(self):
        fallbacks = self.body.design_sections.design_fallbacks
        write_checks = fallbacks.write_checks
        mechanisms = []
        for index in range(25):
            mechanisms.append(
                {
                    "entry": f"Thing.run{index}",
                    "entry_anchor": f"src/thing.go:{index * 3 + 1}",
                    "body_analysis": {
                        "inputs": [],
                        "fields_read": [],
                        "main": [
                            {
                                "call": f"Thing.step{index}",
                                "line": 0,
                                "anchor": f"src/thing.go:{index * 3 + 2}",
                            }
                        ],
                        "changes": [
                            {
                                "target": f"thing.state{index}",
                                "operator": "=",
                                "value": "1",
                                "line": 1,
                                "anchor": f"src/thing.go:{index * 3 + 3}",
                            }
                        ],
                        "conditions": [],
                        "conditional": [],
                        "loops": [],
                        "errors": [],
                    },
                }
            )
        evidence = {
            "mechanisms": mechanisms,
            "core_mechanisms": [
                {
                    "symbol": "Thing.core",
                    "anchor": "src/core.go:10",
                    "paths": 1,
                    "sinks": [],
                    "chain": [],
                    "body_analysis": {
                        "inputs": [],
                        "fields_read": [],
                        "main": [{"call": "Thing.write", "line": 0, "anchor": "src/core.go:11"}],
                        "changes": [
                            {
                                "target": "core.state",
                                "operator": "=",
                                "value": "1",
                                "line": 1,
                                "anchor": "src/core.go:12",
                            }
                        ],
                        "conditions": [],
                        "conditional": [],
                        "loops": [],
                        "errors": [],
                    },
                }
            ],
            "units": [],
            "paths": [],
        }
        with mock.patch.object(write_checks, "table_row_budget", return_value=20):
            text = "\n".join(fallbacks.core_mechanism_section(1, 5, evidence))
        self.assertIn("核心机制事实", text)
        self.assertIn("步骤 1 调用", text)
        self.assertIn("状态变化写入", text)
        self.assertLessEqual(write_checks.max_table_rows(text), 20)
        self.assertGreaterEqual(text.count("| 机制 | 坐标 | 事实 |"), 2)
        for index in range(25):
            self.assertIn(f"Thing.run{index}", text)

    def test_shared_excerpt_lead_is_emitted_once_per_chapter(self):
        design_excerpts = self.body.design_sections.design_excerpts
        units = [
            {"name": "Alpha", "declaration_anchor": "src/alpha.go:1"},
            {"name": "Beta", "declaration_anchor": "src/beta.go:2"},
        ]

        def block(unit: dict) -> list[str]:
            return ["```go", f"func {unit['name']}() {{}}", "```"]

        def subheading(*_args) -> str:
            return "### 1.3.3 源码摘录"

        ctx: dict = {}
        with mock.patch.object(design_excerpts, "excerpt_block", side_effect=block):
            first = design_excerpts.excerpt_lines(
                1, 3, 3, [units[0]], subheading_fn=subheading, ctx=ctx
            )
            second = design_excerpts.excerpt_lines(
                1, 4, 4, [units[1]], subheading_fn=subheading, ctx=ctx
            )
        text = "\n".join(first + second)
        self.assertEqual(text.count("以下摘录对应"), 1)
        self.assertIn("**`src/beta.go:2`**", text)


class ExcerptCapTest(unittest.TestCase):
    """Source excerpts stay bounded by the configured cap on every emission path."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.chapters = _fixture.load_module(self.root, "chapters")
        self.body = self.chapters.chapter_body
        self.design_excerpts = self.body.design_sections.design_excerpts

    def _source(self, name: str, lines: list[str]) -> str:
        path = os.path.join(self.root, "src", "main", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        return path

    def test_capped_block_stays_within_the_cap_and_names_what_it_left_out(self):
        source = ["func Big() {"]
        source += [f"\tstep{index}()" for index in range(2, 12)]  # lines 2-11
        source += ["\tif ready {"] + [f"\t\tinner{index}()" for index in range(13, 22)]
        source += ["\t}"] + [f"\tstep{index}()" for index in range(22, 41)] + ["}"]
        source_path = self._source("widget.go", source)
        with mock.patch.object(self.design_excerpts._excerpt, "locate", return_value=source_path):
            block = self.design_excerpts.capped_block("widget.go", 1)
        self.assertIn("省略：其余", block)
        self.assertIn("完整块 widget.go:1-42", block)
        self.assertIn("step11()", block)
        self.assertNotIn("inner13()", block)
        self.assertNotIn("step40()", block)
        self.assertLess(len(block.splitlines()), 24)

    def test_mechanism_entry_excerpt_uses_the_capped_block(self):
        evidence = {
            "mechanisms": [
                {
                    "entry": "Big.run",
                    "entry_anchor": "widget.go:1",
                    "entry_body": "func Big() {}",
                    "excerpts": [{"call": "Big.run", "anchor": "widget.go:1"}],
                }
            ]
        }
        block = (
            "```go\n// widget.go:1-16\nfunc Big() {\n"
            "// ... 省略：其余 26 行未展示（完整块 widget.go:1-42）\n```"
        )
        with mock.patch.object(self.design_excerpts, "capped_block", return_value=block) as capped:
            text = "\n".join(
                self.design_excerpts.mechanism_excerpt_lines(
                    1,
                    3,
                    3,
                    evidence,
                    subheading_fn=lambda *_args: "### 1.3.3 源码摘录",
                    ctx={},
                )
            )
        capped.assert_called_once_with("widget.go", 1)
        self.assertIn("省略：其余", text)
        self.assertIn("Big.run（widget.go:1-16）", text)


class CausalNarrativeTest(unittest.TestCase):
    """Deterministic mechanisms explain why, without repeating the step wall elsewhere."""

    def setUp(self):
        _fixture.ensure_tools_path()
        self.rationale = importlib.import_module("ingest.design_rationale")
        self.brief = importlib.import_module("ingest.reference_brief")
        self.fallbacks = importlib.import_module("ingest.design_fallbacks")

    def _item(self) -> dict:
        return {
            "entry": "Commit",
            "entry_anchor": "tx.go:2",
            "path_count": 1,
            "entry_body": (
                "func (tx *Tx) Commit() error {\n"
                "  tx.write()\n"
                "  if err := tx.writeMeta(); err != nil { tx.rollback(); return err }\n"
                "  return nil\n"
                "}\n"
            ),
            "flow": [
                {"call": "Commit", "anchor": "tx.go:2"},
                {"call": "tx.write", "anchor": "tx.go:3"},
            ],
            "entries": [],
            "sinks": [],
            "invariants": [
                {
                    "kind": "comment",
                    "text": "pending must drain before flush",
                    "anchor": "tx.go:1",
                }
            ],
            "failures": [],
        }

    def test_failure_recovery_motivation_explains_why_cleanup_runs(self):
        item = self._item()
        reason = self.rationale.failure_motivation(item)
        self.assertIn("tx.rollback", reason)
        self.assertIn("避免半完成状态残留", reason)
        paragraph = self.brief._mechanism_paragraph(item)
        self.assertIn("可证主干", paragraph)
        self.assertIn("避免半完成状态残留", paragraph)
        self.assertNotIn("步骤 1 调用", paragraph)

    def test_cleanup_sentence_skips_help_or_void_branches(self):
        item = {
            "entry": "Run",
            "entry_anchor": "help.go:1",
            "body_analysis": {
                "errors": [
                    {
                        "condition": "help",
                        "text": "s.showHelp(); return",
                        "recovery": [{"call": "s.showHelp", "anchor": "help.go:3"}],
                    }
                ]
            },
        }
        self.assertEqual(self.rationale.failure_motivation(item), "")
        item["body_analysis"]["errors"][0]["text"] = "s.rollback(); return err"
        item["body_analysis"]["errors"][0]["recovery"][0]["call"] = "s.rollback"
        reason = self.rationale.failure_motivation(item)
        self.assertIn("s.rollback", reason)
        self.assertIn("返回错误", reason)

    def test_flow_fallback_does_not_repeat_the_overview_step_wall(self):
        item = self._item()
        evidence = {
            "mechanisms": [item],
            "packages": [],
            "units": [],
            "paths": [],
            "dependencies": [],
            "invariants": [],
            "failures": [],
        }
        flow = self.fallbacks.flows_fallback(evidence)
        self.assertIn("机制 `Commit`", flow)
        self.assertNotIn("步骤 1 调用", flow)

    def test_flow_fallback_points_at_figure_and_fact_table_instead_of_restating_steps(self):
        item = self._item()
        evidence = {
            "chapter": 3,
            "mechanisms": [item],
            "packages": [],
            "units": [],
            "paths": [],
            "dependencies": [],
            "invariants": [],
            "failures": [],
        }
        flow = self.fallbacks.flows_fallback(evidence)
        self.assertIn("机制 `Commit`", flow)
        self.assertIn("§3.5.2", flow)
        self.assertIn("见本章调用路径表", flow)
        self.assertNotIn("可证主干共", flow)
        self.assertNotIn("条件/失败分支由", flow)

    def test_invariant_failure_counts_are_disclosed_once_across_narratives(self):
        evidence = {
            "chapter": 2,
            "mechanisms": [self._item()],
            "packages": [],
            "units": [],
            "paths": [],
            "dependencies": [],
            "invariants": [
                {"kind": "comment", "text": "first must hold", "anchor": "tx.go:1"},
                {"kind": "comment", "text": "second must hold", "anchor": "tx.go:3"},
            ],
            "failures": [
                {"type": "panic", "mode": "panic", "reason": "first failure", "anchor": "tx.go:4"},
                {"type": "throw", "mode": "throw", "reason": "second failure", "anchor": "tx.go:5"},
                {"type": "throw", "mode": "throw", "reason": "third failure", "anchor": "tx.go:6"},
            ],
        }
        synthesis = self.fallbacks.synthesis_fallback(evidence)
        flows = self.fallbacks.flows_fallback(evidence)
        tradeoffs = self.fallbacks.tradeoffs_fallback(evidence)
        overview = self.brief._overview_risks(
            [
                {
                    "kind": "invariant",
                    "anchor": "tx.go:1",
                    "label": "注释",
                    "text": "first must hold",
                },
                {
                    "kind": "failure",
                    "anchor": "tx.go:4",
                    "label": "panic",
                    "text": "first failure",
                },
            ]
        )
        combined = "\n\n".join([overview, synthesis, flows, tradeoffs])
        self.assertEqual(combined.count("共记录不变量 2 条、失败入口 3 条"), 1)
        self.assertIn("第2章共记录不变量 2 条、失败入口 3 条", synthesis)
        for text in (overview, flows, tradeoffs):
            self.assertNotIn("共记录不变量", text)
        self.assertNotIn("不变量示例 2 条", flows)
        self.assertNotIn("失败入口 3 条", flows)
        self.assertNotIn("不变量 2 条", tradeoffs)
        self.assertNotIn("失败入口 3 条", tradeoffs)
        empty = self.fallbacks.synthesis_fallback(
            {"chapter": 2, "invariants": [], "failures": [], "mechanisms": []}
        )
        self.assertNotIn("共记录不变量", empty)

    def test_tradeoff_fallback_skips_template_meta_narration(self):
        evidence = {
            "chapter": 2,
            "mechanisms": [self._item()],
            "packages": [],
            "units": [],
            "paths": [],
            "dependencies": [],
            "invariants": [
                {"kind": "comment", "text": "pending must drain before flush", "anchor": "tx.go:1"}
            ],
            "failures": [],
            "rationales": [
                {
                    "kind": "comment",
                    "text": "This will overestimate the size but not underestimate it (which would be bad).",
                    "rel": "engine.go",
                    "line": 24,
                    "anchor": "engine.go:24",
                }
            ],
        }
        narrative = self.fallbacks.tradeoffs_fallback(evidence)
        self.assertNotIn("可证主干", narrative)
        self.assertIn("取舍结论", narrative)
        for phrase in (
            "以下先按机制主干",
            "以下按结论与理由",
            "归纳设计依据",
            "归纳源码注释写明的设计取向",
        ):
            self.assertNotIn(phrase, narrative)

    def test_invariant_motivation_explains_the_constraint(self):
        item = self._item()
        reason = self.rationale.invariant_motivation(item["invariants"])
        self.assertIn("前置约束的动机", reason)
        self.assertIn("基于不成立的前提", reason)
        self.assertIn("pending must drain before flush", reason)
        tradeoff = self.fallbacks._mechanism_constraint_paragraph(item)
        self.assertIn("前置约束的动机", tradeoff)

    def test_invariant_motivation_quotes_non_precondition_invariants_as_recorded(self):
        invariants = [
            {
                "kind": "comment",
                "text": (
                    "do not have a unified buffer cache (UBC) and writes must be "
                    "synchronized using the msync(2) syscall."
                ),
                "anchor": "db.go:27",
            },
            {
                "kind": "comment",
                "text": "This is non-persisted across transactions so it must be set in every Tx.",
                "anchor": "bucket.go:48",
            },
        ]
        for row in invariants:
            reason = self.rationale.invariant_motivation([row])
            self.assertIn(row["text"], reason)
            self.assertIn(row["anchor"], reason)
            self.assertIn("记录为", reason)
            self.assertNotIn("前置约束的动机", reason)
            self.assertNotIn("基于不成立的前提", reason)
        paragraph = self.fallbacks._mechanism_constraint_paragraph(
            {
                "entry": "Open",
                "entry_anchor": "db.go:20",
                "entry_body": "",
                "invariants": invariants,
                "failures": [],
            }
        )
        self.assertIn(invariants[0]["text"], paragraph)
        self.assertNotIn("前置约束的动机", paragraph)
        self.assertNotIn("基于不成立的前提", paragraph)

    def test_tradeoff_motivation_does_not_call_non_undo_recovery_rollback(self):
        item = {
            "entry": "Run",
            "entry_anchor": "cmd.go:10",
            "entry_body": (
                "func (c *PageCommand) Run() error {\n"
                "  if err := c.open(); err != nil {\n"
                "    fmt.Fprintln(os.Stderr, err)\n"
                "    c.Usage()\n"
                "    return err\n"
                "  }\n"
                "  if err := c.write(); err != nil {\n"
                "    c.db.close()\n"
                "    return err\n"
                "  }\n"
                "  return nil\n"
                "}\n"
            ),
            "invariants": [],
            "failures": [],
        }
        tradeoff = self.rationale.tradeoff_motivation(item)
        for call in ("fmt.Fprintln", "c.Usage", "c.db.close"):
            self.assertIn(call, tradeoff)
        self.assertIn("再返回错误", tradeoff)
        self.assertNotIn("回滚", tradeoff)
        self.assertNotIn("半完成状态", tradeoff)

    def test_lifecycle_and_tradeoff_explain_early_rejection_and_rollback(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "ledger.go:10",
            "path_count": 1,
            "entry_body": (
                "func (l *Ledger) Commit() error {\n"
                "  if l.closed { return ErrClosed }\n"
                "  l.pending = nil\n"
                "  if err := l.flush(); err != nil { l.rollback(); return err }\n"
                "  return nil\n"
                "}\n"
            ),
            "flow": [],
            "entries": [],
            "sinks": [],
            "invariants": [
                {
                    "kind": "comment",
                    "text": "IMPORTANT: You must commit or rollback transactions when you are done.",
                    "anchor": "ledger.go:1",
                }
            ],
            "failures": [],
        }
        lifecycle = self.rationale.lifecycle_motivation(item)
        self.assertIn("可证主干", lifecycle)
        self.assertIn("条件/失败分支", lifecycle)
        tradeoff = self.rationale.tradeoff_motivation(item)
        self.assertIn("拒绝无效调用", tradeoff)
        self.assertIn("首个状态写入之前", tradeoff)
        self.assertIn("l.rollback", tradeoff)
        self.assertIn("半完成状态", tradeoff)
        evidence = {
            "mechanisms": [item],
            "packages": [],
            "units": [],
            "paths": [],
            "dependencies": [],
            "invariants": item["invariants"],
            "failures": [],
        }
        narrative = self.fallbacks.tradeoffs_fallback(evidence)
        self.assertIn("拒绝无效调用", narrative)
        self.assertIn("半完成状态", narrative)
        self.assertNotIn("步骤 1 调用", narrative)
        self.assertNotIn("实现摘录见", narrative)
        self.assertNotIn("完整方法体", narrative)
        self.assertNotIn("实现示例", narrative)

    def test_early_conditions_state_the_action_the_source_actually_takes(self):
        item = {
            "entry": "Run",
            "entry_anchor": "store.go:10",
            "path_count": 1,
            "entry_body": (
                "func (s *Store) Run() error {\n"
                "  if s.skip { s.log() }\n"
                "  if s.closed { return ErrClosed }\n"
                "  s.open()\n"
                "  s.flush()\n"
                "  return nil\n"
                "}\n"
            ),
            "flow": [],
            "entries": [],
            "sinks": [],
            "invariants": [],
            "failures": [],
        }
        lifecycle = self.rationale.lifecycle_motivation(item)
        self.assertNotIn("不满足即返回", lifecycle)
        self.assertIn("成立时调用 `s.log`", lifecycle)
        self.assertIn("成立时 `return ErrClosed`", lifecycle)
        self.assertIn("入口判断在主干之前", lifecycle)

    def test_tradeoff_fallback_turns_source_rationales_into_constraint_choice_cost(self):
        evidence = {
            "mechanisms": [],
            "packages": [],
            "units": [
                {
                    "name": "Engine",
                    "anchor": "engine.go:10",
                    "declaration_anchor": "engine.go:10",
                    "lines": 80,
                    "public_api": 2,
                    "call_degree": 1,
                }
            ],
            "paths": [],
            "dependencies": [],
            "invariants": [],
            "failures": [],
            "rationales": [
                {
                    "kind": "comment",
                    "text": "This will overestimate the size but not underestimate it (which would be bad).",
                    "rel": "engine.go",
                    "line": 24,
                    "anchor": "engine.go:24",
                },
                {
                    "kind": "comment",
                    "text": "Clear out the page cache early.",
                    "rel": "engine.go",
                    "line": 36,
                    "anchor": "engine.go:36",
                },
            ],
        }
        narrative = self.fallbacks.tradeoffs_fallback(evidence)
        self.assertIn("取舍结论", narrative)
        self.assertIn("engine.go:24", narrative)
        self.assertIn("结论：按偏大的上界估算", narrative)
        self.assertIn("理由：高估只会多占一些空间", narrative)
        self.assertIn("engine.go:36", narrative)
        self.assertIn("约束注释", narrative)
        self.assertNotIn("约束→取舍→代价", narrative)
        self.assertNotIn("取舍是把释放动作提前到读取之前", narrative)
        self.assertNotIn("Clear out the page cache early.」。取", narrative)

    def test_tradeoff_motivation_cites_if_line_and_recovery_call_line(self):
        item = {
            "entry": "Commit",
            "entry_anchor": "tx.go:10",
            "entry_body": (
                "func (tx *Tx) Commit() error {\n"
                "  if tx.db == nil {\n"
                "    return ErrClosed\n"
                "  }\n"
                "  if err := tx.write(); err != nil {\n"
                "    tx.rollback()\n"
                "    return err\n"
                "  }\n"
                "  return nil\n"
                "}\n"
            ),
            "flow": [],
            "entries": [],
            "sinks": [],
            "invariants": [],
            "failures": [],
        }
        tradeoff = self.rationale.tradeoff_motivation(item)
        self.assertIn("tx.go:11", tradeoff)
        self.assertNotIn("tx.go:12", tradeoff)
        self.assertIn("tx.go:15", tradeoff)
        self.assertNotIn("tx.go:16", tradeoff)

    def test_tradeoff_rationale_points_do_not_restate_constraint_counts(self):
        evidence = {
            "mechanisms": [],
            "packages": [],
            "units": [
                {
                    "name": "Engine",
                    "anchor": "engine.go:10",
                    "declaration_anchor": "engine.go:10",
                    "lines": 80,
                    "public_api": 2,
                    "call_degree": 1,
                }
            ],
            "paths": [],
            "dependencies": [],
            "invariants": [
                {
                    "kind": "comment",
                    "text": "IMPORTANT: You must commit or rollback transactions when you are done.",
                    "anchor": "engine.go:1",
                }
            ],
            "failures": [
                {
                    "type": "panic",
                    "mode": "panic",
                    "reason": "bad state",
                    "anchor": "engine.go:2",
                }
            ],
            "rationales": [
                {
                    "kind": "comment",
                    "text": "Clear out the page cache early to limit peak memory.",
                    "rel": "engine.go",
                    "line": 3,
                    "anchor": "engine.go:3",
                }
            ],
        }
        narrative = self.fallbacks.tradeoffs_fallback(evidence)
        self.assertNotIn("约束→取舍→代价", narrative)
        self.assertIn("约束与失败边界", narrative)
        self.assertNotIn("约束侧记录", narrative)
        self.assertNotIn("共记录不变量", narrative)
        self.assertNotIn("IMPORTANT", narrative)

    def test_long_invariant_text_is_not_clipped_to_its_label(self):
        text = "IMPORTANT: You must commit or rollback transactions when you are done."
        evidence = {
            "chapter": 1,
            "mechanisms": [],
            "packages": [],
            "units": [],
            "paths": [],
            "dependencies": [],
            "invariants": [
                {
                    "kind": "comment",
                    "text": text,
                    "rel": "ledger.go",
                    "line": 1,
                    "anchor": "ledger.go:1",
                }
            ],
            "failures": [],
        }
        expected = text.rstrip(".")
        synthesis = self.fallbacks.synthesis_fallback(evidence)
        flows = self.fallbacks.flows_fallback(evidence)
        tradeoffs = self.fallbacks.tradeoffs_fallback(evidence)
        combined = "\n\n".join([synthesis, flows, tradeoffs])
        self.assertEqual(combined.count(expected), 1)
        self.assertIn(expected, synthesis)
        for rendered in (flows, tradeoffs):
            self.assertIn("ledger.go:1", rendered)
            self.assertIn("§1.2.1", rendered)
            self.assertNotIn("「IMPORTANT:」", rendered)

    def test_rationale_rows_anchor_each_paragraph_in_verbatim_source_order(self):
        syntax = importlib.import_module("ingest.languages._syntax")
        comments = [
            (34, "WriteFlag specifies the flag for write-related methods.", False),
            (35, "Tx opens the database file with the specified flag.", False),
            (36, "", False),
            (37, "By default, the flag is unset, which works well in memory.", False),
        ]
        rows = syntax.rationale_rows(comments, "tx.go")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["line"], 37)
        self.assertEqual(
            rows[0]["text"],
            "By default, the flag is unset, which works well in memory.",
        )

    def test_rationale_quote_keeps_multiline_source_order_and_verbatim_words(self):
        syntax = importlib.import_module("ingest.languages._syntax")
        source_paragraph = (
            "It can be safely run concurrently on a writable transaction. However, this "
            "incurs a high cost for large databases and databases with a lot of subbuckets "
            "because of caching. This overhead can be removed if running on a read-only "
            "transaction, however, it is not safe to execute other writer transactions at "
            "the same time."
        )
        comments = [
            (369, "Check performs several consistency checks.", False),
            (370, "An error is returned if any inconsistency is found.", False),
            (371, "", False),
            (
                372,
                "It can be safely run concurrently on a writable transaction. However, this",
                False,
            ),
            (
                373,
                "incurs a high cost for large databases and databases with a lot of subbuckets",
                False,
            ),
            (
                374,
                "because of caching. This overhead can be removed if running on a read-only",
                False,
            ),
            (
                375,
                "transaction, however, it is not safe to execute other writer transactions at",
                False,
            ),
            (376, "the same time.", False),
        ]
        rows = syntax.rationale_rows(comments, "tx.go")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["line"], 372)
        self.assertTrue(source_paragraph.startswith(rows[0]["text"]))
        self.assertLess(rows[0]["text"].index("It can be safely"), rows[0]["text"].index("However"))

    def test_initialization_copy_note_explains_the_private_view(self):
        dossier = importlib.import_module("ingest.mechanism_dossier")
        rationale = importlib.import_module("ingest.design_rationale")
        body = (
            "func (tx *Tx) init(db *DB) {\n"
            "  // Copy the meta page since it can be changed by the writer.\n"
            "  tx.meta = &meta{}\n"
            "  db.meta().copy(tx.meta)\n"
            "  if tx.writable {\n"
            "    tx.meta.txid += 1\n"
            "  }\n"
            "}\n"
        )
        analysis = dossier.analyze_body(body, "tx.go:44")
        notes = rationale.mechanism_design_notes(
            {
                "core_mechanisms": [
                    {"symbol": "Tx.init", "anchor": "tx.go:44", "body_analysis": analysis}
                ]
            }
        )
        joined = "\n".join(notes)
        self.assertIn("初始化边界", joined)
        self.assertIn("Copy the meta page", joined)
        self.assertIn("独立视图", joined)
