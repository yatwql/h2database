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

from lib import _config, _errors, metrics


def snapshot_root(label: str, kind: str) -> str:
    """`data/snapshots/<label>/<kind>` for either snapshot layout."""
    for name, path in _snapshot_paths().items():
        if name == label or name.split("/")[-1] == label:
            return os.path.join(path, kind)
    raise SystemExit(f"error: no snapshot named {label!r}; known: {sorted(_snapshot_paths())}")


def _snapshot_paths() -> dict[str, str]:
    from lib import _snapshot  # noqa: PLC0415 - only needed for the CLI

    return _snapshot.paths(os.path.join(_config.BOOK_ROOT, "data", "snapshots"))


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


PRINT_MARK = 'print'
ARTIFACT_ORDER = (("md", "MD"), ("html", "HTML"), ("epub", "EPUB"),
                  ("pdf", "PDF"), ("pdf-print", "PDF（印刷版）"))


def _artifact_key(name: str, data: dict) -> str:
    """What an artifact *is*, not what it is called.

    Two editions name their outputs differently (`<date>.pdf` in one snapshot,
    `<book>.pdf` in the next), and a comparison keyed on the file name silently prints
    nothing. The kind comes from the measurer; a print file is told
    apart from the standard one by the word in its name.
    """
    kind = str(data.get('kind') or os.path.splitext(name)[1].lstrip('.').lower())
    printed = PRINT_MARK in os.path.basename(name).lower()
    return f'{kind}-print' if printed and kind == 'pdf' else kind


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
    movement = ""
    if isinstance(old, (int, float)) and isinstance(new, (int, float)):
        movement = _pct(old, new)
    elif old != new:
        movement = "—"
    return f"| {label} | {old} | {new} | {movement} |"


def report(old: dict, new: dict, labels: dict[str, str]) -> str:
    lines: list[str] = [f"# 质量比对报告：{labels.get('old', '旧')} → 当前", ""]
    lines.append(
        f"生成：{datetime.date.today().isoformat()}；"
        "手稿侧来自 Markdown 计数，产物侧来自渲染结果，均按本书配置的形状读取。"
    )
    lines.append("")

    left = (old.get("manuscript") or {}).get("totals") or {}
    right = (new.get("manuscript") or {}).get("totals") or {}
    if left and right:
        lines += [
            "## 1. 手稿规模与结构",
            "",
            "| 指标 | 旧 | 当前 | Δ |",
            "| --- | --- | --- | --- |",
        ]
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
            lines.append(_row(name, left.get(key, 0), right.get(key, 0)))
        for level in (1, 2, 3, 4):
            key = f"h{level}"
            lines.append(_row(f"小节 {level} 级", left.get(key, 0), right.get(key, 0)))
        lines += [
            "",
            "## 2. 可核验性与图示",
            "",
            "| 指标 | 旧 | 当前 | Δ |",
            "| --- | --- | --- | --- |",
        ]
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
            lines.append(_row(name, left.get(key, 0), right.get(key, 0)))
        lines += [
            "",
            "## 3. 密度（每千行）",
            "",
            "| 指标 | 旧 | 当前 | Δ |",
            "| --- | --- | --- | --- |",
        ]
        for key, name in (
            ("coords", "源码坐标"),
            ("symbols", "符号"),
            ("classes", "类名"),
            ("figures", "图注"),
            ("table_rows", "表格行"),
            ("list_items", "列表项"),
            ("refs_section", "§ 引用"),
        ):
            lines.append(_row(name, round(_per_k(left, key), 2), round(_per_k(right, key), 2)))
        share_old = (left.get("prose_lines", 0) / left["lines"] * 100) if left.get("lines") else 0
        share_new = (
            (right.get("prose_lines", 0) / right["lines"] * 100) if right.get("lines") else 0
        )
        lines.append(
            f"| 正文占比 | {share_old:.1f}% | {share_new:.1f}% | {share_new - share_old:+.1f}pt |"
        )
        lines.append(
            _row(
                "平均段长（字）",
                round(left.get("prose_chars", 0) / max(left.get("paragraphs", 1), 1), 1),
                round(right.get("prose_chars", 0) / max(right.get("paragraphs", 1), 1), 1),
            )
        )
        lines.append(
            _row(
                "平均句长（字）",
                round(left.get("prose_chars", 0) / max(left.get("sentences", 1), 1), 1),
                round(right.get("prose_chars", 0) / max(right.get("sentences", 1), 1), 1),
            )
        )
        lines.append(
            _row(
                "超长段（>400 字）", left.get("long_paragraphs", 0), right.get("long_paragraphs", 0)
            )
        )
        lines.append(
            _row("单薄小节（<200 字）", left.get("thin_sections", 0), right.get("thin_sections", 0))
        )

        old_chapters = old["manuscript"].get("chapters") or {}
        new_chapters = new["manuscript"].get("chapters") or {}
        if old_chapters or new_chapters:
            lines += [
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
                    lines.append(f"| {number} | —（旧稿独有） | — | — | — |")
                    continue
                per_k = after["coords"] / after["lines"] * 1000 if after.get("lines") else 0
                lines.append(
                    f"| {number} | {before.get('lines', 0)} → {after['lines']} "
                    f"| {before.get('coords', 0)} → {after['coords']} "
                    f"| {before.get('symbols', 0)} → {after['symbols']} | {per_k:.2f} |"
                )

    old_art = old.get("artifacts") or {}
    new_art = new.get("artifacts") or {}
    if old_art or new_art:
        lines += ["", "## 5. 产物", ""]
        pairs = _artifact_pairs(old_art, new_art)
        for label, (before, after) in pairs:
            lines.append(f"### {label}")
            lines.append("")
            lines.append("| 指标 | 旧 | 当前 | Δ |")
            lines.append("| --- | --- | --- | --- |")
            wanted = [
                "pages",
                "bytes",
                "bytes_per_page",
                "chars",
                "cjk",
                "chars_per_page",
                "cjk_per_page",
                "chars_per_cm2",
                "outline",
                "images",
                "type3",
                "pipe_rows",
                "xhtml",
                "spine",
                "css_bytes",
                "tables",
                "pre",
                "code",
                "anchors",
                "toc_links",
                "inline_styles",
                "table_rows",
                "figures",
                "coords",
                "symbols",
                "code_lines",
                "prose_lines",
            ]
            for key in wanted:
                if key in before or key in after:
                    lines.append(_row(key, before.get(key, 0), after.get(key, 0)))
            for key in ("page_mm",):
                if key in before or key in after:
                    lines.append(_row(key, before.get(key), after.get(key)))
            for key in ("headings",):
                if key in before or key in after:
                    lines.append(
                        _row(key, before.get(key), after.get(key), keys=("h1", "h2", "h3"))
                    )
            if before.get("fonts") or after.get("fonts"):
                gone = sorted(set(before.get("fonts") or []) - set(after.get("fonts") or []))
                came = sorted(set(after.get("fonts") or []) - set(before.get("fonts") or []))
                lines.append(
                    f"| 字体族 | {len(before.get('fonts') or [])} | "
                    f"{len(after.get('fonts') or [])} | 去掉 {gone or '—'}；新增 {came or '—'} |"
                )
            lines.append("")

    lines += [
        "",
        "## 6. 读法",
        "",
        "- 页数与字符数一起看：页数涨而字符不涨是版面变松，字符涨而页数不涨是密度变高。",
        "- `chars_per_page`/`chars_per_cm2` 是密度；`type3` 非 0 说明有字形被描边（不可检索）。",
        "- 手稿侧的密度按每千行算，跨文件可比；逐章一栏用来找最薄的章。",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "--manuscript", metavar="SNAPSHOT", help="快照名（含 manuscript/ 的那份）；缺省取最新"
    )
    parser.add_argument(
        "--artifacts", metavar="SNAPSHOT", help="快照名（含 artifacts/ 的那份）；缺省取最新"
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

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
