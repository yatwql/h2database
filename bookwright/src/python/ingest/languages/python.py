#!/usr/bin/env python3
"""Python analyzer: AST-based modules, classes/functions, docstrings, imports."""

from __future__ import annotations

import ast
import builtins
import os
from collections.abc import Mapping

from ingest.languages._base import Analyzer, Capabilities, Module, Unit
from ingest.languages._syntax import (
    INVARIANT_WORDS,
    LexicalSpec,
    comment_invariants,
    doc_summary,
    failure_row,
    invariant_row,
    scan,
)
from lib import _config, _fsutil, _sourceclass

PYTHON_SPEC = LexicalSpec(
    line_comment="#",
    block_start="",
    block_end="",
    strings=('"', "'"),
    multiline=("'''", '"""'),
)


def _rule_comments(text: str) -> list[dict]:
    """Rule-stating Python comment blocks as invariant rows."""
    _code, comments = scan(text, PYTHON_SPEC)
    return comment_invariants(comments, "")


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


_BUILTIN_CALL_NAMES = frozenset(name for name in dir(builtins) if not name.startswith("__"))
# Annotations that name a builtin container/typing helper rather than a receiver type.
_NON_TYPE_ANNOTATIONS = frozenset(
    {
        "Any",
        "Annotated",
        "Callable",
        "ClassVar",
        "Final",
        "Iterable",
        "Iterator",
        "Literal",
        "Mapping",
        "Optional",
        "Sequence",
        "Type",
        "TypeVar",
        "Union",
        "bool",
        "bytearray",
        "bytes",
        "dict",
        "float",
        "frozenset",
        "int",
        "list",
        "object",
        "set",
        "str",
        "tuple",
    }
)


def _annotation_type(node: ast.expr | None) -> str:
    """Receiver type named by an annotation, or '' when it is not a plain type name."""
    if node is None:
        return ""
    if isinstance(node, ast.Name):
        name = node.id
    elif isinstance(node, ast.Attribute):
        name = node.attr
    elif isinstance(node, ast.Constant) and isinstance(node.value, str):
        name = node.value.strip()
    else:
        return ""
    if not name.isidentifier() or name in _NON_TYPE_ANNOTATIONS:
        return ""
    return name


def _constructor_type(node: ast.expr) -> str:
    """Class named by a constructor call such as `Widget(...)` or `pkg.Widget(...)`."""
    if not isinstance(node, ast.Call):
        return ""
    func = node.func
    if isinstance(func, ast.Name):
        name = func.id
    elif isinstance(func, ast.Attribute):
        name = func.attr
    else:
        return ""
    return name if _looks_like_type(name) else ""


def _import_bindings(tree: ast.Module) -> dict[str, str]:
    """Local names bound by `from ... import ...` to the imported callable name."""
    out: dict[str, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or node.module == "__future__":
            continue
        for alias in node.names:
            if alias.name != "*":
                out[alias.asname or alias.name] = alias.name
    return out


def _module_functions(tree: ast.Module) -> set[str]:
    return {
        node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def _parameter_types(node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, str]:
    out: dict[str, str] = {}
    args = node.args
    for arg in [*args.posonlyargs, *args.args, *args.kwonlyargs]:
        type_name = _annotation_type(arg.annotation)
        if type_name:
            out[arg.arg] = type_name
    return out


def _value_type(
    node: ast.expr | None,
    env: Mapping[str, str | None],
    cls_name: str,
    fields: dict[str, str],
) -> str:
    if node is None:
        return ""
    constructor = _constructor_type(node)
    if constructor:
        return constructor
    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id] or ""
        if node.id in ("self", "cls") and cls_name:
            return cls_name
        return ""
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        if node.value.id in ("self", "cls") and cls_name:
            return fields.get(node.attr, "")
    return ""


def _module_type_env(tree: ast.Module) -> dict[str, str]:
    env: dict[str, str] = {}
    for stmt in tree.body:
        targets: list[ast.expr] = []
        annotation: ast.expr | None = None
        value: ast.expr | None = None
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            targets.append(stmt.target)
            annotation, value = stmt.annotation, stmt.value
        elif isinstance(stmt, ast.Assign):
            targets.extend(stmt.targets)
            value = stmt.value
        for target in targets:
            if not isinstance(target, ast.Name):
                continue
            type_name = _annotation_type(annotation) or _value_type(value, env, "", {})
            if type_name:
                env[target.id] = type_name
    return env


def _class_field_types(
    node: ast.ClassDef, class_fields: dict[str, dict[str, str]]
) -> dict[str, str]:
    fields: dict[str, str] = {}
    for stmt in node.body:
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            type_name = _annotation_type(stmt.annotation)
            if type_name:
                fields.setdefault(stmt.target.id, type_name)
        elif isinstance(stmt, ast.Assign):
            type_name = _value_type(stmt.value, {}, node.name, class_fields.get(node.name, {}))
            for target in stmt.targets:
                if isinstance(target, ast.Name) and type_name:
                    fields.setdefault(target.id, type_name)
    for item in node.body:
        if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        env: dict[str, str | None] = dict(_parameter_types(item))
        env["self"] = node.name
        env["cls"] = node.name
        for child in ast.walk(item):
            target = value = None
            annotation = None
            if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Attribute):
                target, annotation, value = child.target, child.annotation, child.value
            elif isinstance(child, ast.Assign):
                for candidate in child.targets:
                    if isinstance(candidate, ast.Attribute):
                        target, value = candidate, child.value
                        break
            if (
                isinstance(target, ast.Attribute)
                and isinstance(target.value, ast.Name)
                and target.value.id in ("self", "cls")
            ):
                type_name = _annotation_type(annotation) or _value_type(
                    value, env, node.name, fields
                )
                if type_name:
                    fields.setdefault(target.attr, type_name)
    return fields


def _expr_type(
    node: ast.expr, env: dict[str, str | None], cls_name: str, fields: dict[str, str]
) -> str:
    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id] or ""
        if node.id in ("self", "cls") and cls_name:
            return cls_name
        return node.id if _looks_like_type(node.id) else ""
    if isinstance(node, ast.Attribute):
        if isinstance(node.value, ast.Name) and node.value.id in ("self", "cls") and cls_name:
            return fields.get(node.attr, "")
        if _looks_like_type(node.attr):
            return node.attr
        return ""
    if isinstance(node, ast.Call):
        return _constructor_type(node)
    return ""


def _call_rows(tree: ast.Module, rel: str, bare_allow: set[str] | None = None) -> list[dict]:
    """Call edges: `self`/typed receivers, static calls, constructors and bare functions.

    A receiver type comes from `self`/`cls`, a parameter or local annotation, a
    constructor call, or a class field on `self`. `Widget.describe(...)` keeps
    the class-name receiver; `CONFIG_MAP.get(...)` is not a class call. Bare
    calls are gated to project functions (a tree-wide allow-list in `adapt`, or
    local definitions plus imports for a single-file parse) so builtins and
    external libraries do not drown the call table.
    """
    local_functions = _module_functions(tree)
    import_bindings = _import_bindings(tree)
    if bare_allow is None:
        allowed_bare = set(local_functions) | set(import_bindings.values())
    else:
        allowed_bare = set(bare_allow) | local_functions
    module_env = _module_type_env(tree)
    class_fields: dict[str, dict[str, str]] = {}
    for cls in ast.walk(tree):
        if isinstance(cls, ast.ClassDef):
            class_fields.setdefault(cls.name, _class_field_types(cls, class_fields))
    rows: list[dict] = []
    seen: set[tuple[str, int, str]] = set()

    def emit(entry: str, entry_line: int, label: str, line: int) -> None:
        if not label or label == entry:
            return
        key = (entry, line, label)
        if key in seen:
            return
        seen.add(key)
        rows.append(
            {"entry": entry, "entry_line": entry_line, "call": label, "line": line, "rel": rel}
        )

    for owner, body in [(None, tree.body)] + [
        (cls, cls.body) for cls in ast.walk(tree) if isinstance(cls, ast.ClassDef)
    ]:
        for node in body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            cls_name = owner.name if isinstance(owner, ast.ClassDef) else ""
            fields = class_fields.get(cls_name, {})
            base_env: dict[str, str | None] = dict(module_env)
            base_env.update(_parameter_types(node))
            if cls_name:
                base_env["self"] = cls_name
                base_env["cls"] = cls_name
            calls: list[ast.Call] = []
            bindings: list[tuple[int, int, ast.expr, ast.expr | None, ast.expr | None]] = []
            for child in ast.walk(node):
                if isinstance(child, ast.Call):
                    calls.append(child)
                elif isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
                    bindings.append(
                        (
                            child.lineno,
                            child.col_offset,
                            child.target,
                            child.annotation,
                            child.value,
                        )
                    )
                elif isinstance(child, ast.Assign):
                    for target in child.targets:
                        if isinstance(target, ast.Name):
                            bindings.append(
                                (target.lineno, target.col_offset, target, None, child.value)
                            )
            calls.sort(key=lambda call: (call.lineno, call.col_offset))
            bindings.sort(key=lambda item: (item[0], item[1]))
            env = dict(base_env)
            cursor = 0
            for call in calls:
                where = (call.lineno, call.col_offset)
                while cursor < len(bindings) and (bindings[cursor][0], bindings[cursor][1]) < where:
                    _lineno, _col, target, annotation, value = bindings[cursor]
                    type_name = _annotation_type(annotation) or _value_type(
                        value, env, cls_name, fields
                    )
                    if isinstance(target, ast.Name):
                        env[target.id] = type_name or None
                    cursor += 1
                func = call.func
                if isinstance(func, ast.Attribute):
                    receiver = _expr_type(func.value, env, cls_name, fields)
                    if not receiver or not isinstance(func.attr, str):
                        continue
                    if (
                        isinstance(func.value, ast.Name)
                        and func.value.id in ("self", "cls")
                        and func.attr == node.name
                    ):
                        continue
                    emit(node.name, node.lineno, f"{receiver}.{func.attr}", call.lineno)
                elif isinstance(func, ast.Name):
                    name = func.id
                    if name in _BUILTIN_CALL_NAMES or not (name[:1].islower() or name[:1] == "_"):
                        continue
                    target = name if name in local_functions else import_bindings.get(name, name)
                    if target not in allowed_bare or target == node.name:
                        continue
                    emit(node.name, node.lineno, target, call.lineno)
    rows.sort(key=lambda row: (row["entry_line"], row["line"]))
    return rows


def _declarations(tree: ast.Module, rel: str) -> list[dict]:
    """Every function/method declaration, including private helpers, for path resolution."""
    rows: list[dict] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            rows.append({"owner": "", "name": node.name, "rel": rel, "line": node.lineno})
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    rows.append(
                        {"owner": node.name, "name": item.name, "rel": rel, "line": item.lineno}
                    )
    return rows


def _facts(tree: ast.Module, text: str, rel: str) -> tuple[list[dict], list[dict], list[dict]]:
    failures: list[dict] = []
    invariants: list[dict] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and node.exc is not None:
            kind = _name_of(node.exc)
            if not kind:
                continue
            reason = ""
            if isinstance(node.exc, ast.Call) and node.exc.args:
                first = node.exc.args[0]
                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                    reason = first.value
            failures.append(failure_row(kind, "raise", reason, rel, node.lineno))
        elif isinstance(node, ast.Assert):
            condition = ast.unparse(node.test)
            if isinstance(node.msg, ast.Constant) and isinstance(node.msg.value, str):
                condition = f"{condition} — {node.msg.value}"
            invariants.append(invariant_row("assert", condition, rel, node.lineno))
    for row in _rule_comments(text):
        invariants.append({**row, "rel": rel})
    failures.sort(key=lambda row: row["line"])
    invariants.sort(key=lambda row: row["line"])
    return failures, invariants, _call_rows(tree, rel)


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
    lexical_spec = PYTHON_SPEC
    capabilities = Capabilities(
        package="directory",
        visibility="naming",
        dependencies="imports",
        failures=("raise",),
        invariants=("assert", "comment"),
        calls=True,
        docs=("module", "unit"),
    )

    def tree_context(self, root: str) -> object:
        """Project package map and Protocol/ABC interface implementations."""
        packages: set[str] = set()
        module_packages: dict[str, set[str]] = {}
        interfaces: dict[str, dict[str, set[str]]] = {}
        classes: dict[str, dict[str, set[str]]] = {}
        functions: set[str] = set()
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
            functions.update(_module_functions(tree))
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
            "functions": sorted(functions),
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
        module_doc = doc_summary(ast.get_docstring(tree) or "")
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
                        summary=doc_summary(ast.get_docstring(node) or ""),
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
                        summary=doc_summary(ast.get_docstring(node) or ""),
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
                            summary=doc_summary(_comment_doc(text, node.lineno)),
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
            declarations=_declarations(tree, rel),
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
            try:
                tree = ast.parse(_fsutil.read_text_raw(path))
            except (OSError, SyntaxError):
                tree = None
            if tree is not None:
                fragment.calls = _call_rows(
                    tree,
                    os.path.relpath(path),
                    bare_allow=set(str(name) for name in (context.get("functions") or ())),
                )
        return fragment
