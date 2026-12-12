#!/usr/bin/env python3
"""Readability checks for the manuscript.

Usage:
  python readability.py                   # Default: fence/width/box-drawing checks
  python readability.py --figures         # Also run caption quality
  python readability.py --update-baseline # Record the current box-drawing counts

Exit codes:
  0  no failures, and no file exceeds its accepted box-drawing or alignment count
  1  a failure, or a file whose box-drawing or alignment count grew past the baseline

The box-drawing rule reads the drawing as boxes (`lib/boxgraph`), not as corner glyphs:
a `┌` pairs with the `┐` that closes it on the same row, and the box it opens needs a
`└…┘` in its own columns. Counting corners over a whole fence asked a question no
correct multi-box diagram can answer, so it reported a whole book. What is left is
recorded per file in a baseline — it may only shrink, and a file that gains a warning
fails the run.

A box that closes can still be drawn wrong *inside*: one row's wall stands on the column
beside the box's own edge, which no corner count and no width budget sees. `boxgraph`
answers that per row too, and it is recorded the same way — per file, in a baseline of
its own (`ALIGN_BASELINE`), one row per manuscript file with the zero spelled out. A
file that gains a row fails; a file that sheds one asks for the record to follow it
down. Putting a row back is `manuscript/align_boxes.py --write`'s job, so the two share
`boxgraph`'s definition of which row belongs to which box and cannot drift.
"""

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lib import _baseline, _config, _errors, _mdutil, boxgraph

# What this gate reads, for `audit/judgement_map.py`: 按物理行量行宽与框线对齐.
READS = {
    "unit": 'line',
    "marks": '—',
    "baseline": 'readability_box / box-alignment',
    "writer": '--update-baseline',
}

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[3]
DOCS_DIR = Path(_config.TOOLCHAIN_ROOT)
DIST_DIR = Path(_config.DIST_DIR)

DOCS = [Path(p) for p in _config.chapter_files(include_cover=False)]
DIAGRAM_MARKERS = set("┌┐└┘├┤│┬┴┼")
BOX_CLOSURE = "box-drawing closure"
BOX_BASELINE = "readability_box"  # base.json [baselines].readability_box
EDGE_ALIGN = "box edge alignment"
# Every file is recorded, zeros included: a chapter nobody measured must not pass by
# being absent from the record, which is how the first misaligned row in a new chapter
# would read as "nothing accepted, nothing risen".
ALIGN_BASELINE = "box-alignment"
# Blocks longer than the reading budget, per file: a count that may fall, never rise.
BLOCK_BASELINE = "block-length"
BLOCK_LIMIT = 80

failures = []
warnings = []
readings = []
block_counts: dict[str, int] = {}


def _box_warning(path, fence_start, detail):
    warnings.append(f"{path}:{fence_start} {BOX_CLOSURE}: {detail}")


def check_box_closure(block_lines, fence_start, path):
    """Report the boxes a reader would see as broken, not the corner arithmetic.

    Counting `┌` against `┐` over a whole fence asks a question a flow diagram cannot
    answer: three boxes on one row and two on the next is a correct drawing with unequal
    totals. `boxgraph` reads the boxes instead, and only one of its three answers is a
    defect — a bottom edge that starts in the top's column but ends elsewhere, which is
    what makes a border look ragged. A box with no bottom at all is an elbow or a tree
    branch in this book's drawings, so it is reported as a note and does not fail.
    """
    body = [line for line in block_lines]
    if not any(char in line for line in body for char in DIAGRAM_MARKERS):
        return
    for box in boxgraph.boxes(body):
        if box.kind == "skewed":
            _box_warning(
                path,
                fence_start,
                f"行 {box.top + 1}：底边与顶边不同列（顶 {box.left + 1}–{box.right + 1}，"
                f"底 {box.bottom_left + 1}–{box.bottom_right + 1}）",
            )


def check_edge_alignment(block_lines, fence_start, path):
    """Read the rows whose wall does not stand on their own box's column.

    A name that grew by one character pushes a row's wall onto the column beside the
    box's edge, and the row keeps the width its neighbour carries — so the corners still
    pair and the fence still fits. `boxgraph.wall_rows` decides which box owns each row
    before judging it, which is what keeps a sibling box, a nested cell, a connector and
    a tree branch out of the count. The number recorded per file is this reading; the
    command that puts a row back (`manuscript/align_boxes.py`) asks `boxgraph` the same
    question, so a fence this reports is a fence that command can see.
    """
    body = list(block_lines)
    if not any(char in line for line in body for char in DIAGRAM_MARKERS):
        return
    for box, row in boxgraph.wall_rows(body):
        left, right = boxgraph.edge_columns(body, box)
        columns = boxgraph.wall_columns(body[row])
        found_left = boxgraph.nearest_wall(columns, left)
        found_right = boxgraph.nearest_wall(columns, right)
        side, found = ("左墙", found_left) if found_left != left else ("右墙", found_right)
        readings.append(
            f"{path}:{fence_start} {EDGE_ALIGN}: 行 {row + 1}：{side}在第 {found} 列，"
            f"框的边在第 {left}–{right} 列（顶边行 {box.top + 1}）"
        )


def check_caption_quality(path, lines):
    """Check figure caption quality — length and verb presence."""
    for idx, line in enumerate(lines, 1):
        m = _mdutil.figure_shapes()["caption"].match(line.strip())
        if m:
            fig_id = m.group(1)
            caption = m.group(2).strip()

            # Check minimum length
            if len(caption) < 8:
                warnings.append(
                    f"{path}:{idx} caption too short ({len(caption)} chars): 图 {fig_id}: {caption}"
                )

            # Check for verb-like content (Chinese action/process indicators)
            # Common verb/action indicators in technical captions
            verb_indicators = [
                "流程",
                "过程",
                "对比",
                "关系",
                "结构",
                "示意",
                "步骤",
                "策略",
                "决策",
                "机制",
                "变换",
                "转换",
                "映射",
                "传播",
                "分配",
                "释放",
                "获取",
                "创建",
                "合并",
                "分裂",
                "插入",
                "删除",
                "更新",
                "查找",
                "搜索",
                "排序",
                "比较",
                "计算",
                "构建",
                "解析",
                "生命周期",
                "状态",
                "时序",
                "调用",
                "依赖",
                "路径",
                "布局",
                "架构",
                "层次",
                "分类",
                "组成",
                "数据流",
                "检测",
                "统计",
                "替换",
                "迁移",
                "演进",
                "构造",
                "迭代",
                "设计",
                "选择",
                "匹配",
                "评估",
                "追踪",
                "监控",
                "恢复",
                "保护",
                "验证",
                "诊断",
            ]
            has_verb = any(v in caption for v in verb_indicators)
            if not has_verb:
                warnings.append(f"{path}:{idx} caption may lack verb: 图 {fig_id}: {caption[:60]}")


def _scan_fences(path, lines) -> list[str]:
    """Fence balance, diagram width/length and caption-inside-fence for one file."""
    failures: list[str] = []
    in_fence = False
    fence_start = 0
    block_lines: list[str] = []
    for idx, line in enumerate(lines, 1):
        if line.strip().startswith("```"):
            if not in_fence:
                in_fence = True
                fence_start = idx
                block_lines = []
            else:
                marker_lines = [
                    row for row in block_lines if any(c in row for c in DIAGRAM_MARKERS)
                ]
                if marker_lines:
                    max_width = max(len(row) for row in block_lines) if block_lines else 0
                    if max_width > 118:
                        warnings.append(f"{path}:{fence_start} diagram width {max_width} > 118")
                    if len(block_lines) > BLOCK_LIMIT:
                        warnings.append(
                            f"{path}:{fence_start} diagram/code block length "
                            f"{len(block_lines)} > {BLOCK_LIMIT}"
                        )
                        name = _os.path.basename(str(path))
                        block_counts[name] = block_counts.get(name, 0) + 1
                    # Box-drawing closure check (always run)
                    check_box_closure(marker_lines, fence_start, path)
                    check_edge_alignment(block_lines, fence_start, path)
                in_fence = False
            continue
        if in_fence:
            if _mdutil.figure_shapes()["prefix"].match(line.strip()):
                failures.append(f"{path}:{idx} caption inside fence")
            block_lines.append(line)

    if in_fence:
        failures.append(f"{path}:{fence_start} unclosed fence")
    return failures


def _check_html() -> None:
    """Diagram-like lines that escaped their <pre> block in the rendered HTML."""
    html_path = Path(_config.merged_html())
    if not html_path.exists():
        return
    html = html_path.read_text(encoding="utf-8")
    body = re.sub(r"<pre[^>]*>.*?</pre>", "", html, flags=re.DOTALL)
    lines = body.splitlines()
    outside_lines = [line for line in lines if any(c in line for c in DIAGRAM_MARKERS)]
    runs = []
    streak = 0
    for line in lines:
        if any(c in line for c in DIAGRAM_MARKERS):
            streak += 1
        else:
            if streak >= 3:
                runs.append(streak)
            streak = 0
    if streak >= 3:
        runs.append(streak)
    if runs:
        failures.append(
            f"{html_path}: {len(outside_lines)} diagram-like lines outside <pre>, blocks: {runs}"
        )
    elif outside_lines:
        warnings.append(
            f"{html_path}: {len(outside_lines)} inline visual-aid lines use box "
            f"chars outside <pre> (non-block, acceptable)"
        )


def box_closure_counts(items: list[str]) -> dict[str, int]:
    """Box-drawing warnings per manuscript file: the unit the baseline records."""
    marker = f" {BOX_CLOSURE}: "
    counts: dict[str, int] = {}
    for item in items:
        head, found, _ = item.partition(marker)
        if not found:
            continue
        name = _config.manuscript_rel(head.rsplit(":", 1)[0])
        counts[name] = counts.get(name, 0) + 1
    return counts


def edge_alignment_counts(items: list[str]) -> dict[str, int]:
    """Rows with a wall off its box column, counted per manuscript file."""
    marker = f" {EDGE_ALIGN}: "
    counts: dict[str, int] = {}
    for item in items:
        head, found, _ = item.partition(marker)
        if not found:
            continue
        name = _config.manuscript_rel(head.rsplit(":", 1)[0])
        counts[name] = counts.get(name, 0) + 1
    return counts


def box_baseline_path() -> str:
    """The accepted box-drawing counts, resolved per call so an edition keeps its own."""
    return _baseline.path_for(BOX_BASELINE)


def load_box_baseline() -> dict[str, int]:
    """Accepted box-drawing warning count per file; empty when none was recorded."""
    files = _baseline.load_at(box_baseline_path()).get("files")
    if not isinstance(files, dict):
        return {}
    return {str(name): int(count) for name, count in files.items()}


def save_box_baseline(counts: dict[str, int]) -> str:
    """Record today's counts as the accepted stock."""
    return _baseline.save_at(
        box_baseline_path(),
        {"files": dict(sorted(counts.items()))},
        note="Accepted box-drawing warnings per file. A count may fall, never rise.",
        gate="readability.warnings",
        kind="counts",
        keyed_by="manuscript-path",
    )


@dataclass(frozen=True)
class CountRatchet:
    """Today's per-file counts beside the accepted stock: one shape, two readings.

    ``risen()`` is the blocking set: a file that gained a row or a warning, or a file the
    baseline has never seen. ``shrunk()`` is informational — a repair that lowers a
    count is expected, and the record should follow it down.
    """

    counts: dict[str, int]
    accepted: dict[str, int]

    def risen(self) -> dict[str, int]:
        """Files that exceed their accepted count, or that the record never saw."""
        return {name: n for name, n in self.counts.items() if n > self.accepted.get(name, 0)}

    def shrunk(self) -> dict[str, int]:
        """Files now below their accepted count: the record should follow them down."""
        return {name: n for name, n in self.accepted.items() if self.counts.get(name, 0) < n}


def alignment_baseline_path() -> str:
    """The accepted alignment rows, resolved per call so an edition keeps its own."""
    return _baseline.path_for(ALIGN_BASELINE)


def block_baseline_path() -> str:
    """Where the accepted long-block counts live, per manuscript file."""
    return _baseline.path_for(BLOCK_BASELINE)


def load_block_baseline() -> dict[str, int]:
    """Accepted blocks over the reading budget per file; empty when none recorded."""
    files = _baseline.load_at(block_baseline_path()).get("files")
    return {str(name): int(count) for name, count in files.items()} if isinstance(files, dict) else {}


def save_block_baseline(counts: dict[str, int]) -> str:
    """Record the long-block counts; a later run may only lower them."""
    return _baseline.save_at(
        block_baseline_path(),
        {"files": dict(sorted(counts.items()))},
        note=(
            "Blocks longer than the reading budget, per manuscript file. A count may fall, "
            "never rise: a long drawing or listing is either shortened or accepted here."
        ),
        gate="readability.block_length",
        kind="counts",
        keyed_by="manuscript-path",
    )


def load_alignment_baseline() -> dict[str, int]:
    """Accepted wall-off-column rows per file; empty when none was recorded."""
    files = _baseline.load_at(alignment_baseline_path()).get("files")
    if not isinstance(files, dict):
        return {}
    return {str(name): int(count) for name, count in files.items()}


def save_alignment_baseline(counts: dict[str, int]) -> str:
    """Record today's counts, one entry per manuscript file with the zeros written out.

    A file that drops off the record would read as "never measured", and the next row it
    gains would fail against an absent entry rather than against its own history. So the
    record is the whole body: a chapter with no misaligned row is recorded as 0.
    """
    files = {name: counts.get(name, 0) for name in _config.chapter_names(include_cover=False)}
    return _baseline.save_at(
        alignment_baseline_path(),
        {"files": dict(sorted(files.items()))},
        note=(
            "Accepted rows whose wall does not stand on the column their box's top edge "
            "claims, per manuscript file. A count may fall, never rise."
        ),
        gate="readability.edge_alignment",
        kind="counts",
        keyed_by="manuscript-path",
    )


def _report(
    failures: list[str],
    warnings: list[str],
    as_json: bool,
    box: CountRatchet,
    align: CountRatchet,
) -> int:
    print("READABILITY FAILURES:", len(failures))
    for item in failures[:80]:
        print("FAIL:", item)
    print("READABILITY WARNINGS:", len(warnings))
    for item in warnings[:120]:
        print("WARN:", item)
    print(
        "BOX EDGE ALIGNMENT:",
        len(readings),
        f"row(s) in {len(edge_alignment_counts(readings))} file(s)",
        f"(accepted {sum(align.accepted.values())})",
    )
    for item in readings[:120]:
        print("READ:", item)
    for name, count in sorted(align.risen().items()):
        print(
            f"FAIL: {name}: {count} row(s) with a wall off its box column > "
            f"accepted {align.accepted.get(name, 0)}"
        )
    for name, count in sorted(align.shrunk().items()):
        print(
            f"INFO: {name}: {align.counts.get(name, 0)} row(s) with a wall off its box "
            f"column < accepted {count} — rerun with --update-baseline to tighten the record"
        )
    accepted_blocks = load_block_baseline()
    grown = {
        name: count for name, count in block_counts.items() if count > accepted_blocks.get(name, 0)
    }
    eased = {
        name: count for name, count in accepted_blocks.items() if count > block_counts.get(name, 0)
    }
    print(
        "LONG BLOCKS:",
        sum(block_counts.values()),
        f"block(s) over {BLOCK_LIMIT} lines in {len(block_counts)} file(s)",
        f"(accepted {sum(accepted_blocks.values())})",
    )
    for name, count in sorted(grown.items()):
        print(f"FAIL: {name}: {count} block(s) over {BLOCK_LIMIT} lines > accepted {accepted_blocks.get(name, 0)}")
    for name, count in sorted(eased.items()):
        print(
            f"INFO: {name}: {block_counts.get(name, 0)} block(s) over {BLOCK_LIMIT} lines "
            f"< accepted {count} — rerun with --update-baseline to tighten the record"
        )
    print(
        "BOX-DRAWING CLOSURE:",
        sum(box.counts.values()),
        f"warning(s) in {len(box.counts)} file(s)",
        f"(accepted {sum(box.accepted.values())})",
    )
    for name, count in sorted(box.risen().items()):
        print(
            f"FAIL: {name}: {count} box-drawing warning(s) > accepted {box.accepted.get(name, 0)}"
        )
    for name, count in sorted(box.shrunk().items()):
        print(
            f"INFO: {name}: {box.counts.get(name, 0)} box-drawing warning(s) < accepted {count}"
            " — rerun with --update-baseline to tighten the record"
        )
    if as_json:
        payload: dict[str, Any] = {
            "failures": failures,
            "warnings": warnings,
            "edge_alignment": {
                "counts": edge_alignment_counts(readings),
                "rows": readings,
                "accepted": align.accepted,
                "risen": align.risen(),
                "shrunk": align.shrunk(),
            },
            "box_drawing": {
                "counts": box.counts,
                "accepted": box.accepted,
                "risen": box.risen(),
                "shrunk": box.shrunk(),
            },
        }
        print(json.dumps(payload, ensure_ascii=False))
    return 1 if failures or box.risen() or align.risen() or grown else 0


def main(argv: list[str] | None = None) -> int:
    """Run the readability pass and print the report."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--figures", action="store_true", help="also judge figure captions")
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="record the current box-drawing and alignment counts",
    )
    args = parser.parse_args(sys.argv[1:] if argv is None else list(argv))
    for path in DOCS:
        lines = path.read_text(encoding="utf-8").splitlines()
        failures.extend(_scan_fences(path, lines))
        if args.figures:
            check_caption_quality(path, lines)

    _check_html()
    counts = box_closure_counts(warnings)
    rows = edge_alignment_counts(readings)
    if args.update_baseline:
        for saved, total in (
            (save_box_baseline(counts), sum(counts.values())),
            (save_alignment_baseline(rows), sum(rows.values())),
            (save_block_baseline(block_counts), sum(block_counts.values())),
        ):
            print(
                f"baseline updated: {total} accepted -> "
                f"{_os.path.relpath(saved, _config.TOOLCHAIN_ROOT)}"
            )
        return 0
    return _report(
        failures,
        warnings,
        args.json,
        CountRatchet(counts, load_box_baseline()),
        CountRatchet(rows, load_alignment_baseline()),
    )


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
