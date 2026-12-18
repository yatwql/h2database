#!/usr/bin/env python3
"""Go analyzer: packages from `package` clauses, exported types, `import` deps."""

from __future__ import annotations

import os
import re

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
from ingest.languages._syntax import (
    INVARIANT_WORDS,
    LexicalSpec,
    comment_invariants,
    comment_lines,
    doc_before,
    first_quoted,
    scan,
)
from lib import _fsutil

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
        if PANIC_RE.search(line):
            raw = raw_lines[lineno - 1] if lineno - 1 < len(raw_lines) else line
            message = PANIC_MSG_RE.search(raw)
            failures.append(
                {
                    "type": "panic",
                    "mode": "panic",
                    "reason": message.group(1)[:48] if message else first_quoted(raw),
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
    units: list[Unit] = []
    for kind, name, lineno in _scan_declarations(code):
        units.append(
            Unit(
                name=name,
                file=base,
                lines=lines,
                public=_exported(name),
                kind=kind,
                summary=first_sentence(doc_before(text, comments, lineno)) or summary,
                api=sorted(methods.get(name, {})) if kind == "type" else [],
                api_lines=dict(sorted(methods.get(name, {}).items())) if kind == "type" else {},
                rel=rel,
            )
        )
    for fn_name, lineno in package_funcs:
        if not _exported(fn_name):
            continue
        units.append(
            Unit(
                name=fn_name,
                file=base,
                lines=lines,
                public=True,
                kind="function",
                summary=first_sentence(doc_before(text, comments, lineno)) or summary,
                api=[fn_name],
                api_lines={fn_name: lineno},
                rel=rel,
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


class GoAnalyzer(Analyzer):
    """Digest a Go tree (one package per directory, exported units are public).

    Go calls go through package selectors or receiver variables rather than a
    capitalised type name, so ``calls`` stays empty (the path block says so).
    """

    name = "go"
    suffixes = (".go",)
    invariant_words = INVARIANT_WORDS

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
        lines = text.count("\n") + 1
        code, comments = scan(text, GO_SPEC)
        summary = _package_doc(text, code, comments)
        methods, package_funcs = _scan_functions(code)
        rel = os.path.relpath(path)
        units = _go_units(text, code, comments, lines, summary, methods, package_funcs, path, rel)
        deps: dict[str, int] = {}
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
        )
