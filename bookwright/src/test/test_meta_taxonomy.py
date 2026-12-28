#!/usr/bin/env python3
"""Meta: every suite declares a valid layer/tier and follows the naming rule."""
from __future__ import annotations

import ast
import importlib
import os
import unittest

import _fixture

_fixture.ensure_tools_path()

# imported through importlib: no import statement may follow the path setup
_tags = importlib.import_module('_tags')

TEST_DIR = os.path.dirname(os.path.abspath(__file__))
TAGS = ('layer:infra', 'tier:fast')


def suites() -> list[str]:
    return sorted(name for name in os.listdir(TEST_DIR)
                  if name.startswith('test_') and name.endswith('.py'))


def parse_suite(name: str) -> ast.Module:
    with open(os.path.join(TEST_DIR, name), encoding='utf-8') as fh:
        return ast.parse(fh.read())


def module_tags(name: str) -> tuple[str, ...]:
    tree = parse_suite(name)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                getattr(target, 'id', '') == 'TAGS' for target in node.targets):
            try:
                return tuple(ast.literal_eval(node.value))
            except ValueError:
                return ()
    return ()


class DocumentationCoverageTest(unittest.TestCase):
    """Every suite and every wrapper is named in the document that lists them.

    Two lists are hand-maintained (`folder.md` §2.3 for suites,
    `scripts-and-reference.md` §2 for wrappers); without this, a new file appears in
    the tree and nowhere else, which is how five suites and six wrappers went missing.
    """

    def test_every_suite_is_listed_in_the_folder_map(self):
        path = os.path.join(os.path.dirname(TEST_DIR), "..", "docs", "managements", "folder.md")
        with open(os.path.normpath(path), encoding="utf-8") as fh:
            documented = fh.read()
        self.assertEqual([n for n in suites() if n not in documented], [])

    def test_every_shell_wrapper_is_in_the_reference(self):
        root = os.path.join(os.path.dirname(TEST_DIR), "..")
        scripts = os.path.normpath(os.path.join(root, "scripts"))
        path = os.path.normpath(
            os.path.join(root, "docs", "manuals", "scripts-and-reference.md")
        )
        with open(path, encoding="utf-8") as fh:
            documented = fh.read()
        names = sorted(n for n in os.listdir(scripts) if n.endswith(".sh"))
        self.assertEqual([n for n in names if n not in documented], [])


class TaxonomyTest(unittest.TestCase):
    def test_every_suite_declares_a_valid_tag_set(self):
        for name in suites():
            if name == 'test_meta_taxonomy.py':
                continue
            with self.subTest(suite=name):
                labels = module_tags(name)
                self.assertTrue(labels, f'{name} has no TAGS')
                self.assertEqual(_tags.validate(labels), [], f'{name}: {labels}')

    def test_declared_layer_matches_the_filename(self):
        for name in suites():
            if name == 'test_meta_taxonomy.py':
                continue
            parts = name.removesuffix('.py').split('_')
            if len(parts) < 2 or parts[1] not in _tags.LAYERS:
                continue  # legacy name: the TAGS declaration is the authority
            with self.subTest(suite=name):
                declared = [label.split(':', 1)[1] for label in module_tags(name)
                            if label.startswith('layer:')]
                self.assertEqual(declared[0], _tags.layer_of(name),
                                 f'{name} declares layer:{declared[0]}')

    def test_suite_names_are_lower_snake_case(self):
        # preferred form is test_<layer>_<object>.py; legacy names are accepted
        # while they declare their layer in TAGS (checked above)
        for name in suites():
            with self.subTest(suite=name):
                stem = name.removesuffix('.py')
                self.assertRegex(stem, r'^test_[a-z0-9_]+$')

    def test_case_classes_are_named_as_subjects(self):
        for name in suites():
            tree = parse_suite(name)
            for node in tree.body:
                if not isinstance(node, ast.ClassDef):
                    continue
                if not any(isinstance(base, ast.Name) and base.id in
                           ('TestCase', 'DepthCase') for base in node.bases):
                    continue
                with self.subTest(suite=name, klass=node.name):
                    self.assertTrue(node.name.startswith('Test')
                                    or node.name.endswith(('Test', 'Case')),
                                    f'{name}: {node.name} does not name its subject')

    def test_case_names_are_unique_within_a_suite(self):
        """Same-name cases across classes obscure which behaviour a failure names."""
        for name in suites():
            tree = parse_suite(name)
            seen: dict[str, list[int]] = {}
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'):
                    seen.setdefault(node.name, []).append(node.lineno)
            duplicates = {case: lines for case, lines in seen.items() if len(lines) > 1}
            with self.subTest(suite=name):
                self.assertEqual(duplicates, {}, f'{name}: {duplicates}')

    def test_a_main_guard_never_precedes_a_test_definition(self):
        """`python test_x.py` must run every case, so the guard goes last."""
        for name in suites():
            tree = parse_suite(name)
            guard = None
            for node in tree.body:
                if (isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
                        and isinstance(node.test.left, ast.Name)
                        and node.test.left.id == '__name__'):
                    guard = node
            if guard is None:
                continue
            later = [n.name for n in tree.body
                     if isinstance(n, (ast.ClassDef, ast.FunctionDef))
                     and n.lineno > guard.lineno and not n.name.startswith('_')]
            with self.subTest(suite=name):
                self.assertEqual(later, [], f'{name}: the __main__ guard precedes {later}')

    def test_layer_directories_have_suites(self):
        layers = {
            label.split(':', 1)[1]
            for name in suites()
            for label in module_tags(name)
            if label.startswith('layer:')
        }
        for layer in ('audit', 'render', 'ingest', 'manuscript', 'app', 'lib'):
            with self.subTest(layer=layer):
                self.assertIn(layer, layers, f'no suite covers {layer}')


if __name__ == '__main__':
    unittest.main()
