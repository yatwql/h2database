"""Bounded source-excerpt helpers shared by design_sections and chapter renderers.

Splitting these helpers out keeps `design_sections.py` under the file-length limit
and caps oversized method bodies at a readable opening span (default 24 lines) so
entry/CLI chapters keep a balanced narrative-to-code ratio without dropping anchors.
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from lib import _config, _excerpt

DEFAULT_MAX_EXCERPT_LINES = 16


def excerpt_limit() -> int:
    """How many source excerpts one narrative section may carry."""
    return max(0, int((_config.POLICY.get("generation") or {}).get("max_section_excerpts", 3) or 0))


def excerpt_max_lines() -> int:
    """Maximum lines emitted per generated method/unit excerpt fence."""
    raw = (_config.POLICY.get("generation") or {}).get("max_excerpt_lines")
    if raw is None:
        return DEFAULT_MAX_EXCERPT_LINES
    return max(6, int(raw))


def _norm_rel(value: object) -> str:
    return str(value or "").replace("\\", "/")


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _primary_line(unit: Mapping) -> int:
    for key in ("line", "start_line", "declaration_line"):
        val = _int(unit.get(key))
        if val > 0:
            return val
    api_lines = dict(unit.get("api_lines") or {})
    for val in api_lines.values():
        lineno = _int(val)
        if lineno > 0:
            return lineno
    return 0


def excerpt_key(unit: Mapping) -> str:
    """Stable deduplication key for a unit excerpt."""
    return (
        str(unit.get("anchor") or "")
        or str(unit.get("rel") or unit.get("file") or "")
        or str(unit.get("name") or "")
        or ""
    )


def capped_block(rel: str, line: int, *, max_lines: int | None = None) -> str:
    """Complete method block when short; otherwise a capped span with a named omission."""
    cap = excerpt_max_lines() if max_lines is None else max(6, int(max_lines))
    span = _excerpt.complete_span(rel, line)
    if span is not None:
        start, end = span
        if end - start + 1 <= cap:
            return _excerpt.complete_block(rel, line)
        capped_end = min(end, start + cap - 1)
        block = _excerpt.block(rel, start, capped_end)
        omitted = end - capped_end
        if not block or omitted <= 0:
            return block
        language = _excerpt.lang_of(rel)
        mark = _excerpt.COMMENT_PREFIX.get(language, "//")
        marker = f"{mark} ... 省略：其余 {omitted} 行未展示（完整块 {rel}:{start}-{end}）"
        lines = block.splitlines()
        if lines and lines[-1].strip().startswith("```"):
            lines.insert(-1, marker)
            return "\n".join(lines)
        return block
    return _excerpt.complete_block(rel, line)


def excerpt_block(unit: Mapping) -> list[str]:
    """A source-verified excerpt: capped complete method first, then legacy span fallback."""
    rel = _norm_rel(unit.get("rel") or unit.get("file"))
    if not rel:
        return []
    line = _primary_line(unit)
    if line > 0:
        complete = capped_block(rel, line)
        if isinstance(complete, str) and complete:
            return complete.splitlines()
    api_lines = unit.get("api_lines") if isinstance(unit.get("api_lines"), Mapping) else {}
    lines = [_int(value) for value in api_lines.values()] if api_lines else []
    lines = [value for value in lines if value > 0]
    if not lines:
        lines = [line] if line > 0 else []
    if not lines:
        return []
    complete = capped_block(rel, min(lines))
    return complete.splitlines() if complete else []


def _excerpt_lead(label: str) -> str:
    lead = str(
        _config.templates().get("narrative_excerpt_lead")
        or "以下摘录对应 `{label}`，用于核对实现与职责摘要是否一致："
    )
    return lead.format(label=label)


def excerpt_lines(
    cn: int,
    number: int,
    index: int,
    units: list,
    *,
    subheading_fn,
    intro: str = "",
    ctx: Mapping | None = None,
) -> list[str]:
    """A numbered source-excerpt subsection: one capped fence per unique source span."""
    out: list[str] = []
    seen = ctx.setdefault("_excerpt_seen", set()) if isinstance(ctx, dict) else None
    limit = excerpt_limit()
    for unit in units:
        if len([row for row in out if row.startswith("```")]) // 2 >= limit:
            break
        block = excerpt_block(unit)
        if not block:
            continue
        bkey = block[1].strip() if len(block) > 1 else block[0].strip()
        if seen is not None and bkey in seen:
            continue
        if seen is not None and bkey:
            seen.add(bkey)
        if not out:
            out += [subheading_fn(cn, number, index, "narrative_excerpt_subhead", "源码摘录"), ""]
            if intro:
                out += [intro, ""]
        label = unit.get("anchor") or unit.get("name") or ""
        out += [_excerpt_lead(str(label)), "", *block, ""]
    return out


def mechanism_excerpt_lines(
    cn: int,
    number: int,
    index: int,
    evidence: Mapping,
    *,
    subheading_fn,
    ctx: Mapping | None = None,
) -> list[str]:
    """Unique capped method excerpts for the chapter's mechanism dossiers."""
    limit = excerpt_limit()
    if limit <= 0:
        return []
    seen = ctx.setdefault("_excerpt_seen", set()) if isinstance(ctx, dict) else None
    out: list[str] = []
    for item in evidence.get("mechanisms") or []:
        for row in item.get("excerpts") or []:
            if len([line for line in out if line.startswith("```")]) // 2 >= limit:
                break
            anchor = str(row.get("anchor") or "")
            call = str(row.get("call") or "")
            rel, sep, lineno = anchor.rpartition(":")
            if not (sep and rel and lineno.isdigit()):
                continue
            block = capped_block(rel, int(lineno))
            if not block:
                continue
            lines_block = block.splitlines()
            bkey = lines_block[1].strip() if len(lines_block) > 1 else lines_block[0].strip()
            if seen is not None and bkey in seen:
                continue
            if seen is not None and bkey:
                seen.add(bkey)
            if not out:
                out += [
                    subheading_fn(cn, number, index, "narrative_excerpt_subhead", "源码摘录"),
                    "",
                ]
            label = f"{call}（{anchor}）" if call else anchor
            out += [_excerpt_lead(label), "", *lines_block, ""]
    return out


def rel_basename(rel: str) -> str:
    return os.path.basename(rel)
