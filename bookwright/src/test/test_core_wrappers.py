#!/usr/bin/env python3
"""Core modules behind the thin scripts/: bootstrap, hooks, long runs, content gates."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from importlib import import_module
from unittest import mock

import _fixture

TAGS = ("layer:core", "tier:fast")

_fixture.ensure_tools_path()


def loaded(name: str):
    return import_module(f"core.{name}")


class BootstrapTest(unittest.TestCase):
    def setUp(self):
        self.mod = loaded("bootstrap")

    def test_dry_run_prints_the_plan_with_and_without_epubcheck(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.mod.main(["--dry-run"]), 0)
        self.assertIn("not requested", out.getvalue())
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.mod.main(["--dry-run", "--with-epubcheck"]), 0)
        self.assertIn("epubcheck/releases/download", out.getvalue())
        self.assertIn("EPUBCHECK_JAR=", out.getvalue())

    def test_check_reports_installed_and_missing_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            jar = os.path.join(tmp, "epubcheck.jar")
            out = io.StringIO()
            with (
                mock.patch.object(self.mod, "epubcheck_paths", return_value=(tmp, jar)),
                mock.patch.object(self.mod.os.path, "isfile", return_value=False),
            ):
                with redirect_stdout(out):
                    self.assertEqual(self.mod.main(["--check"]), 0)
            self.assertIn("missing", out.getvalue())
            out = io.StringIO()
            with (
                mock.patch.object(self.mod, "epubcheck_paths", return_value=(tmp, jar)),
                mock.patch.object(self.mod.os.path, "isfile", return_value=True),
                mock.patch.object(
                    self.mod.subprocess, "check_output", return_value="Python 3.11\n"
                ),
                redirect_stdout(out),
            ):
                self.assertEqual(self.mod.main(["--check"]), 0)
            self.assertIn("Python 3.11", out.getvalue())
            self.assertIn("export EPUBCHECK_JAR=", out.getvalue())

    def test_install_python_uses_uv_when_present_and_reports_failures(self):
        calls = []

        def fake_call(command):
            calls.append(command)
            return 0

        with (
            mock.patch.object(self.mod.shutil, "which", return_value="/bin/uv"),
            mock.patch.object(self.mod.subprocess, "call", side_effect=fake_call),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.mod._install_python("req.txt"), 0)
        self.assertEqual(calls[0][:2], ["uv", "venv"])
        with (
            mock.patch.object(self.mod.shutil, "which", return_value=None),
            mock.patch.object(self.mod.os.path, "isfile", return_value=False),
            mock.patch.object(self.mod.subprocess, "call", return_value=1),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.mod._install_python("req.txt"), 1)
        with (
            mock.patch.object(self.mod.shutil, "which", return_value=None),
            mock.patch.object(self.mod.os.path, "isfile", return_value=False),
            mock.patch.object(self.mod.subprocess, "call", side_effect=OSError("no python")),
        ):
            self.assertEqual(self.mod._install_python("req.txt"), 2)

    def test_epubcheck_existing_marker_skips_the_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            jar = os.path.join(tmp, "epubcheck.jar")
            marker = os.path.join(tmp, ".version")
            with open(jar, "w", encoding="utf-8") as handle:
                handle.write("jar")
            with open(marker, "w", encoding="utf-8") as handle:
                handle.write(self.mod.EPUBCHECK_VERSION + "\n")
            out = io.StringIO()
            with (
                mock.patch.object(self.mod, "epubcheck_paths", return_value=(tmp, jar)),
                redirect_stdout(out),
            ):
                self.mod.install_epubcheck()
            self.assertIn("already installed", out.getvalue())

    def test_epubcheck_downloads_unpacks_and_records_the_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            jar = os.path.join(tmp, "epubcheck.jar")
            marker = os.path.join(tmp, ".version")
            member = f"epubcheck-{self.mod.EPUBCHECK_VERSION}/epubcheck.jar"

            def fake_retrieve(_url: str, target: str) -> None:
                with zipfile.ZipFile(target, "w") as bundle:
                    bundle.writestr(member, "bytes")

            out = io.StringIO()
            with (
                mock.patch.object(self.mod, "epubcheck_paths", return_value=(tmp, jar)),
                mock.patch.object(self.mod.urllib.request, "urlretrieve", fake_retrieve),
                redirect_stdout(out),
            ):
                self.mod.install_epubcheck()
            self.assertTrue(os.path.isfile(jar))
            with open(marker, encoding="utf-8") as handle:
                self.assertEqual(handle.read().strip(), self.mod.EPUBCHECK_VERSION)
            self.assertIn(
                "function export EPUBCHECK_JAR=",
                out.getvalue().replace("next steps — ", "function "),
            )

    def test_epubcheck_download_and_unpack_failures_never_raise(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            with (
                mock.patch.object(
                    self.mod,
                    "epubcheck_paths",
                    return_value=(tmp, os.path.join(tmp, "x.jar")),
                ),
                mock.patch.object(
                    self.mod.urllib.request, "urlretrieve", side_effect=OSError("offline")
                ),
                redirect_stdout(out),
            ):
                self.mod.install_epubcheck()
            self.assertIn("download failed", out.getvalue())
        with tempfile.TemporaryDirectory() as tmp:
            archive = os.path.join(tmp, "epubcheck.zip")
            with open(archive, "w", encoding="utf-8") as handle:
                handle.write("not zip")
            out = io.StringIO()
            with (
                mock.patch.object(
                    self.mod,
                    "epubcheck_paths",
                    return_value=(tmp, os.path.join(tmp, "x.jar")),
                ),
                mock.patch.object(
                    self.mod.urllib.request, "urlretrieve", lambda _url, target: None
                ),
                redirect_stdout(out),
            ):
                self.mod.install_epubcheck()
            self.assertIn("unpack failed", out.getvalue())

    def test_report_and_platform_paths_with_failures(self):
        # Reading the active config under a mocked `isfile` would see a fake
        # `data/book/book.toml`; bind the module copy bootstrap actually holds.
        self.mod._config.current()
        with mock.patch.object(self.mod.os, "name", "nt"):
            self.assertTrue(self.mod.venv_python().endswith("python.exe"))
        with (
            mock.patch.object(self.mod.os.path, "isfile", return_value=True),
            mock.patch.object(self.mod.subprocess, "check_output", side_effect=OSError()),
        ):
            lines = self.mod.report("req.txt")
        self.assertTrue(lines[0].startswith("venv   : "))
        with (
            mock.patch.object(self.mod.os.path, "isfile", return_value=False),
            mock.patch.object(self.mod.subprocess, "call", return_value=0),
            mock.patch.object(self.mod.shutil, "which", return_value=None),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.mod._install_python("req.txt"), 0)

    def test_epubcheck_unreadable_marker_and_failed_mkdir_and_marker_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            jar = os.path.join(tmp, "epubcheck.jar")
            marker = os.path.join(tmp, ".version")
            with open(jar, "w", encoding="utf-8") as handle:
                handle.write("jar")
            with open(marker, "w", encoding="utf-8") as handle:
                handle.write("old\n")
            out = io.StringIO()
            with (
                mock.patch.object(self.mod, "epubcheck_paths", return_value=(tmp, jar)),
                mock.patch.object(self.mod.urllib.request, "urlretrieve", side_effect=OSError("x")),
                redirect_stdout(out),
            ):
                self.mod.install_epubcheck()
            self.assertIn("fetching", out.getvalue())
        with tempfile.TemporaryDirectory() as tmp:
            err = io.StringIO()
            with (
                mock.patch.object(
                    self.mod,
                    "epubcheck_paths",
                    return_value=(os.path.join(tmp, "no", "dir"), os.path.join(tmp, "x.jar")),
                ),
                mock.patch.object(self.mod.os, "makedirs", side_effect=OSError("denied")),
                redirect_stderr(err),
                redirect_stdout(io.StringIO()),
            ):
                self.mod.install_epubcheck()
            self.assertIn("cannot create", err.getvalue())


    def test_install_python_no_uv_creates_venv_when_missing(self):
        calls = []

        def fake_call(command):
            calls.append(command)
            return 0

        with (
            mock.patch.object(self.mod.shutil, "which", return_value=None),
            mock.patch.object(self.mod.os.path, "isfile", return_value=False),
            mock.patch.object(self.mod.subprocess, "call", side_effect=fake_call),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.mod._install_python("req.txt"), 0)
        self.assertIn("-m", calls[0])
        self.assertEqual(calls[0][1], "-m")

    def test_install_python_reuses_existing_venv_without_uv(self):
        with (
            mock.patch.object(self.mod.shutil, "which", return_value=None),
            mock.patch.object(self.mod.os.path, "isfile", return_value=True),
            mock.patch.object(self.mod.subprocess, "call", return_value=0),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.mod._install_python("req.txt"), 0)

    def test_epubcheck_unreadable_marker_cleanup_errors_and_marker_write_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            jar = os.path.join(tmp, "epubcheck.jar")
            marker = os.path.join(tmp, "marker-dir")
            os.makedirs(marker)
            with open(jar, "w", encoding="utf-8") as handle:
                handle.write("jar")
            with (
                mock.patch.object(self.mod, "epubcheck_paths", return_value=(tmp, jar)),
                mock.patch.object(self.mod.os.path, "isfile", return_value=True),
                mock.patch.object(self.mod.urllib.request, "urlretrieve", side_effect=OSError("x")),
                redirect_stdout(io.StringIO()),
            ):
                self.mod.install_epubcheck()
        with tempfile.TemporaryDirectory() as tmp:
            jar = os.path.join(tmp, "epubcheck.jar")
            member = f"epubcheck-{self.mod.EPUBCHECK_VERSION}/epubcheck.jar"
            stale_dir = os.path.join(tmp, f"epubcheck-{self.mod.EPUBCHECK_VERSION}")
            os.makedirs(stale_dir)

            def fake_retrieve(_url: str, target: str) -> None:
                with zipfile.ZipFile(target, "w") as bundle:
                    bundle.writestr(member, "bytes")

            with (
                mock.patch.object(self.mod, "epubcheck_paths", return_value=(tmp, jar)),
                mock.patch.object(self.mod.urllib.request, "urlretrieve", fake_retrieve),
                mock.patch.object(self.mod.shutil, "rmtree", side_effect=OSError("busy")),
                mock.patch.object(self.mod.os, "remove", side_effect=OSError("busy")),
                redirect_stdout(io.StringIO()),
            ):
                self.mod.install_epubcheck()
            self.assertTrue(os.path.isfile(jar))
        with tempfile.TemporaryDirectory() as tmp:
            jar = os.path.join(tmp, "epubcheck.jar")
            marker_dir = os.path.join(tmp, ".version")
            os.makedirs(marker_dir)

            def fake_retrieve2(_url: str, target: str) -> None:
                with zipfile.ZipFile(target, "w") as bundle:
                    bundle.writestr(member, "bytes")

            with (
                mock.patch.object(self.mod, "epubcheck_paths", return_value=(tmp, jar)),
                mock.patch.object(self.mod.urllib.request, "urlretrieve", fake_retrieve2),
                redirect_stdout(io.StringIO()),
            ):
                self.mod.install_epubcheck()
            self.assertTrue(os.path.isfile(jar))


class RunLongTest(unittest.TestCase):
    def setUp(self):
        self.mod = __import__("ops.run_long", fromlist=["run_long"])
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.runs = os.path.join(self.tmp.name, "logs", "run")
        os.makedirs(self.runs)
        self.patch = mock.patch.object(self.mod, "runs_dir", return_value=self.runs)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_status_reads_verdict_and_liveness(self):
        log = os.path.join(self.runs, "demo.log")
        with open(log, "w", encoding="utf-8") as handle:
            handle.write("noise\n✅ pass  (1s)\n")
        with open(os.path.join(self.runs, "demo.pid"), "w", encoding="utf-8") as handle:
            handle.write("999999")
        out = io.StringIO()
        with (
            mock.patch.object(self.mod.os, "kill", side_effect=ProcessLookupError()),
            redirect_stdout(out),
        ):
            self.assertEqual(self.mod.main(["status", "demo"]), 0)
        self.assertIn("demo  finished  ✅ pass  (1s)", out.getvalue())
        with (
            mock.patch.object(self.mod.os, "kill", side_effect=PermissionError()),
            mock.patch.object(self.mod, "_pid", return_value=5),
            redirect_stdout(out),
        ):
            self.assertEqual(self.mod.status("none"), 0)

    def test_empty_status_and_label_filter(self):
        self.assertEqual(self.mod.status("missing"), 0)
        self.assertEqual(self.mod.status(), 0)

    def test_start_writes_pid_and_reports_path(self):
        class Proc:
            pid = 4242

        out = io.StringIO()
        with (
            mock.patch.object(self.mod._proc, "detached", return_value=Proc()),
            redirect_stdout(out),
        ):
            self.assertEqual(self.mod.start("job", ["echo", "hi"]), 0)
        self.assertIn("started job (pid 4242) -> logs/run/job.log", out.getvalue())
        with open(os.path.join(self.runs, "job.pid"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "4242")
        self.assertEqual(self.mod.start("job", []), 2)

    def test_stop_and_run_child(self):
        with open(os.path.join(self.runs, "job.pid"), "w", encoding="utf-8") as handle:
            handle.write("12")
        with mock.patch.object(self.mod._proc, "terminate_group", return_value=True) as stop:
            self.assertEqual(self.mod.stop("job"), 0)
        stop.assert_called_once_with(12)
        with mock.patch.object(self.mod._proc, "terminate_group", return_value=False):
            self.assertEqual(self.mod.stop("missing"), 0)
        out = io.StringIO()
        with (
            mock.patch.object(self.mod.subprocess, "call", return_value=3),
            redirect_stdout(out),
        ):
            self.assertEqual(self.mod.run_child(["cmd"]), 3)
        self.assertIn("exit=3", out.getvalue())

    def test_usage_errors_and_help(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.mod.main(["--help"]), 0)
        self.assertEqual(self.mod.main(["stop"]), 2)
        with mock.patch.object(self.mod, "start", return_value=0) as start:
            self.assertEqual(self.mod.main(["start", "run", "--", "echo", "hi"]), 0)
        start.assert_called_once_with("run", ["echo", "hi"])
        with mock.patch.object(self.mod, "start", return_value=0) as start:
            self.assertEqual(self.mod.main(["start", "--", "echo"]), 0)
        start.assert_called_once_with("run", ["echo"])

    def test_runs_dir_and_alive_true_and_pid_write_error(self):
        with mock.patch.object(self.mod, "toolchain_root", return_value=self.tmp.name):
            self.assertTrue(self.mod.runs_dir().endswith("logs/run"))
        with mock.patch.object(self.mod.os, "kill", return_value=None):
            self.assertTrue(self.mod._alive(4))
        class Proc:
            pid = 7

        real_open = open

        def fake_open(path, *args, **kwargs):
            if str(path).endswith(".pid"):
                raise OSError("disk full")
            return real_open(path, *args, **kwargs)

        with (
            mock.patch.object(self.mod._proc, "detached", return_value=Proc()),
            mock.patch("builtins.open", side_effect=fake_open),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(self.mod.start("job2", ["echo"]), 2)

    def test_verdict_truncates_long_logs(self):
        log = os.path.join(self.runs, "big.log")
        with open(log, "w", encoding="utf-8") as handle:
            handle.write("x" * 20000 + "\nexit=0\n")
        self.assertEqual(self.mod._verdict(log), "exit=0")
        self.assertEqual(self.mod._alive(-1), False)
        with mock.patch.object(self.mod.os, "kill", side_effect=OSError()):
            self.assertEqual(self.mod._alive(9), False)

    def test_error_paths_and_pid_parse(self):
        with open(os.path.join(self.runs, "bad.pid"), "w", encoding="utf-8") as handle:
            handle.write("not-a-pid")
        with open(os.path.join(self.runs, "other.txt"), "w", encoding="utf-8") as handle:
            handle.write("x")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.mod.status(), 0)
        self.assertEqual(self.mod._pid("bad"), 0)
        with mock.patch.object(self.mod.os, "kill", side_effect=PermissionError()):
            self.assertTrue(self.mod._alive(5))
        with mock.patch.object(
            self.mod, "runs_dir", return_value=os.path.join(self.tmp.name, "absent")
        ):
            self.assertEqual(self.mod.status(), 0)
        with mock.patch.object(self.mod.os, "makedirs", side_effect=OSError("denied")):
            self.assertEqual(self.mod.start("x", ["echo"]), 2)
        out = io.StringIO()
        with mock.patch.object(
            self.mod, "_proc", mock.Mock(detached=mock.Mock(side_effect=OSError("denied")))
        ):
            with redirect_stdout(out):
                self.assertEqual(self.mod.start("x", ["echo"]), 2)
        self.assertEqual(self.mod.main(["bogus"]), 2)
        out = io.StringIO()
        with (
            mock.patch.object(self.mod, "status", return_value=0) as status,
            redirect_stdout(out),
        ):
            self.assertEqual(self.mod.main([]), 0)
        status.assert_called_once_with("")


class ContentGatesTest(unittest.TestCase):
    def test_check_content_edit_reports_ok_and_failures(self):
        mod = loaded("check_content_edit")
        with mock.patch.object(mod.actions, "_run", side_effect=[(0, ""), (0, "")]):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(mod.main([]), 0)
        self.assertIn("ok   compare_prose", out.getvalue())
        with mock.patch.object(mod.actions, "_run", side_effect=[(1, "lost"), (0, "")]):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(mod.main(["HEAD~1"]), 1)
        self.assertIn("FAIL compare_prose", out.getvalue())
        self.assertIn("lost", out.getvalue())
        with mock.patch.object(mod.actions, "_run", return_value=(1, "")):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(mod.main(["--help"]), 0)
        self.assertIn("Judge", out.getvalue())

    def test_check_book_builds_first_unless_no_build(self):
        mod = loaded("check_book")
        calls = []

        def fake_make(*args, **kwargs):
            calls.append(args)
            callback = kwargs.get("on_line")
            if callable(callback):
                callback("line")
            return 0, "line\n"

        out = io.StringIO()
        with mock.patch.object(mod.actions, "_make", side_effect=fake_make), redirect_stdout(out):
            self.assertEqual(mod.main([]), 0)
        self.assertEqual(calls[0], ("build",))
        self.assertIn("check", calls[1])
        self.assertIn("line", out.getvalue())
        calls.clear()
        with mock.patch.object(mod.actions, "_make", side_effect=fake_make), redirect_stdout(out):
            self.assertEqual(mod.main(["--no-build"]), 0)
        self.assertEqual(len(calls), 1)
        with mock.patch.object(mod.actions, "_make", return_value=(2, "")):
            self.assertEqual(mod.main([]), 2)
        with redirect_stdout(out):
            self.assertEqual(mod.main(["--help"]), 0)


class InstallHooksTest(unittest.TestCase):
    def setUp(self):
        self.mod = loaded("install_hooks")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = os.path.join(self.tmp.name, "repo")
        self.toolchain = os.path.join(self.repo, "bookwright")
        os.makedirs(os.path.join(self.repo, ".githooks"))
        os.makedirs(self.toolchain)
        for name in ("pre-commit", "pre-push"):
            with open(os.path.join(self.repo, ".githooks", name), "w", encoding="utf-8") as handle:
                handle.write("#!/usr/bin/env bash\necho ok\n")
        self.patch = mock.patch.object(self.mod._config, "TOOLCHAIN_ROOT", self.toolchain)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_print_shows_the_hook_lines_without_configuring(self):
        out = io.StringIO()
        with (
            mock.patch.object(self.mod.subprocess, "run", return_value=mock.Mock(returncode=0)),
            redirect_stdout(out),
        ):
            self.assertEqual(self.mod.main(["--print"]), 0)
        self.assertIn("core.hooksPath = .githooks", out.getvalue())
        self.assertIn("echo ok", out.getvalue())

    def test_install_sets_hooks_path_and_chmods(self):
        calls = []
        out = io.StringIO()
        with (
            mock.patch.object(self.mod.subprocess, "run", return_value=mock.Mock(returncode=0)),
            mock.patch.object(
                self.mod.subprocess, "call", side_effect=lambda c, **kwargs: calls.append(c)
            ),
            redirect_stdout(out),
        ):
            self.assertEqual(self.mod.main([]), 0)
        self.assertEqual(calls[0], ["git", "config", "core.hooksPath", ".githooks"])
        self.assertIn("installed:", out.getvalue())

    def test_not_a_git_checkout_exits_two(self):
        with mock.patch.object(self.mod.subprocess, "run", return_value=mock.Mock(returncode=1)):
            self.assertEqual(self.mod.main([]), 2)

    def test_help_prints_the_docstring(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.mod.main(["--help"]), 0)
        self.assertIn("Point git", out.getvalue())


class RunLongPathsTest(unittest.TestCase):
    def test_runs_dir_sits_under_the_toolchain_logs(self):
        mod = __import__("ops.run_long", fromlist=["run_long"])
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            mod, "toolchain_root", return_value=tmp
        ):
            self.assertEqual(mod.runs_dir(), os.path.join(tmp, "logs", "run"))


class ProcHelpersTest(unittest.TestCase):
    def setUp(self):
        self.mod = import_module("lib._proc")

    def test_detached_and_terminate_platform_branches(self):
        with (
            mock.patch.object(self.mod, "windows", return_value=True),
            mock.patch.object(self.mod.subprocess, "Popen") as popen,
        ):
            self.mod.detached(["a"], "/tmp", io.StringIO())
        self.assertIn("creationflags", popen.call_args.kwargs)
        with (
            mock.patch.object(self.mod, "windows", return_value=False),
            mock.patch.object(self.mod.subprocess, "Popen") as popen,
        ):
            self.mod.detached(["a"], "/tmp", io.StringIO())
        self.assertTrue(popen.call_args.kwargs.get("start_new_session"))
        with (
            mock.patch.object(self.mod, "windows", return_value=True),
            mock.patch.object(self.mod.os, "kill") as kill,
        ):
            self.assertTrue(self.mod.terminate_group(3))
        kill.assert_called_once()
        with (
            mock.patch.object(self.mod, "windows", return_value=False),
            mock.patch.object(self.mod.os, "killpg") as killpg,
        ):
            self.assertTrue(self.mod.terminate_group(3))
        killpg.assert_called_once()
        with (
            mock.patch.object(self.mod, "windows", return_value=False),
            mock.patch.object(self.mod.os, "killpg", side_effect=OSError()),
        ):
            self.assertFalse(self.mod.terminate_group(3))


if __name__ == "__main__":
    unittest.main()
