#!/usr/bin/env python3
"""Inventory the accepted-state baselines: what each one records, and whether it is stale.

`data/baselines/` holds eleven files written by different gates over two years of
iterations, in three shapes (`accepted` lists, per-file counts, and two one-off
structures). Reading the directory told you nothing about which gate owns a file or
whether it still means anything, so this command answers that in one table:

    文件 / 形态 / 条数 / 更新 / 记录什么

It is read-only: nothing here writes a baseline, because a baseline changes only through
its own gate's `--update-baseline` after review.

Usage:
  python baselines.py            table for humans
  python baselines.py --json     the same rows, machine-readable
  python baselines.py --check    non-zero when a baseline is empty, unreadable or unowned

Exit codes: 0 ok, 1 --check found something worth fixing, 2 bad usage.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _fsutil

# filename -> (shape, gate that owns it, what it records). The shape decides how the
# entries are counted; the owner is the script whose `--update-baseline` rewrites it.
KNOWN = {
    "box-alignment.json": (
        "audit/readability.py",
        "框墙列对齐的每文件读数：墙体不在自己框列上的行数（棘轮，只许降）",
    ),
    "diagrams.json": ("audit/diagrams.py", "ASCII 图存量违规（超宽行等），键含内容哈希"),
    "captions.json": ("audit/captions.py", "图注质量存量：缺动词、过长、含糊尾词"),
    "claims.json": (
        "audit/claims.py",
        "强断言存量：没有坐标、Class.method 或反引号类名作依据的句子",
    ),
    "comprehension.json": (
        "audit/comprehension.py",
        "读者侧每章读数：首句结论率、摘录解释率、图示引用率（棘轮，只许升）",
    ),
    "content-depth.json": (
        "audit/content_depth.py",
        "内容深度存量：术语未入表、摘录漂移、前置知识无指路",
    ),
    "content-volume.json": ("audit/content_volume.py", "篇幅与交付体积下限，以及经批准的下调记录"),
    "coverage.json": ("make.py cover", "每文件覆盖率下限（百分比）"),
    "editorial.json": (
        "audit/editorial.py",
        "编辑要素计数：学习目标、要点回顾、常见误区、代码清单、术语对照、提示区块、表格密度",
    ),
    "figure-ranges.json": (
        "audit/figure_facts.py",
        "跨类型却带单文件出处的图为存量，每文件计数（棘轮，只许降）",
    ),
    "figure-assets.json": (
        "manuscript/diagram_assets.py",
        "图片资产的字节不再是它那块围栏的渲染的存量，每文件计数（棘轮，只许降）",
    ),
    "figure-citations.json": (
        "audit/content_contract.py",
        "正文没有提到图的存量，每文件计数（棘轮，只许降）",
    ),
    "figure-refs.json": (
        "audit/content_contract.py",
        "正文图引用不写「如图 X-M 所示」的存量，每文件计数（棘轮，只许降）",
    ),
    "figure-wide.json": (
        "audit/figure_members.py",
        "宽判据：图里树中没有的驼峰词，及其中被盒子切断的名字，每文件计数（棘轮，只许降）",
    ),
    "pdf-fonts.json": ("render/verify_pdf.py", "上一次审阅的字体集，换字体时提醒重测 gs 安全性"),
    "code-density.json": (
        "audit/code_density.py",
        "每章符号与坐标密度的记录值（只许升）与代码块占比（只许降）",
    ),
    "pdf-part-scale.json": (
        "audit/pdf_part_scale.py",
        "PDF 分片缩放的已接受深度：每个手稿文件被印到多小，棘轮只许收紧",
    ),
    "perf.json": ("audit/perf_baseline.py", "门禁耗时读数，用于发现变慢"),
    "placeholders.json": (
        "audit/placeholders.py",
        "模板空壳图：画了框却只写了模板标签的围栏，每文件计数（棘轮，只许降）",
    ),
    "cjk-spacing.json": ("render/verify_pdf.py", "每版接受的 PDF 汉字间插空格比，棘轮只许收紧"),
    "prose_chapters.json": ("audit/prose_quality.py", "每章长句比的记录值，用来发现一章突然变难读"),
    "stability.json": ("audit/stability.py", "五份产物的形状（页数/字节/字数/汉字数），漂移即报"),
    "readability.json": ("audit/readability.py", "框线闭合告警的每文件计数"),
    "source-symbols.json": ("audit/source_refs.py", "承认的符号漂移（Class.method 断言）"),
    "order.json": (
        "src/test/test_isolation.py",
        "测试顺序依赖棘轮：记录会复现的用例，空表即当前没有",
    ),
    "style-rules.json": ("audit/style_rules.py", "文风规则存量违规（术语、间距、标点）"),
    "test-redundancy.json": (
        "audit/test_redundancy.py",
        "测试卫生存量：只接受成功与失败的退出码断言、符号集被同类套件完全包含的用例文件",
    ),
    "unfenced-samples.json": (
        "audit/unfenced_samples.py",
        "围栏之外的样例块：列 0 上连着两行以上的键值/表格样例，每手稿文件计数（棘轮，只许降）",
    ),
}


def baseline_dir() -> str:
    """Where this book keeps its accepted state, resolved when it is used."""
    return _config.baseline_dir()


def _stamp(value) -> str:
    """A short date for the table, whether the file records one or a review record.

    The reviewed baselines keep `{by, at, commit, reason}` — the reason matters and the
    table shows only the date, because a release review reads the file, not this list.
    """
    if isinstance(value, dict):
        return str(value.get("at") or "?")[:10]
    return str(value or "?")


def _sections(payload: dict) -> list[dict | list | None]:
    """The containers a per-entry baseline may keep its rows in.

    The shapes are flat on the surface and named by what the owning gate measures: a
    volume ledger by manuscript file, a timing series by step, a reader-side ratchet by
    chapter, a spacing record by edition. Reading only `files` reported three of them as
    empty ledgers, so every reader counts from this one list.
    """
    return [
        payload.get("files"),
        (payload.get("manuscript") or {}).get("files"),
        payload.get("steps"),
        payload.get("chapters"),
        payload.get("editions"),
        payload.get("artifacts"),
    ]


def _count(payload: dict, shape: str) -> int | None:
    """Entry count for one shape: accepted keys, per-file counts, or measured records."""
    if shape == "accepted":
        return len(payload.get("accepted") or [])
    if shape in ("counts", "records"):
        for section in _sections(payload):
            if section:
                return len(section)
        return 0
    return None


def _row(name: str, folder: str) -> dict:
    """One file's row, whether it loads or not: a broken baseline is reported, not fatal."""
    owner, purpose = KNOWN.get(name, ("?", "未登记的基线文件"))
    legacy = name.endswith("-findings.json") or name.endswith("-baseline.json")
    row = {
        "file": name,
        "owner": owner,
        "purpose": purpose,
        "legacy": legacy,
        "shape": "unknown",
        "count": None,
        "updated": "?",
        "problem": "",
    }
    try:
        payload = _fsutil.load_json(os.path.join(folder, name))
    except (_errors.ToolError, OSError, ValueError) as exc:
        row["problem"] = f"无法读取：{exc}"
        return row
    shape = _baseline.kind_of(payload) if name in KNOWN else "unknown"
    row.update(
        {
            "shape": shape,
            "count": _count(payload, shape),
            "updated": _stamp(payload.get("updated") or payload.get("review")),
        }
    )
    return row


# A ratchet that starts clean is meant to stay clean: the file exists so the gate can
# prove it was measured, not because it has something in it. "Empty; delete it" is the
# right advice for an acceptance list nobody has filled in, and the wrong advice here.
# A book whose manuscript draws no figure measures nothing at all, and `{"files": {}}` is
# that book's correct reading, not a ledger somebody forgot to fill.
EMPTY_IS_CLEAN = {
    "coverage.json",
    "order.json",
    "source-symbols.json",
    "test-redundancy.json",
    "figure-wide.json",
}


def rows() -> list[dict]:
    """One row per baseline file: shape, count, last update and owner."""
    folder = baseline_dir()
    try:
        names = sorted(name for name in os.listdir(folder) if name.endswith(".json"))
    except FileNotFoundError:
        return []
    return [_row(name, folder) for name in names]


def problems(rows_: list[dict]) -> list[str]:
    """Baselines that are unreadable, unowned, or accepted nothing at all."""
    found: list[str] = []
    for row in rows_:
        if row.get("legacy"):
            found.append(f"{row['file']}: old filename; no gate reads it any more")
        elif row["problem"]:
            found.append(f"{row['file']}: {row['problem']}")
        elif row["shape"] == "unknown":
            found.append(f"{row['file']}: no gate claims it (see KNOWN in this module)")
        elif row["count"] == 0 and row["file"] not in EMPTY_IS_CLEAN:
            found.append(f"{row['file']}: empty; delete it and let the gate start clean")
    return found


def render(rows_: list[dict]) -> str:
    header = ("文件", "形态", "条数", "更新", "门禁", "记录什么")
    cells = [
        [
            row["file"],
            row["shape"],
            "-" if row["count"] is None else str(row["count"]),
            row["updated"],
            row["owner"],
            row["purpose"][:34],
        ]
        for row in rows_
    ]
    widths = [max(len(str(line[i])) for line in [header, *cells]) for i in range(len(header))]
    lines = ["  " + "  ".join(text.ljust(widths[i]) for i, text in enumerate(header))]
    for line in cells:
        lines.append("  " + "  ".join(str(text).ljust(widths[i]) for i, text in enumerate(line)))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true", help="machine-readable rows")
    parser.add_argument(
        "--check", action="store_true", help="fail on an empty, unreadable or unowned baseline"
    )
    args = parser.parse_args(argv)
    rows_ = rows()
    if args.json:
        print(json.dumps({"baselines": rows_}, ensure_ascii=False, indent=2))
        return 0
    if not rows_:
        print(f"no baselines in {baseline_dir()}")
        return 0
    print(render(rows_))
    if not args.check:
        return 0
    found = problems(rows_)
    for problem in found:
        print(f"  PROBLEM {problem}")
    return 1 if found else 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
