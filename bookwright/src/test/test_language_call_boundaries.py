#!/usr/bin/env python3
"""Call-edge boundaries across Python, Rust, Java and C adapters."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

TAGS = ("layer:ingest", "tier:fast")

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
sys.path.insert(0, os.path.join(TOOLS_DIR, "lib"))

import importlib  # noqa: E402

languages = importlib.import_module("ingest.languages")


class _TreeCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def write(self, rel: str, body: str) -> str:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)
        return path

    def paths(self, language: str, package: str | None = None) -> list[dict]:
        inventory = languages.get(language).analyze(self.root)
        if package is not None:
            return inventory["packages"][package]["paths"]
        return [row for pkg in inventory["packages"].values() for row in pkg["paths"]]


class PythonCallBoundaryTest(_TreeCase):
    def test_self_typed_field_and_constructor_receivers_become_calls(self):
        self.write("pkg/__init__.py", "")
        self.write(
            "pkg/models.py",
            "class Engine:\n"
            "    def run(self, widget: Widget):\n"
            "        widget.describe()\n"
            "    def describe(self):\n"
            "        return 'engine'\n\n"
            "class Widget:\n"
            "    def describe(self):\n"
            "        return 'widget'\n\n"
            "class Holder:\n"
            "    def __init__(self):\n"
            "        self.engine = Engine()\n"
            "    def go(self):\n"
            "        self.engine.describe()\n\n"
            "def build(widget: Widget):\n"
            "    widget.describe()\n"
            "    Engine().describe()\n",
        )
        paths = self.paths("python", "pkg")
        calls = {row["sink"] for row in paths}
        self.assertIn("Widget.describe", calls)
        self.assertIn("Engine.describe", calls)
        build_sinks = {row["sink"] for row in paths if row["entry"] == "build"}
        self.assertEqual(build_sinks, {"Widget.describe", "Engine.describe"})
        run_sinks = {row["sink"] for row in paths if row["entry"] == "run"}
        self.assertIn("Widget.describe", run_sinks)

    def test_bare_calls_resolve_project_helpers_and_skip_builtins(self):
        self.write("pkg/__init__.py", "")
        self.write(
            "pkg/util.py",
            "def helper():\n    return 1\n\ndef _secret():\n    return 2\n",
        )
        self.write(
            "pkg/app.py",
            "from pkg.util import helper\n"
            "from external import external_fn\n\n"
            "def run():\n"
            "    print('x')\n"
            "    external_fn()\n"
            "    helper()\n"
            "    _local()\n\n"
            "def _local():\n"
            "    return 3\n",
        )
        paths = self.paths("python", "pkg")
        calls = [row["sink"] for row in paths if row["entry"] == "run"]
        self.assertIn("helper", calls)
        self.assertIn("_local", calls)
        self.assertNotIn("print", calls)
        self.assertNotIn("external_fn", calls)

    def test_direct_self_recursion_is_not_a_call_edge(self):
        self.write("pkg/__init__.py", "")
        self.write(
            "pkg/loop.py",
            "class Runner:\n"
            "    def run(self):\n"
            "        self.run()\n"
            "        self.step()\n"
            "    def step(self):\n"
            "        return 1\n",
        )
        paths = self.paths("python", "pkg")
        self.assertFalse(any(row["sink"] == "Runner.run" for row in paths))
        self.assertTrue(any(row["sink"] == "Runner.step" for row in paths))


class RustCallBoundaryTest(_TreeCase):
    def test_instance_bare_and_self_calls_resolve_through_typed_receivers(self):
        self.write("Cargo.toml", '[package]\nname = "demo"\n')
        self.write(
            "lib.rs",
            "pub struct Engine { inner: Inner }\n"
            "pub struct Inner;\n"
            "impl Engine {\n"
            "    pub fn boot(&self) {\n"
            "        self.audit();\n"
            "        let inner = Inner::new();\n"
            "        inner.ping();\n"
            "        helper_free();\n"
            "        self.inner.ping();\n"
            "    }\n"
            "    pub fn audit(&self) {\n"
            "        return;\n"
            "    }\n"
            "}\n"
            "impl Inner {\n"
            "    pub fn new() -> Inner { Inner }\n"
            "    pub fn ping(&self) {}\n"
            "}\n"
            "fn helper_free() {}\n",
        )
        paths = self.paths("rust", "root")
        sinks = {(row["entry"], row["sink"]) for row in paths}
        self.assertIn(("boot", "Engine.audit"), sinks)
        self.assertIn(("boot", "Inner.new"), sinks)
        self.assertIn(("boot", "Inner.ping"), sinks)
        self.assertIn(("boot", "helper_free"), sinks)

    def test_unknown_receivers_recursion_attributes_and_macros_stay_out(self):
        self.write("Cargo.toml", '[package]\nname = "demo"\n')
        self.write(
            "lib.rs",
            "pub struct Engine;\n"
            "impl Engine {\n"
            "    pub fn run(&self) {\n"
            "        unknown.call();\n"
            "        self.run();\n"
            "        assert!(true);\n"
            "        #[allow(unused)]\n"
            "        let x = 1;\n"
            "    }\n"
            "}\n",
        )
        module = languages.get("rust").parse(os.path.join(self.root, "lib.rs"))
        labels = [row["call"] for row in module.calls]
        self.assertEqual(labels, [])

    def test_cross_file_fields_and_return_types_infer_receivers(self):
        self.write("Cargo.toml", '[package]\nname = "demo"\n')
        self.write("lib.rs", "pub mod core;\npub mod api;\n")
        self.write(
            "core.rs",
            "pub struct Engine { inner: Inner }\n"
            "pub struct Inner;\n"
            "impl Engine {\n"
            "    pub fn new() -> Self { Engine { inner: Inner } }\n"
            "    pub fn run(&self) { self.inner.ping(); }\n"
            "}\n"
            "impl Inner {\n"
            "    pub fn ping(&self) {}\n"
            "}\n",
        )
        self.write(
            "api.rs",
            "use crate::core::Engine;\n"
            "pub fn top() {\n"
            "    let engine = Engine::new();\n"
            "    engine.run();\n"
            "}\n",
        )
        paths = self.paths("rust")
        sinks = {row["sink"] for row in paths}
        self.assertIn("Engine.new", sinks)
        self.assertIn("Inner.ping", sinks)
        top_chain = next(row for row in paths if row["entry"] == "top" and row["hops"] == 2)
        self.assertEqual(top_chain["sink"], "Inner.ping")

    def test_private_helpers_are_declarations_so_chains_can_reach_them(self):
        self.write("Cargo.toml", '[package]\nname = "demo"\n')
        self.write(
            "lib.rs",
            "pub struct Engine;\n"
            "impl Engine {\n"
            "    pub fn boot(&self) { self.secret(); }\n"
            "    fn secret(&self) { hidden(); }\n"
            "}\n"
            "fn hidden() {}\n",
        )
        module = languages.get("rust").parse(os.path.join(self.root, "lib.rs"))
        declarations = {(row["owner"], row["name"]) for row in module.declarations}
        self.assertIn(("Engine", "secret"), declarations)
        self.assertIn(("", "hidden"), declarations)
        paths = self.paths("rust", "root")
        boot = next(row for row in paths if row["entry"] == "boot" and row["hops"] == 2)
        self.assertEqual(boot["sink"], "hidden")


class JavaCallBoundaryTest(_TreeCase):
    def test_constructor_and_static_factory_chains_follow_return_types(self):
        self.write(
            "a/Builder.java",
            "package a;\n"
            "public class Builder {\n"
            "    public Builder append() { return this; }\n"
            "    public Widget build() { return new Widget(); }\n"
            "}\n",
        )
        self.write(
            "a/Widget.java",
            "package a;\n"
            "public class Widget {\n"
            "    public void describe() {}\n"
            "    public static Builder builder() { return new Builder(); }\n"
            "}\n",
        )
        self.write(
            "a/App.java",
            "package a;\n"
            "public class App {\n"
            "    public void go() {\n"
            "        new Widget().describe();\n"
            "        Widget.builder().append().build();\n"
            "    }\n"
            "    public void local() {\n"
            "        var builder = Widget.builder();\n"
            "        builder.append();\n"
            "    }\n"
            "}\n",
        )
        app = languages.get("java").parse(os.path.join(self.root, "a", "App.java"))
        local_calls = {row["call"] for row in app.calls if row["entry"] in ("go", "local")}
        self.assertIn("Widget.builder", local_calls)
        self.assertIn("Widget.describe", local_calls)

        paths = self.paths("java", "a")
        by_entry = {(row["entry"], row["sink"]) for row in paths}
        self.assertIn(("go", "Widget.builder"), by_entry)
        self.assertIn(("go", "Builder.append"), by_entry)
        self.assertIn(("go", "Builder.build"), by_entry)
        self.assertIn(("go", "Widget.describe"), by_entry)
        self.assertIn(("local", "Builder.append"), by_entry)

    def test_same_file_return_types_resolve_chains_without_tree_context(self):
        path = self.write(
            "a/Same.java",
            "package a;\n"
            "public class Same {\n"
            "    public void go() {\n"
            "        new Builder().append();\n"
            "        Widget.make().append();\n"
            "    }\n"
            "}\n"
            "class Builder { public Builder append() { return this; } }\n"
            "class Widget { public static Builder make() { return new Builder(); } }\n",
        )
        calls = {row["call"] for row in languages.get("java").parse(path).calls}
        self.assertIn("Builder.append", calls)
        self.assertIn("Widget.make", calls)

    def test_a_chained_call_with_unknown_return_type_is_not_guessed(self):
        self.write(
            "a/App.java",
            "package a;\n"
            "public class App {\n"
            "    public void go() {\n"
            "        External.factory().run();\n"
            "    }\n"
            "}\n",
        )
        app = languages.get("java").parse(os.path.join(self.root, "a", "App.java"))
        self.assertEqual([row["call"] for row in app.calls], ["External.factory"])


class CCallBoundaryTest(_TreeCase):
    def test_a_call_after_a_comparison_is_kept_while_member_calls_are_skipped(self):
        self.write(
            "flow.c",
            "int foo(void) { return 1; }\n"
            "int bar(void) { return 2; }\n"
            "int top(int x, struct Ops *ops) {\n"
            "    if (x>foo()) return 1;\n"
            "    ops->bar();\n"
            "    ops . bar();\n"
            "    return 0;\n"
            "}\n",
        )
        module = languages.get("c").parse(os.path.join(self.root, "flow.c"))
        calls = [(row["entry"], row["call"], row["line"]) for row in module.calls]
        self.assertEqual(calls, [("top", "foo", 4)])


if __name__ == "__main__":
    unittest.main()
