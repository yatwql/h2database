#!/usr/bin/env python3
"""产物与手稿的全维度分析报告（CLI/Web/TUI 共用）。

读取当前书的产物清单、手稿章节、已有 baselines 与日志，输出一份 Markdown 表格报告，
或 `--json` 的结构化结果。只读：不写 manuscript、dist 与 state。

Usage:
  python audit/content_report.py            # Markdown 报告
  python audit/content_report.py --json     # 同一份报告的结构化 JSON

Exit codes: 0 报告已输出；2 用法错误。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors

COORD_RE = re.compile(r"[A-Za-z0-9_./-]+\.(?:java|c|h|rs|py):\d+")


def _read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return ""


def _read_json(path: str) -> dict:
    text = _read_text(path)
    try:
        data = json.loads(text or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _baseline(name: str) -> dict:
    try:
        folder = _config.baseline_dir()
    except _config.ConfigError:
        return {}
    path = os.path.join(folder, f"{name}.json")
    if os.path.isfile(path):
        return _read_json(path)
    try:
        return _read_json(_config.baseline_path(name))
    except _config.ConfigError:
        return {}


def _pdf_pages(path: str) -> int:
    try:
        from pypdf import PdfReader  # noqa: PLC0415 - optional report dependency

        return len(PdfReader(path).pages)
    except Exception:  # pragma: no cover - malformed/absent pypdf
        return 0


def _epub_metrics(path: str) -> dict:
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
    except (OSError, zipfile.BadZipFile):
        return {}
    return {
        "entries": len(names),
        "xhtml": sum(1 for name in names if name.endswith((".xhtml", ".html"))),
        "images": sum(
            1
            for name in names
            if name.lower().endswith((".png", ".jpg", ".jpeg", ".svg", ".gif"))
        ),
    }


def _product(label: str, path: str) -> dict:
    exists = os.path.isfile(path)
    entry: dict = {"name": label, "path": path, "exists": exists, "size_bytes": 0, "metrics": {}}
    if not exists:
        return entry
    entry["size_bytes"] = os.path.getsize(path)
    if label == "Markdown":
        text = _read_text(path)
        lines = text.splitlines()
        entry["metrics"] = {
            "chars": len(text),
            "lines": len(lines),
            "h1": sum(1 for line in lines if line.startswith("# ")),
            "h2": sum(1 for line in lines if line.startswith("## ")),
        }
    elif label == "HTML":
        text = _read_text(path)
        entry["metrics"] = {
            "chars": len(text),
            "links": len(re.findall(r"<a[ >]", text)),
            "pre": len(re.findall(r"<pre[ >]", text)),
            "tables": len(re.findall(r"<table[ >]", text)),
        }
    elif label == "EPUB":
        entry["metrics"] = _epub_metrics(path)
    elif "PDF" in label:
        entry["metrics"] = {"pages": _pdf_pages(path)}
    return entry


def _chapters() -> list[dict]:
    prose = _baseline("prose_chapters").get("chapters") or {}
    density_files = _baseline("code-density").get("files") or {}
    rows: list[dict] = []
    try:
        paths = _config.chapter_files(include_cover=False)
    except _config.ConfigError:
        paths = []
    for path in paths:
        name = os.path.basename(path)
        text = _read_text(path)
        lines = text.splitlines()
        density_row = density_files.get(name) or {}
        rows.append(
            {
                "file": name,
                "exists": os.path.isfile(path),
                "lines": len(lines),
                "chars": len(text),
                "coords": len(COORD_RE.findall(text)),
                "table_rows": sum(1 for line in lines if line.startswith("|")),
                "fences": sum(1 for line in lines if line.startswith("```")),
                "long_sentence_ratio": prose.get(name),
                "coords_per_1000_chars": density_row.get("coords_per_1000_chars"),
                "symbols_per_1000_chars": density_row.get("symbols_per_1000_chars"),
            }
        )
    return rows


def _logs() -> dict:
    path = os.path.join(_config.TOOLCHAIN_ROOT, "logs", f"{_config.app_name()}.log")
    lines = _read_text(path).splitlines()
    last_action = ""
    last_rc = None
    for line in reversed(lines):
        match = re.search(r"action (\S+) done rc=(\d+)", line)
        if match:
            last_action, last_rc = match.group(1), int(match.group(2))
            break
    return {
        "path": path,
        "exists": os.path.isfile(path),
        "lines": len(lines),
        "warnings": sum(1 for line in lines if "WARNING" in line),
        "errors": sum(1 for line in lines if "ERROR" in line),
        "last_action": last_action,
        "last_rc": last_rc,
    }


def build_report() -> dict:
    """Collect products, manuscript chapters, logs and derived findings (read-only)."""
    products = [
        _product("Markdown", _config.merged_md()),
        _product("HTML", _config.merged_html()),
        _product("EPUB", _config.merged_epub()),
        _product("标准版 PDF", _config.merged_pdf()),
        _product("印刷版 PDF", _config.merged_print_pdf()),
    ]
    chapters = _chapters()
    logs = _logs()
    state = _read_json(_config.state_path("artifacts.json"))
    findings: list[str] = []
    missing = [item["name"] for item in products if not item["exists"]]
    if missing:
        findings.append(f"缺少产物：{', '.join(missing)}")
    missing_chapters = [row["file"] for row in chapters if not row["exists"]]
    if missing_chapters:
        findings.append(f"缺少手稿文件：{', '.join(missing_chapters)}")
    if logs["errors"]:
        findings.append(f"日志含 {logs['errors']} 条 ERROR")
    if logs["warnings"]:
        findings.append(f"日志含 {logs['warnings']} 条 WARNING")
    if not findings:
        findings.append("未发现缺失产物、缺失手稿或日志错误")
    suggestions: list[str] = []
    if missing:
        suggestions.append("先补齐缺失产物（make build / deliver / print）")
    if logs["warnings"] or logs["errors"]:
        suggestions.append(f"复核 logs/{_config.app_name()}.log 中的 WARNING/ERROR 条目")
    conclusion = "产物与手稿结构完整，可继续交付" if not missing else "存在缺失产物，需补齐后再交付"
    return {
        "book": {"title": _config.current().title, "root": _config.current().root},
        "artifacts_state": state,
        "products": products,
        "manuscript": {"chapters": chapters},
        "logs": logs,
        "findings": findings,
        "conclusion": conclusion,
        "suggestions": suggestions,
    }


def _cell(value: object) -> str:
    return "—" if value in (None, "") else str(value)


def render_markdown(report: dict) -> str:
    """Markdown tables: products, manuscript chapters, logs and findings."""
    book = report.get("book") or {}
    lines = [f"# 产物与手稿全维度分析报告：{book.get('title') or '(untitled)'}", ""]
    lines += ["## 产物维度", "", "| 产物 | 状态 | 大小 | 关键读数 |", "| --- | --- | --- | --- |"]
    for item in report.get("products") or []:
        metrics = item.get("metrics") or {}
        detail = "，".join(f"{key}={value}" for key, value in metrics.items()) or "—"
        lines.append(
            f"| {item.get('name', '')} | {'已生成' if item.get('exists') else '缺失'} | "
            f"{item.get('size_bytes', 0)} B | {detail} |"
        )
    lines += [
        "",
        "## 手稿逐章内容质量",
        "",
        "| 章节文件 | 行数 | 字符 | 坐标 | 表格行 | 围栏 | 长句比 | 坐标/千字符 | 符号/千字符 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in (report.get("manuscript") or {}).get("chapters") or []:
        lines.append(
            "| {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
                row.get("file", ""),
                _cell(row.get("lines")),
                _cell(row.get("chars")),
                _cell(row.get("coords")),
                _cell(row.get("table_rows")),
                _cell(row.get("fences")),
                _cell(row.get("long_sentence_ratio")),
                _cell(row.get("coords_per_1000_chars")),
                _cell(row.get("symbols_per_1000_chars")),
            )
        )
    logs = report.get("logs") or {}
    lines += [
        "",
        "## 日志与验证摘要",
        "",
        "| 项 | 值 |",
        "| --- | --- |",
        f"| 日志路径 | {_cell(logs.get('path'))} |",
        f"| 日志行数 | {_cell(logs.get('lines'))} |",
        f"| WARNING / ERROR | {_cell(logs.get('warnings'))} / {_cell(logs.get('errors'))} |",
        f"| 最近动作 | {_cell(logs.get('last_action'))} (rc={_cell(logs.get('last_rc'))}) |",
        "",
        "## 其他发现",
        "",
    ]
    lines += [f"- {item}" for item in report.get("findings") or []]
    lines += ["", "## 结论", "", report.get("conclusion") or "—", "", "## 建议", ""]
    suggestions = report.get("suggestions") or []
    lines += [f"- {item}" for item in suggestions] or ["- 无"]
    return "\n".join(lines) + "\n"


def render_json(report: dict) -> str:
    """Structured JSON form of the same report."""
    return json.dumps(report, ensure_ascii=False, indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--json", action="store_true", help="输出结构化 JSON")
    args = parser.parse_args(argv)
    report = build_report()
    print(render_json(report) if args.json else render_markdown(report), end="")
    return 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
