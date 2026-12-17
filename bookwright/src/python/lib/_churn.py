#!/usr/bin/env python3
"""Working-tree changes that are a formatter's, not a decision anyone made.

`git diff -w` answers the whitespace half of that question and no more: a formatter
also normalises quotes and reflows a call across lines, and `-w` still reports those
as a change. Left in place they ride into the next commit and show up in its diff as
if somebody had decided something.

For a Python file the sharper question is available — does the code mean the same
thing? Two versions with equal syntax trees carry no decision, whatever the text looks
like. A hand edit, an import move or a renamed variable breaks that equality, so this
only ever names a file nobody edited by hand.
"""

from __future__ import annotations

import ast
import os
import subprocess

from lib import _fsutil


def _git_lines(cwd: str, *args: str) -> set[str]:
    """One `git diff --name-only …` reading, empty when git is not there."""
    try:
        proc = subprocess.run(
            ["git", "diff", "--name-only", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except OSError:  # pragma: no cover - no git binary
        return set()
    return {line.strip() for line in proc.stdout.splitlines() if line.strip()}


def _index_text(cwd: str, name: str) -> str:
    """The staged version of one path, empty when it is new or git is not there."""
    try:
        proc = subprocess.run(
            ["git", "show", f":{name}"],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except OSError:  # pragma: no cover - no git binary
        return ""
    return proc.stdout if proc.returncode == 0 else ""


def same_syntax(before: str, after: str) -> bool:
    """True when both texts parse and their syntax trees match exactly."""
    try:
        return ast.dump(ast.parse(before)) == ast.dump(ast.parse(after))
    except SyntaxError:
        return False


def _rewritten(name: str, cwd: str) -> bool:
    """A Python file whose working-tree text parses to the staged syntax tree."""
    if not name.endswith(".py"):
        return False
    path = os.path.join(cwd, name)
    # `name` comes from git, but a path that escapes the checkout is not one to read
    if not os.path.abspath(path).startswith(os.path.abspath(cwd) + os.sep):
        return False
    if not os.path.isfile(path):
        return False
    staged = _index_text(cwd, name)
    if not staged:
        return False
    try:
        return same_syntax(staged, _fsutil.read_text_raw(path))
    except OSError:  # pragma: no cover - unreadable working copy
        return False


def churn_files(cwd: str) -> list[str]:
    """Paths whose whole diff is formatting: whitespace, or Python syntax unchanged."""
    changed = _git_lines(cwd)
    whitespace_only = changed - _git_lines(cwd, "-w")
    return sorted(whitespace_only | {name for name in changed if _rewritten(name, cwd)})
