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
    comment_invariants,
    doc_before,
    first_quoted,
    scan,
)
from lib import _fsutil

ITEM_RE = re.compile(
    r"^[ \t]*pub(?:\([^)]*\))?\s+(?:(?:struct|enum|trait|union|type)|(?:const|static))"
    r"\s+(?!fn\b)(\w+)",
    re.MULTILINE,
)
ANY_ITEM_RE = re.compile(
    r"^[ \t]*(?:pub(?:\([^)]*\))?\s+)?(?:(?:struct|enum|trait|union|type)|(?:const|static))"
    r"\s+(?!fn\b)(\w+)",
    re.MULTILINE,
)
FN_RE = re.compile(r"^[ \t]*pub(?:\([^)]*\))?\s+(?:async\s+)?fn\s+(\w+)", re.MULTILINE)
USE_RE = re.compile(r"^[ \t]*use\s+(?:crate|super|self)::(\w+)", re.MULTILINE)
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


def _module_doc(text: str) -> str:
    """Inner doc comments (``//!``) at the top of the file."""
    parts: list[str] = []
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            if parts:
                break
            continue
        if stripped.startswith("//!"):
            parts.append(stripped[3:].strip())
            continue
        break
    return first_sentence(" ".join(parts))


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
    invariants.extend(comment_invariants(comments, rel, INVARIANT_WORDS))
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
        code, comments = scan(text, _SPEC)
        summary = _module_doc(text)
        item_lines = {
            match.group(1): code.count("\n", 0, match.start()) + 1
            for match in ANY_ITEM_RE.finditer(code)
        }
        names = list(item_lines)
        public_names = set(ITEM_RE.findall(code))
        api = FN_RE.findall(code)
        api_lines: dict[str, int] = {}
        for lineno, line in enumerate(code.split("\n"), start=1):
            match = FN_RE.match(line)
            if match:
                api_lines.setdefault(match.group(1), lineno)
        rel = os.path.relpath(path)
        units = [
            Unit(
                name=name,
                file=os.path.basename(path),
                lines=lines,
                public=name in public_names,
                kind="item",
                summary=first_sentence(
                    doc_before(text, comments, item_lines[name], doc_markers="/!")
                )
                or summary,
                api=api,
                api_lines=api_lines,
                rel=rel,
            )
            for name in names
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
