#!/usr/bin/env python3
"""The audit that asks whether a drawing's names exist in the source tree.

One case per shape that matters: a name the tree never spells is reported, a name it does
spell is not, and a conceptual drawing (no calls, no dotted members) is not accused of
anything. Whether a figure is *faithful* is `audit/figure_facts.py`'s question and needs a
provenance range; this one needs nothing but the tree.

The wide reading has its own cases because it asks a different question: a box drawn one
column too narrow cuts a name in half, and half a name is none of the three narrow shapes.
The cases below pin the split between the two kinds (`truncated` against `absent`) and the
ratchet that keeps a chapter's readings from rising.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


class FigureNamesTest(unittest.TestCase):
    def setUp(self):
        from audit import figure_members

        self.mod = figure_members

    def test_a_call_is_a_claim_the_tree_must_satisfy(self):
        names = self.mod.figure_names(["│  store()  │", "│  flushAll()  │"])
        self.assertIn("store", names)
        self.assertIn("flushAll", names)

    def test_a_dotted_member_names_both_sides(self):
        names = self.mod.figure_names(["MVStore.moveRoot()"])
        self.assertIn("MVStore", names)
        self.assertIn("moveRoot", names)

    def test_a_drawing_without_api_shapes_accuses_nobody(self):
        names = self.mod.figure_names(["┌──────┐", "│ YES  │", "└──────┘", "COW + Derby"])
        self.assertEqual(names, set())

    def test_statement_rows_are_not_read_as_drawing(self):
        names = self.mod.figure_names(["<!-- 源：A.java:1-2 -->", "│  draw()  │"])
        self.assertNotIn("源", names)


class SourceNamesTest(unittest.TestCase):
    def test_the_vocabulary_comes_from_what_the_tree_spells(self):
        from audit import figure_members

        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "Widget.java")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("class Widget { void spin() { calls(); } }\n")
            names = figure_members.source_names([root])
        self.assertIn("Widget", names)
        self.assertIn("spin", names)
        self.assertIn("calls", names)

    def test_a_name_the_tree_never_spells_stays_absent(self):
        from audit import figure_members

        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "Widget.java")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("class Widget {}\n")
            names = figure_members.source_names([root])
        self.assertNotIn("acquireFileLock", names)


class SourceVocabularyTest(unittest.TestCase):
    """The vocabulary is read by the suffixes `[sources]` declares, not by one language's.

    `lib/figurenames.py` serves whichever book points `[sources]` at whichever tree: a
    suffix it decided on its own would read nothing in a tree of any other language, and an
    empty vocabulary calls every name a drawing asserts absent.
    """

    def setUp(self):
        from lib import _config, figurenames

        self._config, self.figurenames = _config, figurenames
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.write(
            "tree-gizmo/Gizmo.py",
            "class Gizmo:\n    def spin_rate(self):\n        return 1\n",
        )
        self.write("tree-gizmo/Legacy.java", "class JavaOnly { void spin() {} }\n")
        policy = os.path.join(self.root, "data", "config", "base.json")
        with open(policy, encoding="utf-8") as handle:
            payload = json.load(handle)
        payload["sources"] = {
            "src_main": "tree-gizmo",
            "languages": ["python"],
            "suffixes": {"python": ".py"},
        }
        with open(policy, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)

    def write(self, rel: str, text: str) -> None:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def vocabulary(self) -> set[str]:
        with self._config.use(self._config.Config(self.root)):
            tree = self.figurenames.SourceTree.of_book()
        if tree is None:
            self.fail("the fixture book declares a readable source tree")
        return tree.names

    def test_a_tree_of_another_language_has_a_vocabulary(self):
        names = self.vocabulary()
        self.assertIn("Gizmo", names)
        self.assertIn("spin_rate", names)

    def test_a_file_of_an_undeclared_language_is_not_read(self):
        self.assertNotIn("JavaOnly", self.vocabulary())

    def test_a_tree_its_suffixes_match_no_file_is_no_tree(self):
        """`[sources]` pointing at a folder with no file of its languages names nothing.

        That is the same case as a book declaring no tree at all: `of_book` says so, and a
        writer with no tree reports the skip instead of accusing the manuscript of naming
        members the tree lacks.
        """
        from manuscript import diagram_assets

        os.remove(os.path.join(self.root, "tree-gizmo", "Gizmo.py"))
        with self._config.use(self._config.Config(self.root)):
            tree = self.figurenames.SourceTree.of_book()
        self.assertIsNone(tree)
        self.assertFalse(diagram_assets.unknown_members(tree, "1-1", ["│  Colle  │"]))


# A drawing a box cut short: both names exist in the tree in full, and both are too long
# for the width it was drawn at. The narrow reading sees nothing here — no call, no dotted
# member, no backticked name — which is the whole reason the wide reading exists.
CUT = "┌────────────────┐\n│ ValueInt       │\n│ ColverResolver │\n└────────────────┘"
TREE = "class ValueInteger {}\nclass ColumnResolver {}\nclass ValueLong {}\n"


def chapter(figure: str, drawing: str, sketch: bool = False) -> str:
    """One captioned `text` figure, in the shape `_mdfigures.figure_blocks` owns."""
    rows = [f"**图 {figure}: 一张图**", "", "```text"]
    if sketch:
        rows.append("<!-- 示意：盒宽切断的那一类只在这条宽判据里看得见 -->")
    rows += [*drawing.split("\n"), "```", ""]
    return "\n".join(rows)


class WideNamesTest(unittest.TestCase):
    """The wide shape: any humped word, whether it is called, dotted or backticked."""

    def setUp(self):
        from lib import _mdfigures

        self.mod = _mdfigures

    def test_a_name_the_box_cut_short_is_read_here_and_nowhere_else(self):
        from audit import figure_members

        body: list[str] = list(CUT.split("\n"))
        self.assertIn("ValueInt", self.mod.wide_names(body))
        self.assertIn("ColverResolver", self.mod.wide_names(body))
        self.assertEqual(figure_members.figure_names(body), set())

    def test_statement_rows_are_not_read_as_drawing(self):
        names = self.mod.wide_names(["<!-- 源：ValueInteger:1-2 -->", "│ drawBox │"])
        self.assertNotIn("ValueInteger", names)
        self.assertIn("drawBox", names)

    def test_layout_words_and_short_names_are_not_names(self):
        names = self.mod.wide_names(["│ YES │", "│ OK │", "└─────┘"])
        self.assertEqual(names, set())
        # `YES` carries a capital like a name does, so the shape alone lets it through;
        # the all-caps filter and the three-character floor are what drop it
        self.assertNotIn("YES", names)

    def test_a_word_the_drawing_says_in_caps_is_not_a_name(self):
        """`带内大写` is a mixed-case name: a caps word is something the drawing says."""
        names = self.mod.wide_names(["│ MVCC │", "│ JSON │", "│ ACTIVE │", "│ ValueInt │"])
        self.assertEqual(names, {"ValueInt"})


class TruncationTest(unittest.TestCase):
    """`truncated` is a head of a real identifier; a misspelling is something else."""

    def setUp(self):
        from audit import figure_members

        self.mod = figure_members

    def test_a_head_of_a_longer_identifier_is_a_truncation(self):
        ordered = sorted(["ValueInteger", "ValueLong", "ColumnResolver"])
        self.assertEqual(self.mod.truncated_into("ValueInt", ordered), "ValueInteger")

    def test_a_name_the_tree_spells_differently_is_no_truncation(self):
        ordered = sorted(["ColumnResolver"])
        self.assertIsNone(self.mod.truncated_into("ColverResolver", ordered))

    def test_a_few_letters_are_not_evidence_of_a_cut(self):
        self.assertIsNone(self.mod.truncated_into("Val", ["ValueInteger"]))


class PrefixCutTest(unittest.TestCase):
    """The recall the humped shape lacks: a cut that carries no inner capital.

    `Colle` and `Isolat` are `Collection` and `Isolation` a box stopped short of, and
    neither has a capital after its first letter — so `HUMPED_RE` never matches them and
    the prefix reading is the only one that sees the cut.
    """

    def setUp(self):
        from audit import figure_members

        self.mod = figure_members
        self.tree = {"Collection", "Isolation"}
        self.ordered = sorted(self.tree)

    def cuts(self, *rows: str) -> set[str]:
        return self.mod.prefix_cuts(list(rows), self.ordered, self.tree)

    def test_a_cut_without_an_inner_capital_is_read_as_a_cut(self):
        self.assertEqual(self.cuts("│  Colle  │", "│  Isolat  │"), {"Colle", "Isolat"})

    def test_a_word_that_begins_no_identifier_is_not_reported(self):
        """A misspelling is not a cut: nothing in the tree starts with `Alice`."""
        self.assertEqual(self.cuts("│  Alice  │"), set())

    def test_an_all_caps_word_that_begins_nothing_is_not_reported(self):
        """A caps word is something the drawing says; only a real prefix makes it a cut."""
        self.assertEqual(self.cuts("│  ACID  │", "│  ACTIVE  │"), set())

    def test_statement_rows_are_not_read_as_drawing(self):
        self.assertEqual(self.cuts("<!-- 源：Collection:1-2 -->"), set())

    def test_a_complete_label_sharing_a_head_is_not_a_cut(self):
        """The word must run into the wall; a complete label ends in space or punctuation.

        `FOOTER` beside `FOOTER_LENGTH`, `Fletcher-32` beside `getFletcher32` and `Alter*`
        beside `AlterDomain` are whole words: the space, the hyphen and the wildcard are
        what follows them, not a box edge.
        """
        tree = {"FOOTER_LENGTH", "getFletcher32", "AlterDomain"}
        rows = ["│ FOOTER 字节缺失) │", "├─ Fletcher-32 OK? ─┤", "│ Create*/Alter* 对象 │"]
        self.assertEqual(
            self.mod.prefix_cuts(rows, sorted(tree), tree),
            set(),
        )


class WideGateCase(unittest.TestCase):
    """One chapter over one tree: what the two kinds are, and what the ratchet allows."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.write("src/main/pkg/Widget.java", TREE)
        self.manuscript(chapter("1-1", CUT))
        self.write(
            "data/book/book.toml",
            "\n".join(
                [
                    "[book]",
                    'title = "测试之书"',
                    'version = "0.1"',
                    'merged_name = "test-book"',
                    "",
                    "[paths]",
                    'manuscript = "data/manuscript"',
                    'dist = "dist"',
                    'docs = "docs"',
                    'tools = "tools"',
                    "",
                    "[chapters]",
                    'files = ["ch1-test.md"]',
                    "",
                    "[sources]",
                    'src_main = "src/main"',
                    'languages = ["java"]',
                    'suffixes = {java = ".java"}',
                    "",
                ]
            ),
        )

    def write(self, rel: str, text: str) -> None:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def manuscript(self, text: str) -> None:
        self.write("data/manuscript/ch1-test.md", text)

    def gate(self, *args: str) -> tuple[int, dict]:
        """Run the wide reading over this tree; returns (exit code, parsed report)."""
        proc = _fixture.run(self.root, "figure_members.py", "--wide", "--json", *args)
        self.assertEqual(proc.stderr, "", proc.stderr)
        return proc.returncode, json.loads(proc.stdout)

    def baseline(self) -> str:
        return os.path.join(self.root, "data", "baselines", "figure-wide.json")

    def test_the_two_kinds_are_counted_apart(self):
        _code, report = self.gate("--gate")
        self.assertEqual(report["files"]["ch1-test.md"], {"wide": 2, "truncated": 1})
        row = report["rows"][0]
        self.assertEqual(row["truncated"], {"ValueInt": "ValueInteger"})
        self.assertEqual(row["absent"], ["ColverResolver"])

    def test_a_conceptual_figure_is_not_accused(self):
        self.manuscript(chapter("1-1", CUT, sketch=True))
        _code, report = self.gate("--gate")
        self.assertEqual(report["files"]["ch1-test.md"], {"wide": 0, "truncated": 0})

    def test_a_cut_without_an_inner_capital_is_truncated_not_absent(self):
        """`Colle` and `Isolat` carry no inner capital: only the prefix reading sees them."""
        self.write("src/main/pkg/Widget.java", TREE + "class Collection {}\nclass Isolation {}\n")
        self.manuscript(
            chapter("1-1", "┌────────────┐\n│ Colle      │\n│ Isolat     │\n└────────────┘")
        )
        _code, report = self.gate("--gate")

        row = report["rows"][0]
        self.assertEqual(row["truncated"], {"Colle": "Collection", "Isolat": "Isolation"})
        self.assertEqual(row["absent"], [])
        self.assertEqual(report["files"]["ch1-test.md"], {"wide": 2, "truncated": 2})

    def test_a_reading_above_the_recorded_one_fails_and_a_fall_passes(self):
        code, report = self.gate("--update-baseline")
        self.assertEqual(code, 0, report)
        self.assertEqual(self.gate("--gate")[0], 0)

        self.manuscript(chapter("1-1", "\n".join([CUT, "│ newPrepared │"])))
        code, report = self.gate("--gate")
        self.assertEqual(code, 1)
        self.assertTrue(report["rises"], report)
        self.assertIn("ch1-test.md", report["rises"][0])

        self.manuscript(chapter("1-1", "┌──────┐\n│ box  │\n└──────┘"))
        self.assertEqual(self.gate("--gate")[0], 0, "a fall is not a failure")

    def test_a_dropped_truncation_cannot_pay_for_an_invented_name(self):
        self.gate("--update-baseline")
        accepted = json.loads(open(self.baseline(), encoding="utf-8").read())
        accepted["files"]["ch1-test.md"] = {"wide": 1, "truncated": 0}
        with open(self.baseline(), "w", encoding="utf-8") as fh:
            json.dump(accepted, fh)
        code, report = self.gate("--gate")
        self.assertEqual(code, 1)
        self.assertIn("wide", report["rises"][0])

    def test_a_rise_in_one_kind_fails_while_the_total_stands_still(self):
        """`truncated` is its own ratchet: the same total over a worse split still rises."""
        self.gate("--update-baseline")
        accepted = json.loads(open(self.baseline(), encoding="utf-8").read())
        accepted["files"]["ch1-test.md"] = {"wide": 2, "truncated": 0}
        with open(self.baseline(), "w", encoding="utf-8") as fh:
            json.dump(accepted, fh)
        code, report = self.gate("--gate")

        self.assertEqual(report["files"]["ch1-test.md"], {"wide": 2, "truncated": 1})
        self.assertEqual(code, 1)
        self.assertEqual(len(report["rises"]), 1, report["rises"])
        self.assertIn("truncated", report["rises"][0])

    def test_an_empty_tree_cannot_be_ratcheted_in(self):
        """No vocabulary, no baseline: every name would read as absent for the wrong reason."""
        os.remove(os.path.join(self.root, "src", "main", "pkg", "Widget.java"))
        proc = _fixture.run(self.root, "figure_members.py", "--wide", "--json", "--update-baseline")
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("源码树", proc.stderr)
        self.assertFalse(os.path.exists(self.baseline()))

    def test_a_tree_that_spells_nothing_is_not_read_as_a_book_of_bad_names(self):
        """No readable tree: the reading says so and passes, as `SourceTree.of_book` asks.

        An empty vocabulary makes every name a box holds absent, which is a fact about the
        tree this run could not read — not about the drawing.
        """
        os.remove(os.path.join(self.root, "src", "main", "pkg", "Widget.java"))
        for flags in (("--wide", "--gate"), ("--wide",)):
            proc = _fixture.run(self.root, "figure_members.py", "--json", *flags)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("源码树", proc.stderr)

    def test_a_half_of_the_wide_reading_needs_the_other_one(self):
        """`--gate` and `--update-baseline` each read the wide baseline; `--wide` comes too."""
        for flags in (("--gate",), ("--update-baseline",)):
            proc = _fixture.run(self.root, "figure_members.py", *flags)
            self.assertEqual(proc.returncode, 2, proc.stdout)
            self.assertIn("--wide", proc.stderr)

    def test_judging_and_rewriting_the_baseline_at_once_is_a_usage_error(self):
        proc = _fixture.run(self.root, "figure_members.py", "--wide", "--gate", "--update-baseline")
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertIn("不能同时", proc.stderr)


if __name__ == "__main__":
    unittest.main()
