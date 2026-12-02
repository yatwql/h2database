#!/usr/bin/env python3
"""The configuration registry: which key belongs to which file, and who reads it.

Three questions every configuration surface has to answer, and none of them were
asked before this module existed (six dead keys and one contradictory pair were found
by hand):

  UNREGISTERED  a key in a config file that the registry does not know — either a typo
                or a key no code reads; both are found here instead of months later
  READERLESS    a registry row with no reader: the registry must not invent policy
  DUPLICATE     the same key declared in `book.toml` and `base.json`; the merge order
                decides which one wins, and that is not something a reader can see

The registry itself is data (`_defaults/config-schema.json`), so a new key is one
line, reviewed in the same diff as the code that reads it.
"""

from __future__ import annotations

import fnmatch
import json
import os

from lib import _fsutil
from lib import layout as _layout
from lib._lazy import config as _config

SCHEMA_NAME = "config-schema.json"
# Files whose keys are part of a book's identity rather than the toolchain's policy.
CONFIG_FILES = ("book.toml", "base.json", "style.json", "llm_settings.json", "llm_provider.json")
# The layout keys are read in one place (`Layout.from_mapping`, or `layout.print_knob`
# for the print-only ones), so their rows name one reader.
LAYOUT_READER = "lib/layout.py"


def layout_rows() -> dict[str, str]:
    """The `[toolchain] layout_*` rows, derived from `lib/_defaults/layout.json`.

    The layout keys are declared once, in the profile file that `lib/layout.py` reads;
    keeping a hand-written copy of them here is how ~20 keys the renderer really reads
    came to be rejected as UNREGISTERED. A key added there is registered by this loop.
    """
    return {f"toolchain.{key}": LAYOUT_READER for key in _layout.KEYS}


def schema_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "_defaults", SCHEMA_NAME)


def schema() -> dict:
    path = schema_path()
    try:
        return json.loads(_fsutil.read_text(path))
    except (OSError, ValueError) as exc:
        # the registry ships with the toolchain: an unreadable one is a broken install,
        # and saying so beats a traceback from the parser
        raise _config.ConfigError(f"cannot read the config registry {path}: {exc}") from exc


def load(name: str) -> dict:
    """One configuration file of the active book, or {} when it is absent."""
    path = _config.CONFIG_PATH if name == "book.toml" else _config.config_path(name)
    if not os.path.isfile(path):
        return {}
    text = _fsutil.read_text(path)
    try:
        if name.endswith(".toml"):
            import tomllib  # noqa: PLC0415 - only needed for the one TOML file

            return tomllib.loads(text)
        return json.loads(text)
    except ValueError as exc:
        # a file that cannot be parsed is a configuration error with a name, not the
        # traceback of whichever parser happened to reach it first
        raise _config.ConfigError(f"cannot parse {path}: {exc}") from exc


def leaves(data: dict, prefix: str = "") -> list[tuple[str, str]]:
    """(dotted path, leaf name) for every scalar in a configuration mapping."""
    out: list[tuple[str, str]] = []
    for key, value in data.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict):
            out.extend(leaves(value, path + "."))
        elif isinstance(value, list) and value and isinstance(value[0], dict):
            # a list of objects is data, not a knob: `sources.roots[]` carries per-tree
            # labels that no schema can enumerate
            continue
        else:
            out.append((path, key))
    return out


def _is_open(path: str, leaf: str, rules: list[str]) -> bool:
    return any(
        fnmatch.fnmatch(path, rule)
        or fnmatch.fnmatch(path, rule + ".*")
        or fnmatch.fnmatch(leaf, rule)
        for rule in rules
    )


def findings() -> list[dict]:
    """Every registry problem in the active book, in a stable order."""
    registry = schema()
    open_tables = registry.get("open_tables") or {}
    ignored = set(registry.get("ignored") or [])
    entries = registry.get("entries") or {}
    out: list[dict] = []
    declared: dict[str, list[str]] = {}

    for name in CONFIG_FILES:
        data = load(name)
        if not data:
            continue
        rules = open_tables.get(name) or []
        known = entries.get(name) or {}
        if name == "base.json":
            # the layout keys have no rows in the registry file: they are derived from
            # the one list, and they win over anything left there by hand
            known = {**known, **layout_rows()}
        for path, leaf in leaves(data):
            if leaf in ignored or _is_open(path, leaf, rules):
                continue
            declared.setdefault(path, []).append(name)
            if path not in known:
                out.append(
                    {
                        "kind": "UNREGISTERED",
                        "file": name,
                        "key": path,
                        "detail": "no registry row: register it (with its reader) or remove it",
                    }
                )
        for path, reader in known.items():
            if not reader:
                out.append(
                    {
                        "kind": "READERLESS",
                        "file": name,
                        "key": path,
                        "detail": "the registry names no reader for this key",
                    }
                )

    for path, files in declared.items():
        places = sorted(set(files))
        if len(places) > 1:
            out.append(
                {
                    "kind": "DUPLICATE",
                    "file": ",".join(places),
                    "key": path,
                    "detail": "declared in more than one config file; the merge order decides",
                }
            )
    return out
