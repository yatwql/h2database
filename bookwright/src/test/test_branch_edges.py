#!/usr/bin/env python3
"""Remaining branch edges across render, runner and ingest modules."""

from __future__ import annotations

import importlib
import os
import tempfile
import types
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:infra", "tier:fast")

_fixture.ensure_tools_path()


class FixtureCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.previous = _fixture._active_config()
        self.addCleanup(_fixture._restore_config, self.previous)
        _fixture.refresh_config(self.root)


class RenderBranchEdgeTest(FixtureCase):
    def test_delivered_skips_a_file_that_is_not_an_artifact(self):
        module = importlib.import_module("render.artifact_manifest")
        folder = os.path.join(self.tmp.name, "dist-files")
        os.makedirs(folder)
        for name in ("x.pdf", "note.txt"):
            with open(os.path.join(folder, name), "wb") as handle:
                handle.write(b"x")
        with mock.patch.object(module._config, "DIST_DIR", folder):
            self.assertEqual(list(module.delivered()), ["x.pdf"])

    def test_epubcheck_without_java_falls_back_to_the_executable(self):
        module = importlib.import_module("render.epubcheck")
        jar = os.path.join(self.tmp.name, "epubcheck.jar")
        with open(jar, "wb") as handle:
            handle.write(b"")
        with (
            mock.patch.dict(os.environ, {"EPUBCHECK_JAR": jar}),
            mock.patch.object(
                module.shutil,
                "which",
                side_effect=lambda name: None if name == "java" else "/bin/epubcheck",
            ),
        ):
            self.assertEqual(module.command(), ["/bin/epubcheck"])

    def test_part_programs_skips_a_face_without_a_program(self):
        module = importlib.import_module("render.pdf_font_map")
        with (
            mock.patch.object(module, "PdfReader", return_value=object()),
            mock.patch.object(module, "_faces", return_value=[{}]),
            mock.patch.object(module, "_program", return_value=None),
        ):
            self.assertEqual(module._part_programs("x.pdf"), [])

    def test_widths_skip_a_list_offset_past_the_count(self):
        module = importlib.import_module("render.pdf_font_map")

        class Num(float):
            def get_object(self):
                return self

        widths = module._widths({"/DW": Num(1000), "/W": [Num(0), [Num(500), Num(600)]]}, 1)
        self.assertEqual(list(widths), [500.0])

    def test_cmap_invalid_destinations_are_skipped(self):
        module = importlib.import_module("render.pdf_font_map")
        chars = b"1 beginbfchar\n<01><D800>\nendbfchar\n"
        self.assertEqual(module.cmap_text(chars), {})
        ranges = b"1 beginbfrange\n<01><01><D800>\nendbfrange\n"
        self.assertEqual(module.cmap_text(ranges), {})

    def test_rewrite_page_leaves_a_font_not_in_the_merged_map(self):
        module = importlib.import_module("render.pdf_font_merge")
        page = types.SimpleNamespace(obj={"/Resources": {"/Font": {"/F1": {}}}, "/Contents": None})
        document = mock.Mock()
        document.make_stream.return_value = b"stream"
        with (
            mock.patch.object(module, "_digest_of", return_value="other"),
            mock.patch.object(module, "pikepdf_parse", return_value=[]),
            mock.patch.object(module, "_recode_stream", return_value=b""),
            mock.patch.object(module, "_rewrite_forms", return_value=True),
        ):
            self.assertTrue(module._rewrite_page(document, page, {}, {}))

    def test_component_cid_reuses_an_existing_code(self):
        module = importlib.import_module("render.pdf_font_program")
        source = types.SimpleNamespace(getGlyphOrder=lambda: [".notdef", "box"])
        component = types.SimpleNamespace(glyphName="box")
        plan = {
            "face": "F",
            "cid_of": {(b"x", 600.0, None): 7},
            "records": {"tpl": {"glyphs": (b"", b"x"), "widths": [1000, 600]}},
        }
        self.assertEqual(module._component_cid(plan, "tpl", component, source), 7)

    def test_repoint_skips_a_direct_dictionary(self):
        module = importlib.import_module("render.pdf_shared_forms")
        revision = importlib.import_module("pikepdf")
        container = revision.Dictionary({"/A": revision.Name("/X")})
        self.assertEqual(module._repoint(container, {}, set()), 0)

    def test_a_part_name_needs_a_level_one_heading(self):
        module = importlib.import_module("render.pdf_split")
        part = {"headings": [{"level": 2, "text": "x"}]}
        self.assertEqual(module._part_name(part, 3), "part-003")

    def test_quote_html_with_an_empty_quote_line(self):
        config = importlib.import_module("lib._config")
        merged = config.merged_md()
        os.makedirs(os.path.dirname(merged), exist_ok=True)
        with open(merged, "w", encoding="utf-8") as handle:
            handle.write("# 试书\n\n正文。\n")
        module = _fixture.load_module(self.root, "to_html")
        html, used = module._quote_html([">"], 0)
        self.assertEqual(used, 1)
        self.assertIn("blockquote", html)

    def test_cover_info_row_with_no_cells_is_ignored(self):
        config = importlib.import_module("lib._config")
        merged = config.merged_md()
        os.makedirs(os.path.dirname(merged), exist_ok=True)
        with open(merged, "w", encoding="utf-8") as handle:
            handle.write("# 书\n\n## 源代码信息\n\n| a | b |\n")
        mdutil = importlib.import_module("lib._mdutil")
        with mock.patch.object(mdutil, "table_cells", return_value=[]):
            module = _fixture.load_module(self.root, "to_html")
        self.assertTrue(hasattr(module, "_quote_html"))

    def test_type3_glyphs_do_not_duplicate_a_character(self):
        module = importlib.import_module("render.verify_pdf")

        class Stream:
            def get_data(self):
                return b"2 beginbfchar\n<01> <4E00>\n<02> <4E00>\nendbfchar\n"

        class Ref:
            def __init__(self, obj):
                self.obj = obj
                self.idnum = id(self)

            def get_object(self):
                return self.obj

        font = Ref({"/Subtype": "/Type3", "/ToUnicode": Ref(Stream())})
        resources = Ref({"/Font": Ref({"F1": font})})
        page = types.SimpleNamespace(get=lambda key: resources if key == "/Resources" else None)
        reader = types.SimpleNamespace(pages=[page])
        self.assertEqual(module.type3_glyphs(reader), ["一"])

    def test_font_families_sorts_and_ignores_an_empty_name(self):
        module = importlib.import_module("render.verify_pdf")
        empty = types.SimpleNamespace(get_object=lambda: {"/BaseFont": ""})
        named = types.SimpleNamespace(get_object=lambda: {"/BaseFont": "/ABCDEF+Face"})
        page = types.SimpleNamespace(
            get=lambda key: {"/Font": {"F1": empty, "F2": named}} if key == "/Resources" else None
        )
        reader = types.SimpleNamespace(pages=[page])
        self.assertEqual(module.font_families(reader), ["Face"])

    def test_font_swap_reports_a_removed_family_only(self):
        module = importlib.import_module("render.verify_pdf")
        stub = mock.MagicMock()
        stub.baseline_dir = lambda: self.tmp.name
        stub.thresholds = {"pdf_optimize": True}
        with open(os.path.join(self.tmp.name, module.FONT_RECORD), "w", encoding="utf-8") as handle:
            handle.write('{"editions": {"pdf": ["OldFace"]}}')
        reader = types.SimpleNamespace(pages=[])
        report = module.Report()
        with mock.patch.object(module._config, "current", return_value=stub):
            module._check_font_swap(report, reader, "pdf")
        self.assertIn("移除", report.checks[-1][2])


class RunnerAndIngestBranchTest(FixtureCase):
    def test_command_tests_returns_a_non_pytest_command_unchanged(self):
        runner = _fixture.load_module(self.root, "check_runner")
        with mock.patch.object(runner, "tests_command", return_value=None):
            self.assertIsNone(runner._command("tests"))

    def test_borrowed_steps_with_nothing_answered_returns_empty(self):
        runner = _fixture.load_module(self.root, "check_runner")
        with (
            mock.patch.dict(runner.SUBSUMES, {"p2": ("build",)}, clear=False),
            mock.patch.dict(runner.MODE_MARKERS, {"p2": "marker"}, clear=False),
            mock.patch.object(
                runner._record,
                "redundant_run",
                return_value={"marker": "marker", "steps": []},
            ),
        ):
            self.assertEqual(
                runner._record.borrowed_from_tier(
                    "p2", ("build",), False, {}, "marker", ("build",)
                ),
                (),
            )

    def test_make_category_without_only_keeps_the_whole_category(self):
        make = _fixture.load_module(self.root, "make")
        args = types.SimpleNamespace(
            command="check",
            category="build",
            only=None,
            skip=None,
            timings=False,
            keep_going=False,
            full=False,
            update_baseline=False,
        )
        steps = make._select(args)
        self.assertEqual([name for name, *_ in steps], list(make.steps_in("build")))

    def test_glossary_hits_skips_a_missing_glossary(self):
        body = importlib.import_module("ingest.chapter_body")
        lead = body.lead_sections
        with (
            mock.patch.object(lead, "_GLOSSARY", None),
            mock.patch.object(
                lead._fsutil, "read_text", side_effect=lead._errors.ToolError("missing")
            ),
            mock.patch.object(lead, "blob", return_value=""),
        ):
            self.assertEqual(body._glossary_hits({}), [])

    def test_share_counts_only_indirect_objects(self):
        module = importlib.import_module("render.pdf_shared_forms")
        path = os.path.join(self.tmp.name, "shared.pdf")
        with open(path, "wb") as handle:
            handle.write(b"%PDF")
        form_one = types.SimpleNamespace(objgen=(1, 0))
        form_two = types.SimpleNamespace(objgen=(2, 0))
        direct = types.SimpleNamespace(objgen=(0, 0))

        class Document:
            objects = [direct, form_one, form_two]

            def save(self, *_args, **_kwargs):
                return None

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        document = Document()
        pdf = types.SimpleNamespace(
            open=lambda _p: document,
            ObjectStreamMode=types.SimpleNamespace(generate=1),
            StreamDecodeLevel=types.SimpleNamespace(generalized=1),
        )
        with (
            mock.patch.object(module.pdf_size, "available", return_value="1"),
            mock.patch.object(module, "_backend", return_value=pdf),
            mock.patch.object(module, "_pages", return_value=1),
            mock.patch.object(module, "_forms", return_value=[form_one, form_two]),
            mock.patch.object(module, "form_key", return_value="same"),
            mock.patch.object(module, "_repoint", return_value=0),
        ):
            outcome = module.share(path)
        self.assertEqual(outcome["shared"], 1)


if __name__ == "__main__":
    unittest.main()
