#!/usr/bin/env python3
"""The configuration registry: one home per key, one reader per row, no duplicates."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()

# imported dynamically: the test path is set up above, at runtime
_layout = __import__("lib.layout", fromlist=["KEYS"])

REPO = os.path.dirname(os.path.dirname(_fixture.TOOLS_DIR))  # bookwright/, the book root


class ConfigSchemaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.registry = _fixture.load_module(self.root, "_config_schema")

    def style(self) -> dict:
        with open(os.path.join(self.root, "data", "config", "style.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def write_style(self, payload: dict) -> None:
        with open(
            os.path.join(self.root, "data", "config", "style.json"), "w", encoding="utf-8"
        ) as fh:
            json.dump(payload, fh)

    def kinds(self, findings: list[dict]) -> list[str]:
        return [item["kind"] for item in findings]

    def test_an_unregistered_key_is_reported(self):
        payload = self.style()
        payload["quality"]["no_such_knob"] = 1
        self.write_style(payload)
        findings = self.registry.findings()
        self.assertIn("UNREGISTERED", self.kinds(findings))
        self.assertTrue(any(item["key"] == "quality.no_such_knob" for item in findings), findings)

    def test_an_open_table_takes_free_keys(self):
        payload = self.style()
        payload.setdefault("style_rules", {})["terminology"] = [{"term": "X", "use": "Y"}]
        self.write_style(payload)
        findings = self.registry.findings()
        self.assertFalse(any(item["key"].startswith("style_rules.") for item in findings), findings)

    def test_a_key_declared_in_two_files_is_duplicated(self):
        # `index_main_min` lives in style.json [thresholds]; declaring it in book.toml too
        # is exactly the ambiguity the rule is about
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n[thresholds]\nindex_main_min = 2\n")
        findings = self.registry.findings()
        self.assertIn("DUPLICATE", self.kinds(findings))

    def test_a_registry_row_without_a_reader_is_reported(self):
        payload = self.registry.schema()
        payload["entries"]["style.json"]["quality.max_table_rows"] = ""
        with mock.patch.object(self.registry, "schema", return_value=payload):
            findings = self.registry.findings()
        self.assertIn("READERLESS", self.kinds(findings))

    def test_every_layout_key_the_file_declares_is_registered(self):
        """The layout rows are derived from `layout.json`, so writing any of them works.

        Hand-written rows covered 12 of the keys the renderer reads; the ~20 others were
        rejected as UNREGISTERED the first time a book set one.
        """
        layout = _layout
        path = os.path.join(self.root, "data", "config", "base.json")
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        payload["toolchain"].update({key: payload["toolchain"].get(key, 1) for key in layout.KEYS})
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        rejected = [
            item["key"]
            for item in self.registry.findings()
            if item["kind"] == "UNREGISTERED" and item["key"].startswith("toolchain.layout_")
        ]
        self.assertEqual(rejected, [])

    def test_a_layout_key_the_file_does_not_declare_is_still_rejected(self):
        path = os.path.join(self.root, "data", "config", "base.json")
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        payload["toolchain"]["layout_no_such_knob"] = 1
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        findings = self.registry.findings()
        self.assertIn("toolchain.layout_no_such_knob", [item["key"] for item in findings])

    def test_the_registry_file_keeps_no_layout_rows_of_its_own(self):
        # a second, hand-written list is what drifted; the rows come from `layout.json`
        written = [
            key
            for key in self.registry.schema()["entries"]["base.json"]
            if key.startswith("toolchain.layout_")
        ]
        self.assertEqual(written, [])
        self.assertEqual(
            set(self.registry.layout_rows()),
            {f"toolchain.{key}" for key in _layout.KEYS},
        )

    def test_the_gate_exits_non_zero_with_findings(self):
        payload = self.style()
        payload["quality"]["no_such_knob"] = 1
        self.write_style(payload)
        code, out = _fixture.run_inproc(self.root, "audit/config_schema.py")
        self.assertEqual(code, 1, out[-300:])
        self.assertIn("no_such_knob", out)

    def test_the_gate_passes_on_this_repository(self):
        code, out = _fixture.run_inproc(REPO, "audit/config_schema.py")
        self.assertEqual(code, 0, out[-400:])


class GateOutputTest(unittest.TestCase):
    """The gate's two output modes, driven in-process."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        # loading a module for this book rebinds the process config: put it back after
        config = __import__("lib._config", fromlist=["current"])
        previous = config.current()
        self.addCleanup(lambda: __import__("lib._config", fromlist=["reset"]).reset(previous))
        self.gate = _fixture.load_module(self.root, "config_schema")

    def test_a_clean_registry_reports_nothing_and_exits_zero(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.gate.registry, "findings", return_value=[]),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.gate.main([]), 0)
        self.assertIn("一致", buffer.getvalue())

    def test_json_mode_reports_the_findings_and_exits_one(self):
        finding = {"file": "style.json", "kind": "UNREGISTERED", "key": "a.b", "detail": "d"}
        buffer = io.StringIO()
        with (
            mock.patch.object(self.gate.registry, "findings", return_value=[finding]),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.gate.main(["--json"]), 1)
        self.assertEqual(json.loads(buffer.getvalue())["count"], 1)

    def test_every_finding_is_printed(self):
        findings = [
            {"file": f"f{index}.json", "kind": "UNREGISTERED", "key": f"k{index}", "detail": "d"}
            for index in range(2)
        ]
        buffer = io.StringIO()
        with (
            mock.patch.object(self.gate.registry, "findings", return_value=findings),
            redirect_stdout(buffer),
        ):
            self.assertEqual(self.gate.main([]), 1)
        self.assertIn("k0", buffer.getvalue())
        self.assertIn("k1", buffer.getvalue())

    def test_a_missing_config_file_reads_as_empty(self):
        absent = os.path.join(self.root, "absent.json")
        with mock.patch.object(self.gate.registry._config, "config_path", return_value=absent):
            self.assertEqual(self.gate.registry.load("style.json"), {})

    def test_a_config_file_with_no_keys_is_skipped(self):
        with open(
            os.path.join(self.root, "data", "config", "style.json"), "w", encoding="utf-8"
        ) as fh:
            fh.write("{}")
        self.assertIsInstance(self.gate.registry.findings(), list)


class DeclaredThresholdTest(unittest.TestCase):
    """A threshold whose value lives only in code is a key the gate cannot see.

    Four `[toolchain]` values were read with a code fallback and declared in no
    configuration file, so `config_schema` had nothing to read: no key, no row, no
    finding. They are declared in the book's `base.json [toolchain]` now, which is what
    lets the gate judge them at all.
    """

    KEYS = ("pdf_leading_ratio_min", "pdf_leading_ratio_max", "pdf_shrink", "pdf_type3_max")
    BASE = os.path.join(REPO, "data", "config", "base.json")
    PACKAGED = os.path.join(REPO, "src", "python", "lib", "_defaults", "base.json")
    REGISTRY = os.path.join(REPO, "src", "python", "lib", "_defaults", "config-schema.json")

    def toolchain(self) -> dict:
        with open(self.BASE, encoding="utf-8") as fh:
            return json.load(fh)["toolchain"]

    def rows(self) -> dict:
        with open(self.REGISTRY, encoding="utf-8") as fh:
            return json.load(fh)["entries"]["base.json"]

    def test_the_values_are_declared_in_the_book_configuration(self):
        declared = self.toolchain()
        self.assertEqual([key for key in self.KEYS if key not in declared], [])

    def test_each_one_has_a_row_naming_the_file_that_reads_it(self):
        # `pdf_shrink` named `render/pdf_size.py`, the module the switch turns on;
        # the value is read in `render/pdf_split.py`
        rows = self.rows()
        self.assertEqual(rows.get("toolchain.pdf_shrink"), "render/pdf_split.py")
        self.assertEqual([key for key in self.KEYS if f"toolchain.{key}" not in rows], [])

    def test_the_code_fallbacks_are_the_packaged_defaults(self):
        """The literal left in each reader is the value a book without the key gets."""
        with open(self.PACKAGED, encoding="utf-8") as fh:
            defaults = json.load(fh)["toolchain"]
        self.assertEqual(
            {key: defaults[key] for key in self.KEYS},
            {
                "pdf_leading_ratio_min": 1.15,
                "pdf_leading_ratio_max": 1.75,
                "pdf_shrink": True,
                "pdf_type3_max": 50,
            },
        )

    def test_the_gate_reports_an_undeclared_row_for_each_of_them(self):
        """Without its row a declared value is UNREGISTERED: the gate really reads it."""
        config = __import__("lib._config", fromlist=["current"])
        previous = config.current()
        self.addCleanup(lambda: __import__("lib._config", fromlist=["reset"]).reset(previous))
        registry = _fixture.load_module(REPO, "_config_schema")
        payload = registry.schema()
        for key in self.KEYS:
            payload["entries"]["base.json"].pop(f"toolchain.{key}")
        with mock.patch.object(registry, "schema", return_value=payload):
            findings = registry.findings()
        rejected = {item["key"] for item in findings if item["kind"] == "UNREGISTERED"}
        self.assertEqual(sorted({f"toolchain.{key}" for key in self.KEYS} - rejected), [])


class LongformConfigTest(unittest.TestCase):
    """The post-generation longform toggles live in book.toml and are registered."""

    REGISTRY = os.path.join(REPO, "src", "python", "lib", "_defaults", "config-schema.json")
    TEMPLATE = os.path.join(REPO, "src", "python", "lib", "_defaults", "book.toml.tmpl")

    def test_both_longform_keys_have_a_registry_row_and_a_template_default(self):
        with open(self.REGISTRY, encoding="utf-8") as fh:
            rows = json.load(fh)["entries"]["book.toml"]
        self.assertEqual(rows.get("llm.longform_review"), "lib/_config.py")
        self.assertEqual(rows.get("llm.longform_rounds"), "lib/_config.py")
        with open(self.TEMPLATE, encoding="utf-8") as fh:
            template = fh.read()
        self.assertIn("longform_review = true", template)
        self.assertIn("longform_rounds = 1", template)

    def test_a_book_without_the_longform_keys_uses_the_config_defaults(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = _fixture.build_book(tmp.name)
        config = _fixture.load_module(root, "_config")
        self.assertTrue(config.current().llm_longform_review())
        self.assertEqual(config.current().llm_longform_rounds(), 1)


class GenerationConfigTest(unittest.TestCase):
    """Generation capacities read by the narrative builders are declared and registered."""

    REGISTRY = os.path.join(REPO, "src", "python", "lib", "_defaults", "config-schema.json")
    STYLE = os.path.join(REPO, "src", "python", "lib", "_defaults", "style.json")

    def test_every_generation_capacity_has_a_row_and_a_default(self):
        with open(self.REGISTRY, encoding="utf-8") as fh:
            rows = json.load(fh)["entries"]["style.json"]
        with open(self.STYLE, encoding="utf-8") as fh:
            generation = json.load(fh)["generation"]
        readers = {
            "generation.max_data_structures": "ingest/reference_brief.py",
            "generation.max_mechanism_dossiers": "ingest/design_sections.py",
            "generation.max_excerpt_lines": "ingest/design_excerpts.py",
            "generation.max_flow_paths": "ingest/design_sections.py",
        }
        for key, reader in readers.items():
            self.assertEqual(rows.get(key), reader)
        self.assertEqual(generation.get("max_data_structures"), 8)
        self.assertEqual(generation.get("max_mechanism_dossiers"), 5)
        self.assertEqual(generation.get("max_excerpt_lines"), 16)


class ContentQualityConfigTest(unittest.TestCase):
    """Content-layer detectors read their thresholds from style.json [quality]."""

    REGISTRY = os.path.join(REPO, "src", "python", "lib", "_defaults", "config-schema.json")
    STYLE = os.path.join(REPO, "src", "python", "lib", "_defaults", "style.json")

    def test_every_content_quality_threshold_has_a_row_and_a_default(self):
        with open(self.REGISTRY, encoding="utf-8") as fh:
            rows = json.load(fh)["entries"]["style.json"]
        with open(self.STYLE, encoding="utf-8") as fh:
            quality = json.load(fh)["quality"]
        keys = (
            "min_fact_sentence_chars",
            "max_repeated_fact_sentences_per_chapter",
            "min_public_entry_coverage_pct",
            "max_dangling_pointers",
            "max_duplicate_diagrams_per_chapter",
        )
        for key in keys:
            self.assertEqual(rows.get(f"quality.{key}"), "audit/book_quality.py")
            self.assertIn(key, quality)


if __name__ == "__main__":
    unittest.main()
