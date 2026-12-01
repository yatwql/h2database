#!/usr/bin/env python3
"""Artifact stability: did any output move without the content explaining it?

Every artifact is measured the same way twice — a build and the baseline recorded from
the previous accepted build — and a metric that leaves its band is reported. The band is
deliberate: a page count is a *derived* quantity (typography, table shape, calibration),
so a change of a few percent is normal, while the same manuscript landing 60 pages away
is a decision nobody took.

  pages   PDF page count, ±`stability_page_ratio` (default 3%)
  bytes   file size, ±`stability_bytes_ratio` (default 8%)
  chars   text volume, ±`stability_chars_ratio` (default 3%)

Nothing here names a book: the keys are artifact kinds, and the metrics come from
`lib/metrics`, the same measurer the comparison report uses.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

_sys = sys
_sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, metrics  # noqa: E402

BASELINE = "stability.json"
TRACKED = ("pages", "bytes", "chars", "cjk")
DEFAULT_RATIOS = {"pages": 0.03, "bytes": 0.08, "chars": 0.03, "cjk": 0.03}


def _ratio(metric: str) -> float:
    key = f"stability_{metric}_ratio"
    try:
        return float(_config.THRESHOLDS.get(key, DEFAULT_RATIOS[metric]))
    except (TypeError, ValueError):
        return DEFAULT_RATIOS[metric]


def measure() -> dict[str, dict]:
    """Each artifact in dist, keyed by kind, with the metrics this gate tracks."""
    found: dict[str, dict] = {}
    for name, row in metrics.artifact_tree(_config.DIST_DIR).items():
        kind = str(row.get("kind") or os.path.splitext(name)[1].lstrip("."))
        if "print" in name.lower() and kind == "pdf":
            kind = "pdf-print"
        found[kind] = {metric: int(row.get(metric) or 0) for metric in TRACKED}
    return found


def baseline_path() -> str:
    return os.path.join(_config.current().baseline_dir(), BASELINE)


def read_baseline() -> dict[str, dict]:
    try:
        with open(baseline_path(), encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def compare(current: dict[str, dict], recorded: dict[str, dict]) -> list[str]:
    """Artifacts whose metrics left their band, one line each."""
    problems: list[str] = []
    for kind, values in sorted(current.items()):
        before = recorded.get(kind)
        if not before:
            problems.append(f"{kind}: 基线里没有这一项，先 --update-baseline 记录一次")
            continue
        moved = []
        for metric in TRACKED:
            old, new = int(before.get(metric) or 0), int(values.get(metric) or 0)
            if not old or old == new:
                continue
            change = abs(new - old) / old
            if change > _ratio(metric):
                moved.append(f"{metric} {old}→{new}（{change:+.1%}，容差 {_ratio(metric):.0%}）")
        if moved:
            problems.append(f"{kind}: " + "；".join(moved))
    return problems


def write_baseline(current: dict[str, dict]) -> str:
    path = baseline_path()
    _fsutil.ensure_dir(os.path.dirname(path))
    _fsutil.dump_json(path, current)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--update-baseline", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    current = measure()
    if args.update_baseline:
        path = write_baseline(current)
        print(f"stability baseline recorded → {path}")
        return 0
    problems = compare(current, read_baseline())
    if args.json:
        print(json.dumps({"artifacts": current, "problems": problems}, ensure_ascii=False, indent=1))
        return 1 if problems else 0
    if not problems:
        print("✅ 产物指标都在容差内（" + "、".join(sorted(current)) + "）")
        return 0
    print(f"产物漂移 {len(problems)} 处：")
    for line in problems:
        print(f"  - {line}")
    return 1


if __name__ == "__main__":
    _sys.exit(_errors.run(main, _sys.argv[1:]))
