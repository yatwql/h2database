#!/usr/bin/env python3
"""Longform evidence-grounded sections: flows/collaboration and classic-design trade-offs."""

from __future__ import annotations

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
        self.assertIn("不变量共 1 条", flow_text)
        self.assertIn("checksum mismatch", flow_text)
        self.assertIn("**代表性调用路径**", flow_text)
        self.assertIn("**依赖协作关系**", flow_text)
        self.assertIn("**流程约束与失败点**", flow_text)
        self.assertIn("<!-- generated:flows-evidence -->", flow_text)
        self.assertIn("### 1.4.2 核心设计证据", trade_tail)
        self.assertIn("### 1.4.3 权衡与约束要点", trade_tail)
        self.assertIn("<!-- generated:tradeoffs-evidence -->", trade_tail)
        self.assertIn("`Engine`", trade_tail)
        self.assertIn("org/example/core/Engine.java:8", trade_tail)
        self.assertIn("调用关联", trade_tail)
        self.assertIn("checksum mismatch", trade_tail)
        self.assertLess(start, text.index("经典设计与权衡"))
        self.assertLess(text.index("经典设计与风险要点"), text.index("关键流程与协作机制"))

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
        self.assertIn("明细不在本章重复展开", flow)
        self.assertNotIn("详情见第1章", flow)
        self.assertNotRegex(flow, r"\*\*依赖协作关系\*\*[^\n]*\n+\s*\n?\*\*流程约束与失败点\*\*")

    def test_flows_and_tradeoffs_use_their_own_llm_tasks_with_citation_facts(self):
        with mock.patch.object(
            self.body, "prose", return_value="这是综述正文，引用 Engine.start。"
        ) as draft:
            text = self.render()
        kinds = [call.args[0] for call in draft.call_args_list]
        self.assertIn("flows", kinds)
        self.assertIn("tradeoffs", kinds)
        for kind in ("flows", "tradeoffs"):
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


if __name__ == "__main__":
    unittest.main()
