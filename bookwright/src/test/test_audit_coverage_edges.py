#!/usr/bin/env python3
"""Edge branches of the audit layer: malformed input, missing files and fallbacks."""

from __future__ import annotations

import ast
import importlib
import io
import os
import re
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from typing import Any
from unittest import mock

import _fixture

TAGS = ("layer:audit", "tier:fast")

_fixture.ensure_tools_path()


class FixtureCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.previous = _fixture._active_config()
        self.addCleanup(_fixture._restore_config, self.previous)
        _fixture.refresh_config(self.root)


class AssetOrphansEdgeTest(FixtureCase):
    def test_a_picture_line_without_a_link_is_not_claimed(self):
        module = importlib.import_module("audit.asset_orphans")
        path = os.path.join(self.tmp.name, "ch1.md")
        with (
            mock.patch.object(module._config, "all_manuscript_files", return_value=[path]),
            mock.patch.object(module._fsutil, "read_lines", return_value=["![x](a.svg)"]),
            mock.patch.object(
                module._mdutil, "IMAGE_FIGURE_RE", types.SimpleNamespace(match=lambda _l: True)
            ),
            mock.patch.object(
                module._mdutil, "LINK_RE", types.SimpleNamespace(search=lambda _l: None)
            ),
        ):
            self.assertEqual(module.claimed(), {})

    def test_an_unclosed_drawing_fence_is_skipped(self):
        module = importlib.import_module("audit.asset_orphans")
        path = os.path.join(self.tmp.name, "ch1.md")
        with (
            mock.patch.object(module._config, "all_manuscript_files", return_value=[path]),
            mock.patch.object(module._fsutil, "read_text", return_value="```text"),
        ):
            self.assertEqual(module.fence_bodies(), [])


class BookLayoutEdgeTest(FixtureCase):
    def test_book_roots_uses_the_container_books_or_the_active_root(self):
        module = importlib.import_module("audit.book_layout")
        books = importlib.import_module("lib._books")
        with mock.patch.object(books, "container_books", return_value=["/book"]):
            self.assertEqual(module.book_roots(), ["/book"])

        class Broken:
            tree_root = self.tmp.name

            @property
            def root(self):
                raise module._config.ConfigError("no")

        with (
            mock.patch.object(books, "container_books", return_value=[]),
            mock.patch.object(module._config, "current", return_value=Broken()),
        ):
            self.assertEqual(module.book_roots(), [])

    def test_a_non_string_or_empty_path_is_skipped(self):
        module = importlib.import_module("audit.book_layout")
        book = os.path.join(self.tmp.name, "book")
        os.makedirs(book)
        config_file = os.path.join(book, "book.toml")
        with open(config_file, "w", encoding="utf-8") as handle:
            handle.write('[paths]\nempty = ""\ndata = "data"\n')
        books_module = importlib.import_module("lib._books")
        with mock.patch.object(books_module, "config_file_of", return_value=config_file):
            entries = module.allowed_entries(book)
        self.assertIn("data", entries)


class BookQualityEdgeTest(FixtureCase):
    def test_unreadable_book_declarations_fall_back(self):
        module = importlib.import_module("audit.book_quality")
        book = mock.Mock()
        book.book_section.side_effect = module._config.ConfigError("bad")
        with (
            mock.patch.object(module._config, "current", return_value=book),
            mock.patch.object(module._config, "POLICY", {"quality": {}}),
        ):
            self.assertEqual(module.ladder_names(), ())
            floor, ceiling, declared = module.chapter_lines_band()
        self.assertFalse(declared)
        self.assertLessEqual(floor, ceiling)

    def test_a_non_numeric_chapter_band_falls_back(self):
        module = importlib.import_module("audit.book_quality")
        book = mock.Mock()
        book.book_section.return_value = {"chapter_lines": ["a", 2]}
        with (
            mock.patch.object(module._config, "current", return_value=book),
            mock.patch.object(module._config, "POLICY", {"quality": {}}),
        ):
            _floor, _ceiling, declared = module.chapter_lines_band()
        self.assertFalse(declared)

    def test_a_mistyped_long_line_knob_falls_back(self):
        module = importlib.import_module("audit.book_quality")
        config = importlib.import_module("lib._config")
        with mock.patch.dict(config.THRESHOLDS, {"long_line_chars": "bad"}):
            self.assertEqual(module.long_line_chars(), module.LONG_LINE_CHARS)


class CaptionsEdgeTest(FixtureCase):
    def test_a_block_whose_caption_no_longer_matches_is_skipped(self):
        module = importlib.import_module("audit.captions")
        with mock.patch.object(
            module._mdfigures,
            "figure_blocks",
            return_value=[{"caption": 0, "body": [], "figure": "1-1"}],
        ):
            self.assertEqual(module.body_violations("x.md", ["plain"], idents={}), [])


class ChapterKpiEdgeTest(FixtureCase):
    def test_an_empty_sentence_list_has_no_average(self):
        module = importlib.import_module("audit.chapter_kpi")
        self.assertIsNone(module.avg_sentence_chars([]))


class ClaimsEdgeTest(FixtureCase):
    def test_an_unreadable_language_pack_has_no_false_positives(self):
        module = importlib.import_module("audit.claims")
        book = mock.Mock()
        book.language.side_effect = module._config.ConfigError("bad")
        book.style_policy = {"claims": {"false_positives": ["从不"]}}
        with mock.patch.object(module._config, "current", return_value=book):
            self.assertEqual(module.false_positives(), ("从不",))


class CodeDensityEdgeTest(FixtureCase):
    def test_a_chapter_over_the_code_share_cap_is_reported(self):
        module = importlib.import_module("audit.code_density")
        problems = module.judged({"ch1": {"code_share_pct": 80}}, {}, {"share_max": 50})
        self.assertTrue(any("代码块占比" in item for item in problems))


class CompareEdgeTest(FixtureCase):
    def test_a_dictionary_row_renders_the_named_keys(self):
        module = importlib.import_module("audit.compare")
        row = module._row("x", {"a": 1, "b": 2}, {"a": 3, "b": 4}, ("a", "b"))
        self.assertIn("1 → 3", row)
        self.assertIn("2 → 4", row)

    def test_an_unknown_artifact_kind_falls_back_to_its_keys(self):
        module = importlib.import_module("audit.compare")
        lines = module._artifact_section("标签", "unknown", {"a": 1}, {"a": 2})
        self.assertIn("**指标**", lines)


class ComprehensionEdgeTest(FixtureCase):
    def test_terms_with_no_definition_are_named_and_missing_files_are_skipped(self):
        module = importlib.import_module("audit.comprehension")
        missing = os.path.join(self.tmp.name, "missing.md")
        present = os.path.join(self.tmp.name, "present.md")
        with open(present, "w", encoding="utf-8") as handle:
            handle.write("x")
        out = io.StringIO()
        with (
            mock.patch.object(module._config, "MANUSCRIPT_DIR", self.tmp.name),
            mock.patch.object(module.glob, "glob", return_value=[missing, present]),
            mock.patch.object(module._fsutil, "read_lines", return_value=["x"]),
            mock.patch.object(module, "chapter_blocks", return_value=[("标题", [])]),
            mock.patch.object(
                module.reader,
                "term_details",
                return_value=[{"term": "T", "defined": False, "paragraph": "P"}],
            ),
            redirect_stdout(out),
        ):
            self.assertEqual(module.explain_terms("*.md"), 0)
        self.assertIn("T", out.getvalue())
        self.assertIn("P", out.getvalue())


class DocArchiveEdgeTest(FixtureCase):
    def test_an_archived_plan_table_left_in_the_live_document_is_reported(self):
        module = importlib.import_module("audit.doc_archive")
        docs = os.path.join(self.tmp.name, "docs")
        os.makedirs(os.path.join(docs, "managements"), exist_ok=True)
        with open(os.path.join(docs, "managements", "plan.md"), "w", encoding="utf-8") as handle:
            handle.write("### 本版本已完成（v0.9）\n")
        with mock.patch.object(module, "live_versions", return_value=[]):
            problems = module._ledger_problems("plan", docs, ["v0.9"])
        self.assertTrue(any("完成表仍在主文档" in item for item in problems))


class DocRegistryEdgeTest(FixtureCase):
    def test_a_suite_directory_that_cannot_be_listed_has_no_count(self):
        module = importlib.import_module("audit.doc_registry")
        base = os.path.join(self.tmp.name, "test")
        os.makedirs(base)
        map_path = os.path.join(self.tmp.name, "folder.md")
        with open(map_path, "w", encoding="utf-8") as handle:
            handle.write("共 1 个测试模块、0 个夹具/工具模块\n")
        with (
            mock.patch.object(module, "_map_path", return_value=map_path),
            mock.patch.object(module.os, "listdir", side_effect=OSError("denied")),
        ):
            self.assertEqual(module.check_suite_counts(base), [])

    def test_a_missing_map_or_suite_directory_has_nothing_to_report(self):
        module = importlib.import_module("audit.doc_registry")
        with mock.patch.object(module, "_map_path", return_value="/nope/folder.md"):
            self.assertEqual(module.check_module_map(), [])
            self.assertEqual(module.check_suite_counts(self.tmp.name), [])


class EditorialEdgeTest(FixtureCase):
    def test_a_mistyped_repetition_limit_falls_back(self):
        module = importlib.import_module("audit.editorial")
        with mock.patch.object(
            module._config, "STYLE_POLICY", {"repetition": {"max_same_shape": "bad"}}
        ):
            self.assertEqual(module.repetition_limit(), 20)

    def test_a_shape_without_chinese_is_not_counted(self):
        module = importlib.import_module("audit.editorial")
        seen: dict = {}
        module._count_paragraph([(0, "54321。")], seen, "ch1")
        self.assertEqual(seen, {})


class FileLengthEdgeTest(FixtureCase):
    def test_a_drop_is_printed_for_review(self):
        module = importlib.import_module("audit.file_length")
        findings = {
            "functions": {
                "threshold": 100,
                "recorded": True,
                "files": {},
                "rises": [],
                "drops": ["a.cs 200 -> 90"],
            },
            "warn": [],
            "ledger": [],
            "undeclared": [],
            "over": [],
        }
        out = io.StringIO()
        with redirect_stdout(out):
            module.render(findings)
        self.assertIn("可收紧", out.getvalue())


class JudgementMapEdgeTest(FixtureCase):
    def test_writing_a_document_without_markers_is_refused(self):
        module = importlib.import_module("audit.judgement_map")
        docs = os.path.join(self.tmp.name, "root")
        os.makedirs(os.path.join(docs, "docs", "managements"))
        with open(os.path.join(docs, module.DOC), "w", encoding="utf-8") as handle:
            handle.write("no markers\n")
        with mock.patch.object(module._config, "TOOLCHAIN_ROOT", docs):
            with self.assertRaises(SystemExit):
                module.write()


class PlaceholdersEdgeTest(FixtureCase):
    def test_a_missing_chapter_file_is_skipped(self):
        module = importlib.import_module("audit.placeholders")
        missing = os.path.join(self.tmp.name, "missing.md")
        book = mock.Mock()
        book.chapter_files.return_value = [missing]
        with (
            mock.patch.object(module._config, "current", return_value=book),
            mock.patch.object(module.write_checks, "template_phrases", return_value=()),
        ):
            self.assertEqual(module.scan(), [])


class VersionConsistencyEdgeTest(FixtureCase):
    def test_a_rendered_cover_without_a_version_line_returns_empty(self):
        module = importlib.import_module("audit.version_consistency")
        path = os.path.join(self.tmp.name, "merged.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("# title\n\nbody\n")
        with mock.patch.object(module._config, "merged_md", return_value=path):
            self.assertEqual(module.rendered_cover_line(), "")


class CheckArchitectureEdgeTest(FixtureCase):
    def test_a_config_value_naming_the_tree_prefix_is_reported(self):
        module = importlib.import_module("audit.check_architecture")
        with (
            mock.patch.object(module, "source_names", return_value=[]),
            mock.patch.object(module, "source_prefix", return_value="org.demo"),
            mock.patch.object(module._bookdecl, "book_vocabulary", return_value=()),
        ):
            problems = module._config_value_problems("org.demo.Thing")
        self.assertTrue(any("names the analysed tree" in item for item in problems))

    def test_an_unreadable_config_file_is_named(self):
        module = importlib.import_module("audit.check_architecture")
        with mock.patch.object(module._fsutil, "read_text", side_effect=OSError("denied")):
            problems = module.check_config("/tmp/x.json")
        self.assertTrue(any("cannot be read" in item for item in problems))

    def test_missing_source_suffixes_read_as_empty(self):
        module = importlib.import_module("audit.check_architecture")
        book = mock.Mock()
        book.source_suffixes.side_effect = module._config.ConfigError("bad")
        with mock.patch.object(module._config, "current", return_value=book):
            self.assertEqual(module.source_suffixes(), ())

    def test_malformed_source_text_yields_what_comments_it_can(self):
        module = importlib.import_module("audit.check_architecture")
        self.assertIsInstance(module.text_blocks("def broken(:\n"), list)
        self.assertIsInstance(module.text_blocks('"""unterminated\n'), list)

    def test_a_category_naming_an_unknown_step_is_reported(self):
        module = importlib.import_module("audit.check_architecture")
        fake = types.SimpleNamespace(
            STEPS=[("lint",)], CATEGORY_NAMES=("content",), steps_in=lambda _c: ["nope"]
        )
        with mock.patch.dict("sys.modules", {"make": fake}):
            problems = module._category_problems()
        self.assertTrue(any('unknown step "nope"' in item for item in problems))


class ContentContractEdgeTest(FixtureCase):
    def test_an_unreadable_folder_contributes_no_markdown(self):
        module = importlib.import_module("audit.content_contract")
        with mock.patch.object(module.os, "listdir", side_effect=OSError("denied")):
            self.assertEqual(module._markdown_in(self.tmp.name), [])

    def test_sources_walks_picture_marker_and_fence(self):
        module = importlib.import_module("audit.content_contract")
        lines = [
            "**图 1-1: 标题**",
            "",
            "![图 1-1](a.svg)",
            "",
            "<!-- ascii-fallback -->",
            "",
            "```text",
            "drawing",
            "```",
        ]
        caption = re.compile(r"\*\*图\s*([A-Z0-9]+-\d+):\s*(.*?)\*\*")
        fence = re.compile(r"^```")
        with (
            mock.patch.object(module, "chapters_in_order", return_value=["p.md"]),
            mock.patch.object(module._fsutil, "read_lines", return_value=lines),
            mock.patch.object(module._mdutil, "figure_shapes", return_value={"caption": caption}),
            mock.patch.object(module, "FENCE_RE", fence),
            mock.patch.object(module.figurenumbers, "split_id", return_value=(1, 1)),
        ):
            bodies = module.sources()
        self.assertEqual(bodies[("p.md", 1, 1)], "drawing")

    def test_an_appendix_caption_is_not_indexed_in_sources(self):
        module = importlib.import_module("audit.content_contract")
        caption = re.compile(r"\*\*图\s*([A-Z0-9]+-\d+):\s*(.*?)\*\*")
        with (
            mock.patch.object(module, "chapters_in_order", return_value=["p.md"]),
            mock.patch.object(module._fsutil, "read_lines", return_value=["**图 A-1: t**"]),
            mock.patch.object(module._mdutil, "figure_shapes", return_value={"caption": caption}),
            mock.patch.object(module.figurenumbers, "split_id", return_value=(-1, -1)),
        ):
            self.assertEqual(module.sources(), {})

    def test_source_problems_skips_a_lead_in_reference_line(self):
        module = importlib.import_module("audit.content_contract")
        ref = re.compile(r"图\s*([0-9]+-[0-9]+)")
        with (
            mock.patch.object(module, "reference_re", return_value=ref),
            mock.patch.object(module.figurenumbers, "split_id", return_value=(1, 1)),
        ):
            self.assertEqual(
                module.source_problems(
                    [("p.md", 1, 1, "t")], {("p.md", 1, 1): "如图 图 1-1 所示\nbody"}
                ),
                [],
            )

    def test_a_mistyped_figure_gap_falls_back(self):
        module = importlib.import_module("audit.content_contract")
        with mock.patch.object(
            module._config,
            "STYLE_POLICY",
            {"figures": {"source_max_gap": "bad"}},
        ):
            self.assertEqual(module.figure_gap(), 6)

    def test_a_figure_whose_caption_is_gone_is_skipped(self):
        module = importlib.import_module("audit.content_contract")
        with mock.patch.object(module._fsutil, "read_lines", return_value=["plain"]):
            self.assertEqual(module.detached_problems([("p.md", 1, 1, "t")], 5), [])

    def test_names_another_figure_false_when_either_side_has_no_number(self):
        module = importlib.import_module("audit.content_contract")
        self.assertFalse(module._names_another_figure("plain", "plain"))

    def test_render_names_the_lead_duplicate_and_the_clean_verdict(self):
        module = importlib.import_module("audit.content_contract")
        report = {
            "order": [],
            "chapter": [],
            "sources": [],
            "references": [],
            "reference_rises": [],
            "citation_rises": [],
            "lead_dup": [{"detail": "dup"}],
            "detached": [],
            "dangling": [],
            "uncited": [],
            "figures": 0,
            "accepted_references": {},
            "accepted_citations": {},
        }
        out = io.StringIO()
        with redirect_stdout(out):
            module.render(report)
        self.assertIn("LEAD_DUP", out.getvalue())

    def test_render_prints_the_clean_verdict_when_nothing_failed(self):
        module = importlib.import_module("audit.content_contract")
        report = {
            "order": [],
            "chapter": [],
            "sources": [],
            "references": [],
            "reference_rises": [],
            "citation_rises": [],
            "lead_dup": [],
            "detached": [],
            "dangling": [],
            "uncited": [],
            "figures": 0,
            "accepted_references": {},
            "accepted_citations": {},
        }
        out = io.StringIO()
        with redirect_stdout(out):
            module.render(report)
        self.assertIn("一致", out.getvalue())


class ContentDepthEdgeTest(FixtureCase):
    def test_a_mistyped_min_uses_falls_back(self):
        config = importlib.import_module("lib._config")
        module = importlib.import_module("audit.content_depth")
        with mock.patch.object(
            config, "STYLE_POLICY", {"content_depth": {"glossary_min_uses": "bad"}}
        ):
            importlib.reload(module)
            self.assertEqual(module.MIN_USES, 3)
        importlib.reload(module)

    def test_a_short_owner_name_is_ignored(self):
        module = importlib.import_module("audit.content_depth")
        with mock.patch.object(module, "chapter_text", return_value="text"):
            self.assertEqual(module.check_prerequisites("p.md", 1, {"AB": [5]}), [])

    def test_a_baseline_entry_loses_its_use_count(self):
        module = importlib.import_module("audit.content_depth")
        self.assertEqual(module._without_count("T used 3x"), "T used ·x")

    def test_block_comments_are_removed_from_code_lines(self):
        module = importlib.import_module("audit.content_depth")
        code = module._code_lines(["/* open", "still", "*/ x", "/* one */ y", "z"])
        self.assertEqual(len(code), 5)
        self.assertIn("", code)

    def test_statement_prefix_is_not_a_declaration(self):
        module = importlib.import_module("audit.content_depth")
        self.assertFalse(module._declares("return foo(", "foo"))

    def test_an_unclosed_body_has_no_close(self):
        module = importlib.import_module("audit.content_depth")
        self.assertIsNone(module._body_close(["x {"], 0))

    def test_a_declaration_without_a_body_ends_at_semicolon_or_eof(self):
        module = importlib.import_module("audit.content_depth")
        self.assertIsNone(module._declaration_body(["void x();"], 0))
        self.assertIsNone(module._declaration_body(["void x("], 0))

    def test_method_excerpt_with_nothing_shown_or_drifted(self):
        module = importlib.import_module("audit.content_depth")
        with (
            mock.patch.object(module, "_method_regions", return_value=[(0, 3)]),
            mock.patch.object(module, "_fragment_groups", return_value=[]),
        ):
            self.assertIsNone(module.check_method_excerpt("F.java", "m", [], ["a"]))
        with (
            mock.patch.object(module, "_method_regions", return_value=[(0, 3)]),
            mock.patch.object(module, "_fragment_groups", return_value=[["a"], ["b"]]),
            mock.patch.object(module._mdutil, "excerpt_fragment_end", side_effect=[0, None]),
        ):
            self.assertIn(
                "drifted",
                module.check_method_excerpt("F.java", "m", ["a", "...", "b"], ["a"]),
            )


class DiagramsEdgeTest(FixtureCase):
    def test_an_alt_containing_a_bracket_is_reported(self):
        module = importlib.import_module("audit.diagrams")
        path = os.path.join(self.tmp.name, "ch.md")
        with (
            mock.patch.object(module, "image_figures", return_value=[(path, 1)]),
            mock.patch.object(module._fsutil, "read_lines", return_value=["![a[b](x.svg)"]),
        ):
            problems = module.image_figure_problems()
        self.assertEqual(problems[0][2], "ALT_CHARSET")


class IndexXrefsEdgeTest(FixtureCase):
    def test_an_english_label_is_named_many_times(self):
        module = importlib.import_module("audit.index_xrefs")
        lines = ["see also: x"] * 25
        out = io.StringIO()
        with (
            mock.patch.object(module, "see_also_label", return_value="见下"),
            redirect_stdout(out),
        ):
            self.assertEqual(module._check_label(lines), 25)
        self.assertIn("and 5 more", out.getvalue())


class ProseQualityEdgeTest(FixtureCase):
    def test_a_mistyped_long_sentence_knob_falls_back(self):
        module = importlib.import_module("audit.prose_quality")
        config = importlib.import_module("lib._config")
        with mock.patch.dict(config.THRESHOLDS, {"long_sentence_chars": "bad"}):
            self.assertEqual(module.long_sentence_chars(), module.LONG_SENTENCE_CHARS)

    def test_a_ratchet_update_saves_the_record_and_returns_no_problems(self):
        module = importlib.import_module("audit.prose_quality")
        report = {"per_file": {"ch1.md": {"long_sentence_ratio": 0.1}}}
        with mock.patch.object(module._baseline, "save_at") as save:
            self.assertEqual(module.chapter_ratchet(report, update=True), [])
        save.assert_called_once()


class ReadabilityEdgeTest(FixtureCase):
    def test_a_block_without_diagram_markers_has_no_edge_alignment_reading(self):
        module = importlib.import_module("audit.readability")
        self.assertIsNone(module.check_edge_alignment(["plain"], 1, "x.md"))

    def test_an_item_without_the_alignment_marker_is_not_counted(self):
        module = importlib.import_module("audit.readability")
        self.assertEqual(module.edge_alignment_counts(["no marker here"]), {})


class StabilityEdgeTest(FixtureCase):
    def test_a_changing_artifact_is_left_out_and_an_io_error_is_skipped(self):
        module = importlib.import_module("audit.stability")
        moving: list[str] = []
        with (
            mock.patch.object(module.os, "listdir", return_value=["a.md", "b.md"]),
            mock.patch.object(module.os.path, "isfile", return_value=True),
            mock.patch.object(module, "_stamp", side_effect=[None, {"a": 1}, {"a": 2}]),
            mock.patch.object(module.metrics, "artifact", side_effect=OSError("gone")),
        ):
            module.measure(moving)
        self.assertEqual(moving, [])

    def test_git_being_absent_reads_as_no_answer(self):
        module = importlib.import_module("audit.stability")
        with mock.patch.object(module.subprocess, "run", side_effect=OSError("no git")):
            self.assertEqual(module._git("rev-parse"), "")


class StyleRulesEdgeTest(FixtureCase):
    def test_a_long_paragraph_and_a_file_finding_are_reported(self):
        module = importlib.import_module("audit.style_rules")
        with mock.patch.dict(module.RULES, {"max_paragraph_chars": 5}, clear=False):
            self.assertTrue(module._paragraph_findings(["123456"]))
        path = os.path.join(self.tmp.name, "ch.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("123456\n")
        with mock.patch.dict(module.RULES, {"max_paragraph_chars": 5}, clear=False):
            findings = module.check_file(path)
        self.assertTrue(any(item["kind"] == "PARA" for item in findings))


class StyleSchemaEdgeTest(FixtureCase):
    def test_a_non_numeric_value_is_none(self):
        module = importlib.import_module("audit.style_schema")
        self.assertIsNone(module._number("not a number"))

    def test_an_unreadable_packaged_default_is_skipped(self):
        module = importlib.import_module("audit.style_schema")
        with mock.patch.object(module._config, "default_path", return_value="/nope/file.json"):
            self.assertEqual(module._packaged_thresholds(), {})

    def test_the_config_merge_module_itself_is_skipped_by_the_fallback_check(self):
        module = importlib.import_module("audit.style_schema")
        root = os.path.join(self.tmp.name, "root")
        config_py = os.path.join(root, "src", "python", "lib", "_config.py")
        os.makedirs(os.path.dirname(config_py), exist_ok=True)
        with (
            mock.patch.object(module, "_packaged_thresholds", return_value={}),
            mock.patch.object(module._config, "TOOLCHAIN_ROOT", root),
            mock.patch.object(module._fsutil, "python_files", return_value=[config_py]),
        ):
            self.assertEqual(module._check_threshold_fallbacks({}), [])


class PlanCoverageEdgeTest(FixtureCase):
    def test_an_item_without_a_prerequisite_line_is_reported(self):
        module = importlib.import_module("audit.plan_coverage")
        problems = module._dependency_problems("", {"plan-1": {"body": "nothing"}})
        self.assertTrue(any("前置" in item for item in problems))

    def test_an_item_with_an_unknown_status_word_has_none(self):
        module = importlib.import_module("audit.plan_coverage")
        with mock.patch.object(module, "STATUS_RE", re.compile(r"\|?(x)\|?")):
            self.assertEqual(module._item_status("x"), "")

    def test_archived_plan_numbers_are_collected(self):
        module = importlib.import_module("audit.plan_coverage")
        folder = os.path.join(self.tmp.name, "archive")
        version_dir = os.path.join(folder, "v0.9")
        os.makedirs(version_dir)
        path = os.path.join(version_dir, "archived_plan.0.9.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("plan-42")
        self.assertIn("42", module.archived_plan_numbers(folder))

    def test_a_short_rf_row_is_skipped(self):
        module = importlib.import_module("audit.plan_coverage")
        docs = os.path.join(self.tmp.name, "docs")
        os.makedirs(os.path.join(docs, "managements"), exist_ok=True)
        path = os.path.join(docs, "managements", "review-findings.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("### H1\n| rf-1 |\n")
        self.assertEqual(module._ledger_status_problems(docs), [])


class TestRedundancyEdgeTest(FixtureCase):
    def test_ast_helpers_handle_non_matching_nodes(self):
        module = importlib.import_module("audit.test_redundancy")
        self.assertIsNone(module._int_literals(ast.Constant(1, None)))
        tuple_node = ast.parse("('a',)", mode="eval").body
        self.assertIsNone(module._int_literals(tuple_node))
        self.assertIsNone(module._accepted_codes(ast.Name("x")))
        self.assertEqual(module._asserted_text(ast.Constant(1, None)), "")

    def test_assert_equal_with_an_exit_code_and_integer_accepts_that_code(self):
        module = importlib.import_module("audit.test_redundancy")
        statement = ast.parse("self.assertEqual(exit_code, 2)").body[0]
        assert isinstance(statement, ast.Expr)
        self.assertEqual(module._accepted_codes(statement.value), {2})

    def test_assert_equal_with_the_exit_code_second_accepts_the_first(self):
        module = importlib.import_module("audit.test_redundancy")
        statement = ast.parse("self.assertEqual(2, exit_code)").body[0]
        assert isinstance(statement, ast.Expr)
        self.assertEqual(module._accepted_codes(statement.value), {2})

    def test_an_unreadable_suite_is_not_end_to_end(self):
        module = importlib.import_module("audit.test_redundancy")
        with mock.patch.object(module._fsutil, "read_text", side_effect=OSError("denied")):
            self.assertFalse(module._end_to_end("src/test/missing.py"))


class FigureFactsEdgeTest(FixtureCase):
    def test_a_basename_with_two_matches_is_not_guessed(self):
        module = importlib.import_module("audit.figure_facts")
        self.assertIsNone(module.locate("x/Foo.java", [], {"Foo.java": ["a", "b"]}))

    def test_an_untraced_source_is_named_unreadable(self):
        module = importlib.import_module("audit.figure_facts")
        path = os.path.join(self.tmp.name, "ch1.md")
        fig = {
            "figure": "1-1",
            "path": "ch1.md",
            "line": 1,
            "source": "Foo.java",
            "range": (1, 1),
            "rows": [],
        }
        with (
            mock.patch.object(module, "figures", return_value=[fig]),
            mock.patch.object(module, "file_index", return_value={}),
            mock.patch.object(module._config, "source_suffixes", return_value=()),
            mock.patch.object(module._fsutil, "read_text", return_value="x"),
        ):
            report = module.check([], [path])
        self.assertEqual(len(report["unreadable"]), 1)

    def test_report_lines_name_unrelated_new_and_unmarked_figures(self):
        module = importlib.import_module("audit.figure_facts")
        report = {
            "figures": 1,
            "traced": [{}],
            "untraced": [],
            "required": [],
            "unreadable": [],
            "unrelated": [{"figure": "1-1", "path": "ch1.md", "line": 1, "reason": "r"}],
            "accepted_ranges": {"ch1.md": 0},
            "accepted_figures": [],
            "range_rises": ["ch1.md"],
            "baseline_drift": "drift",
            "missing": [],
        }
        lines = module.report_lines(report, [{"path": "ch1.md"}], ["gone.md"])
        text = "\n".join(lines)
        self.assertIn("这轮新出现的多类型出处", text)
        self.assertIn("drift", text)
        self.assertIn("配置的章节不在手稿里", text)
        self.assertIn("未标出处", text)


class FigureMembersEdgeTest(FixtureCase):
    def test_a_sketch_is_recorded_and_skipped(self):
        module = importlib.import_module("audit.figure_members")
        path = os.path.join(self.tmp.name, "ch1.md")
        with (
            mock.patch.object(module._config, "manuscript_rel", return_value="ch1.md"),
            mock.patch.object(module._fsutil, "read_text", return_value="x"),
            mock.patch.object(
                module._mdfigures,
                "figure_blocks",
                return_value=[{"figure": "1-1", "body": ["x"]}],
            ),
            mock.patch.object(module._mdfigures, "conceptual_row", return_value="示意"),
        ):
            result = module.check([path], set())
        self.assertEqual(result.get("sketches"), {"1-1": "示意"})

    def test_a_wide_block_that_names_nothing_unknown_is_skipped(self):
        module = importlib.import_module("audit.figure_members")
        path = os.path.join(self.tmp.name, "ch1.md")
        with (
            mock.patch.object(module._config, "manuscript_rel", return_value="ch1.md"),
            mock.patch.object(module._fsutil, "read_text", return_value="x"),
            mock.patch.object(
                module._mdfigures,
                "figure_blocks",
                return_value=[{"figure": "1-1", "body": []}],
            ),
            mock.patch.object(module._mdfigures, "conceptual_row", return_value=None),
            mock.patch.object(module._mdfigures, "wide_names", return_value=set()),
            mock.patch.object(module, "prefix_cuts", return_value=set()),
        ):
            report = module.wide_check([path], set())
        self.assertEqual(report["rows"], [])

    def test_a_json_wide_update_names_the_baseline(self):
        module = importlib.import_module("audit.figure_members")
        args = types.SimpleNamespace(update_baseline=True, json=True, gate=False)
        out = io.StringIO()
        with (
            mock.patch.object(module, "wide_check", return_value={"files": {}, "rows": []}),
            mock.patch.object(module, "save_wide", return_value="base.json"),
            redirect_stdout(out),
        ):
            self.assertEqual(module._main_wide(args, [], set()), 0)
        self.assertIn("base.json", out.getvalue())

    def test_gate_and_update_baseline_together_are_a_usage_error(self):
        module = importlib.import_module("audit.figure_members")
        args = types.SimpleNamespace(gate=True, update_baseline=True, wide=True)
        self.assertIn("不能同时给", module._usage_error(args) or "")


class OrderDependenceEdgeTest(FixtureCase):
    def test_listing_failure_and_pytest_failure_become_system_exit(self):
        module = importlib.import_module("audit.order_dependence")
        with mock.patch.object(module.os, "listdir", side_effect=OSError("denied")):
            with self.assertRaises(SystemExit):
                module.collect_pytest(False)
        with (
            mock.patch.object(module.os, "listdir", return_value=["test_a.py"]),
            mock.patch.object(module.subprocess, "run", side_effect=OSError("no pytest")),
        ):
            with self.assertRaises(SystemExit):
                module.collect_pytest(False)

    def test_junit_outcomes_name_failure_error_and_skip(self):
        module = importlib.import_module("audit.order_dependence")
        path = os.path.join(self.tmp.name, "junit.xml")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(
                '<testsuite><testcase name="a"><failure/></testcase>'
                '<testcase name="b"><error/></testcase>'
                '<testcase name="c"><skipped/></testcase>'
                '<testcase name="d"/></testsuite>'
            )
        outcomes = module._outcomes_from_junit(path)
        self.assertEqual(sorted(outcomes.values()), ["error", "fail", "ok", "skip"])
        self.assertEqual(len(outcomes), 4)

    def test_bisect_reverse_sorts_the_pool_from_the_end(self):
        module = importlib.import_module("audit.order_dependence")
        with mock.patch.object(
            module, "run_prefix", side_effect=lambda prefix, _t: "ok" if not prefix else "fail"
        ):
            result = module.bisect("target", pool=["b", "target", "a"], reverse=True)
        self.assertIn("ok", result)

    def test_both_orders_raises_the_first_failure(self):
        module = importlib.import_module("audit.order_dependence")
        with mock.patch.object(module, "collect_pytest", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                module.both_orders()


class StructureEdgeTest(FixtureCase):
    def test_count_lines_and_missing_merge(self):
        source_path = os.path.join(
            os.path.dirname(_fixture.TOOLS_DIR), "python", "audit", "structure.py"
        )
        with open(source_path, encoding="utf-8") as handle:
            source = handle.read().split("script_dir =")[0]
        namespace: dict[str, Any] = {"__name__": "audit_structure_probe", "__file__": source_path}
        exec(compile(source, "structure.py", "exec"), namespace)
        namespace["safe_lines"] = lambda path: namespace["_fsutil"].read_lines_raw(path)
        path = os.path.join(self.tmp.name, "x.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("a\nb\n")
        count_lines = namespace["_count_lines"]
        lags = namespace["merged_lags_sources"]
        self.assertEqual(count_lines(path), 2)
        self.assertFalse(lags(os.path.join(self.tmp.name, "missing"), [path]))


class PdfPartScaleEdgeTest(FixtureCase):
    def test_chapters_skip_missing_files(self):
        module = importlib.import_module("audit.pdf_part_scale")
        with mock.patch.object(module._config, "chapter_names", return_value=["missing"]):
            self.assertEqual(module.chapters(), ({}, {}))

    def test_an_unreadable_packaged_floor_is_loud(self):
        module = importlib.import_module("audit.pdf_part_scale")
        with mock.patch.object(module._config, "default_path", return_value="/nope/base.json"):
            self.assertEqual(module._packaged_floor(), 1.0)

    def test_readings_skip_undescribed_editions_and_bad_parts(self):
        module = importlib.import_module("audit.pdf_part_scale")
        stages = importlib.import_module("lib._stages")
        measured = {
            "book.pdf": {
                "parts": [
                    "not-a-dict",
                    {"measured_from": "other", "scale": 0.5},
                    {"measured_from": stages.MEASURED_FROM, "scale": True},
                    {"measured_from": stages.MEASURED_FROM, "scale": 0.8, "name": "n"},
                ]
            }
        }
        with (
            mock.patch.object(module, "chapters", return_value=({}, {})),
            mock.patch.object(module._stages, "_describes", return_value=True),
            mock.patch.object(module._stages, "MEASURED_FROM", stages.MEASURED_FROM),
        ):
            rows, undescribed, ambiguous = module.readings(measured)
        self.assertEqual((len(rows), undescribed, ambiguous), (1, [], []))

    def test_accepted_scales_ignore_non_objects_and_bad_worst(self):
        module = importlib.import_module("audit.pdf_part_scale")
        with mock.patch.object(module._baseline, "load_raw", return_value={"files": "bad"}):
            self.assertEqual(module.accepted_scales(), {})
        with mock.patch.object(
            module._baseline,
            "load_raw",
            return_value={"files": {"a": "bad", "b": {"worst": "bad"}}},
        ):
            self.assertEqual(module.accepted_scales(), {})

    def test_chapter_blocks_read_fences_and_tables(self):
        module = importlib.import_module("audit.pdf_part_scale")
        blocks = module.chapter_blocks("```text\nabc\n```\n| a | b |\n| --- | --- |\n| 1 | 2 |\n")
        kinds = [kind for kind, _lines in blocks]
        self.assertIn("清单", kinds)
        self.assertIn("表格", kinds)

    def test_block_size_of_a_listing_uses_the_code_size(self):
        module = importlib.import_module("audit.pdf_part_scale")
        sheet = mock.Mock()
        sheet.print_code_px.return_value = 8.0
        config = importlib.import_module("lib._config")
        with mock.patch.dict(config.THRESHOLDS, {"ascii_max_cols": 80}):
            self.assertEqual(module._block_size(sheet, module.LISTING_KIND), 8.0)

    def test_wide_blocks_skip_missing_empty_and_fitting_blocks(self):
        module = importlib.import_module("audit.pdf_part_scale")
        with mock.patch.object(module._config, "manuscript", return_value="/nope/ch.md"):
            self.assertEqual(module.wide_blocks("ch"), [])
        path = os.path.join(self.tmp.name, "ch.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("x")
        sheet = mock.Mock()
        sheet.print_column.return_value = 100
        sheet.print_code_min_px = 7
        sheet.print_text_em.return_value = 1
        sheet.print_text_fit_overflows.return_value = False
        with (
            mock.patch.object(module._config, "manuscript", return_value=path),
            mock.patch.object(module, "_print_layout", return_value=sheet),
            mock.patch.object(
                module,
                "chapter_blocks",
                return_value=[(module.LISTING_KIND, []), (module.LISTING_KIND, ["abc"])],
            ),
        ):
            self.assertEqual(module.wide_blocks("ch"), [])

    def test_report_lines_name_tighten_stale_refusals_and_written_baseline(self):
        module = importlib.import_module("audit.pdf_part_scale")
        report = {
            "editions": ["book.pdf"],
            "parts": [{"name": "p"}],
            "floor": 0.8,
            "accepted": {"ch": {"worst": 0.7}},
            "falls": [],
            "blocks": [
                {"note": "note", "part": "p", "scale": 0.5, "edition": "book.pdf", "overflows": []},
                {
                    "note": "",
                    "part": "p",
                    "scale": 0.5,
                    "edition": "book.pdf",
                    "overflows": [{"kind": "listing", "line": "l", "ratio": 1.5}],
                },
            ],
            "tighten": ["tight"],
            "undescribed": [],
            "stale": ["stale"],
            "unplaced": [],
            "ambiguous": [],
            "pages": [],
            "refusals": ["refused"],
            "files": {"ch": {}},
        }
        lines = module.report_lines(report, written="base.json")
        text = "\n".join(lines)
        self.assertIn("可收紧", text)
        self.assertIn("存量已不再缩", text)
        self.assertIn("未写入基线", text)
        self.assertIn("已写入基线", text)

    def test_a_relative_path_outside_the_book_is_shown_as_it_is(self):
        module = importlib.import_module("audit.pdf_part_scale")
        with mock.patch.object(module.os.path, "relpath", side_effect=OSError("outside")):
            self.assertEqual(module._relative("/outside/x.json"), "/outside/x.json")


class ReadabilityReportEdgeTest(FixtureCase):
    def test_an_eased_block_baseline_is_printed_for_tightening(self):
        module = importlib.import_module("audit.readability")
        box = mock.Mock()
        box.counts = {}
        box.accepted = {}
        box.risen.return_value = {}
        box.shrunk.return_value = {}
        align = mock.Mock()
        align.counts = {}
        align.accepted = {}
        align.risen.return_value = {}
        align.shrunk.return_value = {}
        out = io.StringIO()
        with (
            mock.patch.object(module, "readings", []),
            mock.patch.object(module, "block_counts", {"ch1.md": 0}),
            mock.patch.object(module, "load_block_baseline", return_value={"ch1.md": 2}),
            redirect_stdout(out),
        ):
            module._report([], [], False, box, align)
        self.assertIn("rerun with --update-baseline", out.getvalue())


class BranchEdgeAuditTest(FixtureCase):
    def test_source_names_skips_a_root_with_no_named_part(self):
        module = importlib.import_module("audit.check_architecture")
        with mock.patch.object(
            module._config,
            "source_roots",
            return_value=[{"path": "."}, {"path": "src/pkg"}],
        ):
            self.assertEqual(module.source_names(), ("src",))

    def test_duplicate_patterns_ignores_two_copies_in_one_file(self):
        module = importlib.import_module("audit.check_architecture")
        path = os.path.join(self.tmp.name, "one.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('import re\nre.compile("abc")\nre.compile("abc")\n')
        self.assertEqual(module.duplicate_patterns([path]), [])

    def test_sources_without_a_marker_and_with_an_empty_fence(self):
        module = importlib.import_module("audit.content_contract")
        caption = re.compile(r"\*\*图\s*([A-Z0-9]+-\d+):\s*(.*?)\*\*")
        fence = re.compile(r"^```")
        lines = [
            "**图 1-1: t**",
            "",
            "![图 1-1](a.svg)",
            "",
            "```text",
        ]
        with (
            mock.patch.object(module, "chapters_in_order", return_value=["p.md"]),
            mock.patch.object(module._fsutil, "read_lines", return_value=lines),
            mock.patch.object(module._mdutil, "figure_shapes", return_value={"caption": caption}),
            mock.patch.object(module, "FENCE_RE", fence),
            mock.patch.object(module.figurenumbers, "split_id", return_value=(1, 1)),
        ):
            bodies = module.sources()
        self.assertEqual(bodies[("p.md", 1, 1)], "")

    def test_source_problems_accepts_a_body_citing_only_itself(self):
        module = importlib.import_module("audit.content_contract")
        ref = re.compile(r"图\s*([0-9]+-[0-9]+)")
        with (
            mock.patch.object(module, "reference_re", return_value=ref),
            mock.patch.object(module.figurenumbers, "split_id", return_value=(1, 1)),
        ):
            self.assertEqual(
                module.source_problems(
                    [("p.md", 1, 1, "t")], {("p.md", 1, 1): "图 1-1\n图 1-1 图 1-1"}
                ),
                [],
            )

    def test_nested_braces_and_missing_bodies_are_handled(self):
        module = importlib.import_module("audit.content_depth")
        self.assertEqual(module._body_close(["void x() {", "if (a) {", "}", "}"], 0), 3)
        self.assertEqual(module._method_regions(["void m("], "m"), [])
        self.assertEqual(module._fragment_groups(["..."]), [])
        self.assertEqual(module._fragment_groups(["...", "x"]), [["x"]])

    def test_suite_counts_with_a_file_missing_its_tags(self):
        module = importlib.import_module("audit.coverage_report")
        path = os.path.join(self.tmp.name, "test_probe.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('X = "none"\n')
        with mock.patch.object(module.glob, "glob", return_value=[path]):
            counts = module._suite_counts()
        self.assertEqual(counts["layer"], {})

    def test_an_archived_plan_table_for_another_version_is_ignored(self):
        module = importlib.import_module("audit.doc_archive")
        docs = os.path.join(self.tmp.name, "docs")
        os.makedirs(os.path.join(docs, "managements"), exist_ok=True)
        with open(os.path.join(docs, "managements", "plan.md"), "w", encoding="utf-8") as handle:
            handle.write("### 本版本已完成（v1.0）\n")
        with mock.patch.object(module, "live_versions", return_value=[]):
            self.assertEqual(module._ledger_problems("plan", docs, []), [])

    def test_a_non_markdown_plan_file_is_not_flagged_as_markdown(self):
        module = importlib.import_module("audit.doc_drift")
        topic = os.path.join(self.tmp.name, "topic")
        os.makedirs(topic)
        with open(os.path.join(topic, "plan.md"), "w", encoding="utf-8") as handle:
            handle.write("x")
        with open(os.path.join(topic, "design"), "w", encoding="utf-8") as handle:
            handle.write("x")
        self.assertEqual(module._plan_topic_findings(topic, "x"), [])

    def test_locate_tries_the_next_root_after_a_miss(self):
        module = importlib.import_module("audit.figure_facts")
        first = os.path.join(self.tmp.name, "r1")
        second = os.path.join(self.tmp.name, "r2")
        os.makedirs(first)
        os.makedirs(second)
        target = os.path.join(second, "Foo.java")
        with open(target, "w", encoding="utf-8") as handle:
            handle.write("class Foo {}")
        self.assertEqual(module.locate("Foo.java", [first, second], {}), target)

    def test_empty_manuscripts_and_empty_wide_blocks(self):
        module = importlib.import_module("audit.figure_members")
        self.assertEqual(module.check([], set()).get("rows"), [])
        path_only = os.path.join(self.tmp.name, "ch1.md")
        with (
            mock.patch.object(module._config, "manuscript_rel", return_value="ch2.md"),
            mock.patch.object(module._fsutil, "read_text", return_value="x"),
            mock.patch.object(module._mdfigures, "figure_blocks", return_value=[]),
        ):
            self.assertEqual(module.check([path_only], set())["chapters"], {})
        path = os.path.join(self.tmp.name, "ch1.md")
        with (
            mock.patch.object(module._config, "manuscript_rel", return_value="ch1.md"),
            mock.patch.object(module._fsutil, "read_text", return_value="x"),
            mock.patch.object(module._mdfigures, "figure_blocks", return_value=[]),
        ):
            self.assertEqual(module.wide_check([path], set())["rows"], [])

    def test_one_stale_english_index_label_is_reported(self):
        module = importlib.import_module("audit.index_xrefs")
        out = io.StringIO()
        with (
            mock.patch.object(module, "see_also_label", return_value="见下"),
            redirect_stdout(out),
        ):
            self.assertEqual(module._check_label(["see also: x"]), 1)
        self.assertNotIn("more", out.getvalue())

    def test_an_unknown_junit_child_is_ignored(self):
        module = importlib.import_module("audit.order_dependence")
        path = os.path.join(self.tmp.name, "junit.xml")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('<testsuite><testcase name="e"><system-out/></testcase></testsuite>')
        outcomes = module._outcomes_from_junit(path)
        self.assertEqual(len(outcomes), 1)

    def test_chapters_read_non_h1_headings_and_part_blocks_cache_a_file(self):
        module = importlib.import_module("audit.pdf_part_scale")
        path = os.path.join(self.tmp.name, "ch.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("# 标题\n## 小节\n")
        with (
            mock.patch.object(module._config, "chapter_names", return_value=["ch.md"]),
            mock.patch.object(module._config, "manuscript", return_value=path),
        ):
            titles, _ambiguous = module.chapters()
        self.assertEqual(titles, {"标题": "ch.md"})
        rows = [
            {"edition": "book.pdf", "part": "p1", "file": "ch.md", "scale": 0.5},
            {"edition": "book.pdf", "part": "p2", "file": "ch.md", "scale": 0.6},
        ]
        with mock.patch.object(module, "wide_blocks", return_value=[]):
            self.assertEqual(len(module.part_blocks(rows, 0.8)), 2)

    def test_a_changing_artifact_with_no_moving_list_is_dropped(self):
        module = importlib.import_module("audit.stability")
        with (
            mock.patch.object(module.os, "listdir", return_value=["a.md"]),
            mock.patch.object(module.os.path, "isfile", return_value=True),
            mock.patch.object(module, "_stamp", side_effect=[{"a": 1}, {"a": 2}]),
            mock.patch.object(module.metrics, "artifact", return_value={}),
        ):
            self.assertEqual(module.measure(), {})

    def test_loose_candidate_with_multiple_codes_not_containing_zero(self):
        module = importlib.import_module("audit.test_redundancy")
        path = os.path.join(self.tmp.name, "test_probe.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(
                "import unittest\nclass T(unittest.TestCase):\n"
                "    def test_x(self):\n        self.assertIn(code, (1, 2))\n"
            )
        with (
            mock.patch.object(module, "test_files", return_value=[path]),
            mock.patch.object(module._fsutil, "read_text", return_value=open(path).read()),
        ):
            self.assertEqual(module.loose_candidates(), [])

    def test_an_existing_suite_file_is_checked_for_end_to_end_markers(self):
        module = importlib.import_module("audit.test_redundancy")
        path = os.path.join(self.tmp.name, "test_probe.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("x")
        with mock.patch.object(module._fsutil, "read_text", return_value=""):
            self.assertFalse(module._end_to_end(path))


class RemainingBranchAuditTest(FixtureCase):
    def test_a_short_unfenced_sample_is_not_a_block(self):
        module = importlib.import_module("audit.unfenced_samples")
        self.assertEqual(module.blocks(["key=value"]), [])

    def test_code_paths_without_an_index_route_keeps_only_api_paths(self):
        module = importlib.import_module("audit.web_routes")
        source = 'if self.path == "/api/x": pass'
        with mock.patch.object(module._fsutil, "read_text", return_value=source):
            self.assertEqual(module.code_paths(), {"/api/x"})


if __name__ == "__main__":
    unittest.main()
