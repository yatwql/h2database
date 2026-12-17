#!/usr/bin/env python3
"""Compare a manuscript and its artifacts against an earlier snapshot — content and page.

This is a measurement, not a gate: it prints (and can write) a report that says what
changed between two states of the same book, in numbers a reviewer can argue with.

  manuscript side   structure, references, prose shape, density per 1000 lines, per chapter
  artifact side     pages, bytes, characters, characters per page and per cm², outline,
                    tables, fonts, Type3, residual pipe rows
  display side      page size, fonts in use, and how much of a page carries text

Both sides are measured by `lib/metrics.py`, which reads the shared shapes (figure
captions, source coordinates, fences) and the book's own `[sources].suffixes` — nothing
here names a particular book, so any snapshot of any book compares with the same
command.

Usage:
  python audit/compare.py --manuscript 2026-06-11 --artifacts 2026-06-15
  python audit/compare.py --between 2026-06-11 2026-06-15   # 两份快照的批次增量
  python audit/compare.py --between 2026-06-11 2026-06-15 --json   # 同一份读数的结构
  python audit/compare.py --json            # 只输出两份测量

Writing the report is `make.py compare` — the audit layer measures and prints, it does
not create files (docs/managements/technical.md §4).
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _artifacts, _config, _errors, metrics


def snapshot_root(label: str, kind: str) -> str:
    """`<[paths] snapshots>/<label>/<kind>` for either snapshot layout."""
    for name, path in _snapshot_paths().items():
        if name == label or name.split("/")[-1] == label:
            return os.path.join(path, kind)
    raise SystemExit(f"error: no snapshot named {label!r}; known: {sorted(_snapshot_paths())}")


def _snapshot_paths() -> dict[str, str]:
    from lib import _snapshot  # noqa: PLC0415 - only needed for the CLI

    # `_snapshot.paths()` is the one reader of `[paths] snapshots`: spelling the root
    # here would answer for a book that moved its snapshots, and the report would list
    # a tree nobody writes to.
    return _snapshot.paths()


def _newest(kind: str) -> str:
    for name in sorted(_snapshot_paths(), reverse=True):
        path = os.path.join(_snapshot_paths()[name], kind)
        if os.path.isdir(path):
            return path
    raise SystemExit(f"error: no snapshot carries a {kind}/ directory")


def measure_side(manuscript_root: str | None, artifact_root: str | None) -> dict:
    side: dict = {}
    if manuscript_root and os.path.isdir(manuscript_root):
        side["manuscript"] = metrics.manuscript_tree(manuscript_root)
    if artifact_root and os.path.isdir(artifact_root):
        side["artifacts"] = metrics.artifact_tree(artifact_root)
    return side


ARTIFACT_ORDER = (
    ("md", "MD"),
    ("html", "HTML"),
    ("epub", "EPUB"),
    ("pdf", "PDF"),
    ("pdf-print", "PDF（印刷版）"),
)


def _artifact_key(name: str, data: dict) -> str:
    """What an artifact *is*, not what it is called.

    Two editions name their outputs differently (`<date>.pdf` in one snapshot,
    `<book>.pdf` in the next), and a comparison keyed on the file name silently prints
    nothing. The kind comes from the measurer; whether the file is the print edition is
    `lib/_artifacts.artifact_kind`'s answer, so this report and the artifact block read
    the same name the same way.
    """
    kind = str(data.get("kind") or os.path.splitext(name)[1].lstrip(".").lower())
    return _artifacts.artifact_kind(name, kind)


def _artifact_pairs(old_art: dict, new_art: dict) -> list[tuple[str, tuple[dict, dict]]]:
    """`[(label, (before, after))]` for every artifact kind either side carries."""
    grouped: dict[str, dict[str, dict]] = {}
    for side, table in (("old", old_art), ("new", new_art)):
        for name, data in table.items():
            key = _artifact_key(name, data)
            grouped.setdefault(key, {}).setdefault(side, data)
    labels = dict(ARTIFACT_ORDER)
    order = [key for key, _label in ARTIFACT_ORDER]
    keys = sorted(grouped, key=lambda key: (order.index(key) if key in order else len(order), key))
    return [
        (labels.get(key, key.upper()), (grouped[key].get("old", {}), grouped[key].get("new", {})))
        for key in keys
    ]


BATCH_ROWS = (
    ("HTML 字节", "html", "bytes"),
    ("标准版页数", "pdf", "pages"),
    ("印刷版页数", "pdf-print", "pages"),
    ("EPUB 字节", "epub", "bytes"),
)
"""The readings one batch of manuscript work is allowed to move: the PDF by edition.

Everything else the report measures has a baseline of its own (`stability`, the content
gates); these four are what a stretch of work moves while every one of those stays green,
so they are judged between two snapshots of the same book rather than against a record.
"""


def batch_side(label: str) -> dict[str, dict]:
    """One snapshot's artifacts, keyed by artifact kind rather than by file name."""
    measured = measure_side(None, snapshot_root(label, "artifacts")).get("artifacts") or {}
    by_kind: dict[str, dict] = {}
    for name, data in measured.items():
        by_kind.setdefault(_artifact_key(name, data), data)
    return by_kind


def _count(value: float) -> str:
    """A measured count as a reader writes it: no trailing `.0`, thousands grouped."""
    return f"{value:,.0f}"


def batch_report(first: str, second: str) -> dict:
    """The batch's four readings as one structure: values, change, and what is missing.

    The single exit for a batch comparison: `batch_table` renders this and `--json`
    prints it, so the table a person reads and the numbers a tool reads cannot disagree.
    A kind one snapshot does not hold is named in `missing` rather than read as zero —
    a missing measurement is not a reading of nothing.
    """
    before, after = batch_side(first), batch_side(second)
    rows: list[dict] = []
    missing: list[dict] = []
    for label, kind, key in BATCH_ROWS:
        if kind not in before or kind not in after:
            missing.append(
                {"label": label, "kind": kind, "snapshot": first if kind not in before else second}
            )
            continue
        old = float(before[kind].get(key) or 0)
        new = float(after[kind].get(key) or 0)
        rows.append(
            {
                "label": label,
                "kind": kind,
                "key": key,
                "before": old,
                "after": new,
                "change": _pct(old, new),
            }
        )
    return {"labels": {"before": first, "after": second}, "rows": rows, "missing": missing}


def batch_table(first: str, second: str) -> str:
    """The batch between two snapshot labels, as text rendered from `batch_report`.

    `report` compares a snapshot against the working tree; a batch is judged between the
    snapshot taken before it and the one taken after, and only these four readings are
    stated. Nothing here computes a reading of its own: an artifact a snapshot does not
    carry is named, because silence there would read as "no change" for a file nobody
    measured.
    """
    batch = batch_report(first, second)
    lines = [f"批次增量：{batch['labels']['before']} → {batch['labels']['after']}"]
    lines += [
        f"{row['label']}：{_count(row['before'])} → {_count(row['after'])}（{row['change']}）"
        for row in batch["rows"]
    ]
    lines += [
        f"{item['label']}：{item['snapshot']} 的快照里没有这项读数" for item in batch["missing"]
    ]
    return "\n".join(lines)


def _pct(old: float, new: float) -> str:
    if not old:
        return "—"
    return f"{(new - old) / old * 100:+.1f}%"


def _per_k(totals: dict, key: str) -> float:
    lines = int(totals.get("lines") or 0)
    return float(totals.get(key) or 0) / lines * 1000 if lines else 0.0


def _row(label: str, old, new, keys: tuple[str, ...] = ()) -> str:
    """A markdown table row: label, old, new, delta (plus per-key cells when asked)."""
    if isinstance(old, dict) and isinstance(new, dict) and keys:
        cells = " | ".join(f"{old.get(key, 0)} → {new.get(key, 0)}" for key in keys)
        return f"| {label} | {cells} |"
    movement = "—"
    if isinstance(old, (int, float)) and isinstance(new, (int, float)):
        movement = _pct(old, new)
    return f"| {label} | {old} | {new} | {movement} |"


def _fmt(value):
    """A measured value as a table cell: dicts and lists get a compact form."""
    if isinstance(value, dict):
        return ", ".join(f"{key}:{item}" for key, item in value.items()) or "—"
    if isinstance(value, list):
        return f"{len(value)} 项"
    return value


# One row spec per artifact kind: (group title, ((key, label), ...)). The groups are
# what a reviewer reads in order — scale first, then what the page looks like, then
# what the text layer carries.
ARTIFACT_GROUPS: dict[str, tuple[tuple[str, tuple[tuple[str, str], ...]], ...]] = {
    "md": (
        ("规模", (("bytes", "字节"), ("lines", "行数"), ("chars", "字符"), ("cjk", "中文字"))),
        (
            "正文与语篇",
            (
                ("prose_lines", "正文行"),
                ("code_lines", "代码行"),
                ("paragraphs", "段落"),
                ("sentences", "句"),
                ("long_paragraphs", "超长段（>400 字）"),
                ("duplicate_sentences", "重复句"),
            ),
        ),
        (
            "列表与标记",
            (
                ("lists_unordered", "无序列表项"),
                ("lists_ordered", "有序列表项"),
                ("callouts", "提示/引用块"),
                ("inline_code", "行内代码"),
                ("bold", "粗体"),
                ("links", "链接"),
            ),
        ),
        (
            "表格",
            (
                ("markdown_tables", "表格数"),
                ("table_rows", "表格行"),
                ("table_cols_max", "最宽列数"),
                ("ragged_table_rows", "列数不齐的行"),
            ),
        ),
        (
            "图示与代码宽度",
            (
                ("figures", "图注"),
                ("fences", "围栏块"),
                ("max_block_cols", "最宽代码行（列）"),
                ("wide_blocks", "超版心宽度块（>ascii_max_cols 列）"),
            ),
        ),
        (
            "可核验性",
            (
                ("coords", "源码坐标"),
                ("symbols", "符号引用"),
                ("classes", "类名"),
                ("refs_section", "§ 引用"),
            ),
        ),
    ),
    "html": (
        ("规模", (("bytes", "字节"), ("chars", "字符"), ("cjk", "中文字"))),
        (
            "样式与脚本",
            (
                ("css_bytes", "CSS 体积"),
                ("css_rules", "CSS 规则"),
                ("js_bytes", "JS 体积"),
                ("inline_styles", "内联样式"),
                ("inline_events", "内联事件"),
                ("print_css", "打印样式"),
            ),
        ),
        (
            "导航与锚点",
            (
                ("headings", "标题数"),
                ("ids", "锚点 id"),
                ("duplicate_ids", "重复 id"),
                ("broken_anchors", "失效内部链接"),
                ("toc_links", "目录链接"),
                ("sidebar_entries", "侧栏条目"),
                ("toc_page_numbers", "目录页码"),
            ),
        ),
        (
            "表格与代码",
            (
                ("tables", "表格"),
                ("table_rows", "表格行"),
                ("table_cells", "单元格"),
                ("pre", "代码块"),
                ("code", "行内代码"),
                ("blockquotes", "引用块"),
            ),
        ),
        (
            "媒体与可达性",
            (
                ("images", "图片"),
                ("images_with_alt", "带 alt 图片"),
                ("lang_declared", "语言声明"),
                ("viewport_declared", "viewport 声明"),
            ),
        ),
    ),
    "epub": (
        (
            "规模",
            (
                ("bytes", "字节"),
                ("uncompressed", "解包字节"),
                ("entries", "容器条目"),
                ("chars", "字符"),
                ("cjk", "中文字"),
            ),
        ),
        (
            "分卷",
            (
                ("xhtml", "xhtml 文件"),
                ("spine", "spine 条目"),
                ("chapters_one_h1", "单 h1 章节"),
                ("files_without_h1", "无 h1 文件"),
                ("avg_part_bytes", "平均分卷字节"),
                ("headings", "标题数"),
            ),
        ),
        (
            "样式与字体",
            (
                ("css_bytes", "CSS 体积"),
                ("css_rules", "CSS 规则"),
                ("font_stacks", "字体栈"),
                ("fonts", "内嵌字体"),
            ),
        ),
        (
            "内容",
            (
                ("tables", "表格"),
                ("table_rows", "表格行"),
                ("pre", "代码块"),
                ("code", "行内代码"),
                ("nav_links", "导航链接"),
                ("metadata_fields", "元数据字段"),
                ("images", "图片"),
            ),
        ),
    ),
    "pdf": (
        (
            "规模",
            (("pages", "页数"), ("bytes", "字节"), ("bytes_per_page", "每页字节")),
        ),
        (
            "页面与版心",
            (
                ("page_mm", "页面尺寸 mm"),
                ("chars_per_page", "字符/页"),
                ("cjk_per_page", "中文/页"),
                ("chars_per_cm2", "字符/cm²"),
                ("blank_pages", "空白页"),
            ),
        ),
        (
            "正文",
            (
                ("chars", "字符"),
                ("cjk", "中文字"),
                ("outline", "大纲条目"),
                ("outline_depth", "大纲层级"),
                ("headings", "标题数"),
            ),
        ),
        (
            "文本层",
            (
                ("cjk_spacing", "汉字间插空格比"),
                ("pipe_rows", "整行表格行（文本层）"),
                ("type3", "Type3 字形"),
                ("not_embedded", "未嵌入字体"),
            ),
        ),
        (
            "字体",
            (
                ("fonts", "字体族"),
                ("font_objects", "字体对象"),
            ),
        ),
        (
            "排版",
            (
                ("body_pt", "正文字号 pt"),
                ("body_share", "正文字号占比 %"),
                ("prose_body_pt", "行文字号 pt"),
                ("heading_pt", "最大字号 pt"),
                ("lines_per_page", "每页行数"),
                ("chars_per_line", "每行字符"),
                ("pitch_pt", "行距 pt"),
                ("pitch_ratio", "行距/字号（全部文本）"),
                ("prose_pitch_ratio", "行距/字号（正文）"),
                ("text_width_pt", "文本宽度 pt（参考）"),
            ),
        ),
        (
            "交互",
            (("link_annots", "链接注解"), ("links_per_page", "链接/页"), ("images", "位图")),
        ),
    ),
}


def _artifact_section(label: str, kind: str, before: dict, after: dict) -> list[str]:
    """One artifact, one table per group — the order a reviewer reads in."""
    lines = [f"### {label}", ""]
    groups = ARTIFACT_GROUPS.get(kind)
    if not groups:
        groups = (("指标", tuple((key, key) for key in sorted(set(before) | set(after)))),)
    for title, rows in groups:
        present = [(key, name) for key, name in rows if key in before or key in after]
        if not present:
            continue
        lines += [f"**{title}**", "", "| 指标 | 旧 | 当前 | Δ |", "| --- | --- | --- | --- |"]
        for key, name in present:
            lines.append(_row(name, _fmt(before.get(key, 0)), _fmt(after.get(key, 0))))
        lines.append("")
    if before.get("fonts") or after.get("fonts"):
        gone = sorted(set(before.get("fonts") or []) - set(after.get("fonts") or []))
        came = sorted(set(after.get("fonts") or []) - set(before.get("fonts") or []))
        lines.append(f"字体族变动：去掉 {gone or '—'}；新增 {came or '—'}")
        lines.append("")
    return lines


def _table(title: str) -> list[str]:
    """One comparison table's heading and header row."""
    return [f"## {title}", "", "| 指标 | 旧 | 当前 | Δ |", "| --- | --- | --- | --- |"]


def _scale_section(left: dict, right: dict) -> list[str]:
    """Section 1: how much text the manuscript carries, before and after."""
    out = _table("1. 手稿规模与结构")
    for key, name in (
        ("bytes", "字节"),
        ("lines", "行数"),
        ("fences", "围栏块"),
        ("code_lines", "代码行"),
        ("prose_lines", "正文行"),
        ("prose_chars", "正文字符"),
        ("cjk", "中文字"),
        ("paragraphs", "段落"),
        ("sentences", "句"),
        ("table_rows", "表格行"),
        ("list_items", "列表项"),
    ):
        out.append(_row(name, left.get(key, 0), right.get(key, 0)))
    for level in (1, 2, 3, 4):
        key = f"h{level}"
        out.append(_row(f"小节 {level} 级", left.get(key, 0), right.get(key, 0)))
    return out


def _verifiability_section(left: dict, right: dict) -> list[str]:
    """Section 2: what a reader can check against the source."""
    out = _table("2. 可核验性与图示")
    for key, name in (
        ("figures", "图注"),
        ("coords", "源码坐标"),
        ("symbols", "符号引用"),
        ("classes", "类名"),
        ("refs_section", "§ 小节引用"),
        ("refs_chapter", "第N章 引用"),
        ("excerpts", "摘录"),
        ("diagram_blocks", "ASCII 图块"),
    ):
        out.append(_row(name, left.get(key, 0), right.get(key, 0)))
    return out


def _density_section(left: dict, right: dict) -> list[str]:
    """Section 3: the same readings per thousand lines, plus the averages."""
    out = _table("3. 密度（每千行）")
    for key, name in (
        ("coords", "源码坐标"),
        ("symbols", "符号"),
        ("classes", "类名"),
        ("figures", "图注"),
        ("table_rows", "表格行"),
        ("list_items", "列表项"),
        ("refs_section", "§ 引用"),
    ):
        out.append(_row(name, round(_per_k(left, key), 2), round(_per_k(right, key), 2)))
    share_old = (left.get("prose_lines", 0) / left["lines"] * 100) if left.get("lines") else 0
    share_new = (right.get("prose_lines", 0) / right["lines"] * 100) if right.get("lines") else 0
    out.append(
        f"| 正文占比 | {share_old:.1f}% | {share_new:.1f}% | {share_new - share_old:+.1f}pt |"
    )
    out.append(
        _row(
            "平均段长（字）",
            round(left.get("prose_chars", 0) / max(left.get("paragraphs", 1), 1), 1),
            round(right.get("prose_chars", 0) / max(right.get("paragraphs", 1), 1), 1),
        )
    )
    out.append(
        _row(
            "平均句长（字）",
            round(left.get("prose_chars", 0) / max(left.get("sentences", 1), 1), 1),
            round(right.get("prose_chars", 0) / max(right.get("sentences", 1), 1), 1),
        )
    )
    out.append(
        _row("超长段（>400 字）", left.get("long_paragraphs", 0), right.get("long_paragraphs", 0))
    )
    out.append(
        _row(
            f"单薄小节（<{metrics.thin_section_chars()} 字）",
            left.get("thin_sections", 0),
            right.get("thin_sections", 0),
        )
    )
    return out


def _shape_section(left: dict, right: dict) -> list[str]:
    """Section 3b: sentence shapes and the layout budget."""
    out = _table("3b. 语篇形态与版面预算")
    for key, name in (
        ("duplicate_sentences", "重复句"),
        ("callouts", "提示/引用块"),
        ("inline_code", "行内代码"),
        ("bold", "粗体"),
        ("lists_ordered", "有序列表项"),
        ("markdown_tables", "表格数"),
        ("table_cols_max", "最宽表格列数"),
        ("ragged_table_rows", "列数不齐的行"),
        ("wide_blocks", "超版心宽度块（>ascii_max_cols 列）"),
        ("max_block_cols", "最宽代码行（列）"),
    ):
        out.append(_row(name, left.get(key, 0), right.get(key, 0)))
    return out


def _chapter_section(old_chapters: dict, new_chapters: dict) -> list[str]:
    """Section 4: one row per chapter, so the thinnest chapter is visible."""
    if not (old_chapters or new_chapters):
        return []
    out = [
        "",
        "## 4. 逐章（行数 / 坐标 / 符号）",
        "",
        "| 章 | 行数 | 坐标 | 符号 | 当前坐标/千行 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for number in sorted({int(n) for n in list(old_chapters) + list(new_chapters)}):
        before = old_chapters.get(number) or old_chapters.get(str(number)) or {}
        after = new_chapters.get(number) or new_chapters.get(str(number)) or {}
        if not after:
            out.append(f"| {number} | —（旧稿独有） | — | — | — |")
            continue
        per_k = after["coords"] / after["lines"] * 1000 if after.get("lines") else 0
        out.append(
            f"| {number} | {before.get('lines', 0)} → {after['lines']} "
            f"| {before.get('coords', 0)} → {after['coords']} "
            f"| {before.get('symbols', 0)} → {after['symbols']} | {per_k:.2f} |"
        )
    return out


def _reading_notes() -> list[str]:
    """Section 6: how to read the numbers above."""
    return [
        "",
        "## 6. 读法",
        "",
        "- 页数与字符数一起看：页数涨而字符不涨是版面变松，字符涨而页数不涨是密度变高。",
        "- `chars_per_page`/`chars_per_cm2` 是密度；`type3` 非 0 说明有字形被描边（不可检索）。",
        "- `cjk_spacing` 是汉字之间被插入空格的比例：高了检索与复制就能用，高得超出预期说明字距被打散。",
        "- `wide_blocks` 是与打印版心比（`ascii_max_cols` 列，中文按两列计）：超过的块在 PDF 里要么折行、要么被裁切。",
        "- 手稿侧的密度按每千行算，跨文件可比；逐章一栏用来找最薄的章。",
        "",
    ]


def report(old: dict, new: dict, labels: dict[str, str]) -> str:
    """The whole comparison, assembled from one builder per section."""
    lines: list[str] = [f"# 质量比对报告：{labels.get('old', '旧')} → 当前", ""]
    lines.append(
        f"生成：{datetime.date.today().isoformat()}；"
        "手稿侧来自 Markdown 计数，产物侧来自渲染结果，均按本书配置的形状读取。"
    )
    lines.append("")

    left = (old.get("manuscript") or {}).get("totals") or {}
    right = (new.get("manuscript") or {}).get("totals") or {}
    if left and right:
        lines += _scale_section(left, right)
        lines += [""] + _verifiability_section(left, right)
        lines += [""] + _density_section(left, right)
        lines += [""] + _shape_section(left, right)
        lines += _chapter_section(
            old["manuscript"].get("chapters") or {}, new["manuscript"].get("chapters") or {}
        )

    old_art = old.get("artifacts") or {}
    new_art = new.get("artifacts") or {}
    if old_art or new_art:
        lines += ["", "## 5. 产物", ""]
        for label, (before, after) in _artifact_pairs(old_art, new_art):
            kind = str(after.get("kind") or before.get("kind") or "")
            lines += _artifact_section(label, kind, before, after)

    lines += _reading_notes()
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "--manuscript", metavar="SNAPSHOT", help="快照名（含 manuscript/ 的那份）；缺省取最新"
    )
    parser.add_argument(
        "--artifacts", metavar="SNAPSHOT", help="快照名（含 artifacts/ 的那份）；缺省取最新"
    )
    parser.add_argument(
        "--between",
        nargs=2,
        metavar=("BEFORE", "AFTER"),
        help="两份快照之间的批次增量（HTML 字节、标准版/印刷版页数、EPUB 字节）",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.between:
        if args.json:
            print(json.dumps({"batch": batch_report(*args.between)}, ensure_ascii=False, indent=2))
        else:
            print(batch_table(*args.between))
        return 0

    old_manuscript = (
        snapshot_root(args.manuscript, "manuscript") if args.manuscript else _newest("manuscript")
    )
    old_artifacts = (
        snapshot_root(args.artifacts, "artifacts") if args.artifacts else _newest("artifacts")
    )

    old = measure_side(old_manuscript, old_artifacts)
    new = measure_side(_config.MANUSCRIPT_DIR, _config.DIST_DIR)
    labels = {"old": args.manuscript or os.path.basename(os.path.dirname(old_manuscript))}

    if args.json:
        print(
            json.dumps(
                {"labels": labels, "old": old, "new": new},
                ensure_ascii=False,
                indent=1,
                default=str,
            )
        )
        return 0

    print(report(old, new, labels))
    return 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
