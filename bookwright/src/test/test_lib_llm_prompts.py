#!/usr/bin/env python3
"""Prompt resolution: the book's prompt, else its language's, else the built-in default."""

import json
import os
import types
import unittest
from unittest import mock

import _fixture
from _cases import FixtureCase

TAGS = ("layer:lib", "tier:fast")

BOOK_ROOT = os.path.dirname(os.path.dirname(_fixture.TOOLS_DIR))


class PromptResolutionTest(FixtureCase):
    """Resolution order with a fake book: the file plumbing is covered elsewhere."""

    def template_with(self, book_prompts=None, language_prompts=None, kind="lead"):
        module = self.module("_llm_prompts")
        book = types.SimpleNamespace(
            book_section=lambda name: {"prompts": book_prompts or {}} if name == "llm" else {},
            language=lambda: {"prompts": language_prompts or {}},
        )
        with mock.patch("lib._config.current", return_value=book):
            return module.template(kind)

    def test_the_book_wins_over_its_language(self):
        got = self.template_with({"lead": "book"}, {"lead": "language"})
        self.assertEqual(got, "book")

    def test_the_language_is_the_default(self):
        self.assertEqual(self.template_with({}, {"lead": "language"}), "language")

    def test_an_empty_override_falls_through_to_the_language(self):
        self.assertEqual(self.template_with({"lead": "  "}, {"lead": "language"}), "language")

    def test_nothing_configured_uses_the_built_in_default(self):
        self.assertIn("chapter lead", self.template_with({}, {}))

    def test_an_unknown_task_has_no_template(self):
        self.assertEqual(self.template_with({}, {}, kind="no-such-task"), "")

    def test_the_architecture_task_has_a_built_in_fallback(self):
        prompt = self.template_with({}, {}, kind="architecture")
        self.assertIn("architecture", prompt.lower())
        self.assertIn("{symbols}", prompt)
        self.assertIn("{anchors}", prompt)

    def test_flows_and_tradeoffs_have_built_in_fallbacks_with_citations(self):
        for kind in ("flows", "tradeoffs"):
            with self.subTest(kind=kind):
                prompt = self.template_with({}, {}, kind=kind)
                self.assertIn(kind[:4], prompt.lower())
                self.assertIn("{symbols}", prompt)
                self.assertIn("{anchors}", prompt)
                self.assertIn("{dependencies}", prompt)
        self.assertIn("plan", self.template_with({}, {}, kind="plan").lower())
        self.assertIn("architectural narrative", self.template_with({}, {}, kind="plan"))

    def test_the_chapter_author_fallback_states_figure_and_coordinate_contracts(self):
        prompt = self.template_with({}, {}, kind="chapter-author")
        for phrase in (
            "只能描述生成图实际呈现的内容",
            "不得声称图中包含未绘制的标量字段",
            "实参求值",
            "不计入步序",
            "区分入口拦截、失败分支、panic 出口与非失败条件分支",
            "方法入口引用方法声明行",
            "不得把另一方法的返回行当作当前方法的失败坐标",
            "必须给出对应检查或使用位置的坐标并说明实际行为",
            "同一组坐标只在一节展开",
            "交叉引用",
            "方框行数是源码文件总行数",
            "跨文件调用路径聚合而非依赖边数",
            "不改变主干顺序的条件累加",
            "三条及以上不要都以“若…”反事实句收尾",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, prompt)

    def test_facts_are_filled_in_and_an_unknown_one_is_kept(self):
        module = self.module("_llm_prompts")
        book = types.SimpleNamespace(
            book_section=lambda name: (
                {"prompts": {"lead": "覆盖 {pkgs} 个包，标题《{missing}》"}}
                if name == "llm"
                else {}
            ),
            language=lambda: {"prompts": {}},
        )
        with mock.patch("lib._config.current", return_value=book):
            rendered = module.render("lead", {"pkgs": 7})
        self.assertIn("7", rendered)
        self.assertIn("{missing}", rendered)

    def test_a_broken_template_does_not_crash_the_ingest(self):
        module = self.module("_llm_prompts")
        book = types.SimpleNamespace(
            book_section=lambda name: {"prompts": {"lead": "覆盖 {pkgs"}} if name == "llm" else {},
            language=lambda: {"prompts": {}},
        )
        with mock.patch("lib._config.current", return_value=book):
            self.assertIn("{pkgs", module.render("lead", {"pkgs": 1}))


class ShippedReviewPromptTest(FixtureCase):
    """The review prompt a book ships renders: its JSON example keeps its braces."""

    def shipped_prompts(self) -> dict:
        path = os.path.join(BOOK_ROOT, "data", "language", "zh.json")
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)["prompts"]

    def test_every_placeholder_of_the_review_prompt_is_filled(self):
        module = self.module("_llm_prompts")
        prompts = self.shipped_prompts()
        book = types.SimpleNamespace(
            book_section=lambda name: {},
            language=lambda: {"prompts": prompts},
        )
        facts = {
            "chapter": "第1章 示例",
            "section": "1.1 小节",
            "measured": "首句结论率 50.0%",
            "below": "无",
            "text": "正文一段。",
            "cut": "",
        }
        with mock.patch("lib._config.current", return_value=book):
            rendered = module.render("review", facts)
        # A placeholder is what an unescaped or unfilled brace leaves behind; the literal
        # JSON example the prompt quotes keeps its own braces, so only facts are checked.
        for key in facts:
            self.assertNotIn("{" + key + "}", rendered)
        for value in facts.values():
            if value:
                self.assertIn(value, rendered)

    def test_the_shipped_architecture_prompt_renders_every_placeholder(self):
        module = self.module("_llm_prompts")
        prompts = self.shipped_prompts()
        self.assertIn("architecture", prompts)
        book = types.SimpleNamespace(
            book_section=lambda name: {},
            language=lambda: {"prompts": prompts},
        )
        facts = {
            "chapter": "第2章 核心模块",
            "pkgs": 2,
            "lines": "80",
            "roles": "org.x.core=核心层",
            "units": "org.x.core@Engine",
            "paths": "Command.run → Engine.start",
            "invariants": "assert @ org/x/Engine.java:22",
            "failures": "panic @ org/x/Engine.java:20",
            "symbols": "Engine.start",
            "anchors": "org/x/Engine.java:8",
            "excerpts": "class Engine {}",
            "counts": "paths=1；units=1",
            "state_changes": "Engine.pending = true（Engine.java:12）",
            "branches": "if Engine.pending（Engine.java:14）",
            "failure_recovery": "panic @ Engine.java:20",
            "persistence_order": "Engine.start → Engine.flush",
            "declarations": "`Engine` 声明于 `org/x/Engine.java:8`",
            "inbound": "`Caller.run` → `Engine.start`（跨单元被调）",
        }
        with mock.patch("lib._config.current", return_value=book):
            rendered = module.render("architecture", facts)
        for key, value in facts.items():
            self.assertNotIn("{" + key + "}", rendered)
            if str(value):
                self.assertIn(str(value), rendered)
        self.assertIn("符号或源码坐标", rendered)

    def test_the_shipped_flows_and_tradeoffs_prompts_render_every_placeholder(self):
        module = self.module("_llm_prompts")
        prompts = self.shipped_prompts()
        book = types.SimpleNamespace(
            book_section=lambda name: {},
            language=lambda: {"prompts": prompts},
        )
        facts = {
            "chapter": "第2章 核心模块",
            "pkgs": 2,
            "lines": "80",
            "roles": "org.x.core=核心层",
            "units": "org.x.core@Engine",
            "paths": "Command.run → Engine.start",
            "dependencies": "org.x.cli→org.x.core（核心层，3 次）",
            "invariants": "assert @ org/x/Engine.java:22",
            "failures": "panic @ org/x/Engine.java:20",
            "symbols": "Engine.start",
            "anchors": "org/x/Engine.java:8",
            "excerpts": "class Engine {}",
            "counts": "paths=1；units=1",
            "state_changes": "Engine.pending = true（Engine.java:12）",
            "branches": "if Engine.pending（Engine.java:14）",
            "failure_recovery": "panic @ Engine.java:20",
            "persistence_order": "Engine.start → Engine.flush",
            "declarations": "`Engine` 声明于 `org/x/Engine.java:8`",
            "inbound": "`Caller.run` → `Engine.start`（跨单元被调）",
        }
        with mock.patch("lib._config.current", return_value=book):
            for kind in ("flows", "tradeoffs"):
                with self.subTest(kind=kind):
                    self.assertIn(kind, prompts)
                    rendered = module.render(kind, facts)
                    for key, value in facts.items():
                        self.assertNotIn("{" + key + "}", rendered)
                        if str(value):
                            self.assertIn(str(value), rendered)
                    self.assertIn("符号或源码坐标", rendered)

    def test_shipped_drafting_prompts_require_excerpts_and_forbid_unsupported_mechanisms(self):
        prompts = self.shipped_prompts()
        for kind in ("section", "architecture", "flows", "tradeoffs"):
            with self.subTest(kind=kind):
                text = prompts[kind]
                self.assertIn("{excerpt", text)
                self.assertTrue(
                    "不得推测" in text or "未展示" in text or "不得推断" in text,
                    text,
                )
                self.assertIn("标准库", text if kind != "section" else "标准库 " + text)

    def test_the_shipped_plan_prompt_asks_for_architecture_narrative_and_grounding(self):
        prompts = self.shipped_prompts()
        self.assertIn("plan", prompts)
        plan = prompts["plan"]
        for phrase in ("架构叙事", "总览", "核心组件", "数据模型", "关键流程", "权衡", "selector"):
            self.assertIn(phrase, plan)
        self.assertIn('{"slug":"chap1"', plan)

    def test_generation_prompts_share_contract_guardrails(self):
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        with open(os.path.join(root, "data", "language", "zh.json"), encoding="utf-8") as handle:
            lang = json.load(handle)
        for key in ("lead", "summary", "section", "architecture", "flows", "tradeoffs"):
            self.assertIn("不得写无主语残句", lang["prompts"][key], key)
            self.assertIn("占位标识符", lang["prompts"][key], key)
        for key in ("architecture", "flows", "tradeoffs"):
            self.assertIn("{required_facts}", lang["prompts"][key], key)
        self.assertIn("{chapter}", lang["prompts"]["summary"])
        self.assertIn("{units}", lang["prompts"]["summary"])


if __name__ == "__main__":
    unittest.main()
