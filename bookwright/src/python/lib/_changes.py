#!/usr/bin/env python3
"""Which paths a change set touches: the index, the working tree, the push range.

Three questions the tier chooser asks, in one place: what the commit would record, what
the working tree has changed, and what the pushed range carries. They differ exactly when
it matters — at commit time the working tree holds edits this commit does not carry, and
at push time it holds none at all.
"""

from __future__ import annotations

import os
import subprocess

from lib import _config


def repo_root() -> str:
    """The checkout that holds this toolchain (one level above the tree)."""
    return os.path.dirname(_config.TOOLCHAIN_ROOT)


def changed_files() -> list[str]:
    """Paths touched in the working tree, staged or not (repo-relative)."""
    try:
        diff = subprocess.run(
            ["git", "diff", "--name-only", "HEAD"],
            cwd=repo_root(),
            capture_output=True,
            text=True,
            check=False,
        )
        untracked = subprocess.run(
            ["git", "ls-files", "--others", "--exclude-standard"],
            cwd=repo_root(),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return []
    paths = set()
    for block in (diff.stdout, untracked.stdout):
        paths.update(line.strip() for line in block.splitlines() if line.strip())
    return sorted(paths)


def staged_files() -> list[str]:
    """Paths the next commit would record: the index, and nothing else.

    At commit time the working tree may hold edits that are not part of this commit; a
    tier chosen from those pays for work the commit does not carry, and can drag an
    unrelated change into the classification.
    """
    try:
        diff = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            cwd=repo_root(),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return []
    if diff.returncode != 0:
        return []
    return [line for line in diff.stdout.splitlines() if line.strip()]


def pushed_files() -> list[str]:
    """Paths the commits being pushed touch, counted from the upstream branch.

    `changed_files` answers what the working tree changed, which is empty at push time:
    the commit is already made. The range runs from the merge base to `HEAD`, so a
    branch that carried ten commits is judged as one change set instead of its last one.
    """
    try:
        diff = subprocess.run(
            ["git", "diff", "--name-only", "@{u}...HEAD"],
            cwd=repo_root(),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return []
    if diff.returncode != 0:
        return []
    return sorted(line.strip() for line in diff.stdout.splitlines() if line.strip())


def toolchain_only() -> bool:
    """Whether the pending change set touches toolchain files and no book at all."""
    try:
        paths = [*pushed_files(), *changed_files()]
    except (OSError, subprocess.SubprocessError):
        return False
    if not paths:
        return False
    try:
        roots = _config.candidate_books()
    except (_config.ConfigError, KeyError, TypeError):
        roots = []
    prefixes = tuple(
        os.path.relpath(root, repo_root()).replace(os.sep, "/").rstrip("/") + "/"
        for root in roots
    )
    return not any(prefixes and path.startswith(prefixes) for path in paths)
