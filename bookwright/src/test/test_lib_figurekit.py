#!/usr/bin/env python3
"""Generated diagrams: fixed order, fixed width, and the same bytes on every run."""

from __future__ import annotations

import importlib
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

PACKAGES = {
    "org.a": {"files": 2, "depends_on": {"org.b": 5, "org.c": 1}},
    "org.b": {"files": 3, "depends_on": {"org.a": 9}},
    "org.c": {"files": 1, "depends_on": {}},
}


class DependencyGraphTest(unittest.TestCase):
    def setUp(self):
        self.kit = importlib.import_module("lib.figurekit")

    def test_edges_are_heaviest_first_and_carry_their_count(self):
        lines = self.kit.dependency_graph(PACKAGES)
        self.assertEqual(len(lines), 3)
        self.assertIn("org.a", lines[0])
        self.assertIn("org.b", lines[0])
        self.assertIn("5", lines[0])
        self.assertLess(lines[0].find("5"), len(lines[0]))

    def test_the_same_input_renders_the_same_bytes(self):
        self.assertEqual(
            self.kit.dependency_graph(PACKAGES), self.kit.dependency_graph(dict(PACKAGES))
        )

    def test_only_restricts_the_sources_not_the_targets(self):
        lines = self.kit.dependency_graph(PACKAGES, only=["org.a"])
        self.assertTrue(all(line.startswith("org.a") for line in lines if "▶" in line), lines)
        self.assertTrue(any("org.c" in line for line in lines), lines)

    def test_the_width_budget_is_respected(self):
        wide = {"org." + "x" * 40: {"files": 1, "depends_on": {"org." + "y" * 40: 3}}}
        for width in (40, 60, 100):
            for line in self.kit.dependency_graph(wide, width=width):
                self.assertLessEqual(self.kit._mdutil.display_width(line), width, line)

    def test_an_empty_inventory_says_so_instead_of_drawing_nothing(self):
        self.assertEqual(self.kit.dependency_graph({}), ["（没有记录到跨包引用）"])

    def test_a_call_chain_names_every_step_with_its_anchor(self):
        lines = self.kit.call_chain(
            [("Page.copy()", "Page.java:380"), ("Page.write()", "Page.java:402")]
        )
        self.assertEqual(len(lines), 2)
        self.assertIn("Page.java:380", lines[0])
        self.assertTrue(lines[1].startswith("↓"))

    def test_the_block_envelope_is_what_a_refresh_looks_for(self):
        lines = self.kit.block("deps", self.kit.fence(["x"]))
        self.assertEqual(lines[0], "<!-- generated:figure:deps -->")
        self.assertEqual(lines[-1], "<!-- /generated -->")


EXCERPT = [
    "## 4.2 提交路径",
    "",
    "```java",
    "// SessionLocal.java:686",
    "public void commit(Transaction t) {",
    "  TransactionStore.commit(t);",
    "  Arrays.fill(buffer, 0);",
    "  Utils.newSmallArrayList();",
    "}",
    "```",
    "",
    "```json",
    '{"a": 1}',
    "MVMap.operate(key);",
    "```",
    "",
]


class ExcerptChainTest(unittest.TestCase):
    def setUp(self):
        self.kit = importlib.import_module("lib.figurekit")
        from lib import _config

        patcher = mock.patch.object(_config, "source_suffixes", return_value=(".java",))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_only_anchored_calls_are_steps(self):
        steps = self.kit.excerpt_chain(EXCERPT)
        self.assertTrue(steps)
        self.assertTrue(all(anchor for _call, anchor in steps))

    def test_a_call_from_an_unrelated_library_is_not_a_step(self):
        steps = self.kit.excerpt_chain(EXCERPT, keep={"TransactionStore", "Utils"})
        calls = [call for call, _anchor in steps]
        self.assertIn("TransactionStore.commit(…", calls)
        self.assertNotIn("Arrays.fill(…", calls)

    def test_keep_restricts_steps_to_the_projects_own_classes(self):
        steps = self.kit.excerpt_chain(EXCERPT, keep={"TransactionStore"})
        self.assertEqual([call for call, _a in steps], ["TransactionStore.commit(…"])

    def test_a_fence_without_a_citation_contributes_nothing(self):
        steps = self.kit.excerpt_chain(EXCERPT, keep={"MVMap"})
        self.assertEqual(steps, [])

    def test_a_section_restriction_scopes_the_scan(self):
        self.assertEqual(self.kit.excerpt_chain(EXCERPT, section="9.9 不存在", keep={"MVMap"}), [])
        self.assertTrue(
            self.kit.excerpt_chain(EXCERPT, section="4.2 提交路径", keep={"TransactionStore"})
        )

    def test_the_chain_renders_with_width(self):
        steps = self.kit.excerpt_chain(EXCERPT, keep={"TransactionStore"})
        for line in self.kit.call_chain(steps, width=40):
            self.assertLessEqual(self.kit._mdutil.display_width(line), 40)

    def test_an_unreadable_edge_weight_is_not_an_edge(self):
        lines = self.kit.dependency_graph({"org.a": {"depends_on": {"org.b": "许多"}}})
        self.assertEqual(lines, ["（没有记录到跨包引用）"])

    def test_the_edges_past_the_budget_are_counted_in_one_line(self):
        lines = self.kit.dependency_graph(PACKAGES, max_edges=1)
        self.assertTrue(any("其余 2 条引用" in line for line in lines), lines)

    def test_a_chain_without_steps_says_so(self):
        self.assertEqual(self.kit.call_chain([]), ["（没有可供串联的调用点）"])

    def test_the_project_classes_come_from_named_entries_only(self):
        names = self.kit.project_classes(
            {
                "org.a": {"classes": [{"name": "A"}, "not a mapping", {"name": ""}]},
            }
        )
        self.assertEqual(names, {"A"})

    def test_a_section_stops_at_the_next_heading(self):
        lines = EXCERPT + [
            "## 4.3 收尾",
            "",
            "```java",
            "// Other.java:9",
            "MVMap.operate(key);",
            "```",
        ]
        self.assertEqual(self.kit.excerpt_chain(lines, section="4.2 提交路径", keep={"MVMap"}), [])

    def test_the_same_call_twice_in_a_fence_is_one_step(self):
        lines = [
            "```java",
            "// A.java:1-3",
            "TransactionStore.commit(t);",
            "TransactionStore.commit(t);",
            "```",
        ]
        self.assertEqual(len(self.kit.excerpt_chain(lines, keep={"TransactionStore"})), 1)

    def test_the_limit_stops_the_chain(self):
        lines = ["```java", "// A.java:1-4", "MVMap.get(k);", "MVMap.put(k, v);", "```"]
        self.assertEqual(len(self.kit.excerpt_chain(lines, limit=1)), 1)


if __name__ == "__main__":
    unittest.main()
