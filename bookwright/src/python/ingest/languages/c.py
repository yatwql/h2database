#!/usr/bin/env python3
"""C analyzer: packages from directories, units from headers, quoted includes.

C has no package declaration, so the package is the directory the file lives in
(relative to the analyzed root, `.`-joined). A header and its same-named `.c`
share one package by construction. Visibility is C's own rule, spelled out:
what the headers declare is public, and a `.c` function definition with external
linkage (not `static`) is exported while static helpers and `.c`-only types stay
private. Top-level function definitions become `function` units alongside types,
and every unit's `lines` is its declaration span, not the whole file.

Only quoted includes (`#include "x.h"`) become dependencies; angle-bracket
includes name system headers and are dropped. Include targets are resolved
relative to the including file first, then relative to the root, so a project
that keeps `include/` beside `src/` still resolves both ways.
"""

from __future__ import annotations

import bisect
import os
import re

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
from ingest.languages._syntax import (
    INVARIANT_LIMIT,
    INVARIANT_WORDS,
    LexicalSpec,
    clip_text,
    comment_invariants,
    doc_before,
    scan,
)
from lib import _fsutil, _sourceclass

INCLUDE_RE = re.compile(r'^\s*#\s*include\s+"([^"]+)"', re.MULTILINE)
MACRO_DEFINE_RE = re.compile(r"^\s*#\s*define\s+([A-Za-z_]\w*)\s*\(", re.MULTILINE)
# `struct Foo {`, `union Bar {`, `enum Baz {` — the definition, not typedef aliases.
TAGGED_TYPE_RE = re.compile(r"^[ \t]*(struct|union|enum)\s+(\w+)\s*\{", re.MULTILINE)
# `typedef struct {...} Foo;` / `typedef enum {...} Bar;` — the alias is the name.
TYPEDEF_ALIAS_RE = re.compile(
    r"^[ \t]*typedef\b(?:[^;{}]*\{[^}]*\})?[^;{}]*?\b(\w+)\s*;", re.MULTILINE | re.DOTALL
)
# A function prototype: `int foo(const char *bar);` — ends with `;`, has a `(`.
PROTOTYPE_RE = re.compile(
    r"^[ \t]*(?!typedef\b|return\b|if\b|for\b|while\b|switch\b|else\b|sizeof\b)"
    r"(?:[A-Za-z_]\w*[\s\*]+)+([A-Za-z_]\w*)\s*\(([^;{)]*)\)\s*;",
    re.MULTILINE,
)
KIND_BY_TAG = {"struct": "struct", "union": "union", "enum": "enum"}
CONTROL_WORDS = frozenset({"if", "for", "while", "switch", "else", "do", "return", "sizeof"})
FAILURE_RE = re.compile(r"\b(abort|exit)\s*\(")
ASSERT_RE = re.compile(r"\bassert\s*\((.*)\)\s*;")


def _doc_summary(text: str, comments: list[tuple[int, str, bool]], code: str) -> str:
    """First sentence of the file's leading comment block, if it has one.

    A comment that appears after code (inside a type, next to a macro, above a
    function) documents that declaration, not the file; taking the first block
    comment anywhere would attribute an enum value's comment to the package.
    """
    first_code = next(
        (lineno for lineno, line in enumerate(code.split("\n"), start=1) if line.strip()),
        1 << 30,
    )
    for lineno, body, _is_block in comments:
        if lineno >= first_code:
            break
        summary = first_sentence(body)
        if summary:
            return summary
    return ""


def _brace_span(code_lines: list[str], start_line: int) -> int:
    """Lines from ``start_line`` through the matching closing brace (inclusive)."""
    depth = 0
    opened = False
    for index in range(start_line - 1, len(code_lines)):
        for char in code_lines[index]:
            if char == "{":
                depth += 1
                opened = True
            elif char == "}":
                depth -= 1
                if opened and depth == 0:
                    return max(1, index - (start_line - 1) + 1)
    return 1


def _semicolon_span(code_lines: list[str], start_line: int) -> int:
    """Lines from ``start_line`` through the top-level `;` ending the declaration."""
    depth = 0
    for index in range(start_line - 1, len(code_lines)):
        for char in code_lines[index]:
            if char in "{(":
                depth += 1
            elif char in "})":
                depth = max(0, depth - 1)
            elif char == ";" and depth == 0:
                return max(1, index - (start_line - 1) + 1)
    return 1


def _strip_preprocessor(code: str) -> str:
    """Blank preprocessor lines (with continuations), keeping line positions."""
    out: list[str] = []
    continued = False
    for line in code.split("\n"):
        if continued or line.lstrip().startswith("#"):
            continued = line.rstrip().endswith("\\")
            out.append(" " * len(line))
        else:
            out.append(line)
    return "\n".join(out)


def _function_definitions(code: str) -> list[tuple[str, int, bool, int, int, int]]:
    """`(name, start_line, is_static, span, body_start, body_end)` per C body.

    The character offsets bound only the function body, so a call scanner sees
    calls that wrap over lines and never mistakes the declaration header for one.
    """
    clean = _strip_preprocessor(code)
    results: list[tuple[str, int, bool, int, int, int]] = []
    depth = 0
    header: list[str] = []
    start_line = 0
    body_start_line = 0
    body_open = 0
    current: tuple[str, bool] | None = None
    lineno = 1
    for index, char in enumerate(clean):
        if char == "\n":
            lineno += 1
        if depth > 0:
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0 and current is not None:
                    name, is_static = current
                    results.append(
                        (
                            name,
                            body_start_line,
                            is_static,
                            lineno - body_start_line + 1,
                            body_open,
                            index + 1,
                        )
                    )
                    current = None
            continue
        if char == "{":
            text = " ".join("".join(header).split())
            header = []
            depth = 1
            name = _function_name(text)
            if name:
                current = (name, bool(re.match(r"^static\b", text)))
                body_start_line = start_line
                body_open = index + 1
            continue
        if char in ";}":
            header = []
            start_line = 0
            continue
        if not char.isspace() and not header:
            start_line = lineno
        if header or not char.isspace():
            header.append(char)
    return results


CALL_RE = re.compile(r"(?<![.\w>])([A-Za-z_]\w*)\s*\(")
EXTRA_CONTROL_WORDS = CONTROL_WORDS | {"defined", "_Static_assert", "offsetof", "assert"}


def _function_calls(code: str, rel: str) -> list[dict]:
    """Calls observed inside each top-level function body, with entry/line frames."""
    clean = _strip_preprocessor(code)
    starts = [0]
    for index, char in enumerate(clean):
        if char == "\n":
            starts.append(index + 1)
    rows: list[dict] = []
    seen: set[tuple[str, int, str]] = set()
    macros = set(MACRO_DEFINE_RE.findall(code))
    for name, start, _is_static, _span, body_open, body_end in _function_definitions(clean):
        for match in CALL_RE.finditer(clean, body_open, body_end):
            callee = match.group(1)
            if callee in EXTRA_CONTROL_WORDS or callee in macros or callee == name:
                continue
            lineno = bisect.bisect_right(starts, match.start())
            key = (name, lineno, callee)
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "entry": name,
                    "entry_line": start,
                    "call": callee,
                    "line": lineno,
                    "rel": rel,
                }
            )
    return rows


def _function_declarations(code: str, rel: str) -> list[dict]:
    """Every function definition/prototype in one C file for cross-file resolution."""
    rows: list[dict] = []
    seen: set[str] = set()
    for name, start, _is_static, _span, _body_open, _body_end in _function_definitions(code):
        if name not in seen:
            seen.add(name)
            rows.append({"owner": "", "name": name, "rel": rel, "line": start})
    for name, line in _prototypes(code).items():
        if name not in seen:
            seen.add(name)
            rows.append({"owner": "", "name": name, "rel": rel, "line": line})
    return rows


def _function_name(header: str) -> str:
    """The name of a top-level function definition from its header text."""
    if not header or "(" not in header or not header.endswith(")"):
        return ""
    if header.startswith("typedef ") or "=" in header:
        return ""
    head = header.split("(", 1)[0]
    match = re.search(r"([A-Za-z_]\w*)\s*$", head)
    name = match.group(1) if match else ""
    return "" if not name or name in CONTROL_WORDS else name


def _type_names(text: str) -> list[tuple[str, str, int]]:
    """(name, kind, line) for every type the file defines, in source order."""
    found: list[tuple[str, str, int]] = []
    seen: set[str] = set()
    for match in TAGGED_TYPE_RE.finditer(text):
        tag, name = match.group(1), match.group(2)
        if name not in seen:
            seen.add(name)
            line = text.count("\n", 0, match.start()) + 1
            found.append((name, KIND_BY_TAG.get(tag, "struct"), line))
    for match in TYPEDEF_ALIAS_RE.finditer(text):
        name = match.group(1)
        if name not in seen and name not in ("struct", "union", "enum"):
            seen.add(name)
            line = text.count("\n", 0, match.start()) + 1
            found.append((name, "typedef", line))
    return found


def _prototypes(text: str) -> dict[str, int]:
    """Declared function name → 1-based line of its prototype (may span lines)."""
    out: dict[str, int] = {}
    pending: list[str] = []
    start_line = 0
    for lineno, line in enumerate(text.split("\n"), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not pending:
            start_line = lineno
        pending.append(stripped)
        if ";" not in stripped:
            if len(pending) > 6:
                pending = []
            continue
        match = PROTOTYPE_RE.match(" ".join(pending))
        if match:
            out.setdefault(match.group(1), start_line)
        pending = []
    return out


def _prototype_units(
    text: str,
    comments: list[tuple[int, str, bool]],
    code: str,
    path: str,
    rel: str,
    summary: str,
) -> list[Unit]:
    """Header function prototypes as units with their own declaration docs.

    A header that declares only prototypes keeps its single file-level unit:
    the header names the API module, as before. When the same header also
    declares types, each prototype becomes a unit so its own comment stays with
    the function instead of only appearing in a type's API list.
    """
    if not path.endswith(".h") or not _type_names(code):
        return []
    base = os.path.basename(path)
    code_lines = code.split("\n")
    return [
        Unit(
            name=name,
            file=base,
            lines=_semicolon_span(code_lines, lineno),
            public=True,
            kind="function",
            summary=first_sentence(doc_before(text, comments, lineno)) or summary,
            api=[name],
            api_lines={name: lineno},
            rel=rel,
            line=lineno,
        )
        for name, lineno in _prototypes(code).items()
    ]


C_SPEC = LexicalSpec(strings=('"', "'"), line_continuation=True)
C_COMMENT_SPEC = LexicalSpec(strings=(), line_continuation=True)


def _facts(text: str, rel: str) -> tuple[list[dict], list[dict]]:
    """Failure exits and rule statements for one C file."""
    code, comments = scan(text, C_SPEC)
    failures: list[dict] = []
    invariants: list[dict] = []
    for lineno, line in enumerate(code.split("\n"), start=1):
        failure = FAILURE_RE.search(line)
        if failure:
            failures.append(
                {
                    "type": failure.group(1),
                    "mode": "error",
                    "reason": "",
                    "rel": rel,
                    "line": lineno,
                }
            )
        assert_row = ASSERT_RE.search(line)
        if assert_row:
            invariants.append(
                {
                    "kind": "assert",
                    "text": clip_text(assert_row.group(1).strip(), INVARIANT_LIMIT),
                    "rel": rel,
                    "line": lineno,
                }
            )
    invariants.extend(comment_invariants(comments, rel, INVARIANT_WORDS))
    invariants.sort(key=lambda row: row["line"])
    return failures, invariants


class CAnalyzer(Analyzer):
    """Digest a C tree (one package per directory, header declarations public)."""

    name = "c"
    suffixes = (".c", ".h")
    invariant_words = INVARIANT_WORDS

    def header_surface(self, root: str) -> dict[str, tuple[set[str], dict[str, int]]]:
        """Per package: the names its headers declare, and their prototype lines.

        Public in C means "the header says so": a `.c` may define helpers the
        module keeps to itself, and the inventory must not present them as API.
        """
        surface: dict[str, tuple[set[str], dict[str, int]]] = {}
        for path in self.discover(root):
            if not path.endswith(".h"):
                continue
            rel_from_root = os.path.relpath(path, root).replace(os.sep, "/")
            if _sourceclass.is_test_filename(rel_from_root) or _sourceclass.is_nonproduction_path(
                rel_from_root
            ):
                continue
            text = _fsutil.read_text_raw(path)
            code, _comments = scan(text, C_SPEC)
            names, prototypes = surface.setdefault(self.package_of(root, path), (set(), {}))
            names.update(name for name, _kind, _line in _type_names(code))
            prototypes.update(_prototypes(code))
        return surface

    def parse(self, path: str) -> Module:
        """One file on its own: units, prototypes and includes, unclassified."""
        text = _fsutil.read_text_raw(path)
        code, comments = scan(text, C_SPEC)
        lines = max(1, len(text.splitlines()))
        summary = _doc_summary(text, comments, code)
        base, rel = os.path.basename(path), os.path.relpath(path)
        code_lines = code.split("\n")
        units = [
            Unit(
                name=name,
                file=base,
                lines=(
                    _semicolon_span(code_lines, decl_line)
                    if kind == "typedef"
                    else _brace_span(code_lines, decl_line)
                ),
                public=path.endswith(".h"),
                kind=kind,
                summary=first_sentence(doc_before(text, comments, decl_line)) or summary,
                api=[],
                api_lines={},
                rel=rel,
                line=decl_line,
            )
            for name, kind, decl_line in _type_names(code)
        ]
        units.extend(_prototype_units(text, comments, code, path, rel, summary))
        for name, decl_line, is_static, span, _body_open, _body_end in _function_definitions(code):
            exported = not is_static
            units.append(
                Unit(
                    name=name,
                    file=base,
                    lines=span,
                    public=exported,
                    kind="function",
                    summary=first_sentence(doc_before(text, comments, decl_line)) or summary,
                    api=[name] if exported else [],
                    api_lines={name: decl_line} if exported else {},
                    rel=rel,
                    line=decl_line,
                )
            )
        comment_free, _comments = scan(text, C_COMMENT_SPEC)
        deps: dict[str, int] = {}
        for target in INCLUDE_RE.findall(comment_free):
            deps[target] = deps.get(target, 0) + 1
        failures, invariants = _facts(text, rel)
        return Module(
            package=self.package_of("", path),
            path=os.path.dirname(os.path.relpath(path)).replace(os.sep, "/"),
            summary=summary,
            lines=lines,
            depends_on=deps,
            units=units,
            failures=failures,
            invariants=invariants,
            calls=_function_calls(code, rel),
            declarations=_function_declarations(code, rel),
        )

    def include_package(self, root: str, path: str, target: str) -> str | None:
        """The package a quoted include points at, or None when it is not in the tree."""
        for base in (os.path.dirname(path), root):
            candidate = os.path.normpath(os.path.join(base, target))
            if os.path.isfile(candidate):
                return self.package_of(root, candidate)
        return None

    def tree_context(self, root: str) -> object:
        return self.header_surface(root)

    def adapt(self, root: str, path: str, fragment: Module, context: object) -> Module:
        """Resolve includes and public surfaces; the digest loop stays in the base.

        Header declarations decide which units are public and which prototype owns a
        function definition; quoted includes become package dependencies. Calls are
        recorded per function body while parsing and need no tree-level rewrite here.
        """
        surface = context if isinstance(context, dict) else {}
        package = self.package_of(root, path)
        names, prototypes = surface.get(package, (set(), {}))
        declared = path.endswith(".h")
        text = _fsutil.read_text_raw(path) if declared else ""
        code, _comments = scan(text, C_SPEC) if text else ("", [])
        api = _prototypes(code) if declared else {}
        units: list[Unit] = []
        for unit in fragment.units:
            if not declared and unit.kind == "function" and unit.name in prototypes:
                # the header declares this function; its prototype unit carries the
                # declaration line and doc regardless of which file is scanned first
                continue
            if unit.kind != "function":
                unit.public = declared or unit.name in names
            # a type unit carries the header's whole API list; a prototype unit is
            # one declared function and keeps its own signature line
            if unit.public and api and unit.kind != "function":
                unit.api = sorted(api)
                unit.api_lines = dict(sorted(api.items()))
            units.append(unit)
        fragment.units = units
        if declared and prototypes and not fragment.units:
            # a header with prototypes but no types still exposes an API
            fragment.units.append(
                Unit(
                    name=os.path.splitext(os.path.basename(path))[0],
                    file=os.path.basename(path),
                    lines=fragment.lines,
                    public=True,
                    kind="header",
                    summary=fragment.summary,
                    api=sorted(api),
                    api_lines=dict(sorted(api.items())),
                    rel=os.path.relpath(path),
                    line=1,
                )
            )
        deps: dict[str, int] = {}
        full_text = _fsutil.read_text_raw(path)
        comment_free, _comments = scan(full_text, C_COMMENT_SPEC)
        for include in INCLUDE_RE.findall(comment_free):
            dep = self.include_package(root, path, include)
            if dep and dep != package:
                deps[dep] = deps.get(dep, 0) + 1
        fragment.depends_on = deps
        return fragment
