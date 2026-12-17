#!/usr/bin/env python3
"""Edge branches of the shared library: error paths, malformed input and fallbacks."""

from __future__ import annotations

import importlib
import io
import json
import os
import subprocess
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()


class FixtureCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.previous = _fixture._active_config()
        self.addCleanup(_fixture._restore_config, self.previous)
        _fixture.refresh_config(self.root)


class BaselineEdgeTest(FixtureCase):
    def test_a_mistyped_drift_knob_falls_back_to_twenty(self):
        baseline = importlib.import_module("lib._baseline")
        config = importlib.import_module("lib._config")
        with mock.patch.dict(config.THRESHOLDS, {"baseline_drift_pct": "bad"}):
            self.assertEqual(baseline.drift_pct(), 20.0)


class BookdeclEdgeTest(FixtureCase):
    def test_an_unreadable_manuscript_file_is_skipped(self):
        bookdecl = importlib.import_module("lib._bookdecl")
        folder = os.path.join(self.tmp.name, "ms")
        os.makedirs(folder)
        with open(os.path.join(folder, "a.md"), "w", encoding="utf-8") as handle:
            handle.write("# x\n")
        with mock.patch.object(
            bookdecl._fsutil, "read_text", side_effect=bookdecl._errors.ToolError("denied")
        ):
            self.assertEqual(bookdecl.manuscript_figure_ids(folder), frozenset())


class CompareEdgeTest(FixtureCase):
    def test_a_non_json_between_prints_the_table(self):
        compare = importlib.import_module("lib._compare")
        module = mock.Mock()
        module.batch_table.return_value = "table text"
        args = types.SimpleNamespace(json=False, between=("a", "b"))
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(compare._between(module, args), 0)
        self.assertIn("table text", out.getvalue())


class ConfigEdgeTest(FixtureCase):
    def test_a_named_root_skips_an_empty_tree_and_names_the_missing_book(self):
        config = importlib.import_module("lib._config")
        with (
            mock.patch.object(config, "find_book_root", return_value=None),
            mock.patch.object(config, "checkout_root", return_value=self.root),
        ):
            with self.assertRaises(config.ConfigError):
                config._named_root("missing-book", self.root)

    def test_resolve_book_root_uses_the_unique_book_of_a_container(self):
        config = importlib.import_module("lib._config")
        unique = os.path.join(self.tmp.name, "books", "one")
        with (
            mock.patch.dict(os.environ, {}, clear=False),
            mock.patch.object(config, "_IMPORT_ROOT", ""),
            mock.patch.object(
                config, "find_book_root", return_value=os.path.join(self.tmp.name, "books")
            ),
            mock.patch.object(
                config, "checkout_root", return_value=os.path.join(self.tmp.name, "books")
            ),
            mock.patch.object(config, "config_file_of", return_value=False),
            mock.patch.object(config, "container_books", return_value=[unique]),
            mock.patch.object(config, "unique_book", return_value=unique),
        ):
            os.environ.pop("BOOK_ROOT", None)
            self.assertEqual(config.resolve_book_root(), unique)


class ConfigSchemaEdgeTest(FixtureCase):
    def test_an_unreadable_registry_is_a_config_error(self):
        schema = importlib.import_module("lib._config_schema")
        with mock.patch.object(schema._fsutil, "read_text", side_effect=OSError("denied")):
            with self.assertRaises(schema._config.ConfigError):
                schema.schema()

    def test_an_unparsable_config_file_is_a_config_error(self):
        schema = importlib.import_module("lib._config_schema")
        path = os.path.join(self.tmp.name, "bad.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{bad")
        with mock.patch.object(schema._config, "config_path", return_value=path):
            with self.assertRaises(schema._config.ConfigError):
                schema.load("base.json")


class CoverageEdgeTest(FixtureCase):
    def test_a_name_no_tree_holds_keeps_its_forward_slashes(self):
        coverage = importlib.import_module("lib._coverage")
        self.assertEqual(coverage.source_key("no/such/file.py"), "no/such/file.py")

    def test_an_unreadable_baseline_records_nothing(self):
        coverage = importlib.import_module("lib._coverage")
        path = os.path.join(self.tmp.name, "coverage.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{}")
        with (
            mock.patch.object(coverage, "coverage_baseline_path", return_value=path),
            mock.patch.object(coverage._fsutil, "load_json", side_effect=OSError("rot")),
        ):
            self.assertEqual(coverage.recorded_files(), set())


class FactsEdgeTest(FixtureCase):
    def test_measurements_that_are_not_an_object_are_ignored(self):
        facts = importlib.import_module("lib._facts")
        path = os.path.join(self.tmp.name, "measurements.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump([1, 2], handle)
        with mock.patch.object(facts, "measurements_path", return_value=path):
            self.assertEqual(facts.measurement_facts(), {})


class FsutilEdgeTest(FixtureCase):
    def test_writing_a_production_book_directory_or_scratch_is_refused(self):
        fsutil = importlib.import_module("lib._fsutil")
        with mock.patch.dict(os.environ, {"BOOK_TEST_GUARD": self.tmp.name}):
            for rel in (("books", "one"), ("books", "one", "tmp", "x"), ("data", "tmp", "x")):
                with self.subTest(rel=rel):
                    with self.assertRaises(RuntimeError):
                        fsutil._guard_write(os.path.join(self.tmp.name, *rel))

    def test_pruning_skips_a_blocked_directory_and_an_unreadable_entry(self):
        fsutil = importlib.import_module("lib._fsutil")
        root = os.path.join(self.tmp.name, "scratch")
        blocked = os.path.join(root, "blocked")
        os.makedirs(blocked)
        with (
            mock.patch.object(
                fsutil.os, "walk", return_value=[(blocked, [], ["a"]), (root, [], ["gone"])]
            ),
            mock.patch.object(fsutil, "_outside", side_effect=lambda path, _b: path != blocked),
            mock.patch.object(fsutil.os.path, "islink", return_value=False),
            mock.patch.object(fsutil.os.path, "isdir", return_value=True),
            mock.patch.object(fsutil.os, "lstat", side_effect=OSError("gone")),
        ):
            counts = fsutil.prune_scratch((root,), cutoff=1.0)
        self.assertEqual(counts, {"files": 0, "dirs": 0, "bytes": 0})

    def test_a_directory_that_cannot_be_listed_stops_the_walk_up(self):
        fsutil = importlib.import_module("lib._fsutil")
        root = os.path.join(self.tmp.name, "root")
        child = os.path.join(root, "child")
        os.makedirs(child)
        with mock.patch.object(fsutil.os, "listdir", side_effect=OSError("denied")):
            self.assertEqual(fsutil._drop_emptied({child}, root, ()), 0)


class LlmEdgeTest(FixtureCase):
    def test_a_read_only_tree_keeps_reading_the_legacy_usage_log(self):
        llm = importlib.import_module("lib._llm")
        legacy = os.path.join(self.root, "logs", "llm-usage.jsonl")
        os.makedirs(os.path.dirname(legacy), exist_ok=True)
        with open(legacy, "w", encoding="utf-8") as handle:
            handle.write("{}\n")
        state = os.path.join(self.root, "data", "state", "llm-usage.jsonl")
        if os.path.exists(state):
            os.remove(state)
        with mock.patch.object(llm._fsutil, "ensure_dir", side_effect=OSError("ro")):
            self.assertEqual(llm.usage_log(), legacy)


class LlmContractEdgeTest(FixtureCase):
    def test_a_single_string_fact_is_one_reference(self):
        contract = importlib.import_module("lib._llm_contract")
        self.assertEqual(contract.fact_references({"symbols": " A.b "}), ["A.b"])


class LogEdgeTest(FixtureCase):
    def test_a_broken_layout_reads_as_not_book_scoped(self):
        log = importlib.import_module("lib._log")
        books = importlib.import_module("lib._books")
        with mock.patch.object(
            books, "container_books", side_effect=log._config.ConfigError("no books")
        ):
            self.assertFalse(log._book_scoped(self.root))

    def test_a_book_that_will_not_load_skips_the_scope_warning(self):
        log = importlib.import_module("lib._log")
        with mock.patch.object(
            log._config, "current", side_effect=log._config.ConfigError("no book")
        ):
            self.assertIsNone(log._warn_if_book_scoped(self.root))


class MdtableEdgeTest(FixtureCase):
    def test_a_band_that_cannot_hold_a_hundred_spreads_evenly(self):
        mdtable = importlib.import_module("lib._mdtable")
        with (
            mock.patch.object(mdtable, "_capped_to", return_value=[10.0, 10.0]),
            mock.patch.object(mdtable, "_raise_to_floor", return_value=None),
        ):
            shares = mdtable.column_shares([["a"], ["b"]], 8.0, 45.0)
        self.assertEqual(len(shares), 2)


class ParallelEdgeTest(FixtureCase):
    def test_an_affinity_error_falls_back_to_the_total(self):
        parallel = importlib.import_module("lib._parallel")
        with (
            mock.patch.object(parallel.os, "sched_getaffinity", side_effect=OSError("no")),
            mock.patch.object(parallel.os, "cpu_count", return_value=3),
        ):
            self.assertEqual(parallel.usable_cpus(), 3)


class PathsEdgeTest(FixtureCase):
    def make_plan(self, cfg):
        paths = importlib.import_module("lib._paths")
        plan = paths.PathPlan()
        plan.root = self.root
        plan.tree_root = self.root
        plan.cfg = cfg
        return plan

    def test_a_required_path_missing_is_refused(self):
        plan = self.make_plan({"paths": {}})
        paths = importlib.import_module("lib._paths")
        with self.assertRaises(paths.PathError):
            plan._path("manuscript")

    def test_a_tree_path_with_no_default_is_refused(self):
        plan = self.make_plan({"paths": {}})
        paths = importlib.import_module("lib._paths")
        with self.assertRaises(paths.PathError):
            plan._tree_rel("docs")

    def test_a_tree_path_accepts_an_absolute_path(self):
        target = os.path.join(self.root, "docs")
        os.makedirs(target, exist_ok=True)
        plan = self.make_plan({"paths": {"docs": target}})
        self.assertEqual(plan._tree_rel("docs"), os.path.normpath(target))


class ProcEdgeTest(FixtureCase):
    def test_a_windows_timeout_kills_the_direct_child(self):
        proc = importlib.import_module("lib._proc")
        child = mock.Mock(pid=1, returncode=0)
        child.communicate.side_effect = [subprocess.TimeoutExpired("x", 1), ("", "")]
        with (
            mock.patch.object(proc, "_spawn", return_value=child),
            mock.patch.object(proc, "windows", return_value=True),
        ):
            with self.assertRaises(subprocess.TimeoutExpired):
                proc.run_in_own_group(["x"], timeout=1)
        child.kill.assert_called_once()


class SourceStateEdgeTest(FixtureCase):
    def test_a_record_whose_mtime_fails_has_no_date(self):
        state = importlib.import_module("lib._source_state")
        folder = os.path.join(self.tmp.name, "tree")
        os.makedirs(folder)
        state._UPDATED.pop(folder, None)
        with mock.patch.object(state.os.path, "getmtime", side_effect=OSError("no stat")):
            self.assertEqual(state.updated_at(folder), "")


class ArchiveEdgeTest(FixtureCase):
    def test_an_unreadable_archive_lists_no_kinds(self):
        archive = importlib.import_module("lib._archive")
        import datetime

        with mock.patch.object(archive.os, "listdir", side_effect=OSError("denied")):
            record = archive.entry(datetime.date(2026, 1, 1), self.root)
        self.assertEqual(record["kinds"], [])

    def test_a_file_in_trash_is_not_an_entry(self):
        archive = importlib.import_module("lib._archive")
        base = os.path.join(self.root, "archive")
        trash = archive.trash_root(base)
        os.makedirs(trash, exist_ok=True)
        with open(os.path.join(trash, "loose.file"), "w", encoding="utf-8") as handle:
            handle.write("x")
        self.assertEqual(archive.trash_entries(base), [])

    def test_a_failed_restore_names_the_entry(self):
        archive = importlib.import_module("lib._archive")
        base = os.path.join(self.root, "archive")
        name = "2026-01-01-20260101-000000"
        os.makedirs(os.path.join(archive.trash_root(base), name))
        with mock.patch.object(archive.os, "rename", side_effect=OSError("denied")):
            with self.assertRaises(OSError):
                archive.restore(name, base)

    def test_a_failed_trash_removal_names_the_directory(self):
        archive = importlib.import_module("lib._archive")
        base = os.path.join(self.root, "archive")
        name = "2026-01-01-20260101-000000"
        os.makedirs(os.path.join(archive.trash_root(base), name))
        with mock.patch.object(archive.shutil, "rmtree", side_effect=OSError("denied")):
            with self.assertRaises(OSError):
                archive.empty_trash(base)

    def test_to_trash_refuses_a_path_outside_the_archive(self):
        archive = importlib.import_module("lib._archive")
        with mock.patch.object(archive, "find", return_value={"path": "/elsewhere/2026-01-01"}):
            with self.assertRaises(ValueError):
                archive.to_trash("2026-01-01", os.path.join(self.root, "archive"))

    def test_a_failed_move_to_trash_names_the_date(self):
        archive = importlib.import_module("lib._archive")
        base = os.path.join(self.root, "archive")
        day = os.path.join(base, "2026-01-01")
        os.makedirs(day)
        with mock.patch.object(archive.os, "rename", side_effect=OSError("denied")):
            with self.assertRaises(OSError):
                archive.to_trash("2026-01-01", base)


class MdfiguresEdgeTest(FixtureCase):
    def test_owned_below_reports_a_missing_closing_fence(self):
        figures = importlib.import_module("lib._mdfigures")
        found, reason = figures._owned_below(["caption", "```text", "x"], 0)
        self.assertIsNone(found)
        self.assertIn(reason, ("no-fence", "code-fence"))

    def test_a_fence_with_no_opening_above_is_none(self):
        figures = importlib.import_module("lib._mdfigures")
        self.assertIsNone(figures._fence_open_above(["```text"], 0))

    def test_claiming_a_fence_without_an_end_reports_no_fence(self):
        figures = importlib.import_module("lib._mdfigures")
        found, reason = figures._claim_above(["```text"], 0, 0)
        self.assertIsNone(found)
        self.assertEqual(reason, "no-fence")

    def test_rendered_body_keeps_a_structural_drawing_that_covers_the_text(self):
        figures = importlib.import_module("lib._mdfigures")
        with (
            mock.patch.object(figures.svgfigures, "structural_from_text", return_value="S"),
            mock.patch.object(figures.svgfigures, "text_coverage", return_value=1.0),
        ):
            self.assertEqual(figures.rendered_body("x"), "S")

    def test_asserted_names_reads_members_inside_code_spans(self):
        figures = importlib.import_module("lib._mdfigures")
        names = figures.asserted_names(["`someLongMember`"])
        self.assertIn("someLongMember", names)

    def test_image_form_stops_probing_at_the_next_caption(self):
        figures = importlib.import_module("lib._mdfigures")
        text = "![图 1-1 数据流](a.svg)\n**图 1-2: B**\n"
        out, counts = figures.apply_diagram_form(text, "image")
        self.assertEqual(counts["images"], 1)
        self.assertIn("![图 1-1 数据流]", out)

    def test_a_mistyped_column_budget_falls_back(self):
        figures = importlib.import_module("lib._mdfigures")
        config = importlib.import_module("lib._config")
        with mock.patch.dict(config.THRESHOLDS, {"ascii_max_cols": "bad"}):
            self.assertEqual(figures.column_budget(), 100)

    def test_sketch_tag_shortens_an_overlong_title_to_an_ellipsis(self):
        figures = importlib.import_module("lib._mdfigures")
        tag = figures.sketch_tag("x" * 200, 10)
        self.assertIn(figures.ELLIPSIS, tag)

    def test_figure_rows_trims_blank_edges_and_returns_without_a_chapter(self):
        figures = importlib.import_module("lib._mdfigures")
        rows = figures.figure_rows(
            ["**图 1-1: 标题**"], 0, 0, ["", "A", "  ", "省略：无"], spans_types=True, chapter=""
        )
        self.assertEqual(rows[1], "A")
        self.assertFalse(rows[0].strip() == "")


class MdutilEdgeTest(FixtureCase):
    def test_unloadable_figure_pack_reads_as_empty(self):
        mdutil = importlib.import_module("lib._mdutil")
        with mock.patch.object(mdutil, "_FIGURE_PACK", None):
            with mock.patch.object(mdutil, "_conf") as conf:
                conf.return_value.current.side_effect = RuntimeError("no book")
                self.assertEqual(mdutil._figure_pack(), {})
            book = mock.Mock()
            book.language.side_effect = RuntimeError("no language")
            with mock.patch.object(mdutil, "_conf") as conf:
                conf.return_value.current.return_value = book
                self.assertEqual(mdutil._figure_pack(), {})

    def test_unloadable_punctuation_pack_reads_as_empty(self):
        mdutil = importlib.import_module("lib._mdutil")
        with mock.patch.object(mdutil, "_PUNCTUATION_PACK", None):
            with mock.patch.object(mdutil, "_conf") as conf:
                conf.return_value.current.side_effect = RuntimeError("no book")
                self.assertEqual(mdutil._punctuation_pack(), {})
            book = mock.Mock()
            book.language.side_effect = RuntimeError("no language")
            with mock.patch.object(mdutil, "_conf") as conf:
                conf.return_value.current.return_value = book
                self.assertEqual(mdutil._punctuation_pack(), {})

    def test_a_caption_line_and_a_quoted_line_are_not_prose(self):
        mdutil = importlib.import_module("lib._mdutil")
        caption = mock.Mock()
        caption.match.return_value = True
        with mock.patch.object(mdutil, "figure_shapes", return_value={"caption": caption}):
            self.assertIsNone(mdutil.prose_line("这是一行图注"))
        self.assertIsNone(mdutil.prose_line("> 引用一行", keep_blockquotes=False))

    def test_an_image_line_is_not_long_prose(self):
        mdutil = importlib.import_module("lib._mdutil")
        self.assertFalse(mdutil.long_line_prose("![图 1-1](a.svg)"))

    def test_a_numbered_section_stays_in_the_chapter_key(self):
        mdutil = importlib.import_module("lib._mdutil")
        self.assertEqual(mdutil.chapter_key("/x/ch6-1-topic.md"), "ch6-1")

    def test_an_upper_case_word_names_a_fence_slug(self):
        mdutil = importlib.import_module("lib._mdutil")
        slug = mdutil.fence_slug("Alpha\n")
        self.assertTrue(slug.startswith("Alpha-"))


class StagesEdgeTest(FixtureCase):
    def test_a_missing_artifact_has_no_stamp(self):
        stages = importlib.import_module("lib._stages")
        self.assertEqual(stages._stamp(os.path.join(self.tmp.name, "nope")), {})

    def test_a_state_file_that_cannot_be_written_is_not_fatal(self):
        stages = importlib.import_module("lib._stages")
        with mock.patch.object(stages.os, "makedirs", side_effect=OSError("ro")):
            self.assertEqual(stages._write_editions("x.json", {}), "")

    def test_an_artifact_that_vanished_does_not_describe_an_entry(self):
        stages = importlib.import_module("lib._stages")
        with mock.patch.object(stages.os, "stat", side_effect=OSError("gone")):
            self.assertFalse(stages._describes({"size": 1, "mtime_ns": 2}, "/nope"))

    def test_a_non_delivery_command_has_no_scale_lines(self):
        stages = importlib.import_module("lib._stages")
        self.assertEqual(stages.scale_lines("check"), [])

    def test_a_host_without_pypdf_or_an_unreadable_pdf_has_no_pages(self):
        stages = importlib.import_module("lib._stages")
        with mock.patch.dict("sys.modules", {"pypdf": None}):
            self.assertEqual(stages._pdf_pages("/nope.pdf"), 0)
        with mock.patch("pypdf.PdfReader", side_effect=RuntimeError("bad")):
            self.assertEqual(stages._pdf_pages("/nope.pdf"), 0)


class FenceidsEdgeTest(FixtureCase):
    def test_an_unclosed_fence_is_not_listed(self):
        fenceids = importlib.import_module("lib.fenceids")
        self.assertEqual(fenceids.fences(["```text"]), [])

    def test_a_fence_without_a_caption_moves_only_itself(self):
        fenceids = importlib.import_module("lib.fenceids")
        block = {"start": 0, "end": 2, "figure": "1-1"}
        self.assertEqual(fenceids._unit([], block), (0, 2))

    def test_move_refuses_an_unknown_target_and_a_nested_target(self):
        fenceids = importlib.import_module("lib.fenceids")
        source = {"start": 0, "end": 4, "figure": "", "ident": "src", "body": []}
        target = {"start": 1, "end": 2, "figure": "", "ident": "tgt", "body": []}
        with (
            mock.patch.object(fenceids, "fences", return_value=[]),
            mock.patch.object(
                fenceids, "_block_by_id", side_effect=[(source, ""), (None, "missing")]
            ),
        ):
            _text, problem = fenceids.move("a\nb\nc\nd", "ch1", "a", "b")
        self.assertEqual(problem, "missing")
        with (
            mock.patch.object(fenceids, "fences", return_value=[]),
            mock.patch.object(fenceids, "_block_by_id", side_effect=[(source, ""), (target, "")]),
            mock.patch.object(fenceids, "_unit", side_effect=[(0, 4), (1, 2)]),
        ):
            _text, problem = fenceids.move("a\nb\nc\nd", "ch1", "a", "b")
        self.assertIn("内部", problem)

    def test_move_refuses_a_changed_id_set(self):
        fenceids = importlib.import_module("lib.fenceids")
        source = {"start": 0, "end": 2, "figure": "", "ident": "src", "body": []}
        target = {"start": 2, "end": 4, "figure": "", "ident": "tgt", "body": []}
        with (
            mock.patch.object(fenceids, "fences", side_effect=[[{"start": 0}], [{"start": 9}]]),
            mock.patch.object(fenceids, "_block_by_id", side_effect=[(source, ""), (target, "")]),
            mock.patch.object(fenceids, "_unit", side_effect=[(0, 2), (2, 4)]),
            mock.patch.object(fenceids, "full_id", side_effect=["a", "b"]),
        ):
            _text, problem = fenceids.move("a\nb\nc\nd", "ch1", "a", "b")
        self.assertIn("id 集合", problem)


class FigurenamesEdgeTest(FixtureCase):
    def test_an_unreadable_source_file_is_skipped(self):
        names = importlib.import_module("lib.figurenames")
        folder = os.path.join(self.tmp.name, "src")
        os.makedirs(folder)
        with open(os.path.join(folder, "A.java"), "w", encoding="utf-8") as handle:
            handle.write("class A {}\n")
        real_open = open

        def denied(file, *args, **kwargs):
            if str(file).startswith(folder):
                raise OSError("denied")
            return real_open(file, *args, **kwargs)

        with mock.patch("builtins.open", side_effect=denied):
            self.assertEqual(names.source_names([folder]), set())

    def test_a_book_without_a_source_tree_has_none(self):
        names = importlib.import_module("lib.figurenames")
        with mock.patch.object(
            names._config, "source_roots", side_effect=names._config.ConfigError("bad")
        ):
            self.assertIsNone(names.SourceTree.of_book())

    def test_a_sketch_asserts_no_names(self):
        names = importlib.import_module("lib.figurenames")
        tree = names.SourceTree([self.tmp.name])
        with mock.patch.object(names._mdfigures, "conceptual_row", return_value="sketch"):
            self.assertEqual(tree.absent(["x"]), [])


class FigurenumbersEdgeTest(FixtureCase):
    def test_lead_in_references_are_recounted(self):
        numbers = importlib.import_module("lib.figurenumbers")
        with mock.patch.object(numbers, "fence_mask", return_value=[True]):
            text, counts = numbers.rewrite("如图 1-1 所示", {(1, 1): 2})
        self.assertIn("图 1-2", text)
        self.assertEqual(counts["lead_ins"], 1)

    def test_an_appendix_reference_and_picture_are_left_alone(self):
        numbers = importlib.import_module("lib.figurenumbers")
        self.assertEqual(
            numbers._references("图 A-1", {}, {"references": 0}, "references"), "图 A-1"
        )
        match = numbers.IMAGE.search("![x](assets/diagrams/fig-A-1.svg)")
        self.assertEqual(numbers._image(match, {}, {"assets": []}), match.group(0))

    def test_a_renumbered_picture_records_both_asset_names(self):
        numbers = importlib.import_module("lib.figurenumbers")
        match = numbers.IMAGE.search("![x](assets/diagrams/fig-1-1.svg)")
        counts = {"assets": []}
        out = numbers._image(match, {(1, 1): 2}, counts)
        self.assertIn("fig-1-2.svg", out)
        self.assertEqual(counts["assets"], [("fig-1-1.svg", "fig-1-2.svg")])

    def test_a_chapter_whose_numbers_are_not_one_to_n_is_reported(self):
        numbers = importlib.import_module("lib.figurenumbers")
        with (
            mock.patch.object(numbers, "captions_in", return_value=[(1, 2)]),
            mock.patch.object(numbers, "chapters_by_file", return_value={"x.md": [1]}),
        ):
            problems = numbers.verify({"x.md": "无"})
        self.assertTrue(any("图号仍不是 1" in problem for problem in problems))

    def test_renumbering_writes_and_moves_assets_or_reports_a_move_error(self):
        numbers = importlib.import_module("lib.figurenumbers")
        assets = os.path.join(self.tmp.name, "assets", "diagrams")
        os.makedirs(assets)
        with open(os.path.join(assets, "old.svg"), "w", encoding="utf-8") as handle:
            handle.write("<svg/>")
        path = os.path.join(self.tmp.name, "ch1.md")
        counts = {
            "captions": 0,
            "references": 0,
            "lead_ins": 0,
            "marks": 0,
            "assets": [("missing.svg", "m.svg"), ("old.svg", "new.svg")],
        }
        with (
            mock.patch.object(numbers._config, "MANUSCRIPT_DIR", self.tmp.name),
            mock.patch.object(numbers, "manuscript_files", return_value=[path]),
            mock.patch.object(numbers, "reading_order", return_value={(1, 1): 2}),
            mock.patch.object(numbers, "rewrite", return_value=("new", counts)),
            mock.patch.object(numbers, "verify", return_value=[]),
            mock.patch.object(numbers._fsutil, "read_text", return_value="old"),
            mock.patch.object(numbers._fsutil, "write_text"),
            mock.patch.object(numbers.shutil, "move", side_effect=OSError("denied")),
        ):
            report = numbers.renumber(write=True)
        self.assertTrue(any("资产改名失败" in problem for problem in report["problems"]))


class FigurequalityEdgeTest(FixtureCase):
    def test_a_picture_left_in_ascii_and_without_a_fallback_is_reported(self):
        quality = importlib.import_module("lib.figurequality")
        chapter = os.path.join(self.tmp.name, "ch1.md")
        counts = {"images": 1, "fallbacks": 0, "without_fallback": 1}
        out = io.StringIO()
        with (
            mock.patch.object(quality, "manuscript_files", return_value=[chapter]),
            mock.patch.object(quality._fsutil, "read_text", return_value="x"),
            mock.patch.object(
                quality._mdfigures,
                "apply_diagram_form",
                side_effect=[("![x](a.svg)\n", counts), ("![x](a.svg)\n", counts)],
            ),
            mock.patch("sys.stdout", out),
        ):
            problems = quality.switch_problems()
        self.assertTrue(any("ascii 形态仍留" in item for item in problems))
        self.assertIn("没有兜底围栏", out.getvalue())


class FontsEdgeTest(FixtureCase):
    def test_missing_font_tools_measures_zero(self):
        fonts = importlib.import_module("lib.fonts")
        with (
            mock.patch.object(fonts, "_font_file", return_value="/tmp/x.ttf"),
            mock.patch.dict("sys.modules", {"fontTools": None, "fontTools.ttLib": None}),
        ):
            self.assertEqual(fonts.mean_advance_em(("A",), "a"), 0.0)

    def test_an_unopenable_face_contributes_nothing(self):
        fonts = importlib.import_module("lib.fonts")
        bad = os.path.join(self.tmp.name, "bad.ttf")
        with open(bad, "wb") as handle:
            handle.write(b"not a font")
        with mock.patch.object(fonts, "_font_file", return_value=bad):
            self.assertEqual(fonts.mean_advance_em(("A",), "a"), 0.0)

    def test_missing_glyph_widths_and_uncovered_characters_fall_back_to_half(self):
        fonts = importlib.import_module("lib.fonts")
        good = os.path.join(self.tmp.name, "good.ttf")
        with open(good, "wb") as handle:
            handle.write(b"font")

        class FakeFont:
            def __getitem__(self, key):
                return {
                    "cmap": mock.Mock(tables=[types.SimpleNamespace(cmap={ord("a"): "a"})]),
                    "head": types.SimpleNamespace(unitsPerEm=1000),
                    "hmtx": {},
                }[key]

        with (
            mock.patch.object(fonts, "_font_file", return_value=good),
            mock.patch("fontTools.ttLib.TTFont", return_value=FakeFont()),
        ):
            self.assertEqual(fonts.mean_advance_em(("A",), "ab"), 0.5)


class LayoutEdgeTest(FixtureCase):
    def test_a_broken_layout_file_names_the_path(self):
        layout = importlib.import_module("lib.layout")
        with mock.patch("builtins.open", side_effect=OSError("denied")):
            with self.assertRaises(RuntimeError):
                layout._load_layout()


class MetricsEdgeTest(FixtureCase):
    class Ref:
        def __init__(self, obj):
            self.obj = obj
            self.idnum = id(self)

        def get_object(self):
            return self.obj

    def test_a_malformed_type0_face_is_not_embedded(self):
        metrics = importlib.import_module("lib.metrics")
        face = {"/Subtype": "/Type0", "/BaseFont": "/A"}
        page = mock.Mock()
        page.get.return_value = {"/Font": {"F1": self.Ref(face)}}
        reader = types.SimpleNamespace(pages=[page])
        faces = metrics._pdf_faces(reader)
        self.assertFalse(faces["/A"]["embedded"])

    def test_a_malformed_outline_measures_no_depth(self):
        metrics = importlib.import_module("lib.metrics")
        reader = types.SimpleNamespace(outline=object())
        self.assertEqual(metrics._pdf_outline_depth(reader), {})

    def test_a_broken_annotation_array_counts_no_links(self):
        metrics = importlib.import_module("lib.metrics")
        page = mock.Mock()
        page.get.side_effect = ValueError("bad")
        reader = types.SimpleNamespace(pages=[page])
        self.assertEqual(metrics._pdf_links(reader), 0)

    def test_a_page_box_that_cannot_be_read_still_measures_text(self):
        metrics = importlib.import_module("lib.metrics")
        page = mock.Mock()
        page.mediabox = types.SimpleNamespace(
            width=mock.PropertyMock(side_effect=TypeError("no box")), height=1
        )
        page.get.return_value = {}
        reader = types.SimpleNamespace(pages=[page], outline=[])
        fake_pages = importlib.import_module("lib.pdf_pages")
        path = os.path.join(self.tmp.name, "fake.pdf")
        with open(path, "wb") as handle:
            handle.write(b"%PDF")
        with (
            mock.patch("pypdf.PdfReader", return_value=reader),
            mock.patch.object(fake_pages, "cached_page_texts", return_value=["text"]),
            mock.patch.object(metrics.pdf_layout, "measure", return_value={}),
        ):
            result = metrics.pdf(path)
        self.assertEqual(result["page_mm"], (0.0, 0.0))

    def test_table_and_fence_shapes_handle_empty_edges(self):
        metrics = importlib.import_module("lib.metrics")
        table = metrics._table_shape(["|---|---|", "| a | b |"], [False, False])
        self.assertEqual(table["table_cols_max"], 2)
        self.assertEqual(
            metrics._table_shape(["|a|b|"], [False]),
            {"table_cols_max": 2, "ragged_table_rows": 0, "markdown_tables": 1},
        )
        self.assertEqual(metrics._table_shape(["|---|---|"], [False])["table_cols_max"], 0)
        fence = metrics._fence_shape(["```text", "x"], [True, True])
        self.assertEqual(fence["max_block_cols"], 1)

    def test_a_mistyped_threshold_uses_the_fallback(self):
        metrics = importlib.import_module("lib.metrics")
        config = importlib.import_module("lib._config")
        with mock.patch.dict(config.THRESHOLDS, {"ascii_max_cols": "bad"}):
            self.assertEqual(metrics._int_threshold("ascii_max_cols", 100), 100)


class PdfLayoutEdgeTest(FixtureCase):
    def test_a_collapsed_matrix_contributes_no_baseline(self):
        pdf_layout = importlib.import_module("lib.pdf_layout")

        class Page:
            def extract_text(self, visitor_text=None):
                assert visitor_text is not None
                visitor_text("x", (0, 0, 0, 0, 0, 0), (1, 0, 0, 1, 0, 0), None, 10)

        state = pdf_layout._page_runs(Page())
        self.assertEqual(state["ys"], set())


class PdfPagesEdgeTest(FixtureCase):
    def test_a_worker_extracts_the_pages_it_was_handed(self):
        pdf_pages = importlib.import_module("lib.pdf_pages")
        page = mock.Mock()
        page.extract_text.return_value = "text"
        reader = types.SimpleNamespace(pages=[page])
        with mock.patch.object(pdf_pages, "PdfReader", return_value=reader):
            self.assertEqual(pdf_pages._extract_chunk(("x.pdf", (0,))), ["text"])

    def test_a_platform_without_fork_has_no_context(self):
        pdf_pages = importlib.import_module("lib.pdf_pages")
        with mock.patch.object(
            pdf_pages.multiprocessing, "get_context", side_effect=ValueError("no")
        ):
            self.assertIsNone(pdf_pages._fork_context())


class ReaderEdgeTest(FixtureCase):
    def test_an_unconfigured_summary_limit_uses_the_default(self):
        reader = importlib.import_module("lib.reader")
        self.assertTrue(reader._is_summary("短句。", {"empty_lead_markers": ()}))

    def test_a_fence_with_no_following_line_announces_nothing(self):
        reader = importlib.import_module("lib.reader")
        self.assertFalse(reader._fence_announces_excerpt([], 0, None, None))


class WriteChecksEdgeTest(FixtureCase):
    def test_a_figure_block_with_no_caption_match_is_skipped(self):
        checks = importlib.import_module("lib.write_checks")
        with mock.patch.object(
            checks._mdfigures,
            "figure_blocks",
            return_value=[{"caption": 0, "body": ["x"], "figure": "1-1"}],
        ):
            self.assertEqual(checks.topic_drifts(["plain"], limits={"margin": 0.1}), [])

    def test_a_shell_with_no_drawn_rows_is_empty(self):
        checks = importlib.import_module("lib.write_checks")
        self.assertEqual(checks.shell_reason([]), "")

    def test_write_table_result_is_checked_for_table_overrun(self):
        checks = importlib.import_module("lib.write_checks")
        path = os.path.join(self.tmp.name, "t.md")
        self.assertEqual(checks.write_table(path, "| a | b |\n|---|---|\n| 1 | 2 |\n"), [])


class BranchEdgeLibTest(FixtureCase):
    def test_book_version_stubs_return_none(self):
        module = importlib.import_module("lib._book_versions")
        stub = module.BookVersions()
        self.assertIsNone(stub.source_roots())
        self.assertIsNone(stub.state_path("x"))

    def test_guard_write_checks_paths_inside_a_book_before_suffixes(self):
        fsutil = importlib.import_module("lib._fsutil")
        with mock.patch.dict(os.environ, {"BOOK_TEST_GUARD": self.tmp.name}):
            with self.assertRaises(RuntimeError):
                fsutil._guard_write(
                    os.path.join(self.tmp.name, "books", "one", "data", "x")
                )

    def test_owned_below_exhausts_its_window(self):
        figures = importlib.import_module("lib._mdfigures")
        lines = ["**图 1-1: t**"] + ["plain"] * 27
        found, reason = figures._owned_below(lines, 0)
        self.assertIsNone(found)
        self.assertEqual(reason, "no-fence")

    def test_claim_above_checks_the_asset_after_a_taken_caption(self):
        figures = importlib.import_module("lib._mdfigures")
        with (
            mock.patch.object(figures, "figure_fence_end", return_value=2),
            mock.patch.object(figures, "caption_above", return_value=0),
            mock.patch.object(figures, "_owned_below", return_value=(None, "no-fence")),
            mock.patch.object(figures, "picture_asset", return_value=""),
        ):
            found, reason = figures._claim_above(["a", "b", "c"], 1, 0)
        self.assertEqual((found[0], reason), (0, ""))

    def test_picture_asset_with_no_rows_between(self):
        figures = importlib.import_module("lib._mdfigures")
        self.assertEqual(figures.picture_asset(["x"], 0, 0), "")

    def test_asserted_names_skips_a_short_code_word(self):
        figures = importlib.import_module("lib._mdfigures")
        self.assertNotIn("ab", figures.asserted_names(["`ab`"]))

    def test_fit_with_negative_room_returns_none(self):
        figures = importlib.import_module("lib._mdfigures")
        self.assertIsNone(figures._fit("", -1))

    def test_capping_every_column_leaves_the_loop(self):
        mdtable = importlib.import_module("lib._mdtable")
        self.assertEqual(mdtable._capped_to([1, 1], 10.0), [10.0, 10.0])

    def test_table_cells_without_outer_pipes_and_chapter_key_without_suffix(self):
        mdutil = importlib.import_module("lib._mdutil")
        self.assertEqual(mdutil.table_cells("a|b"), ["a", "b"])
        self.assertEqual(mdutil.chapter_key("ch6.md"), "ch6")

    def test_parallel_without_affinity_and_without_pages(self):
        parallel = importlib.import_module("lib._parallel")
        fake_os = types.SimpleNamespace(sched_getaffinity=None, cpu_count=lambda: 4)
        with mock.patch.object(parallel, "os", fake_os):
            self.assertEqual(parallel.usable_cpus(), 4)
        with (
            mock.patch.object(parallel, "windows", return_value=False),
            mock.patch.dict(os.environ, {}, clear=False),
            mock.patch.object(parallel, "_adaptive_workers", return_value=2),
        ):
            os.environ.pop("PYTEST_XDIST_WORKER", None)
            self.assertEqual(parallel.page_workers(None), 2)

    def test_artifact_lines_omits_a_zero_page_count(self):
        stages = importlib.import_module("lib._stages")
        folder = os.path.join(self.tmp.name, "dist-artifacts")
        os.makedirs(folder)
        with open(os.path.join(folder, "x.pdf"), "wb") as handle:
            handle.write(b"%PDF")
        with mock.patch.object(stages, "_produced", return_value=["x.pdf"]):
            lines = stages.artifact_lines("deliver", dist_dir=folder, pages=lambda _p: 0)
        self.assertEqual(len(lines), 1)
        self.assertNotIn("页", lines[0])

    def test_a_scale_line_with_pages_names_the_extent(self):
        stages = importlib.import_module("lib._stages")
        self.assertIn("3 页", stages.scale_line({"name": "p", "scale": 0.8, "pages": 3}))

    def test_named_types_skips_a_file_that_declares_another_type(self):
        names = importlib.import_module("lib.figurenames")
        path = os.path.join(self.tmp.name, "Other.java")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("class Other {}\n")
        with mock.patch.object(names._mdfigures, "asserted_names", return_value={"Foo"}):
            found = names.named_types(["x"], {"Foo.java": [path]}, (".java",), {})
        self.assertEqual(found, {})

    def test_a_caption_with_an_empty_fence_slice_is_short(self):
        quality = importlib.import_module("lib.figurequality")
        chapter = os.path.join(self.tmp.name, "ch1.md")
        text = "**图 1-1: t**\n```text"
        with (
            mock.patch.object(quality, "manuscript_files", return_value=[chapter]),
            mock.patch.object(quality._fsutil, "read_text", return_value=text),
        ):
            states = quality.figure_states()
        self.assertIn("short-fence", states)


class RemainingBranchLibTest(FixtureCase):
    def test_cached_page_texts_recomputes_when_the_cache_is_not_a_list(self):
        pdf_pages = importlib.import_module("lib.pdf_pages")
        cache = os.path.join(self.tmp.name, "pdfcache")
        os.makedirs(cache)
        with open(os.path.join(cache, "k.json"), "w", encoding="utf-8") as handle:
            handle.write('{"key": "k", "texts": "not-a-list"}')
        with (
            mock.patch.object(pdf_pages, "_cache_key", return_value="k"),
            mock.patch.object(pdf_pages, "_cache_name", return_value="k"),
            mock.patch.object(pdf_pages, "cache_dir", return_value=cache),
            mock.patch.object(pdf_pages, "page_texts", return_value=["x"]),
        ):
            self.assertEqual(pdf_pages.cached_page_texts("x.pdf"), ["x"])

    def test_glossary_aliases_unreadable_returns_empty(self):
        glossary = importlib.import_module("lib._glossary")
        bad = os.path.join(self.tmp.name, "bad-glossary.toml")
        with open(bad, "w", encoding="utf-8") as handle:
            handle.write("not = [toml")
        glossary._CACHE.pop(bad, None)
        self.assertEqual(glossary.aliases(bad), {})

    def test_picture_asset_ignores_a_picture_line_without_a_link(self):
        figures = importlib.import_module("lib._mdfigures")
        with (
            mock.patch.object(figures, "IMAGE_FIGURE_RE", types.SimpleNamespace(match=lambda _r: True)),
            mock.patch.object(figures._mdutil, "LINK_RE", types.SimpleNamespace(search=lambda _r: None)),
        ):
            self.assertEqual(figures.picture_asset(["caption", "row"], 0, 2), "")

    def test_scale_line_without_page_count_omits_the_extent(self):
        stages = importlib.import_module("lib._stages")
        line = stages.scale_line({"name": "p", "scale": 0.8, "pages": 0})
        self.assertNotIn("页", line)


if __name__ == "__main__":
    unittest.main()
