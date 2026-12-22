#!/usr/bin/env python3
"""Section rendering above the single-package case: truncated maps, empty type
tables, chapters whose glossary hit nobody cites, and combined chapter files.

Each case feeds the renderer the facts a larger book produces — the branches no
fixture chapter reaches on its own.
"""

from __future__ import annotations

import json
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
        self.assertIn("下表列出 `org.example` 的前 4 个类型", text)
        self.assertNotIn("还有 0 个包", text)
        self.assertIn("### 1.2.1 `org.example`", text)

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
        self.assertIn("2 行封顶", text)
        self.assertIn("只列出 `org.example.p0`（2 条）", text)
        self.assertIn("其余 4 条（`org.example.p0`（1 条）、`org.example.p1`（3 条））", text)

    def test_a_coordinate_table_that_fits_promises_nothing_more(self):
        text = self.api_text(self.many_rows(2))
        self.assertIn("4 个公开入口的坐标全部列出", text)
        self.assertIn("共 4 条坐标", text)
        self.assertNotIn("不在表内", text)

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
        self.assertIn("2 行封顶", text)
        self.assertIn("其余公开入口与源码坐标：", text)
        for row in range(4):
            self.assertIn(f"`Widget{row}.call{row}()`", text)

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
        self.assertIn("2 行封顶", text)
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
        self.assertIn("2 行封顶", text)

    def test_an_exhausted_package_is_skipped_in_the_next_round(self):
        packages = {
            "org.example.p0": self.with_rows(package(60), failures=self.rows(1)),
            "org.example.p1": self.with_rows(package(50), failures=self.rows(3)),
        }
        text = self.text(packages, cap=3)
        self.assertIn("3 行封顶", text)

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

    def test_design_section_uses_the_architecture_prose_kind_when_enabled(self):
        with mock.patch.object(
            self.body, "prose", return_value="这是架构综述正文，引用 Engine0.start。"
        ) as draft:
            text = self.render()
        self.assertIn("这是架构综述正文，引用 Engine0.start。", text)
        kinds = [call.args[0] for call in draft.call_args_list]
        self.assertIn("architecture", kinds)
        call = next(c for c in draft.call_args_list if c.args[0] == "architecture")
        self.assertIn("symbols", call.kwargs)
        self.assertIn("anchors", call.kwargs)
        self.assertIn("roles", call.kwargs)
        self.assertIn("units", call.kwargs)
        self.assertIn("paths", call.kwargs)
        self.assertIn("excerpts", call.kwargs)
        self.assertIn("Engine0.start", call.kwargs["symbols"])

    def test_excerpt_block_reads_the_unit_file_and_first_api_line(self):
        unit = {"rel": "org/example/core/Engine0.java", "api_lines": {"start": 8}}
        with (
            mock.patch.object(
                self.body.design_sections._excerpt, "first_span", return_value=(1, 10)
            ) as span,
            mock.patch.object(
                self.body.design_sections._excerpt,
                "block",
                return_value="```java\n// Engine0.java:1-10\nclass Engine0 {}\n```",
            ) as block,
        ):
            lines = self.body.design_sections.excerpt_block(unit)
        span.assert_called_once_with("org/example/core/Engine0.java", 8)
        block.assert_called_once_with("org/example/core/Engine0.java", 1, 10)
        self.assertIn("// Engine0.java:1-10", lines)

    def test_source_excerpt_is_fenced_and_explained_when_available(self):
        block = ["```python", "// Engine0.java:8-10", "class Engine0:", "    pass", "```"]
        with mock.patch.object(self.body.design_sections, "excerpt_block", return_value=block):
            text = self.render()
        start = text.index("经典设计与风险要点")
        section = text[start:]
        self.assertIn("// Engine0.java:8-10", section)
        self.assertIn("该摘录来自 `Engine0` 的主入口附近", section)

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
        self.assertIn("失败入口 1 个", text)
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


if __name__ == "__main__":
    unittest.main()
