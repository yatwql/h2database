#!/usr/bin/env python3
"""Rust analyzer: modules from files, `pub` items, `use crate::…` dependencies."""

from __future__ import annotations

import os
import re

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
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
INVARIANT_WORDS = ("never", "always", "must", "必须", "绝不", "只会")
INVARIANT_LIMIT = 96


def _scan(text: str) -> tuple[str, list[tuple[int, str, bool]]]:
    """Blank Rust comments and literals; collect comments as (line, body, is_block)."""
    code: list[str] = []
    comments: list[tuple[int, str, bool]] = []
    i, n, lineno = 0, len(text), 1
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            end = text.find("\n", i)
            end = n if end < 0 else end
            comments.append((lineno, text[i + 2 : end].strip(), False))
            code.append(" " * (end - i))
            i = end
        elif ch == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            segment = text[i:end]
            comments.append((lineno, " ".join(segment[2:-2].split()), True))
            lineno += segment.count("\n")
            code.append("".join(c if c == "\n" else " " for c in segment))
            i = end
        elif ch == "r" and i + 1 < n and text[i + 1] in ("#", '"'):
            j = i + 1
            hashes = 0
            while j < n and text[j] == "#":
                hashes += 1
                j += 1
            if j < n and text[j] == '"':
                closing = '"' + "#" * hashes
                end = text.find(closing, j + 1)
                end = n if end < 0 else end + len(closing)
                segment = text[i:end]
                lineno += segment.count("\n")
                code.append("".join(c if c == "\n" else " " for c in segment))
                i = end
            else:
                code.append(ch)
                i += 1
        elif ch == '"':
            j = i + 1
            while j < n and text[j] != '"' and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
            segment = text[i:j]
            lineno += segment.count("\n")
            code.append("".join(c if c == "\n" else " " for c in segment))
            i = j
        else:
            if ch == "\n":
                lineno += 1
            code.append(ch)
            i += 1
    return "".join(code), comments


def _states_rule(text: str) -> bool:
    lowered = text.lower()
    return any(
        re.search(rf"\b{word}\b", lowered) if word.isascii() else word in text
        for word in INVARIANT_WORDS
    )


def _rule_rows(comments: list[tuple[int, str, bool]]) -> list[dict]:
    rows: list[dict] = []
    block: list[str] = []
    start = 0
    last = 0
    for lineno, body, is_block in [*comments, (0, "", True)]:
        if is_block:
            if block:
                joined = " ".join(" ".join(part.split()) for part in block)
                if _states_rule(joined):
                    rows.append({"line": start, "text": joined[:INVARIANT_LIMIT]})
                block = []
            if body:
                joined = " ".join(body.split())
                if _states_rule(joined):
                    rows.append({"line": lineno, "text": joined[:INVARIANT_LIMIT]})
            continue
        if block and lineno != last + 1:
            joined = " ".join(" ".join(part.split()) for part in block)
            if _states_rule(joined):
                rows.append({"line": start, "text": joined[:INVARIANT_LIMIT]})
            block = []
        if not block:
            start = lineno
        block.append(body)
        last = lineno
    return sorted(rows, key=lambda row: row["line"])


def _facts(text: str, rel: str) -> tuple[list[dict], list[dict], list[dict]]:
    code, comments = _scan(text)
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
            parts = raw.split('"')
            reason = " ".join(parts[1].split())[:48] if len(parts) >= 3 else ""
            failures.append(
                {
                    "type": "panic",
                    "mode": "panic",
                    "reason": reason,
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
    for row in _rule_rows(comments):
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
