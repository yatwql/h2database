#!/usr/bin/env python3
"""Inventory the accepted-state baselines: what each one records, and whether it is stale.

A book's `baselines/` holds the files its gates write, in three shapes (`accepted` lists,
per-file counts, and measured records). Reading the directory told you nothing about
which gate owns a file or whether it still means anything, so this command answers that
in one table:

    文件 / 形态 / 条数 / 更新 / 门禁 / 记录什么

`--check` asks the questions the table cannot: does the recorded `(gate, reading)` pair
name one file or two, does the reader a row names still exist and still read the file,
and are the directory and the registry the same set. It also prints the quantities two
files record with opposite directions: visible, never failed, because each of those
ratchets answers a question the other cannot.

It is read-only: nothing here writes a baseline, because a baseline changes only through
its own gate's `--update-baseline` after review.

Usage:
  python baselines.py            table for humans
  python baselines.py --json     the same rows, machine-readable
  python baselines.py --check    non-zero when a baseline is empty, unreadable,
                                 unowned, duplicated, or its reader is gone

Exit codes: 0 ok, 1 --check found something worth fixing, 2 bad usage.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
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
    "block-length.json": (
        "audit/readability.py",
        "超过阅读预算（80 行）的图／代码块，每手稿文件一个计数（棘轮，只许降）",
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
    "figure-orphans.json": (
        "audit/asset_orphans.py",
        "孤儿图片资产：没有图片行认领、也没记进基线说明为何留的资产，每资产计数（棘轮，只许降）",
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
    "narrative.json": (
        "audit/book_quality.py",
        "每章叙事基线：章标题长度与图注数量的已接受记录",
    ),
    "shape.json": (
        "audit/book_quality.py",
        "每章结构形态读数记录：二级节、三级节、代码围栏与表行（对照生成形态区间）",
    ),
    "chapter-lines.json": (
        "audit/book_quality.py",
        "正文每文件非空行数的记录值（只许长 max_chapter_growth_pct），附录不在内",
    ),
    "function-length.json": (
        "audit/file_length.py",
        "每文件超过提醒线的函数个数（棘轮，只许降）",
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
    "source_coverage.json": ("audit/source_coverage.py", "存量书已登记的覆盖缺口上限（包/单元/API 计数）"),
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


def _is_legacy(name: str) -> bool:
    """A filename from before the envelope: the file was renamed, so a row may outlive it."""
    return name.endswith("-findings.json") or name.endswith("-baseline.json")


def _row(name: str, folder: str) -> dict:
    """One file's row, whether it loads or not: a broken baseline is reported, not fatal."""
    owner, purpose = KNOWN.get(name, ("?", "未登记的基线文件"))
    row = {
        "file": name,
        "owner": owner,
        "purpose": purpose,
        "legacy": _is_legacy(name),
        "gate": "",
        "reading": "",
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
    gate, reading = _baseline.split_gate(payload)
    row.update(
        {
            "gate": gate,
            "reading": reading,
            "shape": shape,
            "count": _count(payload, shape),
            "updated": _stamp(payload.get("updated") or payload.get("review")),
            "seeded": bool(payload.get("seeded")),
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
    "narrative.json",
    "source-symbols.json",
    "test-redundancy.json",
    "figure-wide.json",
    # a placeholder stock that a reviewed pass emptied to zero: the empty map is the
    # ratchet saying "none left", and any new one rises against it
    "placeholders.json",
}

# A ratchet whose clean reading is a file nobody writes: `asset_orphans.py` records a line
# only once an orphan is accepted, so before the first acceptance the file is absent and
# after a reviewed cleanup it holds an empty map. Both readings mean the same thing — no
# orphan is accepted here — so the inventory accepts either; what proves the measurement
# is the gate, not the file.
EMPTY_OR_ABSENT = {"figure-orphans.json", "pdf-part-scale.json", "source_coverage.json"}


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
        elif row["count"] == 0 and not (
            row["file"] in EMPTY_IS_CLEAN or row["file"] in EMPTY_OR_ABSENT or row.get("seeded")
        ):
            found.append(f"{row['file']}: empty; delete it and let the gate start clean")
    return found


def _identity(gate: str, reading: str) -> str:
    """How a recorded identity reads in a message: dotted when it names a reading."""
    return f"{gate}.{reading}" if reading else gate


def reading_problems(rows_: list[dict]) -> list[str]:
    """Two files claiming the same (gate, reading): the field stops telling them apart.

    One gate may keep two readings, and then it says which in the `gate` field
    (`readability.warnings`, `readability.edge_alignment`). Two files recording the
    same pair are indistinguishable: a reviewer reading a diff cannot say which
    measurement moved.
    """
    seen: dict[tuple[str, str], str] = {}
    found: list[str] = []
    for row in rows_:
        if row.get("problem"):
            continue
        identity = (row.get("gate") or "", row.get("reading") or "")
        if not identity[0]:
            # no gate recorded: nothing to collide with. Whether a file should name
            # one is a different question from whether a reading is claimed twice.
            continue
        name = row["file"]
        if identity in seen:
            found.append(
                f"{name}: 与 {seen[identity]} 共用读数 {_identity(*identity)}；"
                "同一门禁的两个读数要写成 gate.reading 才分得开"
            )
            continue
        seen[identity] = name
    return found


# A row's owner is a path from the toolchain's Python tree (`audit/captions.py`) or from
# the toolchain root (`src/test/...`); `make.py cover` names a subcommand of the entry
# point. Anchored on this file rather than on the book: the readers are the toolchain's
# own scripts, and a book root carries no `src/` of its own.
PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
READER_ROOTS = (PY_ROOT, os.path.dirname(os.path.dirname(PY_ROOT)))


def configured_files() -> dict[str, str]:
    """`base.json [baselines]`: the legacy fallback half of the filename map.

    Read per call: the table belongs to the active book, and a row that survives a
    book switch would point the check at another book's files.
    """
    return {
        str(key): str(value) for key, value in (_config.BASE_POLICY.get("baselines") or {}).items()
    }


def reader_path(owner: str) -> str | None:
    """Absolute path of the module a KNOWN row names, or None when it is gone."""
    rel = owner.split()[0]
    for root in READER_ROOTS:
        candidate = os.path.join(root, rel)
        if os.path.isfile(candidate):
            return candidate
    return None


def reader_names(filename: str) -> set[str]:
    """How a reader's source spells the baseline it opens.

    The filename, its stem in either word style, and every `[baselines]` key that maps
    to it: a gate whose filename and gate key differ (`source_symbol` →
    `source-symbols.json`) resolves the file through that table, so the key is the
    name its own source uses.
    """
    stem = filename[: -len(".json")] if filename.endswith(".json") else filename
    names = {filename, stem, stem.replace("-", "_"), stem.replace("_", "-")}
    names |= {
        key for key, value in configured_files().items() if os.path.basename(value) == filename
    }
    return names


def reader_problems() -> list[str]:
    """A row whose reader is gone, or which the reader's own code never names.

    The row's sentence about what a file records is not evidence that anything reads
    it: what is checked is the code path the row names — the module exists and its
    source talks about this baseline.
    """
    found: list[str] = []
    for name, (owner, _purpose) in sorted(KNOWN.items()):
        path = reader_path(owner)
        if path is None:
            found.append(f"{name}: KNOWN 点名的读者 {owner} 不存在")
            continue
        try:
            source = _fsutil.read_text(path)
        except OSError as exc:
            found.append(f"{name}: 读不出 {owner} 的源码（{exc}）")
            continue
        names = reader_names(name)
        if not any(token in source for token in names):
            found.append(
                f"{name}: {owner} 并不读它（源码里没有 {' / '.join(sorted(names))} 任一写法）"
            )
    return found


def catalog_problems(folder: str) -> list[str]:
    """The directory and KNOWN must name the same set: one side alone is a blind spot."""
    found: list[str] = []
    try:
        present = {name for name in os.listdir(folder) if name.endswith(".json")}
    except FileNotFoundError:
        present = set()
    for name in sorted(present - set(KNOWN)):
        found.append(f"{name}: 在 baselines/ 里但 KNOWN 没登记，没人知道它属于哪道门禁")
    for name in sorted(set(KNOWN) - present):
        if _is_legacy(name) or name in EMPTY_OR_ABSENT:
            continue
        found.append(f"{name}: KNOWN 登记了，但 baselines/ 里没有这个文件")
    return found


def fallback_problems(folder: str) -> list[str]:
    """`base.json [baselines]` entries whose file is gone: a fallback naming nothing.

    The table is a legacy filename fallback: a gate whose baseline filename differs
    from its own name resolves through it, and a gate missing from it falls back to
    `<gate>.json`. A row pointing at a file nobody keeps is dead — that gate would
    record into a file the inventory has never seen.
    """
    found: list[str] = []
    for key, filename in sorted(configured_files().items()):
        if key.startswith("_"):
            continue
        leaf = os.path.basename(filename)
        if not os.path.isfile(os.path.join(folder, leaf)):
            found.append(
                f"base.json [baselines].{key} = {filename}: 回退表指向的文件不在 baselines/ 里"
            )
    return found


# One quantity, two files, two directions. Reported, never failed: each ratchet answers
# a different question, and either merge loses the other question's answer.
OVERLAPS = (
    {
        "quantity": "交付 PDF 的页数与字节（EPUB 字节同样）",
        "sides": (
            (
                "content-volume.json",
                "delivered.pdf_pages / delivered.pdf_bytes",
                "下限：低于基线 × pdf_page_ratio（0.90）、epub_size_ratio（0.85）才失败，只判变小",
            ),
            (
                "stability.json",
                "artifacts.pdf.pages / artifacts.pdf.bytes",
                "容差带：偏离基线页面 ±3%、字节 ±8% 即失败，涨跌都判",
            ),
        ),
        "why": (
            "下限问的是「书有没有比读者被承诺的短」，所以只该单向；容差带问的是"
            "「这次构建的产物形状有没有动」，所以只该对称。合并必然丢掉一面："
            "留下限就看不见涨页，留容差带就把一次评审过的增补判成失败。"
        ),
    },
)


def overlap_lines() -> list[str]:
    """The quantities two files record with different directions: visible, not failed."""
    lines: list[str] = []
    for item in OVERLAPS:
        lines.append(f"  OVERLAP {item['quantity']}")
        for name, path, direction in item["sides"]:
            lines.append(f"    {name}: {path} — {direction}")
        lines.append(f"    不合并：{item['why']}")
    return lines


def measure_note(rows_: list[dict]) -> str:
    """What the `--measure` column adds: only the records older than what they describe."""
    moved = [row for row in rows_ if row.get("stale")]
    if not moved:
        return "  记录都不早于它描述的东西：没有要重记的。"
    lines = [f"  {len(moved)} 份记录早于它描述的东西（记录值没坏，但可能是旧读数）："]
    for row in moved:
        joined = " 与 ".join(row["stale"])
        lines.append(f"    {row['file']:26s} 记录 {row['updated']}，{joined} 在那之后改过")
    return "\n".join(lines)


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


GIT_TIMEOUT_S = 15


def last_change(path: str) -> str:
    """The newest commit date that touched `path`; "" when git cannot say.

    Whole days, because that is the resolution a baseline's `updated` has: a record
    written the same day as the last change is not old.
    """
    try:
        run = subprocess.run(
            ["git", "log", "-1", "--format=%ad", "--date=short", "--", path],
            cwd=_config.TOOLCHAIN_ROOT,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return run.stdout.strip() if run.returncode == 0 else ""


def staleness(rows_: list[dict]) -> dict[str, list[str]]:
    """Each baseline with the newest change it predates: content, its own gate, or both.

    Reading the record answers what a gate accepts; it does not answer whether that
    answer was written before the thing it describes moved. A bulk rewrite of the
    manuscript or an edit to a gate's own reading leaves the record older than both.
    """
    content = last_change(_config.MANUSCRIPT_DIR)
    marks: dict[str, list[str]] = {}
    for row in rows_:
        owner = row.get("owner") or ""
        gate = last_change(os.path.join("src", "python", owner)) if owner not in ("", "?") else ""
        since = [
            name for name, date in (("内容", content), ("门禁", gate)) if date > row["updated"]
        ]
        marks[row["file"]] = since
    return marks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true", help="machine-readable rows")
    parser.add_argument(
        "--measure",
        action="store_true",
        help="also say which records predate the manuscript or their own gate "
        "(read-only: nothing is written)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail on an empty, unreadable, unowned or duplicated baseline "
        "and on a registry that no longer matches the directory",
    )
    args = parser.parse_args(argv)
    rows_ = rows()
    if args.measure:
        marks = staleness(rows_)
        for row in rows_:
            row["stale"] = marks.get(row["file"], [])
    if args.json:
        print(json.dumps({"baselines": rows_}, ensure_ascii=False, indent=2))
        return 0
    if not rows_:
        print(f"no baselines in {baseline_dir()}")
        return 0
    print(render(rows_))
    if args.measure:
        print(measure_note(rows_))
    if not args.check:
        return 0
    folder = baseline_dir()
    for line in overlap_lines():
        print(line)
    found = (
        problems(rows_)
        + reading_problems(rows_)
        + reader_problems()
        + catalog_problems(folder)
        + fallback_problems(folder)
    )
    for problem in found:
        print(f"  PROBLEM {problem}")
    return 1 if found else 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
