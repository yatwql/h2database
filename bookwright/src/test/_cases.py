#!/usr/bin/env python3
"""Shared test bases: a fixture book, and a runner for scripts in-process."""

from __future__ import annotations

import contextlib
import importlib
import os
import tempfile
import unittest

import _fixture

_fixture.ensure_tools_path()


def _log_module():
    """`lib._log` of this process, imported the way `_fixture` reaches the toolchain."""
    return importlib.import_module("lib._log")


def _log_dir() -> str:
    """Where this process's log handler writes right now."""
    return _log_module().log_dir()


def _redirect_logs(folder: str) -> None:
    """Rebind this process's log handler onto ``folder``.

    `BOOK_LOG_DIR` only reaches the scripts a case runs; the handler already attached
    to the root logger keeps the directory it was built with. `lib._log.redirect` is
    the rebinding the gate runner itself uses to keep its lines out of the run log.
    """
    _log_module().redirect(folder)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # a case that binds a fixture book leaves the process config there; hand it back
        # at the end, or a later case resolves against a directory the cleaner removed
        _fixture.drop_stale_book_env()
        previous = _fixture._active_config()
        self.addCleanup(_fixture._restore_config, previous)
        self.root = _fixture.build_book(self.tmp.name)

    def run_script(self, script: str, *args: str, env: dict | None = None):
        if env is None:
            return _fixture.run_inproc(self.root, script, *args)
        previous = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            return _fixture.run_inproc(self.root, script, *args)
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def append_book_toml(self, text: str) -> None:
        """Add a table to the fixture book.

        Book-level policy (`[editing]`, `[llm_tasks]`) lives in `book.toml`, so a case
        that wants a non-default policy extends that file rather than inventing a new one.
        """
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n" + text.strip("\n") + "\n")

    def declare(self, name: str) -> None:
        """List a probe chapter in book.toml: `[chapters].files` is the contract."""
        path = os.path.join(self.root, "data", "book", "book.toml")
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        marker = '    "ch2-test.md",\n]'
        assert marker in text, "fixture book.toml lost its chapter list"
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text.replace(marker, f'    "ch2-test.md",\n    "{name}",\n]', 1))

    def write(self, rel: str, text: str) -> str:
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path


class ScriptTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = _fixture.build_book(self.tmp.name)

    def run_script(self, script: str, *args: str) -> tuple[int, str]:
        return _fixture.run_inproc(self.root, script, *args)

    def path(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)

    def read(self, *parts: str) -> str:
        with open(self.path(*parts), encoding="utf-8") as fh:
            return fh.read()


class SharedBookCase(ScriptTestBase):
    """A fixture book built once per class, with everything a case used to pin.

    Rendering a PDF costs seconds, so a class whose cases read the same artifact should
    render it once. `setUpClass` therefore does what `ScriptTestBase.setUp` did for
    every case — build the book *and* pin the log directory (`BOOK_ROOT`,
    `BOOK_LOG_DIR`, the `lib._log` handler) — and `tearDownClass` hands all of them
    back. Hoisting only the book leaves the in-process renders logging into whatever
    directory was active before the class, which is the checkout's own `logs/` and a
    failed isolation check (rf-129).
    """

    root = ""
    _previous: tuple = ()

    def setUp(self) -> None:
        """Nothing per case: `setUpClass` built the book and the artifacts it shares."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls._previous = (
            {name: os.environ.get(name) for name in ("BOOK_ROOT", "BOOK_LOG_DIR")},
            _fixture._active_config(),
            _log_dir(),
        )
        cls.root = _fixture.build_book(cls.tmp.name)
        os.environ["BOOK_LOG_DIR"] = cls.log_folder()
        _fixture.refresh_config(cls.root)
        _redirect_logs(cls.log_folder())

    @classmethod
    def tearDownClass(cls) -> None:
        env, config, folder = cls._previous
        for name, value in env.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        # the book goes away with the class: config and handler must stop naming it, or
        # the next case logs into a removed directory
        _fixture._restore_config(config)
        _redirect_logs(folder)
        super().tearDownClass()

    @classmethod
    def log_folder(cls) -> str:
        """This class's log directory: the book's own `logs/`."""
        return os.path.join(cls.root, "logs")

    @classmethod
    def run_class_script(cls, script: str, *args: str) -> tuple[int, str]:
        """`run_script` for a step `setUpClass` runs once for the whole class."""
        return _fixture.run_inproc(cls.root, script, *args)

    @classmethod
    def render(cls, script: str) -> tuple[int, str]:
        """Run a render for the class, failing at the render when it does not exit 0.

        The bare `run_script('to_pdf.py')` this replaces threw the exit code away: the
        case asserted on the *next* step's output, so a render that failed mid-way was
        only visible as a confusing failure further down.
        """
        code, out = cls.run_class_script(script)
        if code != 0:
            raise AssertionError(f"{script} exited {code}: {out[-400:]}")
        return code, out

    @contextlib.contextmanager
    def restored(self, *parts: str):
        """Put back an artifact a shared step rewrites in place.

        One render per class is only correct while no case can see another case's
        leftovers: `pdf_toc_links` adds a second set of TOC links to the shared PDF and
        `pdf_from_html` rebuilds it outright, and either would hand the next case an
        artifact the class never rendered.
        """
        target = self.path(*parts)
        with open(target, "rb") as handle:
            saved = handle.read()
        try:
            yield target
        finally:
            with open(target, "wb") as handle:
                handle.write(saved)


class FixtureCase(Base):
    """A built fixture book plus the helpers a case needs to look inside it.

    `setUp`, `write`, `run_script` and `declare` come from `Base`: the same fixture
    contract whether a case needs a bare book or the module-loading helpers below.
    """

    def dist(self, name: str) -> str:
        return os.path.join(self.root, "dist", name)

    def module(self, name: str):
        return _fixture.load_module(self.root, name)

    def read(self, path: str) -> str:
        with open(path, encoding="utf-8") as fh:
            return fh.read()


class TempFile:
    """Context manager that materialises fixture text to a temp .md file."""

    def __init__(self, text: str):
        self.text = text

    def __enter__(self) -> str:
        self._tmp = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8")
        self._tmp.write(self.text)
        self._tmp.close()
        return self._tmp.name

    def __exit__(self, *exc) -> None:
        os.unlink(self._tmp.name)
