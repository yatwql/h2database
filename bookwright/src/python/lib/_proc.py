#!/usr/bin/env python3
"""Run one child in its own session, so a wall-clock bound takes its children with it.

`subprocess.run(..., timeout=)` kills only the direct child it started: a timed-out
pytest leaves its xdist workers and its browser behind, and an orphan keeps burning CPU
while the next run is judged slow for a reason nobody can see. Killing the process group
takes the grandchildren too.

Both places that put a bound on a suite run — the step runner in `make.py` and the
coverage gate in `lib/_coverage.py` — come here, so the mechanism has one home and the
bound is real wherever it is declared.
"""

from __future__ import annotations

import os
import signal
import subprocess
from typing import IO


def windows() -> bool:
    """Whether this process is running on Windows, asked per call."""
    return os.name == "nt"


def new_group_flag() -> int:
    """`CREATE_NEW_PROCESS_GROUP` where it exists, 0 on the platforms that lack it."""
    return int(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))


def _spawn(cmd: list[str], cwd: str | None, env: dict[str, str] | None) -> subprocess.Popen[str]:
    """Start the child in a group of its own: a session on POSIX, a group on Windows.

    Two calls rather than one with a platform-shaped keyword dict: `start_new_session` is
    rejected by `Popen` on Windows and `creationflags` exists only there, so each call
    names exactly the keywords its platform accepts.
    """
    if windows():
        return subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=cwd,
            env=env,
            creationflags=new_group_flag(),
        )
    return subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=cwd,
        env=env,
        start_new_session=True,
    )


def run_in_own_group(
    cmd: list[str],
    *,
    timeout: float | None = None,
    cwd: str | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run ``cmd`` in a new session and return its streams; kill the group when over.

    Both callers read the child's output (a step's stage lines, a failed measured run's
    traceback), so the two pipes and ``text=True`` are part of what this returns rather
    than something each caller spells again. ``timeout`` is the bound the caller declared;
    on expiry the group is killed, the child is reaped, and ``TimeoutExpired`` is raised
    to the caller, which owns what a timeout means for its own step.

    On Windows there is no session to signal: the child is started in its own process
    group and a timeout ends the direct child. Grandchildren of a timed-out step are a
    POSIX guarantee; on Windows the step's own timeout is what bounds it.
    """
    proc = _spawn(cmd, cwd, env)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            if windows():
                proc.kill()
            else:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except OSError:
            proc.kill()
        proc.communicate()
        raise
    return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)


def detached(command: list[str], cwd: str, stdout: IO[str]) -> subprocess.Popen:
    """Start a child detached from this one and let it write into `stdout`.

    `run-long` is the caller: a 10-minute gate must outlive the shell call that started
    it. The platform branch lives here next to `_spawn`, so the POSIX session and the
    Windows process group are decided in one module.
    """
    if windows():
        return subprocess.Popen(
            command,
            stdout=stdout,
            stderr=subprocess.STDOUT,
            cwd=cwd,
            creationflags=new_group_flag(),
        )
    return subprocess.Popen(
        command,
        stdout=stdout,
        stderr=subprocess.STDOUT,
        cwd=cwd,
        start_new_session=True,
    )


def terminate_group(pid: int) -> bool:
    """Ask a detached child's group to stop; False when it was already gone."""
    try:
        if windows():
            os.kill(pid, signal.SIGTERM)
        else:
            os.killpg(pid, signal.SIGTERM)
    except OSError:
        return False
    return True
