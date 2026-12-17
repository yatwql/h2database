#!/usr/bin/env python3
"""Comparing with a snapshot: the side to measure comes from what the snapshot carries."""

from __future__ import annotations

import unittest
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = _fixture.BOOK_ROOT

MANUSCRIPT = {
    "label": "2026-06-15-june-manuscript",
    "kind": "manuscript",
    "holds": "manuscript",
    "companions": [],
}
ARTIFACTS = {
    "label": "2026-06-15-june",
    "kind": "artifacts",
    "holds": "artifacts",
    "companions": [],
}
PAIR = {
    "label": "2026-06-15-june",
    "kind": "pair",
    "holds": "artifacts",
    "companions": ["2026-06-15-june-manuscript"],
}


class SideSelectionTest(unittest.TestCase):
    """A snapshot is compared on the half it holds — never on the one it does not."""

    @classmethod
    def setUpClass(cls):
        cls.service = _fixture.load_module(BOOK_ROOT, "snapshot_compare")

    def test_a_manuscript_snapshot_compares_the_manuscript_only(self):
        self.assertEqual(self.service.sides(MANUSCRIPT), ("manuscript",))

    def test_an_artifacts_snapshot_compares_the_artifacts_only(self):
        self.assertEqual(self.service.sides(ARTIFACTS), ("artifacts",))

    def test_a_pair_compares_both_sides(self):
        self.assertEqual(self.service.sides(PAIR), ("manuscript", "artifacts"))

    def test_a_single_sided_snapshot_asks_for_its_side_alone(self):
        args = self.service.argv(MANUSCRIPT, "/tmp/report.md")
        self.assertEqual(args[:2], ["--side", "manuscript"])
        self.assertNotIn("--artifacts", args)
        self.assertEqual(args[args.index("--manuscript") + 1], "2026-06-15-june-manuscript")

    def test_a_pair_names_each_half_by_its_own_label(self):
        args = self.service.argv(PAIR, "/tmp/report.md")
        self.assertEqual(args[:2], ["--side", "both"])
        self.assertEqual(args[args.index("--manuscript") + 1], "2026-06-15-june-manuscript")
        self.assertEqual(args[args.index("--artifacts") + 1], "2026-06-15-june")
        self.assertEqual(args[-2:], ["--report", "/tmp/report.md"])

    def test_the_report_is_named_after_the_snapshot(self):
        path = self.service.report_path("2026-06-15-june")
        self.assertTrue(path.endswith("compare-2026-06-15-june.md"), path)

    def test_a_slug_layout_label_does_not_become_a_directory(self):
        # `<book>/<label>` is one label, not a path: the report stays in the reports dir
        path = self.service.report_path("test-book/2026-06-15")
        self.assertEqual(path.count("/"), self.service.report_path("x").count("/"))
        self.assertTrue(path.endswith("compare-test-book-2026-06-15.md"), path)


class CompareRunTest(unittest.TestCase):
    """The runner is handed the request; the service words what came back."""

    @classmethod
    def setUpClass(cls):
        cls.service = _fixture.load_module(BOOK_ROOT, "snapshot_compare")

    def test_a_comparison_returns_the_report_text_and_the_file_it_landed_in(self):
        seen: list[list[str]] = []

        def runner(args):
            seen.append(args)
            return 0, "报告正文\n报告已保存：reports/compare-june.md\n"

        with mock.patch.object(self.service.snapshots, "find", return_value=PAIR):
            result = self.service.compare("june", runner)
        self.assertEqual(result["code"], 0)
        self.assertEqual(result["sides"], ("manuscript", "artifacts"))
        self.assertTrue(result["report"].endswith("compare-2026-06-15-june.md"), result["report"])
        self.assertIn("报告正文", result["text"])
        self.assertEqual(seen[0][:2], ["--side", "both"])

    def test_a_refused_comparison_names_no_file(self):
        with mock.patch.object(self.service.snapshots, "find", return_value=ARTIFACTS):
            result = self.service.compare("june", lambda args: (2, "error: 没有可比的读数\n"))
        self.assertEqual(result["code"], 2)
        self.assertEqual(result["report"], "")

    def test_an_unknown_snapshot_is_the_services_own_refusal(self):
        refusal = self.service.snapshots.SnapshotError("没有名为 x 的快照")
        with mock.patch.object(self.service.snapshots, "find", side_effect=refusal):
            with self.assertRaises(self.service.snapshots.SnapshotError):
                self.service.compare("x", lambda args: (0, ""))


class ActionBridgeTest(unittest.TestCase):
    """The action table renders the service's answer; a refusal stays a refusal."""

    def setUp(self):
        self.actions = _fixture.load_module(BOOK_ROOT, "actions")

    def test_the_action_reports_the_text_and_where_the_report_went(self):
        detail = {"label": "june", "sides": ("manuscript",), "code": 0, "text": "报告\n", "report": "/r.md"}
        with mock.patch.object(self.actions.compare_service, "compare", return_value=detail):
            code, text = self.actions.run("compare-snapshot", label="june")
        self.assertEqual(code, 0)
        self.assertIn("报告", text)

    def test_the_detail_carries_the_report_path_for_a_page_to_show(self):
        detail = {"label": "june", "sides": ("artifact",), "code": 0, "text": "报告\n", "report": "/r.md"}
        with mock.patch.object(self.actions.compare_service, "compare", return_value=detail):
            result = self.actions.snapshot_compare_detail("june")
        self.assertEqual(result["report"], "/r.md")

    def test_an_unknown_snapshot_is_answered_with_the_services_sentence(self):
        refusal = self.actions.snapshots.SnapshotError("没有名为 x 的快照；这本书有：june")
        with mock.patch.object(self.actions.compare_service, "compare", side_effect=refusal):
            code, text = self.actions.run("compare-snapshot", label="x")
        self.assertEqual(code, 2)
        self.assertIn("没有名为 x 的快照", text)

    def test_the_label_reaches_the_service(self):
        with mock.patch.object(
            self.actions.compare_service, "compare", return_value={"code": 0, "text": "", "report": "", "sides": (), "label": ""}
        ) as compare:
            self.actions.run("compare-snapshot", label="june")
        self.assertEqual(compare.call_args.args[0], "june")
