#!/usr/bin/env python3
"""Discovery of a book root and loading of its policy files.

Split out of `lib/_config.py` (which was at its line budget): this module finds
which book a process runs on and reads/merges the policy JSON layers. It never
imports `Config`, so `lib/_config.py` can keep `candidate_books()` and the
active-book facade without a circular import. `ConfigError` is the same
`lib._paths.PathError` object on both sides.
"""

from __future__ import annotations

import json
import os

from lib._books import active_book, config_file_of, container_books, container_dir
from lib._books import unique_book as _unique
from lib._paths import PathError

ConfigError = PathError
_LIB_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULTS_DIR = os.path.join(_LIB_DIR, "_defaults")


def unique_book(tree: str) -> str:
    """The one book of a container tree, or an error naming the choice to make."""
    try:
        return _unique(tree)
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc


def checkout_root() -> str:
    """The checkout that holds this toolchain (last-resort book root)."""
    return os.path.dirname(os.path.dirname(os.path.dirname(_LIB_DIR)))


def toolchain_dir() -> str:
    """The name of the directory this toolchain sits in, inside its checkout."""
    return os.path.basename(checkout_root())


def books_in(library: str) -> list[str]:
    """Book roots directly under ``library`` (itself included when it is a book)."""
    roots: list[str] = []
    base = os.path.abspath(library)
    if config_file_of(base):
        roots.append(base)
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return roots
    for name in names:
        candidate = os.path.join(base, name)
        if config_file_of(candidate) and candidate not in roots:
            roots.append(candidate)
    return roots


def find_book_root(start: str | None = None) -> str:
    """Nearest ancestor of ``start`` that is a book or a container of books.

    Returning the container (not a book inside it) is deliberate: which book the
    process runs on is a selection, and the caller is the one that can ask for it.
    """
    current = os.path.abspath(start or os.getcwd())
    while True:
        if config_file_of(current) or container_books(current):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return ""
        current = parent


def selection_from_argv(argv: list[str]) -> str:
    """Resolve ``--book`` given on the command line before the config module loads.

    ``make.py --book``/``cli.py --book``/``tui.py --book`` are parsed only after
    import, but importing ``lib._config`` already needs a book in a multi-book
    container. This reads the flag early and accepts either a path or a directory
    name inside the checkout container; an unknown value still becomes ``BOOK_ROOT``
    so the caller's own parser reports the missing book cleanly.
    """
    value = ""
    for index, arg in enumerate(argv):
        if arg == "--book" and index + 1 < len(argv):
            value = argv[index + 1]
            break
        if arg.startswith("--book="):
            value = arg.split("=", 1)[1]
            break
    if not value:
        return ""
    if config_file_of(value):
        return os.path.abspath(value)
    base = container_dir(checkout_root())
    candidate = os.path.join(base, os.path.basename(value.rstrip(os.sep)))
    if config_file_of(candidate):
        return os.path.abspath(candidate)
    return os.path.abspath(value)


def apply_argv_selection(argv: list[str]) -> None:
    chosen = selection_from_argv(argv)
    if chosen:
        os.environ["BOOK_ROOT"] = chosen


def discover_root(start: str | None = None) -> str:
    """First look: BOOK_ROOT, then the nearest ancestor, then this checkout.

    The ancestor may be a container (`data/books/<name>/`): when it holds exactly
    one book that book is the answer, and when it holds several the process refuses
    to guess — the choice belongs to the caller (``--book`` / ``BOOK_ROOT``).
    """
    override = os.environ.get("BOOK_ROOT")
    if override:
        return os.path.abspath(override)
    found = find_book_root(start) or checkout_root()
    # container under it, the last resort is that tree's book, not the tree itself.
    if not config_file_of(found) and container_books(found):
        remembered = active_book(found)
        if remembered:
            return remembered
        return unique_book(found)
    return found


DEFAULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_defaults")


def default_path(*parts: str) -> str:
    """A file shipped inside the package: the defaults a book may opt into."""
    return os.path.join(DEFAULTS_DIR, *parts)


TEMPLATE_VERSION_FILE = "template-version.json"


def template_version() -> int:
    """Version of the packaged default template/config package.

    A book records the version it was last synced to in `book.toml
    [toolchain] template_version`; bumping the packaged package is what makes an
    older book report itself as out of date.
    """
    path = default_path(TEMPLATE_VERSION_FILE)
    try:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"cannot read template version {path}: {exc}") from exc
    version = payload.get("version") if isinstance(payload, dict) else None
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ConfigError(f"invalid template version {path}: positive integer required")
    return version


def _deep_merge(base: dict, over: dict) -> dict:
    """Keys in ``over`` win; nested dicts merge instead of replacing."""
    merged = dict(base)
    for key, value in (over or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _with_defaults(path: str, default_file: str) -> dict:
    """The book's file layered over the packaged default (book wins per key)."""
    return _deep_merge(_read_policy(default_file), _read_policy(path))


def _read_policy(path: str) -> dict:
    """Load one policy file; an absent file yields an empty mapping."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid JSON in {path}: {exc}") from exc
    return data if isinstance(data, dict) else {}


def _merge_policy(base: dict, style: dict, legacy_path: str) -> dict:
    """Merged view of base.json + style.json (or a single combined file)."""
    if not base and not style:
        return _read_policy(legacy_path)
    merged: dict = {}
    for layer in (base, style):
        for key, value in layer.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = {**merged[key], **value}
            else:
                merged[key] = value
    # toolchain budgets are exposed under [thresholds] for the callers
    merged.setdefault("thresholds", {})
    merged["thresholds"] = {**merged.get("toolchain", {}), **merged["thresholds"]}
    return merged
