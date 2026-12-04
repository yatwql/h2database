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
    """
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=cwd,
        env=env,
        start_new_session=True,
    )
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except OSError:
            proc.kill()
        proc.communicate()
        raise
    return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)
