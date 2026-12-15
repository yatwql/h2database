#!/usr/bin/env python3
"""Compatibility re-exports for the shared `core.progress` formatter."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.progress import (  # noqa: F401 - re-exported for the TUI and its tests
    PHASE_LINE,
    STEP_ARTIFACT,
    STEP_FAIL,
    STEP_LABEL,
    STEP_OK,
    STEP_START,
    _alive_text,
    _Completion,
    _stage_text,
    format_output,
)
