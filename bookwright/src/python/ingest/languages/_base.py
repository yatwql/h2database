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
from dataclasses import dataclass, field

from ingest.languages import _syntax
from lib import _fsutil, _sourceclass

# Re-exported for adapters and tests that import the doc-summary shape from the base.
first_sentence = _syntax.first_sentence

# At most this many unresolved call rows per package reach the outline: one node of
# "static resolution stopped here" is a finding; thousands are noise from dependencies.
BROKEN_PATH_LIMIT = 16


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
    api_summaries: dict[str, str] = field(default_factory=dict)
    method_lines: dict[str, int] = field(default_factory=dict)
    fields: list[dict] = field(default_factory=list)
    rel: str = ""
    line: int = 0

    def as_dict(self) -> dict:
        api = sorted(set(self.api))
        return {
            "name": self.name,
            "file": self.file,
            "rel": self.rel,
            "line": self.line,
            "lines": self.lines,
            "public": self.public,
            "kind": self.kind,
            "summary": self.summary,
            "public_methods": len(api),
            "api": api,
            "api_lines": dict(sorted(self.api_lines.items())),
            **(
                {"api_summaries": dict(sorted(self.api_summaries.items()))}
                if self.api_summaries
                else {}
            ),
            **(
                {"method_lines": dict(sorted(self.method_lines.items()))}
                if self.method_lines
                else {}
            ),
            **({"fields": [dict(row) for row in self.fields]} if self.fields else {}),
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
    # Comment sentences that state a design rationale (why this choice, what it costs).
    rationales: list[dict] = field(default_factory=list)
    # `entry -> call` rows a language adapter observed in method bodies, unresolved: only a
    # walk over the whole tree can say whether the called method is in this codebase, so the
    # resolution happens once, in `analyze`, not per file.
    calls: list[dict] = field(default_factory=list)
    # Raw import declarations an adapter resolves against the analyzed root in `adapt`.
    imports: list[dict] = field(default_factory=list)
    # Actual line count per production file (root-relative coordinate path), so
    # consumers can quote a file's real size instead of summing unit spans.
    file_lines: dict[str, int] = field(default_factory=dict)
    # Every declared function/method coordinate, including unexported helpers that are
    # not part of the public API surface. Cross-file chain resolution needs these so a
    # path can follow `Type.privateHelper` instead of stopping as broken one hop in.
    declarations: list[dict] = field(default_factory=list)
    # Interface -> concrete implementers inferred from method sets (Go adapter today).
    interface_impls: list[dict] = field(default_factory=list)

    def as_dict(
        self, paths: list[dict] | None = None, keep_dependencies: set[str] | None = None
    ) -> dict:
        units = [u.as_dict() for u in sorted(self.units, key=lambda u: -u.lines)]
        # Every import stays in the inventory: a truncated dependency map made a package
        # that imports 16 standard-library packages report 8 and disagree with its own
        # source. `keep_dependencies` remains accepted for API compatibility.
        ordered = sorted(self.depends_on.items(), key=lambda kv: (-kv[1], kv[0]))
        selected = list(ordered)
        data = {
            "path": self.path,
            "summary": self.summary,
            "files": self.files,
            "lines": self.lines,
            "file_lines": dict(sorted(self.file_lines.items())),
            "depends_on": dict(selected),
            "failures": self.failures,
            "invariants": self.invariants,
            "paths": paths or [],
            "classes": units,
            "public_classes": [u["name"] for u in units if u["public"]],
        }
        if self.rationales:
            data["rationales"] = self.rationales
        if self.interface_impls:
            data["interface_impls"] = self.interface_impls
        return data


def _method_index(modules: dict[str, Module]) -> dict[tuple[str, str], list[dict]]:
    """`(owner, method) -> candidate declarations` across the tree.

    Declarations supplied by the adapter include private/static/local helpers; the
    `api_lines` fallback keeps older adapters and hand-built test modules working. A
    package-level function is indexed under `("", name)` so a bare call can resolve.
    Same-named declarations stay as candidates so a package-local target beats a copy
    elsewhere in the tree (for example a CLI package that copies a source type).
    """
    index: dict[tuple[str, str], list[dict]] = {}

    def add(key: tuple[str, str], row: dict) -> None:
        index.setdefault(key, []).append(row)

    for module in modules.values():
        package = str(module.package or "")
        for unit in module.units:
            for name, line in unit.api_lines.items():
                add((unit.name, name), {"rel": unit.rel, "line": line, "package": package})
                if unit.kind == "function":
                    add(("", name), {"rel": unit.rel, "line": line, "package": package})
        for row in module.declarations:
            owner = str(row.get("owner") or "")
            name = str(row.get("name") or "")
            rel = str(row.get("rel") or "")
            line = row.get("line")
            if not name or not rel:
                continue
            try:
                lineno = int(line or 0)
            except (TypeError, ValueError):
                lineno = 0
            add((owner, name), {"rel": rel, "line": lineno, "package": package})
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
    index: dict[tuple[str, str], list[dict]],
    callers: dict[tuple[str, object], dict],
    callers_by_name: dict[tuple[str, object], dict],
    hops: int,
    package: str = "",
) -> tuple[list[dict], dict, str]:
    """Resolve one call row into call-site steps plus the sink declaration.

    Every step keeps the coordinate of the call site that proves the hop (the caller
    line carrying the call), never the callee's declaration line. The sink row separately
    keeps the callee declaration so readers can still open the landed implementation.
    """
    call = row.get("call", "")
    pending = {"call": _call_label(_call_target(call)), "rel": row["rel"], "line": row["line"]}
    first_call = call
    steps: list[dict] = []
    sink = {"call": first_call, "rel": row["rel"], "line": row["line"]}
    target = _call_target(call)
    seen: set[tuple[str, str]] = set()
    for _ in range(hops):
        if target in seen:
            break
        candidates = index.get(target)
        if not candidates:
            return steps, sink, _call_label(target)
        where = next(
            (row for row in candidates if str(row.get("package") or "") == package),
            candidates[0],
        )
        is_entry_self = (
            not steps
            and target[1] == row.get("entry")
            and where["rel"] == row["rel"]
            and where["line"] == row.get("entry_line")
        )
        if is_entry_self:
            break
        seen.add(target)
        steps.append(
            {
                "call": _call_label(target),
                "rel": pending["rel"],
                "line": pending["line"],
                "decl_rel": where["rel"],
                "decl_line": where["line"],
            }
        )
        sink = {"call": _call_label(target), "rel": where["rel"], "line": where["line"]}
        nxt = callers.get((where["rel"], where["line"])) or callers_by_name.get(
            (where["rel"], target[1])
        )
        if nxt is None:
            break
        next_target = _call_target(nxt.get("call", ""))
        if next_target == target:
            break
        target = next_target
        pending = {"call": _call_label(target), "rel": nxt["rel"], "line": nxt["line"]}
    return steps, sink, ""


def _path_row(row: dict, steps: list[dict], sink: dict, broken: str) -> dict:
    """One resolved path row: endpoints, hop count, call-site steps and break."""
    return {
        "entry": row["entry"],
        "entry_rel": row["rel"],
        "entry_line": row["entry_line"],
        "sink": sink["call"],
        "sink_rel": sink["rel"],
        "sink_line": sink["line"],
        "hops": len(steps),
        "steps": [
            {
                "call": item["call"],
                "rel": item["rel"],
                "line": item["line"],
                "decl_rel": item.get("decl_rel", ""),
                "decl_line": item.get("decl_line", 0),
            }
            for item in steps
        ],
        "broken_at": broken,
    }


def resolve_paths(
    modules: dict[str, Module],
    package: str,
    hops: int = 5,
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
        steps, sink, broken = _follow_chain(row, index, callers, callers_by_name, hops, package)
        # a chain that never left the first call is still worth a row when the walk was cut
        # short: "静态解析中断于 X" is the finding, and dropping it would hide the break
        if not steps and not broken:
            continue
        out.append(_path_row(row, steps, sink, broken))
    ordered = sorted(out, key=lambda p: (-p["hops"], p["entry"], p["entry_line"]))
    # Every unresolved external call would otherwise become a row; keep the proven chains
    # and a bounded slice of break points so a large tree does not drown the outline.
    broken = [row for row in ordered if row.get("broken_at")]
    if len(broken) > BROKEN_PATH_LIMIT:
        broken = broken[:BROKEN_PATH_LIMIT]
    # A resolved row makes the same entry's break-point diagnostic redundant in prose;
    # keep the break row only when no proved chain exists for that entry.
    resolved_entries = {
        (row["entry"], row["entry_rel"]) for row in ordered if not row.get("broken_at")
    }
    broken = [row for row in broken if (row["entry"], row["entry_rel"]) not in resolved_entries]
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


# The capability matrix vocabulary: every adapter declares one row over these
# seven dimensions, and the matrix tests check each declaration against what the
# adapter's fixtures actually produce.
CAPABILITY_PACKAGE_STYLES = ("declared", "directory")
CAPABILITY_VISIBILITY_STYLES = ("modifier", "naming", "header")
CAPABILITY_DEPENDENCY_STYLES = ("imports", "use", "includes")
CAPABILITY_DOC_SCOPES = ("module", "unit")


@dataclass(frozen=True)
class Capabilities:
    """What one adapter extracts, one field per capability dimension.

    `package` names where package keys come from (a declaration or the directory
    layout); `visibility` names how public surface is decided; `dependencies`
    names the declaration syntax turned into depends_on; `failures` and
    `invariants` list the shared fact modes/kinds the adapter can emit; `calls`
    says whether resolved call paths are extracted; `docs` lists the scopes
    (module/unit) whose summaries the adapter fills.
    """

    package: str
    visibility: str
    dependencies: str
    failures: tuple[str, ...] = ()
    invariants: tuple[str, ...] = ()
    calls: bool = False
    docs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for value, allowed, label in (
            (self.package, CAPABILITY_PACKAGE_STYLES, "package"),
            (self.visibility, CAPABILITY_VISIBILITY_STYLES, "visibility"),
            (self.dependencies, CAPABILITY_DEPENDENCY_STYLES, "dependencies"),
        ):
            if value not in allowed:
                raise ValueError(f"unknown capability {label}: {value!r}")
        unknown_modes = set(self.failures) - set(_syntax.FAILURE_MODES)
        if unknown_modes:
            raise ValueError(f"unknown failure modes in capabilities: {sorted(unknown_modes)}")
        unknown_kinds = set(self.invariants) - set(_syntax.INVARIANT_KINDS)
        if unknown_kinds:
            raise ValueError(f"unknown invariant kinds in capabilities: {sorted(unknown_kinds)}")
        unknown_scopes = set(self.docs) - set(CAPABILITY_DOC_SCOPES)
        if unknown_scopes:
            raise ValueError(f"unknown doc scopes in capabilities: {sorted(unknown_scopes)}")

    def as_dict(self) -> dict:
        return {
            "package": self.package,
            "visibility": self.visibility,
            "dependencies": self.dependencies,
            "failures": list(self.failures),
            "invariants": list(self.invariants),
            "calls": self.calls,
            "docs": list(self.docs),
        }


class Analyzer:
    """Base analyzer: subclasses implement the language-specific hooks."""

    name = "base"
    suffixes: tuple[str, ...] = ()
    # One declared capability row per adapter; None means the adapter has not been
    # registered in the matrix and the capability tests fail on it.
    capabilities: Capabilities | None = None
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
    # The adapter's own comment/literal spelling for rationale extraction. Kept on the
    # adapter so the shared base never branches on a language name; a language with no
    # special spelling inherits the C-style default below.
    lexical_spec: _syntax.LexicalSpec | None = None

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

    def rationale_spec(self) -> _syntax.LexicalSpec:
        """Lexical rules for reading a file's comment text when extracting rationales."""
        return self.lexical_spec or _syntax.LexicalSpec(strings=('"', "'"))

    def analyze(self, root: str) -> dict:
        """Digest the whole tree into the inventory structure.

        Test and auxiliary files are excluded from the production inventory: their
        lines and files are counted under ``test_totals`` instead, so a Go package's
        same-package `*_test.go` files or a `cmd/demo/main_test.go` never inflate the
        production file/line totals the book quotes. Classification uses the shared
        path/filename rules in ``lib._sourceclass``.
        """
        modules: dict[str, Module] = {}
        context = self.tree_context(root)
        test_files = 0
        test_lines = 0
        for path in self.discover(root):
            rel_from_root = os.path.relpath(path, root).replace(os.sep, "/")
            if _sourceclass.is_test_filename(rel_from_root) or _sourceclass.is_nonproduction_path(
                rel_from_root
            ):
                try:
                    test_lines += _fsutil.read_text_raw(path).count("\n") + 1
                except OSError:
                    pass
                test_files += 1
                continue
            fragment = self.adapt(root, path, self.parse(path), context)
            # the package/module name is resolved against the analyzed root
            key = self.package_of(root, path) or fragment.package
            package_path = coordinate_path(root, os.path.dirname(path))
            target = modules.setdefault(key, Module(package=key, path=package_path))
            speaks_for_module = (
                not self.module_doc_file or os.path.basename(path) == self.module_doc_file
            )
            if speaks_for_module:
                target.summary = target.summary or fragment.summary
            target.files += 1
            target.lines += fragment.lines
            rel_coord = coordinate_path(root, path)
            target.file_lines[rel_coord] = int(fragment.lines or 0)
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
            try:
                source_text = _fsutil.read_text_raw(path)
            except OSError:
                source_text = ""
            if source_text:
                _code, comments = _syntax.scan(source_text, self.rationale_spec())
                rationales = _syntax.rationale_rows(comments, rel_coord)
                target.rationales.extend(rationales)
            target.calls.extend(coordinates(root, fragment.calls))
            target.declarations.extend(
                {**row, "rel": coordinate_path(root, row["rel"])} for row in fragment.declarations
            )
            for row in fragment.interface_impls:
                if row not in target.interface_impls:
                    target.interface_impls.append(row)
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
            "test_totals": {"files": test_files, "lines": test_lines},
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
