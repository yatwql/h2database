#!/usr/bin/env python3
"""Python analyzer: AST-based modules, classes/functions, docstrings, imports."""

from __future__ import annotations

import ast
import io
import os
import re
import tokenize

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
from ingest.languages._syntax import clip_text
from lib import _fsutil

INVARIANT_WORDS = ("never", "always", "must", "必须", "绝不", "只会")
INVARIANT_LIMIT = 120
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
                blocks.append((start, clip_text(joined, INVARIANT_LIMIT)))
            block = []

    comment_lines: dict[int, str] = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                comment_lines[tok.start[0]] = tok.string.lstrip("#").strip()
    except (IndentationError, tokenize.TokenError):
        comment_lines = {}
    for lineno, raw in enumerate(text.split("\n"), start=1):
        line = raw.strip()
        if lineno in comment_lines and line.startswith("#"):
            if not block:
                start = lineno
            block.append(comment_lines[lineno])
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


def _looks_like_type(name: str) -> bool:
    """PascalCase receiver: `Widget.describe` yes, `KEYMAP.get` is a constant."""
    return bool(name) and name[0].isupper() and "_" not in name and any(ch.islower() for ch in name)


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


def _package_parts(root: str, path: str) -> list[str]:
    """Directory parts of a file relative to the analyzed root."""
    rel_dir = os.path.dirname(os.path.relpath(path, root)).replace(os.sep, "/")
    if rel_dir in ("", "."):
        return []
    return [part for part in rel_dir.split("/") if part and part != "."]


def _resolve_package(packages: set[str], dotted: str) -> str:
    """Longest project package a dotted module path names, '' if external."""
    parts = [part for part in dotted.split(".") if part]
    for end in range(len(parts), 0, -1):
        candidate = ".".join(parts[:end])
        if candidate in packages:
            return candidate
    return ""


def _import_modules(raw: dict, current_parts: list[str]) -> list[str]:
    """Dotted module candidates one import declaration names (relative or absolute)."""
    module = str(raw.get("module") or "").strip(".")
    try:
        level = int(raw.get("level") or 0)
    except (TypeError, ValueError):
        level = 0
    if level <= 0:
        return [module] if module else []
    base = current_parts[: max(0, len(current_parts) - (level - 1))]
    names = [module] if module else [str(n) for n in raw.get("names") or [] if n and n != "*"]
    candidates: list[str] = []
    for name in names:
        parts = [*base, *(part for part in name.split(".") if part)]
        if parts:
            candidates.append(".".join(parts))
    return candidates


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
                    reason = clip_text(" ".join(first.value.split()), REASON_LIMIT)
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
                    "text": clip_text(condition, INVARIANT_LIMIT),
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
                    and _looks_like_type(receiver.id)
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

    def tree_context(self, root: str) -> object:
        """Project package map, shared by every file's import resolution."""
        return {"packages": {self.package_of(root, path) for path in self.discover(root)}}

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
        raw_imports: list[dict] = []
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
                        line=node.lineno,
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
                        line=node.lineno,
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
                            line=node.lineno,
                        )
                    )
            elif isinstance(node, ast.ImportFrom):
                raw_imports.append(
                    {
                        "module": node.module or "",
                        "level": node.level,
                        "names": [alias.name for alias in node.names],
                    }
                )
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    raw_imports.append({"module": alias.name, "level": 0, "names": []})
        failures, invariants, calls = _facts(tree, text, rel)
        raw_deps: dict[str, int] = {}
        for raw in raw_imports:
            module = str(raw.get("module") or "")
            if module:
                head = module.split(".")[0]
                raw_deps[head] = raw_deps.get(head, 0) + 1
        return Module(
            package=self.package_of("", path),
            path=os.path.dirname(os.path.relpath(path)).replace(os.sep, "/"),
            summary=module_doc,
            lines=lines,
            depends_on=raw_deps,
            units=units,
            failures=failures,
            invariants=invariants,
            calls=calls,
            imports=raw_imports,
        )

    def adapt(self, root: str, path: str, fragment: Module, context: object) -> Module:
        """Resolve imports to project package names; keep external roots by head name."""
        parts = _package_parts(root, path)
        package = ".".join(parts) or self.package_of(root, path)
        package_map: set[str] = set()
        if isinstance(context, dict):
            package_map = {str(name) for name in (context.get("packages") or ())}
        deps: dict[str, int] = {}
        for raw in fragment.imports:
            targets: set[str] = set()
            for dotted in _import_modules(raw, parts):
                resolved = _resolve_package(package_map, dotted)
                if resolved:
                    if resolved != package:
                        targets.add(resolved)
                    continue
                head = dotted.split(".")[0]
                if head and head != package:
                    targets.add(head)
            for target in sorted(targets):
                deps[target] = deps.get(target, 0) + 1
        fragment.depends_on = deps
        return fragment
