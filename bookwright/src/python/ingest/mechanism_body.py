#!/usr/bin/env python3
"""Method-body analysis shared by mechanism dossiers and fact rendering.

`mechanism_dossier` resolves call paths; this module owns the line-level reading of
one method body: state assignments with their complete right-hand side (and an explicit
total when a caller caps the list), conditional calls, and the failure branches that
pair a failing return with the cleanup/recovery calls executed before it. Every row
derives from the supplied source body; no rule names a repository, a package or a
specific method.
"""

from __future__ import annotations

import re

from ingest.languages._syntax import ASSERT_CALL_RE
from lib._prose_rules import TYPE_CONVERSION_NAMES

CALL_ORDER_RE = re.compile(r"(?<![\w.])([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+)\s*\(")
BARE_CALL_RE = re.compile(r"(?<![\w.])([A-Za-z_]\w*)\s*\(")
CALL_NOISE = frozenset({"time.Now", "time.Since", "os.Open", "strings.Join", "fmt.Errorf"})
# Language builtins and control keywords: conditional branches may call named helpers
# and callbacks (`fn()`), but a bare `append(`/`len(`/`if (` is not a call step.
BARE_CALL_NOISE = frozenset(
    {
        "append",
        "assert",
        "await",
        "bool",
        "cap",
        "catch",
        "close",
        "const",
        "copy",
        "def",
        "delete",
        "dict",
        "elif",
        "else",
        "enumerate",
        "except",
        "float",
        "for",
        "func",
        "getattr",
        "hasattr",
        "if",
        "int",
        "isinstance",
        "lambda",
        "len",
        "list",
        "make",
        "max",
        "min",
        "new",
        "open",
        "panic",
        "print",
        "println",
        "range",
        "recover",
        "return",
        "select",
        "set",
        "setattr",
        "sizeof",
        "str",
        "super",
        "switch",
        "tuple",
        "type",
        "typeof",
        "while",
        "with",
        "yield",
        "zip",
    }
)
STATE_WRITE_RE = re.compile(
    r"(?<![\w.])(\*\s*[A-Za-z_]\w*(?:(?:\.|->)[A-Za-z_]\w*|\[[^\]]+\])*"
    r"|[A-Za-z_]\w*(?:(?:\.|->)[A-Za-z_]\w*|\[[^\]]+\])+)"
    r"\s*(?:(?<![=!<>:])([+\-*/|&%^]?=(?![=>])|\+\+|--))"
)
RETURN_RE = re.compile(r"(?:^|[{};])\s*return\b\s*([^;}\n]*)")
RETURN_CONSTANTS = frozenset({"nil", "null", "none", "true", "false"})
STATE_CALL_RE = re.compile(
    r"(?<![\w.])(append|delete|clear|close|free)\s*\(\s*"
    r"([A-Za-z_]\w*(?:(?:\.|->)[A-Za-z_]\w*|\[[^\]]+\])+)"
)
FAILURE_RE = re.compile(r"\b(?:return\s+[^;\n]*(?:err|error|false)|panic|raise|throw)", re.I)
CONTROL_HEAD_RE = re.compile(r"^(else\s+if|else|if|switch|for|while)\b")
PY_CONTROL_RE = re.compile(r"^(if|elif|else|for|while|try|except|with)\b(.*):")


def clean_source_lines(text: str) -> list[str]:
    def _clip_literal(match: re.Match[str]) -> str:
        quote = match.group(0)[0]
        body = match.group(1)
        return quote + (body[:27] + "…" if len(body) > 28 else body) + quote

    lines = []
    for line in str(text).splitlines():
        line = line.split("//", 1)[0]
        line = re.sub(r'"((?:[^"\\\n]|\\.)*)"', _clip_literal, line)
        line = re.sub(r"'((?:[^'\\\n]|\\.)*)'", _clip_literal, line)
        line = re.sub(r"`([^`\n]*)`", _clip_literal, line)
        lines.append(line)
    return lines


def commentless_lines(text: str) -> list[str]:
    """Source lines with line comments removed but string literals kept intact."""
    return [line.split("//", 1)[0] for line in str(text).splitlines()]


def signature_line(text: str) -> str:
    """The declaration line of a method body, without leading comments or body brace."""
    parts: list[str] = []
    for raw in str(text or "").splitlines():
        stripped = raw.strip()
        if not stripped:
            continue
        if not parts and stripped.startswith(("//", "#", "/*", "*")):
            continue
        parts.append(stripped)
        if "{" in stripped:
            return " ".join(parts).split("{", 1)[0].strip()
        if stripped.endswith(":") or len(parts) >= 3:
            break
    return " ".join(parts).strip()


def bound_roots(lines: list[str], header: str, params: list[str]) -> set[str]:
    """Receiver, parameter and local names a dotted field read can be rooted at."""
    bound = set(params) | {"self", "this"}
    receiver = re.search(r"\bfunc\s*\(([^)]*)\)", header)
    if receiver:
        for part in receiver.group(1).split(","):
            name = re.split(r"[:\s]", part.strip().lstrip("*&"), maxsplit=1)[0].strip()
            if re.fullmatch(r"[A-Za-z_]\w*", name):
                bound.add(name)
    body = "\n".join(lines)
    for match in re.finditer(
        r"(?<![\w.])([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*)\s*(?::=|=)(?!=)",
        body,
    ):
        for name in re.split(r",", match.group(1)):
            token = name.strip()
            if token:
                bound.add(token)
    for match in re.finditer(r"\b(?:var|const)\s+([A-Za-z_]\w*)", body):
        bound.add(match.group(1))
    return bound


def _paren_depth(segment: str, position: int) -> int:
    depth = 0
    for char in segment[:position]:
        if char == "(":
            depth += 1
        elif char == ")" and depth:
            depth -= 1
    return depth


def call_expression(segment: str, name: str) -> str:
    """The call as written: callee plus its balanced argument list when present."""
    text = str(segment or "")
    callee = str(name or "")
    if not text or not callee:
        return callee
    match = re.search(rf"(?<![\w.]){re.escape(callee)}\s*\(", text)
    if not match:
        return callee
    start = match.start()
    open_pos = text.find("(", match.end() - 1)
    if open_pos < 0:
        return callee
    depth = 0
    for index in range(open_pos, len(text)):
        char = text[index]
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return text[start : index + 1].strip()
    return text[start:].strip()


def call_matches(segment: str, *, allow_bare: bool = False) -> list[tuple[str, bool]]:
    """(name, evaluated_in_arguments) call matches in one source segment."""
    candidates: list[tuple[int, str]] = [
        (match.start(), match.group(1)) for match in CALL_ORDER_RE.finditer(segment)
    ]
    if allow_bare:
        candidates += [
            (match.start(), match.group(1))
            for match in BARE_CALL_RE.finditer(segment)
            if match.group(1) not in BARE_CALL_NOISE
        ]
    matches: list[tuple[str, bool]] = []
    seen: set[str] = set()
    for position, name in sorted(candidates):
        if name in CALL_NOISE or name in TYPE_CONVERSION_NAMES or name in seen:
            continue
        seen.add(name)
        matches.append((name, _paren_depth(segment, position) > 0))
    return matches


def calls_in(segment: str, out: list[str], limit: int, *, allow_bare: bool = False) -> None:
    for name, _in_arguments in call_matches(segment, allow_bare=allow_bare):
        if name in out:
            continue
        out.append(name)
        if len(out) >= limit:
            return


def offset_anchor(anchor: object, offset: int) -> str:
    """Move a declaration anchor forward by ``offset`` lines, or '' when not derivable."""
    rel, sep, line = str(anchor or "").rpartition(":")
    if not sep or not rel or not line.isdigit():
        return ""
    return f"{rel}:{max(1, int(line) + max(0, int(offset)))}"


def state_changes_rows(text: str, *, limit: int = 8) -> tuple[list[dict], int]:
    """Field/container writes in source order, plus the complete write count.

    The returned rows stop at ``limit`` while the second value keeps counting unique
    writes past the cap, so a renderer can state how many facts it did not list
    instead of silently shortening the state model.
    """
    if not text:
        return [], 0
    out: list[dict] = []
    seen: set[tuple[str, str]] = set()
    total = 0
    for lineno, line in enumerate(clean_source_lines(text)):
        assigned_targets: set[str] = set()
        for match in STATE_WRITE_RE.finditer(line):
            target, op = re.sub(r"\s+", "", match.group(1)), match.group(2)
            assigned_targets.add(target)
            tail = line[match.end() :].strip().rstrip(";")
            key = (target, op)
            if key in seen:
                continue
            seen.add(key)
            total += 1
            if len(out) >= limit:
                continue
            item = {"target": target, "operator": op, "line": lineno}
            if tail and op not in ("++", "--"):
                # The assignment's entire right-hand side is the fact a model needs;
                # clipping it at a fixed width would drop the terminating call or value.
                item["value"] = tail
            out.append(item)
        for match in STATE_CALL_RE.finditer(line):
            target, call = match.group(2), match.group(1)
            if target in assigned_targets:
                # The call is the assignment's right-hand side, not a second write.
                continue
            key = (target, call)
            if key in seen:
                continue
            seen.add(key)
            total += 1
            if len(out) >= limit:
                continue
            expression = line[match.start() :].strip().rstrip(";")
            out.append(
                {
                    "target": target,
                    "operator": call + "()",
                    "value": expression,
                    "line": lineno,
                }
            )
    return out, total


def return_rows(text: str, anchor: object = "", *, limit: int = 4) -> list[dict]:
    """Non-constant return expressions in source order for one method body.

    Expression-bodied getters and predicates carry no call/state-write/condition row;
    their concrete fact is the returned expression, with its line offset so the
    narrative can still cite the declaration source.
    """
    if not text:
        return []
    rows: list[dict] = []
    for index, line in enumerate(clean_source_lines(text)):
        for match in RETURN_RE.finditer(line):
            expression = match.group(1).strip().rstrip(";").strip()
            if not expression or expression.lower() in RETURN_CONSTANTS:
                continue
            row = {"line": index, "expression": expression}
            if anchor:
                row["anchor"] = offset_anchor(anchor, index)
            rows.append(row)
            if len(rows) >= max(1, int(limit)):
                return rows
    return rows


def state_changes_lines(text: str, *, limit: int = 8) -> list[dict]:
    """Capped state-write rows with line/value detail (no total)."""
    return state_changes_rows(text, limit=limit)[0]


def state_changes(text: str, *, limit: int = 8) -> list[dict]:
    """Field/container writes observed in one method body, in source order.

    Only dotted/indexed targets count as state: local-variable declarations are not
    state facts, and equality checks are excluded by the operator lookbehind.
    """
    return [
        {"target": row["target"], "operator": row["operator"]}
        for row in state_changes_rows(text, limit=limit)[0]
    ]


def _call_entries(line_index: int, code_line: str) -> list[dict]:
    names: list[str] = []
    calls_in(code_line, names, 32)
    return [
        {"call": name, "line": line_index, "expression": call_expression(code_line, name)}
        for name in names
    ]


def _failure_row(
    index: int,
    text: str,
    condition: str,
    calls: list[dict],
    anchor: object,
    condition_index: int | None = None,
) -> dict:
    recovery: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for call in calls:
        name = str(call.get("call") or "")
        line = int(call.get("line") or 0)
        key = (name, line)
        if not name or key in seen:
            continue
        seen.add(key)
        entry = {"call": name, "line": line, "anchor": offset_anchor(anchor, line)}
        expression = str(call.get("expression") or "")
        if expression and expression != name:
            entry["expression"] = expression
        recovery.append(entry)
    row = {
        "line": index,
        "anchor": offset_anchor(anchor, index),
        "text": text,
    }
    if condition:
        row["condition"] = condition
        if condition_index is not None:
            row["condition_line"] = condition_index
            row["condition_anchor"] = offset_anchor(anchor, condition_index)
    if recovery:
        row["recovery"] = recovery
    return row


def _header_condition(stripped: str) -> tuple[str, str]:
    match = CONTROL_HEAD_RE.match(stripped)
    if not match:
        return "", ""
    keyword = match.group(1)
    header = stripped[match.end() :].split("{", 1)[0].strip()
    if keyword in ("if", "else if", "switch"):
        _init, sep, condition = header.rpartition(";")
        return keyword, (condition.strip() if sep else header) or keyword
    return keyword, header or keyword


def _failure_rows_braced(lines: list[str], raw_lines: list[str], anchor: object) -> list[dict]:
    rows: list[dict] = []
    stack: list[dict] = []
    depth = 0
    for index, (code_line, raw_line) in enumerate(zip(lines, raw_lines, strict=False)):
        stripped = code_line.strip()
        if not stripped:
            continue
        leading = len(stripped) - len(stripped.lstrip("}"))
        if leading:
            depth = max(0, depth - leading)
            while stack and stack[-1]["open_depth"] > depth:
                stack.pop()
            stripped = stripped.lstrip("}").lstrip()
            if not stripped:
                continue
        if CONTROL_HEAD_RE.match(stripped):
            _keyword, condition = _header_condition(stripped)
            brace = stripped.find("{")
            body_code = stripped[brace + 1 :] if brace >= 0 else ""
            close = body_code.rfind("}")
            if close >= 0:
                body_code = body_code[:close]
            frame = {
                "open_depth": depth + 1,
                "condition": condition,
                "calls": [],
                "line": index,
            }
            body_calls = _call_entries(index, body_code) if body_code.strip() else []
            if FAILURE_RE.search(raw_line) and brace >= 0:
                raw_body = raw_line.split("{", 1)[-1]
                raw_body = raw_body.rsplit("}", 1)[0]
                rows.append(
                    _failure_row(
                        index,
                        raw_body.strip() or raw_line.strip(),
                        condition,
                        [*frame["calls"], *body_calls],
                        anchor,
                        index,
                    )
                )
            elif brace < 0 and FAILURE_RE.search(raw_line):
                recovery = list(stack[-1]["calls"]) if stack else []
                rows.append(
                    _failure_row(
                        index,
                        raw_line.strip(),
                        condition,
                        recovery,
                        anchor,
                        stack[-1].get("line") if stack else None,
                    )
                )
            frame["calls"].extend(body_calls)
            if brace >= 0:
                stack.append(frame)
            depth += stripped.count("{") - stripped.count("}")
            while stack and stack[-1]["open_depth"] > depth:
                stack.pop()
            continue
        calls = _call_entries(index, stripped)
        condition = stack[-1]["condition"] if stack else ""
        assert_failure = bool(ASSERT_CALL_RE.search(code_line))
        if FAILURE_RE.search(raw_line) or assert_failure:
            recovery = list(stack[-1]["calls"]) if stack else []
            if not stripped.lstrip().lower().startswith(("return", "panic", "raise", "throw")):
                recovery.extend(calls)
            rows.append(
                _failure_row(
                    index,
                    raw_line.strip(),
                    condition,
                    recovery,
                    anchor,
                    stack[-1].get("line") if stack else None,
                )
            )
            if stack:
                stack[-1]["calls"].extend(calls)
        elif stack:
            stack[-1]["calls"].extend(calls)
        depth += stripped.count("{") - stripped.count("}")
        while stack and stack[-1]["open_depth"] > depth:
            stack.pop()
    return rows


def _failure_rows_python(lines: list[str], raw_lines: list[str], anchor: object) -> list[dict]:
    rows: list[dict] = []
    stack: list[dict] = []
    def_indent: int | None = None
    for index, (code_line, raw_line) in enumerate(zip(lines, raw_lines, strict=False)):
        if not code_line.strip():
            continue
        indent = len(code_line) - len(code_line.lstrip(" \t"))
        if def_indent is None:
            if re.match(r"^\s*(?:async\s+)?def\b", code_line):
                def_indent = indent
            continue
        if indent <= def_indent:
            break
        while stack and stack[-1]["indent"] >= indent:
            stack.pop()
        stripped = code_line.strip()
        match = PY_CONTROL_RE.match(stripped)
        if match:
            condition = match.group(2).strip() or match.group(1)
            _header, _sep, body = stripped.partition(":")
            body_calls = _call_entries(index, body) if body.strip() else []
            frame = {"indent": indent, "condition": condition, "calls": [], "line": index}
            if FAILURE_RE.search(body or ""):
                rows.append(_failure_row(index, body.strip(), condition, body_calls, anchor, index))
            frame["calls"].extend(body_calls)
            stack.append(frame)
            continue
        calls = _call_entries(index, stripped)
        condition = stack[-1]["condition"] if stack else ""
        assert_failure = bool(ASSERT_CALL_RE.search(code_line))
        if FAILURE_RE.search(raw_line) or assert_failure:
            recovery = list(stack[-1]["calls"]) if stack else []
            if not stripped.lower().startswith(("return", "raise", "throw")):
                recovery.extend(calls)
            rows.append(
                _failure_row(
                    index,
                    raw_line.strip(),
                    condition,
                    recovery,
                    anchor,
                    stack[-1].get("line") if stack else None,
                )
            )
            if stack:
                stack[-1]["calls"].extend(calls)
        elif stack:
            stack[-1]["calls"].extend(calls)
    return rows


def step_label(step: dict, *, anchor: bool = True) -> str:
    """A symbol step with its declaration anchor and any distinct call-site anchor."""
    call = str(step.get("call") or "")
    text = f"`{call}`"
    symbol_anchor = str(step.get("anchor") or "") if anchor else ""
    call_anchor = str(step.get("call_anchor") or "")
    if symbol_anchor:
        text += f"（`{symbol_anchor}`"
        if call_anchor and call_anchor != symbol_anchor:
            text += f"，调用点 `{call_anchor}`"
        text += "）"
    return text


def failure_rows(text: str, anchor: object = "") -> list[dict]:
    """Failure returns/panics with their enclosing condition and recovery calls.

    Each row pairs a failing statement with every cleanup call in its branch before
    the return, so a narrative can state per-branch recovery instead of collapsing all
    branches into the first one.
    """
    lines = clean_source_lines(text)
    raw_lines = commentless_lines(text)
    if not lines:
        return []
    first = next((line.strip() for line in lines if line.strip()), "")
    python_like = bool(re.match(r"^(?:async\s+)?def\b", first)) or (
        first.endswith(":") and not any("{" in line or "}" in line for line in lines)
    )
    if python_like:
        return _failure_rows_python(lines, raw_lines, anchor)
    return _failure_rows_braced(lines, raw_lines, anchor)
