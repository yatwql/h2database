#!/usr/bin/env python3
"""Chapter term lines with concise definitions and source anchors.

A chapter's term block is a reader-facing definition list, not a pointer stub: each
line takes a concise definition and anchor from the book glossary or the chapter's own
inventory evidence. Old link-only templates are ignored because they render as a
placeholder sentence with no definition to read.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from ingest import source_model
from lib import _config, _errors, _fsutil, _mdutil

GLOSSARY_LINE_RE = re.compile(r"^- \*\*([^*]+)\*\*[：:]\s*(.+)$")
CHAPTER_TAIL_RE = re.compile(r"（第[^）]*章）\s*$")
ANCHOR_RE = re.compile(r"`?[A-Za-z0-9_./\\-]+\.[A-Za-z0-9_]+:\d+`?")
DEFAULT_TEMPLATE = "- **{term}**（第{num}章）：{definition}{anchor}（{link}）。"
DEFINITION_LIMIT = 90


def _short(text: object, limit: int = DEFINITION_LIMIT) -> str:
    value = _mdutil.clip_complete(" ".join(str(text or "").split()), limit)
    return value.rstrip("。.;；，,")


def glossary_definitions() -> dict[str, str]:
    """Term -> definition parsed from the book glossary, or {} when it is absent."""
    try:
        text = _fsutil.read_text(_config.glossary_path())
    except (_errors.ToolError, OSError):
        return {}
    out: dict[str, str] = {}
    for line in text.splitlines():
        match = GLOSSARY_LINE_RE.match(line.strip())
        if not match:
            continue
        term = match.group(1).strip()
        definition = CHAPTER_TAIL_RE.sub("", match.group(2).strip()).strip()
        if term and definition:
            out[term] = definition
    return out


def _anchor(unit: Mapping) -> str:
    rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    line = int(unit.get("line") or 0)
    if rel and line > 0:
        return f"`{rel}:{line}`"
    return f"`{rel}`" if rel else ""


def evidence_index(packages: Mapping) -> dict[str, tuple[str, str]]:
    """Term -> (definition, anchor) from package and unit evidence."""
    index: dict[str, tuple[str, str]] = {}
    for raw_pkg, raw_info in (packages or {}).items():
        info = raw_info if isinstance(raw_info, Mapping) else {}
        pkg = str(raw_pkg)
        summary = _short(info.get("summary"), 72)
        files = int(info.get("files") or 0)
        lines = int(info.get("lines") or 0)
        if not summary and (files or lines):
            summary = f"源码包，含 {files} 个文件、{lines:,} 行实现"
        if summary:
            index.setdefault(pkg, (summary, ""))
        units = list(info.get("key_classes") or []) + list(info.get("classes") or [])
        for unit in units:
            if not isinstance(unit, Mapping) or not unit.get("name"):
                continue
            name = str(unit["name"])
            anchor = _anchor(unit)
            note = _short(unit.get("summary"), 72)
            if not note:
                try:
                    note = _short(source_model.unit_responsibility(dict(unit), limit=48), 72)
                except Exception:
                    note = ""
            if note or anchor:
                index.setdefault(name, (note, anchor))
            api_lines = unit.get("api_lines")
            lines_map = dict(api_lines) if isinstance(api_lines, Mapping) else {}
            for raw_api in unit.get("api") or []:
                api = str(raw_api)
                if not api:
                    continue
                lineno = int(lines_map.get(api) or 0)
                rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
                api_anchor = f"`{rel}:{lineno}`" if rel and lineno > 0 else anchor
                index.setdefault(f"{name}.{api}", (f"`{name}` 的公开入口", api_anchor))
    return index


def _candidates(term: str) -> list[str]:
    text = str(term or "").strip()
    out = [text]
    match = re.match(r"^(.+?)（([^（）]+)）$", text)
    if match:
        out.extend([match.group(1).strip(), match.group(2).strip()])
    return [item for item in out if item]


def _resolve(
    term: str, definitions: Mapping[str, str], evidence: Mapping[str, tuple[str, str]]
) -> tuple[str, str]:
    candidates = _candidates(term)
    definition = ""
    anchor = ""
    for name in candidates:
        raw = definitions.get(name)
        if raw:
            definition = _short(raw)
            if ANCHOR_RE.search(raw) or not definition:
                anchor = ""
            else:
                note, evidence_anchor = evidence.get(name, ("", ""))
                anchor = evidence_anchor
            break
    if not definition:
        for name in candidates:
            note, evidence_anchor = evidence.get(name, ("", ""))
            if note or evidence_anchor:
                definition, anchor = _short(note), evidence_anchor
                break
    if not definition and anchor:
        definition = "源码定义的符号"
    return definition, anchor


def _link() -> str:
    try:
        terms = _config.current().language().get("terms") or {}
        title = str(terms.get("glossary_title") or "术语表")
        href = str(terms.get("glossary_link") or "back/glossary.md")
        return f"[{title}]({href})"
    except Exception:
        return "[术语表](back/glossary.md)"


def _summary_match(term: str, packages: Mapping) -> str:
    candidates = _candidates(term)
    for raw_info in (packages or {}).values():
        info = raw_info if isinstance(raw_info, Mapping) else {}
        texts = [str(info.get("summary") or "")]
        for key in ("key_classes", "classes"):
            for unit in info.get(key) or []:
                if isinstance(unit, Mapping):
                    texts.append(str(unit.get("summary") or ""))
        for candidate in candidates:
            for text in texts:
                if candidate and candidate in text:
                    return _short(text)
    return ""


def term_line(
    term: str,
    cn: int,
    *,
    packages: Mapping,
    definitions: Mapping[str, str],
    evidence: Mapping[str, tuple[str, str]],
    pattern: str = DEFAULT_TEMPLATE,
) -> str:
    """One definition-bearing term line, or '' when the evidence carries neither."""
    definition, anchor = _resolve(term, definitions, evidence)
    if not definition and not anchor:
        definition = _summary_match(term, packages)
    if not definition and not anchor:
        return ""
    anchor_text = f"，定义于 {anchor}" if anchor else ""
    template = pattern if "{definition}" in pattern else DEFAULT_TEMPLATE
    try:
        return template.format(
            term=term,
            num=cn,
            definition=definition,
            anchor=anchor_text,
            link=_link(),
        )
    except (KeyError, IndexError, ValueError):
        return DEFAULT_TEMPLATE.format(
            term=term, num=cn, definition=definition, anchor=anchor_text, link=_link()
        )


def template_pattern() -> str:
    """The configured term line only when it renders a definition."""
    try:
        pattern = str(_config.templates().get("term_line") or "")
    except Exception:
        return DEFAULT_TEMPLATE
    return pattern if "{definition}" in pattern else DEFAULT_TEMPLATE
