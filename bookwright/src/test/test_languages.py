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
                "\tErrGone = errors.New(\"gone\")\n)\n\n"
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
                "pub static NAME: &str = \"x\";\npub type Alias = u64;\n"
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
        self.assertEqual(package["classes"], [])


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
        self.assertLessEqual(len(text), 96)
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

    def test_without_a_prefix_every_import_counts(self):
        """No prefix configured: the pattern scopes nothing, which is the only honest
        answer for a single-tree scan (asserted on the pattern, not through an analyzer
        instance that may hold its own module copy)."""
        with mock.patch.dict(self.java._config.SOURCES, {"package_prefix": ""}):
            self.assertEqual(self.java.import_re().findall("import java.util.List;"), ["java.util"])


class RustAnalyzerBranchesTest(unittest.TestCase):
    """A Rust item without a `//!` block has no summary to carry."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_an_item_without_a_doc_comment_has_an_empty_summary(self):
        path = os.path.join(self.tmp.name, "plain.rs")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("pub struct Widget;\n")
        module = languages.get("rust").parse(path)
        self.assertEqual([unit.name for unit in module.units], ["Widget"])
        self.assertEqual(module.units[0].summary, "")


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


if __name__ == "__main__":
    unittest.main()
