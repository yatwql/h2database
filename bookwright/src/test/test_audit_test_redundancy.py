#!/usr/bin/env python3
"""Test-hygiene gate: duplicate bodies, missing assertions, dead cases."""

from __future__ import annotations

import ast
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _fixture

_fixture.ensure_tools_path()

BOOK_ROOT = _fixture.BOOK_ROOT

TAGS = ("layer:audit", "tier:fast")


class LooseBaselineTest(unittest.TestCase):
    """Candidates are judged by what they accept, and the backlog is a file."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.mod = _fixture.load_module(_fixture.build_book(self.tmp), "test_redundancy")

    def write_case(self, body: str) -> None:
        path = os.path.join(self.tmp, "src", "test", "test_loose.py")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)

    def test_a_case_with_only_an_exit_code_check_is_a_candidate(self):
        self.write_case(
            "import unittest\n\n"
            "class T(unittest.TestCase):\n"
            "    def test_x(self):\n"
            "        code = 1\n"
            "        self.assertIn(code, (0, 1))\n"
        )
        found = self.mod.loose_candidates(os.path.join(self.tmp, "src", "test"))
        self.assertEqual([item["case"] for item in found], ["test_x"])

    def test_a_missing_or_broken_baseline_reads_as_empty(self):
        with open(os.path.join(self.tmp, "broken.json"), "w", encoding="utf-8") as handle:
            handle.write("{not json")
        for name, present in (("absent.json", False), ("broken.json", True)):
            with self.subTest(name=name):
                self.assertEqual(
                    self.mod.load_baseline(os.path.join(self.tmp, name)), set(), present
                )

    def test_a_baseline_entry_that_stopped_matching_is_reported_as_stale(self):
        baseline = os.path.join(self.tmp, "data", "baselines", "test-redundancy.json")
        os.makedirs(os.path.dirname(baseline), exist_ok=True)
        with open(baseline, "w", encoding="utf-8") as fh:
            json.dump({"accepted": ["LOOSE-ASSERT::bookwright/src/test/test_gone.py::test_gone"]}, fh)
        self.assertEqual(
            self.mod.load_baseline(baseline),
            {"LOOSE-ASSERT::bookwright/src/test/test_gone.py::test_gone"},
        )
        self.assertEqual(
            self.mod.finding_key(
                {"kind": "LOOSE-ASSERT", "file": "a.py", "case": "test_x", "detail": ""}
            ),
            "LOOSE-ASSERT::a.py::test_x",
        )

    def test_the_baseline_is_written_under_the_shared_envelope(self):
        path = os.path.join(self.tmp, "data", "baselines", "test-redundancy.json")
        finding = {
            "kind": "SUBSUMED",
            "file": "bookwright/src/test/test_narrow.py",
            "module": "widget",
            "line": 1,
            "detail": "narrow restates broad",
        }
        self.mod.save_baseline([finding], path)
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        self.assertEqual(payload["schema"], 1)
        self.assertEqual(payload["gate"], "test-redundancy")
        self.assertEqual(payload["kind"], "accepted")
        self.assertEqual(payload["keyed_by"], "kind::file::case-or-module")
        self.assertIn("note", payload)
        self.assertEqual(payload["accepted"], ["SUBSUMED::bookwright/src/test/test_narrow.py::widget"])


class TestRedundancyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "test_redundancy")

    def suite(self, name: str, body: str) -> None:
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)

    def analyse(self) -> list[dict]:
        return self.mod.analyse(self.tmp.name)

    def kinds(self) -> list[str]:
        return [item["kind"] for item in self.analyse()]

    def test_a_single_well_formed_case_is_clean(self):
        self.suite(
            "test_one.py",
            "import unittest\n\n\nclass WidgetTest(unittest.TestCase):\n"
            "    def test_runs(self):\n"
            "        self.assertEqual(1, 1)\n",
        )
        self.assertEqual(self.analyse(), [])

    def widget_suite(self, name: str, symbols: list[str]) -> None:
        body = "import _fixture\n\n\nclass WidgetTest(unittest.TestCase):\n"
        body += "    def test_" + name.removesuffix(".py") + "(self):\n"
        body += '        mod = _fixture.load_module(ROOT, "widget")\n'
        for symbol in symbols:
            body += f'        self.assertEqual(mod.{symbol}("a"), 1)\n'
        self.suite(name, body)

    def test_a_suite_that_only_restates_another_is_reported(self):
        self.widget_suite(
            "test_broad.py", ["parse", "compare", "describe", "targets", "write_back"]
        )
        self.widget_suite("test_narrow.py", ["parse", "compare", "describe", "targets"])
        findings = [item for item in self.analyse() if item["kind"] == "SUBSUMED"]
        self.assertEqual(len(findings), 1)
        self.assertIn("test_narrow.py", findings[0]["file"])
        self.assertIn("test_broad.py", findings[0]["detail"])

    def test_a_suite_with_a_symbol_of_its_own_is_not_subsumed(self):
        self.widget_suite("test_broad.py", ["parse", "compare", "describe", "targets"])
        self.widget_suite("test_own.py", ["parse", "compare", "write_back"])
        self.assertEqual([i for i in self.analyse() if i["kind"] == "SUBSUMED"], [])

    def test_an_end_to_end_suite_is_not_a_restatement(self):
        """A suite that drives `main` or a subprocess tests behaviour, not helpers.

        The scan compares *symbols exercised*, which made every CLI-level suite look
        like a copy of the unit module covering the same helpers — three of them were
        parked in the accepted baseline instead of being deleted, because deleting
        would have dropped the only end-to-end coverage of the entry point.
        """
        self.widget_suite("test_broad.py", ["parse", "compare", "describe", "targets"])
        self.suite(
            "test_cli.py",
            "import _fixture\n\n\nclass CliTest(unittest.TestCase):\n"
            "    def test_it_runs(self):\n"
            "        self.assertEqual(mod.parse(1), 1)\n"
            "        self.assertEqual(mod.compare(1), 1)\n"
            "        self.assertEqual(mod.describe(1), 1)\n"
            "        self.assertEqual(mod.targets(1), 1)\n"
            "        self.assertEqual(mod.main([]), 0)\n",
        )
        self.assertEqual([i for i in self.analyse() if i["kind"] == "SUBSUMED"], [])

    def test_a_handful_of_shared_symbols_is_not_evidence_of_a_copy(self):
        self.widget_suite("test_broad.py", ["parse", "compare", "describe", "targets"])
        self.widget_suite("test_thin.py", ["parse"])
        self.assertEqual([i for i in self.analyse() if i["kind"] == "SUBSUMED"], [])

    def test_a_suite_that_does_not_parse_is_skipped_by_the_subsumption_scan(self):
        self.suite("test_broken.py", "def (:\n")
        self.assertEqual(self.mod.subsumed(self.tmp.name), [])

    def test_only_module_bindings_count_as_module_access(self):
        tree = ast.parse(
            'd["k"] = 1\nf().parse(1)\nx = _fixture.load_module(R, "w")\nx.parse(1)\n'
            'self.mod = _fixture.load_module(R, "w")\nself.mod.parse(1)\n'
        )
        self.assertEqual(self.mod._module_aliases(tree), {"x": "w", "self.mod": "w"})
        subscript, call = tree.body[0], tree.body[1]
        assert isinstance(subscript, ast.Assign)  # narrows for the type checker
        assert isinstance(call, ast.Expr) and isinstance(call.value, ast.Call)
        self.assertEqual(self.mod._target_name(subscript.targets[0]), "")
        self.assertEqual(self.mod._target_name(call.value.func), "")

    def test_every_way_a_suite_binds_a_module_is_followed(self):
        tree = ast.parse(
            "from importlib import import_module\n"
            'a = self.module("widget")\n'
            'b = importlib.import_module("pkg.widget")\n'
            'c = other.module("not-a-module")\n'
        )
        self.assertEqual(self.mod._module_aliases(tree), {"a": "widget", "b": "widget"})

    def self_bound_suite(self, name: str, symbols: list[str]) -> None:
        body = "import _fixture\n\n\nclass WidgetTest(unittest.TestCase):\n"
        body += "    def setUp(self):\n"
        body += '        self.mod = _fixture.load_module(ROOT, "widget")\n'
        body += "    def test_" + name.removesuffix(".py") + "(self):\n"
        for symbol in symbols:
            body += f'        self.assertEqual(self.mod.{symbol}("a"), 1)\n'
        self.suite(name, body)

    def test_a_suite_that_reaches_the_module_through_self_mod_is_judged(self):
        self.self_bound_suite(
            "test_broad.py", ["parse", "compare", "describe", "targets", "write_back"]
        )
        self.self_bound_suite("test_narrow.py", ["parse", "compare", "describe", "targets"])
        findings = [item for item in self.analyse() if item["kind"] == "SUBSUMED"]
        self.assertEqual(len(findings), 1)
        self.assertIn("test_narrow.py", findings[0]["file"])
        self.assertEqual(findings[0]["module"], "widget")

    def test_a_loose_check_is_judged_by_what_it_accepts_not_its_spelling(self):
        self.suite(
            "test_loose.py",
            "import unittest\n\n\nclass WidgetTest(unittest.TestCase):\n"
            "    def test_attribute(self):\n"
            "        result = object()\n"
            "        self.assertIn(result.returncode, {0, 1})\n"
            "    def test_bare_assert(self):\n"
            "        code = 1\n"
            "        assert code in (0, 1)\n",
        )
        found = self.mod.loose_candidates(self.tmp.name)
        self.assertEqual([item["case"] for item in found], ["test_attribute", "test_bare_assert"])

    def test_a_case_that_pins_the_outcome_is_not_loose(self):
        self.suite(
            "test_pinned.py",
            "import unittest\n\n\nclass WidgetTest(unittest.TestCase):\n"
            "    def test_pinned(self):\n"
            "        code = 0\n"
            "        self.assertIn(code, (0, 1))\n"
            "        self.assertEqual(code, 0)\n"
            "    def test_names_the_output(self):\n"
            "        code, out = 0, 'ready'\n"
            "        self.assertIn(code, (0, 1))\n"
            "        self.assertIn('ready', out)\n",
        )
        self.assertEqual(self.mod.loose_candidates(self.tmp.name), [])

    def test_identical_bodies_are_reported_as_duplicates(self):
        body = (
            "import unittest\n\n\nclass WidgetTest(unittest.TestCase):\n"
            "    def test_a(self):\n        self.assertEqual(1, 1)\n"
            "    def test_b(self):\n        self.assertEqual(1, 1)\n"
        )
        self.suite("test_dup.py", body)
        self.assertIn("DUPLICATE", self.kinds())

    def test_a_case_without_assertions_is_reported(self):
        self.suite(
            "test_noassert.py",
            "import unittest\n\n\n"
            "class WidgetTest(unittest.TestCase):\n"
            "    def test_silent(self):\n        value = 1\n",
        )
        self.assertIn("NO-ASSERT", self.kinds())

    def test_trivial_body_is_reported(self):
        self.suite(
            "test_trivial.py",
            "import unittest\n\n\n"
            "class WidgetTest(unittest.TestCase):\n"
            "    def test_nothing(self):\n        pass\n",
        )
        self.assertIn("NO-ASSERT", self.kinds())

    def test_test_methods_outside_a_test_case_are_dead(self):
        self.suite(
            "test_dead.py", "class Helper:\n    def test_stray(self):\n        assert True\n"
        )
        self.assertIn("DEAD", self.kinds())

    def test_shadowed_method_names_are_dead(self):
        self.suite(
            "test_shadow.py",
            "import unittest\n\n\n"
            "class WidgetTest(unittest.TestCase):\n"
            "    def test_a(self):\n        self.assertTrue(True)\n"
            "    def test_a(self):\n        self.assertTrue(True)\n",
        )
        self.assertIn("DEAD", self.kinds())

    def test_a_tuple_binding_is_not_a_module_alias(self):
        tree = ast.parse('left, right = _fixture.load_module(R, "widget")\n')
        self.assertEqual(self.mod._module_aliases(tree), {})

    def test_a_stale_baseline_entry_warns_on_stderr(self):
        self.suite(
            "test_plain.py",
            "import unittest\n\n\nclass WidgetTest(unittest.TestCase):\n"
            "    def test_runs(self):\n        self.assertEqual(1, 1)\n",
        )
        stderr = io.StringIO()
        stale = {"LOOSE-ASSERT::bookwright/src/test/test_gone.py::test_gone"}
        with (
            mock.patch.object(self.mod, "analyse", return_value=[]),
            mock.patch.object(self.mod, "load_baseline", lambda: stale),
            redirect_stderr(stderr),
        ):
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("1 条测试卫生基线已不再命中", stderr.getvalue())

    def test_json_output_reports_the_counts(self):
        finding = {
            "kind": "NO-ASSERT",
            "file": "src/test/test_x.py",
            "line": 9,
            "detail": "Class.test_case",
        }
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "analyse", return_value=[finding]),
            mock.patch.object(self.mod, "load_baseline", lambda: set()),
            redirect_stdout(buffer),
            mock.patch("sys.stderr", new=io.StringIO()),
        ):
            code = self.mod.main(["--json"])
        payload = json.loads(buffer.getvalue())
        self.assertEqual((code, payload["new"]), (1, 1))
        for key in ("findings", "new", "known", "stale"):
            self.assertIn(key, payload)

    def test_the_real_suite_is_clean(self):
        code, out = _fixture.run_inproc(BOOK_ROOT, "test_redundancy.py")
        self.assertEqual(code, 0, out[-600:])


class RedundancyGateEdgesTest(unittest.TestCase):
    """Unparsable bindings, the human report and the exit code."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "test_redundancy")

    def test_a_binding_whose_module_is_not_a_string_is_skipped(self):
        import ast

        tree = ast.parse("x = _fixture.load_module(R, 7)\ny = 1\n")
        self.assertEqual(self.mod._module_aliases(tree), {})

    def test_the_human_report_lists_findings_and_returns_one(self):
        finding = {
            "kind": "NO-ASSERT",
            "file": "src/test/test_x.py",
            "line": 9,
            "detail": "Class.test_case",
        }
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "analyse", return_value=[finding]),
            mock.patch.object(self.mod, "load_baseline", lambda: set()),
            redirect_stdout(buffer),
            mock.patch("sys.stderr", new=io.StringIO()),
        ):
            self.assertEqual(self.mod.main([]), 1)
        self.assertIn("NO-ASSERT", buffer.getvalue())
        self.assertIn("test_case", buffer.getvalue())

    def test_a_clean_tree_reports_the_verdict(self):
        buffer = io.StringIO()
        with (
            mock.patch.object(self.mod, "analyse", return_value=[]),
            mock.patch.object(self.mod, "load_baseline", lambda: set()),
            redirect_stdout(buffer),
            mock.patch("sys.stderr", new=io.StringIO()),
        ):
            self.assertEqual(self.mod.main([]), 0)
        self.assertIn("无冗余", buffer.getvalue())


class RedundancyBaselineTest(unittest.TestCase):
    """A baseline accepts exactly what it records, and nothing beside it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mod = _fixture.load_module(BOOK_ROOT, "test_redundancy")
        self.path = os.path.join(self.tmp.name, "test-redundancy.json")

    def write(self, name: str, body: str) -> None:
        with open(os.path.join(self.tmp.name, name), "w", encoding="utf-8") as fh:
            fh.write(body)

    def widget_suite(self, name: str, symbols: list[str]) -> None:
        body = "import _fixture\n\n\nclass WidgetTest(unittest.TestCase):\n"
        body += "    def test_" + name.removesuffix(".py") + "(self):\n"
        body += '        mod = _fixture.load_module(ROOT, "widget")\n'
        for symbol in symbols:
            body += f'        self.assertEqual(mod.{symbol}("a"), 1)\n'
        self.write(name, body)

    def test_the_baseline_accepts_the_recorded_findings_and_not_their_neighbours(self):
        self.write(
            "test_loose.py",
            "import unittest\n\n\nclass WidgetTest(unittest.TestCase):\n"
            "    def test_accepted(self):\n"
            "        code = 1\n        self.assertIn(code, (0, 1))\n"
            "    def test_neighbour(self):\n"
            "        code = 1\n        self.assertTrue(code in (0, 1))\n",
        )
        self.widget_suite(
            "test_broad.py", ["parse", "compare", "describe", "targets", "write_back"]
        )
        self.widget_suite("test_near.py", ["parse", "compare", "describe", "targets"])
        self.widget_suite("test_other.py", ["compare", "describe", "targets", "write_back"])

        findings = self.mod.analyse(self.tmp.name)
        recorded = [
            item
            for item in findings
            if (item["kind"] == "LOOSE-ASSERT" and item["case"] == "test_accepted")
            or (item["kind"] == "SUBSUMED" and item["file"].endswith("test_near.py"))
        ]
        self.assertEqual(len(recorded), 2, findings)
        self.mod.save_baseline(recorded, self.path)

        accepted = self.mod.load_baseline(self.path)
        self.assertEqual(len(accepted), 2)
        self.assertEqual(self.mod.stale_keys(findings, accepted), [])
        survivors = sorted(
            (item["kind"], item.get("case") or item.get("module"))
            for item in self.mod.blocking(findings, accepted)
        )
        self.assertEqual(survivors, [("LOOSE-ASSERT", "test_neighbour"), ("SUBSUMED", "widget")])

    def test_the_gate_fails_on_new_findings_and_passes_once_recorded(self):
        loose = (
            "import unittest\n\n\nclass WidgetTest(unittest.TestCase):\n"
            "    def test_{name}(self):\n"
            "        code = 1\n        self.assertIn(code, (0, 1))\n"
        )
        self.write("test_loose.py", loose.format(name="one"))
        with (
            mock.patch.object(self.mod, "TEST_ROOT", self.tmp.name),
            mock.patch.object(self.mod, "baseline_path", lambda: self.path),
            redirect_stdout(io.StringIO()),
            mock.patch("sys.stderr", new=io.StringIO()),
        ):
            self.assertEqual(self.mod.main([]), 1)
            self.mod.save_baseline(self.mod.analyse(self.tmp.name), self.path)
            self.assertEqual(self.mod.main([]), 0)
            self.write("test_more.py", loose.format(name="two"))
            self.assertEqual(self.mod.main([]), 1)

    def test_other_kinds_are_never_accepted(self):
        duplicate = {
            "kind": "DUPLICATE",
            "file": "bookwright/src/test/test_copy.py",
            "line": 9,
            "detail": "WidgetTest.test_b duplicates WidgetTest.test_a (test_copy.py)",
        }
        self.mod.save_baseline([duplicate], self.path)
        self.assertEqual(self.mod.load_baseline(self.path), set())
        self.assertEqual(self.mod.blocking([duplicate], set()), [duplicate])


if __name__ == "__main__":
    unittest.main()
