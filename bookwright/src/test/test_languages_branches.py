#!/usr/bin/env python3
"""C source tree, digest language, analyzer branches, call-path, and scanner edge tests."""

import importlib
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:ingest", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
sys.path.insert(0, os.path.join(TOOLS_DIR, "lib"))

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")

languages = importlib.import_module("ingest.languages")
_config = importlib.import_module("lib._config")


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

    def test_a_javadoc_after_the_type_declaration_is_not_the_type_doc(self):
        path = self.write(
            "Widget.java",
            "public class Widget {\n"
            "    public void run() {\n"
            "        /** A member doc after the type declaration. */\n"
            "        int x = 1;\n"
            "    }\n"
            "}\n",
        )
        self.assertEqual(self.analyzer.parse(path).summary, "")

    def test_a_file_without_a_declared_type_uses_the_last_doc_block(self):
        path = self.write("Plain.java", "/** first */\n\n/** last */\n")
        self.assertEqual(self.analyzer.parse(path).summary, "last")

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


class JavaRealTreeRegressionTest(unittest.TestCase):
    """A bounded package slice of the local H2 source tree (skipped when absent)."""

    H2_MESSAGE = os.path.normpath(
        os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "..",
            "..",
            "..",
            "h2",
            "src",
            "main",
            "org",
            "h2",
            "message",
        )
    )

    def setUp(self):
        if not os.path.isdir(self.H2_MESSAGE):
            self.skipTest("本地没有 H2 真实源码树")

    def test_a_real_package_keeps_its_docs_failures_and_invariants(self):
        with mock.patch.dict(_config.SOURCES, {"package_prefix": "org.h2"}):
            first = languages.get("java").analyze(self.H2_MESSAGE)
            second = languages.get("java").analyze(self.H2_MESSAGE)
        package = first["packages"]["org.h2.message"]
        names = {unit["name"] for unit in package["classes"]}
        self.assertIn("DbException", names)
        self.assertIn("TraceSystem", names)
        self.assertTrue(package["summary"])
        self.assertTrue(
            any(row["mode"] == "throw" and row["reason"] for row in package["failures"])
        )
        self.assertTrue(any(row["kind"] == "comment" for row in package["invariants"]))
        for row in [*package["failures"], *package["invariants"]]:
            bound = max(1, package["file_lines"].get(row["rel"], 0))
            self.assertLessEqual(row["line"], bound, row["rel"])
        self.assertEqual(first["packages"], second["packages"])


if __name__ == "__main__":
    unittest.main()
