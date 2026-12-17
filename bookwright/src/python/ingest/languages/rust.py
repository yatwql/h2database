#!/usr/bin/env python3
"""Rust analyzer: modules from files, `pub` items, `use crate::…` dependencies."""

from __future__ import annotations

import os
import re

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
from ingest.languages._syntax import (
    INVARIANT_LIMIT,
    INVARIANT_WORDS,
    LexicalSpec,
    first_quoted,
    rule_rows,
    scan,
)
from lib import _fsutil

ITEM_RE = re.compile(r"^\s*pub(?:\([^)]*\))?\s+(?:struct|enum|trait|union)\s+(\w+)", re.MULTILINE)
ANY_ITEM_RE = re.compile(r"^\s*(?:struct|enum|trait|union)\s+(\w+)", re.MULTILINE)
FN_RE = re.compile(r"^\s*pub(?:\([^)]*\))?\s+(?:async\s+)?fn\s+(\w+)", re.MULTILINE)
USE_RE = re.compile(r"^\s*use\s+(?:crate|super|self)::(\w+)", re.MULTILINE)
DOC_RE = re.compile(r"^((?:///.*\n)+)", re.MULTILINE)
PANIC_RE = re.compile(r"\bpanic!\s*\(")
ASSERT_RE = re.compile(r"\bassert(?:_eq|_ne)?!\s*\((.*)\)")
CALL_RE = re.compile(r"\b([A-Z]\w*)\s*::\s*(\w+)\s*\(")
ANY_FN_RE = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+(\w+)")
RUST_SPEC = LexicalSpec(strings=('"',), literal_end=None)


def _rust_raw_end(text: str, i: int) -> int | None:
    if text[i] != "r":
        return None
    j, hashes = i + 1, 0
    while j < len(text) and text[j] == "#":
        hashes += 1
        j += 1
    if j >= len(text) or text[j] != '"':
        return None
    closing = '"' + "#" * hashes
    end = text.find(closing, j + 1)
    return len(text) if end < 0 else end + len(closing)


_SPEC = LexicalSpec(strings=('"',), literal_end=_rust_raw_end)


def _facts(text: str, rel: str) -> tuple[list[dict], list[dict], list[dict]]:
    code, comments = scan(text, _SPEC)
    raw_lines = text.split("\n")
    failures: list[dict] = []
    invariants: list[dict] = []
    calls: list[dict] = []
    entry, entry_line = "", 0
    for lineno, line in enumerate(code.split("\n"), start=1):
        raw = raw_lines[lineno - 1] if lineno - 1 < len(raw_lines) else line
        declared = ANY_FN_RE.match(raw_lines[lineno - 1]) if lineno - 1 < len(raw_lines) else None
        if declared:
            entry, entry_line = declared.group(1), lineno
        if PANIC_RE.search(line):
            failures.append(
                {
                    "type": "panic",
                    "mode": "panic",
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
    for row in rule_rows(comments, INVARIANT_WORDS):
        invariants.append({"kind": "comment", "text": row["text"], "rel": rel, "line": row["line"]})
    invariants.sort(key=lambda row: row["line"])
    return failures, invariants, calls


class RustAnalyzer(Analyzer):
    """Digest a Rust tree (modules from directories, units from item headers)."""

    name = "rust"
    suffixes = (".rs",)
    invariant_words = INVARIANT_WORDS

    def package_of(self, root: str, path: str) -> str:
        rel = os.path.dirname(os.path.relpath(path, root))
        return rel.replace(os.sep, "::") or "root"

    def parse(self, path: str) -> Module:
        text = _fsutil.read_text_raw(path)
        lines = text.count("\n") + 1
        summary = ""
        doc = DOC_RE.search(text)
        if doc:
            summary = first_sentence(
                " ".join(line.strip().lstrip("/").strip() for line in doc.group(1).split("\n"))
            )
        names = ITEM_RE.findall(text) or ANY_ITEM_RE.findall(text)
        api = FN_RE.findall(text)
        api_lines: dict[str, int] = {}
        for lineno, line in enumerate(text.split("\n"), start=1):
            match = FN_RE.match(line)
            if match:
                api_lines.setdefault(match.group(1), lineno)
        rel = os.path.relpath(path)
        units = [
            Unit(
                name=name,
                file=os.path.basename(path),
                lines=lines,
                public=bool(ITEM_RE.findall(text)),
                kind="item",
                summary=summary,
                api=api,
                api_lines=api_lines,
                rel=rel,
            )
            for name in names[:1]
        ]
        deps: dict[str, int] = {}
        for target in USE_RE.findall(text):
            deps[target] = deps.get(target, 0) + 1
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
