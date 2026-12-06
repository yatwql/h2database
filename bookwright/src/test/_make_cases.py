#!/usr/bin/env python3
"""Shared seams for the `make.py` suites: the toolchain path, the gates, a finished child."""

from __future__ import annotations

import importlib
import os
import sys
from unittest import mock

TOOLS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

# The coverage gate measures and ratchets in `lib/_coverage`; `make` re-exports its
# names, so a test that patches one of the gate's own seams patches it there.
_coverage = importlib.import_module("lib._coverage")
# The measured run is a bounded child of its own session (`lib/_proc`), not a
# `subprocess.run` call: the seam to patch is there.
_proc = importlib.import_module("lib._proc")
# `cover` is bounded by the verification runner's own per-step allowance for a full run.
_runner = importlib.import_module("check_runner")


def completed(code: int = 0, out: str = "", err: str = ""):
    """A finished subprocess, as `_step_process` returns one."""
    result = mock.Mock()
    result.returncode = code
    result.stdout = out
    result.stderr = err
    return result
