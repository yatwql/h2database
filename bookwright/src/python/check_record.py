#!/usr/bin/env python3
"""What a finished check run leaves behind, and what the next run may reuse.

`check_runner` decides what to run; this module owns the record of a run: the counts
read out of a step's output, the revision the run judged, the day's journal, the timing
history, and the earlier run that makes a repeat pointless.

The dependency runs one way. The record knows nothing about steps, modes or tiers, so a
tier can grow a lane without the recording growing with it, and a test can replace one
function here and see the runner call the replacement.
"""

from __future__ import annotations

import datetime
import importlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib import _config, _fsutil, _log

GIT_TIMEOUT = 10


def book_root() -> str:
    """Active book root, resolved per call (see make.book_root)."""
    return _config.current().root


def repo_root() -> str:
    return os.path.dirname(book_root())


# The logger is named here as well as in the runner: a journal written through this
# module must land where the runner's own lines land, not in a second log.
LOG = _log.get_logger("check")


def pytest_counts(output: str) -> dict:
    """Passed/failed/skipped the suite reported, so a run is readable as numbers.

    The summary says a step failed; how much of the suite ran is only in the log
    text. These counts make "the gate caught one failure out of 1100" visible from
    the record alone.
    """
    counts = {}
    for name in ("passed", "failed", "skipped", "errors", "deselected"):
        match = re.search(r"(\d+)\s+" + name + r"\b", output)
        if match:
            counts[name.rstrip("s")] = int(match.group(1))
    return counts


def git_state(root: str) -> dict:
    """The revision the gate judged, and whether the tree was dirty.

    A gate run answers "is this tree good"; without the revision the record cannot
    say which tree it meant, and a later reader has no way to reproduce it.
    """

    def run(*args: str) -> str:
        try:
            proc = subprocess.run(
                ["git", *args],
                cwd=root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                timeout=GIT_TIMEOUT,
            )
        except (OSError, subprocess.SubprocessError):  # pragma: no cover - no git
            return ""
        return proc.stdout.strip() if proc.returncode == 0 else ""

    return {
        "commit": run("rev-parse", "--short", "HEAD"),
        "dirty": bool(run("status", "--porcelain")),
    }


def last_durations() -> dict[str, float]:
    """Seconds the newest run of each mode took, from the timing history.

    A caller with a wall-clock budget (an agent turn, a CI job) needs this before it
    starts a gate, not after: `p1` is minutes and a module's tests are one second.
    """
    try:
        perf = importlib.import_module("audit.perf_baseline")
    except ImportError:  # pragma: no cover - audit layer always present here
        return {}
    seen: dict[str, float] = {}
    for run_row in perf.history():
        mode = str(run_row.get("mode") or "")
        if mode and mode not in seen:
            seen[mode] = float(run_row.get("seconds") or 0.0)
    return seen


def _record_perf(summary: dict) -> None:
    """Feed the timing history so delivery-speed regressions are visible."""
    try:
        perf = importlib.import_module("audit.perf_baseline")
    except ImportError:  # pragma: no cover - audit layer always present here
        return
    perf.record(
        {
            "ts": datetime.datetime.now().isoformat(timespec="seconds"),
            "mode": summary.get("mode", ""),
            "seconds": summary.get("seconds", 0.0),
            "steps": summary.get("steps", []),
        }
    )


# A day is the unit a person looks back at, so the day is the file: the run log is
# appended to, and each run's summary is one line in the jsonl beside it. There is
# nothing to delete when a run passes — and nothing to lose when one fails: the
# failing run keeps its own section inside the same day's log.
def _prune_logs(logs: str, now: datetime.datetime) -> None:
    """Delete run reports and rollups older than the configured retention."""
    # one retention governs every log: the rotating file and these reports
    days = _log.retention_days()
    cutoff = (now - datetime.timedelta(days=days)).date()
    try:
        names = os.listdir(logs)
    except OSError:
        return  # no directory, nothing to prune
    for name in names:
        # `check-<mode>-<date>.<ext>`: ISO today, the compact form from older runs
        match = re.match(r"check-(?:[a-z0-9-]*?-)?(\d{4}-\d{2}-\d{2}|\d{8})(?:-|\.)", name)
        if match is None:
            continue
        token, fmt = match.group(1), ("%Y-%m-%d" if "-" in match.group(1) else "%Y%m%d")
        try:
            stamp = datetime.datetime.strptime(token, fmt).date()
        except ValueError:
            continue
        if stamp >= cutoff:
            continue
        try:
            os.remove(os.path.join(logs, name))
        except OSError as exc:  # pragma: no cover - already gone
            LOG.debug("could not prune %s: %s", name, exc)


def report_paths(mode: str, when: datetime.datetime) -> tuple[str, str]:
    """The day's journal for this mode: one log and one jsonl, appended per run.

    The date is ISO (`2026-11-24`), as in the archive and the snapshots: a filename a
    person can read, and a lexicographic order that is still chronological.
    """
    # the day journal belongs to the tree: it records runs, not book content
    directory = os.path.join(_config.TOOLCHAIN_ROOT, "logs")
    _fsutil.ensure_dir(directory)
    base = os.path.join(directory, f"check-{mode}-{when:%Y-%m-%d}")
    return base + ".log", base + ".jsonl"


def _log_size(path: str) -> int:
    """Bytes already in the journal; 0 when it does not exist yet."""
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


# A gate costs minutes, and a turn has one budget: re-running the same tier twice in a
# row buys nothing (the tree did not change, so neither will the answer). This is the
# rule `CLAUDE.md` used to ask a reader to remember, moved into the code.
RERUN_WINDOW_MINUTES = 10
# `dist/` is gitignored, so `HEAD` and the tree cannot say whether a delivery happened.
# What says it is the run's own record of the files it left behind, and the only thing
# left to compare is their timestamps: a filesystem stamps a coarse mtime, so a run's
# own artifact may look a second older than the run that wrote it.
ARTIFACT_SLACK_SECONDS = 2


def produced_artifacts(paths) -> dict[str, int]:
    """The files of ``paths`` that exist, by basename: what the run left in `dist/`.

    A run states the delivery it produced, so a later reader does not have to infer it
    from a revision that cannot see an ignored directory.
    """
    out: dict[str, int] = {}
    for path in paths:
        try:
            out[os.path.basename(path)] = os.path.getsize(path)
        except OSError:
            continue
    return out


def artifacts_intact(previous: dict) -> bool:
    """Whether what the earlier run produced is still in `dist/`, and not older than it.

    Between two runs of the same revision on a clean tree, the artifacts are the one
    thing that can have changed: a `p2` whose `deliver` never ran, one that shipped a
    different manuscript, and one that shipped this one are the same revision. A run
    that recorded no artifact (the `p0` tier writes none) has nothing to answer for.
    """
    names = previous.get("artifacts") or {}
    if not names:
        return True
    try:
        started = datetime.datetime.fromisoformat(str(previous.get("started_at")))
    except (TypeError, ValueError):
        return False
    for name in names:
        try:
            mtime = os.path.getmtime(os.path.join(_config.DIST_DIR, name))
        except OSError:
            return False
        if mtime + ARTIFACT_SLACK_SECONDS < started.timestamp():
            return False
    return True


def last_run(mode: str, when: datetime.datetime) -> dict:
    """The newest recorded run of this mode today, or {} when there is none."""
    journal = report_paths(mode, when)[1]
    if not os.path.isfile(journal):
        return {}
    try:
        rows = [line for line in _fsutil.read_text(journal).splitlines() if line.strip()]
    except (OSError, ValueError):
        return {}
    for line in reversed(rows):
        try:
            payload = json.loads(line)
        except ValueError:
            continue
        if isinstance(payload, dict):
            return payload
    return {}


def redundant_run(mode: str, when: datetime.datetime, selection: dict | None = None) -> dict:
    """The earlier run that makes this one a repeat, or {} when it is worth running.

    Only a *passing* run of the same `HEAD` with a clean tree counts: a dirty tree can
    differ between two runs with the same revision, and a failing run is exactly what a
    re-run is for. A narrowed run (`--only`, `--skip`, `--marker`) is never a repeat of
    the full tier: it answers a different question about the same tree.
    """
    if any(value for value in (selection or {}).values()):
        return {}
    previous = last_run(mode, when)
    if not previous or not previous.get("ok"):
        return {}
    recorded = previous.get("git") or {}
    current = git_state(repo_root())
    if recorded.get("dirty") or current.get("dirty"):
        return {}
    if not recorded.get("commit") or recorded.get("commit") != current.get("commit"):
        return {}
    try:
        started = datetime.datetime.fromisoformat(str(previous.get("started_at")))
    except (TypeError, ValueError):
        return {}
    if (when - started).total_seconds() > RERUN_WINDOW_MINUTES * 60:
        return {}
    if not artifacts_intact(previous):
        return {}
    return previous
