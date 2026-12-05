#!/usr/bin/env python3
"""Enforce the toolchain architecture constraints from docs/managements/technical.md.

Checks
  LAYER    import direction (lib <- ingest/manuscript/audit/render, no siblings)
  WRITE    audit/ and lib/ must not write to the repository
  CONFIG   scripts outside lib/ must not hardcode repository paths
  NAMING   no stdlib-clashing module names, no redundant audit prefixes,
           no underscore prefixes on CLI entry points
  EXIT     report scripts expose --json or document exit codes

Exit 1 on any finding.

Usage:
  python check_architecture.py
  python check_architecture.py --json
"""

from __future__ import annotations

import argparse
import ast
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _entries, _errors, _fsutil, _layers, _mdutil

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The directory this toolchain sits in is a repository path in source code, and the
# tree knows its name: the rule reads it rather than spelling it out.
TOOLCHAIN_DIR = _config.toolchain_dir()
# Which directories are layers, and which of them stand beside each other, is the
# enum in `lib/_layers.py`; the matrix below is the separate fact of allowed edges.
LAYERS = _layers.LAYERS
# Channels may only reach the domain through core/ (plus lib for display config).
CHANNELS = _layers.APP
CHANNEL_FORBIDDEN_LAYERS = _layers.SIBLINGS
CHANNEL_FORBIDDEN_CALLS = ("subprocess", "write_text", "'w'", '"w"')

# Who may import whom. Anything not listed is a violation; the matrix is the
# contract, the checks below only explain the breach.
DEPENDENCY_MATRIX: dict[str, frozenset[str]] = {
    "lib": frozenset(),
    "core": frozenset({"lib"}),
    "ingest": frozenset({"lib"}),
    "manuscript": frozenset({"lib"}),
    "audit": frozenset({"lib"}),
    "render": frozenset({"lib"}),
    "app": frozenset({"lib", "core", "app"}),
}
STDLIB_CLASH = {"types", "html", "json", "logging", "email", "code", "test", "binascii"}
PATH_LITERALS = (
    TOOLCHAIN_DIR + "/",
    "data/book",
    "data/manuscript",
    "data/config",
    "data/templates",
)
# The same rule, for the spelling that walked past the literal check: deriving the
# book directory by name instead of asking _config for it.
BOOK_DIR_DERIVATION = re.compile(
    rf"os\.path\.join\([^)]*['\"]{re.escape(TOOLCHAIN_DIR)}['\"]"
    rf"|/\s*['\"]{re.escape(TOOLCHAIN_DIR)}['\"]"
)
WRITE_CALLS = ("write_text", "open(")  # kept for the human-readable rule text
WRITE_MODES = "wax+"
# Entry points that are deliberately not a make.py step (ad-hoc inspection
# tools: they take their own arguments and never run as part of a pipeline).
# Entry points that are deliberately not a make.py step, with the reason they
# stand on their own: ad-hoc tools take their own arguments, a few are driven by
# the runner or by another module instead of the step table.
STANDALONE_ENTRY = _entries.STANDALONE
WIRED_LAYERS = _layers.SIBLINGS
# Commands that dispatch to a dedicated function in make.py instead of walking a
# step list, so their GROUPS entry is a routing label, not a step selection.
COMMAND_GROUPS = frozenset({"test", "cover", "report"})
MAKE_PY = os.path.join(PY_ROOT, "make.py")
# The one module allowed to hold the lazy `lib._config` proxy the others import.
LAZY_CONFIG_HOME = os.path.join(PY_ROOT, "lib", "_lazy.py")


def layer_of(path: str, root: str | None = None) -> str:
    rel = os.path.relpath(path, root or PY_ROOT).replace(os.sep, "/")
    return rel.split("/")[0] if "/" in rel else ""


def scripts() -> list[str]:
    return _fsutil.python_files(PY_ROOT)


def imports_of(path: str) -> list[str]:
    tree = ast.parse(_fsutil.read_text(path))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
            for alias in node.names:
                found.append(f"{node.module}.{alias.name}")
        elif isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
    return found


def write_calls(tree: ast.AST) -> list[int]:
    """Line numbers of calls that write files (open in a write mode, write_text)."""
    lines: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = getattr(func, "id", None) or getattr(func, "attr", None)
        if name == "write_text":
            lines.append(node.lineno)
            continue
        if name != "open" or len(node.args) < 2:
            continue
        mode = node.args[1]
        literal_write = (
            isinstance(mode, ast.Constant)
            and isinstance(mode.value, str)
            and any(flag in mode.value for flag in WRITE_MODES)
        )
        keyword_mode = any(kw.arg == "mode" for kw in node.keywords)
        if literal_write or keyword_mode:
            lines.append(node.lineno)
    return lines


def _docstring_problems(tree, rel: str, path: str) -> list[str]:
    if ast.get_docstring(tree) is None and not path.endswith("__init__.py"):
        return [f"{rel}: missing module docstring"]
    return []


def _matrix_problems(path: str, rel: str, layer: str) -> list[str]:
    """The dependency matrix is authoritative: allowed edges only."""
    problems: list[str] = []
    allowed = DEPENDENCY_MATRIX.get(layer)
    if allowed is None:
        return problems
    for module in imports_of(path):
        head = module.split(".")[0]
        if head in DEPENDENCY_MATRIX and head != layer and head not in allowed:
            problems.append(
                f'{rel}: layer "{layer}" may not import "{module}" '
                f"(allowed: {sorted(allowed) or 'none'})"
            )
    return problems


def _layer_problems(path: str, rel: str, layer: str) -> list[str]:
    """No sibling imports; nothing below render may depend on it."""
    below_render = (_layers.LIB, _layers.INGEST, _layers.MANUSCRIPT, _layers.AUDIT)
    problems: list[str] = []
    for module in imports_of(path):
        head = module.split(".")[0]
        allowed_up = layer == _layers.APP and head == _layers.CORE
        if head in LAYERS and head != layer and not allowed_up:
            problems.append(f'{rel}: imports sibling layer "{module}"')
        if head == _layers.RENDER and layer in below_render:
            problems.append(f'{rel}: layer "{layer}" must not depend on render')
    return problems


def _channel_problems(path: str, rel: str, layer: str, source: str) -> list[str]:
    """Channels render and call core.actions; they carry no business logic."""
    if layer != CHANNELS:
        return []
    problems: list[str] = []
    for module in imports_of(path):
        head = module.split(".")[0]
        if head in CHANNEL_FORBIDDEN_LAYERS:
            problems.append(f'{rel}: channel imports "{module}"; go through core.actions')
        if head in ("make",):
            problems.append(f"{rel}: channel must not drive make.py directly")
    for call in CHANNEL_FORBIDDEN_CALLS:
        if call in source:
            problems.append(f'{rel}: channel contains "{call}" (business logic)')
    return problems


def _direction_problems(path: str, rel: str, layer: str) -> list[str]:
    if layer != "core":
        return []
    return [
        f"{rel}: core must not depend on the channel layer"
        for module in imports_of(path)
        if module.split(".")[0] == "app"
    ]


def _write_problems(tree, rel: str, layer: str, source: str) -> list[str]:
    """Gates must not modify the manuscript or artifacts (baselines excepted)."""
    if layer != "audit" or "baseline" in source:
        return []
    writers = write_calls(tree)
    return [f'{rel}: "{layer}" layer must not write files (line {writers[0]})'] if writers else []


def book_vocabulary() -> tuple[str, ...]:
    """Words that belong to one book, declared by that book's own configuration.

    The toolchain must not know any book: a term that names this manuscript's subject
    (a type, a component, a product) is content, and content lives in `data/`. The list
    is configured rather than inferred, so a false positive is a configuration edit, not
    a code change.
    """
    return tuple(str(item) for item in (_config.THRESHOLDS.get("book_vocabulary") or ()))


def vocabulary_pattern(word: str) -> re.Pattern[str]:
    r"""A whole-word match for Latin terms, a plain substring for CJK ones.

    `\w` is Unicode-aware, so a word boundary would demand punctuation around a CJK
    term and miss it in ordinary prose ("数据库引擎的实现"). CJK terms are therefore
    matched literally, Latin identifiers keep their boundaries so `Store` does not hit
    `StoreHouse`.
    """
    if _mdutil.CJK_RE.search(word):
        return re.compile(re.escape(word))
    return re.compile(rf"(?<![\w]){re.escape(word)}(?![\w])")


def _book_literal_problems(rel: str, name: str, source: str) -> list[str]:
    if name == "check_architecture":
        return []
    return [
        f'{rel}: hardcodes this book\'s vocabulary "{word}"'
        for word in book_vocabulary()
        if word and vocabulary_pattern(word).search(source)
    ]


# An adapter reads one tree by its structure, never by its name: the only tree name it
# may see is the configuration's own. `[sources].package_prefix` is how that name reaches
# code, and code spells it escaped (`com\.example`) or as a path (`com/example`) as often
# as plainly — the spellings a plain substring match cannot see, which is how one adapter
# kept a book's name through the vocabulary rule.
ADAPTER_PATH = os.path.join("ingest", "languages")


def source_names() -> tuple[str, ...]:
    """Directory names the configured source trees live under ('' when none).

    They are the one spelling of the analysed project that reaches code by accident:
    `h2_version`, `h2Version`, `H2_RE` all derive from the tree's directory name, and a
    hand-maintained vocabulary cannot hold the variants. Deriving them here means a book
    that points `[sources]` somewhere else is protected by the same rule.
    """
    names: list[str] = []
    try:
        roots = _config.source_roots()
    except (_config.ConfigError, KeyError, TypeError):
        roots = []
    for root in roots:
        raw = str(root.get("path") or "").replace("\\", "/")
        for part in raw.split("/"):
            if part and part not in (".", ".."):
                names.append(part)
                break
    return tuple(sorted({name for name in names if name}))


def name_is_self(rel: str) -> bool:
    """Whether this file is the checker itself (its docstrings quote what it bans)."""
    return os.path.basename(rel) == "check_architecture.py"


def derived_identifier_problems(rel: str, source: str) -> list[str]:
    """Identifiers whose name starts with the analysed tree's directory name.

    Bare occurrences are left alone: `"h2"` is also an HTML heading level, and flagging
    it would make the rule cry wolf. An identifier suffix — `_`, an uppercase letter —
    is the shape a code that knows one repository takes.
    """
    if name_is_self(rel):
        return []  # the rule quotes the shapes it rejects
    problems: list[str] = []
    for name in source_names():
        # `h2_version` and `h2Version` are the shapes a repository name reaches code as;
        # `H2_RE` is also how a heading-level-2 pattern is spelled, so an upper-case
        # suffix is not evidence on its own and is left alone
        lowered = re.compile(rf"\b(?i:{re.escape(name)})_[a-z]")
        camel = re.compile(rf"\b{re.escape(name)}[A-Z]")
        # the two shapes cannot both match at one offset (`h2_` versus `h2X`), so no
        # dedupe is needed: a match belongs to exactly one of them
        matches = list(lowered.finditer(source)) + list(camel.finditer(source))
        for match in sorted(matches, key=lambda m: m.start()):
            line = source.count("\n", 0, match.start()) + 1
            problems.append(
                f'{rel}:{line}: identifier derives from the analysed tree name "{name}": '
                f"{match.group(0)!r}"
            )
    return problems


def source_prefix() -> str:
    """The analysed tree's package prefix, as `[sources]` declares it ('' when none)."""
    return str(_config.SOURCES.get("package_prefix") or "").strip()


def identifier_pattern(name: str) -> re.Pattern[str]:
    r"""`com.example` in the spellings code gives a package: dotted, escaped, slashed."""
    parts = [re.escape(part) for part in re.split(r"[./\\]+", name) if part]
    separator = r"(?:\\?\.|/)"
    return re.compile(rf"(?<![\w]){separator.join(parts)}(?![\w])")


def _adapter_name_problems(rel: str, source: str) -> list[str]:
    """A language adapter must not name the tree it analyses."""
    if ADAPTER_PATH.replace(os.sep, "/") not in rel.replace(os.sep, "/"):
        return []
    prefix = source_prefix()
    if not prefix or not identifier_pattern(prefix).search(source):
        return []
    return [
        f"{rel}: an adapter names the analysed tree ({prefix!r}); read the prefix from "
        "`[sources].package_prefix` instead"
    ]


def _path_literal_problems(rel: str, layer: str, name: str, source: str) -> list[str]:
    if layer == "lib" or name == "check_architecture":
        return []
    problems = [
        f'{rel}: hardcodes repository path "{literal}"'
        for literal in PATH_LITERALS
        if f'"{literal}' in source or f"'{literal}" in source
    ]
    if BOOK_DIR_DERIVATION.search(source):
        problems.append(
            f"{rel}: derives the book directory by name; read _config.TOOLCHAIN_ROOT instead"
        )
    return problems


def _naming_problems(path: str, rel: str, layer: str, name: str) -> list[str]:
    problems: list[str] = []
    if name in STDLIB_CLASH:
        problems.append(f'{rel}: module name "{name}" shadows a stdlib module')
    if (
        layer == "audit"
        and name != "check_architecture"
        and (name.startswith(("audit_", "check_")) or name.endswith("_check"))
    ):
        problems.append(f"{rel}: redundant audit/check prefix or suffix")
    in_library_pkg = (os.sep + "languages" + os.sep) in path or (os.sep + "lib" + os.sep) in path
    if name.startswith("_") and not in_library_pkg and not path.endswith("__init__.py"):
        problems.append(f"{rel}: CLI entry point must not start with an underscore")
    return problems


def _exit_problems(rel: str, layer: str, source: str) -> list[str]:
    if layer == "audit" and "argument" in source and "--json" not in source:
        return [f"{rel}: report script should support --json"]
    return []


def _normalise_pattern(pattern: str) -> str:
    return re.sub(r"\s+", "", pattern)


def shared_patterns() -> dict[str, str]:
    """Every regex `lib/_mdutil` owns, keyed by its normalised source text.

    The shapes a gate scans for are a convention, not a module's private business: a
    table row, a fence, a sentence boundary. When two modules spell the same one out, a
    change to the convention lands in one of them and the other keeps the old rule — the
    drift this matrix exists to prevent, one level down from the import graph.
    """
    return {
        _normalise_pattern(value.pattern): name
        for name, value in vars(_mdutil).items()
        if isinstance(value, re.Pattern)
    }


def _shape_problems(tree: ast.AST, rel: str, layer: str) -> list[str]:
    """Regexes outside lib/ that re-state a shape `lib/_mdutil` already defines."""
    if layer == "lib":
        return []
    shared = shared_patterns()
    problems: list[str] = []
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "compile"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "re"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            continue
        name = shared.get(_normalise_pattern(node.args[0].value))
        if name:
            problems.append(
                f"SHAPE {rel}:{node.lineno}: {node.args[0].value!r} is already "
                f"`_mdutil.{name}`; import the shared shape"
            )
    return problems


SPAWN_FUNCS = ("run", "call", "check_call", "check_output", "Popen")
# forward slashes on purpose: the comparison normalises the module's path the same
# way, and on Windows `os.path.join` would build `lib\_llm.py`, which never matches
SLEEP_HOME = "lib/_llm.py"


def _wait_policy_problems(tree: ast.AST, rel: str) -> list[str]:
    """A wait or a timeout that a person cannot point at a policy for.

    Two habits this rule exists to break, both learned the hard way: a `timeout=` literal
    hides how long a step may hold, and a `time.sleep` that is not the LLM's pacing turns
    "wait for it" into a poll. A timeout belongs in the configuration or in a named
    module constant, and a sleep belongs to the one module that documents why it waits.
    """
    problems: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name in SPAWN_FUNCS:
                for keyword in node.keywords:
                    if keyword.arg != "timeout":
                        continue
                    if isinstance(keyword.value, ast.Constant):
                        problems.append(
                            f"WAIT {rel}:{node.lineno}: timeout={keyword.value.value!r} is a "
                            f"literal; name it (a module constant or the configuration)"
                        )
            if name in ("sleep",) and not rel.replace(os.sep, "/").endswith(SLEEP_HOME):
                problems.append(
                    f"WAIT {rel}:{node.lineno}: `sleep` outside {SLEEP_HOME}; wait on an exit "
                    f"signal or a timeout instead of polling"
                )
    return problems


def compiled_literals(tree: ast.AST) -> list[tuple[int, str]]:
    """(line, pattern) for every `re.compile(<literal>)` in one module."""
    out: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "compile"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "re"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            out.append((node.lineno, node.args[0].value))
    return out


def duplicate_patterns(paths: list[str], root: str | None = None) -> list[str]:
    """The same regex compiled in more than one module.

    A shape has one home: two copies drift, and the reader cannot tell which one the
    gate meant. The per-file `SHAPE` rule only knows the patterns `_mdutil` already
    owns, so a duplicate of a shape nobody has claimed yet was invisible — this looks at
    the whole tree instead and reports each site past the first.
    """
    first: dict[str, tuple[str, int]] = {}
    problems: list[str] = []
    for path in paths:
        rel = os.path.relpath(path, os.path.join(_config.TOOLCHAIN_ROOT, ".."))
        try:
            tree = ast.parse(_fsutil.read_text(path))
        except (_errors.ToolError, OSError, SyntaxError):
            # `_fsutil.read_text` turns a missing file into a ToolError, and a tree with
            # one unreadable module must not take the whole shape check down
            continue
        for lineno, pattern in compiled_literals(tree):
            key = _normalise_pattern(pattern)
            home = first.get(key)
            if home is None:
                first[key] = (rel, lineno)
            elif home[0] != rel:
                problems.append(
                    f"SHAPE {rel}:{lineno}: {pattern!r} is also compiled at "
                    f"{home[0]}:{home[1]}; keep one definition"
                )
    return problems


def _lazy_config_problems(tree: ast.AST, rel: str, path: str) -> list[str]:
    """Classes that resolve attributes lazily, outside the one module that owns that.

    Every module that reads config on use needs such a proxy, so a copy is what a reader
    reaches for; fifteen modules held their own before `lib/_lazy` existed, and a
    correction to the resolution meant fifteen edits. `lib/_lazy` may define it; anywhere
    else the import is the whole rule.
    """
    if os.path.normpath(path) == os.path.normpath(LAZY_CONFIG_HOME):
        return []
    problems: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        if not any(
            isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == "__getattr__"
            for item in node.body
        ):
            continue
        problems.append(
            f"LAZYCONFIG {rel}:{node.lineno}: class {node.name!r} resolves attributes "
            "lazily; import `config` from `lib._lazy` instead of holding a proxy"
        )
    return problems


def check(path: str, root: str | None = None) -> list[str]:
    """Every architectural rule this file is allowed to break, for one module."""
    rel = os.path.relpath(path, os.path.join(_config.TOOLCHAIN_ROOT, ".."))
    layer = layer_of(path, root)
    name = os.path.basename(path)[:-3]
    source = _fsutil.read_text(path)
    tree = ast.parse(source)

    problems: list[str] = []
    problems += _docstring_problems(tree, rel, path)
    problems += _matrix_problems(path, rel, layer)
    problems += _layer_problems(path, rel, layer)
    problems += _channel_problems(path, rel, layer, source)
    problems += _direction_problems(path, rel, layer)
    problems += _write_problems(tree, rel, layer, source)
    problems += _path_literal_problems(rel, layer, name, source)
    problems += _book_literal_problems(rel, name, source)
    problems += derived_identifier_problems(rel, source)
    problems += _adapter_name_problems(rel, source)
    problems += _naming_problems(path, rel, layer, name)
    problems += _exit_problems(rel, layer, source)
    problems += _shape_problems(tree, rel, layer)
    problems += _wait_policy_problems(tree, rel)
    problems += _lazy_config_problems(tree, rel, path)
    return problems


SPAWN_CALLS = ("run", "call", "check_call", "check_output", "Popen", "run_path")


def referenced_modules() -> set[str]:
    """Modules another file really drives: imported, or spawned as a program.

    A mention in a message or a docstring is not a wiring; only an import or a
    process spawn proves the file is reachable without a step-table entry.
    """
    root = os.path.join(_config.TOOLCHAIN_ROOT, "src", "python")
    mentioned: set[str] = set()
    for path in glob.glob(os.path.join(root, "**", "*.py"), recursive=True):
        if os.path.normpath(path) == os.path.normpath(MAKE_PY):
            continue  # the step table declares wiring; it is not a driver
        try:
            tree = ast.parse(_fsutil.read_text(path))
        except SyntaxError:  # read_text turns an unreadable file into a clean exit
            continue
        # a module that spawns processes may hold its command list in string
        # constants, so every '.py' literal there counts as a wiring
        spawns = any(
            isinstance(node, (ast.Import, ast.ImportFrom))
            and any(alias.name.split(".")[0] in ("subprocess", "runpy") for alias in node.names)
            for node in ast.walk(tree)
        )
        if spawns:
            for literal in ast.walk(tree):
                if (
                    isinstance(literal, ast.Constant)
                    and isinstance(literal.value, str)
                    and literal.value.endswith(".py")
                ):
                    mentioned.add(os.path.basename(literal.value)[:-3])
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    mentioned.add(alias.name.split(".")[0])
                if isinstance(node, ast.ImportFrom) and node.module:
                    mentioned.add(node.module.split(".")[0])
            elif isinstance(node, ast.Call):
                func = node.func
                name = getattr(func, "id", None) or getattr(func, "attr", None)
                if name not in SPAWN_CALLS:
                    continue
                for arg in node.args:
                    for literal in ast.walk(arg):
                        if (
                            isinstance(literal, ast.Constant)
                            and isinstance(literal.value, str)
                            and literal.value.endswith(".py")
                        ):
                            mentioned.add(os.path.basename(literal.value)[:-3])
    return mentioned


def declared_steps() -> tuple[dict[str, str], dict[str, tuple[str, ...]]]:
    """(step name -> script path, group -> member names) from make.py, by AST.

    make.py imports the whole toolchain, so it is parsed rather than imported:
    the gate has to stay importable from a bare checkout.
    """
    steps: dict[str, str] = {}
    groups: dict[str, tuple[str, ...]] = {}
    try:
        tree = ast.parse(_fsutil.read_text(MAKE_PY))
    except SyntaxError:  # read_text turns an unreadable file into a clean exit
        return steps, groups
    for node in tree.body:
        target = None
        value = None
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target, value = node.target.id, node.value
        elif (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        ):
            target, value = node.targets[0].id, node.value
        if value is None:
            continue
        if target == "STEPS" and isinstance(value, ast.List):
            for element in value.elts:
                if not isinstance(element, ast.Tuple) or len(element.elts) < 2:
                    continue
                name, script = element.elts[0], element.elts[1]
                if isinstance(name, ast.Constant) and isinstance(script, ast.Constant):
                    steps[str(name.value)] = str(script.value)
        elif target == "GROUPS" and isinstance(value, ast.Dict):
            for key, item in zip(value.keys, value.values, strict=False):
                if not isinstance(key, ast.Constant) or not isinstance(item, ast.Tuple):
                    continue
                members = tuple(str(e.value) for e in item.elts if isinstance(e, ast.Constant))
                groups[str(key.value)] = members
    return steps, groups


def check_wiring(
    steps: dict[str, str] | None = None, groups: dict[str, tuple[str, ...]] | None = None
) -> list[str]:
    """Every CLI entry point is reachable, and every group names real steps.

    A script nobody calls still imports, still passes its own unit test and still
    reports OK when run by hand — it just never runs where it matters. Reachability
    is therefore a property of the wiring, not of the script.

    ``steps``/``groups`` are injectable so the rule can be proven on a mutated
    wiring instead of on the live make.py (a deletion in the real file would
    otherwise be needed to exercise the failure path).
    """
    if steps is None or groups is None:
        declared, declared_groups = declared_steps()
        steps = declared if steps is None else steps
        groups = declared_groups if groups is None else groups
    if not steps:
        return []
    wired = {os.path.normpath(script).replace(os.sep, "/") for script in steps.values()}
    mentioned = referenced_modules()
    problems: list[str] = []
    for path in scripts():
        rel = os.path.relpath(path, PY_ROOT).replace(os.sep, "/")
        if rel in wired or rel in STANDALONE_ENTRY or rel.endswith("__init__.py"):
            continue
        if rel.split("/")[0] not in WIRED_LAYERS:
            continue
        if os.path.basename(rel)[:-3] in mentioned:
            continue  # driven by another module, not by the step table
        source = _fsutil.read_text(path)
        if "'__main__'" not in source and '"__main__"' not in source:
            continue
        problems.append(
            f"{rel}: CLI entry point is not reachable "
            f"(add it to STEPS/GROUPS, or to STANDALONE_ENTRY)"
        )
    for group, members in groups.items():
        if group in COMMAND_GROUPS:
            continue
        for member in members:
            if member not in steps:
                problems.append(f'make.py: group "{group}" names unknown step "{member}"')
    problems.extend(_category_problems())
    return problems


def _category_problems() -> list[str]:
    """Every step belongs to exactly one category, and every name in a category is a step.

    The categories are what decide who runs what: the toolchain's CI takes `toolchain`, a
    book's CI takes `content`, a delivery takes `artifact`. A step in no category is never
    run by any of them; a step in two makes the split meaningless.
    """
    import make  # noqa: PLC0415 - the step table lives in the module that runs it

    problems: list[str] = []
    names = {name for name, *_rest in make.STEPS}
    seen: dict[str, list[str]] = {}
    for category in make.CATEGORY_NAMES:
        for step in make.steps_in(category):
            if step not in names:
                problems.append(f'make.py: category "{category}" names unknown step "{step}"')
            seen.setdefault(step, []).append(category)
    for step in sorted(names):
        where = seen.get(step, [])
        if not where:
            problems.append(f'make.py: step "{step}" is in no category (toolchain/content/artifact/build)')
        elif len(where) > 1:
            problems.append(f'make.py: step "{step}" is in {len(where)} categories: {where}')
    return problems


def check_scripts(scripts_dir: str | None = None) -> list[str]:
    """Name convention for the top-level wrappers in bookwright/scripts/.

    `check-*` verifies (exit code decides), `eval-*` measures, `new-*` generates
    a new book; the interactive and setup entry points keep their names. One
    pattern per file, so the directory itself documents what a script is for.
    A leading `_` marks a file the wrappers source rather than run (`_python.sh`),
    the same convention the Python modules use: it is shared code, not an entry point.
    """
    directory = scripts_dir or os.path.join(_config.TOOLCHAIN_ROOT, "scripts")
    allowed = (
        "bookctl",
        "launch",
        "bootstrap",
        "check",
        "eval",
        "new",
        "test",
        "release",
        "install",
        "run",  # starts a long step in the background instead of holding a shell
    )
    problems: list[str] = []
    if not os.path.isdir(directory):
        return problems
    try:
        entries = sorted(os.listdir(directory))
    except OSError as exc:
        return [f"scripts/: cannot list the directory: {exc}"]
    for name in entries:
        path = os.path.join(directory, name)
        if not os.path.isfile(path) or name.startswith((".", "_")):
            continue
        stem = name.rsplit(".", 1)[0]
        if not name.endswith((".sh", ".ps1")):
            # two extensionless entry points: the dispatcher, and the interpreter shim
            # that keeps an ad-hoc snippet on the project's python
            if name not in ("bookctl", "python"):
                problems.append(f"scripts/{name}: unexpected file (expected .sh/.ps1)")
            continue
        if not any(stem == prefix or stem.startswith(prefix + "-") for prefix in allowed):
            problems.append(f"scripts/{name}: name must start with one of {', '.join(allowed)}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    problems: list[str] = check_scripts()
    problems += check_wiring()
    problems += duplicate_patterns(scripts())
    for path in scripts():
        try:
            problems += check(path)
        except SyntaxError as exc:  # pragma: no cover - parse failures surface elsewhere
            problems.append(f"{os.path.relpath(path, PY_ROOT)}: {exc}")

    if args.json:
        print(
            json.dumps({"count": len(problems), "problems": problems}, ensure_ascii=False, indent=2)
        )
        return 0 if not problems else 1

    if not problems:
        print("✅ 架构约束通过")
        return 0
    print(f"架构约束问题 {len(problems)} 处：")
    for problem in problems:
        print(f"  - {problem}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
