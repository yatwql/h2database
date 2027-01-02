#!/usr/bin/env python3
"""The toolchain's own layering, named once.

`docs/managements/technical.md` §2.3 is the authority for *which edge* between two
layers is allowed; this module is the authority for *which directories are layers*.
The same six names used to be typed out in the architecture check five times, in the
LLM policy and in the two regexes of the gate-trace check: a layer added to one of
them stayed invisible to the rest, which is how the matrix and the checks drift apart
without either going red.

Nothing here reads a book: the layering is the toolchain's, not the manuscript's.
"""

from __future__ import annotations

LIB = "lib"
"""The foundation: every other layer may import it, it imports none of them."""

CORE = "core"
INGEST = "ingest"
MANUSCRIPT = "manuscript"
AUDIT = "audit"
RENDER = "render"
"""The domain layers, `core` first: it is the one the channel may reach."""

OPS = "ops"
"""Orchestration: long-running jobs, batch loops and process wrappers."""

APP = "app"
"""The channel: it renders, and calls the domain through `core` only."""

DOMAIN = (CORE, INGEST, MANUSCRIPT, AUDIT, RENDER)
SIBLINGS = (INGEST, MANUSCRIPT, AUDIT, RENDER)
"""The domain layers that stand beside each other: no sibling imports."""

LAYERS = DOMAIN + (OPS, APP)
"""Every layer above `lib`, in dependency order."""

ALL = (LIB,) + LAYERS
"""Every top-level package of the toolchain, `lib` first."""

SCRIPT_DIRS = (LIB,) + SIBLINGS
"""Where entry scripts live: the directories a step table or a manual can name."""


def alternation(layers: tuple[str, ...] = ALL) -> str:
    """The names as a regex alternation: `(?:lib|core|…)`.

    A regex that has to recognise a layer cannot import the tuple, so it asks for the
    same constant's text instead of re-typing the names.
    """
    return "(?:" + "|".join(layers) + ")"
