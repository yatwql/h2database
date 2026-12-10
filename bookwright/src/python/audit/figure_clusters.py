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

from lib import _config, _errors, _fsutil, _mdutil

_fsutil.pin_stdout_utf8()

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Heuristic patterns that indicate the author has already written a cluster
# bridge sentence. Conservative — false negatives are OK (script just suggests
# a bridge that's already there); false positives would let real clusters
# slip through.
BRIDGE_HINTS = (
    "以下三张图",
    "以下三张",
    "以下 三",
    "下面三张图",
    "下面三张",
    "以下四张图",
    "下面四张图",
    "三张图共同",
    "四张图共同",
    "三张图分别",
    "四张图分别",
    "这组图",
    "这组示意图",
    "这三张",
    "下列三",
    "下列四",
    "下列 N",
    "共同呈现",
    "共同刻画",
    "共同展示",
    "从三个视角",
    "从四个视角",
    "三个视角",
    "将这",
    "本组图",
)


def _has_bridge(lines: list[str], cluster_start: int) -> tuple[bool, str]:
    """Inspect the prose preceding the cluster's first figure for a bridge.

    Walks up to 8 non-blank lines backward; if any contains one of the
    BRIDGE_HINTS substrings, the cluster is considered already-bridged.
    """
    looked = 0
    i = cluster_start - 1
    while i >= 0 and looked < 8:
        raw = lines[i]
        stripped = raw.strip()
        # Skip blanks and code-fence boundaries
        if not stripped or stripped.startswith(("```", "**图")):
            i -= 1
            continue
        for hint in BRIDGE_HINTS:
            if hint in stripped:
                return True, hint
        # Only the most recent prose paragraph is treated as candidate bridge;
        # a heading (### / ## / #) ends the lookback.
        if stripped.startswith("#"):
            return False, ""
        looked += 1
        i -= 1
    return False, ""


def find_clusters(path: str, min_figs: int, window: int) -> list[dict]:
    """Detect clusters in one file.

    A cluster is an unbroken sequence of >= `min_figs` figure captions where
    each consecutive pair sits within `window` lines of each other.
    """
    lines = _fsutil.read_lines(path)
    in_fence = _mdutil.fence_mask(lines)

    fig_lines: list[tuple[int, str]] = []  # (1-indexed line, fig id)
    caption_re = _mdutil.figure_shapes()["caption"]
    for idx, raw in enumerate(lines):
        if in_fence[idx]:
            continue
        m = caption_re.match(raw.rstrip("\n"))
        if m:
            fig_lines.append((idx + 1, m.group(1)))

    if not fig_lines:
        return []

    clusters: list[list[tuple[int, str]]] = []
    cur: list[tuple[int, str]] = [fig_lines[0]]
    for ln, fid in fig_lines[1:]:
        if ln - cur[-1][0] <= window:
            cur.append((ln, fid))
        else:
            if len(cur) >= min_figs:
                clusters.append(cur)
            cur = [(ln, fid)]
    if len(cur) >= min_figs:
        clusters.append(cur)

    out = []
    for c in clusters:
        first_line0 = c[0][0] - 1
        bridged, hint = _has_bridge(lines, first_line0)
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
    clusters = _config.STYLE_POLICY.get("clusters") or {}
    parser.add_argument(
        "--min",
        type=int,
        default=int(clusters.get("min_figures", 3)),
        help="minimum figure count to qualify as cluster (default from [clusters])",
    )
    parser.add_argument(
        "--window",
        type=int,
        default=int(clusters.get("window_lines", 40)),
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
