#!/usr/bin/env python3
"""Gate trace: the testplan and make.py must name the same gates."""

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

BOOK_ROOT = _fixture.BOOK_ROOT


class GateTraceTest(unittest.TestCase):
    def setUp(self):
        # gate_trace inspects the real testplan and make.py, not a fixture book
        self.trace = _fixture.load_module(BOOK_ROOT, "gate_trace")

    def test_steps_reads_the_step_table_with_its_group(self):
        wired = self.trace.steps()
        self.assertIn("architecture", wired)
        script, group = wired["architecture"]
        self.assertTrue(script.endswith("check_architecture.py"))
        self.assertEqual(group, "verify")
        self.assertEqual(wired["to_html"][1], "build")

    def test_testplan_scripts_lists_documented_names(self):
        documented = self.trace.testplan_scripts()
        self.assertTrue(documented)
        self.assertTrue(all(name.endswith(".py") for name in documented))

    def test_available_lists_source_relative_paths(self):
        present = self.trace.available()
        self.assertTrue(present)
        self.assertIn("audit/structure.py", present)
        self.assertTrue(all(not os.path.isabs(path) for path in present))

    def test_the_script_patterns_name_the_layer_enum_not_a_hand_written_list(self):
        """Both patterns recognise a layer by asking `lib/_layers.py` for its names.

        A regex cannot import a tuple, so it composes the enum's text; the guard here
        is that the directory set is the enum's (`lib` plus the sibling layers) and not
        a second spelling that a new layer would miss.
        """
        enum = self.trace._layers
        self.assertIn(enum.alternation(enum.SCRIPT_DIRS), self.trace.SCRIPT_RE.pattern)
        self.assertIn(enum.alternation(enum.SIBLINGS), self.trace.STEP_RE.pattern)
        named = set(self.trace.SCRIPT_RE.findall("`audit/structure.py` `app/cli.py`"))
        self.assertEqual(named, {"audit/structure.py"})

    def test_main_passes_on_the_real_tree(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.trace.main([])
        self.assertEqual(code, 0, buffer.getvalue()[-300:])
        self.assertRegex(buffer.getvalue(), r"✅|OK|通过|PASS")
        self.assertTrue(buffer.getvalue())

    def test_json_output_lists_problems(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = self.trace.main(["--json"])
        payload = json.loads(buffer.getvalue())
        self.assertEqual(code, 0)
        self.assertIn("problems", payload)

    def test_a_documented_gate_missing_from_make_is_reported(self):
        with (
            mock.patch.object(self.trace, "steps", return_value={}),
            mock.patch.object(
                self.trace,
                "testplan_scripts",
                return_value={os.path.join(BOOK_ROOT, "src/python/audit/traces.py")},
            ),
            mock.patch.object(
                self.trace,
                "available",
                return_value={os.path.join(BOOK_ROOT, "src/python/audit/traces.py")},
            ),
        ):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = self.trace.main([])
        self.assertEqual(code, 1)
        self.assertIn("make.py does not run it", buffer.getvalue())

    def test_a_build_step_without_a_testplan_row_is_not_a_finding(self):
        # a build step is a place in the pipeline, not a judgement: the quality manual
        # carries only the steps that answer a quality question
        with (
            mock.patch.object(
                self.trace, "steps", return_value={"to_html": ("render/to_html.py", "build")}
            ),
            mock.patch.object(self.trace, "testplan_scripts", return_value=set()),
            mock.patch.object(self.trace, "available", return_value={"render/to_html.py"}),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.trace.main([]), 0)

    def test_a_verify_step_without_a_testplan_row_is_a_finding(self):
        with (
            mock.patch.object(
                self.trace, "steps", return_value={"structure": ("audit/structure.py", "verify")}
            ),
            mock.patch.object(self.trace, "testplan_scripts", return_value=set()),
            mock.patch.object(self.trace, "available", return_value={"audit/structure.py"}),
        ):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = self.trace.main([])
        self.assertEqual(code, 1)
        self.assertIn("is not described in testplan.md", buffer.getvalue())

    def test_every_judging_step_of_the_real_tree_is_documented(self):
        judging = [
            name for name, (_script, group) in self.trace.steps().items() if group == "verify"
        ]
        documented = {os.path.basename(path) for path in self.trace.testplan_scripts()}
        undocumented = [
            name
            for name in judging
            if os.path.basename(self.trace.steps()[name][0]) not in documented
        ]
        self.assertEqual(undocumented, [])

    def test_a_missing_script_is_reported(self):
        ghost = os.path.join(BOOK_ROOT, "src/python/audit/ghost.py")
        with (
            mock.patch.object(self.trace, "steps", return_value={"ghost": (ghost, "verify")}),
            mock.patch.object(self.trace, "testplan_scripts", return_value=set()),
            mock.patch.object(self.trace, "available", return_value=set()),
        ):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = self.trace.main([])
        self.assertEqual(code, 1)
        self.assertIn("missing script", buffer.getvalue())

    def test_a_documented_script_that_is_absent_is_reported(self):
        present = os.path.join(BOOK_ROOT, "src/python/audit/traces.py")
        ghost = os.path.join(BOOK_ROOT, "src/python/audit/ghost.py")
        with (
            mock.patch.object(self.trace, "steps", return_value={"traces": (present, "verify")}),
            mock.patch.object(self.trace, "testplan_scripts", return_value={ghost}),
            mock.patch.object(self.trace, "available", return_value={present}),
        ):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = self.trace.main([])
        self.assertEqual(code, 1)
        self.assertIn("testplan.md names a missing script", buffer.getvalue())

    def test_script_entrypoint_reports_through_the_error_wrapper(self):
        code, out = _fixture.run_inproc(BOOK_ROOT, "gate_trace.py", "--json")
        self.assertEqual(code, 0, out[-300:])
        self.assertIn('"gates"', out)

    def test_tiers_reads_the_mode_table_with_its_steps(self):
        table = self.trace.tiers()
        self.assertEqual(table["p0"], ("lint", "fast-gates", "tests"))
        self.assertEqual(table["p1"], ("build", "lint", "gates", "artifact-gates", "tests"))
        self.assertIn("quick", table)

    def test_the_mode_pattern_reads_a_table_that_spans_lines(self):
        text = 'ALIASES = {"fast": "p0"}\nMODES = {\n    "p2": (\n        "release gate",\n        ("build", "slow"),\n    ),\n}\n'
        block = self.trace.MODES_BLOCK_RE.search(text)
        self.assertEqual(
            self.trace.MODES_RE.findall(block.group(0)), [("p2", '"build", "slow"')]
        )

    def test_the_executable_step_vocabulary_is_the_code_not_a_second_list(self):
        executable = self.trace.runnable()
        named = {step for steps in self.trace.tiers().values() for step in steps}
        self.assertTrue(named <= executable)
        # most tier steps are the runner's own, not a `make.py` step
        self.assertIn("slow", executable)
        self.assertNotIn("slow", self.trace.steps())

    def test_every_step_a_tier_names_can_be_run(self):
        # `p0` is deliberately not a subset of `p1` and `quick` is a union of the scoped
        # steps, so what is asserted is executability, never containment: this is the
        # whole green claim about the tiers.
        self.assertEqual(
            self.trace.tier_problems(self.trace.tiers(), self.trace.aliases()), []
        )

    def test_a_tier_naming_a_step_nothing_runs_names_the_tier_and_the_step(self):
        with mock.patch.object(self.trace, "mode_names", return_value=[]):
            problems = self.trace.tier_problems({"p1": ("build", "gates-lite")}, {})
        self.assertEqual(len(problems), 1)
        self.assertIn('tier "p1"', problems[0])
        self.assertIn('"gates-lite"', problems[0])

    def test_the_delivery_chapter_states_at_least_one_tier_step_set(self):
        # a document side that reads nothing would pass forever; the Windows row
        # (`check.ps1 p0 --only "lint,fast-gates"`) is the claim this parser has to find
        claims = self.trace.tier_step_claims(
            set(self.trace.tiers()) | set(self.trace.aliases())
        )
        self.assertIn(("p0", ("lint", "fast-gates")), [(tier, s) for _l, tier, s in claims])

    def test_a_documented_step_set_the_modes_contradict_names_both_sides(self):
        chapter = '## 1. x\n| 检查 | `check.ps1 p0 --only "lint,gates"` |\n\n## 2. y\n'
        with mock.patch.object(
            self.trace, "delivery_chapter", return_value=(41, chapter)
        ):
            problems = self.trace.tier_problems(
                {"p0": ("lint", "fast-gates", "tests")}, self.trace.aliases()
            )
        self.assertEqual(len(problems), 1)
        self.assertIn("testplan.md:42", problems[0])
        self.assertIn('gives tier "p0" the steps gates', problems[0])
        self.assertIn("MODES runs lint, fast-gates, tests", problems[0])

    def test_a_line_naming_two_tiers_makes_no_step_set_claim(self):
        chapter = '## 1. x\n`deliver` still runs in `p2`; `p1` produces nothing\n\n## 2. y\n'
        with mock.patch.object(
            self.trace, "delivery_chapter", return_value=(41, chapter)
        ):
            self.assertEqual(
                self.trace.tier_problems(self.trace.tiers(), self.trace.aliases()), []
            )

    def test_a_printed_mode_the_runner_does_not_have_is_reported(self):
        chapter = "## 1. x\n| 工具链代码 | `--mode p3` |\n\n## 2. y\n"
        with mock.patch.object(
            self.trace, "delivery_chapter", return_value=(41, chapter)
        ):
            problems = self.trace.tier_problems(self.trace.tiers(), self.trace.aliases())
        self.assertEqual(len(problems), 1)
        self.assertIn("`--mode p3`", problems[0])

    def test_auto_is_a_request_not_a_tier(self):
        chapter = "## 1. x\n钩子调 `--mode auto --staged`\n\n## 2. y\n"
        with mock.patch.object(
            self.trace, "delivery_chapter", return_value=(41, chapter)
        ):
            self.assertEqual(
                self.trace.tier_problems(self.trace.tiers(), self.trace.aliases()), []
            )

    def test_a_table_the_pattern_cannot_read_is_empty(self):
        with mock.patch.object(self.trace._fsutil, "read_text", return_value="MODES = {\n"):
            self.assertEqual(self.trace.tiers(), {})
            self.assertEqual(self.trace.aliases(), {})

    def test_a_testplan_without_the_delivery_chapter_makes_no_claim(self):
        with mock.patch.object(self.trace._fsutil, "read_text", return_value="# 计划\n"):
            self.assertEqual(self.trace.delivery_chapter(), (0, ""))
            self.assertEqual(self.trace.mode_names(), [])
            self.assertEqual(self.trace.tier_step_claims({"p0"}), [])

    def test_a_mode_table_the_gate_cannot_read_is_reported(self):
        # a table the patterns no longer match must be a finding, not a silent pass
        with mock.patch.object(self.trace, "tiers", return_value={}):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = self.trace.main([])
        self.assertEqual(code, 1)
        self.assertIn("no MODES table", buffer.getvalue())


class ReportToolTraceTest(unittest.TestCase):
    """A measurement tool may be documented without a gate behind it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp.name), "gate_trace")

    def test_a_report_tool_is_not_reported_as_untraceable(self):
        report = sorted(self.mod._entries.REPORT_TOOLS)[0]
        with (
            mock.patch.object(self.mod, "steps", return_value={"demo": ("audit/demo.py", "build")}),
            mock.patch.object(self.mod, "testplan_scripts", return_value={report, "audit/demo.py"}),
            mock.patch.object(self.mod, "delivery_chapter", return_value=(0, "")),
            mock.patch.object(self.mod, "available", return_value={report, "audit/demo.py"}),
            mock.patch("builtins.print"),
        ):
            self.assertEqual(self.mod.main([]), 0)


if __name__ == "__main__":
    unittest.main()
