#!/usr/bin/env python3
"""Launcher compatibility: one interpreter rule, Windows twins, and book selection.

The launch/bookctl/check wrappers must behave the same on Linux and Windows even
when the host has no `.venv`: prefer the project virtualenv, allow the explicit
override, bootstrap once, and fall back to an available interpreter with a hint.
A single-book checkout starts without flags; a multi-book container lists the
choices only when a selection is required and never prints a traceback.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest import mock

import _fixture

TAGS = ("layer:infra", "tier:fast")

_fixture.ensure_tools_path()

BOOK_ROOT = os.path.dirname(os.path.dirname(_fixture.TOOLS_DIR))
SCRIPTS = os.path.join(BOOK_ROOT, "scripts")
PY_ROOT = _fixture.TOOLS_DIR


def read_text(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def clean_env(**updates: str) -> dict[str, str]:
    env = os.environ.copy()
    for key in ("BOOK_ROOT", "BOOKS_DIR", "BOOK_ACTIVE_FILE", "BOOK_EDITION"):
        env.pop(key, None)
    env.update(updates)
    return env


def write_shell(path: str, body: str = "#!/bin/sh\nexit 0\n") -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(body)
    os.chmod(path, 0o755)
    return path


def write_book(root: str, name: str) -> str:
    """A minimal book inside the container layout."""
    book = os.path.join(root, "data", "books", name)
    os.makedirs(os.path.join(book, "book"), exist_ok=True)
    os.makedirs(os.path.join(book, "manuscript"), exist_ok=True)
    with open(os.path.join(book, "book", "book.toml"), "w", encoding="utf-8") as handle:
        handle.write(
            f'''[book]
title = "{name} 书"
version = "1.0"
merged_name = "{name}"

[paths]
book = "book"
manuscript = "manuscript"
dist = "dist"
docs = "docs"
tmp = "tmp"
state = "state"

[chapters]
files = ["ch1.md"]

[chapters.packages]
"ch1.md" = ["org.example"]
'''
        )
    return book


def make_container(root: str, names: tuple[str, ...] = ("alpha", "beta")) -> list[str]:
    config = os.path.join(root, "data", "config")
    os.makedirs(config, exist_ok=True)
    with open(os.path.join(config, "base.json"), "w", encoding="utf-8") as handle:
        json.dump(
            {
                "paths": {},
                "sources": {
                    "src_main": "src-tree",
                    "languages": ["java"],
                    "suffixes": {"java": ".java"},
                },
            },
            handle,
        )
    with open(os.path.join(config, "style.json"), "w", encoding="utf-8") as handle:
        json.dump({"thresholds": {}}, handle)
    return [write_book(root, name) for name in names]


class WrapperResolutionContractTest(unittest.TestCase):
    """Static contract that holds without PowerShell or a terminal."""

    def wrappers(self) -> tuple[list[str], list[str]]:
        shell = [
            name
            for name in os.listdir(SCRIPTS)
            if name.endswith(".sh") and not name.startswith("_")
        ]
        for name in ("bookctl", "python"):
            if os.path.isfile(os.path.join(SCRIPTS, name)):
                shell.append(name)
        shell = sorted(name for name in shell if name != "bootstrap.sh")
        powershell = sorted(
            name
            for name in os.listdir(SCRIPTS)
            if name.endswith(".ps1") and not name.startswith("_")
        )
        return shell, powershell

    def test_every_shell_wrapper_uses_the_one_interpreter_rule(self):
        shell, _ = self.wrappers()
        for name in shell:
            with self.subTest(script=name):
                text = read_text(os.path.join(SCRIPTS, name))
                self.assertIn("_python.sh", text)
                self.assertIn('"$@"', text)

    def test_every_powershell_wrapper_uses_the_one_interpreter_rule(self):
        _, powershell = self.wrappers()
        for name in powershell:
            with self.subTest(script=name):
                text = read_text(os.path.join(SCRIPTS, name))
                if name == "bootstrap.ps1":
                    continue  # bootstrap creates .venv with the system interpreter
                self.assertIn("_python.ps1", text)
                self.assertIn("$LASTEXITCODE", text)

    def test_powershell_wrappers_are_ascii_and_propagate_the_child_exit_code(self):
        """Windows PowerShell 5.1 reads BOM-less scripts as ANSI; non-ASCII breaks it."""
        names = (n for n in os.listdir(SCRIPTS) if n.endswith(".ps1") and not n.startswith("_"))
        for name in sorted(names):
            with self.subTest(script=name):
                text = read_text(os.path.join(SCRIPTS, name))
                self.assertTrue(text.isascii(), f"{name} has non-ASCII characters")
                self.assertIn("exit $LASTEXITCODE", text)

    def test_the_shell_rule_orders_override_venv_override_bootstrap_fallback(self):
        text = read_text(os.path.join(SCRIPTS, "_python.sh"))
        tokens = (
            'if [ -z "${PYTHON:-}" ]',
            '-x "$BOOK_DIR/.venv/bin/python"',
            "BOOK_ALLOW_SYSTEM_PYTHON:-",
            "BOOK_NO_AUTO_BOOTSTRAP",
            'bash "$BOOT"',
            "使用系统 python3",
            "没有 $BOOK_DIR/.venv/bin/python",
        )
        positions = [text.find(token) for token in tokens]
        self.assertTrue(all(position >= 0 for position in positions), positions)
        self.assertEqual(positions, sorted(positions), list(zip(tokens, positions, strict=True)))

    def test_the_powershell_rule_matches_the_shell_rule(self):
        text = read_text(os.path.join(SCRIPTS, "_python.ps1"))
        tokens = (
            "if ($env:PYTHON)",
            "elseif (Test-Path $VenvPython)",
            "elseif ($env:BOOK_ALLOW_SYSTEM_PYTHON)",
            "-not $env:BOOK_NO_AUTO_BOOTSTRAP",
            "& $Boot",
            "using system python $Python (no .venv)",
            "no .venv\\Scripts\\python.exe",
        )
        positions = [text.find(token) for token in tokens]
        self.assertTrue(all(position >= 0 for position in positions), positions)
        self.assertEqual(positions, sorted(positions), list(zip(tokens, positions, strict=True)))

    def test_launcher_and_check_wrappers_forward_arguments(self):
        for name, text, expected in (
            ("launch.sh", read_text(os.path.join(SCRIPTS, "launch.sh")), '"$@"'),
            ("launch.ps1", read_text(os.path.join(SCRIPTS, "launch.ps1")), "@Rest"),
            ("bookctl", read_text(os.path.join(SCRIPTS, "bookctl")), '"$@"'),
            ("bookctl.ps1", read_text(os.path.join(SCRIPTS, "bookctl.ps1")), "@Rest"),
            ("check.sh", read_text(os.path.join(SCRIPTS, "check.sh")), '"$@"'),
            ("check.ps1", read_text(os.path.join(SCRIPTS, "check.ps1")), "@Extra"),
        ):
            with self.subTest(wrapper=name):
                self.assertIn(expected, text)


class ShellPythonFallbackTest(unittest.TestCase):
    """Run the real `_python.sh` rule against a checkout with no `.venv`."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="launcher-python-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        scripts = os.path.join(self.tmp, "scripts")
        os.makedirs(scripts)
        shutil.copy2(os.path.join(SCRIPTS, "_python.sh"), scripts)
        self.scripts = scripts
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        for tool in ("dirname", "sed"):
            found = shutil.which(tool)
            if found:
                shutil.copy2(found, os.path.join(self.bin, tool))
        self.bash = shutil.which("bash") or "/bin/bash"

    def run_rule(self, extra: dict[str, str] | None = None):
        env = {"PATH": self.bin, "BOOK_NO_AUTO_BOOTSTRAP": "1"}
        if extra:
            env.update(extra)
        command = '. "$1/scripts/_python.sh" && printf "%s" "$PYTHON"'
        return subprocess.run(
            [self.bash, "-c", command, "bash", self.tmp],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_missing_venv_falls_back_to_an_available_interpreter_with_a_hint(self):
        fake = write_shell(os.path.join(self.bin, "python3"))
        result = self.run_rule()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, fake)
        self.assertIn("使用系统 python3", result.stderr)

    def test_allow_system_python_names_the_override(self):
        fake = write_shell(os.path.join(self.bin, "python3"))
        result = self.run_rule({"BOOK_ALLOW_SYSTEM_PYTHON": "1"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, fake)
        self.assertIn("BOOK_ALLOW_SYSTEM_PYTHON", result.stderr)

    def test_no_venv_and_no_interpreter_exits_two_with_the_way_out(self):
        result = self.run_rule()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("没有", result.stderr)
        self.assertIn("BOOK_ALLOW_SYSTEM_PYTHON", result.stderr)

    def test_the_project_virtualenv_wins_when_it_exists(self):
        venv = write_shell(os.path.join(self.tmp, ".venv", "bin", "python"))
        write_shell(os.path.join(self.bin, "python3"))
        result = self.run_rule()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, venv)
        self.assertNotIn("使用系统 python3", result.stderr)

    def test_bookctl_reports_the_fallback_instead_of_swallowing_it(self):
        write_shell(os.path.join(self.bin, "python3"))
        shutil.copy2(os.path.join(SCRIPTS, "bookctl"), self.scripts)
        result = subprocess.run(
            [self.bash, os.path.join(self.scripts, "bookctl"), "help"],
            cwd=self.tmp,
            env={"PATH": self.bin, "BOOK_NO_AUTO_BOOTSTRAP": "1"},
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("使用系统 python3", result.stderr)
        self.assertIn("bookctl status", result.stdout)


class MultiBookEntryTest(unittest.TestCase):
    """A container with several books: prompt only when selection is needed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tree = os.path.join(self.tmp.name, "tree")
        make_container(self.tree)

    def run_cli(self, *argv: str):
        return subprocess.run(
            list(argv),
            cwd=self.tree,
            env=clean_env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def test_bookctl_lists_the_container_books_and_exits_two(self):
        result = self.run_cli("bash", os.path.join(SCRIPTS, "bookctl"), "status")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("alpha 书", result.stderr)
        self.assertIn("beta 书", result.stderr)
        self.assertIn("(alpha)", result.stderr)
        self.assertIn("(beta)", result.stderr)
        self.assertNotIn("BoltDB", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_tui_once_is_non_interactive_and_lists_the_choices(self):
        result = self.run_cli(
            sys.executable, os.path.join(PY_ROOT, "app", "tui.py"), "--once", "status"
        )
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("alpha 书", result.stderr)
        self.assertIn("beta 书", result.stderr)
        self.assertNotIn("选择书籍", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_make_doctor_and_check_report_the_selection_without_traceback(self):
        for command in ("doctor", "check"):
            with self.subTest(command=command):
                result = self.run_cli(sys.executable, os.path.join(PY_ROOT, "make.py"), command)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("error:", result.stderr)
                self.assertIn("alpha", result.stderr)
                self.assertIn("beta", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_check_runner_reports_the_selection_without_a_traceback(self):
        # The real runner behind `scripts/check.sh`: no gate log is opened for a
        # selection error, so the message and status 2 are the whole result.
        code = (
            "import sys; "
            f"sys.path.insert(0, {PY_ROOT!r}); "
            "import check_runner; "
            "check_runner._log.redirect = lambda folder: ''; "
            "sys.exit(check_runner._errors.run("
            "check_runner.main, ['--mode', 'p0', '--only', 'lint']))"
        )
        result = self.run_cli(sys.executable, "-c", code)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("error:", result.stderr)
        self.assertIn("alpha", result.stderr)
        self.assertIn("beta", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_the_choice_tree_follows_the_working_container(self):
        from core import book_choice

        with (
            mock.patch.object(
                book_choice.os,
                "getcwd",
                return_value=os.path.join(self.tree, "data", "books", "alpha"),
            ),
            mock.patch.dict(os.environ, {}, clear=True),
        ):
            self.assertEqual(book_choice.tree_root(), os.path.abspath(self.tree))

    def test_a_single_book_container_starts_without_a_book_flag(self):
        single = os.path.join(self.tmp.name, "single")
        make_container(single, ("solo",))
        result = subprocess.run(
            [sys.executable, os.path.join(PY_ROOT, "app", "tui.py"), "--once", "status"],
            cwd=single,
            env=clean_env(),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("solo 书", result.stdout)
        self.assertNotIn("选择书籍", result.stdout)
        self.assertNotIn("Traceback", result.stderr)


class LaunchSmokeTest(unittest.TestCase):
    """The actual launch/bookctl wrappers start a single-book checkout without flags."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def test_launch_sh_reaches_the_menu_without_a_book_flag(self):
        result = subprocess.run(
            ["bash", os.path.join(SCRIPTS, "launch.sh")],
            cwd=self.root,
            env=clean_env(),
            input="q\n",
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stdout[-300:] + result.stderr[-300:])
        self.assertIn("主菜单", result.stdout)
        self.assertNotIn("选择书籍", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_bookctl_status_runs_standalone_in_a_single_book_checkout(self):
        result = subprocess.run(
            ["bash", os.path.join(SCRIPTS, "bookctl"), "status"],
            cwd=self.root,
            env=clean_env(),
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stdout[-300:] + result.stderr[-300:])
        self.assertIn("测试之书", result.stdout)
        self.assertNotIn("Traceback", result.stderr)


class ErrorBoundaryTest(unittest.TestCase):
    """Selection/config failures become one message and status 2, never a traceback."""

    def test_run_converts_a_path_error_to_status_two(self):
        from lib import _errors
        from lib._paths import PathError

        def failing(argv):
            raise PathError("data/books 里有 2 本书（alpha, beta），用 --book 指定")

        stderr = __import__("io").StringIO()
        with redirect_stderr(stderr):
            code = _errors.run(failing, [])
        self.assertEqual(code, 2)
        self.assertIn("error:", stderr.getvalue())
        self.assertIn("alpha", stderr.getvalue())

    def test_the_gate_log_directory_does_not_need_a_book_selection(self):
        import check_runner
        from lib import _config

        with (
            mock.patch.object(_config, "current", side_effect=_config.ConfigError("2 books")),
            mock.patch.object(_config, "checkout_root", return_value="/tmp/toolchain-tree"),
        ):
            self.assertEqual(check_runner._gate_log_dir(), "/tmp/toolchain-tree/logs/gate")


if __name__ == "__main__":
    unittest.main()
