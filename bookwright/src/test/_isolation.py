#!/usr/bin/env python3
"""What the suite may not change: a snapshot of the production directories.

The guard in `lib/_fsutil` refuses writes into `logs/` and `dist/`, but a guard only
stops the writes it can see — a direct `open(..., 'w')`, a child process with its own
environment, or a helper that never asks `_fsutil`. What a reader of the repository
needs to know is the *result*: after this run, are the production log and the
production artifacts the same bytes as before?

`snapshot()` records `(size, mtime)` per file — enough to say "it was written" without
hashing megabytes of PDF on every run — and `changes()` names what moved.
"""

from __future__ import annotations

import importlib
import os
import re
import sys

# The directories a test run must leave alone: derived outputs of real runs. Any
# entry that changes here came from the suite.
GUARDED = ("dist", "tmp", "cache", "state")
GUARDED_FILES = (os.path.join("logs", "bookwright.log"), os.path.join("logs", "perf-history.jsonl"))
# The suite must not touch the production log directory at all — not only those two
# files. A rotated log or a gate journal that appears mid-run is the same leak.
GUARDED_DIRS = ("logs",)


def snapshot(book_root: str, parts: tuple[str, ...] = GUARDED) -> dict[str, tuple[int, int]]:
    """`path -> (size, mtime)` for every file under the guarded directories."""
    out: dict[str, tuple[int, int]] = {}
    for name in GUARDED_FILES:
        path = os.path.join(book_root, name)
        try:
            stat = os.stat(path)
        except OSError:
            continue
        out[name] = (stat.st_size, int(stat.st_mtime))
    for folder_name in GUARDED_DIRS:
        root_dir = os.path.join(book_root, folder_name)
        for folder, _dirs, files in os.walk(root_dir):
            for name in files:
                path = os.path.join(folder, name)
                try:
                    stat = os.stat(path)
                except OSError:
                    continue
                out[os.path.relpath(path, book_root)] = (stat.st_size, int(stat.st_mtime))
    for part in parts:
        root = os.path.join(book_root, part)
        for folder, _dirs, files in os.walk(root):
            for name in files:
                path = os.path.join(folder, name)
                try:
                    stat = os.stat(path)
                except OSError:
                    continue
                out[os.path.relpath(path, book_root)] = (stat.st_size, int(stat.st_mtime))
    return out


def changes(
    before: dict[str, tuple[int, int]], after: dict[str, tuple[int, int]]
) -> dict[str, str]:
    """`path -> 'added' | 'gone' | 'rewritten'` for everything the run touched."""
    out: dict[str, str] = {}
    for path in sorted(set(before) | set(after)):
        if path not in after:
            out[path] = "gone"
        elif path not in before:
            out[path] = "added"
        elif before[path] != after[path]:
            out[path] = "rewritten"
    return out


# Python audit events and open flags that create or modify a file.
_WRITE_FLAGS = (
    os.O_WRONLY
    | os.O_RDWR
    | os.O_CREAT
    | os.O_TRUNC
    | os.O_APPEND
    | getattr(os, "O_TMPFILE", 0)
)
# event -> ((path_index, dir_fd_index_or_None), ...)
_PATH_EVENTS = {
    "os.remove": ((0, 1),),
    "os.rmdir": ((0, 1),),
    "os.mkdir": ((0, 2),),
    "os.chmod": ((0, 2),),
    "os.chown": ((0, 3),),
    "os.truncate": ((0, None),),
    "os.utime": ((0, 3),),
    "os.rename": ((0, 2), (1, 3)),
    "os.link": ((0, 2), (1, 3)),
    "os.symlink": ((0, 2), (1, 2)),
}


_GUARD_INSTALLED = False


def install_write_guard() -> bool:
    """Install an audit hook that refuses direct writes to production paths.

    `lib._fsutil._guard_write` only sees callers that use its helpers; a direct
    `open(..., "w")`, `os.replace`, `shutil.copy` or a child Python script bypassed it
    and polluted production tmp/cache/state/snapshots. The audit hook closes those
    paths in-process and is installed in every Python child via `sitecustomize`.
    """
    global _GUARD_INSTALLED
    if _GUARD_INSTALLED:
        return True
    try:
        from lib import _fsutil
    except ImportError:
        return False

    def resolve(target, dir_fd):
        if isinstance(target, int) or target is None:
            return None
        try:
            path = os.fsdecode(target)
        except TypeError:
            return None
        if dir_fd is None or dir_fd == -1 or not path:
            return path or None
        if os.name != "posix":
            return None
        try:
            base = os.readlink(f"/proc/self/fd/{dir_fd}")
        except OSError:
            return None
        return path if os.path.isabs(path) else os.path.join(base, path)

    # The outer gate passes `--junitxml=<gate>/tests-junit.xml`: allow only that exact
    # report file and its parent directory, never any other write under production logs.
    gate_paths = set()
    for arg in sys.argv:
        if arg.startswith("--junitxml="):
            report = os.path.abspath(arg.split("=", 1)[1])
            gate_paths.add(report)
            gate_paths.add(os.path.dirname(report))

    def guard(target) -> None:
        if target is None or isinstance(target, int):
            return
        if not isinstance(target, (str, bytes, os.PathLike)):
            return
        try:
            path = os.fsdecode(target)
        except TypeError:
            return
        if path and os.path.abspath(path) not in gate_paths:
            _fsutil._guard_write(path)

    def hook(event: str, args: tuple) -> None:
        if event == "open":
            path, mode, flags = args
            if isinstance(mode, str) and any(char in mode for char in "wax+"):
                guard(path)
            elif isinstance(flags, int) and flags & _WRITE_FLAGS:
                guard(path)
        elif event in _PATH_EVENTS:
            for index, fd_index in _PATH_EVENTS[event]:
                if index < len(args):
                    dir_fd = args[fd_index] if fd_index is not None and fd_index < len(args) else None
                    guard(resolve(args[index], dir_fd))

    sys.addaudithook(hook)
    _GUARD_INSTALLED = True
    return True


def _mirror_path(config, path: str) -> str:
    """Map a production-book derived path into the session mirror when guarded."""
    guard = os.environ.get("BOOK_TEST_GUARD")
    base = os.environ.get("BOOK_TEST_REDIRECT")
    if not guard or not base or not os.path.isabs(path):
        return path
    root = os.path.abspath(config.root)
    guarded = os.path.abspath(guard)
    if not (root == guarded or root.startswith(guarded + os.sep)):
        return path
    relative = os.path.relpath(path, guarded)
    if relative == ".." or relative.startswith(".." + os.sep):
        return path
    return os.path.join(base, relative)


def install_config_redirect(module=None, *, existing_only: bool = False) -> bool:
    """Redirect production-book derived dirs into the test session mirror.

    Tests that import a module at top level resolve `_config.current()` to the real
    book, so a synthetic PDF or font lookup wrote `tmp/pdf-pages` or `cache/font-index`
    there. Derived directories of the production book (`tmp`, `cache`, `state`) now
    land under the session mirror; fixture books in temp dirs are untouched.
    """
    if module is None:
        module = sys.modules.get("lib._config")
        if module is None and not existing_only:
            try:
                module = importlib.import_module("lib._config")
            except ImportError:
                return False
    if module is None:
        return False
    cls = getattr(module, "Config", None)
    if cls is None or "_isolation_redirect" in cls.__dict__:
        return True
    original_tmp = cls.tmp_dir
    original_state = cls.state_dir
    original_excluded = getattr(cls, "excluded_dirs", None)

    def tmp_dir(self):
        return _mirror_path(self, original_tmp(self))

    def state_dir(self):
        return _mirror_path(self, original_state(self))

    def cache_dir(self):
        path = _mirror_path(self, self._rel("cache", "data/cache"))
        try:
            os.makedirs(path, exist_ok=True)
        except OSError:
            return self.tmp_dir()
        return path

    if original_excluded is not None:

        def excluded_dirs(self):
            dirs = list(original_excluded(self))
            logical = (self._rel("tmp", "data/tmp"), self._rel("cache", "data/cache"))
            for path in logical:
                if path not in dirs:
                    dirs.append(path)
            return tuple(dirs)

        type.__setattr__(cls, "excluded_dirs", excluded_dirs)
    type.__setattr__(cls, "tmp_dir", tmp_dir)
    type.__setattr__(cls, "cache_dir", cache_dir)
    type.__setattr__(cls, "state_dir", state_dir)
    type.__setattr__(cls, "_isolation_redirect", True)
    return True


def _mirror_tree_path(path: str) -> str:
    """Map a production toolchain path (logs, state, runtime files) into the mirror."""
    guard = os.environ.get("BOOK_TEST_GUARD")
    base = os.environ.get("BOOK_TEST_REDIRECT")
    if not guard or not base:
        return path
    target = os.path.abspath(path)
    guarded = os.path.abspath(guard)
    if not (target == guarded or target.startswith(guarded + os.sep)):
        return path
    relative = os.path.relpath(target, guarded)
    return os.path.join(base, relative)


def install_check_runner_redirect(module=None) -> bool:
    """Keep check-runner journals and gate logs inside the test session mirror."""
    if module is None:
        module = sys.modules.get("check_runner")
        if module is None:
            return False
    if "_isolation_redirect" in module.__dict__:
        return True
    if hasattr(module, "_gate_log_dir"):
        original = module._gate_log_dir

        def gate_log_dir():
            return _mirror_tree_path(original())

        vars(module)["_gate_log_dir"] = gate_log_dir
    record = getattr(module, "_record", module if hasattr(module, "report_paths") else None)
    if record is not None and "_isolation_redirect" not in record.__dict__:
        if hasattr(record, "report_paths"):
            original_report = record.report_paths

            def report_paths(mode, when):
                log_path, jsonl_path = original_report(mode, when)
                return _mirror_tree_path(log_path), _mirror_tree_path(jsonl_path)

            vars(record)["report_paths"] = report_paths
        if hasattr(record, "_prune_logs"):
            original_prune = record._prune_logs

            def prune_logs(logs, now):
                return original_prune(_mirror_tree_path(logs), now)

            vars(record)["_prune_logs"] = prune_logs
        vars(record)["_isolation_redirect"] = True
    vars(module)["_isolation_redirect"] = True
    return True


_RUNNER_REPORT = re.compile(r"^(?:tree[\\/])?logs[\\/]check-[a-z0-9]+-\d{4}-\d{2}-\d{2}\.(?:log|jsonl)$")


def strip_runner_reports(diff: dict[str, str]) -> dict[str, str]:
    """Drop the runner's own gate reports (`logs/gate/…`, `check-<mode>-<date>.*`).

    The tree snapshot prefixes its paths with ``tree/``, so the report pattern has to
    accept that prefix; filtering only the bare form let the day's own check log read as
    a leak whenever the same gate ran twice.
    """
    gate_prefix = os.path.join("tree", "logs", "gate") + os.sep
    return {
        path: what
        for path, what in diff.items()
        if not path.startswith(gate_prefix)
        and not _RUNNER_REPORT.match(path.replace(os.sep, "/"))
    }


def report(diff: dict[str, str]) -> str:
    """One line per change, for the run's summary."""
    return "\n".join(f"  {kind:<9} {path}" for path, kind in sorted(diff.items()))
