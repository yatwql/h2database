#!/usr/bin/env python3
"""Go analyzer: packages from `package` clauses, exported types, `import` deps."""

from __future__ import annotations

import os
import re

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
from lib import _fsutil

PACKAGE_RE = re.compile(r"^\s*package\s+(\w+)", re.MULTILINE)
IMPORT_BLOCK_RE = re.compile(r"^\s*import\s*\((.*?)\)", re.MULTILINE | re.DOTALL)
IMPORT_LINE_RE = re.compile(r'^\s*import\s+(?:\w+\s+)?"([^"]+)"', re.MULTILINE)
QUOTED_RE = re.compile(r'"([^"]+)"')
TYPE_RE = re.compile(r"^\s*type\s+(\w+)\s+(?:struct|interface)\b", re.MULTILINE)
FUNC_RE = re.compile(r"^\s*func\s+(?:\([^)]*\)\s*)?(\w+)", re.MULTILINE)
DOC_RE = re.compile(r"^((?://.*\n)+)", re.MULTILINE)
PANIC_RE = re.compile(r"\bpanic\s*\(")
INVARIANT_WORDS = ("never", "always", "must", "必须", "绝不", "只会")
INVARIANT_LIMIT = 96


def _exported(name: str) -> bool:
    """Go's visibility rule: an upper-case first letter is exported."""
    return bool(name) and name[0].isupper()


def _imports(text: str) -> list[str]:
    found: list[str] = []
    for block in IMPORT_BLOCK_RE.findall(text):
        found += QUOTED_RE.findall(block)
    found += IMPORT_LINE_RE.findall(text)
    return found


def _scan(text: str) -> tuple[str, list[tuple[int, str, bool]]]:
    """Blank Go comments and literals; collect comments as (line, body, is_block)."""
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
        elif ch in ('"', "`"):
            quote = ch
            j = i + 1
            while j < n and text[j] != quote and (quote == "`" or text[j] != "\n"):
                j += 2 if quote == '"' and text[j] == "\\" else 1
            j = min(j + 1, n)
            segment = text[i:j]
            if quote == "`":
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


def _facts(text: str, rel: str) -> tuple[list[dict], list[dict]]:
    code, comments = _scan(text)
    raw_lines = text.split("\n")
    failures: list[dict] = []
    for lineno, line in enumerate(code.split("\n"), start=1):
        if PANIC_RE.search(line):
            raw = raw_lines[lineno - 1] if lineno - 1 < len(raw_lines) else line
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
    invariants = [
        {"kind": "comment", "text": row["text"], "rel": rel, "line": row["line"]}
        for row in _rule_rows(comments)
    ]
    return failures, invariants


class GoAnalyzer(Analyzer):
    """Digest a Go tree (one package per directory, exported units are public).

    Go calls go through package selectors or receiver variables rather than a
    capitalised type name, so ``calls`` stays empty (the path block says so).
    """

    name = "go"
    suffixes = (".go",)
    invariant_words = INVARIANT_WORDS

    def package_of(self, root: str, path: str) -> str:
        match = PACKAGE_RE.search(_fsutil.read_text_raw(path))
        if match:
            directory = os.path.dirname(os.path.relpath(path, root)).replace(os.sep, "/")
            return f"{match.group(1)}" if not directory else f"{directory}"
        rel = os.path.dirname(os.path.relpath(path, root))
        return rel.replace(os.sep, "/") or "root"

    def parse(self, path: str) -> Module:
        text = _fsutil.read_text_raw(path)
        lines = text.count("\n") + 1
        summary = ""
        doc = DOC_RE.search(text)
        if doc and not doc.group(1).lstrip().startswith("//go:"):
            summary = first_sentence(
                " ".join(line.strip().lstrip("/").strip() for line in doc.group(1).split("\n"))
            )
        names = TYPE_RE.findall(text)
        api = FUNC_RE.findall(text)
        api_lines: dict[str, int] = {}
        for lineno, line in enumerate(text.split("\n"), start=1):
            match = FUNC_RE.match(line)
            if match:
                api_lines.setdefault(match.group(1), lineno)
        rel = os.path.relpath(path)
        units = [
            Unit(
                name=name,
                file=os.path.basename(path),
                lines=lines,
                public=_exported(name),
                kind="type",
                summary=summary,
                api=api,
                api_lines=api_lines,
                rel=rel,
            )
            for name in names
        ]
        deps: dict[str, int] = {}
        for target in _imports(text):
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
        )
