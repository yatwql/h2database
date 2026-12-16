#!/usr/bin/env python3
"""Logging setup for the books toolchain.

One log file per run day under ``bookwright/logs/`` (rotated at midnight, kept for
``retention_days``). Level comes from, in order:

  1. ``BOOK_LOG_LEVEL`` environment variable (DEBUG/INFO/WARNING/ERROR),
  2. ``data/config/base.json`` -> ``logging.level``,
  3. INFO.

DEBUG adds per-step detail (arguments, durations, counts); INFO records the
run's key milestones; WARNING/ERROR stay quiet on stdout.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
import tempfile

from lib._lazy import config as _config

_CONFIGURED = False
_REDIRECT = ""
DEFAULT_FORMAT = "%(asctime)s %(levelname)-7s %(name)-18s %(message)s"


def _settings() -> dict:
    try:
        policy = _config.BASE_POLICY.get("logging") or {}
    except _config.ConfigError:
        # no book resolved yet: an installed toolchain is imported before --book is
        # parsed, and logging must not be the thing that aborts the run
        policy = {}
    return {
        "level": (os.environ.get("BOOK_LOG_LEVEL") or policy.get("level") or "INFO").upper(),
        "dir": policy.get("dir") or "logs",
        "retention_days": int(policy.get("retention_days") or 14),
    }


def _is_test_process() -> bool:
    """True inside a test run, including at import time.

    `PYTEST_CURRENT_TEST` only exists *during* a test call, and a module that builds
    its logger at import (the action layer does) is configured before that — those
    lines went to the book's own log, which is how `unknown action 'nope'` from a
    negative-path case ended up in a production log 232 times.
    """
    if os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get("BOOK_TEST_MODE"):
        return True
    return bool(os.environ.get("PYTEST_VERSION")) or "pytest" in sys.modules


def _test_log_dir() -> str:
    """Where a test run keeps its logs, so the book's own log stays untouched.

    A test that exercises an error path writes words like `unknown action 'nope'` into
    whatever log the process has — and for months those lines sat in the production
    log next to the real failures. Tests get their own directory; production keeps the
    file an operator reads.
    """
    try:
        name = _config.app_name()
    except _config.ConfigError:
        name = "tests"
    return os.path.join(tempfile.gettempdir(), f"{name}-tests-{os.getpid()}", "logs")


def log_file() -> str:
    """The rotating log file this process writes (empty when logging is off)."""
    folder = _REDIRECT or log_dir()
    return os.path.join(folder, f"{_config.app_name()}.log") if folder else ""


def retention_days() -> int:
    """How long any log survives; one policy for the rotating file and the reports."""
    return _settings()["retention_days"]


def _inside_repo(path: str) -> bool:
    """Whether a path resolves into this repository's own log or artifact directories."""
    try:
        book = os.path.abspath(_config.TOOLCHAIN_ROOT)
    except _config.ConfigError:
        return False
    target = os.path.abspath(path)
    for name in ("logs", "dist"):
        if target == os.path.join(book, name) or target.startswith(
            os.path.join(book, name) + os.sep
        ):
            return True
    return False


def _usable(path: str, fallback_parent: bool = False) -> str:
    """The directory if it can be created, else '' (or its parent) with a warning."""
    if not path:
        return ""
    try:
        os.makedirs(path, exist_ok=True)
    except OSError as exc:
        sys.stderr.write(f"warning: cannot create log directory {path}: {exc}\n")
        return os.path.dirname(path) if fallback_parent else ""
    return path


def _test_target(settings: dict) -> str:
    """Where a test process may write: its own fixture book, or a session directory.

    A test never reaches the repository's log. A case that selected a throwaway book
    can read back what it wrote; a case with no book gets a per-session directory.
    """
    try:
        root = _config.current().root
    except _config.ConfigError:
        root = ""
    fixture = root and os.path.abspath(root).startswith(tempfile.gettempdir())
    override = os.environ.get("BOOK_LOG_DIR")
    if fixture and not override:
        return os.path.join(root, settings["dir"])
    if override and not _inside_repo(override) and not _book_scoped(override):
        return override  # an explicit directory wins, unless it is the gate's or a book's
    if fixture:
        return os.path.join(root, settings["dir"])
    return _test_log_dir()


def log_dir() -> str:
    """Absolute path of the log directory (created on demand).

    Production writes the run log under the book; a verification run keeps its own
    directory (the marker survives a module reload, which is what let an in-process run
    rebind the shared logger onto the production file mid-gate); a test process may only
    use a throwaway book or a session directory.
    """
    settings = _settings()
    if _is_test_process():
        return _usable(_test_target(settings))
    override = os.environ.get("BOOK_LOG_DIR")
    if override and not _book_scoped(override):
        return _usable(override)
    if override:
        # an explicit directory inside a book is refused: the tree owns the run log,
        # and a harness that hands its children a book's own `logs/` recreates the
        # directory the layout forbids
        _warn_if_book_scoped(override)
    try:
        # Logs are runtime evidence, not a book artifact: the tree keeps them, and a
        # run that cannot load a book still has somewhere to say so. A tree that
        # wants log files separated by book namespaces them inside this directory.
        book_logs = os.path.join(_config.current().tree_root, settings["dir"])
    except _config.ConfigError:
        return ""  # console only until a book is selected
    return _usable(book_logs, fallback_parent=True)


def _book_scoped(folder: str) -> bool:
    """Whether a directory lives inside a book of the current checkout.

    A fixture book in a temporary directory is not one of them: those exist to be
    written to. What is refused is a path under the tree's own books — that is the
    book's directory, and a log belongs to the tree.
    """
    from lib import _books  # noqa: PLC0415 - the layout module imports _config in turn

    try:
        books = _books.container_books(_config.TOOLCHAIN_ROOT)
    except (_config.ConfigError, OSError):
        return False
    target = os.path.abspath(folder)
    for root in books:
        root = os.path.abspath(root)
        if target == root or target.startswith(root + os.sep):
            return True
    return False


def _warn_if_book_scoped(folder: str) -> None:
    """Say so when a log directory sits under a book instead of the tree.

    The tree owns the run log: one place to look for what the last build did. A book's
    own directory holds ledgers, not logs. Nothing here refuses the path — an explicit
    override is a decision — but a silent second log is how two answer the same
    question differently.
    """
    try:
        book = os.path.abspath(_config.current().root)
        tree = os.path.abspath(_config.current().tree_root)
    except _config.ConfigError:
        return
    target = os.path.abspath(folder)
    book_logs = os.path.join(book, "logs")
    if tree != book and (target == book_logs or target.startswith(book_logs + os.sep)):
        sys.stderr.write(
            f"warning: log directory {target} is inside the book; the tree keeps the run log"
            f" ({os.path.join(tree, 'logs')})\n"
        )


def redirect(folder: str) -> str:
    """Point this process's file handler at another directory and rebuild it.

    A gate run is verification, not a delivery: its lines belong beside its own reports,
    not in the log the next reader opens to find out what the last real build did.
    """
    global _CONFIGURED, _REDIRECT
    if not _usable(folder):
        return ""
    _REDIRECT = folder
    _CONFIGURED = False
    setup()
    return folder


def setup(level: str | None = None) -> logging.Logger:
    """Configure the root logger once; returns the toolchain logger."""
    global _CONFIGURED
    settings = _settings()
    numeric = getattr(logging, (level or settings["level"]).upper(), logging.INFO)
    root = logging.getLogger(_config.app_name())
    if _CONFIGURED:
        if level:  # only an explicit request changes the level after setup
            root.setLevel(numeric)
        return root

    # reconfigure cleanly: drop handlers left over from a previous setup
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()

    root.setLevel(numeric)
    root.propagate = False

    folder = log_dir()
    logfile = os.path.join(folder, f"{_config.app_name()}.log") if folder else ""
    if logfile:
        try:
            file_handler = logging.handlers.TimedRotatingFileHandler(
                logfile,
                when="midnight",
                backupCount=settings["retention_days"],
                encoding="utf-8",
                delay=True,
            )
        except OSError as exc:
            sys.stderr.write(f"warning: file logging disabled ({logfile}: {exc})\n")
        else:
            file_handler.setFormatter(logging.Formatter(DEFAULT_FORMAT))
            root.addHandler(file_handler)

    console = logging.StreamHandler(stream=sys.stderr)
    console.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    console.setLevel(logging.WARNING)
    root.addHandler(console)

    _CONFIGURED = True
    root.debug(
        "logging configured: file=%s level=%s retention=%s days",
        logfile,
        logging.getLevelName(numeric),
        settings["retention_days"],
    )
    return root


def get_logger(name: str) -> logging.Logger:
    """Child logger; configuration happens on first call."""
    setup()
    return logging.getLogger(f"{_config.app_name()}.{name}")


def describe() -> dict:
    """Non-secret summary for CLIs and the web console."""
    settings = _settings()
    return {
        "level": settings["level"],
        "dir": log_dir(),
        "file": log_file(),
        "retention_days": settings["retention_days"],
    }
