#!/usr/bin/env python3
"""Tests for the editorial profile audit and its preset table.

The audit is a ratchet: the profile says which elements are required, the recorded
baseline says where the book stands today, and only a *drop* fails the build. Every case
here can fail — that is the point of the element — so the assertions name the exact count
or message rather than merely checking the exit code.
"""

import io as io_mod
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock

from _cases import FixtureCase

TAGS = ("layer:audit", "tier:fast")


class EditorialProfileTest(FixtureCase):
    def test_an_unknown_profile_falls_back_loudly(self):
        self.append_book_toml('[editing.profile]\nname = "no-such-profile"\n')
        profile = self.module("_editorial").load_profile()
        self.assertEqual(profile["profile"], "manual")
        self.assertTrue(any("no-such-profile" in problem for problem in profile["problems"]))

    def test_an_unknown_element_is_reported_and_ignored(self):
        self.append_book_toml(
            '[editing.profile]\nname = "manual"\n\n[editing.elements.nonsense]\nenabled = true\n'
        )
        profile = self.module("_editorial").load_profile()
        self.assertIn("nonsense", " ".join(profile["problems"]))
        self.assertNotIn("nonsense", profile["rules"])

    def test_an_override_reaches_only_the_element_it_names(self):
        self.append_book_toml(
            '[editing.profile]\nname = "tutorial"\n\n[editing.elements.pitfalls]\nenabled = false\n'
        )
        rules = self.module("_editorial").load_profile()["rules"]
        self.assertFalse(rules["pitfalls"]["enabled"])
        self.assertTrue(rules["learning_goals"]["enabled"])

    def test_the_label_comes_from_the_book_then_the_language_pack(self):
        """Presets carry a section key; the wording is the manuscript language's."""
        editorial = self.module("_editorial")
        self.assertEqual(editorial.label({"heading": "章节要点"}), "章节要点")
        self.assertEqual(editorial.label({"section": "summary"}), "本章小结")
        # the fixture pack has `summary` but no `goals`, so the key is the fallback
        self.assertEqual(editorial.label({"section": "goals"}), "goals")
        self.assertEqual(editorial.label({}), "")

    def test_a_preset_names_a_section_key_instead_of_the_wording(self):
        """A preset that spelled the heading would be a second copy of the language pack."""
        presets = self.module("_editorial").PRESETS
        for name, rules in presets.items():
            for element, rule in rules.items():
                self.assertNotIn("heading", rule, f"{name}.{element}")
            self.assertEqual(rules["learning_goals"]["section"], "goals", name)
            self.assertEqual(rules["key_points"]["section"], "summary", name)
            self.assertEqual(rules["pitfalls"]["section"], "pitfalls", name)

    def test_an_invalid_book_is_reported_when_the_table_is_read(self):
        """A broken `[editing]` table is a broken book: the config layer names the file."""
        self.append_book_toml("[editing.profile\nbroken\n")
        # the exception class is per module instance (the fixture reloads them), so the
        # contract asserted here is the message, not the identity of the class
        with self.assertRaises(Exception) as caught:
            self.module("_editorial").load_profile()
        self.assertIn("invalid TOML", str(caught.exception))

    def test_every_goals_block_in_a_multi_chapter_file_is_counted(self):
        """Chapter 2 has its own lead block; counting only the first would hide a deletion."""
        editorial = self.module("editorial")
        text = (
            "> **章节要点**:\n> - 一\n> - 二\n\n# 第2章 另一章\n\n"
            "> **章节要点**:\n> - 三\n> - 四\n> - 五\n"
        )
        self.assertEqual(editorial.blockquote_items(text, "章节要点"), 5)


class EditorialCountingTest(FixtureCase):
    TEXT = (
        "# 第1章 测试章节\n\n"
        "## 1.1 学习目标\n\n- 目标一\n- 目标二\n- 目标三\n\n"
        "### 1.1.1 子节\n\n- 子条目不计入上层\n\n"
        "## 1.9 本章小结\n\n一段叙述，没有条目。\n\n"
        "| 甲 | 乙 |\n| --- | --- |\n| 1 | 2 |\n"
    )

    def test_items_are_counted_per_section_and_stop_at_the_next_heading(self):
        editorial = self.module("editorial")
        self.assertEqual(editorial.section_items(self.TEXT, "学习目标"), 3)
        self.assertEqual(editorial.section_items(self.TEXT, "本章小结"), 0)
        self.assertEqual(editorial.section_items(self.TEXT, "不存在的节"), 0)

    def test_table_density_counts_header_plus_separator_only(self):
        editorial = self.module("editorial")
        text = "| a | b |\n| --- | --- |\n| 1 | 2 |\n"
        self.assertEqual(editorial.table_count(text), 1)
        self.assertEqual(editorial.table_density(text), 333.33)

    def test_the_baseline_ratchet_fails_only_when_a_count_falls(self):
        editorial = self.module("editorial")
        metrics = {
            "rules": {},
            "files": [
                {
                    "file": "ch1-test.md",
                    "lines": 10,
                    "learning_goals": 2,
                    "key_points": 1,
                    "pitfalls": 1,
                    "tables": 1,
                    "table_density": 1.0,
                }
            ],
        }
        baseline = {"files": [dict(metrics["files"][0], learning_goals=3)]}
        problems = editorial.regressions(metrics, baseline)
        self.assertEqual(len(problems), 1)
        self.assertIn("fell from 3 to 2", problems[0])
        self.assertEqual(editorial.regressions(metrics, {"files": []}), [])

    def test_a_shortfall_is_recorded_then_tolerated_then_failed_once_it_drops(self):
        """The ratchet, tested without a book: measure and the baseline path are stubbed."""
        editorial = self.module("editorial")
        rules = {
            "learning_goals": {"enabled": True, "min_items": 3},
            "key_points": {"enabled": True, "min_items": 4},
            "pitfalls": {"enabled": True, "min_items": 1},
            "table_density": {"enabled": False, "min_per_1000_lines": 1.0},
        }
        metrics = {
            "profile": "tutorial",
            "rules": rules,
            "problems": [],
            "files": [
                {
                    "file": "ch1-test.md",
                    "lines": 10,
                    "learning_goals": 1,
                    "key_points": 5,
                    "pitfalls": 1,
                    "code_listings": 1,
                    "term_pairs": 2,
                    "callouts": 1,
                    "tables": 1,
                    "table_density": 1.0,
                }
            ],
        }
        baseline = os.path.join(self.tmp.name, "editorial.json")
        with (
            mock.patch.object(editorial, "measure", return_value=metrics),
            mock.patch.object(editorial, "baseline_path", return_value=baseline),
        ):
            self.assertEqual(editorial.main([]), 1)  # no baseline: the shortfall is loud
            self.assertEqual(editorial.main(["--update-baseline"]), 0)
            with open(baseline, encoding="utf-8") as fh:
                self.assertIn("files", json.load(fh))
            self.assertEqual(editorial.main([]), 0)  # recorded shortfall is tolerated

    def test_learning_goals_are_counted_from_their_blockquote_block(self):
        """This book keeps them as `> - …` under the lead, not as a heading section."""
        editorial = self.module("editorial")
        text = (
            "> **本章导读**: 一句。\n> **章节要点**:\n"
            "> - 目标一\n> - 目标二\n> - 目标三\n\n正文。\n"
        )
        self.assertEqual(editorial.blockquote_items(text, "章节要点"), 3)
        self.assertEqual(editorial.blockquote_items(text, "学习目标"), 0)

    def test_a_disabled_element_is_reported_but_not_ratcheted(self):
        """`enabled = false` means the profile does not require it, so a fall is not a failure."""
        editorial = self.module("editorial")
        metrics = {
            "rules": {"table_density": {"enabled": False}},
            "files": [{"file": "ch1-test.md", "tables": 1}],
        }
        self.assertEqual(
            editorial.regressions(metrics, {"files": [{"file": "ch1-test.md", "tables": 5}]}), []
        )
        metrics["rules"]["table_density"]["enabled"] = True
        self.assertEqual(
            len(editorial.regressions(metrics, {"files": [{"file": "ch1-test.md", "tables": 5}]})),
            1,
        )

    def test_measure_files_counts_a_file_under_given_rules(self):
        """Inputs, not ambient state: no active book is needed to count a file."""
        editorial = self.module("editorial")
        preset = self.module("_editorial").PRESETS["tutorial"]
        rules = {name: dict(rule) for name, rule in preset.items()}
        # headings instead of section keys: no language pack is read in this case
        rules["learning_goals"]["heading"] = "章节要点"
        rules["key_points"]["heading"] = "本章小结"
        rules["pitfalls"]["heading"] = "常见误区"
        path = os.path.join(self.root, "data", "manuscript", "ch1-test.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "# 第1章 测试章节\n\n> **章节要点**:\n> - 一\n> - 二\n> - 三\n\n"
                "## 1.9 本章小结\n\n- 甲\n- 乙\n\n## 1.10 常见误区\n\n- 丙\n"
            )
        rows = editorial.measure_files([path], rules)
        self.assertEqual(rows[0]["learning_goals"], 3)
        self.assertEqual(rows[0]["pitfalls"], 1)
        self.assertEqual(rows[0]["file"], "ch1-test.md")

    def test_render_prints_the_element_table(self):
        editorial = self.module("editorial")
        rules = self.module("_editorial").PRESETS["tutorial"]
        metrics = {
            "profile": "tutorial",
            "rules": rules,
            "problems": [],
            "files": [
                {
                    "file": "ch1-test.md",
                    "lines": 10,
                    "learning_goals": 3,
                    "key_points": 4,
                    "pitfalls": 1,
                    "tables": 1,
                    "table_density": 0.5,
                }
            ],
        }
        text = editorial.render(metrics)
        self.assertIn("编辑要素", text)
        self.assertIn("ch1-test.md", text)

    def test_shortfalls_names_each_enabled_element_below_its_floor(self):
        editorial = self.module("editorial")
        rules = {
            "learning_goals": {"enabled": True, "min_items": 3},
            "key_points": {"enabled": False},
            "pitfalls": {"enabled": True, "min_items": 2},
            "table_density": {"enabled": True, "min_per_1000_lines": 5},
        }
        metrics = {
            "rules": rules,
            "files": [
                {
                    "file": "a.md",
                    "learning_goals": 1,
                    "key_points": 0,
                    "pitfalls": 1,
                    "table_density": 0.5,
                }
            ],
        }
        problems = editorial.shortfalls(metrics)
        self.assertEqual(len(problems), 3)
        self.assertTrue(any("learning_goals has 1 of 3" in p for p in problems))
        self.assertTrue(any("pitfalls has 1 of 2" in p for p in problems))
        self.assertTrue(any("table_density 0.5 of 5" in p for p in problems))

    def test_a_baseline_that_cannot_be_written_is_a_clean_error(self):
        editorial = self.module("editorial")
        blocker = os.path.join(self.tmp.name, "a-file")
        with open(blocker, "w", encoding="utf-8") as fh:
            fh.write("x")
        metrics = {"profile": "tutorial", "rules": {}, "problems": [], "files": []}
        with (
            mock.patch.object(
                editorial, "baseline_path", return_value=os.path.join(blocker, "nested", "b.json")
            ),
            self.assertRaises(SystemExit),
        ):
            editorial.save_baseline(metrics)

    def test_main_prints_the_recorded_shortfall_and_the_rise(self):
        editorial = self.module("editorial")
        rules = {
            "learning_goals": {"enabled": True, "min_items": 3},
            "key_points": {"enabled": True, "min_items": 1},
            "pitfalls": {"enabled": True, "min_items": 1},
            "table_density": {"enabled": False},
        }
        short = {
            "profile": "tutorial",
            "rules": rules,
            "problems": [],
            "files": [
                {
                    "file": "a.md",
                    "lines": 10,
                    "learning_goals": 1,
                    "key_points": 2,
                    "pitfalls": 2,
                    "code_listings": 1,
                    "term_pairs": 3,
                    "callouts": 1,
                    "tables": 1,
                    "table_density": 1.0,
                }
            ],
        }
        grown = dict(short, files=[dict(short["files"][0], learning_goals=2)])
        baseline = os.path.join(self.tmp.name, "ed.json")
        with mock.patch.object(editorial, "baseline_path", return_value=baseline):
            with mock.patch.object(editorial, "measure", return_value=short):
                self.assertEqual(editorial.main([]), 1)  # no baseline: shortfall is loud
                editorial.main(["--update-baseline"])
                self.assertEqual(editorial.main([]), 0)  # recorded shortfall tolerated
            with mock.patch.object(editorial, "measure", return_value=grown):
                self.assertEqual(editorial.main([]), 0)  # a rise is allowed: it is a floor
            dropped = dict(short, files=[dict(short["files"][0], key_points=1)])
            with mock.patch.object(editorial, "measure", return_value=dropped):
                self.assertEqual(editorial.main([]), 1)  # a fall below the record fails

    def test_json_mode_answers_with_the_same_verdict(self):
        editorial = self.module("editorial")
        rules = {
            "learning_goals": {"enabled": True, "min_items": 3},
            "key_points": {"enabled": True, "min_items": 1},
            "pitfalls": {"enabled": True, "min_items": 1},
            "table_density": {"enabled": False},
        }
        metrics = {
            "profile": "tutorial",
            "rules": rules,
            "problems": [],
            "files": [
                {
                    "file": "a.md",
                    "lines": 10,
                    "learning_goals": 1,
                    "key_points": 2,
                    "pitfalls": 2,
                    "tables": 1,
                    "table_density": 1.0,
                }
            ],
        }
        baseline = os.path.join(self.tmp.name, "ed.json")
        buffer = io_mod.StringIO()
        with (
            mock.patch.object(editorial, "measure", return_value=metrics),
            mock.patch.object(editorial, "baseline_path", return_value=baseline),
            redirect_stdout(buffer),
        ):
            self.assertEqual(editorial.main(["--json"]), 1)
            payload = json.loads(buffer.getvalue())
        self.assertFalse(payload["has_baseline"])
        self.assertEqual(len(payload["shortfalls"]), 1)

    def test_a_baseline_from_another_profile_is_refused_not_compared(self):
        """Switching tiers is a re-recording, not a silent comparison of two shapes."""
        editorial = self.module("editorial")
        rules = {
            "learning_goals": {"enabled": True, "min_items": 3},
            "key_points": {"enabled": True, "min_items": 4},
            "pitfalls": {"enabled": True, "min_items": 1},
            "table_density": {"enabled": True, "min_per_1000_lines": 1.0},
        }
        # these counts meet the tutorial floors, so a comparison against the recorded
        # manual numbers would have passed in silence
        files = [
            {
                "file": "a.md",
                "lines": 10,
                "learning_goals": 3,
                "key_points": 5,
                "pitfalls": 1,
                "code_listings": 1,
                "term_pairs": 3,
                "callouts": 1,
                "tables": 1,
                "table_density": 1.0,
            }
        ]
        under_manual = {"profile": "manual", "rules": rules, "problems": [], "files": files}
        under_tutorial = dict(under_manual, profile="tutorial")
        baseline = os.path.join(self.tmp.name, "profile.json")
        with (
            mock.patch.object(editorial, "baseline_path", return_value=baseline),
            mock.patch.object(editorial, "measure", return_value=under_manual),
            redirect_stdout(io_mod.StringIO()),
        ):
            self.assertEqual(editorial.main(["--update-baseline"]), 0)
        buffer = io_mod.StringIO()
        with (
            mock.patch.object(editorial, "baseline_path", return_value=baseline),
            mock.patch.object(editorial, "measure", return_value=under_tutorial),
            redirect_stdout(buffer),
        ):
            self.assertEqual(editorial.main([]), 1)
            self.assertIn("recorded under profile", buffer.getvalue())
            self.assertIn("manual", buffer.getvalue())
            self.assertEqual(editorial.main(["--update-baseline"]), 0)
            self.assertEqual(editorial.main([]), 0)  # the new tier is now the record
        with open(baseline, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["profile"], "tutorial")

    def test_a_baseline_without_a_profile_is_compared_against_the_current_tier(self):
        # a recording made before the field existed says nothing about which tier it
        # measured, so it must not be refused — the alternative is every old book breaking
        editorial = self.module("editorial")
        metrics = {"profile": "tutorial", "rules": {}, "problems": [], "files": []}
        baseline = os.path.join(self.tmp.name, "legacy.json")
        with open(baseline, "w", encoding="utf-8") as fh:
            json.dump({"files": []}, fh)
        with (
            mock.patch.object(editorial, "measure", return_value=metrics),
            mock.patch.object(editorial, "baseline_path", return_value=baseline),
            redirect_stdout(io_mod.StringIO()),
        ):
            self.assertEqual(editorial.main([]), 0)

    def test_json_mode_names_the_profile_the_baseline_belongs_to(self):
        editorial = self.module("editorial")
        metrics = {"profile": "tutorial", "rules": {}, "problems": [], "files": []}
        baseline = os.path.join(self.tmp.name, "profile.json")
        with open(baseline, "w", encoding="utf-8") as fh:
            json.dump({"profile": "hands-on", "files": []}, fh)
        buffer = io_mod.StringIO()
        with (
            mock.patch.object(editorial, "measure", return_value=metrics),
            mock.patch.object(editorial, "baseline_path", return_value=baseline),
            redirect_stdout(buffer),
        ):
            self.assertEqual(editorial.main(["--json"]), 1)
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload["baseline_profile"], "hands-on")
        self.assertIn("hands-on", payload["profile_mismatch"])


class EditorialElementShapesTest(FixtureCase):
    """The three elements that are counted from shapes: listings, terms, callouts.

    Each case pins the shape the audit accepts, because the whole judgement rests on it:
    a listing is source, not any fence; a term pair is a translation, not any parenthesis.
    """

    def test_code_listings_count_source_fences_and_cited_excerpts(self):
        editorial = self.module("editorial")
        text = (
            "```java\nclass A {}\n```\n\n"
            "```text\n┌──┐\n└──┘\n```\n\n"
            "```text\n// Widget.java:12\nint x = 1;\n```\n\n"
            "```sql\nSELECT 1;\n```\n"
        )
        # the java fence and the excerpt that cites its source; the diagram and the
        # untagged SQL snippet are not listings
        self.assertEqual(editorial.listing_blocks(text, ("java",), (".java",)), 2)

    def test_a_figure_is_not_a_listing_however_its_fence_is_named(self):
        """The body decides, not the info string: a diagram tagged `java` is a figure."""
        editorial = self.module("editorial")
        text = (
            "```java\n"
            "          [Root: 10]\n"
            "         /          \\\n"
            "      [N1: 5]   ← N1 提升为根\n"
            "```\n\n"
            "```text\n"
            "  如图 6-5 所示，Page.copy() 的实现 (Page.java:380-385):\n"
            "  置 │ 树\n"
            "```\n"
        )
        # the tree is a diagram and the cited block is a figure with a coordinate:
        # neither shows source, so the chapter has no listing at all here
        self.assertEqual(editorial.listing_blocks(text, ("java",), (".java",)), 0)
        # a comment may point at a value with an arrow, and the line is still code
        code = "```java\nfoo();  // 结果 → 值\n```\n"
        self.assertEqual(editorial.listing_blocks(code, ("java",), (".java",)), 1)

    def test_a_term_pair_is_a_parenthesised_name_or_a_glossary_alias(self):
        editorial = self.module("editorial")
        text = (
            "写时复制（Copy-on-Write）是一个术语，写放大（Write Amplification）也是。\n\n"
            "写放大两处出现仍算一个对照；死锁只写了中文。\n\n"
            "```text\n枚举（Enum）写在代码块里，不算定义。\n```\n"
        )
        aliases = {"写放大": "Write Amplification", "死锁": "Deadlock"}
        # 写时复制 (inline), 写放大 (inline and glossary: the same term), 死锁 (English
        # absent), 枚举 (fenced: prose only) -> two
        self.assertEqual(editorial.term_pairs(text, aliases), 2)

    def test_a_callout_is_a_quoted_or_bold_labelled_block(self):
        editorial = self.module("editorial")
        text = (
            "> 提示：先读第十章。\n> 同一块的第二行不算新的一块。\n\n"
            "**警告**：不要在生产库上试。\n\n"
            "注意：这一句是正文，不是提示块。\n\n"
            "```text\n> 提示：代码块里的引用不算。\n```\n"
        )
        self.assertEqual(editorial.callout_blocks(text, ("注意", "提示", "警告")), 2)
        # the markers come from the profile: with 警告 left out, the bold block is prose
        self.assertEqual(editorial.callout_blocks(text, ("注意", "提示")), 1)

    def test_a_glossary_alias_is_read_whatever_the_prose_spelling(self):
        """The glossary states the original; the prose may spell it differently."""
        editorial = self.module("editorial")
        aliases = {"写时复制": "Copy-on-Write"}
        # the parenthesised name differs from the glossary's only in case: one original
        self.assertEqual(
            editorial.term_pairs("写时复制（Copy-On-Write）是本节的主角。\n", aliases), 1
        )
        # the prose names the English side only in the glossary's spelling: still one
        self.assertEqual(
            editorial.term_pairs("写时复制的做法在这里出现，后文只说 copy-on-write。\n", aliases), 1
        )
        # the Chinese alone is not a pair
        self.assertEqual(editorial.term_pairs("写时复制很常见。\n", aliases), 0)

    def test_the_fixture_glossary_supplies_the_aliases(self):
        editorial = self.module("editorial")
        self.assertEqual(editorial.load_aliases(), {"写放大": "Write Amplification"})

    def test_measure_files_counts_a_chapter_that_carries_the_elements(self):
        """Inputs, not ambient state: the aliases are passed, not read from the book."""
        editorial = self.module("editorial")
        preset = self.module("_editorial").PRESETS["tutorial"]
        rules = {name: dict(rule) for name, rule in preset.items()}
        rules["learning_goals"]["heading"] = "章节要点"
        rules["key_points"]["heading"] = "本章小结"
        rules["pitfalls"]["heading"] = "常见误区"
        path = self.write(
            "data/manuscript/ch3-probe.md",
            "# 第3章 探针\n\n"
            "> **章节要点**:\n> - 一\n> - 二\n\n"
            "## 3.1 小节\n\n"
            "写时复制（Copy-on-Write）与写放大（Write Amplification）是本节的术语。\n\n"
            "> **注意**：引用块里的提示。\n\n"
            "**警告**：加粗标签起行的提示。\n\n"
            "```java\nclass Probe {}\n```\n\n"
            "```text\n┌───┐\n└───┘\n```\n\n"
            "## 3.9 本章小结\n\n- 甲\n",
        )
        row = editorial.measure_files([path], rules, aliases={"写放大": "Write Amplification"})[0]
        self.assertEqual(row["file"], "ch3-probe.md")
        self.assertEqual(row["code_listings"], 1)
        self.assertEqual(row["term_pairs"], 2)
        self.assertEqual(row["callouts"], 2)
        self.assertEqual(row["key_points"], 1)


class EditorialFloorTest(FixtureCase):
    """Every element answers the same three questions: floor, ratchet, and report-only."""

    NEW = ("code_listings", "term_pairs", "callouts")

    def rules(self, **overrides) -> dict:
        rules = {
            "learning_goals": {"enabled": True, "min_items": 1},
            "key_points": {"enabled": True, "min_items": 1},
            "pitfalls": {"enabled": True, "min_items": 1},
            "code_listings": {"enabled": True, "min_items": 3},
            "term_pairs": {"enabled": True, "min_items": 5},
            "callouts": {"enabled": True, "min_items": 2},
            "table_density": {"enabled": False},
        }
        for name, value in overrides.items():
            rules[name] = value
        return rules

    ROW = {
        "file": "a.md",
        "learning_goals": 3,
        "key_points": 4,
        "pitfalls": 1,
        "code_listings": 2,
        "term_pairs": 9,
        "callouts": 2,
        "tables": 1,
        "table_density": 0.5,
    }

    def test_a_count_below_its_floor_fails_and_at_its_floor_passes(self):
        editorial = self.module("editorial")
        problems = editorial.shortfalls({"rules": self.rules(), "files": [self.ROW]})
        self.assertEqual(problems, ["a.md: code_listings has 2 of 3"])
        meeting = dict(self.ROW, code_listings=3)
        self.assertEqual(editorial.shortfalls({"rules": self.rules(), "files": [meeting]}), [])

    def test_a_disabled_element_reports_the_count_without_failing(self):
        editorial = self.module("editorial")
        # the counts of every other element meet their floor, so only the element under
        # test can produce a problem
        base = self.rules(code_listings={"enabled": True, "min_items": 2})
        self.assertEqual(editorial.shortfalls({"rules": base, "files": [self.ROW]}), [])
        for name in self.NEW:
            rules = self.rules(**{name: {"enabled": False, "min_items": 99}})
            rules["code_listings"] = {"enabled": True, "min_items": 2}
            self.assertEqual(editorial.shortfalls({"rules": rules, "files": [self.ROW]}), [])

    def test_the_ratchet_watches_each_count_and_tolerates_a_partial_baseline(self):
        editorial = self.module("editorial")
        for name in self.NEW:
            rules = self.rules(**{name: {"enabled": True, "min_items": 1}})
            now = dict(self.ROW, **{name: 2})
            was = dict(now, **{name: 4})
            self.assertEqual(
                editorial.regressions({"rules": rules, "files": [now]}, {"files": [was]}),
                [f"a.md: {name} fell from 4 to 2"],
            )
            # a baseline recorded before the element existed carries no field: no ratchet
            old = {key: value for key, value in now.items() if key != name}
            self.assertEqual(
                editorial.regressions({"rules": rules, "files": [now]}, {"files": [old]}), []
            )
            # and a disabled element is never ratcheted, however far it falls
            off = self.rules(**{name: {"enabled": False}})
            self.assertEqual(
                editorial.regressions({"rules": off, "files": [now]}, {"files": [was]}), []
            )

    def test_a_recorded_baseline_carries_every_element(self):
        editorial = self.module("editorial")
        metrics = {
            "profile": "tutorial",
            "rules": {},
            "problems": [],
            "files": [dict(self.ROW, lines=10)],
        }
        path = os.path.join(self.tmp.name, "ed.json")
        with mock.patch.object(editorial, "baseline_path", return_value=path):
            editorial.save_baseline(metrics)
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        for name in self.NEW:
            self.assertEqual(payload["files"][0][name], self.ROW[name])
        self.assertEqual(payload["files"][0]["table_density"], 0.5)

    def test_the_report_names_every_element_and_every_count(self):
        editorial = self.module("editorial")
        text = editorial.render(
            {"profile": "tutorial", "rules": self.rules(), "files": [dict(self.ROW, lines=10)]}
        )
        for spec in editorial.ELEMENTS:
            self.assertIn(spec["label"], text)
        self.assertIn("| `a.md` | 10 |", text)

    def test_an_element_the_baseline_never_recorded_has_no_floor_yet(self):
        """A new element must not be judged by a floor and a record of zero at once."""
        editorial = self.module("editorial")
        rules = self.rules()
        row = dict(self.ROW, code_listings=1, lines=10)
        old = {key: value for key, value in row.items() if key != "code_listings"}
        metrics = {"profile": "tutorial", "rules": rules, "files": [row]}
        self.assertEqual(editorial.shortfalls(metrics), ["a.md: code_listings has 1 of 3"])
        self.assertEqual(editorial.shortfalls(metrics, {"files": [old]}), [])
        self.assertEqual(editorial.regressions(metrics, {"files": [old]}), [])
        self.assertEqual(editorial.unratcheted(metrics, {"files": [old]}), ["code_listings"])
        text = editorial.render(metrics, {"files": [old]})
        self.assertIn("基线还没有读数", text)
        self.assertIn("代码清单", text)

    def test_a_re_recording_that_lowers_a_count_is_refused(self):
        """Re-recording is how a change becomes the floor; it may not ratchet down."""
        editorial = self.module("editorial")
        path = os.path.join(self.tmp.name, "ed.json")
        recorded = {
            "profile": "tutorial",
            "rules": self.rules(),
            "problems": [],
            "files": [dict(self.ROW, lines=10)],
        }
        dropped = dict(recorded, files=[dict(recorded["files"][0], code_listings=1)])
        with mock.patch.object(editorial, "baseline_path", return_value=path):
            with mock.patch.object(editorial, "measure", return_value=recorded):
                self.assertEqual(editorial.main(["--update-baseline"]), 0)
            with mock.patch.object(editorial, "measure", return_value=dropped):
                self.assertEqual(
                    editorial.shrink(dropped, editorial.load_baseline()),
                    ["a.md: code_listings fell from 2 to 1"],
                )
                self.assertEqual(editorial.main(["--update-baseline"]), 1)
                with open(path, encoding="utf-8") as fh:
                    self.assertEqual(json.load(fh)["files"][0]["code_listings"], 2)
                self.assertEqual(
                    editorial.main(
                        ["--update-baseline", "--accept-shrink", "--reason", "围栏定义收紧"]
                    ),
                    0,
                )
                with open(path, encoding="utf-8") as fh:
                    payload = json.load(fh)
        self.assertEqual(payload["files"][0]["code_listings"], 1)
        self.assertEqual(payload["accepted_shrinks"][0]["reason"], "围栏定义收紧")

    def test_every_preset_carries_every_element(self):
        """A preset that forgot an element would silently drop it from the profile."""
        editorial = self.module("editorial")
        names = {spec["name"] for spec in editorial.ELEMENTS}
        presets = self.module("_editorial").PRESETS
        for preset, rules in presets.items():
            self.assertEqual(set(rules), names, preset)


class EditorialInventoryEdgesTest(FixtureCase):
    """Resolving the baseline, measuring the book, and a write that cannot land."""

    def test_the_baseline_path_is_resolved_when_asked(self):
        self.assertTrue(self.module("editorial").baseline_path().endswith("editorial.json"))

    def test_measure_reports_the_profile_rules_and_files(self):
        editorial = self.module("editorial")
        profile = {
            "profile": "tutorial",
            "problems": [],
            "rules": {
                spec["name"]: {"enabled": False, "min_items": 0} for spec in editorial.ELEMENTS
            },
        }
        with (
            mock.patch.object(editorial._editorial, "load_profile", return_value=profile),
            mock.patch.object(editorial._config, "chapter_coverage", return_value={}),
        ):
            metrics = editorial.measure()
        for key in ("profile", "rules", "files", "problems"):
            self.assertIn(key, metrics)

    def test_a_baseline_that_cannot_be_written_is_an_error(self):
        editorial = self.module("editorial")
        with mock.patch.object(editorial._baseline, "save_at", side_effect=OSError("denied")):
            with self.assertRaises(SystemExit):
                editorial.save_baseline({"profile": "tutorial", "files": []})

    def test_configuration_problems_are_printed_with_the_report(self):
        editorial = self.module("editorial")
        metrics = {"profile": "tutorial", "rules": {}, "files": [], "problems": ["bad key"]}
        buffer = io_mod.StringIO()
        with (
            mock.patch.object(editorial, "measure", return_value=metrics),
            mock.patch.object(editorial, "load_baseline", return_value={}),
            redirect_stdout(buffer),
        ):
            editorial.main([])
        self.assertIn("configuration: bad key", buffer.getvalue())

    def test_a_blockquote_line_that_is_not_an_item_is_skipped(self):
        text = "> **学习目标**:\n> 一句说明。\n> - 第一条\n> - 第二条\n"
        self.assertEqual(self.module("editorial").blockquote_items(text, "学习目标"), 2)


class RepeatShapeTest(FixtureCase):
    """Sentences that share one shape are templates, and only a book-wide count shows it."""

    def write_chapter(self, name: str, body: str) -> str:
        return self.write(os.path.join("manuscript", name), body)

    def test_the_shape_keeps_the_frame_and_drops_the_specifics(self):
        shape = self.module("editorial").sentence_shape(
            "图 6-84 是 `Linear` 与 `Quadratic` 的对比。"
        )
        other = self.module("editorial").sentence_shape("图 7-3 是 `A` 与 `B` 的对比。")
        self.assertEqual(shape, other)

    def test_two_different_frames_are_two_shapes(self):
        left = self.module("editorial").sentence_shape("图 6-84 是两种种子选择的对比。")
        right = self.module("editorial").sentence_shape("这一节解释 `Page` 如何保留旧版本。")
        self.assertNotEqual(left, right)

    def test_a_shape_over_the_limit_is_reported_with_its_first_site(self):
        body = "".join(f"如图 6-{index} 所示。\n\n" for index in range(1, 26))
        path = self.write_chapter("ch1-test.md", body)
        problems = self.module("editorial").repeated_shapes([path], 20)
        self.assertEqual(len(problems), 1)
        self.assertIn("25 句同形", problems[0])
        self.assertIn("ch1-test.md:1", problems[0])

    def test_a_shape_under_the_limit_is_silent(self):
        body = "".join(f"如图 6-{index} 所示。\n\n" for index in range(1, 6))
        path = self.write_chapter("ch1-test.md", body)
        self.assertEqual(self.module("editorial").repeated_shapes([path], 20), [])

    def test_the_limit_comes_from_style_with_a_default(self):
        module = self.module("editorial")
        with mock.patch.object(module, "_config") as config:
            config.STYLE_POLICY = {"repetition": {"max_same_shape": 5}}
            self.assertEqual(module.repetition_limit(), 5)
            config.STYLE_POLICY = {}
            self.assertEqual(module.repetition_limit(), 20)


if __name__ == "__main__":
    unittest.main()
