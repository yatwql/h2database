#!/usr/bin/env python3
"""Compare the current book with one snapshot, on the side that snapshot carries.

Which halves to measure is this module's decision: a manuscript snapshot is compared on
its manuscript, an artifacts snapshot on its artifacts, and a pair on both — so a
comparison never reports a side the chosen snapshot does not carry.

Neither measuring nor writing happens here. `audit/compare.py` measures, `make.py
compare` writes the markdown and its JSON under `[reports].dir`, and the runner that
drives that child is passed in (`core/actions.py` owns child processes). This module
decides the request, words it, and hands back where the report landed.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib._lazy import config as _config

from core import snapshots

# The two sides a snapshot can carry, in the order a report reads them.
SIDES = ("manuscript", "artifacts")


def sides(record: dict) -> tuple[str, ...]:
    """Which halves this snapshot asks to compare: both for a pair, else the one it holds."""
    return SIDES if record["kind"] == "pair" else (record["holds"],)


def _halves(record: dict) -> dict[str, str]:
    """Role -> the label of the snapshot directory that carries that role.

    A pair is two directories with two labels, so comparing both means naming each half
    by its own label; the record's own label names only the half it came from.
    """
    labels = {record["holds"]: record["label"]}
    if record["kind"] != "pair" or not record["companions"]:
        return labels
    companion = str(record["companions"][0])
    labels["artifacts" if record["holds"] == "manuscript" else "manuscript"] = companion
    return labels


def _safe(label: str) -> str:
    """A label as a file-name part: a slug layout names a snapshot `<book>/<label>`."""
    return label.replace("/", "-").replace(os.sep, "-").strip() or "current"


def report_path(label: str) -> str:
    """Where this snapshot's report lands: one file per label, overwritten on a re-run."""
    return os.path.join(_config.current().reports_dir(), f"compare-{_safe(label)}.md")


def argv(record: dict, report: str) -> list[str]:
    """The `make.py compare` arguments: the side, the halves it names, and the file."""
    chosen = sides(record)
    args = ["--side", "both" if len(chosen) == 2 else chosen[0]]
    halves = _halves(record)
    for role in chosen:
        args += [f"--{role}", halves.get(role) or record["label"]]
    return args + ["--report", report]


def compare(label: str, runner) -> dict:
    """Compare the book with one snapshot and say where its report went.

    `runner(argv)` runs `make.py compare` and returns its exit code and output. A
    refusal — no such snapshot, or nothing to measure on either end — comes back with
    an empty `report`, because no file was written for it.
    """
    record = snapshots.find(label)
    report = report_path(record["label"])
    code, text = runner(argv(record, report))
    return {
        "label": record["label"],
        "sides": sides(record),
        "code": code,
        "text": text,
        "report": report if code == 0 else "",
    }
