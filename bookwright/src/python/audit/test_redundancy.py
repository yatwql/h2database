#!/usr/bin/env python3
"""Test-suite hygiene: redundant, assertion-free and shadowed test cases.

Five checks, each answering one question about the test tree (adapted from
investor-review's redundancy family):

  DUPLICATE    two test methods run the identical body (copy-paste that will
               drift apart); the body is normalised before comparison
  SUBSUMED     one suite restates another's coverage of the same module: every
               symbol it exercises is already exercised there, and it names no
               symbol of its own. Deletes are cheaper now than drift later.
  NO-ASSERT    a test method contains no assertion at all — it can only fail by
               raising, which is not what its name promises
  DEAD         a `test_*` method sits in a class that is not a TestCase subclass,
               or a later definition silently shadows an earlier one
  LOOSE-ASSERT a case whose only outcome check accepts both success and failure
               (`assertIn(code, (0, 1))`): it passes whether the step worked or
               not, so its name promises a verdict the body never reaches

The two judgement calls read the AST, not the spelling: a suite is an owner of
whatever module its bindings reach through `self.mod`, a local alias or
`import_module`, and an assertion is judged by the values it accepts, not by the
name of the variable it happens to check. Both are ratcheted: findings already
reviewed live in `data/baselines/test-redundancy.json` and only new ones fail.

Usage:
  python test_redundancy.py                     # report + exit code
  python test_redundancy.py --json
  python test_redundancy.py --update-baseline   # record today's findings (reviewed)

Exit codes: 0 clean, 1 findings, 2 usage error.
"""

from __future__ import annotations

import argparse
import ast
import glob
import json
import os
import re
import sys
import textwrap
from typing import NamedTuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _fsutil

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_ROOT = os.path.join(_config.TOOLCHAIN_ROOT, "src", "test")
ASSERT_PREFIX = "assert"
ASSERT_CALLS = frozenset({"assertRaises", "assertWarns", "assertCountEqual", "fail", "assertLogs"})
# How many positional arguments an assertion compares; anything past that is the
# failure message, which says nothing about what the case accepts.
ASSERT_ARITY = {
    "assertTrue": 1,
    "assertFalse": 1,
    "assert_": 1,
    "assertIsNone": 1,
    "assertIsNotNone": 1,
    "assertEqual": 2,
    "assertNotEqual": 2,
    "assertIn": 2,
    "assertNotIn": 2,
    "assertIs": 2,
    "assertIsNot": 2,
    "assertGreater": 2,
    "assertGreaterEqual": 2,
    "assertLess": 2,
    "assertLessEqual": 2,
    "assertRegex": 2,
    "assertNotRegex": 2,
    "assertCountEqual": 2,
    "assertMultiLineEqual": 2,
    "assertAlmostEqual": 2,
    "assertNotAlmostEqual": 2,
    "assertListEqual": 2,
    "assertDictEqual": 2,
    "assertSetEqual": 2,
    "assertSequenceEqual": 2,
    "fail": 0,
}
# Variable names a suite uses for a process exit status.
EXIT_CODE_NAMES = frozenset(
    {"code", "rc", "returncode", "return_code", "exit_code", "exitcode", "status"}
)
# A literal that only proves the step did not crash, not that it worked.
IGNORED_TEXT = frozenset({"Traceback"})
SKIP_FILES = ("conftest.py", "__init__.py")


class Case(NamedTuple):
    """One test method as the AST sees it."""

    path: str
    class_name: str
    name: str
    lineno: int
    body: str


def test_files(root: str | None = None) -> list[str]:
    base = root or TEST_ROOT
    return sorted(
        p
        for p in glob.glob(os.path.join(base, "**", "*.py"), recursive=True)
        if "__pycache__" not in p and os.path.basename(p) not in SKIP_FILES
    )


def normalise(body: str) -> str:
    """Strip comments, blank lines and indentation so copies compare equal."""
    lines = []
    for line in body.splitlines():
        stripped = line.split("#", 1)[0].rstrip()
        if stripped.strip():
            lines.append(stripped)
    # the method is indented inside its class; dedent so the body parses alone
    return textwrap.dedent("\n".join(lines))


def has_assertion(node: ast.AST) -> bool:
    for child in ast.walk(node):
        if isinstance(child, ast.Assert):
            return True
        if isinstance(child, ast.Call):
            func = child.func
            name = getattr(func, "id", None) or getattr(func, "attr", None) or ""
            if name.startswith(ASSERT_PREFIX) or name in ASSERT_CALLS:
                return True
    return False


def cases_in(path: str) -> list[Case]:
    source = _fsutil.read_text(path)
    tree = ast.parse(source)
    lines = source.splitlines()
    found: list[Case] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        for item in node.body:
            if not (isinstance(item, ast.FunctionDef) and item.name.startswith("test_")):
                continue
            body = "\n".join(lines[item.lineno - 1 : item.end_lineno])
            found.append(Case(path, node.name, item.name, item.lineno, body))
    return found


# Base classes the suite uses (src/test/_cases.py) count as test cases even
# though the name does not end in TestCase.
KNOWN_BASES = frozenset(
    {
        "TestCase",
        "TempFileCase",
        "FixtureCase",
        "FixtureTest",
        "ScriptTestBase",
        "Base",
        "DepthCase",
    }
)


def is_test_case(node: ast.ClassDef) -> bool:
    for base in node.bases:
        name = getattr(base, "id", None) or getattr(base, "attr", None) or ""
        if name in KNOWN_BASES or name.endswith(("TestCase", "Case", "Test")):
            return True
    return False


def dead_cases(path: str) -> list[dict]:
    tree = ast.parse(_fsutil.read_text(path))
    classes = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)}

    def is_case(node: ast.ClassDef, seen: set[str] | None = None) -> bool:
        if is_test_case(node):
            return True
        seen = set() if seen is None else set(seen)
        for base in node.bases:
            name = getattr(base, "id", None) or getattr(base, "attr", None) or ""
            if name in classes and name not in seen:
                seen.add(name)
                if is_case(classes[name], seen):
                    return True
        return False

    findings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            if not is_case(node):
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name.startswith("test_"):
                        findings.append(
                            {
                                "kind": "DEAD",
                                "file": rel(path),
                                "line": item.lineno,
                                "detail": f"{node.name}.{item.name} is not in a TestCase",
                            }
                        )
            else:
                seen: dict[str, int] = {}
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name.startswith("test_"):
                        if item.name in seen:
                            findings.append(
                                {
                                    "kind": "DEAD",
                                    "file": rel(path),
                                    "line": item.lineno,
                                    "detail": f"{node.name}.{item.name} shadows line {seen[item.name]}",
                                }
                            )
                        seen[item.name] = item.lineno
    return findings


def rel(path: str) -> str:
    return os.path.relpath(path, os.path.join(_config.TOOLCHAIN_ROOT, ".."))


def _call_name(node: ast.AST) -> str:
    """The bare name of a called function: `assertIn` for `self.assertIn(...)`."""
    return getattr(node, "id", None) or getattr(node, "attr", None) or ""


def _subject_args(call: ast.Call) -> list[ast.expr]:
    """What an assertion compares, without its failure message."""
    args = list(call.args)
    arity = ASSERT_ARITY.get(_call_name(call.func))
    return args if arity is None else args[:arity]


def _assertions_in(node: ast.AST) -> list[ast.AST]:
    """Every assertion in a case body, bare `assert` statements included."""
    found: list[ast.AST] = []
    for child in ast.walk(node):
        if isinstance(child, ast.Assert):
            found.append(child)
        elif isinstance(child, ast.Call):
            name = _call_name(child.func)
            if name.startswith(ASSERT_PREFIX) or name in ASSERT_CALLS:
                found.append(child)
    return found


def _is_exit_code(node: ast.AST) -> bool:
    """Whether the expression names an exit status, however it is spelled."""
    if isinstance(node, ast.Name):
        return node.id.lower() in EXIT_CODE_NAMES
    if isinstance(node, ast.Attribute):
        return node.attr.lower() in EXIT_CODE_NAMES
    if isinstance(node, ast.Subscript):
        key = node.slice
        return isinstance(key, ast.Constant) and str(key.value).lower() in EXIT_CODE_NAMES
    return False


def _int_value(node: ast.AST) -> int | None:
    """The integer a literal names; `True` is not an exit code."""
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    return None


def _int_literals(node: ast.AST) -> set[int] | None:
    """The integers of a literal tuple/list/set, or None when it is not one."""
    if not isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return None
    values: set[int] = set()
    for item in node.elts:
        value = _int_value(item)
        if value is None:
            return None
        values.add(value)
    return values


def _membership(node: ast.AST) -> tuple[ast.AST, ast.AST] | None:
    """(subject, container) for the `x in y` form, else None."""
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        if isinstance(node.ops[0], (ast.In, ast.NotIn)):
            return node.left, node.comparators[0]
    return None


def _accepted_codes(node: ast.AST) -> set[int] | None:
    """The exit codes an assertion accepts, when it asserts a set of them.

    Only forms whose accepted set can be read off the assertion are judged: a
    negated check (`assertNotIn`, `assertNotEqual`) accepts everything else, so
    it is not mistaken for the set it names.
    """
    if isinstance(node, ast.Assert):
        pair = _membership(node.test)
        if not pair or not _is_exit_code(pair[0]):
            return None
        return _int_literals(pair[1])
    if not isinstance(node, ast.Call):
        return None
    name = _call_name(node.func)
    args = _subject_args(node)
    if name == "assertIn" and len(args) >= 2:
        pair = (args[0], args[1])
    elif name == "assertEqual" and len(args) >= 2:
        expected, actual = args[0], args[1]
        if _is_exit_code(expected) and _int_value(actual) is not None:
            value = _int_value(actual)
            return {value} if value is not None else None
        if _is_exit_code(actual) and _int_value(expected) is not None:
            value = _int_value(expected)
            return {value} if value is not None else None
        return None
    elif name == "assertTrue" and len(args) == 1:
        pair = _membership(args[0])
    else:
        return None
    if not pair or not _is_exit_code(pair[0]):
        return None
    return _int_literals(pair[1])


def _asserted_text(node: ast.AST) -> str:
    """The first concrete message the assertion pins besides the exit status."""
    if isinstance(node, ast.Assert):
        targets: list[ast.expr] = [node.test]
    elif isinstance(node, ast.Call):
        targets = _subject_args(node)
    else:
        return ""
    for target in targets:
        for child in ast.walk(target):
            if not isinstance(child, ast.Constant) or not isinstance(child.value, str):
                continue
            text = child.value.strip()
            if len(text) >= 3 and text not in IGNORED_TEXT:
                return text
    return ""


def loose_candidates(root: str | None = None) -> list[dict]:
    """Cases whose outcome check cannot tell success from failure.

    ``assertIn(code, (0, 1))`` passes whether the step worked or not, so it says
    nothing about the outcome. The subject and the accepted set are read from
    the assertion, not from how the check is spelled: `payload["code"]`,
    `result.returncode` and `assert code in (0, 1)` are the same judgement. A case
    that pins an exit status exactly, or asserts what the output says, is not a
    candidate — its outcome is already decided.
    """
    findings: list[dict] = []
    for path in test_files(root):
        try:
            tree = ast.parse(_fsutil.read_text(path))
        except SyntaxError:  # pragma: no cover - reported by analyse()
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not node.name.startswith("test_"):
                continue
            assertions = _assertions_in(node)
            conflicting: list[set[int]] = []
            decides_outcome = False
            names_output = False
            for assertion in assertions:
                codes = _accepted_codes(assertion)
                if codes is not None:
                    if 0 in codes and codes - {0}:
                        conflicting.append(codes)
                    elif len(codes) == 1:
                        decides_outcome = True
                names_output = names_output or bool(_asserted_text(assertion))
            if not conflicting or decides_outcome or names_output:
                continue
            accepted = sorted(conflicting[0])
            findings.append(
                {
                    "kind": "LOOSE-ASSERT",
                    "file": rel(path),
                    "line": node.lineno,
                    "case": node.name,
                    "detail": f"{node.name}: accepts exit codes {accepted}, success and failure alike",
                }
            )
    return findings


BASELINE_NAME = "test-redundancy.json"
# The kinds a reviewed baseline may accept. The rest are always blocking: a
# duplicated body or a shadowed case is a defect to fix, not a backlog to freeze.
RATCHETED = frozenset({"LOOSE-ASSERT", "SUBSUMED"})


def baseline_path() -> str:
    """The accepted-findings file, resolved per call so an edition keeps its own."""
    return os.path.join(_baseline.baseline_dir(), BASELINE_NAME)


def load_baseline(path: str | None = None) -> set[str]:
    """Accepted findings for this gate; empty when none were recorded yet."""
    return _baseline.load_accepted(path or baseline_path())


def save_baseline(findings: list[dict], path: str | None = None) -> str:
    """Record the current ratcheted findings as reviewed."""
    return _baseline.save_at(
        path or baseline_path(),
        {"accepted": sorted({finding_key(item) for item in findings if item["kind"] in RATCHETED})},
        note="Accepted test-hygiene findings: loose exit-code assertions and subsumed suites.",
        gate="test-redundancy",
        kind="accepted",
        keyed_by="kind::file::case-or-module",
    )


def finding_key(item: dict) -> str:
    """Stable baseline key for one ratcheted finding."""
    locator = item.get("module") if item["kind"] == "SUBSUMED" else item.get("case", "")
    return f"{item['kind']}::{item['file']}::{locator}"


def blocking(findings: list[dict], accepted: set[str]) -> list[dict]:
    """Findings that are new or not ratcheted: every one of them must fail the gate."""
    return [
        item
        for item in findings
        if item["kind"] not in RATCHETED or finding_key(item) not in accepted
    ]


def stale_keys(findings: list[dict], accepted: set[str]) -> list[str]:
    """Accepted keys that no longer match: the baseline may only shrink by review."""
    live = {finding_key(item) for item in findings if item["kind"] in RATCHETED}
    return sorted(accepted - live)


SUBSET_MIN_SYMBOLS = 4


def _target_name(node: ast.AST) -> str:
    """Dotted name of an expression: `self.mod` for `self.mod.parse`, `x` for `x.parse`."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _target_name(node.value)
        return f"{parent}.{node.attr}" if parent else ""
    return ""


# How a suite binds a toolchain module to a name: the call, and which argument
# names the module. `load_module(root, "x")` names it second, the fixture's
# `self.module("x")` first, `import_module("pkg.x")` first as well.
_MODULE_BINDING_ARGS = {"load_module": 1, "module": 0, "import_module": 0}


def _module_key(name: str) -> str:
    """Canonical module name: a dotted package reduces to its leaf, `.py` drops."""
    leaf = name.rsplit(".", 1)[-1]
    return leaf[:-3] if leaf.endswith(".py") else leaf


def _bound_module(call: ast.Call) -> str:
    """The module a binding call names, or '' when the call binds no module."""
    func = call.func
    name = _call_name(func)
    index = _MODULE_BINDING_ARGS.get(name)
    if index is None or len(call.args) <= index:
        return ""
    if name == "module":
        receiver = func.value if isinstance(func, ast.Attribute) else None
        if not (isinstance(receiver, ast.Name) and receiver.id == "self"):
            return ""
    arg = call.args[index]
    if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
        return ""
    return _module_key(arg.value)


def _module_aliases(tree: ast.AST) -> dict[str, str]:
    """Local name -> toolchain module, for every binding the suite uses.

    The dominant idiom is `self.mod = _fixture.load_module(root, "mod")`, and an
    attribute binding has to be followed as one name or the module never counts
    as exercised. `self.module("mod")` and `importlib.import_module("mod")` bind
    the same module, so they are read the same way.
    """
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if not isinstance(value, ast.Call):
            continue
        module = _bound_module(value)
        if not module:
            continue
        for target in targets:
            local = _target_name(target)
            if local:
                aliases[local] = module
    return aliases


def exercised_symbols(path: str) -> dict[str, set[str]]:
    """module -> the attributes this suite asks that module for.

    A suite that loads a module only to reach for one helper is not an owner of
    it; the set is what separates "covers this module" from "borrows it".
    """
    tree = ast.parse(_fsutil.read_text(path))
    aliases = _module_aliases(tree)
    symbols: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if _call_name(node.func) == "run_inproc":
                args = node.args
                if (
                    len(args) >= 2
                    and isinstance(args[1], ast.Constant)
                    and isinstance(args[1].value, str)
                ):
                    symbols.setdefault(_module_key(args[1].value), set())
        if isinstance(node, ast.Attribute):
            receiver = _target_name(node.value)
            if receiver in aliases:
                symbols.setdefault(aliases[receiver], set()).add(node.attr)
    return symbols


END_TO_END = ("main(", "subprocess", "run_gate", "_run(")


def _end_to_end(path: str) -> bool:
    """Whether a suite exercises the entry point rather than one module's helpers."""
    candidate = path
    if not os.path.isfile(candidate):
        # the suites are named relative to the checkout, not to the toolchain dir
        candidate = os.path.join(os.path.dirname(_config.TOOLCHAIN_ROOT), path)
    try:
        text = _fsutil.read_text(candidate)
    except (OSError, ValueError):
        return False
    return any(marker in text for marker in END_TO_END)


def subsumed(root: str | None = None) -> list[dict]:
    """Suites whose every exercised symbol is already exercised by another.

    Whole-file duplicates were the visible form of this; the quiet form is a
    second suite that restates one module's helpers with new numbers and adds
    nothing. Naming the module and the missing-unique count is what makes the
    delete cheap to justify.
    """
    owners: dict[str, dict[str, set[str]]] = {}
    for path in test_files(root):
        try:
            symbols = exercised_symbols(path)
        except SyntaxError:  # reported by analyse() as a SYNTAX finding
            continue
        for module, names in symbols.items():
            if names:
                owners.setdefault(module, {})[rel(path)] = names
    out: list[dict] = []
    for module, by_suite in owners.items():
        for suite, mine in by_suite.items():
            if _end_to_end(suite):
                # A suite that drives the entry point (`main`) or a subprocess tests
                # the behaviour end to end; a unit module covering the same symbols
                # does not restate it, so this is not a duplicate to delete.
                continue
            for rival, theirs in by_suite.items():
                if rival == suite or not mine <= theirs or len(theirs) <= len(mine):
                    continue
                if len(mine) < SUBSET_MIN_SYMBOLS:
                    continue
                out.append(
                    {
                        "kind": "SUBSUMED",
                        "file": suite,
                        "module": module,
                        "line": 1,
                        "detail": (
                            f"{suite} exercises only {len(mine)} symbols of "
                            f"{module}, all of them already exercised by "
                            f"{rival} ({len(theirs)}): " + ", ".join(sorted(mine)[:8])
                        ),
                    }
                )
                break
    return out


def analyse(root: str | None = None) -> list[dict]:
    findings: list[dict] = []
    bodies: dict[str, list[Case]] = {}
    for path in test_files(root):
        try:
            cases = cases_in(path)
        except SyntaxError as exc:  # pragma: no cover - a broken test file is loud elsewhere
            findings.append(
                {"kind": "SYNTAX", "file": rel(path), "line": exc.lineno or 0, "detail": exc.msg}
            )
            continue
        findings += dead_cases(path)
        for case in cases:
            body = normalise(case.body)
            try:
                tree = ast.parse(body or "pass")
            except SyntaxError:  # a body that does not parse alone: skip it
                continue
            if not has_assertion(tree):
                findings.append(
                    {
                        "kind": "NO-ASSERT",
                        "file": rel(path),
                        "line": case.lineno,
                        "detail": f"{case.class_name}.{case.name}",
                    }
                )
            signature = _signature(body)
            bodies.setdefault(signature, []).append(case)
    findings += subsumed(root)
    findings += loose_candidates(root)
    for group in sorted(bodies.values(), key=len, reverse=True):
        if len(group) < 2:
            continue
        first = group[0]
        for other in group[1:]:
            findings.append(
                {
                    "kind": "DUPLICATE",
                    "file": rel(other.path),
                    "line": other.lineno,
                    "detail": (
                        f"{other.class_name}.{other.name} duplicates "
                        f"{first.class_name}.{first.name} "
                        f"({os.path.basename(first.path)})"
                    ),
                }
            )
    return findings


def _signature(body: str) -> str:
    """Body without the `def` line and whitespace: copies share a key."""
    lines = normalise(body).splitlines()[1:]
    return re.sub(r"\s+", "", "\n".join(lines))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--update-baseline", action="store_true", help="record the current findings as accepted"
    )
    args = parser.parse_args(argv)

    findings = analyse()
    if args.update_baseline:
        path = save_baseline(findings)
        print(
            f"baseline updated: {len([item for item in findings if item['kind'] in RATCHETED])} "
            f"accepted -> {os.path.relpath(path, _config.TOOLCHAIN_ROOT)}"
        )
        return 0

    accepted = load_baseline()
    new = blocking(findings, accepted)
    known = len(findings) - len(new)
    stale = stale_keys(findings, accepted)
    if stale:
        print(
            f"  [warn] {len(stale)} 条测试卫生基线已不再命中"
            f"（已收紧，可收缩 {os.path.relpath(baseline_path(), _config.TOOLCHAIN_ROOT)}）",
            file=sys.stderr,
        )

    if args.json:
        print(
            json.dumps(
                {
                    "count": len(findings),
                    "new": len(new),
                    "known": known,
                    "stale": stale,
                    "findings": findings,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if not new else 1

    if not new:
        print(
            "✅ 测试用例无冗余（无重复体、无空断言、无遮蔽）"
            + (f"；已知 {known} 项在基线内" if known else "")
        )
        return 0
    print(f"测试用例问题 {len(new)} 处（其中 {known} 项已在基线内）：")
    for item in new[:60]:
        print(f"  [{item['kind']}] {item['file']}:{item['line']}  {item['detail']}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
