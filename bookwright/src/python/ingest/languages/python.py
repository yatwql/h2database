#!/usr/bin/env python3
"""Python analyzer: AST-based modules, classes/functions, docstrings, imports."""

from __future__ import annotations

import ast
import os
import re

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
from lib import _fsutil

INVARIANT_WORDS = ("never", "always", "must", "必须", "绝不", "只会")
INVARIANT_LIMIT = 96
REASON_LIMIT = 48


def _states_rule(text: str) -> bool:
    lowered = text.lower()
    return any(
        word in text if not word.isascii() else re.search(rf"\b{word}\b", lowered)
        for word in INVARIANT_WORDS
    )


def _rule_comments(text: str) -> list[dict]:
    """Rule-stating comment blocks as invariant rows (one row per block)."""
    blocks: list[tuple[int, str]] = []
    block: list[str] = []
    start = 0

    def flush() -> None:
        nonlocal block
        if block:
            joined = " ".join(" ".join(part.split()) for part in block)
            if _states_rule(joined):
                blocks.append((start, joined[:INVARIANT_LIMIT]))
            block = []

    for lineno, raw in enumerate(text.split("\n"), start=1):
        line = raw.strip()
        if line.startswith("#"):
            if not block:
                start = lineno
            block.append(line.lstrip("#").strip())
        else:
            flush()
    flush()
    return [{"kind": "comment", "text": text, "line": line} for line, text in blocks]


def _name_of(node: ast.expr) -> str:
    if isinstance(node, ast.Call):
        return _name_of(node.func)
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _target_names(node: ast.expr) -> list[str]:
    """Names a module-level assignment binds, including tuple unpacks."""
    if isinstance(node, ast.Name):
        return [node.id]
    if isinstance(node, (ast.Tuple, ast.List)):
        return [name for element in node.elts for name in _target_names(element)]
    return []


def _comment_doc(text: str, line: int) -> str:
    """Contiguous `#` comment lines immediately above a 1-based source line."""
    lines = text.split("\n")
    parts: list[str] = []
    cursor = line - 1
    while cursor >= 1:
        raw = lines[cursor - 1].strip()
        if not raw.startswith("#"):
            break
        body = raw.lstrip("#").strip()
        if not body.startswith(("!", "-*-")):
            parts.append(body)
        cursor -= 1
    return " ".join(reversed(parts))


def _facts(tree: ast.Module, text: str, rel: str) -> tuple[list[dict], list[dict], list[dict]]:
    failures: list[dict] = []
    invariants: list[dict] = []
    calls: list[dict] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and node.exc is not None:
            kind = _name_of(node.exc)
            if not kind:
                continue
            reason = ""
            if isinstance(node.exc, ast.Call) and node.exc.args:
                first = node.exc.args[0]
                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                    reason = " ".join(first.value.split())[:REASON_LIMIT]
            failures.append(
                {"type": kind, "mode": "raise", "reason": reason, "rel": rel, "line": node.lineno}
            )
        elif isinstance(node, ast.Assert):
            condition = ast.unparse(node.test)
            if isinstance(node.msg, ast.Constant) and isinstance(node.msg.value, str):
                condition = f"{condition} — {node.msg.value}"
            invariants.append(
                {
                    "kind": "assert",
                    "text": condition[:INVARIANT_LIMIT],
                    "rel": rel,
                    "line": node.lineno,
                }
            )
    for row in _rule_comments(text):
        invariants.append({**row, "rel": rel})
    for owner in [tree, *[n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]]:
        body = owner.body if isinstance(owner, ast.ClassDef) else tree.body
        for node in body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for child in ast.walk(node):
                if not isinstance(child, ast.Call) or not isinstance(child.func, ast.Attribute):
                    continue
                receiver = child.func.value
                if (
                    isinstance(receiver, ast.Name)
                    and receiver.id[:1].isupper()
                    and isinstance(child.func.attr, str)
                ):
                    calls.append(
                        {
                            "entry": node.name,
                            "entry_line": node.lineno,
                            "call": f"{receiver.id}.{child.func.attr}",
                            "line": child.lineno,
                            "rel": rel,
                        }
                    )
    failures.sort(key=lambda row: row["line"])
    invariants.sort(key=lambda row: row["line"])
    calls.sort(key=lambda row: (row["entry_line"], row["line"]))
    return failures, invariants, calls


class PythonAnalyzer(Analyzer):
    """Digest a Python tree (modules from directories, units from the AST)."""

    name = "python"
    suffixes = (".py",)
    invariant_words = INVARIANT_WORDS

    def parse(self, path: str) -> Module:
        text = ""
        try:
            text = _fsutil.read_text_raw(path)
            tree = ast.parse(text)
        except (OSError, SyntaxError):
            return Module(
                package="unparsed",
                path=os.path.dirname(os.path.relpath(path)),
                summary="unparsed",
                lines=text.count("\n") + 1 if text else 0,
            )
        rel = os.path.relpath(path)
        module_doc = first_sentence(ast.get_docstring(tree) or "")
        units: list[Unit] = []
        deps: dict[str, int] = {}
        lines = text.count("\n") + 1
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                methods = [
                    n.name
                    for n in node.body
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and not n.name.startswith("_")
                ]
                method_lines = {
                    n.name: n.lineno
                    for n in node.body
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and not n.name.startswith("_")
                }
                units.append(
                    Unit(
                        name=node.name,
                        file=os.path.basename(path),
                        lines=(getattr(node, "end_lineno", node.lineno) - node.lineno + 1),
                        public=not node.name.startswith("_"),
                        kind="class",
                        summary=first_sentence(ast.get_docstring(node) or ""),
                        api=methods,
                        api_lines=method_lines,
                        rel=rel,
                    )
                )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name.startswith("_"):
                    continue
                units.append(
                    Unit(
                        name=node.name,
                        file=os.path.basename(path),
                        lines=(getattr(node, "end_lineno", node.lineno) - node.lineno + 1),
                        public=True,
                        kind="function",
                        summary=first_sentence(ast.get_docstring(node) or ""),
                        api=[node.name],
                        api_lines={node.name: node.lineno},
                        rel=rel,
                    )
                )
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for name in [n for target in targets for n in _target_names(target)]:
                    if name.startswith("_") or not name.isupper():
                        continue
                    units.append(
                        Unit(
                            name=name,
                            file=os.path.basename(path),
                            lines=(getattr(node, "end_lineno", node.lineno) - node.lineno + 1),
                            public=True,
                            kind="constant",
                            summary=first_sentence(_comment_doc(text, node.lineno)),
                            api=[],
                            api_lines={},
                            rel=rel,
                        )
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                head = node.module.split(".")[0]
                deps[head] = deps.get(head, 0) + 1
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    head = alias.name.split(".")[0]
                    deps[head] = deps.get(head, 0) + 1
        failures, invariants, calls = _facts(tree, text, rel)
        return Module(
            package=self.package_of("", path),
            path=os.path.dirname(os.path.relpath(path)).replace(os.sep, "/"),
            summary=module_doc,
            lines=lines,
            depends_on=deps,
            units=units,
            failures=failures,
            invariants=invariants,
            calls=calls,
        )
