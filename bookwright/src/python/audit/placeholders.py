#!/usr/bin/env python3
"""图体空壳：`text` 围栏画的是图，还是一个没填内容的模板框。

一张图画的是框、箭头和标签；空壳也是框、箭头和标签，区别只在标签里有没有这张图自己的
东西。图号、图注、图源都查过之后，这一类仍然没有判据：模板框每节都画一遍，图注和正文
读起来都对，读者点开却只看到「关注对象 / 本节结论」几个字。

判据有两条，任一条成立即算空壳：

1. **书声明的模板句**。`book.toml [figures].template_phrases` 列出的句子出现在围栏体里，
   这个围栏体就是模板画出来的，判定到此为止：不再做结构判断。书最清楚自己的模板长什么样，
   工具链里不写任何一句书的话。这一条排在结构判断之前，因为模板的框长什么样由模板决定——
   一个会在框里画 `┴├┤┼` 的模板仍是模板，先问结构就会把它放过去。
2. **结构判断**（不需要任何配置）。先把围栏体拆成「画的」与「说的」：带绘图字符的行是画，
   没有绘图字符的行（图题、`示意：`、`源：`、`省略：`、围栏 id）是在说这张图是什么。
   带 `<!-- 示意：… -->` 的围栏体不走这一条：它自己说这是一张示意画，而示意画本来就没有
   源里的名字可写。取了这条捷径的代价是它也能把空壳说成示意画——`manuscript/figure_provenance.py`
   逐条数并审这句声明，所以那句话不是免费的。
   然后看画的那部分，全部成立才算空壳：

   - 画的是框：至少一行有竖墙 `│`；只有一条横线或一句话的围栏不成形；
   - 没有 `┴├┤┼` 交汇符：有交汇符的是表或树，格子按行列对齐，不是一条链；
   - 并排放两块以上内容的行都带箭头：并排的框被箭头串起来是图，被摆成两列是表；
   - 每一格都是标签：不超过 `LABEL_CHARS` 字，不是一句话；
   - 格子不超过 `LABEL_CELLS` 块：空壳是固定的几条，真图的标签随图而变；
   - 画里既没有标识符（`YES`/`NO` 这一类陈述词不算），也没有 `路径:行号` 坐标：一个源里
     的名字都没有，这张图就不是在说这棵树。整格只有数字的框算例外，但只在被箭头串起来时
     算——`│ 1 │ → │ 2 │ → │ 3 │` 是靠编号点出步骤的流水线，单独一个数字格仍是碎片。

存量按文件记在 `books/<书标识>/baselines/placeholders.json`，与其它棘轮同一个信封、同一套
约定：**只许降**，任一文件比记录值多即判红；记录里有、这次变少的文件提示收紧。记过账之后
基线里没有的行按 0 判——新出现空壳的文件不能靠「基线里没这一行」通过。

Usage:
  python audit/placeholders.py [--json]
  python audit/placeholders.py --update-baseline

Exit codes: 0 没有超出记录值的文件；1 有文件超出记录值（`--update-baseline` 时是存量上涨）；
2 用法错误。
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dataclasses import dataclass

from lib import _baseline, _config, _errors, _fsutil, _mdutil, write_checks

_fsutil.pin_stdout_utf8()

BASELINE = "placeholders"

# 空壳的结构指纹（什么算一张真图、什么算模板的框）在 `lib.write_checks`：写图之前要先问它，
# 写完之后再判红。这两个名字留给这个门禁的读者与它的用例，定义只有一份。
identifiers = write_checks.identifiers
real_drawing = write_checks.real_drawing


@dataclass
class Placeholder:
    """One fence whose drawing carries no content of its own."""

    file: str
    line: int  # 1-based line of the opening fence
    ident: str  # the fence id it carries, '' when the row is missing
    why: str  # "template" (a declared phrase) or "no-content" (the structural test)

    def to_record(self) -> dict:
        return {
            "file": manuscript_rel(self.file),
            "line": self.line,
            "ident": self.ident,
            "why": self.why,
        }


def manuscript_rel(path: str) -> str:
    """Key fragment for a manuscript file: relative to the manuscript, forward slashes."""
    return os.path.relpath(path, _config.MANUSCRIPT_DIR).replace(os.sep, "/")


def scan() -> list[Placeholder]:
    """Every placeholder fence in the book's chapters, in reading order."""
    phrases = write_checks.template_phrases()
    out: list[Placeholder] = []
    for path in _config.current().chapter_files(include_cover=False):
        if not os.path.isfile(path):
            continue
        lines = _fsutil.read_text(path).split("\n")
        for start, mark, body in write_checks.drawing_fences(lines):
            why = write_checks.shell_reason(body, phrases)
            if not why:
                continue
            found = _mdutil.fence_mark_of(lines[mark]) if mark < len(lines) else None
            out.append(
                Placeholder(file=path, line=start + 1, ident=found[1] if found else "", why=why)
            )
    return out


def counted(found: list[Placeholder]) -> dict[str, int]:
    """Placeholder count per manuscript file; every chapter is listed, clean ones as 0."""
    rows = {
        manuscript_rel(path): 0 for path in _config.current().chapter_files(include_cover=False)
    }
    for item in found:
        name = manuscript_rel(item.file)
        rows[name] = rows.get(name, 0) + 1
    return dict(sorted(rows.items()))


def recorded() -> dict[str, int] | None:
    """The stock this book accepted last time, or None when nothing was recorded yet."""
    payload = _baseline.load_raw(BASELINE)
    if not payload:
        return None
    return {str(name): int(count or 0) for name, count in (payload.get("files") or {}).items()}


def judged(rows: dict[str, int], base: dict[str, int]) -> tuple[list[str], list[str]]:
    """(files over their recorded stock, recorded files that have since shrunk)."""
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
    """Record the current stock as the reviewed floor; a floor only ever goes down."""
    return _baseline.save_at(
        _baseline.path_for(BASELINE),
        {"files": {name: count for name, count in rows.items() if count}},
        note="模板空壳图按文件的存量：只许降，任一文件上涨即判红。",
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
    total = len(found)
    base = recorded()

    if args.update_baseline:
        over = judged(rows, base)[0] if base else []
        if over:
            print("存量上涨，拒绝重记（棘轮只许降）：")
            for line in over:
                print(f"  - {line}")
            return 1
        path = save(rows)
        print(f"空壳图基线已记录：{total} 处 → {os.path.relpath(path, _config.TOOLCHAIN_ROOT)}")
        return 0

    if base is None:
        print(f"空壳图读数：{total} 处（尚无基线，本次只报读数；--update-baseline 记账）")
        for name, count in rows.items():
            if count:
                print(f"  {name:38} {count:>3}")
        return 0

    over, shrunk = judged(rows, base)
    if args.json:
        payload = {
            "count": total,
            "files": rows,
            "recorded": base,
            "findings": [item.to_record() for item in found],
            "over": over,
            "shrunk": shrunk,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1 if over else 0

    print("=" * 72)
    print(f"空壳图审计  总读数：{total}  记录存量：{sum(base.values())}")
    print("=" * 72)
    for name, count in rows.items():
        if not count:
            continue
        print(f"\n## {name}  ({count} 处，记录 {base.get(name, 0)})")
        for item in found:
            if manuscript_rel(item.file) == name:
                print(f"  L{item.line:>5} {item.ident:<16} [{item.why}]")
    print()
    if shrunk:
        print(f"  有 {len(shrunk)} 个文件的存量已下降（可 --update-baseline 收紧）：")
        for line in shrunk:
            print(f"    {line}")
    if over:
        print("超出记录存量的文件：")
        for line in over:
            print(f"  - {line}")
        return 1
    print("  没有文件超出记录存量")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
