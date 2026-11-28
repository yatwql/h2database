#!/usr/bin/env python3
"""Generated diagrams: fixed order, fixed width, and the same bytes on every run."""

from __future__ import annotations

import importlib
import unittest

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

PACKAGES = {
    'org.a': {'files': 2, 'depends_on': {'org.b': 5, 'org.c': 1}},
    'org.b': {'files': 3, 'depends_on': {'org.a': 9}},
    'org.c': {'files': 1, 'depends_on': {}},
}


class DependencyGraphTest(unittest.TestCase):
    def setUp(self):
        self.kit = importlib.import_module("lib.figurekit")

    def test_edges_are_heaviest_first_and_carry_their_count(self):
        lines = self.kit.dependency_graph(PACKAGES)
        self.assertEqual(len(lines), 3)
        self.assertIn('org.a', lines[0])
        self.assertIn('org.b', lines[0])
        self.assertIn('5', lines[0])
        self.assertLess(lines[0].find('5'), len(lines[0]))

    def test_the_same_input_renders_the_same_bytes(self):
        self.assertEqual(self.kit.dependency_graph(PACKAGES),
                         self.kit.dependency_graph(dict(PACKAGES)))

    def test_only_restricts_the_sources_not_the_targets(self):
        lines = self.kit.dependency_graph(PACKAGES, only=['org.a'])
        self.assertTrue(all(line.startswith('org.a') for line in lines if '▶' in line), lines)
        self.assertTrue(any('org.c' in line for line in lines), lines)

    def test_the_width_budget_is_respected(self):
        wide = {'org.' + 'x' * 40: {'files': 1, 'depends_on': {'org.' + 'y' * 40: 3}}}
        for width in (40, 60, 100):
            for line in self.kit.dependency_graph(wide, width=width):
                self.assertLessEqual(self.kit._mdutil.display_width(line), width, line)

    def test_an_empty_inventory_says_so_instead_of_drawing_nothing(self):
        self.assertEqual(self.kit.dependency_graph({}), ['（没有记录到跨包引用）'])

    def test_a_call_chain_names_every_step_with_its_anchor(self):
        lines = self.kit.call_chain([('Page.copy()', 'Page.java:380'), ('Page.write()', 'Page.java:402')])
        self.assertEqual(len(lines), 2)
        self.assertIn('Page.java:380', lines[0])
        self.assertTrue(lines[1].startswith('↓'))

    def test_the_block_envelope_is_what_a_refresh_looks_for(self):
        lines = self.kit.block('deps', self.kit.fence(['x']))
        self.assertEqual(lines[0], '<!-- generated:figure:deps -->')
        self.assertEqual(lines[-1], '<!-- /generated -->')


if __name__ == "__main__":
    unittest.main()
