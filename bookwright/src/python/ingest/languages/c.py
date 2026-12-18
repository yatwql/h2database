#!/usr/bin/env python3
"""C analyzer: packages from directories, units from headers, quoted includes.

C has no package declaration, so the package is the directory the file lives in
(relative to the analyzed root, `.`-joined). A header and its same-named `.c`
share one package by construction. Visibility is C's own rule, spelled out:
what the headers declare is public, what only the `.c` defines is not.

Only quoted includes (`#include "x.h"`) become dependencies; angle-bracket
includes name system headers and are dropped. Include targets are resolved
relative to the including file first, then relative to the root, so a project
that keeps `include/` beside `src/` still resolves both ways.
"""

from __future__ import annotations

import os
import re

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
from ingest.languages._syntax import (
    INVARIANT_LIMIT,
    INVARIANT_WORDS,
    LexicalSpec,
    comment_invariants,
    doc_before,
    scan,
)
from lib import _fsutil

INCLUDE_RE = re.compile(r'^\s*#\s*include\s+"([^"]+)"', re.MULTILINE)
BLOCK_DOC_RE = re.compile(r"/\*(.*?)\*/", re.DOTALL)
LINE_DOC_RE = re.compile(r"^((?:\s*//.*\n)+)", re.MULTILINE)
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
FAILURE_RE = re.compile(r"\b(abort|exit)\s*\(")
ASSERT_RE = re.compile(r"\bassert\s*\((.*)\)\s*;")


def _doc_summary(text: str) -> str:
    """First sentence of the file's leading comment block, if it has one."""
    for pattern in (BLOCK_DOC_RE, LINE_DOC_RE):
        match = pattern.search(text)
        if not match:
            continue
        body = match.group(1)
        body = " ".join(line.strip().lstrip("/*").lstrip("/").strip() for line in body.split("\n"))
        summary = first_sentence(body)
        if summary:
            return summary
    return ""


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
    lines: int,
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
    return [
        Unit(
            name=name,
            file=base,
            lines=lines,
            public=True,
            kind="function",
            summary=first_sentence(doc_before(text, comments, lineno)) or summary,
            api=[name],
            api_lines={name: lineno},
            rel=rel,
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
                    "text": assert_row.group(1).strip()[:INVARIANT_LIMIT],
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
        lines = text.count("\n") + 1
        summary = _doc_summary(text)
        header = path.endswith(".h")
        units = [
            Unit(
                name=name,
                file=os.path.basename(path),
                lines=lines,
                public=header,
                kind=kind,
                summary=first_sentence(doc_before(text, comments, decl_line)) or summary,
                api=[],
                api_lines={},
                rel=os.path.relpath(path),
            )
            for name, kind, decl_line in _type_names(code)
        ]
        units.extend(
            _prototype_units(text, comments, code, path, os.path.relpath(path), lines, summary)
        )
        comment_free, _comments = scan(text, C_COMMENT_SPEC)
        deps: dict[str, int] = {}
        for target in INCLUDE_RE.findall(comment_free):
            deps[target] = deps.get(target, 0) + 1
        rel = os.path.relpath(path)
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

        C has no class-qualified cross-file calls for the reading-path walk to follow,
        so ``calls`` stays empty and the path block says nothing was recorded.
        """
        surface = context if isinstance(context, dict) else {}
        package = self.package_of(root, path)
        names, prototypes = surface.get(package, (set(), {}))
        declared = path.endswith(".h")
        text = _fsutil.read_text_raw(path) if declared else ""
        code, _comments = scan(text, C_SPEC) if text else ("", [])
        api = _prototypes(code) if declared else {}
        for unit in fragment.units:
            unit.public = declared or unit.name in names
            # a type unit carries the header's whole API list; a prototype unit is
            # one declared function and keeps its own signature line
            if unit.public and api and unit.kind != "function":
                unit.api = sorted(api)
                unit.api_lines = dict(sorted(api.items()))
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
