#!/usr/bin/env python3
"""围栏之外的样例块：本该在 `text` 围栏里的键值/表格样例被排成了正文。

`audit/diagrams.py` 只看围栏内的图、`audit/structure.py` 只数围栏成对、`audit/content_contract.py`
只看图注归属，于是没有任何判据读得到「这段本该在围栏里」：列 0 上连着两行以上、带 `key:value`
或框线字符的样例，Markdown 会把它们并成一段连续正文，读者读到的只是一串键值。§9.3.2 的
`H:2,blockSize:4096,…` 与 `pinCount,mapId,…` 两段就是这样印出来的。

判据的形状（一条，两个方向都不放宽）：

  一行算样例行，当它同时满足——在列 0、不在任何围栏内、不是空行，并且
    ① 以 `键:值`／`键=值` 开头（键里不能有空白、冒号、等号），或
    ② 带框线字符（U+2500–U+257F），或
    ③ 带 ≥3 个空格的列间空白（排过列的表格行），
  且不以中文句读收尾（`。！？；，、：`——那是正文断行，不是样例行）。
  连续 ≥2 行样例行构成一块，逐块报出。

豁免的都是 Markdown 自己的结构，形状全部取自 `lib/_mdutil`（列表项、表格行、标题、图片行、围栏
标记、图注、HTML 注释、`**加粗标签**`）：这些行本来就该在列 0，也不该被围栏包住。缩进的行不算——
样例块的缩进续行跟着它上面的列 0 行一起报，不另立一块。

阈值为 2 是量出来的，不是猜的：对本书实测，2 行定下 2 处（ch6-3 的策略选择表、ch9-10 的加密参数
表，两处都该进围栏），降到 1 行会多出 3 处正文断行（`oldValue=null)` 那类折行）。

存量按 `baselines/unfenced-samples.json` 的每手稿文件计数棘轮：只许降，任一文件上涨即判红；
下降提示收紧记录、不判红（先把样例放回围栏、再记账是正常的编辑顺序）。

Usage:
  python audit/unfenced_samples.py [--json]
  python audit/unfenced_samples.py --update-baseline

Exit codes: 0 通过；1 有文件超出记录存量；2 用法错误。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _fsutil, _mdutil

BASELINE = "unfenced-samples"
# 一块样例至少两行：一行的 `键:值` 更像正文里被折断的代码片段，两行才是排出来的块。
MIN_BLOCK_LINES = 2
# `键:值` 与 `键=值`：键是一个不含空白与分隔符的词，值紧随其后。
KEY_VALUE_RE = re.compile(r"^\S{1,20}\s*[:=]\s*\S")
# 框线字符：`┼───┼` 那一类画出来的表格边线（箭头不算——正文里到处都是 `A → B`）。
BOX_DRAWING_RE = re.compile(r"[\u2500-\u257f]")
# 排过列的空白：样例表格用 ≥3 个空格对齐两列。
COLUMN_GAP_RE = re.compile(r"\S {3,}\S")
# 正文断行的收尾：以中文句读结尾的行是句子的一半，不是样例行。
PROSE_ENDINGS = tuple("。！？；，、：")


def sample_line(line: str) -> bool:
    """这一行是不是样例行的形状（列 0 由调用方判）。"""
    if not line.strip() or line.rstrip().endswith(PROSE_ENDINGS):
        return False
    return bool(
        KEY_VALUE_RE.match(line) or BOX_DRAWING_RE.search(line) or COLUMN_GAP_RE.search(line)
    )


def exempt(line: str) -> bool:
    """Markdown 自己的结构：本来就该在列 0，不该被围栏包住。"""
    return (
        not line.strip()
        or line[:1].isspace()
        or bool(_mdutil.LIST_OR_QUOTE_RE.match(line))
        or bool(_mdutil.TABLE_ROW_RE.match(line))
        or bool(_mdutil.HEADING_PREFIX_RE.match(line))
        or bool(_mdutil.IMAGE_FIGURE_RE.match(line))
        or _mdutil.carries_fence_mark(line)
        or bool(_mdutil.figure_shapes()["caption"].match(line.strip()))
        or line.lstrip().startswith("```")
        or line.lstrip().startswith("<!--")
        or line.startswith("**")
    )


def blocks(lines: list[str]) -> list[tuple[int, int]]:
    """一个文件里的样例块：每块是 (起始行号, 行数)，行号从 1 起。"""
    mask = _mdutil.fence_mask(lines)
    found: list[tuple[int, int]] = []
    index = 0
    while index < len(lines):
        if mask[index] or exempt(lines[index]) or not sample_line(lines[index]):
            index += 1
            continue
        start = index
        while (
            index < len(lines)
            and not mask[index]
            and not exempt(lines[index])
            and sample_line(lines[index])
        ):
            index += 1
        if index - start >= MIN_BLOCK_LINES:
            found.append((start + 1, index - start))
    return found


def scan() -> list[dict]:
    """全书逐文件的读数：一处一块，报出手稿文件、行号与块长。"""
    out: list[dict] = []
    for path in _config.all_manuscript_files():
        lines = _fsutil.read_text(path).split("\n")
        for line, length in blocks(lines):
            out.append({"file": path, "line": line, "length": length})
    return out


def manuscript_rel(path: str) -> str:
    """基线的键：相对手稿树、正斜杠。"""
    return os.path.relpath(path, _config.MANUSCRIPT_DIR).replace(os.sep, "/")


def counted(found: list[dict]) -> dict[str, int]:
    """每手稿文件的块数；读到的每个文件都列一行，干净的写 0。"""
    rows = {
        manuscript_rel(path): 0 for path in _config.current().chapter_files(include_cover=False)
    }
    for item in found:
        name = manuscript_rel(item["file"])
        rows[name] = rows.get(name, 0) + 1
    return dict(sorted(rows.items()))


def recorded() -> dict[str, int] | None:
    """上次记下的存量；没记过时返回 None（那时只报读数，不判红）。"""
    payload = _baseline.load_raw(BASELINE)
    if not payload:
        return None
    return {str(name): int(count or 0) for name, count in (payload.get("files") or {}).items()}


def judged(rows: dict[str, int], base: dict[str, int]) -> tuple[list[str], list[str]]:
    """(超出记录存量的文件, 记录值已超过实测的文件)。"""
    over = [
        f"{name}: {count} > 记录值 {base.get(name, 0)}"
        for name, count in sorted(rows.items())
        if count > base.get(name, 0)
    ]
    shrunk = [
        f"{name}: {rows.get(name, 0)} < 记录值 {count}"
        for name, count in sorted(base.items())
        if count > rows.get(name, 0)
    ]
    return over, shrunk


def save(rows: dict[str, int]) -> str:
    """把当前存量记成已接受的底线；棘轮只许降。"""
    return _baseline.save_at(
        _baseline.path_for(BASELINE),
        {"files": {name: count for name, count in rows.items() if count}},
        note="围栏之外的样例块按手稿文件的存量：只许降，任一文件上涨即判红。",
        gate=BASELINE,
        kind="counts",
        keyed_by="manuscript-path",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--json", action="store_true", help="机器可读的读数")
    parser.add_argument(
        "--update-baseline", action="store_true", help="把当前存量记为已接受的底线（只许降）"
    )
    args = parser.parse_args(argv)

    found = scan()
    rows = counted(found)
    base = recorded()

    if args.update_baseline:
        over = judged(rows, base)[0] if base is not None else []
        if over:
            print("存量上涨，拒绝重记（棘轮只许降）：")
            for line in over:
                print(f"  - {line}")
            return 1
        path = save(rows)
        print(
            f"围栏外样例块基线已记录：{len(found)} 处 → {os.path.relpath(path, _config.TOOLCHAIN_ROOT)}"
        )
        return 0

    if base is None:
        print(
            f"围栏外样例块读数：{len(found)} 处（尚无基线，本次只报读数；--update-baseline 记账）"
        )
        for item in found:
            print(f"  {manuscript_rel(item['file'])}:{item['line']}  连续 {item['length']} 行")
        return 0

    over, shrunk = judged(rows, base)
    if args.json:
        print(
            json.dumps(
                {
                    "count": len(found),
                    "files": rows,
                    "recorded": base,
                    "findings": [
                        {
                            "file": manuscript_rel(item["file"]),
                            "line": item["line"],
                            "length": item["length"],
                        }
                        for item in found
                    ],
                    "over": over,
                    "shrunk": shrunk,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if over else 0

    print(f"围栏外样例块：{len(found)} 处，记录存量 {sum(base.values())} 处")
    for item in found:
        print(f"  {manuscript_rel(item['file'])}:{item['line']}  连续 {item['length']} 行")
    if shrunk:
        print(f"  有 {len(shrunk)} 个文件的存量已下降（可 --update-baseline 收紧）：")
        for line in shrunk:
            print(f"    {line}")
    if over:
        print("超出记录存量的文件：")
        for line in over:
            print(f"  - {line}")
        print("  修法：把这段样例放回 ```text 围栏，并按 fence_ids 的规则给围栏一个稳定 id")
        return 1
    print("  没有文件超出记录存量")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
