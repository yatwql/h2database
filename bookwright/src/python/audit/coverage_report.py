#!/usr/bin/env python3
"""Render the measured coverage into `docs/managements/test-coverage.md`.

The numbers are the ones `make.py cover` just measured — this reads the data file the
run left behind (`coverage json`), never the test suite: a report that re-ran the suite
would cost another two minutes and could disagree with the gate it is describing.

Dimensions, because one number hides everything:

  TOTAL      statements, branches, the gate's threshold and its verdict
  LAYER      the same percentages aggregated by `src/python/<layer>/`
  FILE       every file below 100%, worst first, with what is not covered
  BASELINE   each file against the recorded floor it must not fall below
  SUITES     what the test tree looks like from the other side: suites per layer and tier

Usage:
  python coverage_report.py              # write the document
  python coverage_report.py --dry-run    # print it, write nothing
"""

from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil

TOOLCHAIN = _config.TOOLCHAIN_ROOT
DOC_REL = ("docs", "managements", "test-coverage.md")
SRC_PREFIX = "src/python/"
LAYERS = ("lib", "core", "ingest", "manuscript", "audit", "render", "app")
NUM_LIMIT = 8


def _coverage_json() -> dict:
    """The measured data as JSON, or an empty report when nothing was measured."""
    with tempfile.TemporaryDirectory() as folder:
        out = os.path.join(folder, "coverage.json")
        done = subprocess.run(
            [sys.executable, "-m", "coverage", "json", "-o", out, "-q"],
            cwd=TOOLCHAIN,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if done.returncode != 0 or not os.path.isfile(out):
            return {}
        try:
            return json.loads(_fsutil.read_text(out))
        except (OSError, ValueError):
            return {}


def _layer_of(path: str) -> str:
    """`src/python/audit/x.py` -> `audit`; anything else is `other`."""
    if not path.startswith(SRC_PREFIX):
        return "other"
    head = path[len(SRC_PREFIX) :].split("/", 1)[0]
    return head if head in LAYERS else "other"


def _pct(summary: dict) -> float:
    return float(summary.get("percent_covered") or 0.0)


def _baseline() -> dict[str, float]:
    """The per-file floors this book recorded; empty when none are recorded."""
    try:
        payload = json.loads(_fsutil.read_text(_config.baseline_path("coverage")))
    except (OSError, ValueError):
        return {}
    files = payload.get("files") or {}
    return {name: float(value) for name, value in files.items() if isinstance(value, (int, float))}


def _suite_counts() -> dict[str, collections.Counter]:
    """Suites per layer and per tier, read from the `TAGS` line of each suite."""
    counts: dict[str, collections.Counter] = {
        "layer": collections.Counter(),
        "tier": collections.Counter(),
    }
    for path in glob.glob(os.path.join(TOOLCHAIN, "src", "test", "test_*.py")):
        text = _fsutil.read_text(path)
        for key in ("layer", "tier"):
            found = re.search(rf"['\"]{key}:([a-z]+)['\"]", text)
            if found:
                counts[key][found.group(1)] += 1
    return counts


def _totals_block(totals: dict) -> list[str]:
    """One table: the measured numbers, the threshold and the verdict."""
    statements = int(totals.get("num_statements") or 0)
    covered = int(totals.get("covered_lines") or 0)
    branches = int(totals.get("num_branches") or 0)
    covered_branches = int(totals.get("covered_branches") or 0)
    try:
        threshold = float(_config.THRESHOLDS.get("coverage_fail_under", 88))
    except (TypeError, ValueError):
        threshold = 88.0
    share = 100.0 * covered_branches / branches if branches else 0.0
    return [
        f"| 语句覆盖 | {covered} / {statements}（{_pct(totals):.1f}%） |",
        f"| 分支覆盖 | {covered_branches} / {branches}（{share:.1f}%） |",
        f"| 未覆盖 | {int(totals.get('missing_lines') or 0)} 行、"
        f"{int(totals.get('missing_branches') or 0)} 个分支 |",
        f"| 门禁阈值 | `{threshold:g}%`（分支口径）→ "
        f"{'PASS' if _pct(totals) >= threshold else 'FAIL'} |",
    ]


def _layer_rows(data: dict) -> list[tuple[str, int, float, int, int]]:
    """(layer, statements, share, missing, files) per layer, weakest first."""
    buckets: dict[str, dict] = collections.defaultdict(
        lambda: {"stmts": 0, "cover": 0, "miss": 0, "files": 0}
    )
    for path, row in data.get("files", {}).items():
        summary = row.get("summary") or {}
        if not int(summary.get("num_statements") or 0):
            continue
        bucket = buckets[_layer_of(path)]
        bucket["stmts"] += int(summary.get("num_statements") or 0)
        bucket["cover"] += int(summary.get("covered_lines") or 0)
        bucket["miss"] += int(summary.get("missing_lines") or 0)
        bucket["files"] += 1
    rows = [
        (
            name,
            b["stmts"],
            100.0 * b["cover"] / b["stmts"] if b["stmts"] else 0.0,
            b["miss"],
            b["files"],
        )
        for name, b in buckets.items()
    ]
    return sorted(rows, key=lambda row: row[2])


def _partial_files(data: dict) -> list[tuple[str, dict]]:
    """Files below 100%, worst first."""
    partial = [
        (path, row)
        for path, row in data.get("files", {}).items()
        if int((row.get("summary") or {}).get("num_statements") or 0)
        and _pct(row["summary"]) < 100.0
    ]
    return sorted(partial, key=lambda pair: _pct(pair[1]["summary"]))


def _render_header() -> list[str]:
    """Title block and the overview table header, before any reading."""
    return [
        "# 测试覆盖率",
        "",
        f"> 软件：{_config.app_title()}",
        f"> 版本：v{_config.versions()['tool']}",
        "> 定位：**覆盖率的读数与分解**——由 `make.py cover` 生成，只陈述当前这一次量测；",
        "> 判据与级别见 `testplan.md`，实现结构见 `technical.md`。",
        "",
        "数字来自那一次 `coverage run` 留下的数据文件，不是另一轮量测：报告与门禁读的是同一份证据。",
        "",
        "## 1. 总览",
        "",
        "| 指标 | 值 |",
        "| --- | --- |",
    ]


def _render_layers(data: dict) -> list[str]:
    """Section 2: the same percentages aggregated per layer."""
    lines = [
        "## 2. 按层",
        "",
        "| 层 | 语句 | 覆盖 | 未覆盖 | 文件数 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, stmts, share, miss, files in _layer_rows(data):
        lines.append(f"| `{name}` | {stmts} | {share:.1f}% | {miss} | {files} |")
    return lines


def _render_files(data: dict) -> list[str]:
    """Section 3: every file below 100%, worst first, with its missing lines."""
    partial = _partial_files(data)
    lines = [
        "",
        "## 3. 逐文件（未满 100%，最差在前）",
        "",
        "| 文件 | 覆盖 | 语句 | 未覆盖行 |",
        "| --- | --- | --- | --- |",
    ]
    for path, row in partial[:40]:
        summary = row["summary"]
        missing = [int(number) for number in row.get("missing_lines") or []]
        shown = ", ".join(str(number) for number in missing[:NUM_LIMIT])
        more = f" …（共 {len(missing)} 行）" if len(missing) > NUM_LIMIT else ""
        lines.append(
            f"| `{path}` | {_pct(summary):.1f}% | {summary['num_statements']} | {shown}{more} |"
        )
    lines += [
        "",
        f"共 {len(partial)} 个文件未满 100%，上表按覆盖升序列出前 40 个。",
        "",
        "## 4. 与记录值（逐文件下限）",
        "",
    ]
    return lines


def _render_suites(suites: dict[str, collections.Counter]) -> list[str]:
    """Section 5: what the test tree looks like from the other side."""
    by_layer = "、".join(f"{name} {count}" for name, count in sorted(suites["layer"].items()))
    by_tier = "、".join(f"{name} {count}" for name, count in sorted(suites["tier"].items()))
    return [
        "",
        "## 5. 测试侧（套件分布）",
        "",
        "| 维度 | 分布 |",
        "| --- | --- |",
        f"| 按层 | {by_layer} |",
        f"| 按档 | {by_tier} |",
        "",
        "覆盖率只说「跑到的代码有多少被执行」，不说「该判的有没有判」：后者在 `testplan.md` 的门禁表里。",
    ]


def render(data: dict, floors: dict[str, float], suites: dict[str, collections.Counter]) -> str:
    """The whole document, as one string."""
    totals = data.get("totals") or {}
    lines = _render_header()
    if not totals:
        return (
            "\n".join(lines + ["| 量测 | **没有可读的覆盖率数据**（先跑 `make.py cover`） |", ""])
            + "\n"
        )
    lines += _totals_block(totals)
    full = sum(1 for row in data.get("files", {}).values() if _pct(row["summary"]) >= 100.0)
    lines += [f"| 满分文件 | {full} 个 |", ""]
    lines += _render_layers(data)
    lines += _render_files(data)
    lines += _baseline_block(data, floors)
    lines += _render_suites(suites)
    return "\n".join(lines) + "\n"


def _baseline_block(data: dict, floors: dict[str, float]) -> list[str]:
    """Each file against the floor it must not fall below."""
    if not floors:
        return ["这本书还没有记录逐文件下限。"]
    below = sorted(
        (
            (path, _pct(data["files"][path]["summary"]), floor)
            for path, floor in floors.items()
            if path in data.get("files", {})
        ),
        key=lambda row: row[1] - row[2],
    )
    below = [row for row in below if row[1] < row[2]]
    if not below:
        return [f"{len(floors)} 个文件全部不低于记录值。"]
    lines = ["| 文件 | 本次 | 记录值 | 差 |", "| --- | --- | --- | --- |"]
    for path, value, floor in below:
        lines.append(f"| `{path}` | {value:.1f}% | {floor:.1f}% | {value - floor:+.1f}pt |")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--dry-run", action="store_true", help="print the document, write nothing")
    parser.add_argument("--json", action="store_true", help="the same readings, machine-readable")
    args = parser.parse_args(argv)

    data = _coverage_json()
    if args.json:
        floors = _baseline()
        totals = data.get("totals") or {}
        below = {
            path: {"covered": _pct(data["files"][path]["summary"]), "floor": floor}
            for path, floor in floors.items()
            if path in data.get("files", {}) and _pct(data["files"][path]["summary"]) < floor
        }
        print(
            json.dumps(
                {
                    "totals": totals,
                    "files": len(data.get("files") or {}),
                    "below_baseline": below,
                    "suites": {key: dict(value) for key, value in _suite_counts().items()},
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if data else 1
    text = render(data, _baseline(), _suite_counts())
    if args.dry_run:
        sys.stdout.write(text)
        return 0 if data else 1
    path = os.path.join(_config.DOCS_DIR, *DOC_REL[1:])
    _fsutil.ensure_dir(os.path.dirname(path))
    _fsutil.write_text(path, text)
    totals = data.get("totals") or {}
    print(
        f"覆盖率报告 → {os.path.relpath(path, _config.TOOLCHAIN_ROOT)}（{_pct(totals):.1f}%）"
        if totals
        else "没有可读的覆盖率数据；报告只写了提示"
    )
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
