#!/usr/bin/env python3
"""Core actions: dispatch, unknown actions, settings and the LLM bridge."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = _fixture.BOOK_ROOT


class Boom(Exception):
    """An error the LLM layer raises when it cannot answer."""


class ActionDispatchTest(unittest.TestCase):
    def setUp(self):
        self.actions = _fixture.load_module(BOOK_ROOT, "actions")

    def test_every_advertised_action_has_a_handler(self):
        # `llm-ask` and the archive verbs are branched before the table: they take
        # arguments a bare handler cannot, so the table is not where they live.
        handlers = set(self.actions.DISPATCH) | {"llm-ask"} | set(self.actions.ARCHIVE_ACTIONS)
        self.assertEqual(handlers, set(self.actions.ACTIONS))

    def test_unknown_action_returns_two_with_the_known_list(self):
        code, text = self.actions.run("nope")
        self.assertEqual(code, 2)
        self.assertIn("unknown action", text)

    def test_dispatch_invokes_the_handler_and_logs(self):
        handler = mock.Mock(return_value=(0, "ok"))
        with mock.patch.dict(self.actions.DISPATCH, {"status": handler}):
            code, text = self.actions.run("status")
        self.assertEqual((code, text), (0, "ok"))
        handler.assert_called_once()

    def test_rebuild_book_forwards_force_to_its_action(self):
        with mock.patch.object(
            self.actions.rebuild_book, "action", return_value=(0, "rebuilt")
        ) as handler:
            code, text = self.actions.run("rebuild-book", force=True)
        self.assertEqual((code, text), (0, "rebuilt"))
        self.assertTrue(handler.call_args.kwargs.get("force"))

    def test_a_duration_is_spelled_with_units(self):
        """The log and the screen share one spelling: 42 秒, 1 分 40 秒."""
        actions = self.actions
        self.assertEqual(actions._duration(42), "42 秒")
        self.assertEqual(actions._duration(100), "1 分 40 秒")

    def test_deliver_all_stops_at_the_first_failure_and_says_so(self):
        actions = self.actions
        calls = []

        def build(on_line=None):
            calls.append("build")
            return 1, "build failed\n"

        with mock.patch.object(actions, "build", build):
            code, text = actions.deliver_all()
        self.assertEqual(code, 1)
        self.assertIn("build failed", text)
        self.assertEqual(calls, ["build"])

    def test_llm_ask_routes_through_the_llm_layer(self):
        with mock.patch.object(self.actions._llm, "complete", return_value="回答") as complete:
            code, text = self.actions.run("llm-ask", prompt="问", scenario="summary")
        self.assertEqual(code, 0)
        self.assertIn("回答", text)
        self.assertEqual(complete.call_args.args[0], "问")

    def test_llm_ask_reports_a_provider_error_as_code_two(self):
        with mock.patch.object(
            self.actions._llm, "complete", side_effect=self.actions._llm.LLMError("down")
        ):
            code, text = self.actions.run("llm-ask", prompt="问")
        self.assertEqual(code, 2)
        self.assertIn("down", text)

    def test_llm_ask_says_so_when_the_cost_cannot_be_estimated(self):
        with (
            mock.patch.object(
                self.actions, "estimate_line", side_effect=self.actions._llm.LLMError("未定价")
            ),
            mock.patch.object(self.actions._llm, "complete", return_value="回答"),
        ):
            code, text = self.actions.run("llm-ask", prompt="问")
        self.assertEqual(code, 0)
        self.assertIn("无法估价（未定价）", text)
        self.assertIn("回答", text)

    def test_analyze_reports_llm_usage_without_duplicating_an_existing_line(self):
        self.assertIn("analyze", self.actions.LLM_USAGE_ACTIONS)
        self.assertNotIn("analyze", self.actions.LLM_ACTIONS)
        rows = [{"prompt_tokens": 10, "completion_tokens": 5, "cost": 0.01}]
        with (
            mock.patch.object(self.actions, "_dispatch", return_value=(0, "done")),
            mock.patch.object(self.actions._llm, "usage_cursor", return_value=("ledger", 0)),
            mock.patch.object(self.actions._llm, "usage_since", return_value=rows),
        ):
            code, text = self.actions.run("analyze")
        self.assertEqual(code, 0)
        self.assertIn("LLM：本次 1 次调用", text)
        existing = "LLM：本次 1 次调用，15 token\n"
        with (
            mock.patch.object(self.actions, "_dispatch", return_value=(0, existing)),
            mock.patch.object(self.actions._llm, "usage_cursor", return_value=("ledger", 0)),
            mock.patch.object(self.actions._llm, "usage_since", return_value=[]),
        ):
            _code, text = self.actions.run("analyze")
        self.assertEqual(text.count("LLM："), 1)

    def test_the_child_environment_carries_the_selection(self):
        with mock.patch.dict(self.actions._SELECTION, {"book": "/b", "edition": "abridged"}):
            env = self.actions.child_env()
        self.assertEqual(env["BOOK_ROOT"], "/b")
        self.assertEqual(env["BOOK_EDITION"], "abridged")

    def test_an_empty_selection_leaves_the_environment_alone(self):
        # the assertion is about what child_env *adds*: an ambient BOOK_ROOT (a fixture
        # book another case bound) is inherited, not written, and made this case pass or
        # fail on the order the modules ran in
        with (
            mock.patch.dict(os.environ, {}, clear=False),
            mock.patch.dict(self.actions._SELECTION, {"book": "", "edition": ""}),
        ):
            os.environ.pop("BOOK_ROOT", None)
            os.environ.pop("BOOK_EDITION", None)
            env = self.actions.child_env()
        self.assertNotIn("BOOK_ROOT", env)
        self.assertNotIn("BOOK_EDITION", env)

    def test_a_run_collects_both_streams(self):
        done = mock.Mock(returncode=1, stdout="out\n", stderr="err\n")
        with mock.patch.object(self.actions.subprocess, "run", return_value=done):
            code, text = self.actions._run("merge.py")
        self.assertEqual(code, 1)
        self.assertEqual(text, "out\nerr\n")

    def test_make_is_called_through_the_same_helper(self):
        done = mock.Mock(returncode=0, stdout="ok\n", stderr="")
        with mock.patch.object(self.actions.subprocess, "run", return_value=done) as run:
            code, text = self.actions._make("check", "--only", "lint")
        self.assertEqual((code, text), (0, "ok\n"))
        self.assertIn("make.py", run.call_args[0][0][1])

    def test_the_llm_usage_lines_name_a_failed_ledger(self):
        with mock.patch.object(self.actions._llm, "budget_line", side_effect=Boom("磁盘满")):
            self.actions._llm.LLMError = Boom
            line = self.actions._llm_lines()
        self.assertIn("用量记账不可用", line)

    def test_the_run_summary_names_a_broken_ledger_tool_error(self):
        broken = self.actions._errors.ToolError("ledger is gone")
        with mock.patch.object(self.actions._llm, "usage_since", side_effect=broken):
            line = self.actions._llm_summary("done", ("usage", 0))
        self.assertIn("用量记账不可用", line)
        self.assertIn("ledger is gone", line)

    def test_status_survives_an_llm_layer_that_cannot_answer(self):
        with mock.patch.object(self.actions._llm, "status", side_effect=Boom("无配置")):
            self.actions._llm.LLMError = Boom
            code, text = self.actions.status()
        self.assertEqual(code, 0, text[-200:])
        self.assertIn("llm       :", text)

    def test_the_volume_line_says_when_there_is_nothing_to_compare(self):
        code, line = self.actions._volume_line("not json")
        self.assertEqual(code, 0)
        self.assertIn("无基线可比", line)

    def test_the_volume_line_flags_a_shrunk_manuscript(self):
        code, line = self.actions._volume_line('{"count": 2}')
        self.assertEqual(code, 1)
        self.assertIn("2 项低于基线", line)
        self.assertIn("--update-baseline", line)

    def test_the_estimate_names_the_price_and_the_day_so_far(self):
        guess = {
            "model": "m",
            "prompt_tokens": 10,
            "max_tokens": 20,
            "cost_low": 0.001,
            "cost_high": 0.002,
            "currency": "USD",
        }
        with (
            mock.patch.object(self.actions._llm, "estimate", return_value=guess),
            mock.patch.object(self.actions._llm, "today_cost", return_value=0.5),
        ):
            line = self.actions.estimate_line("写一段小结")
        self.assertIn("≈ 0.0010-0.0020 USD", line)
        self.assertIn("今日已用", line)

    def test_an_unpriced_model_says_so_instead_of_inventing_a_number(self):
        guess = {
            "model": "",
            "prompt_tokens": 1,
            "max_tokens": 2,
            "cost_low": None,
            "cost_high": None,
            "currency": "USD",
        }
        with (
            mock.patch.object(self.actions._llm, "estimate", return_value=guess),
            mock.patch.object(self.actions._llm, "today_cost", return_value=0.0),
        ):
            line = self.actions.estimate_line("写一段小结")
        self.assertIn("未定价", line)
        self.assertNotIn("今日已用", line)

    def test_analyze_runs_three_stage_scripts_then_the_volume_check(self):
        calls = []

        def fake_run(script, *args):
            calls.append(script)
            return 0, ""

        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            code, text = self.actions.analyze()
        self.assertEqual(code, 0)
        self.assertEqual(
            [os.path.basename(c) for c in calls],
            ["digest.py", "outline.py", "chapters.py", "content_volume.py"],
        )
        self.assertIn("内容体积", text)

    def test_analyze_with_llm_passes_the_flag_only_to_chapters(self):
        calls = []

        def fake_run(script, *args):
            calls.append((os.path.basename(script), args))
            return 0, ""

        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            self.actions.analyze(use_llm=True)
        self.assertEqual(calls[2], ("chapters.py", ("--llm",)))
        self.assertEqual(calls[0], ("digest.py", ()))

    def test_a_placeholder_book_plans_chapters_before_outline(self):
        calls = []

        def fake_run(script, *args):
            calls.append((os.path.basename(script), args))
            return 0, ""

        with (
            mock.patch.object(self.actions, "_fresh_placeholder_book", return_value=True),
            mock.patch.object(self.actions, "_run", side_effect=fake_run),
        ):
            self.actions.analyze(use_llm=True)
        names = [name for name, _args in calls]
        self.assertEqual(
            names,
            [
                "digest.py",
                "chapter_plan.py",
                "outline.py",
                "chapters.py",
                "cover.py",
                "content_volume.py",
                "source_sync.py",
            ],
        )
        self.assertEqual(calls[1], ("chapter_plan.py", ("--llm",)))
        self.assertEqual(calls[3], ("chapters.py", ("--llm", "--force")))

    def test_replan_runs_plan_before_outline_and_backs_up_chapters(self):
        calls = []

        def fake_run(script, *args):
            calls.append((os.path.basename(script), args))
            return 0, ""

        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            self.actions.replan_chapters()
        names = [name for name, _args in calls]
        self.assertEqual(
            names,
            [
                "digest.py",
                "chapter_plan.py",
                "outline.py",
                "chapters.py",
                "cover.py",
                "content_volume.py",
            ],
        )
        self.assertEqual(calls[1], ("chapter_plan.py", ("--llm",)))
        self.assertEqual(calls[3], ("chapters.py", ("--llm", "--force")))

    def test_plan_chapters_previews_with_llm_and_dry_run(self):
        with mock.patch.object(self.actions, "_run", return_value=(0, "章节规划预览")) as run:
            code, text = self.actions.plan_chapters()
        self.assertEqual((code, text), (0, "章节规划预览"))
        run.assert_called_once_with("ingest/chapter_plan.py", "--llm", "--dry-run")

    def test_analyze_passes_no_llm_when_deterministic(self):
        calls = []

        def fake_run(script, *args):
            calls.append((os.path.basename(script), args))
            return 0, ""

        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            self.actions.analyze()
        self.assertEqual(calls[2], ("chapters.py", ("--no-llm",)))

    def test_analyze_passes_force_only_when_asked(self):
        calls = []

        def fake_run(script, *args):
            calls.append((os.path.basename(script), args))
            return 0, ""

        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            self.actions.analyze(force=True)
        self.assertEqual(calls[2], ("chapters.py", ("--no-llm", "--force")))

    def test_analyze_passes_refresh_only_when_asked(self):
        calls = []

        def fake_run(script, *args):
            calls.append((os.path.basename(script), args))
            return 0, ""

        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            self.actions.analyze(refresh=True)
        self.assertEqual(calls[2], ("chapters.py", ("--no-llm", "--refresh-facts")))

    def test_dispatched_analyze_forwards_the_switches(self):
        seen = {}

        def fake_run(script, *args):
            if script.endswith("chapters.py"):
                seen["args"] = args
            return 0, ""

        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            code, _text = self.actions.run("analyze", refresh=True)
        self.assertEqual(code, 0)
        self.assertEqual(seen["args"], ("--no-llm", "--refresh-facts"))

    def test_the_refresh_action_is_advertised_and_dispatched(self):
        self.assertIn("analyze-refresh", self.actions.ACTIONS)
        self.assertIn("analyze-refresh", self.actions.DISPATCH)

    def test_a_zero_call_llm_run_explains_why(self):
        def fake_run(script, *args):
            return 0, ""

        with (
            mock.patch.object(self.actions, "_run", side_effect=fake_run),
            mock.patch.object(self.actions._llm, "take_totals", return_value={}),
            mock.patch.object(self.actions._llm, "since", return_value={"calls": 0}),
        ):
            _code, text = self.actions.analyze(use_llm=True)
        self.assertIn("没有触发导读/小结润色", text)

    def test_analyze_reports_a_shrunk_manuscript_as_a_failure(self):
        payload = '{"count": 2, "problems": ["ch1: bytes below floor"]}'

        def fake_run(script, *args):
            if script.endswith("content_volume.py"):
                return 0, payload
            return 0, ""

        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            code, text = self.actions.analyze()
        self.assertEqual(code, 1)
        self.assertIn("2 项低于基线", text)
        self.assertIn("--update-baseline", text)

    def test_analyze_without_a_baseline_stays_advisory(self):
        def fake_run(script, *args):
            return (0, "no baseline yet" if script.endswith("content_volume.py") else "")

        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            code, text = self.actions.analyze()
        self.assertEqual(code, 0)
        self.assertIn("无基线", text)

    def test_a_failing_stage_stops_the_pipeline(self):
        def fake_run(script, *args):
            return (1 if script.endswith("outline.py") else 0), ""

        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            code, _text = self.actions.analyze()
        self.assertEqual(code, 1)

    def test_settings_table_lists_the_writable_keys(self):
        rows = [{"key": "book.title", "value": "X", "description": "书名"}]
        with (
            mock.patch.dict("sys.modules", {}),
            mock.patch("core.settings.list_settings", return_value=rows),
        ):
            code, text = self.actions.settings_table()
        self.assertEqual(code, 0)
        self.assertIn("book.title", text)


class DeliverAllTest(unittest.TestCase):
    """The full-delivery action: every artifact, in dependency order, stop on failure."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.actions = _fixture.load_module(self.root, "actions")

    def test_it_builds_then_delivers_then_prints(self):
        calls = []

        def fake_make(mode, on_line=None):
            calls.append(("make", mode))
            return 0, f"{mode} ok\n"

        def fake_run(script, *args, on_line=None):
            calls.append(("run", script))
            return 0, f"{script} ok\n"

        with (
            mock.patch.object(self.actions, "_make", side_effect=fake_make),
            mock.patch.object(self.actions, "_run", side_effect=fake_run),
        ):
            code, text = self.actions.deliver_all()
        self.assertEqual(code, 0)
        self.assertEqual([call[1] for call in calls], ["build", "deliver", "print"])
        self.assertIn("print ok", text)

    def test_a_failed_step_stops_the_run(self):
        calls = []

        def fake_make(mode, on_line=None):
            calls.append(mode)
            return (0, "build ok\n") if mode == "build" else (1, "deliver failed\n")

        with (
            mock.patch.object(self.actions, "_make", side_effect=fake_make),
            mock.patch.object(self.actions, "_run") as run,
        ):
            code, text = self.actions.deliver_all()
        self.assertEqual(code, 1)
        self.assertEqual(calls, ["build", "deliver"])
        run.assert_not_called()
        self.assertIn("deliver failed", text)


class ArtifactSizesTest(unittest.TestCase):
    """What the run produced, in pages and megabytes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.actions = _fixture.load_module(self.root, "actions")

    def put(self, name: str, size: int) -> str:
        path = self.actions._config.dist(name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(b"x" * size)
        return path

    def test_only_the_files_that_exist_are_listed(self):
        # the fixture book's merged name is its own: take the path from the config
        path = self.actions._config.merged_md()
        with open(path, "wb") as handle:
            handle.write(b"x" * 1024)
        labels = [label for label, _detail in self.actions.artifact_sizes()]
        self.assertEqual(labels, ["Markdown"])

    def test_a_pdf_reports_its_pages_and_size(self):
        from pypdf import PdfWriter

        # the path is pinned to this fixture: `merged_pdf()` resolves through the
        # process-wide config, and a worker that has already switched books would
        # otherwise write the real book's artifact (the suite's write guard caught it)
        path = os.path.join(self.root, "dist", "book.pdf")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        writer = PdfWriter()
        for _ in range(3):
            writer.add_blank_page(width=595, height=842)
        with open(path, "wb") as handle:
            writer.write(handle)
        with mock.patch.object(self.actions._config, "merged_pdf", return_value=path):
            detail = dict(self.actions.artifact_sizes())["标准版 PDF"]
        self.assertIn("3 页", detail)
        self.assertIn("MB", detail)

    def test_a_damaged_pdf_reports_no_pages(self):
        path = os.path.join(self.root, "dist", "book.pdf")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(b"not a pdf")
        with mock.patch.object(self.actions._config, "merged_pdf", return_value=path):
            detail = dict(self.actions.artifact_sizes())["标准版 PDF"]
        self.assertNotIn("页", detail)


class HeartbeatTest(unittest.TestCase):
    """A silent child still reports that it is working."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.actions = _fixture.load_module(self.root, "actions")

    def test_a_quiet_child_gets_a_heartbeat_line(self):
        lines = []
        command = [sys.executable, "-c", "import time; time.sleep(0.4)"]
        with mock.patch.object(self.actions, "HEARTBEAT_S", 0.05):
            code, _text = self.actions._invoke(command, on_line=lines.append)
        self.assertEqual(code, 0)
        self.assertTrue(any("仍在执行" in line for line in lines), lines)

    def test_deliver_all_hands_the_progress_callback_on(self):
        seen: list[object] = []

        def fake(on_line=None):
            seen.append(on_line)
            return 0, "ok"

        with mock.patch.object(self.actions, "deliver_all", side_effect=fake):
            code, text = self.actions.run("deliver-all", on_progress=print)
        self.assertEqual((code, text), (0, "ok"))
        self.assertEqual(seen, [print])

    def test_elapsed_time_spells_out_its_unit(self):
        self.assertEqual(self.actions._clock(40), "40 秒")
        self.assertEqual(self.actions._clock(100), "1 分 40 秒")
        self.assertEqual(self.actions._clock(3900), "1 小时 5 分")


class ReportingHelpersTest(unittest.TestCase):
    """The one-line reports compose the action output; each verdict has a branch."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.actions = _fixture.load_module(self.root, "actions")

    # -- 体积结论 ---------------------------------------------------------

    def test_zero_findings_means_the_baseline_holds(self):
        code, line = self.actions._volume_line('{"count": 0}')
        self.assertEqual(code, 0)
        self.assertIn("与基线一致", line)

    def test_findings_name_the_update_command(self):
        code, line = self.actions._volume_line('{"count": 3}')
        self.assertEqual(code, 1)
        self.assertIn("3 项低于基线", line)
        self.assertIn(self.actions.VOLUME_SCRIPT, line)

    # -- LLM 记账 ---------------------------------------------------------
    def test_a_broken_ledger_does_not_break_the_report(self):
        failure = self.actions._llm.LLMError("no ledger")
        with (
            mock.patch.object(self.actions._llm, "usage_line", side_effect=failure),
            mock.patch.object(self.actions._llm, "summary_line", side_effect=failure),
        ):
            self.assertIn("用量记账不可用", self.actions._llm_lines())
            self.assertIn("用量记账不可用", self.actions._llm_lines({"calls": 1}))

    def test_the_budget_warning_is_appended_when_present(self):
        with (
            mock.patch.object(self.actions._llm, "usage_line", return_value="用量：1 次"),
            mock.patch.object(self.actions._llm, "budget_line", return_value="⚠ 超出日限额"),
        ):
            text = self.actions._llm_lines()
        self.assertIn("用量：1 次", text)
        self.assertIn("⚠ 超出日限额", text)

    # -- 状态 -------------------------------------------------------------
    def test_a_provider_failure_is_reported_as_a_line(self):
        with mock.patch.object(
            self.actions._llm, "status", side_effect=self.actions._llm.LLMError("provider down")
        ):
            code, text = self.actions.status()
        self.assertEqual(code, 0)
        self.assertIn("provider down", text)


class AnalyzeReportTest(unittest.TestCase):
    """The ingest run ends with the volume verdict, and says what the LLM did."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.actions = _fixture.load_module(self.root, "actions")

    def run_analyze(self, *, volume='{"count": 0}', use_llm=True, fail_at=""):
        calls = []

        def fake_run(script, *args):
            calls.append((script, args))
            if script == fail_at:
                return 1, f"{script} failed"
            if script == self.actions.VOLUME_SCRIPT:
                return 0, volume
            return 0, f"{script} ok"

        with (
            mock.patch.object(self.actions, "_run", side_effect=fake_run),
            mock.patch.object(self.actions._llm, "take_totals", return_value={}),
            mock.patch.object(self.actions._llm, "since", return_value={"calls": 0}),
            mock.patch.object(self.actions._llm, "summary_line", return_value=""),
            mock.patch.object(self.actions._llm, "budget_line", return_value=""),
        ):
            code, text = self.actions.analyze(use_llm=use_llm)
        return code, text, calls

    def test_the_volume_verdict_is_part_of_the_report(self):
        code, text, _calls = self.run_analyze(volume='{"count": 2}', use_llm=False)
        self.assertEqual(code, 1)
        self.assertIn("2 项低于基线", text)

    def test_the_llm_run_explains_that_nothing_was_rewritten(self):
        code, text, _calls = self.run_analyze()
        self.assertEqual(code, 0)
        self.assertIn("本轮没有生成或重写的章节", text)

    def test_a_failing_script_stops_before_the_volume_check(self):
        code, text, calls = self.run_analyze(fail_at="ingest/outline.py", use_llm=False)
        self.assertEqual(code, 1)
        self.assertNotIn(self.actions.VOLUME_SCRIPT, [call[0] for call in calls])

    def test_chapter_analysis_runs_only_the_target_chapter(self):
        calls = []

        def fake_run(script, *args):
            calls.append((script, args))
            return 0, "ok"

        with (
            mock.patch.object(self.actions, "_run", side_effect=fake_run),
            mock.patch.object(self.actions._llm, "summary_line", return_value=""),
            mock.patch.object(self.actions._llm, "budget_line", return_value=""),
        ):
            code, text = self.actions.analyze(chapter="ch2-test.md")
        self.assertEqual(code, 0, text)
        self.assertEqual([call[0] for call in calls], ["ingest/chapters.py"])
        self.assertIn("--only", calls[0][1])
        self.assertIn("ch2-test.md", calls[0][1])
        self.assertIn("--force", calls[0][1])
        calls.clear()
        with (
            mock.patch.object(self.actions, "_run", side_effect=fake_run),
            mock.patch.object(self.actions._llm, "summary_line", return_value=""),
            mock.patch.object(self.actions._llm, "budget_line", return_value=""),
        ):
            llm_code, llm_text = self.actions.analyze(use_llm=True, chapter="ch2-test.md")
        self.assertEqual(llm_code, 0, llm_text)
        self.assertEqual([call[0] for call in calls], ["ingest/chapters.py"])
        self.assertEqual(calls[0][1], ("--llm", "--only", "ch2-test.md", "--force"))
        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            bad_code, bad_text = self.actions.analyze(chapter="missing.md")
        self.assertEqual(bad_code, 2)
        self.assertIn("unknown chapter", bad_text)


class DispatchRoutingTest(unittest.TestCase):
    """Every action name reaches its handler; the report actions share one path."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.actions = _fixture.load_module(self.root, "actions")

    def test_every_report_action_reaches_its_own_handler(self):
        seen = []
        for name in ("build", "check", "test", "print", "deliver"):
            with mock.patch.object(
                self.actions,
                name if name != "print" else "print_edition",
                side_effect=lambda on_line=None, n=name: (seen.append(n), (0, n))[1],
            ):
                code, text = self.actions._dispatch(name, on_progress=None)
            self.assertEqual((code, text), (0, name))
        self.assertEqual(seen, ["build", "check", "test", "print", "deliver"])

    def test_an_unknown_action_is_refused_with_the_known_list(self):
        code, text = self.actions._dispatch("nope")
        self.assertEqual(code, 2)
        self.assertIn("unknown action", text)


class StreamHelpersTest(unittest.TestCase):
    """Streaming, unbuffering and the heartbeat, each callable on its own."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.actions = _fixture.load_module(self.root, "actions")

    def test_a_command_gains_unbuffered_mode_once(self):
        env = {}
        self.assertEqual(
            self.actions._unbuffered(["python", "x.py"], env), ["python", "-u", "x.py"]
        )
        self.assertEqual(env["PYTHONUNBUFFERED"], "1")
        self.assertEqual(
            self.actions._unbuffered(["python", "-u", "x.py"], env), ["python", "-u", "x.py"]
        )

    def test_a_bare_command_is_left_alone(self):
        self.assertEqual(self.actions._unbuffered(["tool"], {}), ["tool"])

    def test_every_line_is_collected_and_forwarded(self):
        seen: list[str] = []
        chunks = self.actions._stream(iter(["one\n", "two\n"]), seen.append)
        self.assertEqual(chunks, ["one\n", "two\n"])
        self.assertEqual(seen, ["one", "two"])

    def test_a_raising_callback_does_not_stop_the_stream(self):
        def explode(_line: str) -> None:
            raise RuntimeError("ui gone")

        chunks = self.actions._stream(iter(["one\n", "two\n"]), explode)
        self.assertEqual(len(chunks), 2)

    def test_without_a_callback_the_lines_are_still_collected(self):
        self.assertEqual(self.actions._stream(iter(["only\n"]), None), ["only\n"])

    def test_the_heartbeat_reports_while_the_child_is_silent(self):
        seen: list[str] = []
        with mock.patch.object(self.actions, "HEARTBEAT_S", 0.02):
            finished, _thread = self.actions._heartbeat(seen.append, 0.0)
            time.sleep(0.08)
            finished.set()
        self.assertTrue(any("仍在执行" in line for line in seen))


class LlmBridgeTest(unittest.TestCase):
    """The status and spend lines the LLM layer feeds, when it can and cannot answer."""

    def setUp(self):
        self.actions = _fixture.load_module(BOOK_ROOT, "actions")

    def test_status_names_the_default_provider_and_its_scenarios(self):
        status = {
            "default_provider": "primary",
            "providers": ["primary", "secondary"],
            "scenarios": ["summary", "translate"],
        }
        with mock.patch.object(self.actions._llm, "status", return_value=status):
            code, text = self.actions.status()
        self.assertEqual(code, 0)
        self.assertIn("default=primary", text)
        self.assertIn("providers=primary, secondary", text)
        self.assertIn("scenarios : summary, translate", text)

    def test_a_spend_tally_that_cannot_be_read_is_not_an_error(self):
        with mock.patch.object(self.actions, "_run", return_value=(0, '{"count": 0}')):
            with mock.patch.object(self.actions._llm, "take_totals", return_value={}):
                with mock.patch.object(self.actions, "_llm_lines", return_value=""):
                    with mock.patch.object(
                        self.actions._llm,
                        "since",
                        side_effect=self.actions._llm.LLMError("ledger gone"),
                    ):
                        code, text = self.actions.analyze(use_llm=True)
        self.assertEqual(code, 0, text[-300:])
        self.assertIn("没有触发导读/小结润色", text)

    def test_llm_spend_in_the_round_suppresses_the_idle_note(self):
        with mock.patch.object(self.actions, "_run", return_value=(0, '{"count": 0}')):
            with mock.patch.object(self.actions._llm, "take_totals", return_value={}):
                with mock.patch.object(self.actions, "_llm_lines", return_value=""):
                    with mock.patch.object(
                        self.actions._llm,
                        "since",
                        return_value={"calls": 3},
                    ):
                        code, text = self.actions.analyze(use_llm=True)
        self.assertEqual(code, 0, text[-300:])
        self.assertNotIn("没有触发导读/小结润色", text)

    def test_plan_chapters_run_ends_with_the_llm_summary(self):
        rows = [
            {
                "prompt_tokens": 60,
                "completion_tokens": 40,
                "cost_display": 0.0123,
                "display_currency": "CNY",
            }
        ]
        with (
            mock.patch.object(self.actions, "_run", return_value=(0, "章节规划预览")) as run,
            mock.patch.object(self.actions._llm, "usage_cursor", return_value=("usage", 0)),
            mock.patch.object(self.actions._llm, "usage_since", return_value=rows) as since,
            mock.patch.object(self.actions._llm, "today_cost", return_value=0.0123),
            mock.patch.object(self.actions._llm, "display_currency", return_value="CNY"),
        ):
            code, text = self.actions.run("plan-chapters")
        self.assertEqual(code, 0)
        run.assert_called_once_with("ingest/chapter_plan.py", "--llm", "--dry-run")
        since.assert_called_once_with(("usage", 0))
        lines = text.strip().splitlines()
        self.assertEqual(lines[0], "章节规划预览")
        self.assertIn("LLM：本次 1 次调用，100 token（入 60 / 出 40）", lines[-1])
        self.assertIn("¥0.0123", lines[-1])

    def test_an_existing_llm_summary_line_is_not_duplicated(self):
        existing = "回答\nLLM：本次 1 次调用，10 token（入 6 / 出 4） ≈ ¥0.0100\n"
        with (
            mock.patch.object(self.actions, "_dispatch", return_value=(0, existing)),
            mock.patch.object(self.actions._llm, "usage_cursor", return_value=("usage", 0)),
            mock.patch.object(self.actions._llm, "usage_since") as since,
        ):
            code, text = self.actions.run("llm-ask", prompt="问")
        self.assertEqual(code, 0)
        self.assertEqual(text.count("LLM："), 1)
        since.assert_not_called()

    def test_an_llm_action_tracks_the_selected_book_before_dispatch(self):
        events = []

        def track():
            events.append("track")
            return ("usage", 0)

        def dispatch(*_args, **_kwargs):
            events.append("run")
            return (0, "")

        with (
            mock.patch.object(self.actions._llm, "session_track", side_effect=track),
            mock.patch.object(self.actions, "_dispatch", side_effect=dispatch),
            mock.patch.object(self.actions._llm, "usage_since", return_value=[]),
        ):
            self.actions.run("analyze")
        self.assertEqual(events, ["track", "run"])

    def test_a_non_llm_action_does_not_touch_the_usage_cursor(self):
        with (
            mock.patch.object(self.actions, "_dispatch", return_value=(0, "plain\n")),
            mock.patch.object(self.actions._llm, "usage_cursor") as cursor,
        ):
            code, text = self.actions.run("status")
        self.assertEqual((code, text), (0, "plain\n"))
        cursor.assert_not_called()

    def test_the_thin_action_wrappers_forward_their_step(self):
        with mock.patch.object(self.actions, "_make", return_value=(0, "ran")) as make:
            self.assertEqual(self.actions.check(), (0, "ran"))
            self.assertEqual(self.actions.test(), (0, "ran"))
            self.assertEqual(self.actions.doctor(), (0, "ran"))
        self.assertEqual(
            [call.args[0] for call in make.call_args_list], ["check", "test", "doctor"]
        )

    def test_content_check_runs_only_the_content_category(self):
        with mock.patch.object(self.actions, "_make", return_value=(0, "ok")) as make:
            self.assertEqual(self.actions.content_check(on_line=print), (0, "ok"))
        make.assert_called_once_with(
            "check", "--category", "content", "--keep-going", on_line=print
        )

    def test_artifact_check_runs_only_the_artifact_category(self):
        with mock.patch.object(self.actions, "_make", return_value=(0, "ok")) as make:
            self.assertEqual(self.actions.artifact_check(on_line=print), (0, "ok"))
        make.assert_called_once_with(
            "check", "--category", "artifact", "--keep-going", on_line=print
        )

    def test_content_audit_runs_only_the_content_contract(self):
        with mock.patch.object(self.actions, "_make", return_value=(0, "ok")) as make:
            self.assertEqual(self.actions.content_audit(on_line=print), (0, "ok"))
        make.assert_called_once_with("check", "--only", "content_contract", on_line=print)

    def test_run_binds_the_named_book_for_the_duration_of_the_action(self):
        cfg = object()
        sentinel = object()
        seen = {}

        def handler():
            seen["active"] = self.actions._config.current()
            return (0, "ok")

        with (
            mock.patch.dict(self.actions.DISPATCH, {"status": handler}),
            mock.patch.object(self.actions._config, "Config", return_value=cfg) as config_cls,
            mock.patch.object(self.actions._config, "_ACTIVE", sentinel),
            mock.patch.dict(self.actions._SELECTION, {"book": "", "edition": ""}),
        ):
            code, text = self.actions.run("status", book="/books/x", edition="abridged")
            self.assertIs(self.actions._config._ACTIVE, sentinel)
        self.assertEqual((code, text), (0, "ok"))
        config_cls.assert_called_once_with("/books/x", "abridged")
        self.assertIs(seen["active"], cfg)


class SnapshotActionBridgeTest(unittest.TestCase):
    """The snapshot actions: the table renders what the service returns, and nothing more."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        with open(os.path.join(self.root, "dist", "book.md"), "w", encoding="utf-8") as handle:
            handle.write("# 一\n")
        self.actions = _fixture.load_module(self.root, "actions")

    def test_an_empty_book_says_so_rather_than_printing_a_header(self):
        self.assertEqual(self.actions.run("snapshot-list"), (0, "这本书还没有快照\n"))
        self.assertEqual(self.actions.run("snapshot-trash-list"), (0, "回收站是空的\n"))

    def test_each_creation_row_freezes_the_half_it_names(self):
        for action, label in (
            ("snapshot-manuscript", "june"),
            ("snapshot-artifacts", "july"),
            ("snapshot-pair", "august"),
        ):
            code, text = self.actions.run(action, label=label)
            self.assertEqual(code, 0, text)
            self.assertIn("快照已建立", text)
        _code, listed = self.actions.run("snapshot-list")
        for label in ("june", "july", "august"):
            self.assertIn(label, listed)
        self.assertIn("同批", listed)
        self.assertIn("单边", listed)

    def test_a_taken_label_is_refused_with_the_services_sentence(self):
        self.assertEqual(self.actions.run("snapshot-artifacts", label="june")[0], 0)
        code, text = self.actions.run("snapshot-artifacts", label="june")
        self.assertEqual(code, 2)
        self.assertIn("已经存在", text)
        code, text = self.actions.run("snapshot-artifacts", label="june", suffix=True)
        self.assertEqual(code, 0, text)

    def test_delete_moves_one_into_the_trash_and_restore_puts_it_back(self):
        self.assertEqual(self.actions.run("snapshot-artifacts", label="june")[0], 0)
        code, text = self.actions.run("snapshot-delete", label="june")
        self.assertEqual(code, 0, text)
        self.assertIn("回收站", text)
        _code, listed = self.actions.run("snapshot-trash-list")
        self.assertIn("june", listed)
        code, text = self.actions.run("snapshot-restore", label="june")
        self.assertEqual(code, 0, text)
        self.assertIn("已恢复", text)

    def test_a_delete_or_restore_of_something_absent_is_code_two(self):
        for action in ("snapshot-delete", "snapshot-restore"):
            code, text = self.actions.run(action, label="nope")
            self.assertEqual(code, 2)
            self.assertIn("error:", text)

    def test_emptying_the_trash_reports_a_service_error_as_code_two(self):
        with mock.patch.object(
            self.actions.snapshots,
            "empty_trash",
            side_effect=self.actions.snapshots.SnapshotError("回收站坏了"),
        ):
            code, text = self.actions.run("snapshot-empty-trash")
        self.assertEqual(code, 2)
        self.assertIn("回收站坏了", text)

    def test_emptying_the_trash_reports_what_went(self):
        self.assertEqual(self.actions.run("snapshot-artifacts", label="june")[0], 0)
        self.assertEqual(self.actions.run("snapshot-delete", label="june")[0], 0)
        code, text = self.actions.run("snapshot-empty-trash")
        self.assertEqual(code, 0, text)
        self.assertIn("已清空回收站", text)
        self.assertIn("-june", text)
        self.assertEqual(self.actions.run("snapshot-empty-trash"), (0, "回收站已经是空的\n"))

    def test_the_comparison_of_an_absent_snapshot_names_it(self):
        code, text = self.actions.run("compare-snapshot", label="nope")
        self.assertEqual(code, 2)
        self.assertIn("没有名为 nope", text)
        detail = self.actions.snapshot_compare_detail("nope")
        self.assertEqual(detail["report"], "")
        self.assertEqual(detail["sides"], ())


class ArchiveActionsTest(unittest.TestCase):
    """The five archive verbs: what each one prints, and what it passes on."""

    def setUp(self):
        self.actions = _fixture.load_module(BOOK_ROOT, "actions")

    def test_the_listing_prints_a_row_per_copy_and_names_the_trash(self):
        one = {
            "date": "2026-12-01",
            "kinds": ["dist", "manuscript"],
            "files": 2,
            "bytes": 2 * 1048576,
            "retention_days": 45,
        }
        with (
            mock.patch.object(self.actions.archives, "list_archives", return_value=[one]),
            mock.patch.object(
                self.actions.archives, "trash", return_value=[{"path": "/a/.trash/x"}]
            ),
        ):
            code, text = self.actions.archive_list()
        self.assertEqual(code, 0)
        self.assertIn("2026-12-01", text)
        self.assertIn("产物 + 手稿", text)
        self.assertIn("2.0 MB", text)
        self.assertIn("回收站里还有 1 份", text)

    def test_the_listing_without_a_trash_reports_only_copies(self):
        one = {
            "date": "2026-12-01",
            "kinds": ["dist"],
            "files": 1,
            "bytes": 1048576,
            "retention_days": 45,
        }
        with (
            mock.patch.object(self.actions.archives, "list_archives", return_value=[one]),
            mock.patch.object(self.actions.archives, "trash", return_value=[]),
        ):
            code, text = self.actions.archive_list()
        self.assertEqual(code, 0)
        self.assertIn("2026-12-01", text)
        self.assertNotIn("回收站里还有", text)

    def test_an_empty_archive_says_so_and_does_not_fail(self):
        with mock.patch.object(self.actions.archives, "list_archives", return_value=[]):
            code, text = self.actions.archive_list()
        self.assertEqual(code, 0)
        self.assertIn("还没有归档副本", text)

    def test_an_unreadable_archive_tree_is_code_two(self):
        with mock.patch.object(
            self.actions.archives, "list_archives", side_effect=OSError("权限不足")
        ):
            code, text = self.actions.archive_list()
        self.assertEqual(code, 2)
        self.assertIn("权限不足", text)

    def test_delete_names_where_the_copy_went(self):
        with mock.patch.object(
            self.actions.archives,
            "delete",
            return_value={
                "date": "2026-12-01",
                "moved_to": "/a/.trash/d",
                "trash": "a/.trash",
                "remaining": 3,
            },
        ):
            code, text = self.actions.archive_delete("2026-12-01")
        self.assertEqual(code, 0)
        self.assertIn("已移进归档回收站", text)
        self.assertIn("还剩下 3 份", text)

    def test_delete_refuses_a_date_that_is_not_there(self):
        with mock.patch.object(
            self.actions.archives,
            "delete",
            side_effect=self.actions.archives.ArchiveError("没有这一份"),
        ):
            code, text = self.actions.archive_delete("2020-01-01")
        self.assertEqual(code, 2)
        self.assertIn("没有这一份", text)

    def test_the_trash_listing_prints_rows_and_the_two_commands(self):
        gone = {
            "entry": "2026-12-01-20261202-101010",
            "date": "2026-12-01",
            "files": 1,
            "bytes": 1048576,
        }
        with mock.patch.object(self.actions.archives, "trash", return_value=[gone]):
            code, text = self.actions.archive_trash_list()
        self.assertEqual(code, 0)
        self.assertIn("2026-12-01-20261202-101010", text)
        self.assertIn("archive-restore", text)
        with mock.patch.object(self.actions.archives, "trash", return_value=[]):
            code, text = self.actions.archive_trash_list()
        self.assertIn("是空的", text)
        with mock.patch.object(self.actions.archives, "trash", side_effect=OSError("坏")):
            code, text = self.actions.archive_trash_list()
        self.assertEqual(code, 2)

    def test_each_archive_verb_is_reachable_through_run(self):
        cases = {
            "archive-list": ("list_archives", []),
            "archive-delete": (
                "delete",
                {"date": "d", "moved_to": "m", "trash": "t", "remaining": 0},
            ),
            "archive-trash-list": ("trash", []),
            "archive-restore": ("restore", {"entry": "e", "date": "2026-12-01"}),
            "archive-empty-trash": ("empty_trash", []),
        }
        for action, (service, value) in cases.items():
            with (
                self.subTest(action=action),
                mock.patch.object(self.actions.archives, service, return_value=value),
            ):
                code, text = self.actions.run(action, date="2026-12-01")
            self.assertEqual(code, 0, text)

    def test_restore_and_empty_run_their_verbs(self):
        with mock.patch.object(
            self.actions.archives, "restore", return_value={"entry": "e", "date": "2026-12-01"}
        ):
            code, text = self.actions.archive_restore("e")
        self.assertEqual((code, "已恢复" in text), (0, True))
        with mock.patch.object(
            self.actions.archives,
            "restore",
            side_effect=self.actions.archives.ArchiveError("没有 e"),
        ):
            self.assertEqual(self.actions.archive_restore("e")[0], 2)
        with mock.patch.object(self.actions.archives, "empty_trash", return_value=["a", "b"]):
            code, text = self.actions.archive_empty_trash()
        self.assertEqual(code, 0)
        self.assertIn("2 份", text)
        with mock.patch.object(
            self.actions.archives,
            "empty_trash",
            side_effect=self.actions.archives.ArchiveError("越界"),
        ):
            self.assertEqual(self.actions.archive_empty_trash()[0], 2)


class AnalyzeMarkersTest(unittest.TestCase):
    """The preview action: `chapters.py --insert-markers`, never `--apply`."""

    def setUp(self):
        self.actions = _fixture.load_module(BOOK_ROOT, "actions")

    def test_it_offers_the_marker_preview_and_writes_nothing(self):
        seen: list[list[str]] = []

        def fake_run(script, *args):
            seen.append([script, *args])
            return 0, "预览"

        with mock.patch.object(self.actions, "_run", side_effect=fake_run):
            code, text = self.actions.run("analyze-markers")
        self.assertEqual(code, 0, text)
        chapters = [argv for argv in seen if argv[0].endswith("chapters.py")]
        self.assertEqual(len(chapters), 1)
        self.assertIn("--insert-markers", chapters[0])
        self.assertNotIn("--apply", chapters[0])


if __name__ == "__main__":
    unittest.main()
