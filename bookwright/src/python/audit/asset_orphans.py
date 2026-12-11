#!/usr/bin/env python3
"""孤儿图片资产：资产目录里没有一个图片行认领的文件。

一个图片资产要有主，只有两条路：正文的图片行认领它（`![alt](assets/diagrams/fig-9-12.svg)`），
或者本步的基线里记下一条已接受的例外（写明为何留）。两条都没有的文件就是孤儿，而孤儿对每个门禁
都不可见：`figurequality.pairs()` 从图片行取资产、`manuscript/diagram_assets.py` 的 `drift()` 在
资产为空时跳过，于是一份谁也不看的渲染可以一直躺在那里——图 10-35 改成 ascii 表图、图片行删掉之后
`fig-10-35.svg` 成了孤儿，内容是五行无标签的 `┼───┼`，直到有人 `--apply` 把图片行插回去，读者才
看到这五行刻度线。

孤儿分三种，逐条报出，因为「怎么修」不同：

  PAIRED_FENCE  字节仍是某块围栏的渲染——图片行丢过一次，图还在正文里，插回图片行即可
  LOST          带生成标记的字节在全书找不到对应的围栏——这张图已没有源，只能重画或删除
  HAND_DRAWN    没有生成标记，字节不是从围栏来的——手工图无从比对，只能回头找它的图注

比较用的是 `_mdfigures.renders_fence`：图片字节与围栏体的一致只有这一处判据。「配对存在时字节是否
与围栏一致」归 `manuscript/diagram_assets.py`（棘轮 `baselines/figure-assets.json`），本步不重判
——一个问题上只有一个家，两份读数目会互相掩盖。

存量按 `baselines/figure-orphans.json` 的每资产计数棘轮：只许降，出现记过账之外的孤儿即判红；
记过账的资产不再是孤儿时提示收紧记录、不判红（先修图、后记账是正常的编辑顺序）。基线文件只在
真有孤儿被接受时才写下第一行——空账本没有含义，本书今天正是这个样子（358 个资产、0 个孤儿）。

Usage:
  python audit/asset_orphans.py [--json]
  python audit/asset_orphans.py --update-baseline

Exit codes: 0 通过；1 出现基线之外的孤儿；2 用法错误。
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _fsutil, _mdfigures, _mdutil

BASELINE = "figure-orphans"
# 资产后缀：`links.py` 的缺图判据也只认它，图片型图源是 SVG（见资产目录的 README）。
ASSET_SUFFIX = ".svg"
# `book.toml [paths] diagrams` 的缺省值，与 `lib/_paths.py` 的同一份声明同义：手稿树内的相对目录。
DEFAULT_ASSET_DIR = "assets/diagrams"


def asset_dir() -> str:
    """资产目录：`[paths] diagrams`，按手稿树解析（图片行里的引用也是这个基准）。"""
    rel = str((_config.current().cfg.get("paths") or {}).get("diagrams") or DEFAULT_ASSET_DIR)
    return os.path.join(_config.MANUSCRIPT_DIR, rel)


def assets() -> list[str]:
    """资产目录里的每个图片文件，按文件名排序。"""
    return sorted(glob.glob(os.path.join(asset_dir(), f"*{ASSET_SUFFIX}")))


def claimed() -> dict[str, str]:
    """图片行认领的资产：资产名 → 认领它的手稿文件（同一个文件可以被多行引用）。"""
    out: dict[str, str] = {}
    for path in _config.all_manuscript_files():
        for line in _fsutil.read_lines(path):
            if not _mdutil.IMAGE_FIGURE_RE.match(line):
                continue
            found = _mdutil.LINK_RE.search(line)
            if found is None:
                continue
            name = os.path.basename(found.group(2).strip())
            out.setdefault(name, os.path.basename(path))
    return out


def fence_bodies() -> list[str]:
    """全书每块绘图围栏的体，用来回答「这份资产还认得出是哪张图吗」。"""
    bodies: list[str] = []
    for path in _config.all_manuscript_files():
        lines = _fsutil.read_text(path).split("\n")
        index = 0
        while index < len(lines):
            if not _mdfigures.drawing_fence(lines[index]):
                index += 1
                continue
            end = _mdfigures.figure_fence_end(lines, index)
            if end is None:
                index += 1
                continue
            bodies.append("".join(row + "\n" for row in lines[index + 1 : end - 1]))
            index = end
    return bodies


def classify(payload: str, bodies: list[str]) -> str:
    """一个孤儿的种类：见模块说明里的三条。"""
    if _mdfigures.GENERATED_MARK not in payload:
        return "HAND_DRAWN"
    if any(_mdfigures.renders_fence(payload, body) for body in bodies):
        return "PAIRED_FENCE"
    return "LOST"


def orphans() -> list[dict]:
    """每个没人认领的资产，带上它还能不能对上某块围栏。"""
    names = claimed()
    unclaimed = [path for path in assets() if os.path.basename(path) not in names]
    if not unclaimed:
        return []  # 没有孤儿时不去渲染全书围栏：渲染一遍要上千次生成
    bodies = fence_bodies()
    return [
        {
            "asset": os.path.basename(path),
            "kind": classify(_fsutil.read_text(path), bodies),
        }
        for path in unclaimed
    ]


def counted(found: list[dict]) -> dict[str, int]:
    """按资产名计数：存量的每一行就是一分散被接受的孤儿。"""
    rows: dict[str, int] = {}
    for item in found:
        rows[item["asset"]] = rows.get(item["asset"], 0) + 1
    return dict(sorted(rows.items()))


def recorded() -> dict[str, int]:
    """上次记下的存量；没记过时是空表，也就是「一个孤儿都没接受过」。"""
    payload = _baseline.load_raw(BASELINE)
    return {str(name): int(count or 0) for name, count in (payload.get("files") or {}).items()}


def judged(rows: dict[str, int], base: dict[str, int]) -> tuple[list[str], list[str]]:
    """(记过账之外的孤儿, 记过账但已经不是孤儿的资产)。"""
    new = [
        f"{name}: {count} > 记录值 {base.get(name, 0)}"
        for name, count in sorted(rows.items())
        if count > base.get(name, 0)
    ]
    stale = [
        f"{name}: {rows.get(name, 0)} < 记录值 {count}"
        for name, count in sorted(base.items())
        if count > rows.get(name, 0)
    ]
    return new, stale


def save(rows: dict[str, int]) -> str:
    """把当前存量记成已接受的底线；棘轮只许降。"""
    return _baseline.save_at(
        _baseline.path_for(BASELINE),
        {"files": {name: count for name, count in rows.items() if count}},
        note="孤儿图片资产按文件的存量：只许降，出现记录之外的孤儿即判红。",
        gate=BASELINE,
        kind="counts",
        keyed_by="asset-path",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--json", action="store_true", help="机器可读的读数")
    parser.add_argument(
        "--update-baseline", action="store_true", help="把当前存量记为已接受的底线（只许降）"
    )
    args = parser.parse_args(argv)

    found = orphans()
    rows = counted(found)
    base = recorded()
    new, stale = judged(rows, base)

    if args.update_baseline:
        if base and new:
            print("存量上涨，拒绝重记（棘轮只许降）：")
            for line in new:
                print(f"  - {line}")
            return 1
        path = save(rows)
        print(
            f"孤儿资产基线已记录：{len(found)} 处 → {os.path.relpath(path, _config.TOOLCHAIN_ROOT)}"
        )
        return 0

    if args.json:
        print(
            json.dumps(
                {
                    "assets": len(assets()),
                    "orphans": found,
                    "files": rows,
                    "recorded": base,
                    "new": new,
                    "stale": stale,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if new else 0

    print(
        f"  资产 {len(assets())} 个，其中没人认领的 {len(found)} 个"
        f"（记录存量 {sum(base.values())} 个）"
    )
    for item in found:
        print(f"    {item['asset']:<24} [{item['kind']}]")
    if stale:
        print(f"  有 {len(stale)} 条记录已不再成立（可 --update-baseline 收紧）：")
        for line in stale:
            print(f"    {line}")
    if new:
        print("记过账之外的孤儿：")
        for line in new:
            print(f"  - {line}")
        print("  每个孤儿的修法见模块说明：插回图片行、重画，或记进基线说明为何留")
        return 1
    print("  没有记录之外的孤儿")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
