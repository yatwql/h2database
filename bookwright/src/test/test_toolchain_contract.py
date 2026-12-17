#!/usr/bin/env python3
"""Contract tests for the delivery pipeline and the dependency single source.

Three properties this suite pins, none of them visible to a per-script test:

  WIRING     a script that nothing calls (it imports fine, its own unit test
             passes, running it by hand passes — it just never runs)
  ORDER      a gate that verifies what a later step produces, or an earlier
             step that overwrites the artifact a later gate validated
  PINNING    a system interpreter whose browser/pypdf versions differ from the
             pins, so the same command behaves differently on two machines
"""

import os
import sys
import tempfile
import unittest

import _fixture

TAGS = ("layer:infra", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = os.path.dirname(os.path.dirname(_fixture.TOOLS_DIR))
# any script the wiring table carries, used to prove a dropped step is reported;
# it must be a step, not a module that another step merely imports
STEPS_REL = "render/to_epub.py"


_CACHE: dict = {}


def tool(name: str):
    """Load a toolchain module against the fixture root (cached per process).

    Loaded lazily: importing make.py reads book.toml, which cannot happen at
    collection time (pytest imports the module before the fixture root exists).
    """
    if name not in _CACHE:
        _CACHE[name] = _fixture.load_module(BOOK_ROOT, name)
    return _CACHE[name]


def requirements_lines(name="requirements.txt"):
    path = os.path.join(BOOK_ROOT, name)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    return [
        line.split("#", 1)[0].strip() for line in text.splitlines() if line.split("#", 1)[0].strip()
    ]


class DependencyPinningCase(unittest.TestCase):
    def test_every_runtime_requirement_is_an_exact_pin(self):
        """A range lets two machines resolve different versions (drift by design)."""
        loose = [line for line in requirements_lines() if "==" not in line]
        self.assertEqual(loose, [], f"unpinned requirements: {loose}")

    def test_optional_tools_are_named_as_pinned_requirements(self):
        """make.py OPTIONAL_TOOLS is the reader's map; the pins are the truth."""
        pinned = tool("make").pinned_versions()
        for module in tool("make").OPTIONAL_TOOLS:
            if module == "pandoc":
                continue
            self.assertIn(
                module, pinned, f"{module} is used by a step but not pinned in requirements.txt"
            )

    def test_installed_versions_match_the_pins(self):
        """Skipped outside .venv: drift there is reported by `make.py doctor`."""
        venv = tool("make").venv_python()
        if venv is None:
            self.skipTest("no bookwright/.venv")
        if os.path.realpath(sys.executable) != os.path.realpath(venv):
            self.skipTest("not running on bookwright/.venv")
        self.assertEqual(tool("make").pin_drift(), [])


class InterpreterGuardCase(unittest.TestCase):
    """The rule is pure: both paths are arguments, so no global state is patched.

    A module-level patch here would leak into other suites that import make.py
    through runpy, which is exactly the order dependence the audit hunts.
    """

    def setUp(self):
        self.make = tool("make")
        self._saved = os.environ.pop("BOOK_ALLOW_SYSTEM_PYTHON", None)

    def tearDown(self):
        # restore the *absence* too: a case below sets the override directly, and
        # leaving it set leaks the permission into every later suite (that is what
        # made test_make depend on the order the modules run in)
        if self._saved is None:
            os.environ.pop("BOOK_ALLOW_SYSTEM_PYTHON", None)
        else:
            os.environ["BOOK_ALLOW_SYSTEM_PYTHON"] = self._saved

    def test_refuses_a_foreign_interpreter(self):
        with self.assertRaises(SystemExit) as caught:
            self.make.enforce_venv("/opt/other/python", sys.executable)
        self.assertEqual(caught.exception.code, 3)

    def test_accepts_the_project_interpreter(self):
        self.assertIsNone(self.make.enforce_venv(__file__, __file__))

    def test_absent_venv_does_not_block(self):
        self.assertIsNone(self.make.enforce_venv(None, sys.executable))
        self.assertIsNone(self.make.interpreter_problem(None, "/usr/bin/python3"))

    def test_override_is_explicit(self):
        os.environ["BOOK_ALLOW_SYSTEM_PYTHON"] = "1"
        self.assertIsNone(self.make.interpreter_problem("/opt/other/python", sys.executable))


class DeliveryOrderCase(unittest.TestCase):
    def setUp(self):
        self.make = tool("make")

    def group_names(self, group):
        return [step[0] for step in self.make.STEPS if step[0] in self.make.GROUPS[group]]

    def test_group_members_all_exist(self):
        names = {step[0] for step in self.make.STEPS}
        for group, members in self.make.GROUPS.items():
            if group in ("test", "cover", "report"):
                continue  # dispatch to a dedicated function, not a step list
            unknown = [member for member in members if member not in names]
            self.assertEqual(unknown, [], f"group {group} names unknown steps")

    def test_every_step_runs_in_the_group_it_declares(self):
        """The label is the wiring: a relabelled step must not fall out of both lanes.

        `epub_check` was relabelled from `verify` to `deliver` while `GROUPS["deliver"]`
        stayed a hand-written list, so the step ran in no lane at all and three
        documents said otherwise. This checks the direction the old test missed.
        """
        for name, _script, _args, label in self.make.STEPS:
            if label in ("test", "cover", "report"):
                continue
            self.assertIn(name, self.make.GROUPS[label], f"{name} is labelled {label}")

    def test_the_reading_side_check_runs_after_the_epub_it_reads(self):
        order = self.group_names("deliver")
        self.assertLess(order.index("to_epub"), order.index("epub_check"))
        self.assertLess(order.index("epub_check"), order.index("archive_release"))

    def test_the_pdf_render_carries_its_links_and_its_gate_follows(self):
        """The renderer's print carries the TOC links; the gate follows and checks them."""
        order = self.group_names("deliver")
        self.assertLess(order.index("to_pdf"), order.index("verify_pdf"))
        source = open(
            os.path.join(_fixture.TOOLS_DIR, "render", "to_pdf.py"), encoding="utf-8"
        ).read()
        # Chromium's print leaves the TOC annotations without destinations, so to_pdf
        # writes the links itself (in-process, after the outline exists) and the gate
        # then checks the result
        self.assertIn("pdf_toc_links", source)

    def test_an_artifact_is_compressed_once_and_only_after_its_last_writer(self):
        """One gs pass per file, after the text-layer repair and never inside the merge.

        The delivery PDF is the artifact gs was measured to damage: a pass after the
        repair puts the wrong characters back (缺 `片`×169, 多 `煈`×521), and a pass
        inside the merge is paid for and then rewritten by the outline, the TOC links
        and the repair. Neither is visible to a fast-tier test that only runs the
        print edition, so the order is pinned at the source.
        """
        source = open(
            os.path.join(_fixture.TOOLS_DIR, "render", "to_pdf.py"), encoding="utf-8"
        ).read()
        self.assertEqual(source.count("compress_artifact("), 1)
        self.assertLess(source.index("pdf_text_layer.apply("), source.index("compress_artifact("))
        split = open(
            os.path.join(_fixture.TOOLS_DIR, "render", "pdf_split.py"), encoding="utf-8"
        ).read()
        self.assertEqual(split.count("_optimize("), 2)  # the definition and its one caller

    def test_the_delivery_record_closes_every_group_that_writes_artifacts(self):
        """The record is written after the last artifact, and judged after it is written.

        Both halves are one invariant: a record written before the print PDF describes the
        previous one, and a freshness check that runs before the record or the rebuild
        judges a state nobody ships. Pinned here so appending a step to either group
        cannot quietly reopen it.
        """
        for group, writer in (("deliver", "to_pdf"), ("print", "print_pdf")):
            order = self.group_names(group)
            self.assertEqual(
                order[-2:], ["artifact_manifest", "artifact_freshness"], f"{group}: {order[-3:]}"
            )
            self.assertLess(order.index(writer), order.index("artifact_manifest"))

    def test_each_gate_runs_after_its_producer(self):
        for group in self.make.GROUPS:
            order = self.group_names(group)
            for gate, producer in (("verify_pdf", "to_pdf"), ("verify_epub", "to_epub")):
                if gate in order:
                    self.assertLess(order.index(producer), order.index(gate))


class WiringCase(unittest.TestCase):
    def test_the_toolchain_has_no_orphan_entry_points(self):
        self.assertEqual(tool("check_architecture").check_wiring(), [])

    def test_a_dropped_step_is_reported_as_an_orphan(self):
        """Mutation: remove the step from the wiring, the gate names the script."""
        steps, groups = tool("check_architecture").declared_steps()
        self.assertIn(STEPS_REL, set(steps.values()))
        dropped = {name: script for name, script in steps.items() if script != STEPS_REL}
        problems = tool("check_architecture").check_wiring(dropped, groups)
        # the report names the step; the script path is what the wiring table holds
        step = "to_epub"
        self.assertTrue(
            any(step in problem for problem in problems), f"orphan not reported: {problems}"
        )

    def test_unknown_group_member_is_reported(self):
        steps, groups = tool("check_architecture").declared_steps()
        broken = dict(groups, deliver=(*groups["deliver"], "no_such_step"))
        problems = tool("check_architecture").check_wiring(steps, broken)
        self.assertTrue(any("no_such_step" in problem for problem in problems), problems)


class StepCategoryTest(unittest.TestCase):
    """Every step names one category, and the categories are who-runs-what.

    The toolchain's CI takes `toolchain`, a book's CI takes `content`, a delivery takes
    `artifact` and `deliver`. A step in none is never run; a step in two makes the split
    meaningless — so the wiring rule keeps both from happening silently.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)
        self.make = _fixture.load_module(self.root, "make")

    def test_every_step_is_in_exactly_one_category(self):
        for name, *_rest in self.make.STEPS:
            self.assertEqual(len(self.make.category_of(name)), 1, name)

    def test_an_unknown_category_is_refused_by_name(self):
        with self.assertRaises(SystemExit) as caught:
            self.make.steps_in("nope")
        self.assertIn("unknown category", str(caught.exception))

    def test_a_step_missing_from_every_category_is_reported(self):
        # the rule reads the live table, so a mutation is how the failure path is proven
        architecture = tool("check_architecture")
        original = self.make.CATEGORIES["content"]
        dropped = original.split(",")[0]
        self.make.CATEGORIES["content"] = ",".join(
            name for name in original.split(",") if name != dropped
        )
        try:
            problems = architecture._category_problems()
        finally:
            self.make.CATEGORIES["content"] = original
        self.assertTrue(
            any(dropped in problem and "no category" in problem for problem in problems)
        )

    def test_a_step_named_by_two_categories_is_reported(self):
        architecture = tool("check_architecture")
        original = self.make.CATEGORIES["artifact"]
        doubled = self.make.steps_in("content")[0]
        self.make.CATEGORIES["artifact"] = original + "," + doubled
        try:
            problems = architecture._category_problems()
        finally:
            self.make.CATEGORIES["artifact"] = original
        self.assertTrue(
            any(doubled in problem and "2 categories" in problem for problem in problems)
        )

    def test_the_live_table_is_clean(self):
        self.assertEqual(tool("check_architecture")._category_problems(), [])


    def test_powershell_wrappers_are_ascii(self):
        """Windows PowerShell 5.1 reads BOM-less scripts as ANSI; keep wrappers ASCII."""
        scripts = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
        for name in sorted(os.listdir(scripts)):
            if not name.endswith(".ps1"):
                continue
            with open(os.path.join(scripts, name), "rb") as fh:
                data = fh.read()
            self.assertTrue(all(byte < 128 for byte in data), f"{name} has non-ASCII bytes")


if __name__ == "__main__":
    unittest.main()
