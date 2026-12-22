"""Wiring and script-name checks for check_architecture."""

from __future__ import annotations

import ast
import glob
import os

from lib import _config, _entries, _fsutil, _layers

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STANDALONE_ENTRY = _entries.STANDALONE
WIRED_LAYERS = _layers.SIBLINGS
COMMAND_GROUPS = frozenset({"test", "cover", "report"})
MAKE_PY = os.path.join(PY_ROOT, "make.py")


def scripts() -> list[str]:
    return _fsutil.python_files(PY_ROOT)


SPAWN_CALLS = ("run", "call", "check_call", "check_output", "Popen", "run_path")


def referenced_modules(*, make_py: str | None = None) -> set[str]:
    target_make = MAKE_PY if make_py is None else make_py
    """Modules another file really drives: imported, or spawned as a program.

    A mention in a message or a docstring is not a wiring; only an import or a
    process spawn proves the file is reachable without a step-table entry.
    """
    root = os.path.join(_config.TOOLCHAIN_ROOT, "src", "python")
    mentioned: set[str] = set()
    for path in glob.glob(os.path.join(root, "**", "*.py"), recursive=True):
        if os.path.normpath(path) == os.path.normpath(target_make):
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


def declared_steps(*, make_py: str | None = None) -> tuple[dict[str, str], dict[str, tuple[str, ...]]]:
    target_make = MAKE_PY if make_py is None else make_py
    """(step name -> script path, group -> member names) from make.py, by AST.

    make.py imports the whole toolchain, so it is parsed rather than imported:
    the gate has to stay importable from a bare checkout.
    """
    steps: dict[str, str] = {}
    groups: dict[str, tuple[str, ...]] = {}
    try:
        tree = ast.parse(_fsutil.read_text(target_make))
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
    steps: dict[str, str] | None = None, groups: dict[str, tuple[str, ...]] | None = None, *, make_py: str | None = None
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
        declared, declared_groups = declared_steps(make_py=make_py)
        steps = declared if steps is None else steps
        groups = declared_groups if groups is None else groups
    if not steps:
        return []
    wired = {os.path.normpath(script).replace(os.sep, "/") for script in steps.values()}
    mentioned = referenced_modules(make_py=make_py)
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
        main_tag = "__" + "main__"
        if f"'{main_tag}'" not in source and f'"{main_tag}"' not in source:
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
            problems.append(
                f'make.py: step "{step}" is in no category (toolchain/content/artifact/build)'
            )
        elif len(where) > 1:
            problems.append(f'make.py: step "{step}" is in {len(where)} categories: {where}')
    return problems


def check_scripts(scripts_dir: str | None = None) -> list[str]:
    """Name convention for the top-level wrappers in bookwright/scripts/.

    `check-*` verifies (exit code decides; mode variants live under `check.sh <mode>`),
    `new-*` generates a new book; the interactive and setup entry points keep their
    names. One pattern per file, so the directory itself documents what a script is for.
    A leading `_` marks a file the wrappers source rather than run (`_python.sh`),
    the same convention the Python modules use: it is shared code, not an entry point.
    """
    directory = scripts_dir or os.path.join(_config.TOOLCHAIN_ROOT, "scripts")
    allowed = (
        "bookctl",
        "launch",
        "bootstrap",
        "check",
        "new",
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
