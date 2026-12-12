#!/usr/bin/env python3
"""代码密度：一章的分析是否落在真实符号上，以及有没有用代码块凑数。

`audit/evidence.py` 已经用一把尺子量出每章的「坐标／千行」与「符号／千行」，本步不重
量这两项，只判三件它按设计不管的事：

1. **棘轮**：每章的两个读数不得低于 `baselines/code-density.json` 里记录的深度。
   `evidence.py` 的阈值是全书一条线；这一层是每章自己的底线，只许升不许降——某章把
   真实类名删掉换成散文，`evidence` 仍可能在全书面内，而这一层会当场报出。
2. **代码块占比上限**：符号变多有两种写法，一种是把分析落到源码符号上，另一种是整段
   贴代码。占比取 `[toolchain] code_share_max_pct`，超过即判红：贴代码不该是提高密度
   的手段。
3. **读数为报告**：所有章节的两个读数都打印，未记录的基础线第一次 `--update-baseline`
   写入（与其它棘轮同一个信封）。

阈值只有一个来源：`[toolchain] code_share_max_pct`（缺省 0 = 只报数）。棘轮的深度来自
基线，不来自配置：每章自己的记录值就是它的下限。

Usage:
  python audit/code_density.py [--json]
  python audit/code_density.py --update-baseline

Exit codes: 0 通过；1 有章低于记录深度或超过代码占比上限；2 用法错误。
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit import evidence
from lib import _baseline, _config, _errors, _fsutil, _mdutil

# What this gate reads, for `audit/judgement_map.py`: 按章数符号、坐标与围栏占比，不看行怎么断.
READS = {
    "unit": 'chapter',
    "marks": '—',
    "baseline": 'code-density',
    "writer": '--update-baseline',
}

BASELINE = "code-density"
# 两个读数：符号密度只许升，代码块占比只许降。
RISING = ("symbols_per_1000_chars", "coords_per_1000_chars")
FALLING = ("code_share_pct",)


def code_share(path: str) -> float:
    """Percent of a manuscript file's lines that sit inside a fence."""
    lines = _fsutil.read_text(path).split("\n")
    mask = _mdutil.fence_mask(lines)
    inside = sum(1 for flag in mask if flag)
    return round(inside * 100 / max(len(lines), 1), 1)


def measured() -> dict[str, dict]:
    """Every chapter's two density readings plus its code share, one file at a time."""
    out: dict[str, dict] = {}
    for path in _config.chapter_files(include_cover=False):
        row = evidence.measured(path)
        row["code_share_pct"] = code_share(path)
        out[os.path.basename(path)] = row
    return out


def floors() -> dict[str, float]:
    """The two limits, from `[toolchain]`, defaulting to report-only."""
    table = _config.THRESHOLDS
    return {"share_max": float(table.get("code_share_max_pct", 0) or 0)}


def recorded() -> dict[str, dict]:
    payload = _baseline.load_raw(BASELINE)
    return {
        str(name): row
        for name, row in (payload.get("files") or {}).items()
        if isinstance(row, dict)
    }


def unrecorded(rows: dict[str, dict], base: dict[str, dict]) -> list[str]:
    """Chapters the baseline holds no row for: no floor, so no fall to judge.

    The other half of the ratchet's guard, in the shape `editorial.unratcheted()` has:
    `judged()` skips what the baseline never recorded, and the report used to say nothing
    about it, so a chapter that arrived after the last recording was measured and then
    let through exactly like a chapter that held its floor. Naming them is what keeps a
    split or a new file from passing as a passed chapter.
    """
    return _baseline.unrecorded(sorted(rows), base)


def judged(rows: dict[str, dict], base: dict[str, dict], limits: dict[str, float]) -> list[str]:
    """Chapters that fell below their recorded depth, or overspend on pasted code."""
    problems: list[str] = []
    for name, row in sorted(rows.items()):
        prior = base.get(name)
        if prior:
            for key in RISING:
                was = float(prior.get(key) or 0)
                if was and float(row.get(key) or 0) + 0.05 < was:
                    problems.append(f"{name}: {key} {row.get(key)} < 记录值 {was}")
            for key in FALLING:
                was = float(prior.get(key) or 0)
                if was and float(row.get(key) or 0) > was + 0.5:
                    problems.append(f"{name}: {key} {row.get(key)} > 记录值 {was}")
        cap = limits["share_max"]
        if cap and float(row.get("code_share_pct") or 0) > cap:
            problems.append(f"{name}: 代码块占比 {row['code_share_pct']}% > 上限 {cap:g}%")
    return problems


def save(rows: dict[str, dict]) -> str:
    """Record the current depth of every chapter that is not code-dominated."""
    payload = {
        "files": {
            name: {
                "symbols_per_1000_chars": row["symbols_per_1000_chars"],
                "coords_per_1000_chars": row["coords_per_1000_chars"],
                "code_share_pct": row["code_share_pct"],
            }
            for name, row in sorted(rows.items())
        }
    }
    return _baseline.save_at(
        _baseline.path_for(BASELINE),
        payload,
        note="每章的符号与坐标密度（每千行）、代码块占比。前两项只许升，占比只许降。",
        gate="code_density",
        kind="counts",
        keyed_by="manuscript-path",
    )


def note_drift(rows: dict[str, dict], base: dict[str, dict]) -> None:
    """Name chapters whose record and today's reading disagree; a prompt, not a verdict.

    The ratchet only sees a reading fall below its record, so a record far *above* today's
    reading — the stale case — prints nothing and looks like a held one.
    """
    current = {
        f"{name}.{key}": float(row.get(key) or 0) for name, row in rows.items() for key in RISING
    }
    recorded = {
        f"{name}.{key}": float(prior.get(key) or 0) for name, prior in base.items() for key in RISING
    }
    for line in _baseline.drift(current, recorded, pct=_baseline.drift_pct()):
        print(f"  复核：{line}（记录值与实测差得远；重记走 --update-baseline）")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args(argv)

    rows = measured()
    limits = floors()
    if args.update_baseline:
        path = save(rows)
        print(f"代码密度基线已记录 → {path}")
        return 0
    base = recorded()
    problems = judged(rows, base, limits)
    missing = unrecorded(rows, base)
    if args.json:
        print(
            json.dumps(
                {
                    "rows": rows,
                    "floor": limits,
                    "recorded": base,
                    "unrecorded": missing,
                    "problems": problems,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if problems else 0
    for name, row in sorted(rows.items()):
        mark = ""
        print(
            f"{name:38} 符号/千字符 {row['symbols_per_1000_chars']:6.2f}"
            f" · 坐标/千字符 {row['coords_per_1000_chars']:5.2f}"
            f" · 代码占比 {row['code_share_pct']:5.1f}%{mark}"
        )
    for name in missing:
        print(f"  未记录：{name}（基线里没有它，本次只报读数、不判回落；--update-baseline 记下当前读数）")
    note_drift(rows, base)
    print(
        f"代码密度：符号下限按每章记录值（只许升），代码占比上限 {limits['share_max']:g}%"
        if limits["share_max"]
        else "代码密度：代码占比上限未设，棘轮仍生效"
    )
    for problem in problems:
        print(f"  FAIL {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(_errors.run(main))
