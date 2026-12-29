#!/usr/bin/env python3
"""The suite runs offline and never touches the checked-out book."""

from __future__ import annotations

import importlib
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:infra", "tier:fast")

BOOK_ROOT = os.path.dirname(os.path.dirname(_fixture.TOOLS_DIR))

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
    for _sub in ("lib", "audit", "manuscript", "render", "ingest"):
        _path = os.path.join(TOOLS_DIR, _sub)
        if _path not in sys.path:
            sys.path.insert(0, _path)


class IsolationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fsutil = _fixture.load_module(BOOK_ROOT, "_fsutil")

    def test_the_guards_are_installed_on_import(self):
        self.assertTrue(os.environ.get("BOOK_TEST_GUARD"))
        self.assertEqual(os.environ.get("BOOK_LLM_OFFLINE"), "1")

    def test_writing_the_real_manuscript_is_refused(self):
        target = os.path.join(BOOK_ROOT, "data", "manuscript", "ch1.md")
        with self.assertRaises(RuntimeError):
            self.fsutil.write_text(target, "x")

    def test_the_runners_own_gate_reports_are_not_leaks(self):
        import _isolation as iso
        diff = {
            "tree/logs/check-p1-2026-12-26.log": "rewritten",
            "tree/logs/gate/tests-junit.xml": "added",
            "tree/logs/bookwright.log": "rewritten",
            "tree/logs/notes.txt": "added",
        }
        self.assertEqual(
            iso.strip_runner_reports(diff),
            {"tree/logs/bookwright.log": "rewritten", "tree/logs/notes.txt": "added"},
        )

    def test_writing_the_real_log_or_artifact_directory_is_refused(self):
        # the suite used to feed 919 `check p0` lines into bookwright/logs/bookwright.log
        # next to six real deliveries, and could rebuild bookwright/dist in place
        for part in (("logs", "bookwright.log"), ("dist", "merged.md")):
            with self.subTest(part=part[0]):
                with self.assertRaises(RuntimeError):
                    self.fsutil.write_text(os.path.join(BOOK_ROOT, *part), "x")

    def test_a_real_book_log_cannot_be_reached_from_a_test_process(self):
        log = _fixture.load_module(BOOK_ROOT, "_log")
        with (
            mock.patch.dict(os.environ, {"BOOK_LOG_DIR": os.path.join(BOOK_ROOT, "logs")}),
            mock.patch.object(log, "_CONFIGURED", False),
        ):
            self.assertFalse(log.log_dir().startswith(os.path.join(BOOK_ROOT, "logs")))

    def test_regenerable_artifacts_may_be_rebuilt(self):
        target = os.path.join(self.tmp.name, "dist", "merged.md")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        self.fsutil.write_text(target, "x")
        with open(target, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "x")

    def test_a_fixture_book_may_still_be_written(self):
        target = os.path.join(self.tmp.name, "data", "manuscript", "ch1.md")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        self.fsutil.write_text(target, "x")
        with open(target, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "x")

    def test_the_snapshot_names_a_file_the_run_wrote(self):
        iso = importlib.import_module("_isolation")
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, "logs"), exist_ok=True)
        path = os.path.join(root, "logs", "bookwright.log")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("a")
        before = iso.snapshot(root)
        time.sleep(0.01)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("bb")
        with open(os.path.join(root, "logs", "perf-history.jsonl"), "w", encoding="utf-8") as fh:
            fh.write("c")
        diff = iso.changes(before, iso.snapshot(root))
        self.assertEqual(diff["logs/bookwright.log"], "rewritten")
        self.assertEqual(diff["logs/perf-history.jsonl"], "added")

    def test_an_untouched_tree_compares_clean(self):
        iso = importlib.import_module("_isolation")
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, "dist"), exist_ok=True)
        with open(os.path.join(root, "dist", "a.md"), "w", encoding="utf-8") as fh:
            fh.write("x")
        before = iso.snapshot(root)
        self.assertEqual(iso.changes(before, iso.snapshot(root)), {})

    def test_a_fixture_book_logs_inside_its_own_root(self):
        # the suite runs under a gate that exports its own log directory; a fixture book
        # must still win, so the override is cleared the way a production process has none
        with mock.patch.dict(os.environ, {"BOOK_LOG_DIR": ""}):
            root = _fixture.build_book(tempfile.mkdtemp())
            log = _fixture.load_module(root, "_log")
            self.assertTrue(log.log_dir().startswith(root))

    def test_direct_writes_to_production_outputs_are_refused(self):
        tmp_dir = os.path.join(_fixture.BOOK_ROOT, "tmp")
        for path, action in (
            (os.path.join(tmp_dir, "direct.txt"), lambda p: open(p, "w").close()),
            (
                os.path.join(tmp_dir, "direct.json"),
                lambda p: __import__("pathlib").Path(p).write_text("x"),
            ),
        ):
            with self.subTest(path=path):
                with self.assertRaises(RuntimeError):
                    action(path)

    def test_child_python_processes_inherit_the_write_guard(self):
        import subprocess

        target = os.path.join(_fixture.BOOK_ROOT, "tmp", "child-write.txt")
        code = (
            "import os, sys; "
            "os.makedirs(os.path.dirname(sys.argv[1]), exist_ok=True); "
            "open(sys.argv[1], 'w').write('x')"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code, target],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("test isolation", proc.stderr)
        self.assertFalse(os.path.exists(target))

    def test_creating_a_new_book_or_scaffold_under_books_is_refused(self):
        target = os.path.join(_fixture.TOOLCHAIN_ROOT, "books", "probe-book", "meta")
        with self.assertRaises(RuntimeError):
            os.makedirs(target, exist_ok=True)
        self.assertFalse(os.path.exists(os.path.dirname(target)))

    def test_replace_into_a_production_directory_is_refused(self):
        source = os.path.join(self.tmp.name, "source.txt")
        with open(source, "w", encoding="utf-8") as fh:
            fh.write("x")
        target = os.path.join(_fixture.BOOK_ROOT, "tmp", "replaced.txt")
        with self.assertRaises(RuntimeError):
            os.replace(source, target)
        self.assertTrue(os.path.isfile(source))

    def test_a_real_provider_cannot_reach_the_network(self):
        """The socket guard is the last line: a real provider attempt raises."""
        import socket

        import _netguard

        with self.assertRaises(_netguard.BlockedNetwork):
            socket.create_connection(("api.example.invalid", 443), timeout=0.01)

    def test_a_mock_provider_still_answers(self):
        llm = _fixture.load_module(BOOK_ROOT, "_llm")
        provider = {"kind": "mock", "models": ["m"]}
        with (
            mock.patch.object(llm, "providers", lambda: {"providers": {"p": provider}}),
            mock.patch.object(llm, "resolve", lambda *a, **k: {"provider": "p", "settings": {}}),
        ):
            self.assertIn("hello", llm.complete("hello", scenario="summary"))


class StaleBookEnvTest(unittest.TestCase):
    """A case's dead book must not be the next case's book.

    Cases share a process when the suite runs in parallel, so one that binds a
    temporary book and leaks `BOOK_ROOT` hands the next case a removed tree — and a
    `lib._config` imported against it carries that root for as long as it is cached.
    """

    def test_a_removed_book_does_not_survive_into_the_next_case(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        _fixture.refresh_config(os.path.join(folder.name, "book"))
        _fixture.drop_stale_book_env()
        self.assertNotIn("BOOK_ROOT", os.environ)
        self.assertNotIn("lib._config", sys.modules)
        config = importlib.import_module("lib._config").current()
        self.assertTrue(os.path.isdir(config.root))

    def test_a_live_book_survives_it(self):
        # the helper only forgets a value that names no book: a real selection stays
        root = _fixture.build_book(tempfile.mkdtemp())
        self.addCleanup(_fixture.cleanup, root)
        _fixture.refresh_config(root)
        _fixture.drop_stale_book_env()
        self.assertEqual(os.environ["BOOK_ROOT"], root)
        self.assertEqual(importlib.import_module("lib._config").current().root, root)

    def test_a_module_that_imported_the_config_early_also_forgets_it(self):
        """Dropping the module does not clear the object a test imported by name.

        `from lib import _config` at import time keeps the *object*. Binding that
        object to a fixture book and then removing the book is what leaked: the
        cleanup popped `lib._config` out of `sys.modules` and left the object
        holding a tree that no longer exists, so the two ways of reaching the
        config answered for two different books.
        """
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        dead = _fixture.build_book(folder.name)
        held = importlib.import_module("lib._config")
        self.addCleanup(_fixture.drop_stale_book_env)
        config = held.Config(dead)
        vars(held)["_IMPORT_ROOT"] = dead
        vars(held)["_ACTIVE"] = config
        _fixture.cleanup(dead)
        self.assertFalse(os.path.isdir(dead))
        _fixture.drop_stale_book_env()
        self.assertTrue(os.path.isdir(held.current().root), held.current().root)
        self.assertNotEqual(os.path.abspath(held.current().root), os.path.abspath(dead))


if __name__ == "__main__":
    unittest.main()
