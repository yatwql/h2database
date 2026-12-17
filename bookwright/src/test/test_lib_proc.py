#!/usr/bin/env python3
"""One bounded child run: the group is started here, so the bound takes the children too.

`subprocess.run(..., timeout=)` kills only the direct child: a timed-out pytest keeps its
xdist workers and its browser, and the next run is judged slow for a reason nobody can see.
The case below starts a child that spawns a grandchild, times out, and asks whether the
grandchild survived — the one thing a mock cannot answer.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import _fixture

TAGS = ("layer:lib", "tier:fast")

_fixture.ensure_tools_path()

import _proc  # noqa: E402 - the path above makes it importable

# A child that leaves a grandchild behind and records its pid: killing only the child
# would leave the grandchild sleeping, which is exactly what the group kill prevents.
SPAWNER = """
import subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
open(sys.argv[1], "w").write(str(child.pid))
time.sleep(60)
"""


class BoundedRunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pidfile = os.path.join(self.tmp.name, "grandchild.pid")

    def test_a_finished_child_returns_its_streams(self):
        result = _proc.run_in_own_group(
            [sys.executable, "-c", "print('out'); print('err', file=__import__('sys').stderr)"]
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "out")
        self.assertEqual(result.stderr.strip(), "err")

    @unittest.skipIf(os.name == "nt", "进程组是 POSIX 的保证：Windows 只结束直接子进程")
    def test_a_timeout_leaves_no_child_running(self):
        started = time.perf_counter()
        with self.assertRaises(subprocess.TimeoutExpired):
            _proc.run_in_own_group([sys.executable, "-c", SPAWNER, self.pidfile], timeout=1.5)
        self.assertLess(time.perf_counter() - started, 30)
        with open(self.pidfile, encoding="utf-8") as handle:
            grandchild = int(handle.read())
        # the grandchild is not ours to wait for, so a signal-0 probe is the check: a
        # live pid accepts it, a killed one raises, and a lingering zombie is reaped by
        # its own init rather than counted as running.
        deadline = time.perf_counter() + 10
        alive = True
        while alive and time.perf_counter() < deadline:
            try:
                os.kill(grandchild, 0)
            except ProcessLookupError:
                alive = False
            else:
                time.sleep(0.05)
        self.assertFalse(alive, f"grandchild {grandchild} outlived the bound")

    @unittest.skipIf(os.name == "nt", "killpg 在 Windows 上不存在，走的是 proc.kill() 分支")
    def test_a_group_that_cannot_be_signalled_still_kills_the_child(self):
        proc = mock.Mock(pid=4321, returncode=-9)
        proc.communicate.side_effect = [subprocess.TimeoutExpired("cmd", 1), ("", "")]
        with (
            mock.patch.object(_proc.subprocess, "Popen", return_value=proc),
            mock.patch.object(_proc.os, "killpg", side_effect=OSError("gone")),
            self.assertRaises(subprocess.TimeoutExpired),
        ):
            _proc.run_in_own_group(["demo"], timeout=1)
        proc.kill.assert_called_once()


class PlatformTest(unittest.TestCase):
    """Windows has no session to start: the child gets a process group instead."""

    def setUp(self):
        self.mod = __import__("lib._proc", fromlist=["x"])

    def spawned_kwargs(self, on_windows: bool) -> dict:
        seen: dict = {}

        class FakeProc:
            pid = 1
            returncode = 0

            def communicate(self, timeout=None):
                return "", ""

        def fake_popen(cmd, **kwargs):
            seen.update(kwargs)
            return FakeProc()

        with (
            mock.patch.object(self.mod, "windows", return_value=on_windows),
            mock.patch.object(self.mod.subprocess, "Popen", side_effect=fake_popen),
        ):
            self.mod.run_in_own_group(["echo", "x"])
        return seen

    def test_windows_starts_a_process_group_not_a_session(self):
        kwargs = self.spawned_kwargs(True)
        self.assertNotIn("start_new_session", kwargs)
        self.assertIn("creationflags", kwargs)

    def test_posix_starts_a_session(self):
        kwargs = self.spawned_kwargs(False)
        self.assertTrue(kwargs.get("start_new_session"))
        self.assertNotIn("creationflags", kwargs)

    def test_the_group_flag_is_zero_where_the_constant_is_missing(self):
        class NoFlags:
            """A `subprocess` module without the Windows-only constant."""

        with mock.patch.object(self.mod, "subprocess", NoFlags()):
            self.assertEqual(self.mod.new_group_flag(), 0)


if __name__ == "__main__":
    unittest.main()
