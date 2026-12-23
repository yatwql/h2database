#!/usr/bin/env python3
"""Kotlin analyzer: packages from `package` lines, public types, `import` deps."""

from __future__ import annotations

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
    first_quoted,
    scan,
)
from lib import _fsutil

PACKAGE_RE = re.compile(r"^[ \t]*package\s+([\w.]+)", re.MULTILINE)
IMPORT_RE = re.compile(r"^[ \t]*import\s+([\w.]+)", re.MULTILINE)
TYPE_RE = re.compile(
    r"^[ \t]*(?:public\s+|internal\s+|private\s+)?"
    r"(?:data\s+|sealed\s+|abstract\s+|open\s+|inner\s+)*"
    r"(?:class|interface|object|enum\s+class|annotation\s+class)\s+(\w+)",
    re.MULTILINE,
)
PUBLIC_TYPE_RE = re.compile(
    r"^[ \t]*(?:public\s+|(?!private\b|internal\b))"
    r"(?:data\s+|sealed\s+|abstract\s+|open\s+)*"
    r"(?:class|interface|object|enum\s+class)\s+(\w+)",
    re.MULTILINE,
)
FUN_RE = re.compile(r"^[ \t]*(?:public\s+|internal\s+)?fun\s+(?:<[^>]+>\s*)?(\w+)", re.MULTILINE)
TYPEALIAS_RE = re.compile(r"^[ \t]*(?:(public|private|internal)\s+)?typealias\s+(\w+)(?![.\w])")
VALUE_RE = re.compile(
    r"^[ \t]*((?:(?:public|private|internal|const)\s+)*)val\s+"
    r"(?:<[^>]+>\s*)?(\w+)(?![.\w])"
)
DOC_RE = re.compile(r"/\*\*(.*?)\*/", re.DOTALL)
LINE_DOC_RE = re.compile(r"^((?:\s*///.*\n)+)", re.MULTILINE)
THROW_RE = re.compile(r"\bthrow\s+([A-Z][\w.]*)")
CALL_RE = re.compile(r"\b([A-Z][A-Za-z0-9_]*)\.(\w+)[ \t]*\(")
ASSERT_RE = re.compile(r"\bassert\s*\((.*)\)")
KOTLIN_SPEC = LexicalSpec(strings=('"',), multiline=('"""',), nested_block_comments=True)


def _facts(text: str, rel: str) -> tuple[list[dict], list[dict], list[dict]]:
    code, comments = scan(text, KOTLIN_SPEC)
    raw_lines = text.split("\n")
    failures: list[dict] = []
    invariants: list[dict] = []
    calls: list[dict] = []
    entry, entry_line = "", 0
    for lineno, line in enumerate(code.split("\n"), start=1):
        raw = raw_lines[lineno - 1] if lineno - 1 < len(raw_lines) else line
        declared = FUN_RE.match(raw_lines[lineno - 1]) if lineno - 1 < len(raw_lines) else None
        if declared:
            entry, entry_line = declared.group(1), lineno
        thrown = THROW_RE.search(line)
        if thrown:
            failures.append(
                {
                    "type": thrown.group(1).rsplit(".", 1)[-1],
                    "mode": "throw",
                    "reason": first_quoted(raw),
                    "rel": rel,
                    "line": lineno,
                }
            )
        assertion = ASSERT_RE.search(line)
        if assertion:
            invariants.append(
                {
                    "kind": "assert",
                    "text": clip_text(assertion.group(1).strip(), INVARIANT_LIMIT),
                    "rel": rel,
                    "line": lineno,
                }
            )
        for call in CALL_RE.finditer(line):
            call_name = f"{call.group(1)}.{call.group(2)}"
            if entry and call_name.split(".")[0] != entry:
                calls.append(
                    {
                        "entry": entry,
                        "entry_line": entry_line,
                        "call": call_name,
                        "line": lineno,
                        "rel": rel,
                    }
                )
    invariants.extend(comment_invariants(comments, rel, INVARIANT_WORDS))
    invariants.sort(key=lambda row: row["line"])
    return failures, invariants, calls


def _top_level_declarations(code: str) -> list[tuple[str, str, bool, int]]:
    """(kind, name, public, line) for top-level typealias and val declarations."""
    found: list[tuple[str, str, bool, int]] = []
    depth = 0
    for lineno, line in enumerate(code.split("\n"), start=1):
        if depth == 0:
            alias = TYPEALIAS_RE.match(line)
            if alias:
                public = alias.group(1) not in ("private", "internal")
                found.append(("typealias", alias.group(2), public, lineno))
            else:
                value = VALUE_RE.match(line)
                if value:
                    modifiers = value.group(1).split()
                    public = "private" not in modifiers and "internal" not in modifiers
                    kind = "const" if "const" in modifiers else "val"
                    found.append((kind, value.group(2), public, lineno))
        depth += sum(line.count(ch) for ch in "({[") - sum(line.count(ch) for ch in ")}]")
        if depth < 0:
            depth = 0
    return found


def _declaration_units(
    text: str,
    code: str,
    comments: list[tuple[int, str, bool]],
    lines: int,
    summary: str,
    rel: str,
    basename: str,
) -> list[Unit]:
    type_lines = {
        match.group(1): code.count("\n", 0, match.start()) + 1 for match in TYPE_RE.finditer(code)
    }
    public = set(PUBLIC_TYPE_RE.findall(code))
    api = FUN_RE.findall(code)
    api_lines: dict[str, int] = {}
    for lineno, line in enumerate(code.split("\n"), start=1):
        match = FUN_RE.match(line)
        if match:
            api_lines.setdefault(match.group(1), lineno)
    declarations: list[tuple[int, Unit]] = []
    for name, decl_line in type_lines.items():
        declarations.append(
            (
                decl_line,
                Unit(
                    name=name,
                    file=basename,
                    lines=lines,
                    public=name in public,
                    kind="type",
                    summary=first_sentence(doc_before(text, comments, decl_line)) or summary,
                    api=api,
                    api_lines=api_lines,
                    rel=rel,
                    line=decl_line,
                ),
            )
        )
    for kind, name, is_public, decl_line in _top_level_declarations(code):
        declarations.append(
            (
                decl_line,
                Unit(
                    name=name,
                    file=basename,
                    lines=lines,
                    public=is_public,
                    kind=kind,
                    summary=first_sentence(doc_before(text, comments, decl_line)) or summary,
                    api=[],
                    api_lines={},
                    rel=rel,
                    line=decl_line,
                ),
            )
        )
    return [unit for _line, unit in sorted(declarations, key=lambda row: row[0])]


class KotlinAnalyzer(Analyzer):
    """Digest a Kotlin tree (packages from `package`, units from type headers)."""

    name = "kotlin"
    suffixes = (".kt", ".kts")
    invariant_words = INVARIANT_WORDS

    def package_of(self, root: str, path: str) -> str:
        match = PACKAGE_RE.search(_fsutil.read_text_raw(path))
        if match:
            return match.group(1)
        rel = os.path.dirname(os.path.relpath(path, root))
        return rel.replace(os.sep, ".") or "root"

    def parse(self, path: str) -> Module:
        text = _fsutil.read_text_raw(path)
        lines = max(1, len(text.splitlines()))
        code, comments = scan(text, KOTLIN_SPEC)
        summary = ""
        package_match = PACKAGE_RE.search(code)
        if package_match:
            package_line = code.count("\n", 0, package_match.start()) + 1
            summary = first_sentence(doc_before(text, comments, package_line))
        rel = os.path.relpath(path)
        units = _declaration_units(
            text, code, comments, lines, summary, rel, os.path.basename(path)
        )
        deps: dict[str, int] = {}
        for target in IMPORT_RE.findall(code):
            package = target.rsplit(".", 1)[0]
            deps[package] = deps.get(package, 0) + 1
        failures, invariants, calls = _facts(text, rel)
        return Module(
            package=self.package_of("", path),
            path=os.path.dirname(os.path.relpath(path)).replace(os.sep, "/"),
            summary=summary,
            lines=lines,
            depends_on=deps,
            units=units,
            failures=failures,
            invariants=invariants,
            calls=calls,
        )
