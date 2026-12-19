#!/usr/bin/env python3
"""Go analyzer: conservative cross-type call rows from proved receiver types."""

from __future__ import annotations

import importlib
import os
import tempfile
import unittest

import _fixture

TAGS = ("layer:ingest", "tier:fast")

_fixture.ensure_tools_path()

languages = importlib.import_module("ingest.languages")


class GoCallsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.analyzer = languages.get("go")

    def write(self, rel: str, body: str) -> str:
        path = os.path.join(self.tmp.name, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)
        return path

    def test_provable_cross_type_call_records_a_row_and_resolves_a_path(self):
        path = self.write(
            "widget/widget.go",
            "package widget\n\n"
            "type Widget struct{}\n\n"
            "type Gadget struct{}\n\n"
            "func (g *Gadget) Work() {}\n\n"
            "func (w *Widget) Run(g *Gadget) {\n"
            "\tg.Work()\n"
            "}\n",
        )
        module = self.analyzer.parse(path)
        self.assertEqual(len(module.calls), 1)
        row = module.calls[0]
        self.assertEqual(set(row), {"entry", "entry_line", "call", "line", "rel"})
        self.assertEqual(
            (row["entry"], row["entry_line"], row["call"], row["line"]),
            ("Run", 9, "Gadget.Work", 10),
        )
        self.assertEqual(os.path.basename(row["rel"]), "widget.go")

        inventory = self.analyzer.analyze(self.tmp.name)
        paths = inventory["packages"]["widget"]["paths"]
        self.assertEqual(len(paths), 1)
        self.assertEqual(
            (
                paths[0]["entry"],
                paths[0]["entry_line"],
                paths[0]["sink"],
                paths[0]["sink_line"],
                paths[0]["hops"],
                paths[0]["broken_at"],
            ),
            ("Run", 9, "Gadget.Work", 7, 1, ""),
        )

    def test_typed_var_short_literal_and_struct_field_prove_receivers(self):
        path = self.write(
            "demo/holder.go",
            "package demo\n\n"
            "type Gadget struct{}\n\n"
            "type Holder struct {\n"
            "\tinner *Gadget\n"
            "}\n\n"
            "func (h *Holder) Show() {\n"
            "\tvar g Gadget\n"
            "\tg.Work()\n"
            "\tother := &Gadget{}\n"
            "\tother.Work()\n"
            "\th.inner.Work()\n"
            "}\n\n"
            "func (g *Gadget) Work() {}\n",
        )
        module = self.analyzer.parse(path)
        self.assertEqual(
            [(row["entry"], row["call"], row["line"]) for row in module.calls],
            [
                ("Show", "Gadget.Work", 11),
                ("Show", "Gadget.Work", 13),
                ("Show", "Gadget.Work", 14),
            ],
        )

    def test_grouped_struct_fields_prove_a_receiver(self):
        path = self.write(
            "demo/grouped.go",
            "package demo\n\n"
            "type (\n"
            "\tGadget struct {\n"
            "\t\tx int\n"
            "\t}\n"
            "\tHolder struct {\n"
            "\t\tinner *Gadget\n"
            "\t}\n"
            ")\n\n"
            "func (g *Gadget) Work() {}\n\n"
            "func (h *Holder) Show() {\n"
            "\th.inner.Work()\n"
            "}\n",
        )
        module = self.analyzer.parse(path)
        self.assertEqual(
            [(row["entry"], row["call"], row["line"]) for row in module.calls],
            [("Show", "Gadget.Work", 15)],
        )

    def test_unknown_receivers_and_package_selectors_are_ignored(self):
        path = self.write(
            "demo/unknown.go",
            "package demo\n\n"
            "type Widget struct{}\n\n"
            "func (w *Widget) Run(g *other.Gadget) {\n"
            "\tunknown.Do()\n"
            "\tfmt.Sprint(w)\n"
            "\tg.Work()\n"
            "\thelper := unknown\n"
            "\thelper.Do()\n"
            "}\n",
        )
        module = self.analyzer.parse(path)
        self.assertEqual(module.calls, [])

    def test_same_type_calls_are_recorded_but_direct_recursion_is_not(self):
        path = self.write(
            "demo/same.go",
            "package demo\n\n"
            "type Widget struct{}\n\n"
            "func (w *Widget) Run() {\n"
            "\tw.Helper()\n"
            "\tother := &Widget{}\n"
            "\tother.Helper()\n"
            "\tw.Run()\n"
            "}\n\n"
            "func (w *Widget) Helper() {}\n",
        )
        module = self.analyzer.parse(path)
        self.assertEqual(
            [(row["entry"], row["call"], row["line"]) for row in module.calls],
            [("Run", "Widget.Helper", 6), ("Run", "Widget.Helper", 8)],
        )


if __name__ == "__main__":
    unittest.main()
