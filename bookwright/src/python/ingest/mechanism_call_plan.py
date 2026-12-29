#!/usr/bin/env python3
"""Method-body call plan and branch-site analysis for mechanism dossiers.

Splits one method body into ordered main calls, conditional/failure calls and their
control conditions, and maps recorded conditions to the calls they actually gate.
Braced and indentation-based bodies share the same classification contract.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping

from ingest import mechanism_body

_clean_source_lines = mechanism_body.clean_source_lines
_call_matches = mechanism_body.call_matches
CONTROL_RE = re.compile(r"^(?:else\s+if|else|if|switch|for|while)\b")


def _call_plan_python(
    lines: list[str],
    limit: int,
    record: Callable[..., None],
    loops: list[dict],
) -> list[dict]:
    """Indentation-aware main/conditional call rows for a Python-like method body."""
    conditions: list[dict] = []
    def_index = next(
        (index for index, line in enumerate(lines) if re.match(r"^\s*(?:async\s+)?def\b", line)),
        None,
    )
    if def_index is None:
        return conditions
    def_indent = len(lines[def_index]) - len(lines[def_index].lstrip(" \t"))
    base_indent: int | None = None
    stack: list[tuple[int, str, bool]] = []
    control = re.compile(r"^(?:if|elif|else|for|while|try|except|with)\b")
    for lineno in range(def_index + 1, len(lines)):
        line = lines[lineno]
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" \t"))
        if base_indent is None:
            if indent <= def_indent:
                break
            base_indent = indent
        if indent < base_indent:
            break
        stack = [(level, cond, is_loop) for level, cond, is_loop in stack if level < indent]
        stripped = line.strip()
        match = control.match(stripped)
        if match:
            header, _sep, tail = stripped.partition(":")
            keyword = match.group(0)
            condition = (
                re.sub(r"^(?:if|elif|else|for|while|try|except|with)\b", "", header).strip()
                or keyword
            )
            is_loop = keyword in ("for", "while")
            if is_loop:
                loops.append({"line": lineno, "condition": condition, "keyword": keyword})
            else:
                conditions.append({"line": lineno, "condition": condition, "keyword": keyword})
            record(header, "conditional", lineno, condition, loop=is_loop)
            if tail.strip():
                record(tail.strip(), "conditional", lineno, condition, loop=is_loop)
            stack.append((indent, condition, is_loop))
            continue
        active_condition = stack[-1][1] if stack else ""
        active_loop = stack[-1][2] if stack else False
        bucket = "conditional" if (stack or indent > base_indent) else "main"
        record(
            stripped,
            bucket,
            lineno,
            active_condition if bucket == "conditional" else "",
            loop=active_loop,
        )
    return conditions


def _advance_pending(
    pending: str,
    pending_row: dict | None,
    rest: str,
    lineno: int,
    depth: int,
    base_depth: int,
    active: list,
    record,
) -> tuple[str, dict | None, int]:
    is_loop = bool(pending_row and pending_row.get("keyword") in ("for", "while"))
    if rest.count("{"):
        cont, _sep, body = rest.partition("{")
        condition = " ".join(p for p in (pending, cont.strip()) if p)
        if pending_row is not None:
            pending_row["condition"] = condition
        record(cont, "conditional", lineno, condition=condition, loop=is_loop)
        if body:
            record(body, "conditional", lineno, condition=condition, loop=is_loop)
        depth += rest.count("{") - rest.count("}")
        if depth > base_depth:
            active.append((depth, condition, is_loop))
        return "", None, depth
    condition = " ".join(p for p in (pending, rest.strip()) if p)
    if pending_row is not None:
        pending_row["condition"] = condition
    record(rest, "conditional", lineno, condition=condition, loop=is_loop)
    return ("", None, depth) if rest.rstrip().endswith(";") else (condition, pending_row, depth)


def _advance_control(
    head: str,
    rest: str,
    lineno: int,
    depth: int,
    base_depth: int,
    active: list,
    conditions: list,
    loops: list,
    record,
) -> tuple[str, dict | None, int]:
    m = re.match(r"^(else\s+if|else|if|switch|for|while)\b", head)
    kw = (m.group(1) if m else head.split(None, 1)[0]).strip()
    header, opens_brace, body = rest.partition("{")
    raw = re.sub(r"^(?:else\s+if|else|if|switch|for|while)\b", "", header.strip()).strip()
    is_loop = kw in ("for", "while")
    cond = f"{kw} {raw}".strip() if is_loop else (raw or kw)
    if kw in ("if", "else if", "switch"):
        init_p, semi, cond_p = raw.rpartition(";")
        if semi:
            record(init_p, "main", lineno)
            cond = cond_p.strip() or kw
        record(cond, "conditional", lineno, condition=cond)
    else:
        record(raw, "conditional", lineno, condition=cond, loop=is_loop)
    crow = {"line": lineno, "condition": cond, "keyword": kw} if cond else None
    if crow:
        if is_loop:
            loops.append(crow)
        else:
            conditions.append(crow)
    if opens_brace:
        if body:
            record(body, "conditional", lineno, condition=cond, loop=is_loop)
        depth += rest.count("{") - rest.count("}")
        if depth > base_depth and cond:
            active.append((depth, cond, is_loop))
        return "", None, depth
    return ("", None, depth) if rest.rstrip().endswith(";") else (cond, crow, depth)


def _scan_braced_call_plan(
    lines: list[str], conditions: list[dict], loops: list[dict], record
) -> None:
    depth = 0
    base_depth = 0
    inner = False
    in_header = False
    active: list[tuple[int, str, bool]] = []
    pending = ""
    pending_row: dict | None = None
    for lineno, line in enumerate(lines):
        if not line.strip():
            continue
        index = 0
        while index < len(line) and line[index] in " \t}":
            if line[index] == "}":
                depth = max(base_depth - 1 if inner else 0, depth - 1)
            index += 1
        active = [entry for entry in active if entry[0] <= depth]
        rest = line[index:]
        head = rest.strip()
        if not inner:
            if not in_header:
                in_header = True
            opens = rest.count("{")
            if opens:
                depth += opens - rest.count("}")
                base_depth = depth
                inner = True
            continue
        top = depth <= base_depth
        if pending:
            pending, pending_row, depth = _advance_pending(
                pending, pending_row, rest, lineno, depth, base_depth, active, record
            )
            continue
        if CONTROL_RE.match(head) and (top or any(entry[2] for entry in active)):
            pending, pending_row, depth = _advance_control(
                head, rest, lineno, depth, base_depth, active, conditions, loops, record
            )
            continue
        current = active[-1][1] if active else ""
        active_loop = active[-1][2] if active else False
        bucket = "main" if top else "conditional"
        if head.startswith("defer "):
            # Deferred cleanup runs when the frame returns, not at the statement's
            # position; keep it out of the sequential main call order.
            bucket = "deferred"
        record(
            rest,
            bucket,
            lineno,
            condition=current if bucket == "conditional" else "",
            loop=active_loop,
        )
        depth += rest.count("{") - rest.count("}")


def call_plan_steps(text: str, *, limit: int = 8) -> dict:
    """Method-body calls with their line offset and control context.

    Calls evaluated on the top-level statement path (including an ``if``/``switch``
    initializer before the condition) are main steps. Calls inside a condition, a loop
    header or any nested block are conditional/failure steps and carry the condition
    text that gates them; mutually exclusive branches are never flattened into a linear
    main sequence. Braced (Go/Java/C/Rust) and indentation (Python) bodies share the
    same classification contract.
    """
    main: list[dict] = []
    conditional: list[dict] = []
    deferred: list[dict] = []
    conditions: list[dict] = []
    loops: list[dict] = []
    if not text:
        return {
            "main": main,
            "conditional": conditional,
            "deferred": deferred,
            "conditions": conditions,
            "loops": loops,
        }
    lines = _clean_source_lines(text)
    seen: dict[str, set] = {"main": set(), "conditional": set(), "deferred": set()}

    def record(
        segment: str, bucket: str, lineno: int, condition: str = "", loop: bool = False
    ) -> None:
        rows = {"main": main, "conditional": conditional, "deferred": deferred}[bucket]
        for name, in_arguments in _call_matches(segment, allow_bare=bucket == "conditional"):
            # Top-level calls read as one ordered main sequence, so repeating a call
            # name there adds noise. Conditional and deferred calls are tied to a
            # source line and condition; the same call on six failure branches is six
            # branches and must stay six rows.
            key = (
                name
                if bucket == "main"
                else (name, lineno, condition if bucket == "conditional" else "")
            )
            if key in seen[bucket]:
                continue
            seen[bucket].add(key)
            row = {"call": name, "line": lineno, "phase": bucket}
            expression = mechanism_body.call_expression(segment, name)
            if expression and expression != name:
                row["expression"] = expression
            if condition:
                row["condition"] = condition
            if loop:
                row["loop"] = True
            if in_arguments:
                row["argument"] = True
            rows.append(row)
            if len(rows) >= max(1, int(limit)) * 2:
                break

    first = next((line.strip() for line in lines if line.strip()), "")
    python_like = bool(re.match(r"^(?:async\s+)?def\b", first)) or (
        first.endswith(":") and not any("{" in line or "}" in line for line in lines)
    )
    if python_like:
        conditions.extend(_call_plan_python(lines, limit, record, loops))
        return {
            "main": main,
            "conditional": conditional,
            "deferred": deferred,
            "conditions": conditions,
            "loops": loops,
        }

    _scan_braced_call_plan(lines, conditions, loops, record)
    return {
        "main": main,
        "conditional": conditional,
        "deferred": deferred,
        "conditions": conditions,
        "loops": loops,
    }


def call_plan(text: str, *, limit: int = 8) -> dict[str, list[str]]:
    """Method-body calls split by control context: main vs conditional/failure.

    Only calls evaluated on the top-level statement path (including an ``if``
    initializer before the branch) are main calls. Calls inside any nested block —
    error handlers such as ``tx.rollback`` or StrictMode-only checks — are collected
    separately and never rendered as linear main-path steps.
    """
    steps = call_plan_steps(text, limit=limit)
    return {
        "main": [row["call"] for row in steps["main"]],
        "conditional": [row["call"] for row in steps["conditional"]],
    }


def _line_int(value: object, default: int = -1) -> int:
    try:
        return int(str(value)) if value is not None and str(value).strip() else default
    except (TypeError, ValueError):
        return default


def _is_loop_condition(value: object) -> bool:
    return bool(re.match(r"^(?:for|while)\b", str(value or "").strip()))


def branch_sites(analysis: Mapping) -> tuple[list[dict], list[dict]]:
    """Condition sites with the calls each branch actually gates.

    A call row belongs to a condition site only when it carries that condition text (and
    is at or after the site's header line); calls in a callback or another nested block
    without a condition stay in the second list and are never attached to an earlier
    guard. Failure rows contribute their recovery call site and any nested condition site
    the top-level scan could not see (`if err != nil` inside an outer `if`).
    """
    loop_conditions = {
        " ".join(str(row.get("condition") or "").split())
        for row in analysis.get("loops") or []
        if isinstance(row, Mapping) and str(row.get("condition") or "").strip()
    }
    conditions = [
        dict(row)
        for row in analysis.get("conditions") or []
        if isinstance(row, Mapping) and str(row.get("condition") or "").strip()
    ]
    conditions = [
        row
        for row in conditions
        if not re.match(r"^(?:for|while)\b", str(row.get("condition") or "").strip())
    ]
    known = {_line_int(row.get("line")) for row in conditions}
    for row in analysis.get("errors") or []:
        if not isinstance(row, Mapping):
            continue
        condition = " ".join(str(row.get("condition") or "").split())
        if not condition or _is_loop_condition(condition):
            continue
        line = _line_int(row.get("condition_line"))
        if line in known:
            continue
        conditions.append(
            {
                "line": line,
                "condition": condition,
                "anchor": str(row.get("condition_anchor") or ""),
            }
        )
        known.add(line)
    conditions.sort(key=lambda row: (int(row.get("line") or -1), str(row.get("anchor") or "")))
    sites: list[dict] = []
    for row in conditions:
        condition = " ".join(str(row.get("condition") or "").split())
        if _is_loop_condition(condition):
            continue
        sites.append(
            {
                "line": int(row.get("line") or -1),
                "condition": condition,
                "anchor": str(row.get("anchor") or ""),
                "calls": [],
            }
        )

    def site_for(condition: str, line: int) -> dict:
        eligible = [
            site for site in sites if site["condition"] == condition and site["line"] <= line
        ]
        if eligible:
            return max(eligible, key=lambda site: site["line"])
        site = {
            "line": line,
            "condition": condition,
            "anchor": "",
            "calls": [],
        }
        sites.append(site)
        sites.sort(key=lambda row: (row["line"], row["anchor"]))
        return site

    def add_call(site: dict, call: str, anchor: str, expression: str = "") -> None:
        if not call:
            return
        if not anchor:
            candidate = next(
                (
                    row
                    for row in analysis.get("conditional") or []
                    if isinstance(row, Mapping)
                    and str(row.get("call") or "") == call
                    and str(row.get("condition") or "").strip() == site["condition"]
                ),
                {},
            )
            anchor = str(candidate.get("anchor") or "")
            expression = expression or str(candidate.get("expression") or "")
        if any(
            existing["call"] == call and existing["anchor"] == anchor for existing in site["calls"]
        ):
            return
        item = {"call": call, "anchor": anchor}
        if expression and expression != call:
            item["expression"] = expression
        site["calls"].append(item)

    recovery_anchors = {
        str(recovery.get("anchor") or "")
        for error in analysis.get("errors") or []
        if isinstance(error, Mapping)
        for recovery in error.get("recovery") or []
        if isinstance(recovery, Mapping) and str(recovery.get("anchor") or "")
    }
    nested: list[dict] = []
    for row in analysis.get("conditional") or []:
        if not isinstance(row, Mapping):
            continue
        call = str(row.get("call") or "").strip()
        if not call:
            continue
        condition = " ".join(str(row.get("condition") or "").split())
        line = int(row.get("line") or -1)
        if row.get("loop") or condition in loop_conditions:
            continue
        if not condition:
            nested.append(dict(row))
            continue
        if str(row.get("anchor") or "") in recovery_anchors:
            # The failure row carries the nested condition that actually gates this
            # recovery call; the outer block condition is only the surrounding branch.
            continue
        site = site_for(condition, line)
        add_call(site, call, str(row.get("anchor") or ""), str(row.get("expression") or ""))
    for row in analysis.get("errors") or []:
        if not isinstance(row, Mapping):
            continue
        condition = " ".join(str(row.get("condition") or "").split())
        if not condition or _is_loop_condition(condition):
            continue
        line = _line_int(row.get("condition_line"))
        if line < 0:
            line = _line_int(row.get("line"))
        site = site_for(condition, line)
        if not site["anchor"]:
            site["anchor"] = str(row.get("condition_anchor") or "")
        effect = " ".join(str(row.get("text") or "").split()).rstrip(";")
        if (
            effect
            and not site.get("returns")
            and re.match(r"^(return|panic|raise|throw)\b", effect)
        ):
            site["returns"] = effect
        for recovery in row.get("recovery") or []:
            if not isinstance(recovery, Mapping):
                continue
            add_call(
                site,
                str(recovery.get("call") or ""),
                str(recovery.get("anchor") or ""),
                str(recovery.get("expression") or ""),
            )
    sites.sort(key=lambda row: (row["line"], row["anchor"]))
    return sites, nested


def _comment_span(raw_lines: list[str], line_index: int, lookback: int = 5) -> tuple[str, int]:
    """The nearest comment block above a call line, plus the first comment's line index."""
    picked: list[str] = []
    first = -1
    cursor = line_index - 1
    steps = 0
    while cursor >= 0 and steps <= lookback:
        stripped = raw_lines[cursor].strip()
        if stripped.startswith("//"):
            content = stripped[2:].strip()
            if content:
                picked.append(content)
                first = cursor
            cursor -= 1
            steps += 1
            continue
        if not stripped:
            if picked:
                break
            cursor -= 1
            steps += 1
            continue
        if picked:
            break
        cursor -= 1
        steps += 1
    if not picked:
        return "", -1
    return " ".join(reversed(picked)), first


def _comment_note(raw_lines: list[str], line_index: int, lookback: int = 5) -> str:
    """The nearest comment block above a call line, for source-grounded rationale."""
    return _comment_span(raw_lines, line_index, lookback)[0]


def call_order(text: str, *, limit: int = 8) -> list[str]:
    """Backward-compatible main-path call order (conditional branches excluded)."""
    return call_plan(text, limit=limit)["main"]
