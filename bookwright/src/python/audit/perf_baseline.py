#!/usr/bin/env python3
"""Delivery-speed baseline: keep step timings and flag regressions.

The tier runner appends one line per run to `bookwright/logs/perf-history.jsonl`
(gitignored). This gate compares the newest run against the rolling median of
the previous ones, per step, and reports a regression when a step grows beyond
the configured factor plus a small absolute slack.

  compare()            newest run vs history (default: last 20 runs)
  record(summary)      append one run (called by check_runner)
  main --json          machine-readable report
  main --strict        exit 1 on a regression (default: advisory, exit 0)

Thresholds live in style.json [quality] as `perf_regression_factor` and
`perf_regression_slack_s`; defaults are 1.5x and 5s.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import os
import statistics
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _perfhistory
from lib._perfhistory import context_note

# the path comes from `lib/_perfhistory`, so a test run records its history where
# its logs go instead of beside the real deliveries
GIT_TIMEOUT = 10


HISTORY = _perfhistory.path()


# The reviewed floor lives with the other baselines and is versioned; the rolling
# window is scratch. One file for both let an append-only log double as the reference
# it is measured against, so pruning the log moved the target.
def baseline_path() -> str:
    """Where the timing readings live, resolved through `base.json [baselines]`."""
    return _baseline.path_for("perf")


DEFAULT_WINDOW = 20
DEFAULT_RUNS = 200
DEFAULT_FACTOR = 1.5
DEFAULT_SLACK = 5.0


def thresholds() -> tuple[float, float]:
    quality = (
        (_config.STYLE_POLICY.get("quality") or {}) if hasattr(_config, "STYLE_POLICY") else {}
    )
    factor = float(quality.get("perf_regression_factor", DEFAULT_FACTOR))
    slack = float(quality.get("perf_regression_slack_s", DEFAULT_SLACK))
    return factor, slack


def window_runs() -> int:
    """How many runs the rolling window keeps, from style.json [quality]."""
    quality = (
        (_config.STYLE_POLICY.get("quality") or {}) if hasattr(_config, "STYLE_POLICY") else {}
    )
    try:
        return max(1, int(quality.get("perf_history_runs", DEFAULT_RUNS)))
    except (TypeError, ValueError):
        return DEFAULT_RUNS


def _trim(path: str) -> None:
    """Cap the rolling window, keeping the newest runs.

    A log that only grows is a log nobody reads: 11k runs and 1.6 MB answered "how
    fast was the build in March" badly and "how fast is it now" not at all. The
    window keeps enough samples for a median and is rewritten in one atomic replace,
    so a crash mid-trim cannot truncate the history.
    """
    limit = window_runs()
    try:
        with open(path, encoding="utf-8") as handle:
            lines = [line for line in handle if line.strip()]
    except OSError:
        return
    if len(lines) <= int(limit * 1.2):
        return
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.writelines(lines[-limit:])
        os.replace(tmp, path)
    except OSError:  # pragma: no cover - a read-only checkout still runs
        with contextlib.suppress(OSError):
            os.remove(tmp)


def record(summary: dict) -> str:
    """Append one run to the rolling window and return its path.

    The format and the writer live in `lib._perfhistory`, so the delivery steps
    `make.py` records land in the same log this gate reads (`rf-140`).
    """
    _perfhistory.record(
        str(summary.get("mode", "")),
        float(summary.get("seconds", 0.0) or 0.0),
        summary.get("steps", []),
        str(summary.get("ts") or ""),
        target=HISTORY,
    )
    _trim(HISTORY)
    return HISTORY


def history(window: int = DEFAULT_WINDOW) -> list[dict]:
    """Newest runs from the rolling window (format owned by `lib._perfhistory`)."""
    return _perfhistory.history(window, HISTORY)


def p90(values: list[float]) -> float:
    """The 90th percentile of one step's readings, 0.0 when there are none."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(0.9 * (len(ordered) - 1))))
    return round(ordered[index], 2)


def _medians(runs: list[dict]) -> dict:
    """Per-step medians, and per-mode totals, over a set of runs.

    Totals are kept per mode: a `deliver` run and a `p0` run are not the same work,
    and one median across both made every delivery look like a 4x regression.
    """
    per_step: dict[str, list[float]] = {}
    totals: dict[str, list[float]] = {}
    for run in runs:
        mode = str(run.get("mode") or "")
        totals.setdefault(mode, []).append(float(run.get("seconds", 0)))
        for step in run.get("steps") or []:
            per_step.setdefault(step.get("step", "?"), []).append(float(step.get("seconds", 0)))
    return {
        "steps": {
            name: round(statistics.median(values), 2) for name, values in per_step.items() if values
        },
        # the tail matters as much as the middle here: `to_pdf` reads 161-187s on the
        # same input, and a median alone cannot tell a slow build from a noisy machine
        "p90": {name: p90(values) for name, values in per_step.items() if values},
        "totals": {mode: round(statistics.median(values), 2) for mode, values in totals.items()},
        "total": round(statistics.median([v for values in totals.values() for v in values]), 2)
        if totals
        else 0.0,
    }


def load_baseline() -> dict:
    """The reviewed floor, or {} when none has been taken yet."""
    try:
        with open(baseline_path(), encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def save_baseline(
    reviewed_by: str = "", reason: str = "", window: int = DEFAULT_WINDOW, generated_by: str = ""
) -> str:
    """Fix the current medians as the reviewed floor, with who and on what commit.

    The rolling window says how fast the build is now; the floor says how fast it was
    agreed to be. Recording the reviewer and the commit is what lets a later reader
    tell a deliberate slowdown from an accident -- the same shape as the content
    volume baseline.
    """
    problem = _baseline.reviewer_problem(reviewed_by)
    if problem:
        raise _errors.ToolError(f"error: {problem}")
    runs = history(window)
    note = "Reviewed performance floor per step."
    context = context_note(runs[-1].get("context") if runs else None)
    if context:
        note = f"{note} {context}"
    payload = {
        # the newest run's mode: a floor recorded from `p1` must not judge a `deliver`
        "mode": (runs[-1].get("mode", "") if runs else ""),
        "reviewed": {
            "by": reviewed_by,
            # who produced the numbers (a worker, a CI job); the floor above is who
            # accepted them
            "generated_by": generated_by,
            "at": datetime.datetime.now().isoformat(timespec="seconds"),
            "commit": _git_commit(),
            "reason": reason,
            "runs": len(runs),
        },
        **_medians(runs),
    }
    path = baseline_path()
    # the shared writer owns the envelope (gate/kind/keyed_by): hand-rolled JSON lost
    # those three keys, and a baseline without them cannot be inventoried
    _baseline.save_at(
        path,
        payload,
        note=note,
        gate="perf",
        kind="records",
        keyed_by="step-name",
    )
    return path


def _git_commit() -> str:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=_config.TOOLCHAIN_ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=GIT_TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):  # pragma: no cover - no git
        return ""
    return proc.stdout.strip() if proc.returncode == 0 else ""


def compare(window: int = DEFAULT_WINDOW) -> dict:
    """Newest run against the median of the ones before it, per step and total."""
    runs = history(window + 1)
    if len(runs) < 2:
        return {
            "ok": True,
            "reason": "not enough history yet",
            "runs": len(runs),
            "regressions": [],
        }
    previous, latest = runs[:-1], runs[-1]
    factor, slack = thresholds()

    # the reviewed floor when there is one, else the median of the window: a floor
    # that moves with the log cannot tell a regression from the new normal
    floor = load_baseline()
    reference = floor.get("steps") or _medians(previous)["steps"]
    source = "baseline" if floor else "history"

    regressions = []
    for step in latest.get("steps") or []:
        name = step.get("step", "?")
        current = float(step.get("seconds", 0))
        base = float(reference.get(name, 0.0))
        if base <= 0:
            continue
        limit = base * factor + slack
        if current > limit:
            regressions.append(
                {
                    "step": name,
                    "seconds": current,
                    "median": round(base, 2),
                    "limit": round(limit, 2),
                    "factor": factor,
                }
            )
    # Totals are only comparable within one mode: a `deliver` run and a `p0` run
    # measure different work, and their step names do not even overlap.
    mode = str(latest.get("mode") or "")
    floor_totals = floor.get("totals") or {}
    total_base = float(floor_totals.get(mode) or 0)
    if not total_base and (not floor.get("mode") or floor.get("mode") == mode):
        total_base = float(floor.get("total") or 0)
    if not total_base:
        total_base = float(_medians([run for run in previous if run.get("mode") == mode])["total"])
    total = float(latest.get("seconds", 0))
    total_limit = total_base * factor + slack
    if total_base > 0 and total > total_limit:
        regressions.append(
            {
                "step": "TOTAL",
                "seconds": round(total, 2),
                "median": round(total_base, 2),
                "limit": round(total_limit, 2),
                "factor": factor,
            }
        )
    return {
        "ok": not regressions,
        "runs": len(runs),
        "source": source,
        "mode": latest.get("mode", ""),
        "seconds": round(total, 2),
        "regressions": regressions,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--strict", action="store_true", help="exit 1 on a regression (default: advisory)"
    )
    parser.add_argument("--window", type=int, default=DEFAULT_WINDOW)
    parser.add_argument(
        "--update-baseline", action="store_true", help="把当前窗口的中位数固化为评审基线"
    )
    parser.add_argument("--reviewed-by", default="", help="承接责任的人（必填，机器名会被拒）")
    parser.add_argument("--generated-by", default="", help="谁生成的读数，如 worker / ci")
    parser.add_argument("--reason", default="")
    args = parser.parse_args(argv)

    if args.update_baseline:
        path = save_baseline(args.reviewed_by, args.reason, args.window, args.generated_by)
        print(f"已固化性能基线：{os.path.relpath(path, _config.TOOLCHAIN_ROOT)}")
        return 0

    report = compare(args.window)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if (args.strict and not report["ok"]) else 0
    if report.get("reason"):
        print(f"ℹ️  {report['reason']}（{report['runs']} 次记录）")
        return 0
    if report["ok"]:
        print(f"✅ 交付速度稳定（{report['runs']} 次记录，最近 {report['seconds']}s）")
        return 0
    print(f"交付速度回退 {len(report['regressions'])} 处：")
    for item in report["regressions"]:
        print(
            f"  {item['step']:<12} {item['seconds']}s vs 中位 {item['median']}s "
            f"（阈值 {item['limit']}s）"
        )
    return 1 if args.strict else 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
