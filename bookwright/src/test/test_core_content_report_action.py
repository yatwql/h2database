#!/usr/bin/env python3
"""content-report action: dispatch, json switch, CLI kwargs and failure pass-through."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()


class ContentReportActionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.actions = _fixture.load_module(self.root, "actions")

    def test_the_action_is_advertised_and_wired(self):
        self.assertEqual(self.actions.ACTIONS["content-report"], "产物与手稿的全维度分析报告")
        self.assertIs(self.actions.DISPATCH["content-report"], self.actions.content_report)

    def test_run_returns_the_markdown_report_text(self):
        with mock.patch.object(self.actions, "_run", return_value=(0, "# 报告\n")) as run:
            code, text = self.actions.run("content-report")
        self.assertEqual((code, text), (0, "# 报告\n"))
        self.assertEqual(run.call_args.args, ("audit/content_report.py",))
        self.assertIsNone(run.call_args.kwargs.get("on_line"))

    def test_json_is_passed_to_the_report_script(self):
        with mock.patch.object(self.actions, "_run", return_value=(0, '{"ok": true}')) as run:
            code, text = self.actions.run("content-report", json=True)
        self.assertEqual((code, text), (0, '{"ok": true}'))
        self.assertEqual(run.call_args.args, ("audit/content_report.py", "--json"))
        with mock.patch.object(self.actions, "_run", return_value=(0, "# 报告\n")) as run:
            self.actions.run("content-report", width=72)
        self.assertEqual(
            run.call_args.args, ("audit/content_report.py", "--width", "72")
        )

    def test_on_progress_is_forwarded_as_on_line(self):
        def show(_line):
            return None

        with mock.patch.object(self.actions, "_run", return_value=(0, "")) as run:
            self.actions.run("content-report", on_progress=show)
        self.assertIs(run.call_args.kwargs["on_line"], show)

    def test_a_failing_report_keeps_its_code_and_text(self):
        with mock.patch.object(self.actions, "_run", return_value=(1, "error: 审计失败\n")):
            code, text = self.actions.run("content-report")
        self.assertEqual((code, text), (1, "error: 审计失败\n"))


class ContentReportCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        for name in ("BOOKS_DIR", "BOOK_ROOT"):
            previous = os.environ.get(name)
            os.environ.pop(name, None)
            self.addCleanup(
                lambda n=name, v=previous: (
                    os.environ.__setitem__(n, v) if v is not None else os.environ.pop(n, None)
                )
            )
        self.cli = _fixture.load_module(self.root, "cli")
        self.calls: list[tuple[str, dict]] = []
        patcher = mock.patch.object(
            self.cli.actions,
            "run",
            side_effect=lambda action, **kwargs: self.calls.append((action, kwargs)) or (0, ""),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def switches(self) -> dict:
        """The action kwargs without the book selection every call carries."""
        return {
            key: value for key, value in self.calls[0][1].items() if key not in ("book", "edition")
        }

    def test_cli_requests_markdown_by_default(self):
        self.cli.main(["content-report"])
        self.assertEqual(self.calls[0][0], "content-report")
        self.assertEqual(self.switches(), {"json": False})
        self.assertTrue(self.calls[0][1]["book"].endswith(os.path.basename(self.root)))

    def test_cli_passes_the_json_switch(self):
        self.cli.main(["content-report", "--json"])
        self.assertEqual(self.calls[0][0], "content-report")
        self.assertEqual(self.switches(), {"json": True})

    def test_json_is_refused_on_other_actions(self):
        for action in ("status", "build", "check"):
            with self.subTest(action=action):
                self.calls.clear()
                stderr = io.StringIO()
                with redirect_stderr(stderr):
                    self.assertEqual(self.cli.main([action, "--json"]), 2)
                self.assertEqual(self.calls, [])
                self.assertIn("--json", stderr.getvalue())

    def test_cli_returns_the_action_failure_code_and_output(self):
        with mock.patch.object(self.cli.actions, "run", return_value=(1, "error: 审计失败\n")):
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = self.cli.main(["content-report"])
        self.assertEqual(code, 1)
        self.assertEqual(stdout.getvalue(), "error: 审计失败\n")


if __name__ == "__main__":
    unittest.main()
