#!/usr/bin/env python3
"""Go analyzer: packages from `package` clauses, exported types, `import` deps."""

from __future__ import annotations

import os
import re

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
from ingest.languages._syntax import (
    ASSERT_CALL_RE,
    INVARIANT_WORDS,
    LexicalSpec,
    clip_text,
    comment_invariants,
    comment_lines,
    doc_before,
    first_quoted,
    scan,
)
from lib import _fsutil, _sourceclass

PACKAGE_RE = re.compile(r"^[ \t]*package\s+(\w+)", re.MULTILINE)
IMPORT_BLOCK_RE = re.compile(r"^[ \t]*import\s*\((.*?)\)", re.MULTILINE | re.DOTALL)
IMPORT_LINE_RE = re.compile(r'^[ \t]*import\s+(?:\w+\s+)?"([^"]+)"', re.MULTILINE)
QUOTED_RE = re.compile(r'"([^"]+)"')
# Top-level `type` declarations: struct, interface, named basic type and alias
# alike (`type pgid uint64`, `type Alias = Widget`, `type Handler func()`), plus the
# grouped `type ( ... )` form. Exported package-level `const`/`var` names are API too.
TYPE_LINE_RE = re.compile(r"^[ \t]*type[ \t]+(\w+)\b")
VALUE_LINE_RE = re.compile(r"^[ \t]*(const|var)[ \t]+(\w+)\b")
GROUP_OPEN_RE = re.compile(r"^[ \t]*(type|const|var)[ \t]*\(")
GROUP_TYPE_ENTRY_RE = re.compile(r"^[ \t]*(\w+)[ \t]+\S")
GROUP_VALUE_ENTRY_RE = re.compile(r"^[ \t]*(\w+)(?:[ \t]+[^=\n]+)?[ \t]*(?:=|$)")
FUNC_SIG_RE = re.compile(
    r"^[ \t]*func\s*(?:\(\s*(?:\w+\s+)?\*?(\w+)(?:\[[^\]]*\])?\s*\)\s*)?"
    r"(\w+)\s*(?:\[[^\]]*\])?\s*\(",
    re.MULTILINE,
)
PANIC_RE = re.compile(r"\bpanic\s*\(")
PANIC_MSG_RE = re.compile(r'panic\s*\(\s*"((?:[^"\\]|\\.)*)"')
# A returned sentinel error (`return ErrTxClosed`, `return ErrDatabaseNotOpen`): Go names
# them `Err…`, so the return names an error and its line is a failure entry.
RETURN_ERR_RE = re.compile(r"\breturn\s+([A-Z][A-Za-z0-9_]*(?:\.[A-Z][A-Za-z0-9_]*)?)")
DECLARATION_RE = re.compile(r"^\s*(?:func|def|fn|function|type|class)\b")
FUNC_DECL_RE = re.compile(
    r"^[ \t]*func[ \t]*(?:\(([^)\n]*)\)[ \t]*)?(\w+)[ \t]*(?:\[[^\]]*\][ \t]*)?\(",
    re.MULTILINE,
)
RECEIVER_TYPE_RE = re.compile(r"^(?:(\w+)[ \t]+)?\*?[ \t]*(\w+)(?:[ \t]*\[[^\]]*\])?$")
TYPE_STRUCT_RE = re.compile(r"^[ \t]*type[ \t]+(\w+)[ \t]*(?:\[[^\]]*\][ \t]*)?struct[ \t]*\{")
GROUP_STRUCT_RE = re.compile(r"^[ \t]*(\w+)[ \t]*(?:\[[^\]]*\][ \t]*)?struct[ \t]*\{")
NAMED_TYPE_RE = re.compile(
    r"^([A-Za-z_]\w*(?:[ \t]*,[ \t]*[A-Za-z_]\w*)*)[ \t]+"
    r"(\*?)([A-Za-z_]\w*)(?:[ \t]*\[[^\]]*\])?$"
)
STRUCT_FIELD_RE = NAMED_TYPE_RE
FIELD_DECL_RE = re.compile(r"^([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*)\s+(.+)$")
EMBEDDED_FIELD_RE = re.compile(r"^\*?(?:[A-Za-z_]\w*\.)?([A-Za-z_]\w*)(?:\[[^\]]*\])?$")
STRUCT_TAG_RE = re.compile(r"\s+`[^`]*`\s*$")
VAR_DECL_RE = re.compile(
    r"\bvar[ \t]+([A-Za-z_]\w*(?:[ \t]*,[ \t]*[A-Za-z_]\w*)*)[ \t]+"
    r"(\*?)([A-Za-z_]\w*)(?:[ \t]*\[[^\]]*\])?(?=[ \t]*(?:=|;|$))",
    re.MULTILINE,
)
SHORT_LITERAL_RE = re.compile(
    r"\b([A-Za-z_]\w*)[ \t]*:=[ \t]*(?:&|new[ \t]*\([ \t]*)?"
    r"([A-Za-z_]\w*)(?:[ \t]*\[[^\]]*\])?[ \t]*[{)]"
)
# `var db = &DB{...}` and `db = new(DB)` bind a receiver type the same way a short
# declaration does. Without this, every call made through such a variable (`db.mmap`,
# `db.close`) is invisible and the entry chain looks empty or stops after one hop.
ASSIGN_LITERAL_RE = re.compile(
    r"\b(?:var[ \t]+)?([A-Za-z_]\w*)[ \t]*=\s*(?:&|new[ \t]*\([ \t]*)?"
    r"([A-Za-z_]\w*)(?:[ \t]*\[[^\]]*\])?[ \t]*[{)]"
)
CALL_SELECTOR_RE = re.compile(
    r"(?<![A-Za-z0-9_.])([A-Za-z_]\w*(?:[ \t]*\.[ \t]*[A-Za-z_]\w*)*)"
    r"[ \t]*\.[ \t]*([A-Za-z_]\w*)[ \t]*\("
)
BARE_CALL_RE = re.compile(r"(?<![A-Za-z0-9_.])([A-Za-z_]\w*)[ \t]*\(")
PREDECLARED_TYPES = frozenset(
    {
        "any",
        "bool",
        "byte",
        "comparable",
        "complex64",
        "complex128",
        "error",
        "float32",
        "float64",
        "int",
        "int8",
        "int16",
        "int32",
        "int64",
        "rune",
        "string",
        "uint",
        "uint8",
        "uint16",
        "uint32",
        "uint64",
        "uintptr",
    }
)


def _exported(name: str) -> bool:
    """Go's visibility rule: an upper-case first letter is exported."""
    return bool(name) and name[0].isupper()


def _imports(text: str, comments: list[tuple[int, str, bool]]) -> list[str]:
    covered = comment_lines(text, comments)
    body = "\n".join(
        "" if number in covered else raw_line
        for number, raw_line in enumerate(text.split("\n"), start=1)
    )
    found: list[str] = []
    for block in IMPORT_BLOCK_RE.findall(body):
        found += QUOTED_RE.findall(block)
    found += IMPORT_LINE_RE.findall(body)
    return found


GO_SPEC = LexicalSpec(strings=('"', "'"), multiline=("`",))


def _facts(
    text: str, rel: str, code: str, comments: list[tuple[int, str, bool]]
) -> tuple[list[dict], list[dict]]:
    raw_lines = text.split("\n")
    failures: list[dict] = []
    for lineno, line in enumerate(code.split("\n"), start=1):
        raw = raw_lines[lineno - 1] if lineno - 1 < len(raw_lines) else line
        if PANIC_RE.search(line):
            message = PANIC_MSG_RE.search(raw)
            failures.append(
                {
                    "type": "panic",
                    "mode": "panic",
                    "reason": clip_text(message.group(1), 48) if message else first_quoted(raw),
                    "rel": rel,
                    "line": lineno,
                }
            )
            continue
        declared = DECLARATION_RE.match(raw)
        returned = RETURN_ERR_RE.search(line)
        if returned and returned.group(1).split(".")[-1].startswith("Err"):
            failures.append(
                {
                    "type": "error",
                    "mode": "error",
                    "reason": clip_text(returned.group(1), 48),
                    "rel": rel,
                    "line": lineno,
                }
            )
            continue
        assert_call = ASSERT_CALL_RE.search(line)
        if assert_call and not declared:
            after = raw[assert_call.end() - 1 :]
            message = first_quoted(after) or first_quoted(raw)
            failures.append(
                {
                    "type": str(assert_call.group(1)).lstrip("_") or "assert",
                    "mode": "assert",
                    "reason": clip_text(message, 48) if message else clip_text(raw.strip(), 48),
                    "rel": rel,
                    "line": lineno,
                }
            )
    invariants = comment_invariants(comments, rel, INVARIANT_WORDS)
    return failures, invariants


def _scan_functions(code: str) -> tuple[dict[str, dict[str, int]], list[tuple[str, int]]]:
    methods: dict[str, dict[str, int]] = {}
    package_funcs: list[tuple[str, int]] = []
    for match in FUNC_SIG_RE.finditer(code):
        lineno = code.count("\n", 0, match.start()) + 1
        receiver, fn_name = match.group(1), match.group(2)
        if receiver:
            methods.setdefault(receiver, {}).setdefault(fn_name, lineno)
        else:
            package_funcs.append((fn_name, lineno))
    return methods, package_funcs


def _scan_declarations(code: str) -> list[tuple[str, str, int]]:
    """(kind, name, line) for every package-level type/const/var declaration."""
    found: list[tuple[str, str, int]] = []
    group = ""
    group_depth = 0
    depth = 0
    for lineno, line in enumerate(code.split("\n"), start=1):
        delta = sum(line.count(ch) for ch in "([{") - sum(line.count(ch) for ch in ")]}")
        next_depth = depth + delta
        if group:
            if next_depth < group_depth:
                group = ""
            elif depth == group_depth:
                if group == "type":
                    entry = GROUP_TYPE_ENTRY_RE.match(line)
                    if entry:
                        found.append(("type", entry.group(1), lineno))
                else:
                    entry = GROUP_VALUE_ENTRY_RE.match(line)
                    if entry and _exported(entry.group(1)):
                        found.append((group, entry.group(1), lineno))
            depth = next_depth
            continue
        if depth == 0:
            opened = GROUP_OPEN_RE.match(line)
            if opened:
                group = opened.group(1)
                group_depth = next_depth
                depth = next_depth
                continue
            declared = TYPE_LINE_RE.match(line)
            if declared:
                found.append(("type", declared.group(1), lineno))
            else:
                value = VALUE_LINE_RE.match(line)
                if value and _exported(value.group(2)):
                    found.append((value.group(1), value.group(2), lineno))
        depth = next_depth
    return found


_SPAN_SCAN_LINES = 10
_TOP_DECL_RE = re.compile(r"^(?:func|type|const|var)\b")


def _span_at(code_lines: list[str], lineno: int) -> int:
    """Lines a declaration occupies from ``lineno`` to its closing brace (or one line).

    Go signatures may wrap across lines before the body's opening brace, so the
    search for that brace is bounded and stops at the next top-level declaration;
    a declaration without a body (a named type or alias) still counts one line.
    """
    start = max(0, lineno - 1)
    if start >= len(code_lines):
        return 1
    first = code_lines[start]
    # A non-func declaration without a brace on its own line (an alias, a constant,
    # a grouped entry) is one line; scanning ahead would swallow the next entry.
    if "{" not in first and not first.lstrip().startswith("func"):
        return 1
    depth = 0
    opened = False
    limit = min(len(code_lines), start + _SPAN_SCAN_LINES)
    index = start
    while index < len(code_lines):
        line = code_lines[index]
        if not opened:
            if index >= limit:
                return 1
            if index > start and _TOP_DECL_RE.match(line):
                return 1
        for col, char in enumerate(line):
            if char == "{":
                depth += 1
                opened = True
            elif char == "}":
                depth = max(0, depth - 1)
                if opened and depth == 0:
                    tail = line[col + 1 :].strip()
                    if not tail or tail.startswith("//"):
                        return index - start + 1
                    # A balanced brace pair inside a wrapped signature (e.g.
                    # `struct{...},`) is not the function body: keep looking.
                    opened = False
        index += 1
    return max(1, len(code_lines) - start) if opened else 1


BOILERPLATE_DOC_RE = re.compile(r"(?i)^(?:do not edit\b|copied from\b)")


def _doc_summary(
    text: str, comments: list[tuple[int, str, bool]], lineno: int, fallback: str
) -> str:
    """Declaration doc summary, ignoring generated-file boilerplate comments."""
    doc = doc_before(text, comments, lineno)
    if BOILERPLATE_DOC_RE.match(doc.strip()):
        doc = ""
    return first_sentence(doc) or fallback


def _go_units(
    text: str,
    code: str,
    comments: list[tuple[int, str, bool]],
    lines: int,
    summary: str,
    methods: dict[str, dict[str, int]],
    package_funcs: list[tuple[str, int]],
    path: str,
    rel: str,
) -> list[Unit]:
    base = os.path.basename(path)
    code_lines = code.split("\n")
    units: list[Unit] = []
    for kind, name, lineno in _scan_declarations(code):
        declared_lines = _span_at(code_lines, lineno)
        package_methods = methods.get(name, {})
        # Go's visibility rule applies to methods too: an unexported helper belongs to
        # the type's size but not to its public API surface.
        exported_methods = {
            method: line for method, line in package_methods.items() if _exported(method)
        }
        if kind == "type":
            # Go methods live outside the type body but belong to its surface.
            declared_lines += sum(
                _span_at(code_lines, method_line) for method_line in package_methods.values()
            )
        fields = _struct_field_rows(text, code, lineno) if kind == "type" else []
        method_summaries = {
            method: _doc_summary(text, comments, method_line, "")
            for method, method_line in exported_methods.items()
        }
        units.append(
            Unit(
                name=name,
                file=base,
                lines=max(1, declared_lines),
                public=_exported(name),
                kind=kind,
                summary=_doc_summary(text, comments, lineno, summary),
                api=sorted(exported_methods) if kind == "type" else [],
                api_lines=dict(sorted(exported_methods.items())) if kind == "type" else {},
                api_summaries=(
                    {key: value for key, value in sorted(method_summaries.items()) if value}
                    if kind == "type"
                    else {}
                ),
                method_lines=dict(sorted(package_methods.items())) if kind == "type" else {},
                fields=fields,
                rel=rel,
                line=lineno,
            )
        )
    for fn_name, lineno in package_funcs:
        if not _exported(fn_name):
            continue
        fn_summary = _doc_summary(text, comments, lineno, summary)
        units.append(
            Unit(
                name=fn_name,
                file=base,
                lines=_span_at(code_lines, lineno),
                public=True,
                kind="function",
                summary=fn_summary,
                api=[fn_name],
                api_lines={fn_name: lineno},
                api_summaries={fn_name: fn_summary} if fn_summary else {},
                rel=rel,
                line=lineno,
            )
        )
    return units


def _package_doc(text: str, code: str, comments: list[tuple[int, str, bool]]) -> str:
    """The doc comment immediately above the `package` clause, if any."""
    match = PACKAGE_RE.search(code)
    if not match:
        return ""
    lineno = code.count("\n", 0, match.start()) + 1
    return first_sentence(doc_before(text, comments, lineno))


def _matching_delim(code: str, start: int, opener: str, closer: str) -> int:
    """Index of the delimiter closing the one at ``start``, or -1."""
    depth = 0
    for index in range(start, len(code)):
        char = code[index]
        if char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if depth == 0:
                return index
    return -1


def _split_params(text: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    for char in text:
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        if char == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    return parts


def _typed_names(text: str) -> list[tuple[str, str]]:
    """``(name, type)`` bindings from a Go parameter or result list.

    Only plain or pointer named types are kept; qualified types, slices, maps,
    channels and function types have no single receiver type to prove.
    """
    bindings: list[tuple[str, str]] = []
    pending: list[str] = []
    for segment in _split_params(text):
        segment = segment.strip()
        if not segment:
            continue
        if re.fullmatch(r"[A-Za-z_]\w*", segment):
            pending.append(segment)
            continue
        match = NAMED_TYPE_RE.match(segment)
        if not match:
            pending.clear()
            continue
        names = [name.strip() for name in match.group(1).split(",")]
        names.extend(pending)
        pending.clear()
        type_name = match.group(3)
        if type_name in PREDECLARED_TYPES:
            continue
        bindings.extend((name, type_name) for name in names)
    return bindings


def _parse_struct_fields(body: str) -> dict[str, str]:
    """Direct field bindings of a struct body, ignoring nested anonymous structs."""
    fields: dict[str, str] = {}
    depth = 0
    current: list[str] = []
    statements: list[str] = []
    for char in body:
        if char == "{":
            depth += 1
        elif char == "}":
            depth = max(depth - 1, 0)
        if depth == 0 and char in "\n;":
            statements.append("".join(current))
            current = []
            continue
        current.append(char)
    if current:
        statements.append("".join(current))
    for raw in statements:
        line = raw.strip()
        if not line or "{" in line or "}" in line:
            continue
        match = STRUCT_FIELD_RE.match(line)
        if not match:
            continue
        type_name = match.group(3)
        if type_name in PREDECLARED_TYPES:
            continue
        for raw_name in match.group(1).split(","):
            name = raw_name.strip()
            if name and name != "_":
                fields.setdefault(name, type_name)
    return fields


def _record_struct(
    code: str, structs: dict[str, dict[str, str]], match: re.Match[str], offset: int
) -> None:
    name = match.group(1)
    open_index = offset + match.end() - 1
    close_index = _matching_delim(code, open_index, "{", "}")
    if close_index > open_index:
        structs.setdefault(name, _parse_struct_fields(code[open_index + 1 : close_index]))


def _struct_field_rows(text: str, code: str, lineno: int) -> list[dict]:
    """Direct field rows of a struct at ``lineno``: name, type, comment, line."""
    lines = code.split("\n")
    if not (1 <= lineno <= len(lines)):
        return []
    line_start = sum(len(line) + 1 for line in lines[: lineno - 1])
    brace = code.find("{", line_start)
    if brace < 0 or brace > line_start + len(lines[lineno - 1]):
        return []
    close = _matching_delim(code, brace, "{", "}")
    if close <= brace:
        return []
    body_code = code[brace + 1 : close]
    body_raw = text[brace + 1 : close]
    rows: list[dict] = []
    buf_code: list[str] = []
    buf_raw: list[str] = []
    depth = 0
    for offset, code_char in enumerate(body_code):
        raw_char = body_raw[offset] if offset < len(body_raw) else ""
        if code_char == "{":
            depth += 1
        elif code_char == "}":
            depth = max(0, depth - 1)
        if code_char in "\n;" and depth == 0:
            segment_code = "".join(buf_code)
            segment_raw = "".join(buf_raw)
            buf_code, buf_raw = [], []
            if segment_code.strip():
                row = _field_row(
                    text,
                    segment_raw,
                    code.count("\n", 0, brace + 1 + offset - len(segment_code)) + 1,
                )
                rows.extend(row)
            continue
        buf_code.append(code_char)
        buf_raw.append(raw_char)
    if buf_code and depth == 0 and "".join(buf_code).strip():
        rows.extend(
            _field_row(
                text,
                "".join(buf_raw),
                code.count("\n", 0, brace + 1 + len(body_code) - len(buf_code)) + 1,
            )
        )
    return rows


def _doc_above(text: str, lineno: int) -> str:
    """Standalone comment block directly above a field line."""
    lines = text.split("\n")
    parts: list[str] = []
    cursor = lineno - 2
    while cursor >= 0:
        stripped = lines[cursor].strip()
        if not stripped:
            break
        if stripped.startswith("//"):
            parts.append(stripped[2:].strip())
            cursor -= 1
            continue
        break
    return " ".join(reversed(parts))


def _field_row(text: str, raw: str, lineno: int) -> list[dict]:
    """Parse one struct field segment (raw text) into rows."""
    comment = ""
    if "//" in raw:
        raw, comment = raw.split("//", 1)
    line = STRUCT_TAG_RE.sub("", raw).strip()
    if not line or "{" in line or "}" in line:
        return []
    match = FIELD_DECL_RE.match(line)
    if match:
        names = [name.strip() for name in match.group(1).split(",")]
        type_text = match.group(2).strip()
    else:
        embedded = EMBEDDED_FIELD_RE.match(line)
        if not embedded:
            return []
        names = [embedded.group(1)]
        type_text = line
    if not comment:
        comment = _doc_above(text, lineno)
    comment = " ".join(comment.split())
    return [
        {"name": name, "type": type_text, "comment": comment, "line": lineno}
        for name in names
        if name and name != "_"
    ]


INTERFACE_START_RE = re.compile(r"^\s*(?:type\s+)?([A-Za-z_]\w*)\s+interface\s*\{")
INTERFACE_METHOD_RE = re.compile(r"^\s*([A-Z][A-Za-z0-9_]*)\s*\(")


def _scan_interfaces(code: str) -> dict[str, set[str]]:
    """Interface names -> declared method names in one file."""
    out: dict[str, set[str]] = {}
    current = ""
    depth = 0
    for line in code.split("\n"):
        if current:
            match = INTERFACE_METHOD_RE.match(line)
            if match:
                out[current].add(match.group(1))
            depth += line.count("{") - line.count("}")
            if depth <= 0:
                current = ""
            continue
        start = INTERFACE_START_RE.match(line)
        if not start:
            continue
        name = start.group(1)
        out.setdefault(name, set())
        depth = line.count("{") - line.count("}")
        if depth > 0:
            current = name
    return out


def _interface_impls(root: str, files: list[str]) -> dict[str, list[dict]]:
    """Per-package interface implementations inferred from method sets."""
    interfaces: dict[str, dict[str, set[str]]] = {}
    methods: dict[str, dict[str, set[str]]] = {}
    for path in files:
        code, _comments = scan(_fsutil.read_text_raw(path), GO_SPEC)
        package = os.path.dirname(os.path.relpath(path, root)).replace(os.sep, "/") or "root"
        for name, names in _scan_interfaces(code).items():
            interfaces.setdefault(package, {})[name] = names
        file_methods, _funcs = _scan_functions(code)
        for owner, method_rows in file_methods.items():
            methods.setdefault(package, {}).setdefault(owner, set()).update(
                row for row in method_rows if _exported(row)
            )
    out: dict[str, list[dict]] = {}
    for package, ifaces in interfaces.items():
        entries: list[dict] = []
        pkg_methods = methods.get(package, {})
        for iface, needed in sorted(ifaces.items()):
            if not needed:
                continue
            impls = sorted(
                owner for owner, have in pkg_methods.items() if owner != iface and needed <= have
            )
            if impls:
                entries.append(
                    {
                        "interface": iface,
                        "methods": sorted(needed),
                        "implementers": impls,
                    }
                )
        if entries:
            out[package] = entries
    return out


def _scan_struct_fields(code: str) -> dict[str, dict[str, str]]:
    """Field name -> type for every top-level `struct` declared in the file."""
    structs: dict[str, dict[str, str]] = {}
    offset = 0
    group = ""
    group_depth = 0
    depth = 0
    for line in code.split("\n"):
        delta = sum(line.count(ch) for ch in "([{") - sum(line.count(ch) for ch in ")]}")
        next_depth = depth + delta
        match = None
        if group:
            if next_depth < group_depth:
                group = ""
            elif depth == group_depth and group == "type":
                match = GROUP_STRUCT_RE.match(line)
            if match:
                _record_struct(code, structs, match, offset)
            depth = next_depth
            offset += len(line) + 1
            continue
        if depth == 0:
            opened = GROUP_OPEN_RE.match(line)
            if opened:
                group = opened.group(1)
                group_depth = next_depth
                depth = next_depth
                offset += len(line) + 1
                continue
            match = TYPE_STRUCT_RE.match(line)
        if match:
            _record_struct(code, structs, match, offset)
        depth = next_depth
        offset += len(line) + 1
    return structs


def _receiver(text: str) -> tuple[str | None, str | None]:
    match = RECEIVER_TYPE_RE.match(text.strip())
    if not match:
        return None, None
    return match.group(2), match.group(1)


def _body_start(code: str, cursor: int) -> tuple[int, str]:
    """Locate a function body's `{` after its parameter list, plus result names."""
    while cursor < len(code) and code[cursor] in " \t":
        cursor += 1
    if cursor < len(code) and code[cursor] == "(":
        end = _matching_delim(code, cursor, "(", ")")
        if end < 0:
            return -1, ""
        results = code[cursor + 1 : end]
        cursor = end + 1
        while cursor < len(code) and code[cursor] in " \t":
            cursor += 1
        if cursor < len(code) and code[cursor] == "{":
            return cursor, results
        return -1, results
    start = cursor
    depth = 0
    index = cursor
    while index < len(code):
        char = code[index]
        if char == "\n" and depth == 0:
            return -1, ""
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif char == "{" and depth == 0:
            before = code[start:index].rstrip()
            last = re.search(r"([A-Za-z_]\w*)$", before)
            if last and last.group(1) in ("struct", "interface"):
                close = _matching_delim(code, index, "{", "}")
                if close < 0:
                    return -1, ""
                results = code[start : close + 1].strip()
                index = close + 1
                while index < len(code) and code[index] in " \t":
                    index += 1
                if index < len(code) and code[index] == "{":
                    return index, results
                return -1, results
            return index, code[start:index].strip()
        index += 1
    return -1, ""


def _bind(env: dict[str, str | None], name: str, type_name: str) -> None:
    if not name or type_name in PREDECLARED_TYPES:
        return
    if name in env:
        if env[name] != type_name:
            env[name] = None
    else:
        env[name] = type_name


def _resolve_chain(
    env: dict[str, str | None], fields: dict[str, dict[str, str]], chain: str
) -> str | None:
    parts = chain.split(".")
    current = env.get(parts[0])
    if not current:
        return None
    for field in parts[1:]:
        current = fields.get(current, {}).get(field)
        if not current:
            return None
    return current


def _body_calls(
    code: str,
    body_start: int,
    body_end: int,
    env: dict[str, str | None],
    fields: dict[str, dict[str, str]],
    receiver_type: str | None,
    entry: str,
    entry_line: int,
    rel: str,
    declared_funcs: set[str] | None = None,
) -> list[dict]:
    rows: list[dict] = []
    body_line = code.count("\n", 0, body_start) + 1
    for offset, line in enumerate(code[body_start + 1 : body_end].split("\n")):
        lineno = body_line + offset
        for var_match in VAR_DECL_RE.finditer(line):
            type_name = var_match.group(3)
            for raw_name in var_match.group(1).split(","):
                _bind(env, raw_name.strip(), type_name)
        for short_match in SHORT_LITERAL_RE.finditer(line):
            _bind(env, short_match.group(1), short_match.group(2))
        for assign_match in ASSIGN_LITERAL_RE.finditer(line):
            _bind(env, assign_match.group(1), assign_match.group(2))
        for call in CALL_SELECTOR_RE.finditer(line):
            chain = re.sub(r"[ \t]+", "", call.group(1))
            target = _resolve_chain(env, fields, chain)
            if target is None:
                continue
            # A same-receiver call is a real hop inside the type (`Tx.Commit` ->
            # `Tx.write`); only direct self-recursion adds no chain information.
            if target == receiver_type and call.group(2) == entry:
                continue
            rows.append(
                {
                    "entry": entry,
                    "entry_line": entry_line,
                    "call": f"{target}.{call.group(2)}",
                    "line": lineno,
                    "rel": rel,
                }
            )
        if declared_funcs:
            for call in BARE_CALL_RE.finditer(line):
                name = call.group(1)
                if name in declared_funcs and name != entry:
                    rows.append(
                        {
                            "entry": entry,
                            "entry_line": entry_line,
                            "call": name,
                            "line": lineno,
                            "rel": rel,
                        }
                    )
    return rows


def _go_calls(
    code: str,
    rel: str,
    declared_funcs: set[str] | None = None,
    extra_fields: dict[str, dict[str, str]] | None = None,
) -> list[dict]:
    """Call rows whose selector receiver type is proved in this file.

    A receiver variable, typed parameter/result, typed var or struct field can
    name a type; package selectors (`fmt.Sprint`) and unresolved selectors stay
    out. Same-receiver calls are recorded because they are hops inside a type; a
    call to a declared package-level function is recorded by name so the shared
    resolver can follow private/static helpers.
    """
    fields = {name: dict(rows) for name, rows in (extra_fields or {}).items()}
    fields.update(_scan_struct_fields(code))
    rows: list[dict] = []
    pos = 0
    while True:
        match = FUNC_DECL_RE.search(code, pos)
        if not match:
            break
        receiver_type, receiver_name = _receiver(match.group(1) or "")
        entry = match.group(2)
        entry_line = code.count("\n", 0, match.start()) + 1
        params_start = match.end() - 1
        params_end = _matching_delim(code, params_start, "(", ")")
        body_start, results = _body_start(code, params_end + 1) if params_end >= 0 else (-1, "")
        body_end = _matching_delim(code, body_start, "{", "}") if body_start >= 0 else -1
        if body_end < 0:
            pos = match.end()
            continue
        env: dict[str, str | None] = {}
        if receiver_name and receiver_type:
            _bind(env, receiver_name, receiver_type)
        for name, type_name in _typed_names(code[params_start + 1 : params_end]):
            _bind(env, name, type_name)
        for name, type_name in _typed_names(results):
            _bind(env, name, type_name)
        rows.extend(
            _body_calls(
                code,
                body_start,
                body_end,
                env,
                fields,
                receiver_type,
                entry,
                entry_line,
                rel,
                declared_funcs,
            )
        )
        pos = body_end + 1
    return rows


class GoAnalyzer(Analyzer):
    """Digest a Go tree (one package per directory, exported units are public).

    Go calls are recorded only where a receiver, typed parameter/var or struct
    field in the file proves the receiver's type; package selectors such as
    `fmt.Sprint` stay out.
    """

    name = "go"
    suffixes = (".go",)
    invariant_words = INVARIANT_WORDS

    def tree_context(self, root: str) -> object:
        """Struct field types gathered across the package's files.

        Go methods live in separate files from the structs whose fields they read
        (`Tx.db.freelist.free` crosses tx.go -> db.go -> freelist.go). One tree-wide
        field index lets the same call extractor prove those nested receivers.
        """
        fields: dict[str, dict[str, str]] = {}
        funcs: dict[str, set[str]] = {}
        production_files: list[str] = []
        for path in self.discover(root):
            rel_from_root = os.path.relpath(path, root).replace(os.sep, "/")
            if _sourceclass.is_test_filename(rel_from_root) or _sourceclass.is_nonproduction_path(
                rel_from_root
            ):
                continue
            production_files.append(path)
            text = _fsutil.read_text_raw(path)
            code, _comments = scan(text, GO_SPEC)
            for name, rows in _scan_struct_fields(code).items():
                fields.setdefault(name, {}).update(rows)
            _methods, package_funcs = _scan_functions(code)
            package = self.package_of(root, path)
            funcs.setdefault(package, set()).update(name for name, _line in package_funcs)
        return {
            "fields": fields,
            "funcs": funcs,
            "interface_impls": _interface_impls(root, production_files),
        }

    def adapt(self, root: str, path: str, fragment: Module, context: object) -> Module:
        """Re-run call extraction with the tree-wide field/function index."""
        if not isinstance(context, dict):
            return fragment
        text = _fsutil.read_text_raw(path)
        code, _comments = scan(text, GO_SPEC)
        _methods, package_funcs = _scan_functions(code)
        rel = os.path.relpath(path)
        package = self.package_of(root, path) or fragment.package
        declared = set((context.get("funcs") or {}).get(package) or set()) | {
            name for name, _line in package_funcs
        }
        fragment.calls = _go_calls(code, rel, declared, extra_fields=context.get("fields") or {})
        fragment.interface_impls = (context.get("interface_impls") or {}).get(package, [])
        return fragment

    def package_of(self, root: str, path: str) -> str:
        text = _fsutil.read_text_raw(path)
        code, _comments = scan(text, GO_SPEC)
        match = PACKAGE_RE.search(code)
        if match:
            directory = os.path.dirname(os.path.relpath(path, root)).replace(os.sep, "/")
            return f"{match.group(1)}" if not directory else f"{directory}"
        rel = os.path.dirname(os.path.relpath(path, root))
        return rel.replace(os.sep, "/") or "root"

    def parse(self, path: str) -> Module:
        text = _fsutil.read_text_raw(path)
        lines = max(1, len(text.splitlines()))
        code, comments = scan(text, GO_SPEC)
        summary = _package_doc(text, code, comments)
        methods, package_funcs = _scan_functions(code)
        rel = os.path.relpath(path)
        declarations = [
            {"owner": receiver, "name": name, "rel": rel, "line": line}
            for receiver, names in methods.items()
            for name, line in names.items()
        ] + [{"owner": "", "name": name, "rel": rel, "line": line} for name, line in package_funcs]
        declared_funcs = {name for name, _line in package_funcs}
        units = _go_units(text, code, comments, lines, summary, methods, package_funcs, path, rel)
        deps: dict[str, int] = {}
        # Imports of a `_test.go` file belong to the test build, not to the
        # production package's dependency graph (for example `testing`).
        if not os.path.basename(path).endswith("_test.go"):
            for target in _imports(text, comments):
                deps[target] = deps.get(target, 0) + 1
        failures, invariants = _facts(text, rel, code, comments)
        return Module(
            package=self.package_of("", path),
            path=os.path.dirname(os.path.relpath(path)).replace(os.sep, "/"),
            summary=summary,
            lines=lines,
            depends_on=deps,
            units=units,
            failures=failures,
            invariants=invariants,
            calls=_go_calls(code, rel, declared_funcs),
            declarations=declarations,
        )
