#!/usr/bin/env python3
"""Section rendering above the single-package case: truncated maps, empty type
tables, chapters whose glossary hit nobody cites, and combined chapter files.

Each case feeds the renderer the facts a larger book produces — the branches no
fixture chapter reaches on its own.
"""

from __future__ import annotations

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

    def terms(self, cn: int, packages: dict, cn_tradeoff: int):
        """The term block lives in `ingest/lead_sections`; the two readers come from here."""
        return self.body.lead_sections.term_sections(
            cn,
            packages,
            cn_tradeoff,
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
        terms, cn_summary = self.terms(9, packages, 2)
        self.assertEqual(terms, [])
        self.assertEqual(cn_summary, 4)

    def test_a_cited_term_already_seen_in_the_prose_is_not_listed_twice(self):
        packages = {"org.example": package(50, summary="ACID 事务的载体")}
        terms, cn_summary = self.terms(1, packages, 2)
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
        self.assertIn("详见第4章", text)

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
        self.assertNotIn("不在表内", text)

    def test_a_class_without_a_source_file_is_left_out_of_the_entry_table(self):
        packages = {"org.example": package(80)}
        packages["org.example"]["key_classes"][0]["rel"] = ""
        text = self.api_text(packages)
        self.assertNotIn("Widget0.run()", text)
        self.assertIn("`org/example/...`", text)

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

    def test_a_long_cell_says_that_it_was_cut(self):
        text = self.text({"org.example": self.with_rows(package(80), failures=self.rows(1))})
        self.assertIn("按词截断，以 `…` 结尾", text)

    def test_the_skeleton_marks_both_blocks_under_their_own_headings(self):
        packages = {"org.example": self.with_rows(package(80), failures=self.rows(1))}
        text = self.chapters.render_chapter(
            {"file": "ch1-test.md", "source_lines": 80, "packages": packages}
        )
        self.assertIn("## 1.3.4 失败路径", text)
        self.assertIn("<!-- generated:failure -->", text)
        self.assertIn("## 1.3.5 不变量", text)
        self.assertIn("<!-- generated:invariants -->", text)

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
        self.assertIn("## 1.3.6 调用路径", text)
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

    def test_a_term_the_glossary_translates_reads_as_its_pair(self):
        with mock.patch.object(
            self.lead._glossary, "aliases", return_value={"多版本映射": "MVMap"}
        ):
            self.assertEqual(self.lead.term_pair("MVMap"), "多版本映射（MVMap）")


if __name__ == "__main__":
    unittest.main()
