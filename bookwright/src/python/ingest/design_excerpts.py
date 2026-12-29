"""Bounded source-excerpt helpers shared by design_sections and chapter renderers.

Splitting these helpers out keeps `design_sections.py` under the file-length limit
and caps oversized method bodies at a readable opening span (default 16 lines) so
entry/CLI chapters keep a balanced narrative-to-code ratio without dropping anchors.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from lib import _config, _excerpt, _fsutil

DEFAULT_MAX_EXCERPT_LINES = 16
_BLOCK_HEADER_RE = re.compile(r"^(?://+|#+)\s*([^\s:]+:\d+(?:-\d+)?)\s*$")
_DECL_RE = re.compile(
    r"\b(?:func|fn|def|class|interface|struct|type)\s+"
    r"(?:\([^)]*\)\s*)?(?:[A-Za-z_]\w*\s+)?([A-Za-z_]\w*)\s*[({:]"
)


def excerpt_limit() -> int:
    """How many source excerpts one narrative section may carry."""
    return max(0, int((_config.POLICY.get("generation") or {}).get("max_section_excerpts", 1) or 0))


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
    declaration = str(unit.get("declaration_anchor") or "")
    if declaration:
        _rel, sep, tail = declaration.rpartition(":")
        if sep and tail.isdigit() and int(tail) > 0:
            return int(tail)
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


def _capped_cut(rel: str, start: int, capped_end: int, end: int) -> int:
    """Cut at ``capped_end``, backing up to close every nested block opened in the span.

    Extending to the outer closing brace would swallow the whole function and defeat the
    cap; stopping at the last line whose brace depth returns to the declaration baseline
    keeps the snippet bounded without leaving an inner block open.
    """
    if rel.endswith(".py"):
        return capped_end
    try:
        path = _excerpt.locate(rel)
        raw = _fsutil.read_lines(path)
    except (FileNotFoundError, OSError):
        return capped_end
    lines = raw[start - 1 : end]
    span_len = min(len(lines), capped_end - start + 1)
    depth = 0
    baseline: int | None = None
    last_safe = 1
    for index in range(span_len):
        code = _excerpt._strip_code_line(lines[index])
        if baseline is None and "{" in code:
            depth += code.count("{") - code.count("}")
            baseline = depth
            last_safe = index + 1
            continue
        depth += code.count("{") - code.count("}")
        if baseline is not None and depth <= baseline:
            last_safe = index + 1
    if baseline is None or depth <= baseline:
        return capped_end
    return start + last_safe - 1 if last_safe > 1 else capped_end


def capped_block(rel: str, line: int, *, max_lines: int | None = None) -> str:
    """Complete method block when short; otherwise a capped span with a named omission."""
    cap = excerpt_max_lines() if max_lines is None else max(6, int(max_lines))
    span = _excerpt.complete_span(rel, line)
    if span is not None:
        start, end = span
        if end - start + 1 <= cap:
            return _excerpt.complete_block(rel, line)
        capped_end = _capped_cut(rel, start, min(end, start + cap - 1), end)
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


def excerpt_origin(unit: Mapping, block: list[str] | tuple[str, ...]) -> str:
    """Lead-in sentence naming whether the excerpt is the type's declaration or a method."""
    subject = block_subject([str(line) for line in block])
    name = str(unit.get("name") or "")
    where = f"`{subject}` 处" if subject and subject != name else "定义处"
    return f"`{name}` 的{where}如下："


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


def _show_lead(ctx: Mapping | None) -> bool:
    """Whether this excerpt subsection is the first to print the shared lead line."""
    if not isinstance(ctx, dict):
        return True
    if ctx.get("_excerpt_lead_seen"):
        return False
    ctx["_excerpt_lead_seen"] = True
    return True


def _label(unit: Mapping) -> str:
    return str(unit.get("declaration_anchor") or unit.get("anchor") or unit.get("name") or "")


def block_label(block: list[str], fallback: str = "") -> str:
    """The coordinate a rendered excerpt block actually covers, parsed from its fence head."""
    for line in block[:2]:
        match = _BLOCK_HEADER_RE.match(str(line).strip())
        if match:
            return match.group(1)
    return fallback


def block_identity(block: list[str] | tuple[str, ...] | str) -> str:
    """Symbol identity of a rendered excerpt, independent of its capped line span.

    The citation header names one exact span, so a capped and an uncapped rendering of
    the same declaration looked like two excerpts. Keying on the file plus the
    declaration line keeps one fence per symbol across lead, unit and mechanism paths.
    """
    lines = block.splitlines() if isinstance(block, str) else [str(line) for line in block]
    rel = ""
    for line in lines[:3]:
        match = _BLOCK_HEADER_RE.match(line.strip())
        if match:
            rel = match.group(1).split(":", 1)[0]
            break
    for line in lines[1:]:
        stripped = line.strip()
        if not stripped or stripped.startswith(("```", "//", "#", "/*", "*")):
            continue
        return f"{rel}|{stripped}" if rel else stripped
    return block_label(lines)


def block_subject(block: list[str]) -> str:
    """The first declaration name inside a rendered excerpt block, when determinable."""
    for line in block[1:]:
        stripped = str(line).strip()
        if not stripped or stripped.startswith(("```", "//", "#")):
            continue
        match = _DECL_RE.search(stripped)
        if match:
            return match.group(1)
    return ""


def _is_forwarding_shell(block: list[str]) -> bool:
    """A block whose body is a single `return call(...)` line, i.e. a forwarding wrapper."""
    code = [
        line.strip()
        for line in block
        if line.strip()
        and not line.strip().startswith(("```", "//", "#", "/*", "*"))
        and not line.strip().endswith(("{", "}"))
    ]
    if not 1 <= len(code) <= 4:
        return False
    body = " ".join(code)
    if any(word in body for word in ("if ", "for ", "switch ", "select ")):
        return False
    return "return " in body and "(" in body


def _is_substantial_excerpt(block: list[str]) -> bool:
    """A single-line type alias or a forwarding wrapper adds little to a design section."""
    code = [
        line.strip()
        for line in block
        if line.strip() and not line.strip().startswith(("```", "//", "#", "/*", "*"))
    ]
    if not code:
        return False
    if len(code) == 1 and code[0].startswith(("type ", "const ")):
        return False
    return not _is_forwarding_shell(block)


def _preferred_blocks(units: list[Mapping]) -> list[tuple[Mapping, list[str]]]:
    """Blocks for the candidate units, dropping forwarding shells when a real body exists."""
    candidates = []
    for unit in units:
        block = excerpt_block(unit)
        if block and _is_substantial_excerpt(block):
            candidates.append((unit, block))
    substantial = [pair for pair in candidates if not _is_forwarding_shell(pair[1])]
    return substantial or candidates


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
    first = True
    for unit, block in _preferred_blocks(units):
        if len([row for row in out if row.startswith("```")]) // 2 >= limit:
            break
        bkey = block_identity(block)
        if seen is not None and bkey in seen:
            continue
        if seen is not None and bkey:
            seen.add(bkey)
        if not out:
            out += [subheading_fn(cn, number, index, "narrative_excerpt_subhead", "源码摘录"), ""]
            if intro:
                out += [intro, ""]
        label = block_label(block, _label(unit))
        if first and _show_lead(ctx):
            out += [_excerpt_lead(label), ""]
        else:
            out += [f"**`{label}`**", ""]
        first = False
        out += [*block, ""]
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
    first = True
    candidates: list[dict] = []
    for item in evidence.get("mechanisms") or []:
        if not isinstance(item, Mapping):
            continue
        anchor = str(item.get("entry_anchor") or "")
        call = str(item.get("entry") or "")
        if anchor and call and str(item.get("entry_body") or "").strip():
            candidates.append({"anchor": anchor, "call": call, "entry": True})
        for row in item.get("excerpts") or []:
            if isinstance(row, Mapping):
                candidates.append(
                    {
                        "anchor": str(row.get("anchor") or ""),
                        "call": str(row.get("call") or ""),
                        "entry": False,
                    }
                )
    for row in candidates:
        if len([line for line in out if line.startswith("```")]) // 2 >= limit:
            break
        anchor = row["anchor"]
        call = row["call"]
        rel, sep, lineno = anchor.rpartition(":")
        if not (sep and rel and lineno.isdigit()):
            continue
        if row.get("entry"):
            block = capped_block(rel, int(lineno))
        else:
            block = _excerpt.complete_block(rel, int(lineno))
            cap = excerpt_max_lines() + 2
            if block and len(block.splitlines()) > cap:
                block = ""
            elif not block:
                block = capped_block(rel, int(lineno))
        if not block:
            continue
        lines_block = block.splitlines()
        if not _is_substantial_excerpt(lines_block):
            continue
        bkey = block_identity(lines_block)
        if seen is not None and bkey in seen:
            continue
        if seen is not None and bkey:
            seen.add(bkey)
        if not out:
            out += [
                subheading_fn(cn, number, index, "narrative_excerpt_subhead", "源码摘录"),
                "",
            ]
        span = block_label(lines_block, anchor)
        label = f"{call}（{span}）" if call else span
        if first and _show_lead(ctx):
            out += [_excerpt_lead(label), ""]
        else:
            out += [f"**`{label}`**", ""]
        first = False
        out += [*lines_block, ""]
    return out


def excerpt_subsections(
    cn: int,
    number: int,
    start: int,
    evidence: Mapping,
    *,
    subheading_fn,
    ctx: Mapping | None = None,
) -> list[str]:
    """Unit excerpts then mechanism excerpts, numbering only the emitted subsections."""
    out = excerpt_lines(
        cn,
        number,
        start,
        list(evidence.get("units") or []),
        subheading_fn=subheading_fn,
        ctx=ctx,
    )
    next_no = start + (1 if out else 0)
    mechanism_subheading = subheading_fn
    if out:

        def mechanism_subheading(c, n, i, _key, _default):
            return subheading_fn(c, n, i, "narrative_mechanism_excerpt_subhead", "机制源码摘录")

    out += mechanism_excerpt_lines(
        cn, number, next_no, evidence, subheading_fn=mechanism_subheading, ctx=ctx
    )
    return out
