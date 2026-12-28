#!/usr/bin/env python3
"""Section rendering above the single-package case: truncated maps, empty type
tables, chapters whose glossary hit nobody cites, and combined chapter files.

Each case feeds the renderer the facts a larger book produces — the branches no
fixture chapter reaches on its own.
"""

from __future__ import annotations

import contextlib
import os
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


def package(lines: int, *, summary: str = "示例包", classes: int = 1) -> dict:
    """One package entry as the outline carries it."""
    return {
        "lines": lines,
        "files": 2,
        "summary": summary,
        "depends_on": {"org.example.core": 3},
        "key_classes": [
            {
                "name": f"Widget{index}",
                "lines": max(1, lines // 4),
                "public_methods": index + 1,
                "summary": "示例类型",
                "rel": f"org/example/Widget{index}.java",
                "api": ["run"],
                "api_lines": {"run": 8},
            }
            for index in range(classes)
        ],
    }


class SectionsCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.chapters = _fixture.load_module(self.root, "chapters")
        # the module instance `chapters` itself calls, so a patch lands where it reads
        self.body = self.chapters.chapter_body

    def terms(self, cn: int, packages: dict, number: int):
        """The term block lives in `ingest/lead_sections`; the two readers come from here."""
        return self.body.lead_sections.term_sections(
            cn,
            packages,
            number,
            hits=self.body._glossary_hits,
            cited=self.body.glossary_terms_for_chapter,
        )

    def ctx(self, cn: int, packages: dict, invariant_words: tuple[str, ...] = ()) -> dict:
        ordered = sorted(packages.items(), key=lambda kv: -kv[1]["lines"])
        total = sum(info["lines"] for info in packages.values()) or 1
        return self.body._chapter_context(cn, packages, ordered, total, invariant_words)


class PackageMapTest(SectionsCase):
    def test_packages_past_the_table_limit_are_named_in_one_line(self):
        packages = {f"org.example.p{index:02d}": package(100 - index) for index in range(14)}
        with mock.patch.object(
            self.body,
            "_generation",
            return_value={"max_packages_per_table": 12, "max_classes_per_package": 1},
        ):
            text = "\n".join(self.body._map_sections(2, packages, self.ctx(2, packages)))
        self.assertIn("其余 2 个包规模较小", text)
        self.assertIn("`org.example.p13`", text)

    def test_an_empty_package_mapping_gets_an_empty_chapter_sentence(self):
        text = "\n".join(self.body._map_sections(1, {}, self.ctx(1, {})))
        self.assertIn("## 1.1 模块版图", text)
        self.assertIn("本章暂无源码包可列出。", text)
        self.assertNotIn("还有 0 个包", text)
        self.assertNotIn("`—`", text)

    def test_map_intro_renders_the_configured_package_and_topline_facts(self):
        packages = {"org.example": package(80)}
        with mock.patch.object(
            self.body, "_generation", return_value={"max_packages_per_table": 12}
        ):
            text = "\n".join(self.body._map_sections(2, packages, self.ctx(2, packages)))
        self.assertNotIn("{toplines}", text)
        self.assertIn("第2章覆盖 1 个包", text)

    def test_summary_does_not_repeat_the_same_coverage_sentence(self):
        packages = {"org.example": package(80)}
        text = "\n".join(self.body._summary_sections(2, packages, self.ctx(2, packages), 4))
        self.assertEqual(text.count("本章覆盖"), 1)
        self.assertNotIn("本章覆盖 1 个包、80 行；", text)
        self.assertIn("规模上", text)

    def test_summary_converges_scale_numbers_to_declaration_sections(self):
        packages = {"org.example": package(80)}
        lines = self.body._summary_sections(2, packages, self.ctx(2, packages), 4)
        summary = "\n".join(lines).split("## 2.5 ", 1)[0]
        types_ref = self.body.reference_brief.section_ref("core_types", 2)
        api_ref = self.body.reference_brief.section_ref("api_coords", 2)
        self.assertIn(types_ref, summary)
        self.assertIn(api_ref, summary)
        self.assertNotIn("80 行", summary)
        self.assertNotIn("个公开入口", summary)
        for ungrounded in ("设计上", "代价", "维护一致性"):
            self.assertNotIn(ungrounded, summary)

    def test_template_padding_is_grounded_and_never_repeats_rounds(self):
        packages = {"org.example": package(80)}
        ctx = self.ctx(1, packages)
        ctx["cross"] = ("2", "核心")
        with mock.patch.object(
            self.body,
            "_generation",
            return_value={"checklist_items": 9, "exercises_per_chapter": 9},
        ):
            checklist = "\n".join(self.body._checklist_sections(1, packages, ctx, 4))
            exercises = "\n".join(self.body.exercise_block(1, list(packages.items())))
        for text in (checklist, exercises):
            self.assertNotIn("复查第", text)
            self.assertNotIn("轮）", text)
            self.assertNotIn("第1个入口", text)

    def test_a_package_without_key_classes_gets_no_type_table(self):
        packages = {
            "org.example.rich": package(300, classes=2),
            "org.example.bare": {**package(10), "key_classes": []},
        }
        with mock.patch.object(
            self.body, "_generation", return_value={"max_classes_per_package": 1}
        ):
            text = "\n".join(self.body._map_sections(1, packages, self.ctx(1, packages)))
        self.assertIn("### 1.2.1 `org.example.rich`", text)
        self.assertNotIn("### 1.2.2", text)


class TermBlockTest(SectionsCase):
    def test_term_lines_define_the_term_instead_of_only_linking_it(self):
        packages = {"org.example": package(50, summary="ACID 事务的载体")}
        terms, _number = self.terms(1, packages, 4)
        bullet = next(line for line in terms if line.startswith("- **ACID**"))
        self.assertIn("事务特性", bullet)
        self.assertNotIn("对应条目", bullet)

    def test_term_line_takes_its_definition_from_unit_evidence(self):
        packages = {"org.example": package(50)}
        lead = _fixture.load_module(self.root, "lead_sections")
        index = lead.lead_terms.evidence_index(packages)
        line = lead.lead_terms.term_line(
            "Widget0", 1, packages=packages, definitions={}, evidence=index
        )
        self.assertIn("Widget0", line)
        self.assertIn("示例类型", line)

    def test_a_chapter_no_glossary_entry_cites_keeps_the_plain_summary_number(self):
        packages = {"org.example": package(50, summary="与术语无关的包")}
        terms, cn_summary = self.terms(9, packages, 4)
        self.assertEqual(terms, [])
        self.assertEqual(cn_summary, 4)

    def test_a_cited_term_already_seen_in_the_prose_is_not_listed_twice(self):
        packages = {"org.example": package(50, summary="ACID 事务的载体")}
        terms, cn_summary = self.terms(1, packages, 4)
        bullets = [line for line in terms if line.startswith("- **ACID**")]
        self.assertEqual(len(bullets), 1)
        self.assertIn("第1章", bullets[0])
        self.assertEqual(cn_summary, 5)


class DeepDiveTemplateTest(SectionsCase):
    def test_a_template_list_drives_the_deep_reading_block(self):
        packages = {"org.example": package(80)}
        with mock.patch.object(
            self.body, "_templates", return_value={"deep_dive": ["- 深读 `{top}`（{share}%）"]}
        ):
            text = "\n".join(self.body._deep_dive_sections(1, self.ctx(1, packages), 2))
        self.assertIn("## 1.4 深读要点", text)
        self.assertIn("- 深读 `org.example`（100%）", text)

    def test_an_unknown_template_key_stays_literal(self):
        packages = {"org.example": package(80)}
        with mock.patch.object(
            self.body, "_templates", return_value={"deep_dive": ["- {not_a_fact}"]}
        ):
            text = "\n".join(self.body._deep_dive_sections(1, self.ctx(1, packages), 2))
        self.assertIn("- {not_a_fact}", text)


class SinglePackageProseTest(SectionsCase):
    def test_single_package_prose_has_no_duplicate_comparisons_or_unknown_prefix(self):
        packages = {"org.example": package(80, summary="示例包")}
        ctx = self.ctx(1, packages)
        ctx["cross"] = ("2", "核心")
        trade = self.body._tradeoff_sections(1, ctx, 2)
        reading, _ = self.body._reading_sections(1, "2", "核心", ctx)
        aspect = self.body._aspect_sections(1, ctx, 4)
        checklist = self.body._checklist_sections(1, packages, ctx, 4)
        deep = self.body._deep_dive_sections(1, ctx, 2)
        mapping = self.body._map_sections(1, packages, ctx)
        text = "\n".join(trade + reading + aspect + checklist + deep + mapping)
        self.assertNotIn("unknown", text)
        self.assertNotIn("还有 0 个包", text)
        self.assertNotIn("`org.example` 与 `org.example`", text)
        self.assertNotIn("与 `org.example`（", text)
        self.assertNotIn("对照 `org.example`", text)

    def test_single_package_types_intro_states_the_only_package(self):
        packages = {"org.example": package(80, summary="示例包")}
        with mock.patch.object(
            self.body, "_generation", return_value={"max_classes_per_package": 4}
        ):
            text = "\n".join(self.body._map_sections(1, packages, self.ctx(1, packages)))
        self.assertIn("## 1.2 核心类型", text)
        self.assertIn("下表列出 `org.example` 的前 1 个类型", text)
        self.assertNotIn("还有 0 个包", text)
        self.assertIn("### 1.2.1 `org.example`", text)

    def test_single_package_types_intro_count_comes_from_actual_rows(self):
        packages = {"org.example": package(80, classes=3)}
        with mock.patch.object(
            self.body, "_generation", return_value={"max_classes_per_package": 6}
        ):
            text = "\n".join(self.body._map_sections(1, packages, self.ctx(1, packages)))
        self.assertIn("下表列出 `org.example` 的前 3 个类型", text)
        self.assertNotIn("前 6 个类型", text)
        table = text.split("| 类型 | 行数 | 公开方法 | 职责 |")[1]
        rows = [line for line in table.splitlines() if line.startswith("| `")]
        self.assertEqual(len(rows), 3)

    def test_unknown_template_prefix_falls_back_without_leaking_unknown(self):
        packages = {"org.example": package(80)}
        ctx = self.ctx(1, packages)
        self.assertEqual(ctx["facts"]["top"], "org.example")
        with (
            mock.patch.object(self.body, "_pkg_prefix", return_value="unknown"),
            mock.patch.object(
                self.body,
                "_templates",
                return_value={"deep_dive": ["- 依赖 {deps} 个{scope}包（{prefix}）"]},
            ),
        ):
            text = "\n".join(self.body._deep_dive_sections(1, ctx, 2))
        self.assertNotIn("unknown", text)
        self.assertIn("外部依赖", text)


class CombinedChapterFileTest(SectionsCase):
    """One file, two chapter numbers: packages split, titles cross-referenced."""

    def setUp(self):
        super().setUp()
        self.spec = {"ch2-test.md": [(3, "上半章"), (4, "下半章")]}
        patcher = mock.patch.dict(self.chapters.CHAPTER_SPEC, self.spec, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def chapter(self, packages: dict) -> dict:
        return {"file": "ch2-test.md", "source_lines": 400, "packages": packages}

    def test_packages_are_split_across_the_numbers_he_spec_names(self):
        packages = {"org.example.a": package(300), "org.example.b": package(100)}
        text = self.chapters.render_chapter(self.chapter(packages))
        self.assertIn("# 第3章 上半章", text)
        self.assertIn("# 第4章 下半章", text)
        self.assertIn("详见第4章《下半章》", text)
        # the last chapter in a file/table has no later chapter to point at
        self.assertIn("详见第3章《上半章》", text)
        self.assertNotIn("第5章", text)

    def test_a_leading_paragraph_without_the_quote_mark_still_reads_as_a_note(self):
        with mock.patch.object(self.body, "prose", return_value="导读只有一句话。"):
            text = self.chapters.render_chapter(self.chapter({"org.example.a": package(50)}))
        self.assertIn("> **本章导读**：导读只有一句话。", text)

    def test_an_unknown_chapter_file_renders_nothing(self):
        self.assertEqual(
            self.chapters.render_chapter(
                {"file": "ch9-unknown.md", "source_lines": 1, "packages": {}}
            ),
            "",
        )



class CrossChapterReferenceTest(SectionsCase):
    """Generated `详见第N章《…》` pointers follow the whole book, not one file."""

    def render(self, file: str, packages: dict) -> str:
        return self.chapters.render_chapter(
            {"file": file, "source_lines": 80, "packages": packages}
        )

    def test_next_chapter_title_comes_from_the_full_book_table(self):
        first = self.render("ch1-test.md", {"org.example": package(80)})
        second = self.render("ch2-test.md", {"org.example.core": package(80)})
        self.assertIn("详见第2章《核心模块》", first)
        self.assertNotIn("《示例总览》", first.split("详见第2章", 1)[1].splitlines()[0])
        self.assertIn("详见第1章《示例总览》", second)
        self.assertNotIn("第3章", second)

    def test_every_generated_reference_resolves_to_an_existing_chapter(self):
        import re

        titles = {1: "示例总览", 2: "核心模块"}
        for file, packages in (
            ("ch1-test.md", {"org.example": package(80)}),
            ("ch2-test.md", {"org.example.core": package(80)}),
        ):
            text = self.render(file, packages)
            refs = re.findall(r"详见第(\d+)章《([^》]+)》", text)
            self.assertGreaterEqual(len(refs), 2, (file, refs))
            for number, title in refs:
                self.assertEqual(titles.get(int(number)), title, (file, number, title))

    def test_cross_index_and_further_reading_headings_do_not_collide(self):
        import re

        # ch2 carrying a package owned by ch1 renders the cross-index block too
        text = self.render("ch2-test.md", {"org.example": package(80)})
        headings = re.findall(r"(?m)^## (\S+) ", text)
        self.assertEqual(len(headings), len(set(headings)), headings)
        self.assertIn("跨章索引", text)
        self.assertIn("延展阅读", text)


class SummaryAndExerciseTest(SectionsCase):
    def render(self, packages: dict) -> str:
        return self.chapters.render_chapter(
            {"file": "ch1-test.md", "source_lines": 80, "packages": packages}
        )

    def test_summary_names_core_units_and_main_mechanism(self):
        packages = {"org.example": package(80)}
        packages["org.example"]["paths"] = [
            {
                "entry": "Widget0.run",
                "entry_rel": "org/example/Widget0.java",
                "entry_line": 8,
                "sink": "Widget0.render",
                "sink_rel": "org/example/Widget0.java",
                "sink_line": 20,
                "hops": 1,
                "steps": [],
            }
        ]
        text = self.render(packages)
        summary = text.split("### 1.13.1 本章小结", 1)[1]
        self.assertIn("核心单元包括 `Widget0`", summary)
        self.assertIn("主路径围绕机制", summary)

    def test_one_line_zero_entry_declarations_do_not_become_exercises(self):
        import importlib

        sections = importlib.import_module("ingest.chapter_sections")
        info = {
            "key_classes": [
                {"name": "Tiny", "kind": "type", "lines": 1, "api": [], "api_lines": {}},
                {"name": "Substantive", "kind": "type", "lines": 12, "api": [], "api_lines": {}},
            ]
        }
        self.assertEqual([u["name"] for u in sections._zero_entry_units(info)], ["Substantive"])


class ExcerptDedupeTest(SectionsCase):
    def test_same_source_excerpt_is_fenced_once_per_chapter(self):
        ctx: dict = {}
        unit = {"anchor": "db.go:660", "name": "Batch", "rel": "db.go"}
        block = ["```go", "// db.go:660-663", "func Batch() {}", "```"]
        design = self.body.design_sections
        with mock.patch("ingest.design_excerpts.excerpt_block", return_value=block):
            first = design._excerpt_lines(1, 2, 1, [unit], ctx=ctx)
            second = design._excerpt_lines(1, 3, 1, [unit], ctx=ctx)
        self.assertEqual(first.count("```go"), 1)
        self.assertEqual(second, [])


class ApiSectionTest(SectionsCase):
    def api_text(self, packages: dict) -> str:
        return "\n".join(self.body._api_sections(1, self.ctx(1, packages)))

    def many_rows(self, per_package: int) -> dict:
        """Two packages, each with `per_package` entries that all carry a line number."""
        packages = {f"org.example.p{index}": package(100 - index) for index in range(2)}
        for info in packages.values():
            info["key_classes"] = [
                {**info["key_classes"][0], "name": f"Widget{row}"} for row in range(per_package)
            ]
        return packages

    def test_a_capped_coordinate_table_names_what_it_left_out(self):
        with mock.patch.object(self.body, "MAX_TABLE_ROWS", 2):
            text = self.api_text(self.many_rows(3))
        self.assertIn("最多列出 2 行", text)
        self.assertIn("只列出 `org.example.p0`（2 条）", text)
        self.assertIn("其余 4 条（`org.example.p0`（1 条）、`org.example.p1`（3 条））", text)

    def test_a_coordinate_table_that_fits_promises_nothing_more(self):
        text = self.api_text(self.many_rows(2))
        self.assertIn("4 个公开入口的坐标全部列出", text)
        self.assertIn("共 4 条坐标", text)
        self.assertNotIn("不在表内", text)

    def test_index_fences_use_the_file_chapter_key_not_the_chapter_number(self):
        packages = self.many_rows(1)
        for info in packages.values():
            info["api_surface"] = [
                {
                    "unit": "Widget0",
                    "api": f"run{row}",
                    "kind": "method",
                    "rel": "org/example/Widget0.java",
                    "line": row + 8,
                }
                for row in range(3)
            ]
        ctx = self.ctx(2, packages)
        ctx["chapter_key"] = "ch1-2"
        with mock.patch.object(self.body, "MAX_TABLE_ROWS", 2):
            text = "\n".join(self.body._api_sections(2, ctx))
        self.assertIn("<!-- 围栏 ch1-2:", text)
        self.assertNotIn("<!-- 围栏 ch-2:", text)

    def test_a_class_without_a_source_file_is_left_out_of_the_entry_table(self):
        packages = {"org.example": package(80)}
        packages["org.example"]["key_classes"][0]["rel"] = ""
        text = self.api_text(packages)
        self.assertNotIn("Widget0.run()", text)
        self.assertNotIn("org/example/...", text)
        self.assertIn("本章没有可列出的公开入口坐标。", text)
        self.assertNotIn("下表把公开入口", text)
        self.assertNotIn("条坐标", text)

    def test_unit_surface_index_lists_every_public_substantive_unit(self):
        package_info = package(80)
        package_info["unit_surface"] = [
            {
                "unit": f"Widget{row}",
                "kind": "type",
                "rel": f"org/example/Widget{row}.java",
                "line": row + 1,
            }
            for row in range(8)
        ]
        text = self.api_text({"org.example": package_info})
        self.assertIn("#### 1.3.3.1 实质单元索引", text)
        for row in range(8):
            self.assertIn(f"`Widget{row}`", text)
            self.assertIn(f"org/example/Widget{row}.java:{row + 1}", text)

    def test_surface_coordinate_table_carries_a_concise_purpose(self):
        package_info = package(80)
        package_info["api_surface"] = [
            {
                "unit": "Widget0",
                "api": "call0",
                "kind": "method",
                "rel": "org/example/Widget0.java",
                "line": 1,
                "summary": "Computes the widget value.",
            }
        ]
        text = self.api_text({"org.example": package_info})
        self.assertIn("| 入口 | 源码坐标 | 职责/用途 |", text)
        self.assertIn("Computes the widget value", text)

    def test_capped_surface_coordinate_table_lists_remaining_entries(self):
        package_info = package(80)
        package_info["api_surface"] = [
            {
                "unit": f"Widget{row}",
                "api": f"call{row}",
                "kind": "method",
                "rel": f"org/example/Widget{row}.java",
                "line": row + 1,
            }
            for row in range(4)
        ]
        with mock.patch.object(self.body, "MAX_TABLE_ROWS", 2):
            text = self.api_text({"org.example": package_info})
        self.assertIn("下表列出前 2 项入口与源码坐标；其余入口列在表后", text)
        self.assertIn("其余公开入口与源码坐标：", text)
        for row in range(4):
            self.assertIn(f"`Widget{row}.call{row}()`", text)

    def test_guide_ranks_candidates_per_package_and_keeps_duty_whole(self):
        packages = {}
        for pkg_index, (pkg, lines) in enumerate(
            [("org.example.p0", 120), ("org.example.p1", 100)]
        ):
            info = package(lines)
            template = info["key_classes"][0]
            info["key_classes"] = [
                {
                    **template,
                    "name": f"Type{pkg_index}A",
                    "lines": 60,
                    "summary": "Tx represents a read-only or read/write transaction on the database.",
                },
                {**template, "name": f"Type{pkg_index}B", "lines": 20, "summary": "短职责"},
            ]
            packages[pkg] = info
        text = self.api_text(packages)
        self.assertNotIn("包内排名", text)
        self.assertEqual(text.count("本章规模第 1"), 2)
        self.assertEqual(text.count("本章规模第 2"), 2)
        self.assertNotIn("职责见 §", text)
        self.assertNotIn("transaction on。", text)

    def test_private_units_never_fall_back_into_the_public_index(self):
        package_info = package(80)
        package_info["key_classes"] = [
            {**package_info["key_classes"][0], "name": f"Hidden{row}", "public": False}
            for row in range(8)
        ]
        text = self.api_text({"org.example": package_info})
        self.assertNotIn("实质单元索引", text)
        self.assertNotIn("本章公开的实质单元", text)

    def test_an_entry_without_a_line_number_keeps_the_file_coordinate(self):
        packages = {"org.example": package(80)}
        packages["org.example"]["key_classes"][0]["api_lines"] = {}
        text = self.api_text(packages)
        self.assertIn("`Widget0.run()`", text)
        self.assertIn("`org/example/Widget0.java`", text)
        # no line number means no row in the coordinate appendix
        self.assertNotIn("源码坐标明细", text)


class RiskSectionTest(SectionsCase):
    """§3.3/§3.4: what the packages raise, and what must hold."""

    def with_rows(
        self,
        package: dict,
        failures: list[dict] | None = None,
        invariants: list[dict] | None = None,
    ) -> dict:
        return {**package, "failures": failures or [], "invariants": invariants or []}

    def rows(self, count: int, **overrides) -> list[dict]:
        return [
            {
                "type": "DbException",
                "mode": "throw",
                "reason": f"CODE_{index}",
                "rel": "org/example/Widget0.java",
                "line": index + 1,
                **overrides,
            }
            for index in range(count)
        ]

    def text(self, packages: dict, cap: int = 20, words: tuple[str, ...] = ()) -> str:
        ctx = self.ctx(1, packages, words)
        with mock.patch.object(self.body, "MAX_TABLE_ROWS", cap):
            return "\n".join(
                self.body.risk_sections(
                    1, ctx, table=self.body._table, mark=self.body._gen, cap=cap
                )
            )

    def test_a_throw_site_becomes_one_row_with_its_coordinate(self):
        text = self.text(
            {
                "org.example": self.with_rows(
                    package(80), failures=self.rows(1, mode="throw", reason="ENUM_EMPTY")
                )
            }
        )
        self.assertIn(
            "| `DbException` | `throw` | ENUM_EMPTY | `org/example/Widget0.java:1` |", text
        )

    def test_a_declared_throws_row_prints_a_dash_where_the_source_states_no_trigger(self):
        text = self.text(
            {
                "org.example": self.with_rows(
                    package(80), failures=self.rows(1, mode="throws", reason="")
                )
            }
        )
        self.assertIn("| `DbException` | 声明 `throws` | — |", text)

    def test_an_assert_and_a_comment_are_labelled_apart(self):
        invariants = [
            {"kind": "assert", "text": "v > 0", "rel": "org/example/Widget0.java", "line": 3},
            {
                "kind": "comment",
                "text": "must stay positive",
                "rel": "org/example/Widget0.java",
                "line": 9,
            },
        ]
        text = self.text({"org.example": self.with_rows(package(80), invariants=invariants)})
        self.assertIn("| `assert` | `v > 0` | `org/example/Widget0.java:3` |", text)
        self.assertIn("| 注释 | `must stay positive` | `org/example/Widget0.java:9` |", text)
        self.assertIn("`assert` 1 条、注释 1 条", text)

    def test_a_capped_block_names_the_rows_it_left_out(self):
        packages = {
            "org.example.p0": self.with_rows(package(100), failures=self.rows(3)),
            "org.example.p1": self.with_rows(package(50), failures=self.rows(2)),
        }
        text = self.text(packages, cap=2)
        self.assertIn("5 条失败入口", text)
        self.assertIn("最多列出 2 行", text)
        # one row per package in turn, so the second package is in the table at all
        self.assertIn("按包轮流取行", text)
        self.assertIn("`org.example.p0`（1 条）、`org.example.p1`（1 条）", text)
        self.assertIn("其余 3 条不在表内", text)

    def test_a_block_that_fits_promises_nothing_more(self):
        text = self.text({"org.example": self.with_rows(package(80), failures=self.rows(1))})
        self.assertIn("1 条失败入口", text)
        self.assertIn("全部列出", text)
        self.assertNotIn("不在表内", text)

    def test_a_package_without_rows_renders_an_empty_block_instead_of_failing(self):
        text = self.text({"org.example": self.with_rows(package(80))})
        self.assertIn("没有记录失败入口", text)
        self.assertIn("没有记录不变量", text)
        self.assertNotIn("| 源码坐标 |", text)

    def test_the_invariant_lead_in_names_the_words_the_scan_matched(self):
        invariants = [
            {
                "kind": "comment",
                "text": "must stay positive",
                "rel": "org/example/Widget0.java",
                "line": 9,
            }
        ]
        text = self.text(
            {"org.example": self.with_rows(package(80), invariants=invariants)},
            words=("never", "must"),
        )
        self.assertIn("由 never / must 这组词匹配而来", text)
        self.assertIn("不是源码里全部的不变量", text)

    def test_a_long_cell_does_not_claim_a_truncation_placeholder(self):
        text = self.text({"org.example": self.with_rows(package(80), failures=self.rows(1))})
        self.assertNotIn("…", text)
        self.assertIn("下表全部列出", text)

    def test_the_skeleton_marks_both_blocks_under_their_own_headings(self):
        packages = {"org.example": self.with_rows(package(80), failures=self.rows(1))}
        text = self.chapters.render_chapter(
            {"file": "ch1-test.md", "source_lines": 80, "packages": packages}
        )
        self.assertIn("### 1.8.4 失败路径", text)
        self.assertIn("<!-- generated:failure -->", text)
        self.assertIn("### 1.8.5 不变量", text)
        self.assertIn("<!-- generated:invariants -->", text)
        self.assertNotIn("## 1.8.6", text)

    def test_a_chain_that_both_ends_are_in_the_tree_gets_its_own_block(self):
        paths = [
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
        packages = {"org.example": {**self.with_rows(package(80)), "paths": paths}}
        text = self.text(packages)
        self.assertIn("### 1.3.5 调用路径", text)
        self.assertIn("`org/example/Store.java:9`", text)

    def test_a_broken_chain_names_where_resolution_stopped(self):
        mod = _fixture.load_module(self.root, "risk_sections")
        rows = mod.path_rows(
            [
                (
                    "org.example",
                    {
                        "paths": [
                            {
                                "entry": "run",
                                "entry_rel": "org/example/Widget0.java",
                                "entry_line": 3,
                                "sink": "Elsewhere.go",
                                "sink_rel": "",
                                "sink_line": 0,
                                "hops": 0,
                                "broken_at": "Elsewhere.go",
                            }
                        ]
                    },
                )
            ]
        )
        self.assertIn("静态解析中断于 `Elsewhere.go`", rows[0][2])
        self.assertEqual(rows[0][4], mod.UNKNOWN_CELL)

    def test_an_exception_or_a_utility_sink_is_not_a_flow(self):
        mod = _fixture.load_module(self.root, "risk_sections")

        def chain(sink: str) -> dict:
            return {
                "entry": "run",
                "entry_rel": "a/A.java",
                "entry_line": 1,
                "sink": sink,
                "sink_rel": "a/B.java",
                "sink_line": 2,
                "hops": 1,
            }

        rows = mod.path_rows([("a", {"paths": [chain("DbException.get"), chain("Utils.fill")]})])
        self.assertEqual(rows, [])

    def test_intermediate_site_comes_from_the_call_step_not_the_sink(self):
        mod = _fixture.load_module(self.root, "risk_sections")
        rows = mod.path_rows(
            [
                (
                    "a",
                    {
                        "paths": [
                            {
                                "entry": "check",
                                "entry_rel": "tx.go",
                                "entry_line": 383,
                                "sink": "freelist.free_count",
                                "sink_rel": "freelist.go",
                                "sink_line": 41,
                                "hops": 2,
                                "steps": [
                                    {
                                        "call": "freelist.count",
                                        "rel": "tx.go",
                                        "line": 386,
                                        "decl_rel": "freelist.go",
                                        "decl_line": 36,
                                    },
                                    {
                                        "call": "freelist.free_count",
                                        "rel": "freelist.go",
                                        "line": 37,
                                        "decl_rel": "freelist.go",
                                        "decl_line": 41,
                                    },
                                ],
                                "broken_at": "",
                            }
                        ]
                    },
                )
            ]
        )
        self.assertEqual(rows[0][5], "`freelist.count`（`tx.go:386`）")

    def test_the_same_entry_to_sink_is_one_row(self):
        mod = _fixture.load_module(self.root, "risk_sections")
        one = {
            "entry": "run",
            "entry_rel": "a/A.java",
            "entry_line": 1,
            "sink": "B.step",
            "sink_rel": "a/B.java",
            "sink_line": 2,
            "hops": 1,
        }
        self.assertEqual(len(mod.path_rows([("a", {"paths": [one, dict(one)]})])), 1)

    def test_a_cell_that_is_not_a_number_sorts_last(self):
        mod = _fixture.load_module(self.root, "risk_sections")
        self.assertEqual(mod._as_int("not a number"), 0)
        self.assertEqual(mod._as_int("7"), 7)

    def test_the_cap_stops_the_turn_taking_mid_round(self):
        packages = {
            "org.example.p0": self.with_rows(package(60), failures=self.rows(1)),
            "org.example.p1": self.with_rows(package(50), failures=self.rows(1)),
            "org.example.p2": self.with_rows(package(40), failures=self.rows(1)),
        }
        text = self.text(packages, cap=2)
        self.assertIn("最多列出 2 行", text)

    def test_an_exhausted_package_is_skipped_in_the_next_round(self):
        packages = {
            "org.example.p0": self.with_rows(package(60), failures=self.rows(1)),
            "org.example.p1": self.with_rows(package(50), failures=self.rows(3)),
        }
        text = self.text(packages, cap=3)
        self.assertIn("最多列出 3 行", text)

    def test_a_failure_mode_outside_the_labels_adds_no_breakdown(self):
        text = self.text(
            {"org.example": self.with_rows(package(80), failures=self.rows(1, mode="custom"))}
        )
        self.assertIn("1 条失败入口。", text)

    def test_an_invariant_kind_outside_the_labels_adds_no_breakdown(self):
        invariants = [{"kind": "todo", "text": "x", "rel": "", "line": 1}]
        text = self.text({"org.example": self.with_rows(package(80), invariants=invariants)})
        self.assertIn("1 条不变量。", text)


class ProseCleanupTest(SectionsCase):
    def test_marker_only_lines_do_not_join_the_paragraph(self):
        reply = ">\n本章先看目录结构，再看两条调用链之间的关系与边界。"
        with mock.patch("lib._llm.complete", return_value=reply):
            text = self.body.prose("lead", "备用句子", enabled=True)
        self.assertEqual(text, "本章先看目录结构，再看两条调用链之间的关系与边界。")


class BackfeedShapesTest(SectionsCase):
    """The three shapes plan-26 owes a generated chapter: goals, a listing, a term pair."""

    def render(self, packages: dict | None = None) -> str:
        return self.chapters.render_chapter(
            {
                "file": "ch1-test.md",
                "source_lines": sum(info["lines"] for info in (packages or {}).values()),
                "packages": packages or {"org.example": package(80)},
            }
        )

    def test_the_lead_carries_a_goals_block_with_the_language_pack_label(self):
        text = self.render(
            {
                "org.example": package(80),
                "org.example.core": package(20),
                "org.example.api": package(10),
            }
        )
        self.assertIn("> **学习目标**:", text)
        self.assertGreaterEqual(text.count("\n> - "), 3)

    def test_one_package_falls_back_to_its_types_for_the_goals(self):
        # a single package with one class is thin evidence: the block still appears, and it
        # grows to the floor as soon as the chapter owns more types
        thin = self.render({"org.example": package(80)})
        self.assertIn("> **学习目标**:", thin)
        self.assertEqual(thin.count("\n> - "), 2)
        wider = self.render({"org.example": package(80, classes=3)})
        self.assertGreaterEqual(wider.count("\n> - "), 3)

    def test_a_chapter_with_no_package_gets_no_goals_block(self):
        self.assertEqual(self.body.lead_sections.goals_block({}), [])

    def test_the_listing_is_asked_for_from_the_inventory_not_invented(self):
        # the fence is built by `lib/_excerpt` from the tree; here it is the call that matters
        calls: list[tuple[str, int]] = []
        stub = mock.Mock()
        stub.first_span.side_effect = lambda rel, line: (
            calls.append((rel, line)) or (line, line + 2)
        )
        stub.block.side_effect = lambda rel, a, _b: f"```java\n// {rel}:{a}\n```"
        with mock.patch.object(self.body.lead_sections, "_excerpt", stub):
            text = self.render({"org.example": package(80)})
        self.assertTrue(calls)
        self.assertIn("```java", text)

    def test_a_book_can_rewrite_the_generated_goal_wording(self):
        path = os.path.join(self.root, "data/templates/templates.toml")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('goals_package = "读完应能讲清 `{pkg}`（{files} 个文件）"\n')
        self.chapters = _fixture.load_module(self.root, "chapters")
        text = self.render({"org.example": package(80)})
        self.assertIn("读完应能讲清 `org.example`", text)

    def test_a_book_without_the_key_keeps_the_builtin_wording(self):
        text = self.render({"org.example": package(80)})
        self.assertIn("的职责边界", text)

    def test_a_term_with_a_glossary_alias_is_written_with_both_sides(self):
        packages = {"org.example": {**package(80), "summary": "ExamplePkg 的说明"}}
        stub = mock.Mock()
        stub.aliases.return_value = {"示例包": "ExamplePkg"}
        with mock.patch.object(self.body.lead_sections, "_glossary", stub):
            text = self.render(packages)
        self.assertIn("示例包（ExamplePkg）", text)


class LeadSectionEdgesTest(unittest.TestCase):
    """The lead block's own limits: a bad placeholder, a cap, a class without a coordinate."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.lead = _fixture.load_module(self.root, "lead_sections")

    def test_a_placeholder_the_caller_did_not_fill_keeps_the_template(self):
        self.assertEqual(self.lead._plain("k", "{missing}", given="x"), "{missing}")

    def test_the_goal_list_stops_at_five_packages(self):
        packages = {f"org.example.p{index}": package(100 - index) for index in range(6)}
        goals = [line for line in self.lead.goals_block(packages) if line.startswith("> - ")]
        self.assertEqual(len(goals), 5)

    def test_a_class_without_a_coordinate_contributes_no_fence(self):
        broken = package(80)
        broken["key_classes"][0]["rel"] = ""
        self.assertEqual(self.lead.source_fence({"org.example": broken}), [])

    def test_a_span_that_cannot_be_built_contributes_no_fence(self):
        with mock.patch.object(self.lead._excerpt, "block", return_value=""):
            self.assertEqual(self.lead.source_fence({"org.example": package(80)}), [])

    def test_a_class_without_a_block_is_skipped_for_the_next_one(self):
        two = package(80, classes=2)
        blocks = ["", "```java\n// Widget1.java:8\nvoid run() {}\n```"]
        with (
            mock.patch.object(self.lead._excerpt, "first_span", return_value=(1, 2)),
            mock.patch.object(self.lead._excerpt, "block", side_effect=blocks),
        ):
            fence = self.lead.source_fence({"org.example": two})
        self.assertIn("Widget1.java:8", "\n".join(fence))

    def test_source_fence_skips_a_block_already_shown_in_an_earlier_chapter(self):
        pkg = package(80, classes=2)
        first_block = "```java\n// Widget.java:8\nvoid run() {}\n```"
        second_block = "```java\n// Widget.java:12\nvoid stop() {}\n```"
        seen: set[str] = set()
        with mock.patch.object(
            self.lead._excerpt,
            "complete_block",
            side_effect=[first_block, first_block, second_block],
        ):
            first = self.lead.source_fence({"org.example": pkg}, seen=seen)
            second = self.lead.source_fence({"org.example": pkg}, seen=seen)
        self.assertIn("void run()", "\n".join(first))
        self.assertNotIn("void run()", "\n".join(second))
        self.assertIn("void stop()", "\n".join(second))

    def test_a_term_the_glossary_translates_reads_as_its_pair(self):
        with mock.patch.object(
            self.lead._glossary, "aliases", return_value={"多版本映射": "MVMap"}
        ):
            self.assertEqual(self.lead.term_pair("MVMap"), "多版本映射（MVMap）")


class ChapterUnitIsolationTest(SectionsCase):
    """A shared package split by unit selector keeps other units out of the evidence."""

    def _shared_package(self) -> dict:
        return {
            "lines": 240,
            "files": 2,
            "summary": "共享包",
            "key_classes": [
                {
                    "name": "Engine",
                    "kind": "type",
                    "lines": 120,
                    "public_methods": 2,
                    "summary": "引擎",
                    "rel": "Engine.java",
                    "line": 10,
                    "api": ["Commit"],
                    "api_lines": {"Commit": 20},
                },
                {
                    "name": "Job",
                    "kind": "type",
                    "lines": 90,
                    "public_methods": 1,
                    "summary": "作业",
                    "rel": "Job.java",
                    "line": 8,
                    "api": ["run"],
                    "api_lines": {"run": 12},
                },
            ],
            "paths": [
                {
                    "entry": "Engine.Commit",
                    "entry_rel": "Engine.java",
                    "entry_line": 20,
                    "sink": "Engine.write",
                    "sink_rel": "Engine.java",
                    "sink_line": 30,
                    "hops": 1,
                    "steps": [],
                },
                {
                    "entry": "Job.run",
                    "entry_rel": "Job.java",
                    "entry_line": 12,
                    "sink": "Job.finish",
                    "sink_rel": "Job.java",
                    "sink_line": 20,
                    "hops": 1,
                    "steps": [],
                },
                {
                    "entry": "Job.run",
                    "entry_rel": "Job.java",
                    "entry_line": 12,
                    "sink": "Engine.write",
                    "sink_rel": "Engine.java",
                    "sink_line": 30,
                    "hops": 1,
                    "steps": [],
                },
            ],
            "invariants": [
                {"kind": "assert", "text": "engine rule", "rel": "Engine.java", "line": 25},
                {"kind": "assert", "text": "job rule", "rel": "Job.java", "line": 15},
            ],
            "failures": [
                {"type": "panic", "reason": "engine fail", "rel": "Engine.java", "line": 26},
                {"type": "panic", "reason": "job fail", "rel": "Job.java", "line": 16},
            ],
            "selected_files": ["Engine.java", "Job.java"],
        }

    def test_unit_selector_filters_units_paths_mechanisms_and_facts(self):
        packages = {"org.example": self._shared_package()}
        ctx = self.ctx(1, packages)
        ctx["chapter_file"] = "ch1-test.md"
        configs = [
            self.body.design_sections._config,
            self.body.design_sections.design_fallbacks._config,
        ]
        mapping = {
            "ch1-test.md": ["org.example@Engine"],
            "ch2-test.md": ["org.example@Job"],
        }
        numbering = {"ch1-test.md": [1], "ch2-test.md": [2]}
        patches = [
            mock.patch.object(config, attr, return_value=value)
            for config in configs
            for attr, value in (("chapter_packages", mapping), ("chapter_numbering", numbering))
        ]
        with contextlib.ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            evidence = self.body.design_sections.chapter_evidence_for(ctx, {}, lambda _u: "")
            facts = self.body.design_sections._prompt_facts(ctx, evidence)
        self.assertEqual([unit["name"] for unit in evidence["units"]], ["Engine"])
        self.assertEqual([row["entry"] for row in evidence["paths"]], ["Engine.Commit"])
        self.assertEqual(len(evidence["inbound_paths"]), 1)
        self.assertEqual(evidence["inbound_paths"][0]["entry"], "Job.run")
        self.assertTrue(evidence["inbound_paths"][0]["inbound"])
        self.assertEqual([row["text"] for row in evidence["invariants"]], ["engine rule"])
        self.assertEqual([row["reason"] for row in evidence["failures"]], ["engine fail"])
        self.assertTrue(evidence["mechanisms"])
        self.assertNotIn("Job", evidence["symbols"])
        core_symbols = [row["symbol"] for row in evidence["core_mechanisms"]]
        self.assertTrue(core_symbols)
        self.assertFalse(any("Job" in symbol for symbol in core_symbols), core_symbols)
        self.assertNotIn("Job", facts["state_changes"])
        self.assertIn("Job", facts["foreign_symbols"])
        self.assertIn("engine rule", facts["invariants"])
        self.assertNotIn("job rule", facts["invariants"])


class CrossIndexInboundTest(SectionsCase):
    def test_cross_index_includes_reverse_dependency_package(self):
        info = {**package(80), "reverse_dependencies": ["org.inbound"]}
        packages = {"org.example": info}
        ctx = self.ctx(1, packages)
        ctx["cross"] = ("2", "核心")
        mapping = {"ch1-test.md": ["org.example"], "ch2-test.md": ["org.inbound"]}
        numbering = {"ch1-test.md": [1], "ch2-test.md": [2]}
        titles = {"ch1-test.md": ["甲"], "ch2-test.md": ["乙"]}
        with (
            mock.patch.object(self.body._config, "chapter_packages", return_value=mapping),
            mock.patch.object(self.body._config, "chapter_numbering", return_value=numbering),
            mock.patch.object(self.body._config, "chapter_titles", return_value=titles),
        ):
            text = "\n".join(self.body._checklist_sections(1, packages, ctx, 4))
        self.assertIn("| `org.inbound` | 第2章《乙》 |", text)
        self.assertIn("| `org.example` | 第1章《甲》 |", text)


class ReadingPathScopeTest(SectionsCase):
    def test_reading_path_quotes_chapter_files_not_the_whole_package(self):
        info = {
            **package(120, classes=1),
            "files": 23,
            "selected_files": ["tx.go"],
            "selected_lines": 40,
        }
        packages = {"org.example": info}
        ctx = self.ctx(1, packages)
        ctx["cross"] = ("2", "核心")
        reading, _ = self.body._reading_sections(1, "2", "核心", ctx)
        text = "\n".join(reading)
        self.assertIn("本章先读 `org.example` 的 1 个源码文件（所在包共 23 个生产文件）", text)
        self.assertNotIn("读第1章 `org.example` 的 23 个生产文件时", text)


class ExerciseAndChecklistEvidenceTest(SectionsCase):
    """rf-498: exercises and checklist dedupe by evidence and quote real columns."""

    def tx_packages(self) -> dict:
        def unit(name: str, lines: int, api: list[str], line: int) -> dict:
            return {
                "name": name,
                "kind": "type",
                "lines": lines,
                "public_methods": len(api),
                "summary": f"{name} 的职责",
                "rel": "tx.go",
                "line": line,
                "api": api,
                "api_lines": {name: line + 100 for name in api},
            }

        return {
            "bolt": {
                "lines": 573,
                "files": 1,
                "summary": "事务",
                "depends_on": {},
                "key_classes": [
                    unit("Tx", 517, ["Commit", "Bucket"], 24),
                    unit("TxStats", 55, ["Sub"], 627),
                    unit("txid", 1, [], 14),
                ],
                "file_lines": {"tx.go": 686},
                "paths": [
                    {
                        "entry": "Check",
                        "entry_rel": "tx.go",
                        "entry_line": 377,
                        "sink": "freelist.free_count",
                        "sink_rel": "freelist.go",
                        "sink_line": 41,
                        "hops": 3,
                    }
                ],
                "failures": [
                    {
                        "type": "panic",
                        "mode": "panic",
                        "reason": "checksum mismatch",
                        "rel": "tx.go",
                        "line": 400,
                    }
                ],
                "invariants": [
                    {"kind": "comment", "text": "must commit", "rel": "tx.go", "line": 20},
                    {"kind": "comment", "text": "must rollback", "rel": "tx.go", "line": 239},
                ],
            }
        }

    def test_exercises_dedupe_by_evidence_coordinates_and_name_real_columns(self):
        import importlib

        sections = importlib.import_module("ingest.chapter_sections")
        packages = self.tx_packages()
        selected = sections._selected_exercises(3, list(packages.items()))
        keys: list[tuple] = []
        for row in selected:
            self.assertFalse(sections._is_duplicate(row.key, keys), row.stem)
            keys.append(row.key)
        text = "\n".join(self.body.exercise_block(3, list(packages.items())))
        self.assertEqual(text.count("以 `Tx`（tx.go:24）与 `TxStats`"), 1)
        self.assertNotIn("同文件 `tx.go` 中 `Tx` 与 `TxStats`", text)
        self.assertNotIn("落点", text)
        for stale in ("声明跨度", "规模列", "公开入口差异"):
            self.assertNotIn(stale, text)
        for column in ("行数", "公开方法", "职责"):
            self.assertIn(column, text)

    def test_checklist_skips_exercise_evidence_and_points_to_real_tables(self):
        packages = self.tx_packages()
        ctx = self.ctx(3, packages)
        ctx["cross"] = ("4", "下一章")
        text = "\n".join(self.body._checklist_sections(3, packages, ctx, 4))
        items = [line for line in text.splitlines() if line[:2].rstrip(".").isdigit()]
        self.assertGreaterEqual(len(items), 4)
        self.assertEqual(len(items), len(set(items)))
        self.assertNotIn("写出每一跳的调用点", text)
        self.assertNotIn("以 `Tx`（tx.go:24）与 `TxStats`", text)
        for stale in ("声明跨度", "规模列", "公开入口差异", "调用落点", "落点"):
            self.assertNotIn(stale, text)
        self.assertIn("依赖方向一节", text)
        self.assertIn("§3.7 类型表", text)
        self.assertIn("公开方法", text)

    def test_type_narrative_names_the_public_method_column(self):
        text = self.body.lead_sections.type_narrative(
            "org.example", [{"name": "Widget", "kind": "type"}]
        )
        self.assertIn("公开方法数", text)
        self.assertNotIn("公开入口数", text)
