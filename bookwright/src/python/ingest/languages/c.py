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
from lib import _fsutil

INCLUDE_RE = re.compile(r'^\s*#\s*include\s+"([^"]+)"', re.MULTILINE)
BLOCK_DOC_RE = re.compile(r"/\*(.*?)\*/", re.DOTALL)
LINE_DOC_RE = re.compile(r"^((?:\s*//.*\n)+)", re.MULTILINE)
# `struct Foo {`, `union Bar {`, `enum Baz {` — the definition, not typedef aliases.
TAGGED_TYPE_RE = re.compile(r"^\s*(struct|union|enum)\s+(\w+)\s*\{", re.MULTILINE)
# `typedef struct {...} Foo;` / `typedef enum {...} Bar;` — the alias is the name.
TYPEDEF_ALIAS_RE = re.compile(
    r"^\s*typedef\b(?:[^;{}]*\{[^}]*\})?[^;{}]*?\b(\w+)\s*;", re.MULTILINE | re.DOTALL
)
# A function prototype: `int foo(const char *bar);` — ends with `;`, has a `(`.
PROTOTYPE_RE = re.compile(
    r"^\s*(?!typedef\b|return\b|if\b|for\b|while\b|switch\b|else\b|sizeof\b)"
    r"(?:[A-Za-z_]\w*[\s\*]+)+([A-Za-z_]\w*)\s*\(([^;{)]*)\)\s*;",
    re.MULTILINE,
)
KIND_BY_TAG = {"struct": "struct", "union": "union", "enum": "enum"}
FAILURE_RE = re.compile(r"\b(abort|exit)\s*\(")
ASSERT_RE = re.compile(r"\bassert\s*\((.*)\)\s*;")
INVARIANT_WORDS = ("never", "always", "must", "必须", "绝不", "只会")
INVARIANT_LIMIT = 96


def _code_only(text: str) -> str:
    """Blank comments and string/char literals, keeping line breaks and offsets."""
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            end = text.find("\n", i)
            end = n if end < 0 else end
            out.append(" " * (end - i))
            i = end
        elif ch == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            out.append("".join(c if c == "\n" else " " for c in text[i:end]))
            i = end
        elif ch in ('"', "'"):
            quote = ch
            j = i + 1
            while j < n and text[j] != quote and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
            out.append("".join(c if c == "\n" else " " for c in text[i:j]))
            i = j
        else:
            out.append(ch)
            i += 1
    return "".join(out)


BLOCK_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")


def _states_rule(text: str) -> bool:
    lowered = text.lower()
    return any(
        re.search(rf"\b{word}\b", lowered) if word.isascii() else word in text
        for word in INVARIANT_WORDS
    )


def _rule_comments(text: str) -> list[tuple[int, str]]:
    """Rule-stating comment blocks as (line, text), one row per block."""
    rows: list[tuple[int, str]] = []
    for match in BLOCK_COMMENT_RE.finditer(text):
        body = " ".join(
            line.strip().lstrip("*").strip() for line in match.group(0)[2:-2].split("\n")
        )
        body = " ".join(body.split())
        if _states_rule(body):
            rows.append((text.count("\n", 0, match.start()) + 1, body[:INVARIANT_LIMIT]))
    block: list[str] = []
    start = 0

    def flush() -> None:
        nonlocal block
        if block:
            joined = " ".join(" ".join(part.split()) for part in block)
            if _states_rule(joined):
                rows.append((start, joined[:INVARIANT_LIMIT]))
            block = []

    for lineno, raw in enumerate(text.split("\n"), start=1):
        line = raw.strip()
        if line.startswith("//"):
            if not block:
                start = lineno
            block.append(line[2:].strip())
        else:
            flush()
    flush()
    return sorted(rows)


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


def _type_names(text: str) -> list[tuple[str, str]]:
    """(name, kind) for every type the file defines, in source order."""
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for tag, name in TAGGED_TYPE_RE.findall(text):
        if name not in seen:
            seen.add(name)
            found.append((name, KIND_BY_TAG.get(tag, "struct")))
    for name in TYPEDEF_ALIAS_RE.findall(text):
        if name not in seen and name not in ("struct", "union", "enum"):
            seen.add(name)
            found.append((name, "typedef"))
    return found


def _prototypes(text: str) -> dict[str, int]:
    """Declared function name → 1-based line of its prototype."""
    out: dict[str, int] = {}
    for lineno, line in enumerate(text.split("\n"), start=1):
        match = PROTOTYPE_RE.match(line)
        if match:
            out.setdefault(match.group(1), lineno)
    return out


def _facts(text: str, rel: str) -> tuple[list[dict], list[dict]]:
    """Failure exits and rule statements for one C file."""
    code = _code_only(text)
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
    for lineno, body in _rule_comments(text):
        invariants.append({"kind": "comment", "text": body, "rel": rel, "line": lineno})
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
            names, prototypes = surface.setdefault(self.package_of(root, path), (set(), {}))
            names.update(name for name, _kind in _type_names(text))
            prototypes.update(_prototypes(text))
        return surface

    def parse(self, path: str) -> Module:
        """One file on its own: units, prototypes and includes, unclassified."""
        text = _fsutil.read_text_raw(path)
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
                summary=summary,
                api=[],
                api_lines={},
                rel=os.path.relpath(path),
            )
            for name, kind in _type_names(text)
        ]
        deps: dict[str, int] = {}
        for target in INCLUDE_RE.findall(text):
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
        api = _prototypes(text) if declared else {}
        for unit in fragment.units:
            unit.public = declared or unit.name in names
            if unit.public and api:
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
        for include in INCLUDE_RE.findall(_fsutil.read_text_raw(path)):
            dep = self.include_package(root, path, include)
            if dep and dep != package:
                deps[dep] = deps.get(dep, 0) + 1
        fragment.depends_on = deps
        return fragment
