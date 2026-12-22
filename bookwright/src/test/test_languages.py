#!/usr/bin/env python3
"""Tests for the language analyzers and multi-language digest."""

import importlib
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:infra", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
sys.path.insert(0, os.path.join(TOOLS_DIR, "lib"))

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")

languages = importlib.import_module("ingest.languages")


class TestRegistry(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def test_known_languages(self):
        self.assertEqual(
            sorted(languages.ANALYZERS), ["c", "go", "java", "kotlin", "python", "rust"]
        )

    def test_unknown_language_is_reported(self):
        with self.assertRaises(SystemExit):
            languages.get("cobol")

    def test_detect_per_fixture(self):
        for name, expected in (
            ("mini-java", "java"),
            ("mini-python", "python"),
            ("mini-rust", "rust"),
            ("mini-kotlin", "kotlin"),
            ("mini-go", "go"),
            ("mini-c", "c"),
        ):
            self.assertEqual(languages.detect(os.path.join(FIXTURES, name)), expected)

    def test_a_tree_without_known_suffixes_is_reported(self):
        only = os.path.join(self.tmp.name, "sources")
        os.makedirs(only, exist_ok=True)
        with open(os.path.join(only, "notes.txt"), "w", encoding="utf-8") as fh:
            fh.write("hello")
        with self.assertRaises(SystemExit) as caught:
            languages.detect(only)
        self.assertIn("no known source files", str(caught.exception))


class TestAnalyzers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def analyze(self, language: str, fixture: str) -> dict:
        return languages.get(language).analyze(os.path.join(FIXTURES, fixture))

    def test_python_packages_and_units(self):
        inventory = self.analyze("python", "mini-python")
        self.assertIn("pkg", inventory["packages"])
        self.assertIn("pkg.core", inventory["packages"])
        names = [u["name"] for u in inventory["packages"]["pkg"]["classes"]]
        self.assertIn("Widget", names)

    def test_python_summary_from_docstring(self):
        inventory = self.analyze("python", "mini-python")
        widget = next(u for u in inventory["packages"]["pkg"]["classes"] if u["name"] == "Widget")
        self.assertIn("widget", widget["summary"].lower())

    def test_python_public_api(self):
        inventory = self.analyze("python", "mini-python")
        widget = next(u for u in inventory["packages"]["pkg"]["classes"] if u["name"] == "Widget")
        self.assertIn("describe", widget["api"])

    def test_rust_units_and_docs(self):
        inventory = self.analyze("rust", "mini-rust")
        package = inventory["packages"]["src"]
        names = [u["name"] for u in package["classes"]]
        self.assertIn("Widget", names)
        widget = next(u for u in package["classes"] if u["name"] == "Widget")
        self.assertIn("widget", widget["summary"].lower())

    def test_kotlin_package_unit_and_api(self):
        inventory = self.analyze("kotlin", "mini-kotlin")
        package = inventory["packages"]["com.example"]
        widget = next(u for u in package["classes"] if u["name"] == "Widget")
        self.assertTrue(widget["public"])
        self.assertIn("render", widget["api"])
        self.assertIn("widget", widget["summary"].lower())

    def test_kotlin_imports_become_dependencies(self):
        inventory = self.analyze("kotlin", "mini-kotlin")
        package = inventory["packages"]["com.example"]
        self.assertIn("kotlinx.coroutines", package["depends_on"])

    def test_a_kotlin_file_without_a_package_line_falls_back_to_its_directory(self):
        root = os.path.join(self.tmp.name, "src")
        path = os.path.join(root, "app", "util", "Util.kt")
        os.makedirs(os.path.dirname(path))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("class Util\n")
        analyzer = languages.get("kotlin")
        self.assertEqual(analyzer.package_of(root, path), "app.util")

    def test_a_kotlin_type_without_a_doc_comment_has_an_empty_summary(self):
        path = os.path.join(self.tmp.name, "Plain.kt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("package p\n\nclass Plain\n")
        module = languages.get("kotlin").parse(path)
        self.assertEqual(module.package, "p")
        self.assertEqual(module.units[0].summary, "")

    def test_a_go_file_without_a_package_line_falls_back_to_its_directory(self):
        root = os.path.join(self.tmp.name, "src")
        path = os.path.join(root, "app", "util", "util.go")
        os.makedirs(os.path.dirname(path))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("func F() {}\n")
        self.assertEqual(languages.get("go").package_of(root, path), "app/util")

    def test_a_go_build_directive_is_not_read_as_a_doc_comment(self):
        path = os.path.join(self.tmp.name, "tagged.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("//go:build linux\n\npackage p\n\ntype T struct{}\n")
        module = languages.get("go").parse(path)
        self.assertEqual(module.units[0].summary, "")

    def test_go_package_units_and_visibility(self):
        inventory = self.analyze("go", "mini-go")
        package = next(iter(inventory["packages"].values()))
        names = {u["name"]: u for u in package["classes"]}
        self.assertIn("Widget", names)
        self.assertTrue(names["Widget"]["public"])
        self.assertFalse(names["hidden"]["public"])

    def test_go_imports_become_dependencies(self):
        inventory = self.analyze("go", "mini-go")
        package = next(iter(inventory["packages"].values()))
        self.assertIn("fmt", package["depends_on"])

    def test_go_test_file_imports_stay_out_of_production_dependencies(self):
        root = os.path.join(self.tmp.name, "gotree")
        os.makedirs(root)
        with open(os.path.join(root, "app.go"), "w", encoding="utf-8") as fh:
            fh.write('package app\n\nimport "fmt"\n\nvar _ = fmt.Sprint\n')
        with open(os.path.join(root, "app_test.go"), "w", encoding="utf-8") as fh:
            fh.write('package app\n\nimport "testing"\n\nfunc TestApp(t *testing.T) {}\n')
        inventory = languages.get("go").analyze(root)
        app = inventory["packages"]["app"]
        self.assertIn("fmt", app["depends_on"])
        self.assertNotIn("testing", app["depends_on"])
        self.assertEqual(app["files"], 1)

    def test_go_internal_module_import_survives_the_dependency_cap(self):
        root = os.path.join(self.tmp.name, "modtree")
        os.makedirs(os.path.join(root, "cmd", "tool"))
        with open(os.path.join(root, "bolt.go"), "w", encoding="utf-8") as fh:
            fh.write('package bolt\n\nimport "fmt"\n\nvar _ = fmt.Sprint\n')
        imports = "\n".join(
            f'\t"{name}"'
            for name in ("bytes", "errors", "flag", "fmt", "io", "os", "strings", "time")
        )
        with open(os.path.join(root, "cmd", "tool", "main.go"), "w", encoding="utf-8") as fh:
            fh.write(
                "package main\n\nimport (\n"
                f'{imports}\n\t"github.com/acme/bolt"\n)\n\nvar _ = bytes.MinRead\n'
            )
        inventory = languages.get("go").analyze(root)
        deps = inventory["packages"]["cmd/tool"]["depends_on"]
        self.assertIn("github.com/acme/bolt", deps)

    def test_c_packages_come_from_directories(self):
        inventory = self.analyze("c", "mini-c")
        self.assertEqual(sorted(inventory["packages"]), ["include", "src", "tools"])
        self.assertEqual(inventory["totals"]["files"], 4)

    def test_c_quoted_includes_become_dependencies_and_system_headers_do_not(self):
        package = self.analyze("c", "mini-c")["packages"]["src"]
        self.assertEqual(package["depends_on"], {"include": 1})

    def test_c_header_declarations_are_public_and_carry_the_api(self):
        package = self.analyze("c", "mini-c")["packages"]["src"]
        units = {u["name"]: u for u in package["classes"]}
        self.assertTrue(units["Widget"]["public"])
        self.assertEqual(units["Widget"]["kind"], "struct")
        self.assertEqual(units["WidgetState"]["kind"], "enum")
        self.assertIn("widget_render", units["Widget"]["api"])

    def test_c_static_helpers_stay_out_of_the_api(self):
        package = self.analyze("c", "mini-c")["packages"]["src"]
        api = {name for unit in package["classes"] for name in unit["api"]}
        self.assertNotIn("widget_note", api)

    def test_c_file_without_a_comment_has_no_summary(self):
        package = self.analyze("c", "mini-c")["packages"]["tools"]
        self.assertEqual(package["summary"], "")
        self.assertEqual(package["depends_on"], {"src": 1})

    def test_java_packages(self):
        inventory = self.analyze("java", "mini-java")
        self.assertIn("org.example", inventory["packages"])
        package = inventory["packages"]["org.example"]
        self.assertGreaterEqual(package["files"], 1)
        self.assertIn("Widget", [u["name"] for u in package["classes"]])

    def test_analyzers_report_totals(self):
        for language, fixture in (
            ("java", "mini-java"),
            ("python", "mini-python"),
            ("rust", "mini-rust"),
        ):
            inventory = self.analyze(language, fixture)
            self.assertGreater(inventory["totals"]["files"], 0, language)
            self.assertGreater(inventory["totals"]["lines"], 0, language)

    def test_go_functions_and_receiver_methods_are_separate_units(self):
        package = next(iter(self.analyze("go", "mini-go")["packages"].values()))
        units = {u["name"]: u for u in package["classes"]}
        self.assertEqual(units["Fail"]["kind"], "function")
        self.assertTrue(units["Fail"]["public"])
        self.assertIn("Render", units["Widget"]["api"])
        self.assertNotIn("Fail", units["Widget"]["api"])

    def test_go_named_types_and_aliases_become_units(self):
        path = os.path.join(self.tmp.name, "named.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("package p\n\ntype pgid uint64\ntype Txid = uint64\ntype Handler func()\n")
        module = languages.get("go").parse(path)
        units = {u.name: u for u in module.units}
        self.assertEqual(units["Txid"].kind, "type")
        self.assertTrue(units["Txid"].public)
        self.assertFalse(units["pgid"].public)
        self.assertIn("Handler", units)

    def test_go_wrapped_signature_measures_its_whole_body(self):
        path = os.path.join(self.tmp.name, "wrapped.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "package p\n\n"
                "// Open returns a handle.\n"
                "func Open(\n"
                "\tname string,\n"
                "\tflags int,\n"
                ") (*DB, error) {\n"
                "\tdb := &DB{}\n"
                "\treturn db, nil\n"
                "}\n"
            )
        units = {u.name: u for u in languages.get("go").parse(path).units}
        self.assertEqual(units["Open"].lines, 7)

    def test_go_wrapped_signature_with_inline_braces_still_measures_the_body(self):
        path = os.path.join(self.tmp.name, "wrapped-struct.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "package p\n\nfunc Open(\n\topts struct{ depth int },\n) error {\n\treturn nil\n}\n"
            )
        units = {u.name: u for u in languages.get("go").parse(path).units}
        self.assertEqual(units["Open"].lines, 5)

    def test_go_grouped_entry_without_brace_stays_one_line(self):
        path = os.path.join(self.tmp.name, "grouped-var.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("package p\n\nvar (\n\tA = 1\n\tB = Foo{\n\t\tX: 1,\n\t}\n)\n")
        units = {u.name: u for u in languages.get("go").parse(path).units}
        self.assertEqual(units["A"].lines, 1)
        self.assertEqual(units["B"].lines, 3)

    def test_go_named_type_without_braces_does_not_swallow_the_next_declaration(self):
        path = os.path.join(self.tmp.name, "alias.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("package p\n\ntype pgid uint64\n\ntype DB struct {\n\tID int\n}\n")
        units = {u.name: u for u in languages.get("go").parse(path).units}
        self.assertEqual(units["pgid"].lines, 1)
        self.assertEqual(units["DB"].lines, 3)

    def test_go_declaration_docs_become_unit_summaries(self):
        path = os.path.join(self.tmp.name, "doc.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "/*\nPackage p stores rows.\n\nMore prose.\n*/\npackage p\n\n"
                "// DB is the handle.\ntype DB struct{}\n\n"
                "// Boost opens a database.\nfunc Boost() {}\n\ntype Plain struct{}\n"
            )
        module = languages.get("go").parse(path)
        units = {u.name: u for u in module.units}
        self.assertEqual(module.summary, "Package p stores rows.")
        self.assertEqual(units["DB"].summary, "DB is the handle.")
        self.assertEqual(units["Boost"].summary, "Boost opens a database.")
        self.assertEqual(units["Plain"].summary, "Package p stores rows.")

    def test_go_boilerplate_copied_comment_is_not_a_unit_summary(self):
        path = os.path.join(self.tmp.name, "copied.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                'package p\n\n// DO NOT EDIT. Copied from the "bolt" package.\ntype page struct{}\n'
            )
        module = languages.get("go").parse(path)
        self.assertNotIn("DO NOT EDIT", module.units[0].summary)

    def test_go_type_api_surface_keeps_only_exported_methods(self):
        path = os.path.join(self.tmp.name, "methods.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "package p\n\ntype DB struct{}\n\n"
                "func (db *DB) Open() {}\n"
                "func (db *DB) init() {}\n"
                "func (db *DB) close() {}\n"
            )
        units = {u.name: u for u in languages.get("go").parse(path).units}
        self.assertEqual(units["DB"].api, ["Open"])
        self.assertEqual(units["DB"].api_lines, {"Open": 5})
        self.assertEqual(units["DB"].as_dict()["public_methods"], 1)
        self.assertGreater(units["DB"].lines, 1)

    def test_go_rune_literals_do_not_hide_a_panic(self):
        path = os.path.join(self.tmp.name, "rune.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('package p\n\nfunc F() { r := \'"\'; panic("boom") }\n')
        module = languages.get("go").parse(path)
        self.assertEqual([f["reason"] for f in module.failures], ["boom"])

    def test_go_grouped_declarations_and_exported_const_var_units(self):
        path = os.path.join(self.tmp.name, "grouped.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "package p\n\nconst (\n\tMaxSize = 10\n\thiddenConst = 2\n)\n\n"
                "var (\n\t// ErrGone is returned when the key is absent.\n"
                '\tErrGone = errors.New("gone")\n)\n\n'
                "type (\n\tPage struct {\n\t\tID int\n\t}\n\tpgid uint64\n)\n\nconst Single = 1\n"
            )
        units = {u.name: u for u in languages.get("go").parse(path).units}
        self.assertEqual(units["MaxSize"].kind, "const")
        self.assertTrue(units["MaxSize"].public)
        self.assertNotIn("hiddenConst", units)
        self.assertEqual(units["ErrGone"].kind, "var")
        self.assertEqual(units["ErrGone"].summary, "ErrGone is returned when the key is absent.")
        self.assertEqual(units["Page"].kind, "type")
        self.assertNotIn("ID", units)
        self.assertEqual(units["pgid"].kind, "type")
        self.assertFalse(units["pgid"].public)
        self.assertEqual(units["Single"].kind, "const")

    def test_duplicate_unit_names_under_one_package_keep_the_first(self):
        root = os.path.join(self.tmp.name, "dupgo")
        os.makedirs(root)
        for suffix in ("_amd64.go", "_arm.go"):
            with open(os.path.join(root, f"plat{suffix}"), "w", encoding="utf-8") as fh:
                fh.write("package p\n\ntype Platform struct{}\n")
        package = next(iter(languages.get("go").analyze(root)["packages"].values()))
        names = [u["name"] for u in package["classes"]]
        self.assertEqual(names, ["Platform"])

    def test_rust_const_static_and_type_alias_are_items(self):
        path = os.path.join(self.tmp.name, "items.rs")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "pub const LIMIT: usize = 4;\nconst HIDDEN: usize = 1;\n"
                'pub static NAME: &str = "x";\npub type Alias = u64;\n'
                "pub const fn helper() {}\n"
            )
        units = {u.name: u for u in languages.get("rust").parse(path).units}
        self.assertIn("LIMIT", units)
        self.assertTrue(units["LIMIT"].public)
        self.assertFalse(units["HIDDEN"].public)
        self.assertTrue(units["NAME"].public)
        self.assertTrue(units["Alias"].public)
        self.assertNotIn("fn", units)

    def test_kotlin_lists_every_top_level_type_in_the_file(self):
        package = self.analyze("kotlin", "mini-kotlin")["packages"]["com.example"]
        names = {u["name"] for u in package["classes"]}
        self.assertIn("Widget", names)
        self.assertIn("Registry", names)

    def test_rust_lists_every_item_and_keeps_per_item_visibility(self):
        package = self.analyze("rust", "mini-rust")["packages"]["src"]
        names = {u["name"] for u in package["classes"]}
        self.assertTrue({"Widget", "Engine", "Status"} <= names)
        path = os.path.join(self.tmp.name, "mixed.rs")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("pub struct Open;\nstruct Hidden;\n")
        units = {u.name: u for u in languages.get("rust").parse(path).units}
        self.assertTrue(units["Open"].public)
        self.assertFalse(units["Hidden"].public)

    def test_c_ignores_commented_out_includes_and_types(self):
        root = os.path.join(self.tmp.name, "c-comments")
        os.makedirs(root)
        with open(os.path.join(root, "commented.c"), "w", encoding="utf-8") as fh:
            fh.write(
                '/* #include "ghost.h" */\n// struct Ghost { };\nint real(void) { return 0; }\n'
            )
        inventory = languages.get("c").analyze(root)
        package = next(iter(inventory["packages"].values()))
        self.assertEqual(package["depends_on"], {})
        self.assertEqual([unit["name"] for unit in package["classes"]], ["real"])
        self.assertTrue(package["classes"][0]["public"])


class JavaFailureAndInvariantTest(unittest.TestCase):
    """The two per-package facts a Java tree yields: what it raises, what must hold."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.srctree = os.path.join(self.tmp.name, "src")

    def analyze(self, source: str) -> dict:
        path = os.path.join(self.srctree, "org", "example", "Fail.java")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("package org.example;\n\npublic class Fail {\n" + source + "}\n")
        return languages.get("java").analyze(self.srctree)["packages"]["org.example"]

    def test_a_throw_statement_records_the_type_the_line_and_its_message(self):
        package = self.analyze(
            '    void f(int v) {\n        throw new IllegalStateException("zero");\n    }\n'
        )
        self.assertEqual(
            package["failures"],
            [
                {
                    "type": "IllegalStateException",
                    "mode": "throw",
                    "reason": "zero",
                    "rel": "org/example/Fail.java",
                    "line": 5,
                }
            ],
        )

    def test_an_error_code_names_the_failure_better_than_the_message_does(self):
        package = self.analyze(
            '    void f() {\n        throw DbException.get(ErrorCode.UNKNOWN_DATA_TYPE_1, "?");\n    }\n'
        )
        self.assertEqual(package["failures"][0]["type"], "DbException")
        self.assertEqual(package["failures"][0]["reason"], "UNKNOWN_DATA_TYPE_1")

    def test_a_factory_call_is_named_when_no_error_code_gives_it_away(self):
        package = self.analyze(
            '    void f() {\n        throw Store.getInvalidExpressionTypeException("a", arg);\n    }\n'
        )
        self.assertEqual(package["failures"][0]["type"], "Store")
        self.assertEqual(package["failures"][0]["reason"], "getInvalidExpressionTypeException")

    def test_a_declared_throws_clause_records_each_type_it_names(self):
        package = self.analyze(
            "    void f() throws java.io.IOException, InterruptedException {\n    }\n"
        )
        self.assertEqual(
            [(row["type"], row["mode"]) for row in package["failures"]],
            [("IOException", "throws"), ("InterruptedException", "throws")],
        )

    def test_a_rethrown_variable_records_no_type_the_scan_does_not_know(self):
        package = self.analyze(
            "    void f() {\n        try { } catch (Exception e) { throw e; }\n    }\n"
        )
        self.assertEqual(package["failures"], [])

    def test_an_assert_statement_is_an_invariant(self):
        package = self.analyze("    void f(int v) {\n        assert v > 0;\n    }\n")
        self.assertEqual(
            package["invariants"],
            [
                {
                    "kind": "assert",
                    "text": "v > 0",
                    "rel": "org/example/Fail.java",
                    "line": 5,
                }
            ],
        )

    def test_a_comment_stating_a_rule_is_an_invariant(self):
        package = self.analyze("    // never return null here\n    Object f() { return null; }\n")
        self.assertEqual(
            [(row["kind"], row["text"]) for row in package["invariants"]],
            [("comment", "never return null here")],
        )

    def test_a_comment_without_a_rule_word_is_not_an_invariant(self):
        package = self.analyze('    // returns the widget name\n    String f() { return "x"; }\n')
        self.assertEqual(package["invariants"], [])

    def test_a_commented_out_throw_is_not_a_failure_site(self):
        package = self.analyze(
            "    void f() {\n"
            '        // throw new IllegalStateException("gone");\n'
            '        /* throw new IllegalStateException("also gone"); */\n'
            "    }\n"
        )
        self.assertEqual(package["failures"], [])

    def test_a_throw_call_wrapped_over_lines_keeps_the_error_code(self):
        package = self.analyze(
            "    void f() {\n"
            "        throw DbException.get(\n"
            "                ErrorCode.FEATURE_NOT_SUPPORTED_1,\n"
            '                "Table depends on another table");\n'
            "    }\n"
        )
        self.assertEqual(len(package["failures"]), 1)
        row = package["failures"][0]
        self.assertEqual(
            (row["type"], row["reason"], row["line"]), ("DbException", "FEATURE_NOT_SUPPORTED_1", 5)
        )

    def test_an_assert_message_is_split_off_and_kept_only_when_it_explains(self):
        package = self.analyze(
            "    void f(int key, int id) {\n"
            '        assert key == id : "map with id " + id + " is missing";\n'
            "        assert key == id : key;\n"
            "    }\n"
        )
        self.assertEqual(
            [row["text"] for row in package["invariants"]],
            ['key == id — "map with id " + id + " is missing"', "key == id"],
        )

    def test_a_rule_wrapped_over_several_comment_lines_is_one_row(self):
        package = self.analyze(
            "    // the index must match the columns array\n"
            "    // it is a VIEW index when the column is null\n"
            "    void f() {\n"
            "    }\n"
        )
        self.assertEqual(
            package["invariants"],
            [
                {
                    "kind": "comment",
                    "text": "the index must match the columns array "
                    "it is a VIEW index when the column is null",
                    "rel": "org/example/Fail.java",
                    "line": 4,
                }
            ],
        )

    def test_a_cell_over_the_limit_is_cut_at_a_word_boundary_and_marked(self):
        words = " ".join(["alpha"] * 30)
        package = self.analyze(f"    // {words} must hold\n    void f() {{\n    }}\n")
        text = package["invariants"][0]["text"]
        self.assertTrue(text.endswith("…"), text)
        self.assertLessEqual(len(text), 120)
        self.assertIn(text[:-1].split(" ")[0], "alpha")

    def test_a_file_with_nothing_to_extract_records_nothing(self):
        package = self.analyze("    int f() {\n        return 1;\n    }\n")
        self.assertEqual(package["failures"], [])
        self.assertEqual(package["invariants"], [])

    def test_a_language_that_extracts_neither_records_empty_lists(self):
        inventory = languages.get("python").analyze(os.path.join(FIXTURES, "mini-python"))
        package = inventory["packages"]["pkg"]
        self.assertEqual(package["failures"], [])
        self.assertEqual(package["invariants"], [])


class JavaBoundaryTest(unittest.TestCase):
    """Nested/abstract declarations, builder receivers, and text-block masking."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "src")
        self.analyzer = languages.get("java")

    def write(self, body: str) -> str:
        path = os.path.join(self.root, "a", "A.java")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)
        return path

    def test_abstract_and_nested_methods_keep_their_own_boundaries(self):
        path = self.write(
            "package a;\n"
            "public abstract class A {\n"
            "    public abstract void run();\n"
            "    public void real() {\n"
            "        Helper.call();\n"
            "    }\n"
            "    public static class Nested {\n"
            "        public void hiddenFromOuter() { Other.go(); }\n"
            "    }\n"
            "}\n"
        )
        module = self.analyzer.parse(path)
        self.assertEqual(module.units[0].api, ["run", "real"])
        self.assertEqual([(r["entry"], r["call"]) for r in module.calls], [("real", "Helper.call")])

    def test_typed_builder_variables_and_parameters_keep_their_class(self):
        path = self.write(
            "package a;\n"
            "public class A {\n"
            "    private Builder field;\n"
            "    public void run(Builder param) {\n"
            "        Builder local = new Builder();\n"
            "        local.append();\n"
            "        field.flush();\n"
            "        param.close();\n"
            "    }\n"
            "}\n"
        )
        calls = {row["call"] for row in self.analyzer.parse(path).calls}
        self.assertEqual(calls, {"Builder.append", "Builder.flush", "Builder.close"})

    def test_a_comment_marker_inside_a_text_block_is_not_a_rule(self):
        path = self.write(
            "package a;\npublic class A {\n"
            "    public String hint() {\n"
            '        return """\n'
            "                // must never become a rule row\n"
            '                """;\n'
            "    }\n"
            "}\n"
        )
        self.assertEqual(self.analyzer.parse(path).invariants, [])

    def test_an_assert_line_inside_a_text_block_is_not_an_invariant(self):
        path = self.write(
            "package a;\npublic class A {\n"
            "    public String hint() {\n"
            '        return """\n'
            '                assert false : "inside text block";\n'
            "                assert x > 0;\n"
            '                """;\n'
            "    }\n"
            "    public void check(int v) {\n"
            '        assert v > 0 : "v must be positive";\n'
            "    }\n"
            "}\n"
        )
        rows = self.analyzer.parse(path).invariants
        self.assertEqual(
            [(row["kind"], row["text"], row["line"]) for row in rows],
            [("assert", 'v > 0 — "v must be positive"', 10)],
        )

    def test_annotated_qualified_and_this_field_receivers_keep_their_class(self):
        path = self.write(
            "package a;\n"
            "public class A {\n"
            "    @Inject private Builder field;\n"
            "    private com.acme.Factory factory;\n"
            "    public void run() {\n"
            "        this.field.append();\n"
            "        factory.make();\n"
            "    }\n"
            "}\n"
        )
        calls = {row["call"] for row in self.analyzer.parse(path).calls}
        self.assertEqual(calls, {"Builder.append", "Factory.make"})


class PythonSourceTreeTest(unittest.TestCase):
    """Real Python trees: artifact pruning, import resolution and call receivers."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "project")
        self.analyzer = languages.get("python")

    def write(self, rel: str, text: str) -> str:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_artifacts_are_not_read_as_project_source(self):
        self.write("src/pkg/app.py", "def run():\n    return 1\n")
        self.write(".venv/lib/python3.13/site-packages/third/__init__.py", "x = 1\n")
        self.write("build/lib/src/pkg/app.py", "def copied():\n    return 1\n")
        self.write("node_modules/mod/index.py", "x = 1\n")
        self.write("vendor/dep.py", "x = 1\n")
        self.write("pkg.egg-info/meta.py", "x = 1\n")
        self.write("src/pkg/__pycache__/app.py", "x = 1\n")
        self.write("generated/lib/src/pkg/app.py", "def generated():\n    return 1\n")
        self.write("out/copy/app.py", "def copied_out():\n    return 1\n")
        self.write("target/generated-sources/app.py", "def target_gen():\n    return 1\n")
        inventory = self.analyzer.analyze(self.root)
        self.assertEqual(inventory["totals"]["files"], 1)
        self.assertEqual(list(inventory["packages"]), ["src.pkg"])
        self.assertEqual(len(self.analyzer.discover(self.root)), 1)

    def test_language_detection_ignores_artifact_directories(self):
        self.write("src/app.py", "def run():\n    return 1\n")
        for index in range(3):
            self.write(f".venv/lib/site-packages/dep{index}.java", "class Dep {}\n")
        self.assertEqual(languages.detect(self.root), "python")

    def test_relative_and_absolute_imports_resolve_to_project_packages(self):
        self.write("src/pkg/__init__.py", "")
        self.write("src/pkg/util.py", "def helper():\n    return 1\n")
        self.write("src/pkg/sub/__init__.py", "")
        self.write(
            "src/pkg/sub/mod.py",
            "from ..util import helper\nfrom src.pkg import util\nimport external.lib\n",
        )
        inventory = self.analyzer.analyze(self.root)
        deps = inventory["packages"]["src.pkg.sub"]["depends_on"]
        self.assertEqual(deps.get("src.pkg"), 2)
        self.assertEqual(deps.get("external"), 1)

    def test_a_package_does_not_depend_on_itself(self):
        self.write("src/pkg/__init__.py", "from .util import helper\nfrom . import util\n")
        self.write("src/pkg/util.py", "def helper():\n    return 1\n")
        inventory = self.analyzer.analyze(self.root)
        self.assertEqual(inventory["packages"]["src.pkg"]["depends_on"], {})

    def test_constant_receivers_are_not_read_as_class_calls(self):
        path = self.write(
            "src/pkg/models.py",
            "class Engine:\n"
            "    def run(self):\n"
            "        return 1\n"
            "CONFIG_MAP = {}\n"
            "def go(engine):\n"
            "    Engine.run(engine)\n"
            "    CONFIG_MAP.get('x')\n",
        )
        calls = [row["call"] for row in self.analyzer.parse(path).calls]
        self.assertIn("Engine.run", calls)
        self.assertNotIn("CONFIG_MAP.get", calls)

    def test_conditional_and_nested_imports_resolve_with_a_layout_prefix(self):
        self.write("src/pkg/__init__.py", "")
        self.write("src/pkg/util.py", "def helper():\n    return 1\n")
        self.write("src/pkg/sub/__init__.py", "")
        self.write(
            "src/pkg/sub/mod.py",
            "try:\n"
            "    from pkg.util import helper\n"
            "except ImportError:\n"
            "    import fallback\n"
            "if True:\n"
            "    import pkg.util as util2\n"
            "def load():\n"
            "    from pkg import util\n",
        )
        inventory = self.analyzer.analyze(self.root)
        deps = inventory["packages"]["src.pkg.sub"]["depends_on"]
        self.assertEqual(deps.get("src.pkg"), 3)
        self.assertEqual(deps.get("fallback"), 1)
        self.assertNotIn("pkg", deps, "a layout prefix must resolve to the project package")

    def test_an_ambiguous_package_suffix_is_not_guessed(self):
        self.write("a/util/__init__.py", "")
        self.write("b/util/__init__.py", "")
        self.write("c/mod.py", "import util\n")
        deps = self.analyzer.analyze(self.root)["packages"]["c"]["depends_on"]
        self.assertEqual(deps, {"util": 1})


class AnalyzerBaseTest(unittest.TestCase):
    """The defaults a new language adapter inherits from the base class."""

    def setUp(self):
        self.base = importlib.import_module("ingest.languages._base")

    def test_the_default_package_is_the_directory_below_the_root(self):
        analyzer = self.base.Analyzer()
        self.assertEqual(analyzer.package_of("/src/tree", "/src/tree/a/b/Widget.java"), "a.b")

    def test_a_file_at_the_root_belongs_to_the_root_package(self):
        self.assertEqual(self.base.Analyzer().package_of("/src/tree", "/src/tree/setup.py"), "root")

    def test_the_base_analyzer_leaves_parsing_to_its_subclasses(self):
        with self.assertRaises(NotImplementedError):
            self.base.Analyzer().parse("/src/tree/x.py")

    def test_a_unit_path_becomes_a_coordinate_relative_to_the_analyzed_root(self):
        self.assertEqual(
            self.base.coordinate_path("/work/src/main", "/work/src/main/a/b/Widget.java"),
            "a/b/Widget.java",
        )

    def test_a_unit_path_outside_the_root_is_left_as_the_parser_gave_it(self):
        self.assertEqual(
            self.base.coordinate_path("/work/src", "/elsewhere/a/Widget.java"),
            "/elsewhere/a/Widget.java",
        )


class CSourceTreeTest(unittest.TestCase):
    """Trees the mini-c fixture lacks: header-only APIs, lost includes, repeat tags."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.srctree = os.path.join(self.tmp.name, "csrc")

    def write(self, rel: str, text: str) -> None:
        path = os.path.join(self.srctree, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def package(self, name: str) -> dict:
        return languages.get("c").analyze(self.srctree)["packages"][name]

    def test_a_header_with_only_prototypes_still_exposes_a_unit(self):
        self.write("api/ping.h", "/**/\nextern int ping(void);\n")
        package = self.package("api")
        self.assertEqual([unit["name"] for unit in package["classes"]], ["ping"])
        unit = package["classes"][0]
        self.assertEqual(unit["kind"], "header")
        self.assertTrue(unit["public"])
        self.assertIn("ping", unit["api"])
        self.assertEqual(package["summary"], "")

    def test_an_include_that_is_not_in_the_tree_is_dropped(self):
        self.write("lib/impl.c", '#include "missing.h"\n\nstatic void helper(void) {}\n')
        self.assertEqual(self.package("lib")["depends_on"], {})

    def test_the_same_tag_defined_twice_is_listed_once(self):
        self.write(
            "dup/dup.h",
            "#ifdef HOST\nstruct Thing { int id; };\n#endif\n"
            "#ifdef GUEST\nstruct Thing { int id; };\n#endif\n",
        )
        names = [unit["name"] for unit in self.package("dup")["classes"]]
        self.assertEqual(names, ["Thing"])

    def test_unit_lines_measure_the_declaration_not_the_whole_file(self):
        self.write(
            "span/api.h",
            "/* Api. */\n#include <stdio.h>\n\n"
            "struct Thing {\n    int id;\n};\n\n"
            "typedef unsigned int size_tcd;\n\n"
            "int ping(struct Thing *thing);\n",
        )
        units = {unit["name"]: unit for unit in self.package("span")["classes"]}
        self.assertEqual(units["Thing"]["lines"], 3)
        self.assertEqual(units["size_tcd"]["lines"], 1)
        self.assertEqual(units["ping"]["lines"], 1)

    def test_exported_function_definitions_are_units_and_static_helpers_are_private(self):
        self.write(
            "impl/impl.c",
            "int helper(int value) {\n    return value + 1;\n}\n\n"
            "static int secret(int value) {\n    return helper(value);\n}\n",
        )
        units = {unit["name"]: unit for unit in self.package("impl")["classes"]}
        self.assertTrue(units["helper"]["public"])
        self.assertEqual(units["helper"]["kind"], "function")
        self.assertEqual(units["helper"]["lines"], 3)
        self.assertEqual(units["helper"]["api"], ["helper"])
        self.assertEqual(units["helper"]["api_lines"], {"helper": 1})
        self.assertFalse(units["secret"]["public"])
        self.assertEqual(units["secret"]["api"], [])
        self.assertEqual(units["secret"]["api_lines"], {})

    def test_a_definition_declared_in_the_header_keeps_the_prototype_unit(self):
        self.write(
            "mod/mod.h",
            "/* Mod. */\nstruct Thing { int id; };\n\n"
            "/* Public entry. */\nint run(struct Thing *thing);\n",
        )
        self.write(
            "mod/mod.c",
            '#include "mod.h"\n\nint run(struct Thing *thing) { return thing->id; }\n'
            "static int skip(void) { return 0; }\n",
        )
        units = {unit["name"]: unit for unit in self.package("mod")["classes"]}
        self.assertEqual(
            sorted(units), ["Thing", "run", "skip"], "header declaration must own the unit"
        )
        self.assertEqual(units["run"]["file"], "mod.h")
        self.assertEqual(units["run"]["summary"], "Public entry.")
        self.assertEqual(units["run"]["api_lines"], {"run": 5})
        self.assertFalse(units["skip"]["public"])
        self.assertEqual(units["skip"]["file"], "mod.c")

    def test_a_file_summary_comes_only_from_a_leading_comment(self):
        self.write(
            "nolead/a.c", "int value = 1; /* Value is read. */\nint get(void) { return value; }\n"
        )
        self.write("lead/b.h", "/* Lead module. */\nint get(void);\n")
        self.assertEqual(self.package("nolead")["summary"], "")
        self.assertEqual(self.package("lead")["summary"], "Lead module.")

    def test_calls_split_over_lines_are_edges_and_macro_names_are_not(self):
        self.write(
            "flow/flow.c",
            "static int leaf(int x) { return x; }\n"
            "int middle(int x) {\n"
            "    return leaf\n"
            "        (x);\n"
            "}\n"
            "#define CALL(x) helper(x)\n"
            "int top(int x) {\n"
            "#ifdef OPT\n"
            "    return CALL(middle(x));\n"
            "#else\n"
            "    return 0;\n"
            "#endif\n"
            "}\n",
        )
        module = languages.get("c").parse(os.path.join(self.srctree, "flow", "flow.c"))
        calls = [(row["entry"], row["call"], row["line"]) for row in module.calls]
        self.assertEqual(calls, [("middle", "leaf", 3), ("top", "middle", 9)])

    def test_a_private_type_stays_out_of_the_public_surface_and_an_empty_file_is_a_package(self):
        self.write(
            "lib/impl.c",
            "struct Secret { int id; };\nint api(void) { struct Secret s = {0}; return s.id; }\n",
        )
        self.write("empty/empty.c", "")
        inventory = languages.get("c").analyze(self.srctree)
        lib = inventory["packages"]["lib"]
        secret = next(unit for unit in lib["classes"] if unit["name"] == "Secret")
        self.assertFalse(secret["public"])
        self.assertNotIn("Secret", lib["public_classes"])
        self.assertEqual(inventory["packages"]["empty"]["classes"], [])
        self.assertEqual(inventory["totals"]["files"], 2)

    def test_header_surface_skips_test_and_nonproduction_headers(self):
        self.write(
            "src/widget.h",
            "/* Widget: the production header declares the public surface. */\n"
            "struct Widget {\n    int id;\n};\n\n"
            "int widget_render(struct Widget *widget);\n",
        )
        self.write(
            "src/widget.c",
            '#include "widget.h"\n'
            "struct Secret {\n    int id;\n};\n"
            "int widget_render(struct Widget *widget) { return widget->id; }\n"
            "int widget_extra(void) { return 1; }\n",
        )
        self.write(
            "src/widget_test.h",
            "/* Test-only header: must not join the production surface. */\n"
            "struct Secret {\n    int id;\n};\n"
            "int widget_extra(void);\n",
        )
        self.write("docs/guide.h", "/* Non-production docs header. */\nint guide_api(void);\n")
        analyzer = languages.get("c")
        surface = analyzer.header_surface(self.srctree)
        self.assertEqual(set(surface), {"src"})
        inventory = analyzer.analyze(self.srctree)
        self.assertEqual(set(inventory["packages"]), {"src"})
        package = inventory["packages"]["src"]
        classes = {unit["name"]: unit for unit in package["classes"]}
        self.assertFalse(classes["Secret"]["public"])
        self.assertNotIn("Secret", package["public_classes"])
        self.assertIn("widget_extra", classes)
        self.assertTrue(classes["widget_extra"]["public"])
        self.assertNotIn("guide_api", classes)


class TestDigestLanguages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def configure(self, languages: list[str], fixture: str) -> None:
        base_path = os.path.join(self.root, "data", "config", "base.json")
        with open(base_path, encoding="utf-8") as fh:
            base = json.load(fh)
        base["sources"]["src_main"] = os.path.join(FIXTURES, fixture)
        base["sources"]["languages"] = languages
        with open(base_path, "w", encoding="utf-8") as fh:
            json.dump(base, fh, ensure_ascii=False, indent=2)

    def run_digest(self) -> dict:
        code, out = _fixture.run_inproc(self.root, "digest.py")
        self.assertEqual(code, 0, out[-400:])
        with open(
            os.path.join(self.root, "data", "state", "source-inventory.json"), encoding="utf-8"
        ) as fh:
            return json.load(fh)

    def test_python_digest(self):
        self.configure(["python"], "mini-python")
        inventory = self.run_digest()
        self.assertEqual(inventory["languages"], ["python"])
        self.assertIn("pkg", inventory["packages"])
        self.assertEqual(inventory["packages"]["pkg"]["language"], "python")

    def test_rust_digest(self):
        self.configure(["rust"], "mini-rust")
        inventory = self.run_digest()
        self.assertEqual(inventory["languages"], ["rust"])
        self.assertIn("src", inventory["packages"])

    def test_multi_language_digest_prefixes(self):
        self.configure(["java", "python"], "mini-java")
        inventory = self.run_digest()
        # java-only tree: python contributes nothing but the language is listed
        self.assertEqual(inventory["languages"], ["java", "python"])
        self.assertIn("java:org.example", inventory["packages"])


class JavaAnalyzerBranchesTest(unittest.TestCase):
    """A javadoc summary and a package import are the two paths a fixture skips."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.analyzer = languages.get("java")
        self.java = importlib.import_module("ingest.languages.java")

    def write(self, name: str, body: str) -> str:
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_the_javadoc_becomes_the_unit_summary(self):
        path = self.write(
            "Widget.java", "/**\n * A widget that holds state.\n */\npublic class Widget { }\n"
        )
        module = self.analyzer.parse(path)
        self.assertEqual(module.units[0].summary, "A widget that holds state.")
        self.assertEqual(module.summary, "A widget that holds state.")

    def test_a_member_doc_does_not_speak_for_a_type_without_one(self):
        # a field or constant often carries the first Javadoc in the file; taking that
        # one would attribute a member's comment to the type
        path = self.write(
            "Widget.java",
            "public class Widget {\n"
            "    /** A keyword. */\n"
            '    static final String KEYWORD = "x";\n'
            "}\n",
        )
        module = self.analyzer.parse(path)
        self.assertEqual(module.units[0].summary, "")

    def test_a_nested_type_doc_does_not_speak_for_a_package_private_type(self):
        # the top-level type is package-private and undocumented; its first *public*
        # declaration is the nested enum, whose doc must not become the file's summary
        path = self.write(
            "Widget.java",
            "final class Widget {\n    /** The tokens. */\n    public enum Token { A, B }\n}\n",
        )
        self.assertEqual(self.analyzer.parse(path).summary, "")

    def test_a_package_info_doc_speaks_for_its_package(self):
        path = self.write(
            "package-info.java",
            "/**\n * Contains example types.\n */\npackage org.example;\n",
        )
        self.assertEqual(self.analyzer.parse(path).summary, "Contains example types.")

    def test_an_import_becomes_its_package_dependency(self):
        """The prefix comes from `[sources]`, so the case names it instead of a real one."""
        path = self.write(
            "Store.java",
            "package a.b;\nimport com.acme.engine.Database;\npublic class Store { void open() {} }\n",
        )
        with mock.patch.dict(self.java._config.SOURCES, {"package_prefix": "com.acme"}):
            module = self.analyzer.parse(path)
        self.assertEqual(module.depends_on.get("com.acme"), 1)

    def test_an_import_outside_the_configured_prefix_is_not_a_dependency(self):
        path = self.write(
            "Store.java",
            "package a.b;\nimport java.util.List;\nimport com.acme.engine.Database;\n"
            "public class Store { void open() {} }\n",
        )
        with mock.patch.dict(self.java._config.SOURCES, {"package_prefix": "com.acme"}):
            module = self.analyzer.parse(path)
        self.assertEqual(set(module.depends_on), {"com.acme"})

    def test_an_external_type_that_shares_a_project_name_labels_by_its_receiver(self):
        """`import java.util.Set` + `names.remove()` must not become `Set.remove`.

        `Set` is also a project class; naming the external call by its simple type made
        source_refs judge it against the project's `Set.java` and report valid source
        output as symbol drift.
        """
        root = os.path.join(self.tmp.name, "proj")
        files = {
            "org/example/Set.java": (
                "package org.example;\n"
                "public class Set {\n"
                "    public void add(String value) {}\n"
                "}\n"
            ),
            "org/example/App.java": (
                "package org.example;\n"
                "import java.util.Set;\n"
                "public class App {\n"
                "    private Set<String> names;\n"
                "    public void use(Set<String> other) {\n"
                '        names.remove("x");\n'
                '        other.add("y");\n'
                "    }\n"
                "}\n"
            ),
            "org/example/Use.java": (
                "package org.example;\n"
                "public class Use {\n"
                "    public void run(Set set) {\n"
                '        set.add("x");\n'
                "    }\n"
                "}\n"
            ),
        }
        for rel, body in files.items():
            target = os.path.join(root, rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as handle:
                handle.write(body)
        with mock.patch.dict(self.java._config.SOURCES, {"package_prefix": "org.example"}):
            inventory = self.analyzer.analyze(root)
        paths = inventory["packages"]["org.example"]["paths"]
        symbols: dict[str, set[str]] = {}
        for row in paths:
            bucket = symbols.setdefault(str(row.get("entry") or ""), set())
            bucket.add(str(row.get("sink") or ""))
            bucket.update(str(step.get("call") or "") for step in row.get("steps") or [])
        self.assertIn("names.remove", symbols.get("use", set()))
        self.assertIn("other.add", symbols.get("use", set()))
        self.assertNotIn("Set.remove", symbols.get("use", set()))
        self.assertIn("Set.add", symbols.get("run", set()))

    def test_without_a_prefix_every_import_counts(self):
        """No prefix configured: the pattern scopes nothing, which is the only honest
        answer for a single-tree scan (asserted on the pattern, not through an analyzer
        instance that may hold its own module copy)."""
        with mock.patch.dict(self.java._config.SOURCES, {"package_prefix": ""}):
            self.assertEqual(self.java.import_re().findall("import java.util.List;"), ["java.util"])

    def test_test_sources_do_not_merge_into_the_production_package(self):
        root = os.path.join(self.tmp.name, "proj")
        files = {
            "src/main/java/org/example/Widget.java": "package org.example;\npublic class Widget {}\n",
            "src/test/java/org/example/WidgetTest.java": "package org.example;\npublic class WidgetTest {}\n",
        }
        for rel, body in files.items():
            target = os.path.join(root, rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8") as handle:
                handle.write(body)
        inventory = self.analyzer.analyze(root)
        packages = inventory["packages"]
        self.assertIn("org.example", packages)
        self.assertNotIn("org.example.__test__", packages)
        self.assertEqual(packages["org.example"]["files"], 1)
        self.assertNotIn(
            "WidgetTest", [unit["name"] for unit in packages["org.example"]["classes"]]
        )

    def test_testing_paths_and_java_test_suffixes_are_auxiliary(self):
        sourceclass = importlib.import_module("lib._sourceclass")
        self.assertTrue(
            sourceclass.is_nonproduction_package(
                "org.apache.example.server.testing", "oap-server/server-testing/src/main/java"
            )
        )
        self.assertTrue(sourceclass.is_test_filename("WidgetTest.java"))
        self.assertTrue(sourceclass.is_test_filename("WidgetIT.java"))
        self.assertFalse(sourceclass.is_test_filename("Latest.java"))


class RustAnalyzerBranchesTest(unittest.TestCase):
    """Rust items, spans, test masking and module-path dependencies."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, rel: str, body: str) -> str:
        path = os.path.join(self.tmp.name, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_an_item_without_a_doc_comment_has_an_empty_summary(self):
        path = self.write("plain.rs", "pub struct Widget;\n")
        module = languages.get("rust").parse(path)
        self.assertEqual([unit.name for unit in module.units], ["Widget"])
        self.assertEqual(module.units[0].summary, "")

    def test_pub_functions_are_function_units_with_own_spans_and_api(self):
        path = self.write(
            "items.rs",
            "/// Alpha type.\npub struct Alpha {\n    x: i32,\n}\n\n"
            "impl Alpha {\n    /// Runs alpha.\n    pub fn run(&self) {}\n"
            "    fn hidden(&self) {}\n}\n\n"
            "/// Free helper.\npub fn helper() -> Alpha {\n    Alpha { x: 1 }\n}\n",
        )
        units = {unit.name: unit for unit in languages.get("rust").parse(path).units}
        self.assertEqual(set(units), {"Alpha", "helper"})
        self.assertEqual(units["Alpha"].kind, "struct")
        self.assertEqual(units["Alpha"].lines, 3)
        self.assertEqual(units["Alpha"].api, ["run"])
        self.assertEqual(units["Alpha"].api_lines, {"run": 8})
        self.assertEqual(units["helper"].kind, "function")
        self.assertEqual(units["helper"].lines, 3)
        self.assertEqual(units["helper"].api, ["helper"])
        self.assertEqual(units["helper"].api_lines, {"helper": 13})
        self.assertEqual(units["helper"].summary, "Free helper.")
        self.assertNotIn("hidden", units)

    def test_only_depth_zero_items_become_units_and_kinds_are_classified(self):
        path = self.write(
            "kinds.rs",
            "pub struct S;\n"
            "impl S {\n    type Item = u8;\n    fn f() {\n        static LOCAL: u8 = 1;\n    }\n}\n"
            "pub enum E { A }\n"
            "pub trait T {\n    fn go(&self);\n}\n"
            "pub union U { a: u8 }\n"
            "pub type Alias = u8;\n"
            "pub const LIMIT: usize = 4;\n"
            'pub static NAME: &str = "x";\n'
            "fn private() {}\n",
        )
        units = {unit.name: unit for unit in languages.get("rust").parse(path).units}
        self.assertEqual(set(units), {"S", "E", "T", "U", "Alias", "LIMIT", "NAME", "private"})
        self.assertEqual(units["S"].kind, "struct")
        self.assertEqual(units["E"].kind, "enum")
        self.assertEqual(units["T"].kind, "trait")
        self.assertEqual(units["T"].api, ["go"])
        self.assertEqual(units["U"].kind, "union")
        self.assertEqual(units["Alias"].kind, "type")
        self.assertEqual(units["LIMIT"].kind, "const")
        self.assertEqual(units["NAME"].kind, "static")
        self.assertEqual(units["private"].kind, "function")
        self.assertFalse(units["private"].public)
        self.assertEqual(units["private"].api, [])

    def test_cfg_test_module_is_masked_from_units_facts_and_dependencies(self):
        path = self.write(
            "masked.rs",
            "pub fn real() {\n    assert!(true);\n}\n\n"
            "#[cfg(test)]\nmod tests {\n    use crate::missing::Thing;\n"
            "    struct TestRunner;\n"
            '    impl TestRunner {\n        fn new() { panic!("test"); }\n    }\n'
            "    fn test_one() { assert_eq!(1, 1); TestRunner::new(); }\n}\n",
        )
        module = languages.get("rust").parse(path)
        self.assertEqual([unit.name for unit in module.units], ["real"])
        self.assertEqual(module.failures, [])
        self.assertEqual([(row["kind"], row["line"]) for row in module.invariants], [("assert", 2)])
        self.assertEqual(module.calls, [])
        self.assertEqual(module.depends_on, {})

    def test_use_paths_resolve_to_project_packages_and_ignore_macros_types(self):
        self.write("Cargo.toml", '[package]\nname = "demo"\n')
        self.write("src/lib.rs", "pub struct Widget;\n/// Root error.\npub type Result<T> = T;\n")
        self.write(
            "src/error.rs",
            "/// Error.\npub enum Error { A }\n#[macro_export]\nmacro_rules! errinput {\n    () => {};\n}\n",
        )
        self.write("src/sql/mod.rs", "//! SQL module.\npub mod types;\n")
        self.write("src/sql/types/mod.rs", "//! SQL types.\npub struct Row;\n")
        self.write(
            "src/encoding/mod.rs",
            "//! Encoding module.\npub mod bincode;\npub trait Value {}\n",
        )
        path = self.write(
            "src/encoding/bincode.rs",
            "use crate::errinput;\n"
            "use crate::Widget;\n"
            "use crate::error::Result;\n"
            "use crate::encoding::{self, Value};\n"
            "use crate::sql::types::Row;\n"
            "use demo::sql::types::Row as DemoRow;\n"
            "use serde::Serialize;\n"
            "pub fn encode() {}\n",
        )
        module = languages.get("rust").adapt(
            self.tmp.name,
            path,
            languages.get("rust").parse(path),
            languages.get("rust").tree_context(self.tmp.name),
        )
        self.assertEqual(module.depends_on, {"src": 1, "src::sql::types": 2})

    def test_path_qualified_and_turbofish_calls_become_resolvable_labels(self):
        path = self.write(
            "calls.rs",
            "pub struct W;\n"
            "pub fn go() {\n"
            "    crate::core::Engine::<u8>::boot();\n"
            "    crate::core::run();\n"
            "    self::helper();\n"
            "    Self::skip();\n"
            "}\n",
        )
        calls = [row["call"] for row in languages.get("rust").parse(path).calls]
        self.assertEqual(calls, ["Engine.boot", "run", "helper"])

    def test_trailing_turbofish_and_nested_generic_arguments_keep_call_labels(self):
        path = self.write(
            "generic_calls.rs",
            "pub struct Engine;\n"
            "pub fn go() {\n"
            "    Engine::method::<u8>();\n"
            "    crate::core::run::<u8>();\n"
            "    Type::<[u8; 4]>::new();\n"
            "    Type::<fn() -> u8>::method();\n"
            "}\n",
        )
        calls = [row["call"] for row in languages.get("rust").parse(path).calls]
        self.assertEqual(calls, ["Engine.method", "run", "Type.new", "Type.method"])

    def test_re_export_only_and_empty_packages_keep_their_module_boundary(self):
        self.write("Cargo.toml", '[package]\nname = "demo"\n')
        self.write(
            "src/lib.rs",
            "use crate::api::Engine;\nuse crate::empty;\npub struct W;\npub fn run() {}\n",
        )
        self.write("src/api/mod.rs", "//! Re-export boundary.\npub use crate::core::Engine;\n")
        self.write("src/core.rs", "pub struct Engine;\n")
        self.write("src/empty/mod.rs", "")
        inventory = languages.get("rust").analyze(self.tmp.name)
        packages = inventory["packages"]
        self.assertEqual(packages["src"]["depends_on"], {"src::api": 1, "src::empty": 1})
        self.assertEqual(packages["src::api"]["classes"], [])
        self.assertEqual(packages["src::api"]["depends_on"], {"src": 1})
        self.assertEqual(packages["src::empty"]["classes"], [])
        self.assertEqual(packages["src::empty"]["summary"], "")

    def test_package_summary_prefers_mod_and_lib_docs_over_first_file(self):
        self.write("Cargo.toml", '[package]\nname = "demo"\n')
        self.write("src/lib.rs", '#![doc = "Crate doc."]\n')
        self.write("src/a.rs", "//! Wrong file.\npub struct A;\n")
        self.write("src/pkg/mod.rs", "//! Module doc.\npub mod inner;\n")
        self.write("src/pkg/inner.rs", "//! Inner doc.\npub struct Inner;\n")
        self.write("src/other/a.rs", "//! First file.\npub struct A;\n")
        self.write("src/other/b.rs", "pub struct B;\n")
        inventory = languages.get("rust").analyze(self.tmp.name)
        self.assertEqual(inventory["packages"]["src"]["summary"], "Crate doc.")
        self.assertEqual(inventory["packages"]["src::pkg"]["summary"], "Module doc.")
        self.assertEqual(inventory["packages"]["src::other"]["summary"], "")


class CallPathTest(unittest.TestCase):
    """`paths`: entry -> sink chains the tree can prove, with the break marked."""

    def setUp(self):
        import tempfile

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def write(self, rel: str, body: str) -> None:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)

    def analyze(self):
        return languages.get("java").analyze(self.root)

    def test_a_chain_follows_the_call_into_the_next_method(self):
        self.write(
            "a/A.java",
            "package a;\npublic class A {\n    public void run() {\n        B.step();\n    }\n}\n",
        )
        self.write(
            "a/B.java",
            "package a;\npublic class B {\n"
            "    public static void step() {\n        C.work();\n    }\n}\n",
        )
        self.write(
            "a/C.java",
            "package a;\npublic class C {\n"
            "    public static void work() {\n        int x = 1;\n    }\n}\n",
        )
        rows = self.analyze()["packages"]["a"]["paths"]
        chain = next(r for r in rows if r["entry"] == "run")
        self.assertEqual(chain["sink"], "C.work")
        self.assertEqual(chain["hops"], 2)
        self.assertEqual(chain["broken_at"], "")

    def test_a_call_outside_the_tree_marks_where_the_walk_stopped(self):
        self.write(
            "a/A.java",
            "package a;\npublic class A {\n"
            "    public void run() {\n        Elsewhere.go();\n    }\n}\n",
        )
        rows = self.analyze()["packages"]["a"]["paths"]
        self.assertEqual(rows[0]["broken_at"], "Elsewhere.go")
        self.assertEqual(rows[0]["hops"], 0)

    def test_a_walk_of_zero_hops_reports_no_chain(self):
        self.write(
            "a/A.java",
            "package a;\npublic class A {\n    public void run() {\n        B.step();\n    }\n}\n",
        )
        module = languages.get("java").parse(os.path.join(self.root, "a", "A.java"))
        base = importlib.import_module("ingest.languages._base")
        self.assertEqual(base.resolve_paths({"a": module}, "a", hops=0), [])


class JavaScannerEdgeTest(unittest.TestCase):
    """The small scanners behind the assert and Javadoc cells: their stopping points."""

    def setUp(self):
        self.java = importlib.import_module("ingest.languages.java")

    def test_a_backslash_escapes_the_quote_it_precedes(self):
        self.assertEqual(self.java._skip_quoted('"a\\"b" x', 0), 6)

    def test_a_literal_ends_at_the_line_break(self):
        self.assertEqual(self.java._skip_quoted("'a\nb'", 0), 3)

    def test_an_unterminated_literal_ends_at_the_end_of_the_text(self):
        self.assertEqual(self.java._skip_quoted('"abc', 0), 4)

    def test_a_method_declaration_without_a_body_is_not_a_body(self):
        self.assertEqual(self.java._bodies("public void f()"), [])

    def test_a_nested_body_ends_at_its_own_closing_brace(self):
        bodies = self.java._bodies("public void f() {\n    if (a) { g(); }\n}\n")
        self.assertEqual(len(bodies), 1)

    def test_an_unclosed_body_runs_to_the_end(self):
        bodies = self.java._bodies("public void f() {\n    g();\n")
        self.assertEqual(len(bodies), 1)

    def test_a_statement_still_open_at_the_end_is_reported(self):
        self.assertEqual(self.java._logical_lines("f(\n  a"), [(1, "f( a")])

    def test_a_comment_after_code_does_not_join_the_block_above_it(self):
        text = "// first rule\nx(); // trailing\n// second rule\n"
        blocks = self.java._comment_blocks(text, self.java._comment_spans(text))
        self.assertEqual([block[1] for block in blocks], ["first rule", "second rule"])

    def test_a_tag_without_a_named_member_keeps_its_body(self):
        self.assertEqual(
            self.java._tag_line("@deprecated use g() instead"), "@deprecated: use g() instead"
        )
        self.assertEqual(self.java._tag_line("@deprecated"), "@deprecated")

    def test_a_named_tag_keeps_the_member_it_documents(self):
        self.assertEqual(
            self.java._tag_line("@param data the row in UTF-8"), "@param data: the row in UTF-8"
        )

    def test_a_colon_inside_a_literal_or_a_call_is_part_of_the_condition(self):
        self.assertEqual(
            self.java._assert_parts('"a:b".equals(x) : "msg"'), ('"a:b".equals(x)', '"msg"')
        )
        self.assertEqual(
            self.java._assert_parts('f(a ? b : c, d) : "msg"'), ("f(a ? b : c, d)", '"msg"')
        )

    def test_a_ternary_colon_is_not_the_message_colon(self):
        self.assertEqual(
            self.java._assert_parts('v > 0 ? a : b : "msg"'), ("v > 0 ? a : b", '"msg"')
        )

    def test_interface_methods_without_public_are_still_api_entries(self):
        text = (
            "package a;\npublic interface Policy {\n"
            "    boolean accept(Object widget);\n"
            '    default String label() { return "p"; }\n'
            '    private String hidden() { return "h"; }\n'
            "}\n"
        )
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = os.path.join(self.tmp.name, "Policy.java")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        unit = languages.get("java").parse(path).units[0]
        self.assertEqual(unit.api, ["accept", "label"])
        self.assertEqual(set(unit.api_lines), {"accept", "label"})
        self.assertNotIn("hidden", unit.api)


if __name__ == "__main__":
    unittest.main()
