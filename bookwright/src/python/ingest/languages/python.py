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
from lib import _config, _fsutil, _sourceclass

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


def _package_aliases(packages: set[str]) -> dict[str, str]:
    """Project packages reachable by dropping a layout prefix (`src.pkg` -> `pkg`).

    Only unambiguous suffixes are registered: two packages that share a suffix
    (`a.util`, `b.util`) keep no alias for `util`, so an external import with that
    name is not guessed onto either one.
    """
    candidates: dict[str, set[str]] = {}
    for package in packages:
        parts = package.split(".")
        for start in range(1, len(parts)):
            suffix = ".".join(parts[start:])
            if suffix:
                candidates.setdefault(suffix, set()).add(package)
    return {suffix: next(iter(owners)) for suffix, owners in candidates.items() if len(owners) == 1}


def _resolve_package(packages: set[str], dotted: str, aliases: dict[str, str] | None = None) -> str:
    """Longest project package a dotted module path names, '' if external."""
    parts = [part for part in dotted.split(".") if part]
    for end in range(len(parts), 0, -1):
        candidate = ".".join(parts[:end])
        if candidate in packages:
            return candidate
    alias_map = aliases or {}
    for end in range(len(parts), 0, -1):
        candidate = ".".join(parts[:end])
        if candidate in alias_map:
            return alias_map[candidate]
    return ""


def _import_nodes(tree: ast.Module) -> list[dict]:
    """Imports anywhere in the module: nested in `if`/`try`/functions too.

    A conditional import (`try: ... except ImportError:`, `if TYPE_CHECKING:`) or a
    lazy function-local import is still a dependency the module declares; walking
    only ``tree.body`` dropped it. Nodes are ordered by source position so the
    resulting dependency counts are deterministic.
    """
    nodes = [node for node in ast.walk(tree) if isinstance(node, (ast.ImportFrom, ast.Import))]
    nodes.sort(key=lambda node: (getattr(node, "lineno", 0), getattr(node, "col_offset", 0)))
    out: list[dict] = []
    for node in nodes:
        if isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module == "__future__":
                continue
            out.append(
                {
                    "module": node.module or "",
                    "level": node.level,
                    "names": [alias.name for alias in node.names],
                }
            )
        else:
            for alias in node.names:
                if alias.name == "__future__":
                    continue
                out.append({"module": alias.name, "level": 0, "names": []})
    return out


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


def _base_names(node: ast.ClassDef) -> set[str]:
    names: set[str] = set()
    for base in node.bases:
        try:
            raw = ast.unparse(base)
        except Exception:
            continue
        names.add(raw.split("[", 1)[0].split(".")[-1].strip())
    return names


def _class_methods(node: ast.ClassDef) -> set[str]:
    return {
        item.name
        for item in node.body
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not item.name.startswith("_")
    }


def _interface_facts(tree: ast.Module) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    interfaces: dict[str, set[str]] = {}
    classes: dict[str, set[str]] = {}
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        methods = _class_methods(node)
        bases = _base_names(node)
        if bases & {"Protocol", "ABC", "ABCMeta"}:
            interfaces[node.name] = methods
        else:
            classes[node.name] = methods
    return interfaces, classes


class PythonAnalyzer(Analyzer):
    """Digest a Python tree (modules from directories, units from the AST)."""

    name = "python"
    suffixes = (".py",)
    invariant_words = INVARIANT_WORDS

    def tree_context(self, root: str) -> object:
        """Project package map and Protocol/ABC interface implementations."""
        packages: set[str] = set()
        module_packages: dict[str, set[str]] = {}
        interfaces: dict[str, dict[str, set[str]]] = {}
        classes: dict[str, dict[str, set[str]]] = {}
        for path in self.discover(root):
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if _sourceclass.is_nonproduction_path(rel) or _sourceclass.is_test_filename(rel):
                continue
            parts = _package_parts(root, path)
            package = ".".join(parts) or self.package_of(root, path)
            packages.add(package)
            stem = os.path.splitext(os.path.basename(path))[0]
            if stem != "__init__":
                module_packages.setdefault(stem, set()).add(package)
            try:
                tree = ast.parse(_fsutil.read_text_raw(path))
            except (OSError, SyntaxError):
                continue
            ifaces, concrete = _interface_facts(tree)
            interfaces.setdefault(package, {}).update(ifaces)
            classes.setdefault(package, {}).update(concrete)
        impls: dict[str, list[dict]] = {}
        for package, ifaces in interfaces.items():
            rows: list[dict] = []
            for iface, needed in sorted(ifaces.items()):
                if not needed:
                    continue
                found = sorted(
                    name
                    for name, have in classes.get(package, {}).items()
                    if name != iface and needed <= have
                )
                if found:
                    rows.append(
                        {
                            "interface": iface,
                            "methods": sorted(needed),
                            "implementers": found,
                        }
                    )
            if rows:
                impls[package] = rows
        return {
            "packages": packages,
            "aliases": _package_aliases(packages),
            "module_packages": {stem: sorted(owners) for stem, owners in module_packages.items()},
            "interface_impls": impls,
        }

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
                lines=max(1, len(text.splitlines())) if text else 0,
            )
        rel = os.path.relpath(path)
        module_doc = first_sentence(ast.get_docstring(tree) or "")
        units: list[Unit] = []
        lines = max(1, len(text.splitlines()))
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
        raw_imports = _import_nodes(tree)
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
        aliases: dict[str, str] = {}
        module_packages: dict[str, set[str]] = {}
        if isinstance(context, dict):
            package_map = {str(name) for name in (context.get("packages") or ())}
            aliases = dict(context.get("aliases") or {})
            module_packages = {
                str(stem): {str(owner) for owner in (owners or ())}
                for stem, owners in (context.get("module_packages") or {}).items()
            }
        if package_map and not aliases:
            aliases = _package_aliases(package_map)
        prefix = str(_config.SOURCES.get("package_prefix") or "").strip()
        deps: dict[str, int] = {}
        for raw in fragment.imports:
            targets: set[str] = set()
            for dotted in _import_modules(raw, parts):
                candidates = [dotted]
                if prefix and dotted.startswith(prefix + "."):
                    candidates.append(dotted[len(prefix) + 1 :])
                resolved = next(
                    (
                        found
                        for candidate in candidates
                        if (found := _resolve_package(package_map, candidate, aliases))
                    ),
                    "",
                )
                if resolved:
                    if resolved != package:
                        targets.add(resolved)
                    continue
                head = dotted.split(".")[0]
                owners = module_packages.get(head) or set()
                if owners:
                    owner = (
                        package
                        if package in owners
                        else (next(iter(owners)) if len(owners) == 1 else "")
                    )
                    if owner:
                        if owner != package:
                            targets.add(owner)
                        continue
                if head and head != package:
                    targets.add(head)
            for target in sorted(targets):
                deps[target] = deps.get(target, 0) + 1
        fragment.depends_on = deps
        if isinstance(context, dict):
            fragment.interface_impls = (context.get("interface_impls") or {}).get(package, [])
        return fragment
