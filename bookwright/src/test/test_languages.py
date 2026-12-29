#!/usr/bin/env python3
"""Tests for the language analyzers and multi-language digest."""

import importlib
import json
import os
import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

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
        config = os.path.join(TOOLS_DIR, "..", "..", "data", "config", "base.json")
        with open(config, encoding="utf-8") as handle:
            declared = json.load(handle)["sources"]["suffixes"]
        self.assertEqual(sorted(languages.ANALYZERS), sorted(declared))

    def test_unknown_language_is_reported(self):
        with self.assertRaises(SystemExit):
            languages.get("cobol")

    def test_detect_per_fixture(self):
        for language in sorted(languages.ANALYZERS):
            with self.subTest(language=language):
                fixture = os.path.join(FIXTURES, f"mini-{language}")
                self.assertEqual(languages.detect(fixture), language)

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
        for language in sorted(languages.ANALYZERS):
            with self.subTest(language=language):
                inventory = self.analyze(language, f"mini-{language}")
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

    def test_go_assertion_helper_call_is_recorded_as_a_failure_site(self):
        path = os.path.join(self.tmp.name, "assertion.go")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(
                "package p\n\nfunc _assert(ok bool, msg string) {}\n\n"
                'func F(managed bool) {\n\t_assert(!managed, "managed tx commit not allowed")\n}\n'
            )
        module = languages.get("go").parse(path)
        rows = [row for row in module.failures if row["line"] == 6]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["type"], "assert")
        self.assertEqual(rows[0]["mode"], "assert")
        self.assertEqual(rows[0]["reason"], "managed tx commit not allowed")
        self.assertFalse(any(row["line"] == 3 for row in module.failures))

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

    def test_a_multiline_javadoc_anchors_at_its_first_rule_word_line(self):
        package = self.analyze(
            "    /**\n"
            "     * Describes the value.\n"
            "     * Callers must never pass null.\n"
            "     */\n"
            "    void f() {\n"
            "    }\n"
        )
        self.assertEqual(
            package["invariants"],
            [
                {
                    "kind": "comment",
                    "text": "Describes the value. Callers must never pass null.",
                    "rel": "org/example/Fail.java",
                    "line": 6,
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

    def test_a_long_throw_message_is_clipped_at_a_word_boundary_with_ellipsis(self):
        words = " ".join(["alpha"] * 12)
        package = self.analyze(
            f'    void f() {{\n        throw new IllegalStateException("{words}");\n    }}\n'
        )
        reason = package["failures"][0]["reason"]
        self.assertTrue(reason.endswith("…"), reason)
        self.assertLessEqual(len(reason), 48)

    def test_a_throw_without_a_reason_keeps_the_reason_empty(self):
        package = self.analyze(
            "    void f() {\n        throw new IllegalStateException();\n    }\n"
        )
        self.assertEqual(package["failures"][0]["reason"], "")

    def test_an_escaped_quote_inside_a_throw_message_is_kept(self):
        package = self.analyze(
            '    void f() {\n        throw new IllegalStateException("say \\"hi\\"");\n    }\n'
        )
        self.assertEqual(package["failures"][0]["reason"], 'say \\"hi\\"')

    def test_a_javadoc_param_tag_keeps_its_member_in_the_invariant_row(self):
        package = self.analyze(
            "    /**\n"
            "     * @param data the row must never be null.\n"
            "     */\n"
            "    void f(Object data) {\n"
            "    }\n"
        )
        self.assertEqual(
            package["invariants"][0]["text"],
            "@param data: the row must never be null.",
        )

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
