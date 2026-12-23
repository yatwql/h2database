#!/usr/bin/env python3
"""Python analyzer: modules from directories, units from the AST."""

from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()


def load_analyzer():
    """The analyzer lives in a nested package, so load it by path."""
    path = os.path.join(_fixture.TOOLS_DIR, "ingest", "languages", "python.py")
    spec = importlib.util.spec_from_file_location("python_analyzer", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load the analyzer from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PythonAnalyzer()


class PythonAnalyzerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.analyzer = load_analyzer()

    def write(self, rel: str, body: str) -> str:
        path = os.path.join(self.tmp.name, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)
        return path

    def test_module_summary_comes_from_the_docstring(self):
        path = self.write("pkg/mod.py", '"""模块说明。"""\n\n\ndef public():\n    pass\n')
        module = self.analyzer.parse(path)
        self.assertEqual(module.summary, "模块说明。")

    def test_public_functions_become_units(self):
        path = self.write(
            "pkg/fn.py", '"""d"""\n\n\ndef public():\n    pass\n\n\ndef _hidden():\n    pass\n'
        )
        module = self.analyzer.parse(path)
        names = [unit.name for unit in module.units]
        self.assertIn("public", names)
        self.assertNotIn("_hidden", names)

    def test_classes_expose_their_public_methods(self):
        path = self.write(
            "pkg/cls.py",
            '"""d"""\n\n\nclass Widget:\n    """组件。"""\n\n'
            "    def run(self):\n        pass\n\n"
            "    def _helper(self):\n        pass\n",
        )
        unit = next(u for u in self.analyzer.parse(path).units if u.name == "Widget")
        self.assertEqual(unit.api, ["run"])
        self.assertEqual(unit.kind, "class")

    def test_unparsable_source_is_returned_as_unparsed(self):
        path = self.write("pkg/broken.py", "def broken(:\n")
        module = self.analyzer.parse(path)
        self.assertEqual(module.package, "unparsed")
        self.assertEqual(module.lines, 1)

    def test_package_name_follows_the_directory(self):
        path = self.write("pkg/sub/mod.py", '"""d"""\n')
        module = self.analyzer.parse(path)
        self.assertTrue(module.package.endswith("pkg.sub") or module.package == "pkg.sub")

    def test_suffix_is_registered_for_digest(self):
        self.assertIn(".py", self.analyzer.suffixes)




class PythonImportDepsTest(unittest.TestCase):
    """Imports become dependencies, including dotted ones (first segment only)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.analyzer = load_analyzer()

    def test_dotted_imports_count_their_top_level_package(self):
        path = os.path.join(self.tmp.name, "mod.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("import os\nimport a.b.c\nfrom x.y import z\n")
        module = self.analyzer.parse(path)
        self.assertEqual(module.depends_on.get("a"), 1)
        self.assertEqual(module.depends_on.get("x"), 1)
        self.assertEqual(module.depends_on.get("os"), 1)

    def test_future_imports_are_not_dependencies(self):
        path = os.path.join(self.tmp.name, "mod.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("from __future__ import annotations\nimport os\n")
        module = self.analyzer.parse(path)
        self.assertNotIn("__future__", module.depends_on)
        self.assertEqual(module.depends_on.get("os"), 1)
        self.assertNotIn(
            "__future__", [str(row.get("module")) for row in module.imports]
        )


class PythonTreeDependencyTest(unittest.TestCase):
    """Root-level modules and path-segment test filtering on a real tree."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "tree")
        self.analyzer = load_analyzer()

    def write(self, rel: str, body: str) -> str:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_root_siblings_are_internal_and_future_is_filtered(self):
        self.write("helper.py", "def thing():\n    return 1\n")
        self.write(
            "caller.py",
            "from __future__ import annotations\nimport helper\n",
        )
        self.write("pkg/user.py", "from helper import thing\n")
        inventory = self.analyzer.analyze(self.root)
        root = inventory["packages"]["root"]
        self.assertNotIn("__future__", root["depends_on"])
        self.assertNotIn("helper", root["depends_on"])
        self.assertEqual(inventory["packages"]["pkg"]["depends_on"].get("root"), 1)

    def test_test_named_modules_in_production_paths_are_not_tests(self):
        self.write("test_report.py", "def render():\n    return 1\n")
        self.write("audit/test_redundancy.py", "def audit():\n    return 1\n")
        self.write("normal.py", "def normal():\n    return 1\n")
        self.write("tests/test_widget.py", "def test_widget():\n    assert True\n")
        inventory = self.analyzer.analyze(self.root)
        self.assertEqual(inventory["test_totals"], {"files": 1, "lines": 3})
        self.assertEqual(inventory["totals"]["files"], 3)
        self.assertIn("audit", inventory["packages"])
        self.assertIn("root", inventory["packages"])
        self.assertEqual(
            {unit["name"] for unit in inventory["packages"]["root"]["classes"]},
            {"render", "normal"},
        )


if __name__ == "__main__":
    unittest.main()
