#!/usr/bin/env python3
"""Chapter author seam: grounded context, structured draft contract, rejection, fallback."""

from __future__ import annotations

import copy
import importlib
import json
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


def _package() -> dict:
    return {
        "lines": 400,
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
            },
            {
                "entry": "Job.run",
                "entry_rel": "org/example/core/Job.java",
                "entry_line": 4,
                "sink": "Alloc.alloc",
                "sink_rel": "org/example/core/Alloc.java",
                "sink_line": 15,
                "hops": 1,
                "broken_at": "",
                "steps": [],
            },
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
            },
            {
                "name": "Job",
                "kind": "type",
                "public": True,
                "lines": 70,
                "summary": "任务执行",
                "public_methods": 3,
                "rel": "org/example/core/Job.java",
                "api": ["run"],
                "api_lines": {"run": 4},
            },
        ],
        "file_lines": {
            "org/example/core/Engine.java": 90,
            "org/example/core/Job.java": 70,
        },
    }


def _outline(package: dict | None = None) -> dict:
    return {
        "chapters": [
            {
                "file": "ch1-test.md",
                "packages": {"org.example": _package() if package is None else package},
                "missing_packages": [],
                "source_lines": 400,
                "invariant_words": ["assert"],
            }
        ]
    }


class ChapterAuthorContextTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self._write_outline(_outline())
        self.mod = _fixture.load_module(self.root, "chapter_author", sub="ingest")

    def _write_outline(self, payload: dict) -> None:
        state = os.path.join(self.root, "data", "state")
        os.makedirs(state, exist_ok=True)
        with open(os.path.join(state, "outline.json"), "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)

    def test_context_exposes_grounded_constraints_and_renders_prompt_facts(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        self.assertEqual(ctx["schema"], 1)
        self.assertEqual(
            ctx["chapter"],
            {"file": "ch1-test.md", "number": 1, "title": "示例总览"},
        )
        anchors = ctx["constraints"]["anchors"]
        self.assertIn("org/example/core/Engine.java:8", anchors)
        self.assertIn("org/example/core/Alloc.java:15", anchors)
        symbols = ctx["constraints"]["symbols"]
        self.assertIn("Engine.start", symbols)
        self.assertIn("Job.run", symbols)
        self.assertIn(400, ctx["constraints"]["numbers"])
        self.assertEqual(ctx["constraints"]["suffixes"], [".java"])
        self.assertEqual(ctx["constraints"]["file_lines"]["org/example/core/Job.java"], 70)
        self.assertEqual(ctx["facts"]["counts"]["packages"], 1)
        self.assertEqual(ctx["facts"]["counts"]["total_lines"], 400)
        self.assertEqual(
            [row["entry"] for row in ctx["facts"]["mechanism_candidates"]],
            ["Engine.start", "Job.run"],
        )
        from lib import _llm_prompts

        prompt = _llm_prompts.render("chapter-author", ctx["prompt_facts"])
        self.assertIn("示例总览", prompt)
        self.assertIn("Engine.start", prompt)
        self.assertIn("org/example/core/Engine.java:8", prompt)
        self.assertIn("main_mechanisms", prompt)
        for phrase in (
            "每个自然段只聚焦一个机制、一个方法或一个阶段",
            "多个方法必须分节或分段交代",
            "完整调用序列只在首次详细叙述的正文自然段展开一次",
            "禁止在 summary、questions、tradeoffs、exercises 中再次完整列出",
            "不得复述正文已完整给出的调用序列",
            "不得复述正文已完整的调用序列",
            "不得把正文已完整的调用序列再列一遍",
            "不得编造数字、坐标、符号或外部概念",
            "评审对事实错误零容忍",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, prompt)

    def test_fallback_draft_is_deterministic_and_passes_its_own_validation(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = ctx["fallback_draft"]
        self.assertEqual(self.mod.validate_chapter_draft(draft, ctx), [])
        self.assertEqual(draft, self.mod.fallback_draft(ctx))
        self.assertGreaterEqual(len(draft["main_mechanisms"]), 2)
        self.assertEqual(
            [item["section"] for item in draft["paragraphs"]],
            [item["heading"] for item in draft["outline"]],
        )
        rendered = self.mod.render_chapter_draft(draft)
        self.assertIn("## 主机制", rendered)
        self.assertIn("## 取舍", rendered)
        self.assertIn("事实引用", rendered)

    def test_fallback_fills_mechanisms_from_path_endpoints_for_sparse_evidence(self):
        sparse = _package()
        sparse["paths"] = sparse["paths"][:1]
        sparse["key_classes"] = sparse["key_classes"][:1]
        self._write_outline(_outline(sparse))
        self.mod = _fixture.load_module(self.root, "chapter_author", sub="ingest")
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = self.mod.fallback_draft(ctx)
        self.assertEqual(self.mod.validate_chapter_draft(draft, ctx), [])
        self.assertEqual(
            [item["entry"] for item in draft["main_mechanisms"]],
            ["Engine.start", "Job.run"],
        )

    def test_validation_rejects_ungrounded_facts_and_references(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        base = ctx["fallback_draft"]

        bad_coord = copy.deepcopy(base)
        bad_coord["paragraphs"][0]["text"] = (
            "源码证据见 `org/example/core/Engine.java:999`，这里记录了一个核心单元与公开入口，"
            "并说明了职责边界和调用顺序。"
        )
        problems = self.mod.validate_chapter_draft(bad_coord, ctx)
        self.assertTrue(
            any(
                "unknown source coordinate: org/example/core/Engine.java:999" in p for p in problems
            ),
            problems,
        )

        invented = copy.deepcopy(base)
        invented["paragraphs"][0]["text"] += "此外另有 777 个公开入口需要核对。"
        problems = self.mod.validate_chapter_draft(invented, ctx)
        self.assertTrue(any("numbers absent from the facts: 777" in p for p in problems), problems)

        foreign = copy.deepcopy(base)
        foreign["paragraphs"][0]["text"] += "其中 `GhostWidget` 参与了调用。"
        problems = self.mod.validate_chapter_draft(foreign, ctx)
        self.assertTrue(any("GhostWidget" in p for p in problems), problems)

        ungrounded = copy.deepcopy(base)
        ungrounded["paragraphs"][0]["fact_refs"] = []
        problems = self.mod.validate_chapter_draft(ungrounded, ctx)
        self.assertIn("paragraph 1: missing grounded fact_refs", problems)

        unknown_ref = copy.deepcopy(base)
        unknown_ref["paragraphs"][0]["fact_refs"] = ["GhostWidget"]
        problems = self.mod.validate_chapter_draft(unknown_ref, ctx)
        self.assertIn("paragraph 1: unknown symbol reference: GhostWidget", problems)

    def test_validation_rejects_structured_contract_violations(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        base = ctx["fallback_draft"]

        cases = {
            "schema": (lambda d: d.update({"schema": 2}), "schema must be 1"),
            "chapter file": (
                lambda d: d["chapter"].update({"file": "ch2-test.md"}),
                "chapter file mismatch",
            ),
            "mechanism count": (
                lambda d: d.update({"main_mechanisms": d["main_mechanisms"][:1]}),
                "main_mechanisms must contain between",
            ),
            "mechanism anchor": (
                lambda d: d["main_mechanisms"][0].update(
                    {"anchor": "org/example/core/Engine.java:999"}
                ),
                "unknown source coordinate",
            ),
            "unknown section": (
                lambda d: d["paragraphs"][0].update({"section": "不存在的大纲"}),
                "references unknown outline section",
            ),
            "empty section": (
                lambda d: d.update({"paragraphs": d["paragraphs"][:3]}),
                "empty outline section",
            ),
            "duplicate paragraph": (
                lambda d: d["paragraphs"][1].update({"text": d["paragraphs"][0]["text"]}),
                "duplicates an earlier paragraph",
            ),
            "list marker": (
                lambda d: d["paragraphs"][0].update({"text": "- " + d["paragraphs"][0]["text"]}),
                "contains heading, table, code fence or list marker",
            ),
            "tradeoffs missing": (
                lambda d: d.update({"tradeoffs": []}),
                "tradeoffs must be a non-empty list",
            ),
            "tradeoff field": (
                lambda d: d["tradeoffs"][0].update({"cost": ""}),
                "tradeoff 1 missing cost",
            ),
            "question answer": (
                lambda d: d["questions"][0].update({"answer": ""}),
                "question 1 missing answer",
            ),
        }
        for name, (mutate, expected) in cases.items():
            with self.subTest(name=name):
                draft = copy.deepcopy(base)
                mutate(draft)
                problems = self.mod.validate_chapter_draft(draft, ctx)
                self.assertTrue(any(expected in p for p in problems), (name, problems))

        self.assertEqual(
            self.mod.validate_chapter_draft(["not", "an", "object"], ctx),
            ["draft is not a JSON object"],
        )
        normalized = self.mod.normalize_draft(
            {
                "outline": ["标题"],
                "main_mechanisms": ["Engine.start"],
                "paragraphs": ["正文"],
                "tradeoffs": ["取舍"],
                "questions": ["问题"],
            }
        )
        self.assertEqual(normalized["outline"], [{"heading": "标题"}])
        self.assertEqual(normalized["main_mechanisms"], [{"entry": "Engine.start"}])
        self.assertEqual(normalized["paragraphs"], [{"text": "正文"}])
        self.assertEqual(normalized["tradeoffs"], [{"choice": "取舍"}])
        self.assertEqual(normalized["questions"], [{"question": "问题"}])

    def test_figure_notes_and_exercises_are_writable_slots_and_validated(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft["figure_notes"] = [
            {
                "kind": "call-flow",
                "title": "Engine.start 主路径",
                "caption": "展示 Engine.start 到 Job.run 的调用主线",
                "lead": "先看主干调用，再对照入口拦截分支",
            }
        ]
        draft["exercises"] = [
            {
                "prompt": "对照 org/example/core/Engine.java:22 说明失败分支",
                "hint": "关注 Job.run 的调用落点",
                "review": "复核 org/example/core/Engine.java:22 与 Job.run",
            }
        ]
        self.assertEqual(self.mod.validate_chapter_draft(draft, ctx), [])
        bad = copy.deepcopy(draft)
        bad["figure_notes"][0]["kind"] = "unknown"
        bad["figure_notes"][0]["title"] = "Engine.start 有 999 条路径"
        bad["exercises"][0]["prompt"] = ""
        problems = self.mod.validate_chapter_draft(bad, ctx)
        self.assertTrue(any("unknown kind" in p for p in problems), problems)
        self.assertTrue(any("numbers absent from the facts: 999" in p for p in problems), problems)
        self.assertTrue(any("exercise 1 missing prompt" in p for p in problems), problems)
        rendered = self.mod.render_chapter_draft(draft)
        self.assertIn("## 取舍", rendered)
        self.assertNotIn("取舍上，", rendered)
        state = self.mod._state(ctx)
        self.assertEqual(self.mod._text_problems("每个失败点都要重复一段回滚", ctx, state), [])

    def test_source_coordinate_must_belong_to_the_named_method(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        ctx["prompt_facts"]["source_excerpts"] = json.dumps(
            [
                {
                    "method": "start",
                    "anchor": "org/example/core/Engine.java:8",
                    "code": "```java\n// org/example/core/Engine.java:8-16\nvoid start() {}\n```",
                },
                {
                    "method": "run",
                    "anchor": "org/example/core/Engine.java:18",
                    "code": "```java\n// org/example/core/Engine.java:18-30\nvoid run() {}\n```",
                },
                {
                    "method": "orphan",
                    "anchor": "org/example/core/Job.java:4",
                    "code": "void orphan() {}",
                },
            ]
        )
        state = self.mod._state(ctx)
        wrong = self.mod._text_problems(
            "Engine.start 的失败返回在 `org/example/core/Engine.java:22`。", ctx, state
        )
        self.assertIn(
            "source coordinate org/example/core/Engine.java:22 belongs to run, not start",
            wrong,
        )
        declared = self.mod._text_problems(
            "Engine.start 的入口坐标是 `org/example/core/Engine.java:8`。", ctx, state
        )
        self.assertFalse(any("belongs to" in item for item in declared), declared)
        multi = self.mod._text_problems(
            "Engine.start 与 Engine.run 在 `org/example/core/Engine.java:22` 汇合。", ctx, state
        )
        self.assertFalse(any("belongs to" in item for item in multi), multi)
        missing_range = self.mod._text_problems(
            "Engine.orphan 位于 `org/example/core/Job.java:4`。", ctx, state
        )
        self.assertFalse(any("belongs to" in item for item in missing_range), missing_range)
        cross_sentence = self.mod._text_problems(
            "Engine.start 调用 Engine.run。失败返回在 `org/example/core/Engine.java:22`。",
            ctx,
            state,
        )
        self.assertIn(
            "source coordinate org/example/core/Engine.java:22 belongs to run, not start",
            cross_sentence,
        )

        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        draft["figure_notes"] = [
            {
                "kind": "call-flow",
                "title": "Engine.start 主路径",
                "caption": "展示 Engine.start 到 Job.run 的调用主线",
                "lead": "Engine.start 的失败返回在 `org/example/core/Engine.java:22`。",
            }
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any(
                item.startswith("figure note 1 lead:") and "belongs to run, not start" in item
                for item in problems
            ),
            problems,
        )

    def test_default_figure_leads_describe_reference_fields_and_branch_kinds(self):
        render = _fixture.load_module(self.root, "chapter_author_render", sub="ingest")
        data_model = render._figure_lead(1, 2, "核心类型图")
        self.assertIn("只列指针/map/slice/func 与核心类型引用字段", data_model)
        self.assertIn("不绘制 bool/int 等标量字段", data_model)
        call_flow = render._figure_lead(1, 3, "主路径图")
        self.assertIn("入口拦截", call_flow)
        self.assertIn("失败分支与非失败条件分支", call_flow)
        self.assertIn("步骤行内的实参求值不是独立主干步骤", call_flow)
        self.assertIn("求值可能的副作用计入所属步骤", call_flow)
        self.assertNotIn("只读且无副作用", call_flow)

    def test_tradeoffs_sharing_fixed_counterfactual_tail_are_rejected(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        base = dict(draft["tradeoffs"][0])
        draft["tradeoffs"] = [
            {
                **base,
                "constraint": f"约束 {index} 需要核对证据。",
                "choice": f"选择 {index} 落在可用坐标上。",
                "cost": f"代价 {index} 各有取舍；若改为另一方案，行为会变化。",
            }
            for index in range(1, 4)
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any("tradeoffs share the same fixed counterfactual tail" in p for p in problems),
            problems,
        )

    def test_repeated_sentence_across_summary_tradeoffs_questions_is_rejected(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        sentence = "Engine.start 与 Job.run 协作并记录状态变化。"
        draft["summary"] = sentence
        draft["tradeoffs"][0]["choice"] = sentence
        draft["questions"][0]["answer"] = sentence
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(any("repeated sentence across sections" in p for p in problems), problems)

    def test_exercise_repeating_body_coordinates_is_rejected(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        coords = (
            "`org/example/core/Engine.java:8`、`org/example/core/Engine.java:20`、"
            "`org/example/core/Engine.java:22`"
        )
        draft["paragraphs"][0]["text"] = (
            "Engine.start 在 " + coords + " 依次触发分配、失败断言与返回检查，形成可核验的主线。"
        )
        draft["exercises"] = [
            {
                "prompt": "对照 " + coords + " 说明主线。",
                "hint": "仍是这组坐标。",
                "review": "复核 " + coords + "。",
            }
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any("repeats coordinates already listed in body" in item for item in problems),
            problems,
        )

    def test_source_excerpts_include_same_file_callee_helper(self):
        from unittest import mock

        from ingest import chapter_author_context

        packages = {
            "demo": {
                "key_classes": [
                    {
                        "name": "Engine",
                        "rel": "org/example/core/Engine.java",
                        "api_lines": {"start": 8, "helper": 12},
                        "method_lines": {"start": 8, "helper": 12},
                    }
                ],
                "api_surface": [
                    {
                        "api": "start",
                        "rel": "org/example/core/Engine.java",
                        "line": 8,
                    }
                ],
            }
        }
        blocks = {
            ("org/example/core/Engine.java", 8): (
                "```java\n// org/example/core/Engine.java:8-10\nvoid start() { helper(); }\n```"
            ),
            ("org/example/core/Engine.java", 12): (
                "```java\n// org/example/core/Engine.java:12-16\nvoid helper() { run(); }\n```"
            ),
        }
        with mock.patch.object(
            chapter_author_context._excerpt,
            "complete_block",
            side_effect=lambda rel, line: blocks.get((rel, line), ""),
        ):
            excerpts = chapter_author_context._source_excerpts(
                packages, {"entries": ["Engine.start"], "core_methods": ["start"]}, limit=4
            )
        self.assertEqual([row["method"] for row in excerpts], ["start", "helper"])
        self.assertTrue(excerpts[1].get("helper"))
        self.assertNotIn("helper", excerpts[0])

    def test_cross_file_callees_resolve_private_package_declarations(self):
        from unittest import mock

        from ingest import chapter_author_context

        packages = {
            "demo": {
                "file_lines": {"tx.go": 120, "db.go": 900},
                "key_classes": [],
                "api_surface": [],
            }
        }

        def fake_locate(rel: str) -> str:
            if rel == "db.go":
                return "/tmp/db.go"
            raise FileNotFoundError(rel)

        with (
            mock.patch.object(chapter_author_context._excerpt, "locate", side_effect=fake_locate),
            mock.patch.object(
                chapter_author_context,
                "_file_declarations",
                return_value=(("DB", "allocate", 827),),
            ),
        ):
            targets = chapter_author_context._qualified_targets(packages)
            self.assertEqual(targets.get("db.allocate"), ("db.go", 827))
            rows = chapter_author_context._cross_file_callees(
                "func (tx *Tx) allocate(count int) { tx.db.allocate(count) }", "tx.go", targets
            )
        self.assertIn({"call": "db.allocate", "anchor": "db.go:827"}, rows)

    def test_cross_file_callee_snippets_include_callee_body(self):
        from ingest import chapter_author_context

        packages = {
            "demo": {
                "key_classes": [
                    {
                        "name": "Tx",
                        "rel": "tx.go",
                        "api_lines": {"writeMeta": 10},
                        "method_lines": {"writeMeta": 10},
                    }
                ],
                "api_surface": [{"api": "writeMeta", "rel": "tx.go", "line": 10}],
            }
        }
        blocks = {
            ("tx.go", 10): (
                "```go\n// tx.go:10-13\nfunc (tx *Tx) writeMeta() { tx.meta.write(p) }\n```"
            ),
            ("db.go", 1000): (
                "```go\n// db.go:1000-1012\n"
                "func (m *meta) write(p *page) { p.id = pgid(m.txid % 2) }\n```"
            ),
        }
        with (
            mock.patch.object(
                chapter_author_context,
                "_qualified_targets",
                return_value={"meta.write": ("db.go", 1000)},
            ),
            mock.patch.object(
                chapter_author_context._excerpt,
                "complete_block",
                side_effect=lambda rel, line: blocks.get((rel, line), ""),
            ),
        ):
            excerpts = chapter_author_context._source_excerpts(
                packages,
                {"entries": ["writeMeta"], "core_methods": ["writeMeta"]},
                limit=4,
            )
        callees = excerpts[0].get("callees") or []
        self.assertEqual(callees[0]["anchor"], "db.go:1000")
        self.assertIn("p.id = pgid(m.txid % 2)", callees[0]["snippet"])

    def test_exercise_review_cannot_list_source_coordinates(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        draft["exercises"] = [
            {
                "prompt": "对照 Engine.start 说明主线。",
                "hint": "看调用落点。",
                "review": "Commit 在 `org/example/core/Engine.java:8` 先写页再写元页。",
            }
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(any("exercise 1 review:" in p for p in problems), problems)

    def test_hybrid_public_api_section_covers_non_core_entry_behaviors(self):
        render = _fixture.load_module(self.root, "chapter_author_render", sub="ingest")
        ctx = self.mod.build_chapter_context("ch1-test.md")
        ctx["packages"]["org.example"]["key_classes"][0]["api"] = ["start", "stop"]
        with mock.patch(
            "ingest.design_behavior.entry_behavior_paragraph",
            return_value="`Engine.stop`（`org/example/core/Engine.java:30`）：边界说明",
        ):
            lines = render._behavior_lines(ctx)
        self.assertIn("### 其余公开入口行为", lines)
        self.assertTrue(any("Engine.stop" in line for line in lines))

    def test_helper_excerpt_must_be_explained_in_prose(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        rows = json.loads(ctx["prompt_facts"]["source_excerpts"])
        rows.append(
            {
                "method": "recursiveCheck",
                "anchor": "org/example/core/Engine.java:40",
                "code": "// org/example/core/Engine.java:40-44\nvoid recursiveCheck() {}",
                "helper": True,
            }
        )
        ctx["prompt_facts"]["source_excerpts"] = json.dumps(rows, ensure_ascii=False)
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any(
                "mechanism helper methods not explained in prose: recursiveCheck" in p
                for p in problems
            ),
            problems,
        )

    def test_exercise_repeating_another_exercise_coordinates_is_rejected(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        coords = (
            "`org/example/core/Engine.java:8`、`org/example/core/Engine.java:20`、"
            "`org/example/core/Engine.java:22`"
        )
        draft["exercises"] = [
            {"prompt": "第一题 " + coords, "hint": "看源码。", "review": "对照主路径。"},
            {"prompt": "第二题 " + coords, "hint": "看源码。", "review": "对照主路径。"},
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any("exercise 2 repeats coordinates listed in exercise 1" in p for p in problems),
            problems,
        )

    def test_repeated_long_sentence_across_two_paragraphs_is_rejected(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        sentence = "init 在构造事务时先复制一份元数据，再复制根桶，只有可写时才建立 pages 映射。"
        for row in draft.get("paragraphs") or []:
            if isinstance(row, dict):
                row["text"] = sentence + row["text"]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any("repeated sentence across paragraphs" in item for item in problems), problems
        )

    def test_question_and_tradeoff_repeating_body_coordinates_are_rejected(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        coords = (
            "`org/example/core/Engine.java:8`、`org/example/core/Engine.java:20`、"
            "`org/example/core/Engine.java:22`"
        )
        draft["paragraphs"][0]["text"] = (
            "Engine.start 在 " + coords + " 依次触发分配、失败断言与返回检查，形成可核验的主线。"
        )
        draft["questions"] = [
            {"question": "回顾 " + coords, "answer": "仍是这组坐标。", "fact_refs": []}
        ]
        draft["tradeoffs"] = [
            {
                "constraint": "取舍 " + coords,
                "choice": "保持顺序。",
                "cost": "代价可控。",
                "fact_refs": [],
            }
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(any(p.startswith("question 1 repeats coordinates") for p in problems))
        self.assertTrue(any(p.startswith("tradeoff 1 repeats coordinates") for p in problems))

    def test_figure_note_universal_rollback_claim_is_rejected(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        draft["figure_notes"] = [
            {
                "kind": "call-flow",
                "title": "Engine.start 主路径",
                "caption": "主干上每个返回错误的步骤都有一条指向 rollback 的边。",
                "lead": "先看主干调用，再对照入口拦截分支",
            }
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any("unproven failure-branch cleanup claim" in p for p in problems), problems
        )

    def test_exercise_review_repeating_body_sentence_is_rejected(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        sentence = "Engine.start 先分配页再写入元数据并记录统计。"
        draft["paragraphs"][0]["text"] = sentence + draft["paragraphs"][0]["text"]
        draft["exercises"] = [
            {
                "prompt": "对照 Engine.start 说明主线。",
                "hint": "看调用落点。",
                "review": sentence,
            }
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(any("repeated sentence across sections" in p for p in problems), problems)

    def test_repeated_sentence_across_exercises_is_rejected(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        sentence = "Engine.start 与 Job.run 协作并记录状态变化。"
        draft["exercises"] = [
            {"prompt": sentence, "hint": sentence, "review": sentence} for _ in range(3)
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(any("repeated sentence across sections" in p for p in problems), problems)

    def test_summary_universal_cleanup_claim_is_rejected(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        draft["summary"] = "主干任一步出错就转入 rollback 并关闭事务。"
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any(p.startswith("summary:") and "cleanup claim" in p for p in problems), problems
        )

    def test_architecture_figure_note_cannot_claim_unit_or_entry_counts(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        draft["figure_notes"] = [
            {
                "kind": "architecture",
                "title": "系统地图",
                "caption": "Engine 含 2 个公开单元、公开入口合计 20 个。",
            }
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any("do not claim unit or public-entry counts" in p for p in problems), problems
        )

    def test_architecture_figure_note_cannot_describe_single_unit(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        draft["figure_notes"] = [
            {
                "kind": "architecture",
                "title": "系统地图",
                "caption": "图中列出 Engine 与 Job 两张卡片。",
            }
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any("describe files and dependencies instead of `Engine`" in p for p in problems),
            problems,
        )

    def test_architecture_figure_note_may_name_units_without_claiming_boxes(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        draft["figure_notes"] = [
            {
                "kind": "architecture",
                "title": "系统地图",
                "caption": "Engine 负责调度主路径，调用落在 Job.run 上。",
            }
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertFalse(
            any("describe files and dependencies instead of" in p for p in problems), problems
        )

    def test_fdatasync_condition_must_name_nosync_and_ignorenosync(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        draft["paragraphs"][0]["text"] = "Engine.start 按条件调用 fdatasync，然后再写元页。"
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any(
                "fdatasync condition must name both NoSync and IgnoreNoSync" in p for p in problems
            ),
            problems,
        )

    def test_data_model_figure_note_cannot_claim_total_field_count(self):
        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        draft["figure_notes"] = [
            {
                "kind": "data-model",
                "title": "Tx 与 TxStats 的字段分工",
                "caption": "TxStats 的十二个字段记录开销。",
            }
        ]
        problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(any("do not claim a total field count" in p for p in problems), problems)

    def test_branch_order_claim_against_planned_position_is_rejected(self):
        from unittest import mock

        ctx = self.mod.build_chapter_context("ch1-test.md")
        draft = copy.deepcopy(ctx["fallback_draft"])
        draft.pop("deterministic", None)
        draft["paragraphs"][0]["text"] = "tx.write 之后调用 tx.Check，此时 tx.writeMeta 已经执行。"
        steps = {1: "tx.root.rebalance", 2: "tx.write", 3: "tx.writeMeta"}
        branches = [
            (
                "tx.Check",
                3,
                "主干条件分支：tx.db.StrictMode；位于主干第 2 步与第 3 步之间",
            )
        ]
        prose = importlib.import_module("ingest.chapter_author_prose")
        with mock.patch.object(prose, "_flow_step_order", return_value=(steps, branches)):
            problems = self.mod.validate_chapter_draft(draft, ctx)
        self.assertTrue(
            any("branch order contradicts source order" in p for p in problems), problems
        )

    def test_exercise_render_adds_type_and_difficulty_markers(self):
        render = _fixture.load_module(self.root, "chapter_author_render", sub="ingest")
        lines = render._draft_exercise_lines(
            {
                "exercises": [
                    {"prompt": "说明 Commit 的主干。", "hint": "看坐标。", "review": "见 §3.3。"},
                    {"prompt": "说明 Check 的顺序。", "hint": "看坐标。", "review": "见 §3.4。"},
                ]
            }
        )
        self.assertTrue(lines[0].startswith("**1. 🟢★ 说明 Commit"), lines[0])
        self.assertTrue(any(line.startswith("**2. 🟢★★ ") for line in lines), lines)


class FurtherReadingTest(unittest.TestCase):
    def test_further_reading_names_the_chapter_mechanism(self):
        module = importlib.import_module("ingest.chapter_author_render")
        draft = {"main_mechanisms": [{"entry": "Commit", "anchor": "tx.go:144"}]}
        numbering = {"ch1.md": [1], "ch2.md": [2]}
        titles = {"ch1.md": ["一"], "ch2.md": ["二"]}
        with (
            mock.patch.object(module._config, "chapter_numbering", return_value=numbering),
            mock.patch.object(module._config, "chapter_titles", return_value=titles),
        ):
            lines = module._further_lines({}, 1, draft)
        text = "\n".join(lines)
        self.assertIn("Commit（tx.go:144）", text)
        self.assertNotIn("对照本章的调用终点", text)


if __name__ == "__main__":
    unittest.main()
    unittest.main()
