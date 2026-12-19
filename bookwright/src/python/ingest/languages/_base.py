#!/usr/bin/env python3
"""Language-agnostic contract for source digests.

An analyzer turns one source tree into the inventory shape the rest of the
pipeline consumes:

    {package/module: {path, summary, files, lines, depends_on,
                      failures: [{type, mode, reason, rel, line}],
                      invariants: [{kind, text, rel, line}],
                      classes: [{name, file, lines, public, kind, summary,
                                 public_methods, api}]}}

`failures` are what the package raises (a `throw` site or a declared `throws`) and
`invariants` are the statements and comments that pin a rule down. Both are empty for a
language that does not extract them: an empty list says "nothing recorded", and every
consumer renders it as an empty block instead of failing. `invariant_words` is the word
list the comment scan matched — the rows are what a keyword filter found, and the block
that prints them says so.

Analyzers only read the tree; parsing is per language and never shared.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from lib import _sourceclass

FIRST_SENTENCE = re.compile(r"[.!?。！？]+[\"')\]}」』】》〉）]*")
_DOTTED_INITIALISM = re.compile(r"(?:^|[^A-Za-z0-9.])(?:[A-Za-z]\.){2,}$")
# At most this many unresolved call rows per package reach the outline: one node of
# "static resolution stopped here" is a finding; thousands are noise from dependencies.
BROKEN_PATH_LIMIT = 16


def first_sentence(text: str, limit: int = 220) -> str:
    """First sentence of a doc comment, whitespace-normalised."""
    body = " ".join(text.split())
    if not body or limit <= 0:
        return ""
    for match in FIRST_SENTENCE.finditer(body):
        end = match.end()
        token = match.group()
        if any(ch in "。！？" for ch in token):
            return body[:end][:limit]
        if end < len(body) and not body[end].isspace():
            continue
        if token == "." and _DOTTED_INITIALISM.search(body[:end]):
            continue
        return body[:end][:limit]
    return body[:limit]


@dataclass
class Unit:
    """One declared type (class / struct / trait / enum)."""

    name: str
    file: str
    lines: int
    public: bool
    kind: str
    summary: str = ""
    api: list[str] = field(default_factory=list)
    api_lines: dict[str, int] = field(default_factory=dict)
    rel: str = ""
    line: int = 0

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "file": self.file,
            "rel": self.rel,
            "line": self.line,
            "lines": self.lines,
            "public": self.public,
            "kind": self.kind,
            "summary": self.summary,
            "public_methods": len(self.api),
            "api": sorted(set(self.api))[:24],
            "api_lines": dict(sorted(self.api_lines.items())[:24]),
        }


@dataclass
class Module:
    """One package (Java) or module directory (Python/Rust)."""

    package: str
    path: str
    summary: str = ""
    files: int = 0
    lines: int = 0
    depends_on: dict[str, int] = field(default_factory=dict)
    units: list[Unit] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)
    invariants: list[dict] = field(default_factory=list)
    # `entry -> call` rows a language adapter observed in method bodies, unresolved: only a
    # walk over the whole tree can say whether the called method is in this codebase, so the
    # resolution happens once, in `analyze`, not per file.
    calls: list[dict] = field(default_factory=list)
    # Raw import declarations an adapter resolves against the analyzed root in `adapt`.
    imports: list[dict] = field(default_factory=list)

    def as_dict(
        self, paths: list[dict] | None = None, keep_dependencies: set[str] | None = None
    ) -> dict:
        units = [u.as_dict() for u in sorted(self.units, key=lambda u: -u.lines)]
        ordered = sorted(self.depends_on.items(), key=lambda kv: -kv[1])
        selected = ordered[:8]
        keep = keep_dependencies or set()
        selected += [item for item in ordered[8:] if item[0] in keep]
        return {
            "path": self.path,
            "summary": self.summary,
            "files": self.files,
            "lines": self.lines,
            "depends_on": dict(selected),
            "failures": self.failures,
            "invariants": self.invariants,
            "paths": paths or [],
            "classes": units,
            "public_classes": [u["name"] for u in units if u["public"]],
        }


def _method_index(modules: dict[str, Module]) -> dict[tuple[str, str], dict]:
    """`(class, method) -> {rel, line}` for every public method the tree declares."""
    index: dict[tuple[str, str], dict] = {}
    for module in modules.values():
        for unit in module.units:
            for name, line in unit.api_lines.items():
                index.setdefault((unit.name, name), {"rel": unit.rel, "line": line})
    return index


def _call_target(call: str) -> tuple[str, str]:
    """`(Type, method)` a call row names; a bare name has no owner."""
    parts = call.split(".") if call else []
    if len(parts) >= 2:
        return parts[0], parts[-1]
    if len(parts) == 1:
        return "", parts[0]
    return "", ""


def _call_label(target: tuple[str, str]) -> str:
    return ".".join(part for part in target if part)


def _keep_earliest(
    table: dict[tuple[str, object], dict], key: tuple[str, object], row: dict
) -> None:
    current = table.get(key)
    if current is None or row.get("line", 0) < current.get("line", 0):
        table[key] = row


def _callers_index(
    modules: dict[str, Module],
) -> tuple[dict[tuple[str, object], dict], dict[tuple[str, object], dict]]:
    """First call row per method, by declaration line and by name as a fallback."""
    by_line: dict[tuple[str, object], dict] = {}
    by_name: dict[tuple[str, object], dict] = {}
    for module in modules.values():
        for row in module.calls:
            _keep_earliest(by_line, (row["rel"], row.get("entry_line")), row)
            _keep_earliest(by_name, (row["rel"], row["entry"]), row)
    return by_line, by_name


def _follow_chain(
    row: dict,
    index: dict[tuple[str, str], dict],
    callers: dict[tuple[str, object], dict],
    callers_by_name: dict[tuple[str, object], dict],
    hops: int,
) -> tuple[list[dict], str]:
    call = row.get("call", "")
    chain = [{"call": call, "rel": row["rel"], "line": row["line"]}]
    target = _call_target(call)
    seen: set[tuple[str, str]] = set()
    for _ in range(hops):
        if target in seen:
            break
        where = index.get(target)
        if where is None:
            return chain, _call_label(target)
        is_entry_self = (
            len(chain) == 1
            and target[1] == row.get("entry")
            and where["rel"] == row["rel"]
            and where["line"] == row.get("entry_line")
        )
        if is_entry_self:
            break
        seen.add(target)
        chain.append({"call": _call_label(target), "rel": where["rel"], "line": where["line"]})
        nxt = callers.get((where["rel"], where["line"])) or callers_by_name.get(
            (where["rel"], target[1])
        )
        if nxt is None:
            break
        next_target = _call_target(nxt.get("call", ""))
        if next_target == target:
            break
        target = next_target
    return chain, ""


def resolve_paths(
    modules: dict[str, Module],
    package: str,
    hops: int = 3,
    indexes: tuple[dict, dict, dict] | None = None,
) -> list[dict]:
    """Entry → sink chains the tree can prove, for one package.

    A call row says "this method calls `Type.method(` on line N". Whether `Type.method` is
    in this codebase is only knowable once every file has been read, so the chain is built
    here: follow each call to the declaring method's own first call, up to `hops`, and stop
    where the target is not in the tree. `broken_at` names the call that stopped it — the
    static resolution broke there, and the block says so instead of guessing a target.
    """
    if indexes is None:
        index = _method_index(modules)
        # where a method's own body first calls out of its class: following the chain means
        # asking "what does this method call", which the call rows already say by entry name
        # and declaration line (same-named methods can live in one file)
        callers, callers_by_name = _callers_index(modules)
    else:
        index, callers, callers_by_name = indexes
    module = modules[package]
    out: list[dict] = []
    for row in module.calls:
        chain, broken = _follow_chain(row, index, callers, callers_by_name, hops)
        # a chain that never left the first call is still worth a row when the walk was cut
        # short: "静态解析中断于 X" is the finding, and dropping it would hide the break
        if len(chain) < 2 and not broken:
            continue
        out.append(
            {
                "entry": row["entry"],
                "entry_rel": row["rel"],
                "entry_line": row["entry_line"],
                "sink": chain[-1]["call"],
                "sink_rel": chain[-1]["rel"],
                "sink_line": chain[-1]["line"],
                "hops": len(chain) - 1,
                "broken_at": broken,
            }
        )
    ordered = sorted(out, key=lambda p: (-p["hops"], p["entry"], p["entry_line"]))
    # Every unresolved external call would otherwise become a row; keep the proven chains
    # and a bounded slice of break points so a large tree does not drown the outline.
    broken = [row for row in ordered if row.get("broken_at")]
    if len(broken) > BROKEN_PATH_LIMIT:
        broken = broken[:BROKEN_PATH_LIMIT]
    kept = [row for row in ordered if not row.get("broken_at")] + broken
    return sorted(kept, key=lambda p: (-p["hops"], p["entry"], p["entry_line"]))


def coordinate_path(root: str, rel: str) -> str:
    """A unit's path restated as a coordinate: relative to the analyzed root, `/`-separated.

    A coordinate cell in the book is `包路径/文件名:行号` (`a/b/Widget.java:12`), the shape
    FR-03 declares. The parsers hand back a path relative to the working directory, which
    names the checkout layout (`<repo>/src/main/a/b/...`) instead of the package — a path
    the reader cannot follow without knowing where the tree was mounted, and a fourth
    convention next to the two the manuscript already writes.
    """
    try:
        inside = os.path.relpath(os.path.abspath(rel), os.path.abspath(root))
    except ValueError:
        return rel.replace(os.sep, "/")
    if inside == os.pardir or inside.startswith(os.pardir + os.sep):
        return rel.replace(os.sep, "/")
    return inside.replace(os.sep, "/")


def coordinates(root: str, rows: list[dict]) -> list[dict]:
    """Failure/invariant rows with `rel` restated as a coordinate path.

    The same rewrite a unit gets: a row's file is printed in the book as `文件:行号`, so
    it leaves the adapter in the convention the manuscript already reads.
    """
    return [{**row, "rel": coordinate_path(root, row["rel"])} for row in rows]


def _internal_dependencies(module: Module, package_view: dict) -> set[str]:
    """Dependency targets that resolve to another package in this tree."""
    from ingest import source_model  # noqa: PLC0415 - keeps the import graph one-way

    return {
        target
        for target in module.depends_on
        if source_model.resolve_dependency(target, package_view, exclude=module.package)[1]
    }


class Analyzer:
    """Base analyzer: subclasses implement the language-specific hooks."""

    name = "base"
    suffixes: tuple[str, ...] = ()
    # The words a comment scan matches to decide it states a rule, when the language
    # extracts comment invariants. The inventory carries them so the block that prints the
    # rows can say what they were selected by: a keyword filter is not a complete list of
    # the rules a source states, and a table that says "all" without saying "matched by
    # these words" claims more than the scan did. Empty for a language that has none.
    invariant_words: tuple[str, ...] = ()
    # The file whose doc comment speaks for the whole package or module, when the
    # language has one (Java's `package-info.java`). Naming it keeps a class doc from
    # standing in for its package: the package then says whatever that file says,
    # including nothing.
    module_doc_file = ""

    def package_of(self, root: str, path: str) -> str:
        """Package/module name for a file (default: its directory path)."""
        rel = os.path.dirname(os.path.relpath(path, root))
        return rel.replace(os.sep, ".") or "root"

    def parse(self, path: str) -> Module:
        """Parse one file into a Module fragment."""
        raise NotImplementedError

    def tree_context(self, root: str) -> object:
        """Tree-wide facts an adapter needs before merging per-file fragments.

        The default is ``None``. A language whose visibility or API surface is
        declared in another file (C headers) computes it once here; the digest
        loop itself stays in this class.
        """
        return None

    def adapt(self, root: str, path: str, fragment: Module, context: object) -> Module:
        """Hook for tree-level adjustments to one file's fragment (default: none)."""
        return fragment

    def analyze(self, root: str) -> dict:
        """Digest the whole tree into the inventory structure."""
        modules: dict[str, Module] = {}
        context = self.tree_context(root)
        for path in self.discover(root):
            fragment = self.adapt(root, path, self.parse(path), context)
            # the package/module name is resolved against the analyzed root
            key = self.package_of(root, path) or fragment.package
            target = modules.setdefault(
                key, Module(package=key, path=coordinate_path(root, os.path.dirname(path)))
            )
            speaks_for_module = (
                not self.module_doc_file or os.path.basename(path) == self.module_doc_file
            )
            if speaks_for_module:
                target.summary = target.summary or fragment.summary
            target.files += 1
            target.lines += fragment.lines
            # every `rel` leaves here as a coordinate path: the fact blocks and the
            # coordinate appendix print it verbatim as `文件:行号`
            for unit in fragment.units:
                unit.rel = coordinate_path(root, unit.rel)
            known = {unit.name for unit in target.units}
            for unit in fragment.units:
                if unit.name in known:
                    continue
                known.add(unit.name)
                target.units.append(unit)
            target.failures.extend(coordinates(root, fragment.failures))
            target.invariants.extend(coordinates(root, fragment.invariants))
            target.calls.extend(coordinates(root, fragment.calls))
            for dep, count in fragment.depends_on.items():
                if dep != key:
                    target.depends_on[dep] = target.depends_on.get(dep, 0) + count
        package_view = {name: {"path": module.path} for name, module in sorted(modules.items())}
        indexes = (_method_index(modules), *_callers_index(modules))
        return {
            "root": os.path.abspath(root),
            "language": self.name,
            "invariant_words": list(self.invariant_words),
            "totals": {
                "packages": len(modules),
                "files": sum(m.files for m in modules.values()),
                "lines": sum(m.lines for m in modules.values()),
            },
            "packages": {
                name: module.as_dict(
                    resolve_paths(modules, name, indexes=indexes),
                    keep_dependencies=_internal_dependencies(module, package_view),
                )
                for name, module in sorted(modules.items())
            },
        }

    def discover(self, root: str) -> list[str]:
        """Every source file under ``root`` with a recognised suffix.

        Dependency, build and cache directories are pruned so a local virtualenv or
        build copy never joins the project inventory.
        """
        found: list[str] = []
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if not _sourceclass.is_artifact_dir(d))
            for name in files:
                if name.endswith(self.suffixes):
                    found.append(os.path.join(dirpath, name))
        return sorted(found)
