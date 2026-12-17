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
DOC_RE = re.compile(r"/\*\*(.*?)\*/", re.DOTALL)
LINE_DOC_RE = re.compile(r"^((?:\s*///.*\n)+)", re.MULTILINE)
THROW_RE = re.compile(r"\bthrow\s+([A-Z][\w.]*)")
CALL_RE = re.compile(r"\b([A-Z][A-Za-z0-9_]*)\.(\w+)[ \t]*\(")
ASSERT_RE = re.compile(r"\bassert\s*\((.*)\)")
KOTLIN_SPEC = LexicalSpec(
    strings=('"',), multiline=('"""',), nested_block_comments=True
)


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
                    "text": assertion.group(1).strip()[:INVARIANT_LIMIT],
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
        lines = text.count("\n") + 1
        code, comments = scan(text, KOTLIN_SPEC)
        package_match = PACKAGE_RE.search(code)
        summary = ""
        if package_match:
            package_line = code.count("\n", 0, package_match.start()) + 1
            summary = first_sentence(doc_before(text, comments, package_line))
        type_lines = {
            match.group(1): code.count("\n", 0, match.start()) + 1
            for match in TYPE_RE.finditer(code)
        }
        names = list(type_lines)
        public = set(PUBLIC_TYPE_RE.findall(code))
        api = FUN_RE.findall(code)
        api_lines: dict[str, int] = {}
        for lineno, line in enumerate(code.split("\n"), start=1):
            match = FUN_RE.match(line)
            if match:
                api_lines.setdefault(match.group(1), lineno)
        rel = os.path.relpath(path)
        units = [
            Unit(
                name=name,
                file=os.path.basename(path),
                lines=lines,
                public=name in public,
                kind="type",
                summary=first_sentence(doc_before(text, comments, type_lines[name]))
                or summary,
                api=api,
                api_lines=api_lines,
                rel=rel,
            )
            for name in names
        ]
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
