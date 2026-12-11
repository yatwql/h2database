#!/usr/bin/env python3
"""
Figure cluster detector.

Identifies "figure clusters" — groups of three or more figures whose captions
appear within a 50-line window — so authors can decide whether to add a
bridge sentence introducing the cluster as a coordinated set of views.

Usage:
  python figure_clusters.py                # default 3+ figures / 50 lines
  python figure_clusters.py --min 4        # require 4+ figures
  python figure_clusters.py --window 80    # widen the line window
  python figure_clusters.py --json         # machine-readable
  python figure_clusters.py --has-bridge   # report which clusters
                                                  # already have a bridge sentence

The "bridge sentence" detection is heuristic: a cluster has a bridge if the
non-blank line preceding its first figure caption contains one of the bridge
hint phrases (`以下三张图`, `下面三张`, `以下 N 张`, `三张图共同`, etc.).
"""

from __future__ import annotations

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import argparse
import json
import os
import sys
from glob import glob

from lib import _config, _errors, _fsutil, write_checks

_fsutil.pin_stdout_utf8()

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# What a bridge sentence is, and which figures stand in one cluster, live in `lib`
# (`write_checks`): the same two questions are asked by the sentence's *writer*
# (`manuscript/figures.py --derive`) and a layer may not import its sibling. The names stay
# on this module — the gate's readers and its tests ask for them here — and so do the
# readings: `find_clusters` calls the same functions it used to own.
BRIDGE_HINTS = write_checks.BRIDGE_HINTS
has_bridge = write_checks.has_bridge


def find_clusters(path: str, min_figs: int, window: int) -> list[dict]:
    """Detect clusters in one file.

    A cluster is an unbroken sequence of >= `min_figs` figure captions where
    each consecutive pair sits within `window` lines of each other.
    """
    lines = _fsutil.read_lines(path)
    clusters = write_checks.figure_groups(lines, min_figs, window)

    out = []
    for c in clusters:
        first_line0 = c[0][0] - 1
        bridged, hint = has_bridge(lines, first_line0)
        out.append(
            {
                "first_line": c[0][0],
                "last_line": c[-1][0],
                "span": c[-1][0] - c[0][0],
                "count": len(c),
                "fig_ids": [fid for _, fid in c],
                "bridged": bridged,
                "bridge_hint": hint,
            }
        )
    return out


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    min_figures, window_lines = write_checks.cluster_limits()
    parser.add_argument(
        "--min",
        type=int,
        default=min_figures,
        help="minimum figure count to qualify as cluster (default from [clusters])",
    )
    parser.add_argument(
        "--window",
        type=int,
        default=window_lines,
        help="max line distance between consecutive figures (default from [clusters])",
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--has-bridge", action="store_true", help="only print clusters that already have a bridge"
    )
    parser.add_argument(
        "--needs-bridge", action="store_true", help="only print clusters lacking a bridge"
    )
    parser.add_argument(
        "--gate",
        action="store_true",
        help="judge: exit 1 while any cluster still lacks a bridge sentence",
    )
    return parser


def _scan(min_figs: int, window: int) -> dict[str, list[dict]]:
    """Clusters per file, for the chapters and appendices this book declares."""
    paths = sorted(glob(os.path.join(_config.MANUSCRIPT_DIR, "ch*.md")))
    paths.extend(sorted(glob(os.path.join(_config.MANUSCRIPT_DIR, "appendix-*.md"))))
    by_file: dict[str, list[dict]] = {}
    for path in paths:
        found = find_clusters(path, min_figs, window)
        if found:
            by_file[path] = found
    return by_file


def _totals(by_file: dict[str, list[dict]]) -> tuple[int, int]:
    total = sum(len(clusters) for clusters in by_file.values())
    bridged = sum(1 for clusters in by_file.values() for cluster in clusters if cluster["bridged"])
    return total, bridged


def _json_report(args, by_file: dict[str, list[dict]], total: int, bridged: int) -> int:
    payload = {
        "min_figs": args.min,
        "window_lines": args.window,
        "total_clusters": total,
        "bridged": bridged,
        "unbridged": total - bridged,
        "files": {
            os.path.relpath(path, _config.TOOLCHAIN_ROOT).replace(os.sep, "/"): clusters
            for path, clusters in by_file.items()
        },
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def _print_clusters(args, by_file: dict[str, list[dict]], total: int, bridged: int) -> None:
    print("=" * 72)
    print(
        f"图簇检测  min={args.min}  window={args.window}  "
        f"总数={total}  已桥接={bridged}  待桥接={total - bridged}"
    )
    print("=" * 72)
    for path, clusters in sorted(by_file.items()):
        rel = os.path.relpath(path, _config.TOOLCHAIN_ROOT).replace(os.sep, "/")
        items = clusters
        if args.has_bridge:
            items = [c for c in clusters if c["bridged"]]
        if args.needs_bridge:
            items = [c for c in clusters if not c["bridged"]]
        if not items:
            continue
        print(f"\n## {rel}  ({len(items)} 处)")
        for cluster in items:
            tag = "✓ 已桥接" if cluster["bridged"] else "○ 待桥接"
            hint = f"  hint=「{cluster['bridge_hint']}」" if cluster["bridged"] else ""
            print(
                f"  L{cluster['first_line']:>5}-L{cluster['last_line']:<5} "
                f"{cluster['count']} 张  span={cluster['span']:>3}行  {tag}{hint}"
            )
            print(f"           figs: {', '.join(cluster['fig_ids'])}")


def main(argv: list[str]) -> int:
    args = _parser().parse_args(argv)
    by_file = _scan(args.min, args.window)
    total, bridged = _totals(by_file)
    if args.json:
        return _json_report(args, by_file, total, bridged)
    _print_clusters(args, by_file, total, bridged)
    if args.gate and total != bridged:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
