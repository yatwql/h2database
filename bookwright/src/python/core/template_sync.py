#!/usr/bin/env python3
"""Sync an existing book's default-managed configuration with the packaged package.

The packaged defaults under ``lib/_defaults/`` carry an explicit template package
version (``template-version.json``). A book records the version it last synced in
``book.toml [toolchain] template_version``; a missing field reads as version 0.
This module brings an older book forward conservatively:

* ``base.json`` / ``style.json``: deep-merge missing keys only. Book-specific
  sources, paths, logging, budgets, thresholds, terminology, limits and custom
  values are never replaced; keys already declared in ``book.toml`` are not copied
  into ``base.json`` (or ``style.json``) so the configuration registry keeps one
  home per key.
* ``templates.toml``: add missing template keys; report keys whose book value
  differs from the packaged default and preserve them. Text insertion keeps the
  existing file's layout and comments; a missing file is copied from the package.
* ``language/<code>.json``: add missing keys, preserve existing values.
* ``baselines/``: add missing seed files from the packaged baseline manifest;
  existing seed files are never overwritten (they hold reviewed data).
* ``book.toml``: only set/update ``[toolchain] template_version``; comments,
  layout, chapters, sources and every other key are left untouched.

``--check`` / ``--dry-run`` report what would change and write nothing
(``--check`` exits 1 when the book is out of date). Normal sync writes the safe
additions and updates the recorded version. ``--force`` additionally overwrites
existing keys in default-managed prose/config files (``templates.toml`` and
``language/<code>.json``) with the packaged values while preserving book-only
keys; it still keeps ``base.json``/``style.json`` values and existing baseline
seed files, and never deletes book-specific config, chapters or sources.

Usage:
  python core/template_sync.py [--check|--dry-run] [--force] [--json]

Exit codes:
  0  success, or --check found the book up to date
  1  --check found the book out of date (changes would be applied)
  2  configuration or usage error
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import tomllib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil

BASELINE_KINDS = ("accepted", "counts", "records")
NOTE_KEY = "_note"


class TemplateSyncError(RuntimeError):
    """A book or packaged default could not be read or safely written."""


def template_version() -> int:
    """The packaged default template package version."""
    try:
        return _config.template_version()
    except _config.ConfigError as exc:
        raise TemplateSyncError(str(exc)) from exc


def __getattr__(name: str):
    """Expose ``TEMPLATE_VERSION`` as the current packaged version, read lazily."""
    if name == "TEMPLATE_VERSION":
        return template_version()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _read_text(path: str) -> str:
    try:
        return _fsutil.read_text_raw(path)
    except OSError as exc:
        raise TemplateSyncError(f"cannot read {path}: {exc}") from exc


def _write_text(path: str, text: str) -> None:
    try:
        _fsutil.ensure_dir(path)
        _fsutil.write_text(path, text)
    except (_errors.ToolError, OSError) as exc:
        raise TemplateSyncError(f"cannot write {path}: {exc}") from exc


def _display(path: str, root: str, tree_root: str) -> str:
    base = root if path == root or path.startswith(root + os.sep) else tree_root
    return os.path.relpath(path, base).replace(os.sep, "/")


def _dotted(parts: tuple[str, ...]) -> str:
    return ".".join(parts)


def _parse_toml_text(text: str, label: str) -> dict:
    try:
        payload = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise TemplateSyncError(f"invalid TOML in {label}: {exc}") from exc
    if not isinstance(payload, dict):
        raise TemplateSyncError(f"invalid TOML in {label}: table required")
    return payload


def _read_json_file(path: str, label: str) -> dict | None:
    """A JSON object from ``path``; ``None`` when the file is absent."""
    if not os.path.isfile(path):
        return None
    text = _read_text(path)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise TemplateSyncError(f"invalid JSON in {label}: {exc}") from exc
    if not isinstance(payload, dict):
        raise TemplateSyncError(f"invalid JSON in {label}: object required")
    return payload


def _packaged_json(*parts: str) -> dict:
    path = _config.default_path(*parts)
    label = "/".join(parts)
    payload = _read_json_file(path, label)
    if payload is None:
        raise TemplateSyncError(f"packaged default missing: {path}")
    return payload


def _packaged_text(*parts: str) -> str:
    path = _config.default_path(*parts)
    if not os.path.isfile(path):
        raise TemplateSyncError(f"packaged default missing: {path}")
    return _read_text(path)


def _leaf_paths(data: dict, prefix: tuple[str, ...] = ()) -> set[str]:
    found: set[str] = set()
    for key, value in data.items():
        path = (*prefix, str(key))
        if isinstance(value, dict):
            nested = _leaf_paths(value, path)
            found |= nested or {_dotted(path)}
        else:
            found.add(_dotted(path))
    return found


def _fill_missing(
    existing: dict,
    default: dict,
    prefix: tuple[str, ...] = (),
    skip: frozenset[str] = frozenset(),
) -> tuple[dict, list[str], list[str]]:
    """Deep-merge ``default`` under ``existing``: existing values always win."""
    result = copy.deepcopy(existing)
    additions: list[str] = []
    changed: list[str] = []
    for key, dval in default.items():
        if key == NOTE_KEY:
            continue
        path = (*prefix, str(key))
        dotted = _dotted(path)
        if dotted in skip:
            continue
        if key not in result:
            if isinstance(dval, dict):
                if not dval:
                    result[key] = {}
                    additions.append(dotted)
                else:
                    nested, nested_adds, _unchanged = _fill_missing({}, dval, path, skip)
                    if nested:
                        result[key] = nested
                    additions.extend(nested_adds)
            else:
                result[key] = copy.deepcopy(dval)
                additions.append(dotted)
            continue
        current = result[key]
        if isinstance(dval, dict):
            if isinstance(current, dict):
                nested, nested_adds, nested_changed = _fill_missing(current, dval, path, skip)
                result[key] = nested
                additions.extend(nested_adds)
                changed.extend(nested_changed)
            else:
                changed.append(dotted)
        elif current != dval:
            changed.append(dotted)
    return result, additions, changed


def _overlay_defaults(
    existing: dict,
    default: dict,
    prefix: tuple[str, ...] = (),
    skip: frozenset[str] = frozenset(),
) -> tuple[dict, list[str]]:
    """Overwrite default keys with packaged values while keeping book-only keys."""
    result = copy.deepcopy(existing)
    overwritten: list[str] = []
    for key, dval in default.items():
        if key == NOTE_KEY:
            continue
        path = (*prefix, str(key))
        dotted = _dotted(path)
        if dotted in skip:
            continue
        if key not in result:
            if isinstance(dval, dict):
                nested, _adds, _changed = _fill_missing({}, dval, path, skip)
                if nested:
                    result[key] = nested
            else:
                result[key] = copy.deepcopy(dval)
            continue
        current = result[key]
        if isinstance(dval, dict):
            if isinstance(current, dict):
                nested, nested_overwritten = _overlay_defaults(current, dval, path, skip)
                result[key] = nested
                overwritten.extend(nested_overwritten)
            else:
                overwritten.append(dotted)
                result[key] = copy.deepcopy(dval)
        else:
            if current != dval:
                overwritten.append(dotted)
            result[key] = copy.deepcopy(dval)
    return result, overwritten


def _book_declared_paths(book_data: dict) -> frozenset[str]:
    """Dotted leaf paths ``book.toml`` already declares, so defaults never duplicate them."""
    return frozenset(_leaf_paths(book_data))


def _book_template_version(book_data: dict, book_toml: str) -> int:
    toolchain = book_data.get("toolchain")
    if toolchain is None:
        return 0
    if not isinstance(toolchain, dict):
        raise TemplateSyncError(f"invalid [toolchain] in {book_toml}: table required")
    raw = toolchain.get("template_version")
    if raw is None:
        return 0
    if not isinstance(raw, int) or isinstance(raw, bool) or raw < 0:
        raise TemplateSyncError(
            f"invalid [toolchain].template_version in {book_toml}: non-negative integer required"
        )
    return raw


def _with_section_line(text: str, section: str, key: str, line: str) -> str:
    """Set one key inside ``[section]`` without touching the rest of the file."""
    lines = text.splitlines()
    header = next((i for i, row in enumerate(lines) if row.strip() == f"[{section}]"), -1)
    if header < 0:
        body = text.rstrip("\n")
        joiner = "\n\n" if body else ""
        return f"{body}{joiner}[{section}]\n{line}\n"
    end = next(
        (i for i in range(header + 1, len(lines)) if lines[i].lstrip().startswith("[")),
        len(lines),
    )
    for index in range(header + 1, end):
        if lines[index].split("=", 1)[0].strip() == key:
            indent = lines[index][: len(lines[index]) - len(lines[index].lstrip())]
            lines[index] = indent + line
            return "\n".join(lines) + "\n"
    insert_at = end
    while insert_at > header + 1 and not lines[insert_at - 1].strip():
        insert_at -= 1
    lines.insert(insert_at, line)
    return "\n".join(lines) + "\n"


def _toml_key(key: str) -> str:
    if key and all(ch.isascii() and (ch.isalnum() or ch in "_-") for ch in key):
        return key
    return json.dumps(key, ensure_ascii=False)


def _toml_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    if isinstance(value, dict):
        if not value:
            return "{}"
        pairs = ", ".join(f"{_toml_key(str(k))} = {_toml_value(v)}" for k, v in value.items())
        return "{ " + pairs + " }"
    raise TemplateSyncError(f"unsupported TOML value in defaults: {value!r}")


def _render_toml(data: dict) -> str:
    lines: list[str] = []

    def emit(table: dict, prefix: tuple[str, ...]) -> None:
        scalars = [(k, v) for k, v in table.items() if not isinstance(v, dict)]
        tables = [(k, v) for k, v in table.items() if isinstance(v, dict)]
        if prefix and (scalars or not tables):
            if lines:
                lines.append("")
            lines.append("[" + ".".join(_toml_key(part) for part in prefix) + "]")
        for key, value in scalars:
            lines.append(f"{_toml_key(str(key))} = {_toml_value(value)}")
        for key, value in tables:
            emit(value, (*prefix, str(key)))

    emit(data, ())
    return ("\n".join(lines) + "\n") if lines else ""


def _missing_assignments(
    existing: dict, merged: dict, prefix: tuple[str, ...] = ()
) -> list[tuple[tuple[str, ...], str, object]]:
    assignments: list[tuple[tuple[str, ...], str, object]] = []
    for key, value in merged.items():
        if key not in existing:
            if isinstance(value, dict):
                if not value:
                    assignments.append((prefix, str(key), {}))
                else:
                    assignments.extend(_missing_assignments({}, value, (*prefix, str(key))))
            else:
                assignments.append((prefix, str(key), value))
        elif isinstance(value, dict) and isinstance(existing[key], dict):
            assignments.extend(_missing_assignments(existing[key], value, (*prefix, str(key))))
    return assignments


def _insert_toml_assignments(
    text: str, assignments: list[tuple[tuple[str, ...], str, object]]
) -> str:
    grouped: dict[tuple[str, ...], list[str]] = {}
    for table_path, key, value in assignments:
        grouped.setdefault(table_path, []).append(f"{_toml_key(key)} = {_toml_value(value)}")
    lines = text.splitlines()
    for table_path, rendered in grouped.items():
        if not table_path:
            index = next((i for i, row in enumerate(lines) if row.lstrip().startswith("[")), -1)
            insert_at = index if index >= 0 else len(lines)
            lines[insert_at:insert_at] = rendered
            continue
        target = ".".join(table_path)
        header = -1
        for index, row in enumerate(lines):
            stripped = row.strip()
            if not (stripped.startswith("[") and stripped.endswith("]")):
                continue
            if stripped.startswith("[["):
                continue
            if stripped[1:-1].replace(" ", "") == target:
                header = index
                break
        if header < 0:
            if lines and lines[-1].strip():
                lines.append("")
            lines.append("[" + ".".join(_toml_key(part) for part in table_path) + "]")
            lines.extend(rendered)
            continue
        end = next(
            (i for i in range(header + 1, len(lines)) if lines[i].lstrip().startswith("[")),
            len(lines),
        )
        insert_at = end
        while insert_at > header + 1 and not lines[insert_at - 1].strip():
            insert_at -= 1
        lines[insert_at:insert_at] = rendered
    return "\n".join(lines).rstrip("\n") + "\n"


def _merged_toml_text(existing_text: str, existing: dict, merged: dict) -> str:
    """Text for ``merged``, keeping the original layout when only keys are added."""
    assignments = _missing_assignments(existing, merged)
    if assignments:
        candidate = _insert_toml_assignments(existing_text, assignments)
        try:
            if tomllib.loads(candidate) == merged:
                return candidate
        except tomllib.TOMLDecodeError:
            pass
    candidate = _render_toml(merged)
    try:
        parsed = tomllib.loads(candidate)
    except tomllib.TOMLDecodeError as exc:
        raise TemplateSyncError(f"cannot render merged templates.toml: {exc}") from exc
    if parsed != merged:
        raise TemplateSyncError("rendered templates.toml does not match merged defaults")
    return candidate


LEGACY_DEEP_DIVE_REF = "§{num}.3"


def _migrate_deep_dive(templates: dict) -> bool:
    """Move an old ``§{num}.3`` deep-dive ref onto the role ref ``{api_ref}``.

    The old skeleton pointed at the API appendix by its fixed top-level number; the
    reference-calibrated skeleton reorders appendices and resolves the number per
    chapter, so a copied old template line would point at whichever section now
    sits third.
    """
    deep = templates.get("deep_dive")
    if not isinstance(deep, list):
        return False
    changed = False
    migrated: list = []
    for item in deep:
        if isinstance(item, str) and LEGACY_DEEP_DIVE_REF in item:
            item = item.replace(LEGACY_DEEP_DIVE_REF, "{api_ref}")
            changed = True
        migrated.append(item)
    templates["deep_dive"] = migrated
    return changed


def _valid_seed(seed: object) -> bool:
    if not isinstance(seed, dict):
        return False
    name = str(seed.get("file") or "")
    data = seed.get("data")
    return bool(
        name.endswith(".json")
        and os.path.basename(name) == name
        and isinstance(seed.get("gate"), str)
        and seed.get("gate")
        and seed.get("kind") in BASELINE_KINDS
        and isinstance(seed.get("keyed_by"), str)
        and seed.get("keyed_by")
        and isinstance(data, dict)
        and all(value in ({}, [], "") for value in data.values())
    )


def _load_baseline_manifest() -> dict:
    path = _config.default_path("baselines", "manifest.json")
    if not os.path.isfile(path):
        raise TemplateSyncError(f"packaged baseline manifest missing: {path}")
    text = _read_text(path)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise TemplateSyncError(f"invalid packaged baseline manifest {path}: {exc}") from exc
    seeds = payload.get("seeds") if isinstance(payload, dict) else None
    if not isinstance(seeds, list) or payload.get("schema") != 1:
        raise TemplateSyncError(f"invalid packaged baseline manifest {path}: schema/seeds missing")
    for seed in seeds:
        if not _valid_seed(seed):
            raise TemplateSyncError(f"invalid packaged baseline manifest {path}: bad seed {seed!r}")
    return payload


def _baseline_payload(manifest_note: str, seed: dict) -> str:
    payload = {
        "schema": 1,
        "gate": seed["gate"],
        "kind": seed["kind"],
        "keyed_by": seed["keyed_by"],
        "note": manifest_note,
        "seeded": True,
    }
    payload.update(seed.get("data") or {})
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _resolve_root(book_root: str | None) -> str:
    if book_root:
        return os.path.abspath(book_root)
    try:
        return os.path.abspath(_config.current().root)
    except _config.ConfigError:
        try:
            return os.path.abspath(_config.resolve_book_root())
        except _config.ConfigError as exc:
            raise TemplateSyncError(str(exc)) from exc


def _layout_paths(root: str, cfg: _config.Config) -> tuple[str, str]:
    """Target dirs for the book's config and template files, from `_config`.

    A container book keeps its own `meta/config` and `meta/templates`; a tree
    book keeps the shared policy and template directories. Both come from the
    book's own `[paths]` through `Config`, so sync targets the same files the
    readers of that book resolve.
    """
    if os.path.abspath(cfg.root) != os.path.abspath(cfg.tree_root):
        config_dir = os.path.join(os.path.dirname(cfg.book_toml), "config")
    else:
        config_dir = cfg.config_dir
    templates_file = cfg.template_path("templates.toml")
    return config_dir, templates_file


def _summary_template() -> dict:
    return {
        "book": "",
        "template_version": {"before": 0, "current": 0, "after": 0, "updated": False},
        "dry_run": False,
        "force": False,
        "outdated": False,
        "up_to_date": True,
        "changes": [],
        "additions": {
            "base": [],
            "style": [],
            "templates": [],
            "language": [],
            "baselines": [],
            "files": [],
        },
        "changed_defaults": {"base": [], "style": [], "templates": [], "language": []},
        "overwritten": {"templates": [], "language": []},
        "warnings": [],
        "written": [],
    }


def sync_book(book_root: str | None = None, *, check: bool = False, force: bool = False) -> dict:
    """Bring one book's default-managed files up to the packaged template version.

    Returns a JSON-serializable summary dict. All inputs are parsed and validated
    before anything is written, so a malformed configuration raises
    :class:`TemplateSyncError` without leaving partial writes.
    """
    dry_run = bool(check)
    root = _resolve_root(book_root)
    if not _config.config_file_of(root):
        raise TemplateSyncError(f"not a book (missing book.toml under {root})")
    try:
        cfg = _config.Config(root)
    except _config.ConfigError as exc:
        raise TemplateSyncError(str(exc)) from exc
    root = cfg.root
    tree_root = cfg.tree_root
    book_toml = cfg.book_toml
    book_text = _read_text(book_toml)
    book_data = _parse_toml_text(book_text, book_toml)
    current_version = template_version()
    existing_version = _book_template_version(book_data, book_toml)
    declared = _book_declared_paths(book_data)

    packaged_base = _packaged_json("base.json")
    packaged_style = _packaged_json("style.json")
    packaged_templates_text = _packaged_text("templates.toml")
    packaged_templates = _parse_toml_text(packaged_templates_text, "packaged templates.toml")
    manifest = _load_baseline_manifest()

    summary = _summary_template()
    summary["book"] = root
    summary["dry_run"] = dry_run
    summary["force"] = bool(force)
    summary["template_version"] = {
        "before": existing_version,
        "current": current_version,
        "after": existing_version,
        "updated": False,
    }
    writes: dict[str, str] = {}

    def change(path: str, kind: str, detail: str) -> None:
        summary["changes"].append(
            {"file": _display(path, root, tree_root), "kind": kind, "detail": detail}
        )

    config_dir, templates_file = _layout_paths(root, cfg)

    def plan_json(path: str, label: str, default: dict, *, overwrite: bool) -> None:
        existing = _read_json_file(path, label)
        base = existing or {}
        merged, additions, changed = _fill_missing(base, default, skip=declared)
        overwritten: list[str] = []
        if overwrite and force and existing is not None:
            merged, overwritten = _overlay_defaults(existing, default, skip=declared)
        section = "base" if label.endswith("base.json") else "style"
        summary["additions"][section] = additions
        summary["changed_defaults"][section] = changed
        display = _display(path, root, tree_root)
        if existing is None:
            summary["additions"]["files"].append(display)
            change(path, "create", "packaged defaults")
            writes[path] = json.dumps(merged, ensure_ascii=False, indent=2) + "\n"
        elif merged != existing:
            detail = ", ".join(additions) if additions else ", ".join(overwritten)
            if additions and overwritten:
                detail = f"overwrite: {', '.join(overwritten)}; add: {', '.join(additions)}"
            kind = "overwrite" if overwritten else "add"
            change(path, kind, detail)
            writes[path] = json.dumps(merged, ensure_ascii=False, indent=2) + "\n"

    plan_json(os.path.join(config_dir, "base.json"), "base.json", packaged_base, overwrite=False)
    plan_json(os.path.join(config_dir, "style.json"), "style.json", packaged_style, overwrite=False)

    existing_text = _read_text(templates_file) if os.path.isfile(templates_file) else ""
    existing_templates = _parse_toml_text(existing_text, templates_file) if existing_text else None
    if existing_templates is None:
        merged_t, adds_t, changed_t = _fill_missing({}, packaged_templates)
        summary["additions"]["templates"] = adds_t
        summary["changed_defaults"]["templates"] = changed_t
        display = _display(templates_file, root, tree_root)
        summary["additions"]["files"].append(display)
        change(templates_file, "create", "packaged templates")
        writes[templates_file] = packaged_templates_text
    else:
        migrated_t = _migrate_deep_dive(existing_templates) if existing_version < 7 else False
        merged_t, adds_t, changed_t = _fill_missing(existing_templates, packaged_templates)
        if migrated_t:
            adds_t = [*adds_t, "deep_dive -> {api_ref}"]
        overwritten_t: list[str] = []
        if force:
            merged_t, overwritten_t = _overlay_defaults(existing_templates, packaged_templates)
        summary["additions"]["templates"] = adds_t
        summary["changed_defaults"]["templates"] = changed_t
        summary["overwritten"]["templates"] = overwritten_t
        if merged_t != existing_templates:
            new_text = _merged_toml_text(existing_text, existing_templates, merged_t)
            if overwritten_t:
                detail = f"overwrite: {', '.join(overwritten_t)}"
                if adds_t:
                    detail += f"; add: {', '.join(adds_t)}"
                kind = "overwrite"
            else:
                detail = ", ".join(adds_t)
                kind = "add"
            change(templates_file, kind, detail)
            writes[templates_file] = new_text

    code = cfg.language_code
    packaged_lang_path = _config.default_path("language", f"{code}.json")
    language_path = os.path.join(cfg.language_dir, f"{code}.json")
    language_display = _display(language_path, root, tree_root)
    if not os.path.isfile(packaged_lang_path):
        summary["warnings"].append(
            f"no packaged language pack for {code!r}; skipped {language_display}"
        )
    else:
        packaged_lang = _read_json_file(packaged_lang_path, f"packaged language/{code}.json")
        existing_lang = _read_json_file(language_path, language_display)
        base_lang = existing_lang or {}
        merged_lang, adds_l, changed_l = _fill_missing(base_lang, packaged_lang or {})
        overwritten_l: list[str] = []
        if force and existing_lang is not None:
            merged_lang, overwritten_l = _overlay_defaults(existing_lang, packaged_lang or {})
        summary["additions"]["language"] = adds_l
        summary["changed_defaults"]["language"] = changed_l
        summary["overwritten"]["language"] = overwritten_l
        if existing_lang is None:
            summary["additions"]["files"].append(language_display)
            change(language_path, "create", "packaged language pack")
            writes[language_path] = json.dumps(merged_lang, ensure_ascii=False, indent=2) + "\n"
        elif merged_lang != existing_lang:
            detail = ", ".join(adds_l) if adds_l else ", ".join(overwritten_l)
            if adds_l and overwritten_l:
                detail = f"overwrite: {', '.join(overwritten_l)}; add: {', '.join(adds_l)}"
            kind = "overwrite" if overwritten_l else "add"
            change(language_path, kind, detail)
            writes[language_path] = json.dumps(merged_lang, ensure_ascii=False, indent=2) + "\n"

    note = str(manifest.get("note") or "")
    baselines_dir = cfg.baseline_dir()
    for seed in manifest["seeds"]:
        target = os.path.join(baselines_dir, seed["file"])
        if os.path.exists(target):
            continue
        writes[target] = _baseline_payload(note, seed)
        summary["additions"]["baselines"].append(seed["file"])
        change(target, "create", "baseline seed")

    if existing_version > current_version:
        summary["warnings"].append(
            f"book template_version {existing_version} is newer than packaged "
            f"{current_version}; version was not lowered"
        )
    elif existing_version < current_version:
        new_book_text = _with_section_line(
            book_text, "toolchain", "template_version", f"template_version = {current_version}"
        )
        expected = copy.deepcopy(book_data)
        toolchain = expected.get("toolchain")
        if toolchain is None:
            expected["toolchain"] = {"template_version": current_version}
        elif isinstance(toolchain, dict):
            toolchain["template_version"] = current_version
        if _parse_toml_text(new_book_text, book_toml) != expected:
            raise TemplateSyncError(
                f"cannot safely update [toolchain].template_version in {book_toml}"
            )
        writes[book_toml] = new_book_text
        summary["template_version"]["after"] = current_version
        summary["template_version"]["updated"] = True
        change(
            book_toml,
            "update",
            f"toolchain.template_version = {current_version} (was {existing_version})",
        )

    summary["outdated"] = bool(summary["changes"])
    summary["up_to_date"] = not summary["outdated"]
    if not dry_run:
        for path, text in writes.items():
            _write_text(path, text)
        summary["written"] = [_display(path, root, tree_root) for path in writes]
    return summary


def action(force: bool = False, check: bool = False, **_: object) -> tuple[int, str]:
    """Action-channel wrapper: `(exit code, rendered summary or error text)`."""
    try:
        summary = sync_book(check=check, force=force)
    except TemplateSyncError as exc:
        return 2, f"error: {exc}\n"
    text = render_summary(summary)
    if check and summary["outdated"]:
        return 1, text
    return 0, text


def render_summary(summary: dict) -> str:
    """Human-readable account of what a sync found, planned or applied."""
    version = summary["template_version"]
    before, current = version["before"], version["current"]
    lines = [f"book: {summary['book']}"]
    if version["updated"]:
        lines.append(f"template_version: {before} -> {current} (packaged {current})")
    else:
        lines.append(f"template_version: {before} (packaged {current})")
    state = "outdated" if summary["outdated"] else "up to date"
    mode = " [dry-run]" if summary["dry_run"] else (" [force]" if summary["force"] else "")
    lines.append(f"status: {state}{mode}")
    changes = summary["changes"]
    if changes:
        lines.append("changes:")
        for item in changes:
            lines.append(f"  - {item['file']} [{item['kind']}]: {item['detail']}")
    else:
        lines.append("changes: none")
    defaults = summary["changed_defaults"]
    changed_lines = [
        f"  - {name}: {', '.join(defaults[name])}"
        for name in ("base", "style", "templates", "language")
        if defaults.get(name)
    ]
    if changed_lines:
        lines.append("changed default keys (preserved):")
        lines.extend(changed_lines)
    overwritten = summary["overwritten"]
    overwritten_lines = [
        f"  - {name}: {', '.join(overwritten[name])}"
        for name in ("templates", "language")
        if overwritten.get(name)
    ]
    if overwritten_lines:
        lines.append("overwritten by --force:")
        lines.extend(overwritten_lines)
    if summary.get("warnings"):
        lines.append("warnings:")
        lines.extend(f"  - {warning}" for warning in summary["warnings"])
    if not changes:
        lines.append("result: no changes needed")
    elif summary["dry_run"]:
        lines.append(f"result: {len(changes)} change(s) would be applied")
    else:
        lines.append(f"result: {len(changes)} change(s) applied")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="report out-of-date state without writing (exit 1)"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="preview changes without writing (exit 0)"
    )
    parser.add_argument(
        "--force", action="store_true", help="overwrite default-managed template/language keys"
    )
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    args = parser.parse_args(argv)
    try:
        summary = sync_book(check=bool(args.check or args.dry_run), force=bool(args.force))
    except TemplateSyncError as exc:
        if args.json:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        sys.stdout.write(render_summary(summary))
    if args.check and summary["outdated"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
