#!/usr/bin/env python3
"""产物与手稿的全维度分析报告（CLI/Web/TUI/Agent 共用）。

读数来自 `lib/metrics.py`——快照比对用的同一套维度：产物（页数、字体、版式、文本层、
图片、链接、表格）与手稿（结构、句长、图注、坐标、密度）。本模块只做聚合与呈现：
总览、产物总览/逐产物详情、逐章手稿质量、图注与图例状态、日志与发现。
`--json` 给结构化结果（Agent 与 Web 的入口）；Markdown 给 CLI 与 TUI。
只读：不写 manuscript、dist 与 state。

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
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _mdutil, figurequality, metrics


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
    return _read_json(path) if os.path.isfile(path) else {}


def _product(label: str, path: str) -> dict:
    exists = os.path.isfile(path)
    entry: dict = {"name": label, "path": path, "exists": exists, "size_bytes": 0, "metrics": {}}
    if not exists:
        return entry
    try:
        measured = metrics.artifact(path)
    except (OSError, ValueError, Exception):  # a corrupt artifact is reported, not fatal
        measured = {}
    if measured:
        measured["mb"] = round(measured.get("bytes", 0) / (1024 * 1024), 2)
        measured["text_layer"] = "有" if measured.get("chars") else "无"
    entry["size_bytes"] = measured.get("bytes", os.path.getsize(path))
    entry["metrics"] = measured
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
        measured = metrics.manuscript(path)
        sentences = measured["sentences"]
        dense = density_files.get(name) or {}
        rows.append(
            {
                "file": name,
                "exists": os.path.isfile(path),
                "lines": measured["lines"],
                "chars": measured["prose_chars"],
                "sentences": sentences,
                "avg_sentence": round(measured["prose_chars"] / max(1, sentences), 1),
                "paragraphs": measured["paragraphs"],
                "code_lines": measured["code_lines"],
                "list_items": measured["list_items"],
                "excerpts": measured["excerpts"],
                "diagram_blocks": measured["diagram_blocks"],
                "thin_sections": measured["thin_sections"],
                "duplicate_sentences": measured["duplicate_sentences"],
                "coords": measured["coords"],
                "refs": measured["figure_refs"],
                "captions": measured["caption_count"],
                "image_figures": measured["image_figures"],
                "table_rows": measured["table_rows"],
                "fences": measured["fences"],
                "caption_min": measured["caption_min"],
                "caption_max": measured["caption_max"],
                "caption_avg": measured["caption_avg"],
                "caption_out_of_band": measured["caption_out_of_band"],
                "caption_no_verb": measured["caption_no_verb"],
                "long_sentence_ratio": prose.get(name),
                "coords_per_1000_chars": dense.get("coords_per_1000_chars"),
                "symbols_per_1000_chars": dense.get("symbols_per_1000_chars"),
            }
        )
    return rows


def _caption_reading(rows: list[dict]) -> dict:
    """Aggregate the per-chapter caption readings and the state of every figure."""
    count = sum(row["caption_count"] if "caption_count" in row else row["captions"] for row in rows)
    chars = sum(round(row["caption_avg"] * row["captions"]) for row in rows)
    mins = [row["caption_min"] for row in rows if row["caption_min"]]
    states: dict[str, int] = {}
    for state, entries in figurequality.figure_states().items():
        states[state] = len(entries)
    out_of_band = sum(row["caption_out_of_band"] for row in rows)
    no_verb = sum(row["caption_no_verb"] for row in rows)
    accepted = _baseline("captions").get("accepted") or []
    accepted_verbs = sum(1 for item in accepted if item.endswith("::NO_VERB"))
    accepted_length = sum(1 for item in accepted if item.endswith(("::TOO_SHORT", "::TOO_LONG")))
    return {
        "count": count,
        "min_chars": min(mins) if mins else 0,
        "max_chars": max((row["caption_max"] for row in rows), default=0),
        "avg_chars": round(chars / count, 1) if count else 0,
        "out_of_band": out_of_band,
        "out_of_band_in": min(out_of_band, accepted_length),
        "out_of_band_new": max(0, out_of_band - accepted_length),
        "no_verb": no_verb,
        "no_verb_in": min(no_verb, accepted_verbs),
        "no_verb_new": max(0, no_verb - accepted_verbs),
        "states": states,
    }


BUILD_LOG_ACTIONS = (
    "analyze",
    "analyze-llm",
    "analyze-refresh",
    "build",
    "deliver",
    "deliver-all",
    "print",
)
"""Actions whose log window describes the current published state."""


def _run_window(lines: list[str]) -> list[str]:
    """Log lines of the latest completed build/deliver action, or the whole log.

    A long-lived log keeps failures from earlier check runs; counting them in today's
    content report reports history as the current build. The latest build-like action
    start/done pair bounds the current run; older logs without markers fall back whole.
    """
    start = -1
    action = ""
    for index, line in enumerate(lines):
        match = re.search(r"action (\S+) start", line)
        if match and match.group(1) in BUILD_LOG_ACTIONS:
            start, action = index, match.group(1)
    if start < 0:
        return lines
    end = len(lines)
    done = re.compile(rf"action {re.escape(action)} done rc=\d+")
    for index in range(start, len(lines)):
        if done.search(lines[index]):
            end = index + 1
            break
    return lines[start:end]


def _logs() -> dict:
    path = os.path.join(_config.TOOLCHAIN_ROOT, "logs", f"{_config.app_name()}.log")
    lines = _read_text(path).splitlines()
    window = _run_window(lines)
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
        "warnings": sum(1 for line in window if "WARNING" in line),
        "errors": sum(1 for line in window if "ERROR" in line),
        "last_action": last_action,
        "last_rc": last_rc,
    }


def _manuscript_totals(chapters: list[dict]) -> dict:
    return {
        "files": len(chapters),
        "lines": sum(row["lines"] for row in chapters),
        "chars": sum(row["chars"] for row in chapters),
        "sentences": sum(row["sentences"] for row in chapters),
        "captions": sum(row["captions"] for row in chapters),
        "coords": sum(row["coords"] for row in chapters),
        "refs": sum(row["refs"] for row in chapters),
        "image_figures": sum(row["image_figures"] for row in chapters),
    }


def _missing(products: list[dict], chapters: list[dict]) -> tuple[list[str], list[str]]:
    missing = [item["name"] for item in products if not item["exists"]]
    missing_chapters = [row["file"] for row in chapters if not row["exists"]]
    return missing, missing_chapters


def _derived(
    products: list[dict], chapters: list[dict], captions: dict, logs: dict
) -> tuple[list[str], list[str]]:
    """Findings and suggestions from the readings already gathered."""
    missing, missing_chapters = _missing(products, chapters)
    unembedded = [item["name"] for item in products if item["metrics"].get("not_embedded")]
    findings: list[str] = []
    if missing:
        findings.append(f"缺少产物：{', '.join(missing)}")
    if missing_chapters:
        findings.append(f"缺少手稿文件：{', '.join(missing_chapters)}")
    if unembedded:
        findings.append(f"字体未全部嵌入：{', '.join(unembedded)}")
    if logs["errors"]:
        findings.append(f"日志含 {logs['errors']} 条 ERROR")
    if logs["warnings"]:
        findings.append(f"日志含 {logs['warnings']} 条 WARNING")
    new_verbs = captions.get("no_verb_new", 0)
    new_lengths = captions.get("out_of_band_new", 0)
    if new_lengths:
        findings.append(f"图注长度越出正常带（基线外）{new_lengths} 条")
    if new_verbs:
        findings.append(f"图注缺前置动词（基线外）{new_verbs} 条")
    merged = next((item for item in products if item["name"] == "Markdown"), {})
    hidden = (merged.get("metrics") or {}).get("image_figures", 0)
    manuscript_images = sum(row["image_figures"] for row in chapters)
    if manuscript_images and not hidden and figurequality.configured_form() != "ascii":
        findings.append(
            f"手稿有 {manuscript_images} 行图片引用，合并稿里是 0 行"
            f"（配置形态 {figurequality.configured_form()} 不渲染图片）"
        )
    if not findings:
        findings.append("未发现缺失产物、缺失手稿、字体或日志问题")
    suggestions: list[str] = []
    if missing:
        suggestions.append("先补齐缺失产物（make build / deliver / print）")
    if unembedded:
        suggestions.append("检查字体栈：未嵌入字体在别的机器上会换字形")
    if logs["warnings"] or logs["errors"]:
        suggestions.append(f"复核 logs/{_config.app_name()}.log 中的 WARNING/ERROR 条目")
    if new_lengths or new_verbs:
        suggestions.append("按 `captions.py` 的报告逐条修改基线外的图注，再写回手稿")
    return findings, suggestions


def build_report() -> dict:
    """Collect products, manuscript chapters, figures, logs and derived findings."""
    products = [
        _product("Markdown", _config.merged_md()),
        _product("HTML", _config.merged_html()),
        _product("EPUB", _config.merged_epub()),
        _product("标准版 PDF", _config.merged_pdf()),
        _product("印刷版 PDF", _config.merged_print_pdf()),
    ]
    chapters = _chapters()
    captions = _caption_reading(chapters)
    logs = _logs()
    findings, suggestions = _derived(products, chapters, captions, logs)
    missing, _ = _missing(products, chapters)
    conclusion = "产物与手稿结构完整，可继续交付" if not missing else "存在缺失产物，需补齐后再交付"
    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "book": {
            "title": _config.current().title,
            "root": _config.current().root,
            "language": _config.current().language_code,
        },
        "versions": _config.versions(),
        "artifacts_state": _read_json(_config.state_path("artifacts.json")),
        "products": products,
        "manuscript": {
            "chapters": chapters,
            "totals": _manuscript_totals(chapters),
            "captions": captions,
        },
        "logs": logs,
        "findings": findings,
        "conclusion": conclusion,
        "suggestions": suggestions,
    }


def _cell(value: object) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, dict):
        return "，".join(f"{key}={value[key]}" for key in sorted(value)) or "—"
    if isinstance(value, (list, tuple)):
        return "、".join(str(item) for item in value) if value else "—"
    if isinstance(value, bool):
        return "是" if value else "否"
    return str(value)


def _product_row(item: dict) -> str:
    measurements = item.get("metrics") or {}
    count = (
        measurements.get("pages")
        or measurements.get("entries")
        or measurements.get("lines")
        or measurements.get("chars")
        or "—"
    )
    return (
        f"| {item.get('name', '')} | {'已生成' if item.get('exists') else '缺失'} | "
        f"{_cell(count)} | {item.get('size_bytes', 0)} B | "
        f"{_cell(measurements.get('font_objects') or measurements.get('fonts'))} | "
        f"{_cell(measurements.get('not_embedded'))} | {_cell(measurements.get('type3'))} | "
        f"{_cell(measurements.get('chars_per_page'))} | {_cell(measurements.get('pitch_pt'))} |"
    )


PDF_ROWS = (
    ("页数", "pages"),
    ("页面尺寸 mm", "page_mm"),
    ("体积 MB", "mb"),
    ("字体族", "fonts"),
    ("字体对象", "font_objects"),
    ("未嵌入", "not_embedded"),
    ("Type3", "type3"),
    ("图片对象", "images"),
    ("大纲条目", "outline"),
    ("大纲层级", "outline_depth"),
    ("文本层", "text_layer"),
    ("抽样页", "sampled_pages"),
    ("每页文本层字符", "chars_per_page"),
    ("每页汉字", "cjk_per_page"),
    ("众数字号 pt", "body_pt"),
    ("众数字号占比 %", "body_share"),
    ("散文正文字号 pt", "prose_body_pt"),
    ("散文行 / 代码行", ("prose_lines", "code_lines")),
    ("标题字号 pt", "heading_pt"),
    ("众数行距 pt", "pitch_pt"),
    ("众数行距/字号", "pitch_ratio"),
    ("散文行距/字号", "prose_pitch_ratio"),
    ("每页行数", "lines_per_page"),
    ("每行字符", "chars_per_line"),
    ("汉字空格比", "cjk_spacing"),
    ("空白页", "blank_pages"),
    ("链接注释", "link_annots"),
    ("每页链接", "links_per_page"),
)

HTML_ROWS = (
    ("字符", "chars"),
    ("汉字", "cjk"),
    ("标题", "headings"),
    ("锚点", "anchors"),
    ("ID 数", "ids"),
    ("重复 ID", "duplicate_ids"),
    ("断链锚点", "broken_anchors"),
    ("目录链接", "toc_links"),
    ("侧栏条目", "sidebar_entries"),
    ("表格 / 行 / 单元格", ("tables", "table_rows", "table_cells")),
    ("围栏 / 代码", ("pre", "code")),
    ("引用块", "blockquotes"),
    ("图片 / 有 alt", ("images", "images_with_alt")),
    ("CSS 字节 / 规则", ("css_bytes", "css_rules")),
    ("内联样式 / 事件", ("inline_styles", "inline_events")),
    ("打印 CSS", "print_css"),
    ("语言声明", "lang_declared"),
    ("视口声明", "viewport_declared"),
)

EPUB_ROWS = (
    ("条目", "entries"),
    ("XHTML", "xhtml"),
    ("spine", "spine"),
    ("字符 / 汉字", ("chars", "cjk")),
    ("图片", "images"),
    ("字体文件", "fonts"),
    ("CSS 字节 / 规则", ("css_bytes", "css_rules")),
    ("导航链接", "nav_links"),
    ("元数据字段", "metadata_fields"),
    ("元数据语言", "language"),
    ("表格 / 围栏 / 代码", ("tables", "pre", "code")),
    ("单 H1 文件", "chapters_one_h1"),
    ("无 H1 文件", "files_without_h1"),
)

MARKDOWN_ROWS = (
    ("行数", "lines"),
    ("字节", "bytes"),
    ("正文行", "prose_lines"),
    ("代码行", "code_lines"),
    ("句 / 段", ("sentences", "paragraphs")),
    ("段落列表项 / 有序", ("lists_unordered", "lists_ordered")),
    ("长段 / 重复句", ("long_paragraphs", "duplicate_sentences")),
    ("行内代码 / 链接 / 粗体", ("inline_code", "links", "bold")),
    ("调用块 / 强调", ("callouts", "bold")),
    ("图注", "figures"),
    ("图片行", "image_figures"),
    ("表行 / 最宽列 / 坏行", ("table_rows", "table_cols_max", "ragged_table_rows")),
    ("围栏", "fences"),
    ("宽块数 / 最宽块", ("wide_blocks", "max_block_cols")),
    ("坐标", "coords"),
    ("符号 / 类", ("symbols", "classes")),
    ("节引用", "refs_section"),
    ("汉字", "cjk"),
)


def _detail_rows(label: str, measurements: dict) -> list[tuple[str, str]]:
    if "PDF" in label:
        rows = PDF_ROWS
    elif label == "HTML":
        rows = HTML_ROWS
    elif label == "EPUB":
        rows = EPUB_ROWS
    else:
        rows = MARKDOWN_ROWS
    out = []
    for name, key in rows:
        if isinstance(key, tuple):
            out.append((name, " / ".join(_cell(measurements.get(part)) for part in key)))
        else:
            out.append((name, _cell(measurements.get(key))))
    return out


def _overview_lines(report: dict) -> list[str]:
    book = report.get("book") or {}
    versions = report.get("versions") or {}
    manuscript = report.get("manuscript") or {}
    totals = manuscript.get("totals") or {}
    captions = manuscript.get("captions") or {}
    return [
        "| 项 | 值 |",
        "| --- | --- |",
        f"| 书籍根目录 | {_cell(book.get('root'))} |",
        f"| 语种 | {_cell(book.get('language'))} |",
        f"| 工具 / 源码 / 文档版本 | {_cell(versions.get('tool'))} / "
        f"{_cell(versions.get('source'))} / {_cell(versions.get('doc'))} |",
        f"| 生成时间 | {_cell(report.get('generated_at'))} |",
        f"| 产物 | {len(report.get('products') or [])} 份 |",
        f"| 手稿 | {_cell(totals.get('files'))} 个文件、{_cell(totals.get('lines'))} 行、"
        f"{_cell(totals.get('chars'))} 正文字符 |",
        f"| 图注 | {_cell(captions.get('count'))} 条、{_cell(totals.get('refs'))} 处正文引用 |",
    ]


def _product_lines(report: dict) -> list[str]:
    lines = [
        "| 产物 | 状态 | 页数/条目/行 | 体积 | 字体 | 未嵌入 | Type3 | 每页字符 | 行距 pt |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    lines += [_product_row(item) for item in report.get("products") or []]
    lines += ["", "## 产物详情", ""]
    for item in report.get("products") or []:
        lines += [f"### {item.get('name', '')}", ""]
        if not item.get("exists"):
            lines += ["未生成。", ""]
            continue
        lines += ["| 维度 | 读数 |", "| --- | --- |"]
        lines += [
            f"| {name} | {value} |"
            for name, value in _detail_rows(item.get("name", ""), item.get("metrics") or {})
        ]
        lines.append("")
    return lines


def _chapter_rows(chapters: list[dict]) -> list[str]:
    lines = [
        "| 章节文件 | 行 | 正文字符 | 句 | 均句 | 长句比 | 图注 | 引用 | 表格行 | 围栏 | "
        "坐标 | 坐标/千字符 | 符号/千字符 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in chapters:
        lines.append(
            "| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
                row.get("file", ""),
                _cell(row.get("lines")),
                _cell(row.get("chars")),
                _cell(row.get("sentences")),
                _cell(row.get("avg_sentence")),
                _cell(row.get("long_sentence_ratio")),
                _cell(row.get("captions")),
                _cell(row.get("refs")),
                _cell(row.get("table_rows")),
                _cell(row.get("fences")),
                _cell(row.get("coords")),
                _cell(row.get("coords_per_1000_chars")),
                _cell(row.get("symbols_per_1000_chars")),
            )
        )
    return lines


CAPTION_STATE_LABELS = {
    "paired": "已配图片",
    "code-fence": "代码围栏下",
    "short-fence": "短围栏",
    "movable": "可移动",
    "prose-figure": "散文图",
    "table-figure": "表图",
    "demote": "降级",
}


def _caption_state_text(captions: dict) -> str:
    states = captions.get("states") or {}
    if not states:
        return "—"
    shown = "，".join(
        f"{CAPTION_STATE_LABELS.get(name, name)} {count}" for name, count in sorted(states.items())
    )
    return f"{shown}（合计 {sum(states.values())}）"


def _caption_values(totals: dict, captions: dict) -> list[tuple[str, str]]:
    return [
        ("图注条数", _cell(captions.get("count"))),
        (
            "图注长度（最少/平均/最多）",
            f"{_cell(captions.get('min_chars'))} / {_cell(captions.get('avg_chars'))} / "
            f"{_cell(captions.get('max_chars'))} 字",
        ),
        (
            "越出正常长度带（基线内 / 外）",
            f"{_cell(captions.get('out_of_band_in'))} / {_cell(captions.get('out_of_band_new'))} 条",
        ),
        (
            "缺前置动词（基线内 / 外）",
            f"{_cell(captions.get('no_verb_in'))} / {_cell(captions.get('no_verb_new'))} 条",
        ),
        (
            "图片行 / 正文图引用",
            f"{_cell(totals.get('image_figures'))} / {_cell(totals.get('refs'))}",
        ),
        ("图注-图体配对状态", _caption_state_text(captions)),
    ]


def _caption_lines(totals: dict, captions: dict) -> list[str]:
    return ["| 维度 | 读数 |", "| --- | --- |"] + [
        f"| {name} | {value} |" for name, value in _caption_values(totals, captions)
    ]


def _tail_lines(report: dict) -> list[str]:
    logs = report.get("logs") or {}
    lines = [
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
    return lines + ([f"- {item}" for item in suggestions] or ["- 无"])


_CLOSING = set("｜，。；、）】》”%：！？")


def _wrap_tokens(text: str, width: int, head: str = "") -> list[str]:
    """Wrap `text` at `width` display columns without splitting ASCII words or numbers."""
    lines: list[str] = []
    cur = head
    for token in re.findall(r"[A-Za-z0-9_./%+\-]+|\s+|.", str(text)):
        if token.isspace():
            if cur and not cur.endswith(" "):
                cur += " "
            continue
        if _mdutil.display_width(cur + token) <= width or not cur.strip():
            if _mdutil.display_width(token) > width:
                for char in token:
                    if _mdutil.display_width(cur + char) > width and cur.strip():
                        lines.append(cur.rstrip())
                        cur = "  "
                    cur += char
            else:
                cur += token
            continue
        if token in _CLOSING and cur.strip():
            lines.append((cur + token).rstrip())
            cur = "  "
            continue
        lines.append(cur.rstrip())
        cur = "  " + token
    lines.append(cur.rstrip())
    return lines


def _compact_bullet(name: str, value: object, width: int) -> list[str]:
    head = f"- {name}：" if name else "- "
    return _wrap_tokens(_cell(value), width, head)


def _compact_overview(report: dict, width: int) -> list[str]:
    book = report.get("book") or {}
    versions = report.get("versions") or {}
    manuscript = report.get("manuscript") or {}
    totals = manuscript.get("totals") or {}
    captions = manuscript.get("captions") or {}
    rows = [
        ("书籍根目录", book.get("root")),
        ("语种", book.get("language")),
        (
            "工具 / 源码 / 文档版本",
            f"{_cell(versions.get('tool'))} / {_cell(versions.get('source'))} / "
            f"{_cell(versions.get('doc'))}",
        ),
        ("生成时间", report.get("generated_at")),
        ("产物", f"{len(report.get('products') or [])} 份"),
        (
            "手稿",
            f"{_cell(totals.get('files'))} 个文件、{_cell(totals.get('lines'))} 行、"
            f"{_cell(totals.get('chars'))} 正文字符",
        ),
        (
            "图注",
            f"{_cell(captions.get('count'))} 条、{_cell(totals.get('refs'))} 处正文引用",
        ),
    ]
    lines: list[str] = []
    for name, value in rows:
        lines += _compact_bullet(name, value, width)
    return lines


def _compact_products(products: list[dict], width: int) -> list[str]:
    lines: list[str] = []
    for item in products:
        status = "已生成" if item.get("exists") else "缺失"
        lines += [f"### {item.get('name', '')}（{status}，{item.get('size_bytes', 0)} B）", ""]
        if not item.get("exists"):
            lines += ["未生成。", ""]
            continue
        for name, value in _detail_rows(item.get("name", ""), item.get("metrics") or {}):
            lines += _compact_bullet(name, value, width)
        lines.append("")
    return lines


def _compact_chapters(chapters: list[dict], width: int) -> list[str]:
    lines: list[str] = []
    for row in chapters:
        summary = (
            f"{_cell(row.get('lines'))} 行（代码 {_cell(row.get('code_lines'))}）｜"
            f"正文 {_cell(row.get('chars'))} 字｜{_cell(row.get('sentences'))} 句"
            f"（均 {_cell(row.get('avg_sentence'))}）｜长句 {_cell(row.get('long_sentence_ratio'))}%｜"
            f"图注 {_cell(row.get('captions'))}｜引用 {_cell(row.get('refs'))}｜"
            f"表 {_cell(row.get('table_rows'))}｜围栏 {_cell(row.get('fences'))}｜"
            f"坐标 {_cell(row.get('coords'))}（{_cell(row.get('coords_per_1000_chars'))}/千字；"
            f"符号 {_cell(row.get('symbols_per_1000_chars'))}/千字）｜"
            f"薄小节 {_cell(row.get('thin_sections'))}｜重复句 {_cell(row.get('duplicate_sentences'))}"
        )
        lines += _compact_bullet(row.get("file", ""), summary, width)
    return lines


def _compact_tail(report: dict, width: int) -> list[str]:
    logs = report.get("logs") or {}
    lines: list[str] = []
    for name, value in (
        ("日志路径", logs.get("path")),
        ("日志行数", logs.get("lines")),
        ("WARNING / ERROR", f"{_cell(logs.get('warnings'))} / {_cell(logs.get('errors'))}"),
        ("最近动作", f"{_cell(logs.get('last_action'))} (rc={_cell(logs.get('last_rc'))})"),
    ):
        lines += _compact_bullet(name, value, width)
    lines += ["", "## 其他发现", ""]
    for item in report.get("findings") or []:
        lines += _compact_bullet("", item, width)
    lines += ["", "## 结论", ""] + _compact_bullet("", report.get("conclusion") or "—", width)
    lines += ["", "## 建议", ""]
    suggestions = report.get("suggestions") or []
    for item in suggestions or ["无"]:
        lines += _compact_bullet("", item, width)
    return lines


def render_compact(report: dict, width: int = 80) -> str:
    """Width-aware rendering for a terminal viewer: bullets wrap at `width` columns."""
    manuscript = report.get("manuscript") or {}
    totals = manuscript.get("totals") or {}
    captions = manuscript.get("captions") or {}
    title = (report.get("book") or {}).get("title") or "(untitled)"
    lines = [f"# 产物与手稿全维度分析报告：{title}", ""]
    lines += ["## 总览", ""] + _compact_overview(report, width)
    lines += ["", "## 产物", ""] + _compact_products(report.get("products") or [], width)
    lines += ["", "## 手稿逐章内容质量", ""]
    lines += _compact_chapters(manuscript.get("chapters") or [], width)
    lines += ["", "## 图注与图例", ""]
    for name, value in _caption_values(totals, captions):
        lines += _compact_bullet(name, value, width)
    lines += ["", "## 日志与验证摘要", ""] + _compact_tail(report, width)
    return "\n".join(lines) + "\n"


def render_markdown(report: dict, width: int = 0) -> str:
    """Layered Markdown tables: overview, products, chapters, captions, logs, findings."""
    if width > 0:
        return render_compact(report, width)
    manuscript = report.get("manuscript") or {}
    totals = manuscript.get("totals") or {}
    captions = manuscript.get("captions") or {}
    lines = [
        f"# 产物与手稿全维度分析报告：{(report.get('book') or {}).get('title') or '(untitled)'}",
        "",
        "## 总览",
        "",
        *_overview_lines(report),
        "",
        "## 产物总览",
        "",
        *_product_lines(report),
        "",
        "## 手稿逐章内容质量",
        "",
        *_chapter_rows(manuscript.get("chapters") or []),
        "",
        "## 图注与图例",
        "",
        *_caption_lines(totals, captions),
        "",
        "## 日志与验证摘要",
        "",
        *_tail_lines(report),
    ]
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
    parser.add_argument(
        "--width",
        type=int,
        default=0,
        help="按终端列数输出宽度感知的竖排报告（TUI 用；0 为完整表格）",
    )
    args = parser.parse_args(argv)
    report = build_report()
    if args.json:
        print(render_json(report), end="")
    else:
        print(render_markdown(report, args.width), end="")
    return 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
