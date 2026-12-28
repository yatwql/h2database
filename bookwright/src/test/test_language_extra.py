#!/usr/bin/env python3
"""Declaration coverage and per-declaration doc attribution for language extras."""

from __future__ import annotations

import importlib
import os
import sys
import tempfile
import unittest

TAGS = ("layer:ingest", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
sys.path.insert(0, os.path.join(TOOLS_DIR, "lib"))

languages = importlib.import_module("ingest.languages")


class KotlinTopLevelDeclarationsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "Values.kt")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(
                "package p\n\n"
                "/** Maximum rows kept in memory. */\n"
                "const val MAX_ROWS = 10\n\n"
                "/** Default name used when none is given. */\n"
                'val DEFAULT_NAME = "x"\n\n'
                "/** A named row. */\n"
                "typealias RowAlias = Row\n\n"
                "private val secret = 1\n\n"
                "val String.sizeHint: Int = 0\n\n"
                "class Row(\n"
                "    private val id: Int,\n"
                ") {\n"
                "    val member = id\n"
                "}\n"
            )

    def units(self):
        return {u.name: u for u in languages.get("kotlin").parse(self.path).units}

    def test_top_level_values_and_typealiases_are_units_with_their_docs(self):
        units = self.units()
        self.assertEqual(units["MAX_ROWS"].kind, "const")
        self.assertTrue(units["MAX_ROWS"].public)
        self.assertEqual(units["MAX_ROWS"].summary, "Maximum rows kept in memory.")
        self.assertEqual(units["DEFAULT_NAME"].kind, "val")
        self.assertTrue(units["DEFAULT_NAME"].public)
        self.assertEqual(units["DEFAULT_NAME"].summary, "Default name used when none is given.")
        self.assertEqual(units["RowAlias"].kind, "typealias")
        self.assertTrue(units["RowAlias"].public)
        self.assertEqual(units["RowAlias"].summary, "A named row.")
        self.assertEqual(units["MAX_ROWS"].api, [])

    def test_private_values_keep_visibility_and_class_members_stay_out(self):
        units = self.units()
        self.assertFalse(units["secret"].public)
        self.assertNotIn("id", units)
        self.assertNotIn("member", units)
        self.assertNotIn("String", units)


class CHeaderPrototypeUnitsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "api")
        os.makedirs(self.root)
        with open(os.path.join(self.root, "row.h"), "w", encoding="utf-8") as fh:
            fh.write(
                "/* Row API summary. */\n"
                "struct Row {\n"
                "    int id;\n"
                "};\n\n"
                "#include <stdint.h>\n\n"
                "/* Load one row from disk. */\n"
                "int row_load(struct Row *row, int id);\n\n"
                "/* Drop one row. */\n"
                "void row_drop(\n"
                "    struct Row *row);\n"
            )

    def units(self):
        package = languages.get("c").analyze(self.root)["packages"]["root"]
        return {u["name"]: u for u in package["classes"]}

    def test_header_prototypes_become_function_units_with_their_docs(self):
        units = self.units()
        self.assertEqual(units["row_load"]["kind"], "function")
        self.assertTrue(units["row_load"]["public"])
        self.assertEqual(units["row_load"]["summary"], "Load one row from disk.")
        self.assertEqual(units["row_load"]["api"], ["row_load"])
        self.assertEqual(units["row_load"]["api_lines"], {"row_load": 9})
        self.assertEqual(units["row_drop"]["kind"], "function")
        self.assertEqual(units["row_drop"]["summary"], "Drop one row.")
        self.assertEqual(units["row_drop"]["api_lines"], {"row_drop": 12})

    def test_header_types_keep_the_whole_api_with_correct_lines(self):
        units = self.units()
        self.assertEqual(units["Row"]["kind"], "struct")
        self.assertEqual(units["Row"]["summary"], "Row API summary.")
        self.assertEqual(units["Row"]["api"], ["row_drop", "row_load"])
        self.assertEqual(units["Row"]["api_lines"], {"row_drop": 12, "row_load": 9})


class PythonModuleConstantsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        with open(os.path.join(self.root, "constants.py"), "w", encoding="utf-8") as fh:
            fh.write(
                '"""Constants used by the example."""\n\n'
                "from os import path\n\n"
                "# Maximum rows kept in memory.\n"
                "MAX_ROWS = 10\n\n"
                "# Default name used when none is given.\n"
                'DEFAULT_NAME: str = "x"\n\n'
                "_HIDDEN = 1\n"
                "lowercase = 2\n"
                "ALPHA = BETA = 3\n"
            )

    def units(self):
        package = languages.get("python").analyze(self.root)["packages"]["root"]
        return {u["name"]: u for u in package["classes"]}

    def test_module_level_constants_become_units_with_comment_docs(self):
        units = self.units()
        self.assertEqual(units["MAX_ROWS"]["kind"], "constant")
        self.assertTrue(units["MAX_ROWS"]["public"])
        self.assertEqual(units["MAX_ROWS"]["summary"], "Maximum rows kept in memory.")
        self.assertEqual(units["MAX_ROWS"]["api"], [])
        self.assertEqual(units["DEFAULT_NAME"]["kind"], "constant")
        self.assertEqual(units["DEFAULT_NAME"]["summary"], "Default name used when none is given.")
        self.assertIn("ALPHA", units)
        self.assertIn("BETA", units)

    def test_private_and_lowercase_module_assignments_stay_out(self):
        units = self.units()
        self.assertNotIn("_HIDDEN", units)
        self.assertNotIn("lowercase", units)


if __name__ == "__main__":
    unittest.main()
