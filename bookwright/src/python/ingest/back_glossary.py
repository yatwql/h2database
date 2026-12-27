#!/usr/bin/env python3
"""Generate a bounded glossary from the source outline and the chapters' own text.

A fresh book starts with an empty glossary skeleton: the terms gate then reads zero
entries and every chapter misses its terminology floor. This module fills that gap
deterministically from evidence the chapter already carries: package names, named units
and their source summaries. Only terms that literally occur in a chapter file are kept,
definitions come from the inventory (no invented prose), and entries are bounded by a
per-chapter target plus a total cap. Existing user-authored entries are preserved; only
the marked auto-generated section is replaced.

Usage:
  python ingest/back_glossary.py [--dry-run] [--json]

Exit codes: 0 glossary written (or would be), 2 no outline/inventory.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections.abc import Iterable

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import reference_brief, source_model
from lib import _config, _errors, _fsutil, _mdutil

START_MARK = "<!-- auto-glossary:start -->"
END_MARK = "<!-- auto-glossary:end -->"
# Enough entries per chapter to clear the default floor of five with one spare, and a
# hard per-chapter ceiling so a giant chapter does not dominate the book vocabulary.
DEFAULT_MIN_TERMS = 5
PER_CHAPTER_EXTRA = 1
TOTAL_TERM_CAP = 480
MAX_TOTAL_TERM_CAP = 1200
DEFINITION_LIMIT = 180
TERM_LIMIT = 60
KIND_LABELS = {"type": "类型", "function": "函数", "const": "常量", "unknown": "单元"}


def _outline_path() -> str:
    return _config.state_path("outline.json")


def _load_outline() -> dict:
    path = _outline_path()
    if not os.path.isfile(path):
        raise _errors.ToolError("error: no outline; run digest.py and outline.py first", 2)
    try:
        data = json.loads(_fsutil.read_text(path))
    except json.JSONDecodeError as exc:
        raise _errors.ToolError(f"error: invalid outline {path}: {exc}", 2) from exc
    if not isinstance(data, dict) or not isinstance(data.get("chapters"), list):
        raise _errors.ToolError(f"error: invalid outline {path}: missing chapters", 2)
    return data


def _clip(text: object, limit: int = DEFINITION_LIMIT) -> str:
    value = " ".join(str(text or "").split()).replace("**", "").strip()
    return _mdutil.clip_complete(value, limit)


def _inventory_units() -> dict[str, dict]:
    """Source-declared units by name, including ones a chapter table capped away."""
    path = _config.state_path("source-inventory.json")
    if not os.path.isfile(path):
        return {}
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (OSError, ValueError, TypeError):
        return {}
    packages = payload.get("packages") if isinstance(payload, dict) else None
    if not isinstance(packages, dict):
        return {}
    units: dict[str, dict] = {}
    for raw_pkg, info in packages.items():
        if not isinstance(info, dict):
            continue
        for unit in info.get("classes") or []:
            if not isinstance(unit, dict) or not unit.get("name"):
                continue
            if source_model.is_test_unit(unit):
                continue
            name = str(unit["name"])
            if name not in units:
                units[name] = {**unit, "package": str(raw_pkg)}
    return units


def _unit_owner_numbers() -> dict[str, int]:
    """Unit name -> chapter number that selected it in the book mapping."""
    try:
        mapping = _config.chapter_packages() or {}
        numbering = _config.chapter_numbering() or {}
    except Exception:
        return {}
    owners: dict[str, int] = {}
    for chapter_file, selectors in mapping.items():
        numbers = numbering.get(chapter_file) or []
        try:
            number = int(numbers[0])
        except (TypeError, ValueError, IndexError):
            continue
        for selector in selectors or []:
            _package, sep, unit = str(selector).partition("@")
            if sep and unit and unit not in owners:
                owners[unit] = number
    return owners


def _chapter_texts(chapters: Iterable[dict]) -> list[tuple[dict, str]]:
    rows: list[tuple[dict, str]] = []
    for chapter in chapters:
        if not isinstance(chapter, dict):
            continue
        name = str(chapter.get("file") or "")
        if not name:
            continue
        path = _config.manuscript(name)
        if not os.path.isfile(path):
            continue
        rows.append((chapter, _fsutil.read_text(path)))
    return rows


def _chapter_number(chapter: dict) -> int:
    name = str(chapter.get("file") or "")
    numbering = _config.chapter_numbering().get(name) or [0]
    try:
        return int(numbering[0])
    except (TypeError, ValueError, IndexError):
        return 0


def _unit_definition(unit: dict, number: int) -> str:
    """A Chinese definition built from inventory facts, never a bare English summary."""
    name = str(unit.get("name") or unit.get("unit") or "单元")
    kind = KIND_LABELS.get(str(unit.get("kind") or ""), "单元")
    lines = int(unit.get("lines") or 0)
    api_count = source_model.public_api_count(unit)
    rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    line = int(unit.get("line") or 0)
    where = f"`{rel}:{line}`" if rel and line > 0 else (f"`{rel}`" if rel else "")
    api_names = [str(item) for item in (unit.get("api") or []) if str(item)][:4]
    parts = [f"第{number}章涉及的{kind} `{name}`"]
    if where:
        parts.append(f"定义于 {where}")
    if lines:
        parts.append(f"实现行 {lines:,} 行（不含注释与空行）")
    if api_count:
        parts.append(f"公开入口 {api_count} 个")
    detail = "，".join(parts)
    if api_names:
        detail += "（如 " + "、".join(f"`{item}`" for item in api_names) + "）"
    summary = _clip(unit.get("summary"), DEFINITION_LIMIT).rstrip("。.;；，,")
    if summary:
        detail += f"；源码注释：{summary}"
    else:
        detail += "；" + source_model.unit_responsibility(unit, limit=80).rstrip("。.;；，,")
    return detail.replace("；；", "；") + "。"


def _package_definition(pkg: str, info: dict, number: int, numbers: list[int] | None = None) -> str:
    files = int(info.get("files") or 0)
    lines = int(info.get("lines") or 0)
    units = info.get("unit_surface") or info.get("key_classes") or []
    public_units = [
        unit
        for unit in units
        if isinstance(unit, dict)
        and source_model.is_substantive_unit(unit)
        and unit.get("public") is not False
    ]
    unit_count = len(public_units)
    api_count = source_model.package_public_entries(info)
    chapters = numbers or [number]
    scope = (
        f"第{'、'.join(str(item) for item in chapters)}章主责源码包"
        if len(chapters) > 1
        else f"第{number}章主责源码包"
    )
    detail = (
        f"{scope}，包含 {files} 个生产文件、{lines:,} 行实现，"
        f"清单列出 {unit_count} 个公开单元、{api_count} 个公开入口。"
    )
    summary = _clip(info.get("summary"), DEFINITION_LIMIT).rstrip("。.;；，,")
    if summary:
        detail += f"源码注释：{summary}"
    return detail


def _api_definition(
    unit_name: str,
    api: str,
    rel: str,
    line: int,
    number: int,
    label: str = "",
    summary: object = "",
) -> str:
    where = f"`{rel}:{line}`" if rel and line > 0 else (f"`{rel}`" if rel else "源码坐标未记录")
    api_ref = reference_brief.section_ref("api_coords", number)
    head = (
        f"`{label}` 是公开入口"
        if label and label == unit_name
        else (
            f"{f'`{label}`' if label else f'`{unit_name}` 的入口 `{api}`'} 是 `{unit_name}` 的公开入口"
        )
    )
    duty = _clip(summary, DEFINITION_LIMIT - 20).rstrip("。.;；，,") if summary else ""
    suffix = f"；职责：{duty}" if duty else ""
    return f"{head}，定义于 {where}{suffix}（第{number}章 {api_ref}）。"


def _contains(term: str, text: str) -> bool:
    """Occurrence test: whole token for Latin identifiers, plain substring for CJK."""
    value = str(term or "")
    if not value:
        return False
    if re.search(r"[A-Za-z0-9_]", value):
        pattern = rf"(?<![A-Za-z0-9_.]){re.escape(value)}(?![A-Za-z0-9_])"
        return re.search(pattern, text) is not None
    return value in text


def _candidates(chapter: dict, text: str) -> list[tuple[str, str]]:
    """(term, definition) pairs that literally occur in this chapter's text."""
    number = _chapter_number(chapter)
    packages = chapter.get("packages")
    if not isinstance(packages, dict):
        return []
    ranked: list[tuple[float, str, str]] = []
    for pkg, info in packages.items():
        if not isinstance(info, dict):
            continue
        pkg = str(pkg)
        if len(pkg) >= 2 and _contains(pkg, text):
            ranked.append(
                (float(info.get("lines") or 0) * 0.5, pkg, _package_definition(pkg, info, number))
            )
        units: list[dict] = []
        for key in ("key_classes", "classes", "unit_surface"):
            rows = info.get(key)
            if isinstance(rows, list):
                units.extend(row for row in rows if isinstance(row, dict))
        seen_units: set[str] = set()
        for unit in units:
            name = str(unit.get("name") or unit.get("unit") or "")
            if name in seen_units:
                continue
            seen_units.add(name)
            if not (2 <= len(name) <= 30) or not _contains(name, text):
                continue
            weight = float(unit.get("lines") or 0)
            ranked.append((weight, name, _unit_definition(unit, number)))
            if source_model.public_api_count(unit) == 0:
                continue
            raw_lines = unit.get("api_lines")
            api_lines: dict = dict(raw_lines) if isinstance(raw_lines, dict) else {}
            apis = [str(item) for item in (unit.get("api") or []) if str(item)]
            apis.extend(str(item) for item in api_lines if str(item) not in apis)
            rel = str(unit.get("rel") or unit.get("file") or "")
            raw_summaries = unit.get("api_summaries")
            summaries: dict = dict(raw_summaries) if isinstance(raw_summaries, dict) else {}
            for api in apis[:24]:
                label = api if api == name else f"{name}.{api}"
                if not (2 <= len(label) <= TERM_LIMIT) or not _contains(label, text):
                    continue
                line = api_lines.get(api)
                try:
                    lineno = int(line) if line is not None else 0
                except (TypeError, ValueError):
                    lineno = 0
                ranked.append(
                    (
                        max(0.5, weight * 0.2),
                        label,
                        _api_definition(
                            name,
                            api,
                            rel,
                            lineno,
                            number,
                            label=label,
                            summary=summaries.get(api),
                        ),
                    )
                )
        surface = info.get("api_surface")
        if isinstance(surface, list):
            for row in surface:
                if not isinstance(row, dict):
                    continue
                api = str(row.get("api") or "")
                unit_name = str(row.get("unit") or "")
                rel = str(row.get("rel") or "")
                label = api if api == unit_name else f"{unit_name}.{api}"
                if not (2 <= len(label) <= TERM_LIMIT) or not _contains(label, text):
                    continue
                ranked.append(
                    (
                        0.4,
                        label,
                        _api_definition(
                            unit_name,
                            api,
                            rel,
                            int(row.get("line") or 0),
                            number,
                            label=label,
                            summary=row.get("summary"),
                        ),
                    )
                )
    ranked.sort(key=lambda row: (-row[0], row[1]))
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for _weight, term, definition in ranked:
        if term in seen:
            continue
        # A definition must actually say something in Chinese; a bare package name is not one.
        if not definition or not re.search(r"[\u4e00-\u9fff]", definition):
            continue
        if len(definition) < 12:
            continue
        seen.add(term)
        out.append((term, definition))
    return out


def _min_terms() -> int:
    quality = _config.POLICY.get("quality") or {}
    try:
        return max(DEFAULT_MIN_TERMS, int(quality.get("min_terms_per_chapter", DEFAULT_MIN_TERMS)))
    except (TypeError, ValueError):
        return DEFAULT_MIN_TERMS


def _glossary_floor() -> int:
    try:
        return max(0, int(_config.THRESHOLDS.get("glossary_min_entries", 60)))
    except (TypeError, ValueError):
        return 60


def _apply_package_definitions(selected: dict[str, dict], chapters: list[tuple[dict, str]]) -> None:
    """Rewrite package-term definitions from the whole package's chapter union."""
    # A package term shared by several chapters states the whole package surface, not
    # only the first chapter's slice; otherwise its public count disagrees with the
    # package's other chapter sections and the coverage/overview counts.
    package_views: dict[str, dict] = {}
    package_numbers: dict[str, list[int]] = {}
    for chapter, _text in chapters:
        number = _chapter_number(chapter)
        pkgs = chapter.get("packages")
        if not isinstance(pkgs, dict):
            continue
        for pkg, info in pkgs.items():
            if not isinstance(info, dict):
                continue
            name = str(pkg)
            view = package_views.setdefault(
                name,
                {
                    "files": info.get("files") or 0,
                    "lines": info.get("lines") or 0,
                    "summary": info.get("summary") or "",
                    "key_classes": [],
                    "unit_surface": [],
                    "api_surface": [],
                },
            )
            view["files"] = max(int(view.get("files") or 0), int(info.get("files") or 0))
            view["lines"] = max(int(view.get("lines") or 0), int(info.get("lines") or 0))
            view["summary"] = view.get("summary") or info.get("summary") or ""
            for key in ("key_classes", "unit_surface", "api_surface"):
                rows = info.get(key)
                if not isinstance(rows, list):
                    continue
                seen = {json.dumps(row, sort_keys=True, ensure_ascii=False) for row in view[key]}
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    signature = json.dumps(row, sort_keys=True, ensure_ascii=False)
                    if signature not in seen:
                        seen.add(signature)
                        view[key].append(row)
            bucket = package_numbers.setdefault(name, [])
            if number and number not in bucket:
                bucket.append(number)
    for term, entry in selected.items():
        info = package_views.get(term)
        if info is None:
            continue
        numbers = sorted(package_numbers.get(term) or entry.get("chapters") or [1])
        entry["definition"] = _package_definition(term, info, numbers[0], numbers)


def select_entries(outline: dict) -> list[dict]:
    """Term entries bounded per chapter and by the book glossary floor.

    Every entry is backed by a literal occurrence in a chapter and a Chinese definition
    derived from the outline; units come before their public API names, and the selection
    widens when the book declares a higher `glossary_min_entries` floor.
    """
    chapters = _chapter_texts(outline.get("chapters") or [])
    if not chapters:
        return []
    floor = _min_terms()
    glossary_floor = _glossary_floor()
    target = max(floor + PER_CHAPTER_EXTRA, math.ceil(glossary_floor / len(chapters)) + 1)
    cap = min(MAX_TOTAL_TERM_CAP, max(TOTAL_TERM_CAP, len(chapters) * target * 2))
    candidates = [(chapter, text, _candidates(chapter, text)) for chapter, text in chapters]
    selected: dict[str, dict] = {}
    for _chapter, text, rows in candidates:
        present = [term for term in selected if _contains(term, text)]
        wanted = max(0, target - len(present))
        for term, definition in rows:
            if len(selected) >= cap or wanted <= 0:
                break
            if term in selected:
                continue
            selected[term] = {"term": term, "definition": definition, "chapters": []}
            wanted -= 1
    if len(selected) < glossary_floor:
        pool: list[tuple[str, str]] = []
        seen: set[str] = set()
        for _chapter, _text, rows in candidates:
            for term, definition in rows:
                if term not in seen:
                    seen.add(term)
                    pool.append((term, definition))
        for term, definition in pool:
            if len(selected) >= max(glossary_floor, cap):
                break
            if term in selected:
                continue
            selected[term] = {"term": term, "definition": definition, "chapters": []}
    inventory = _inventory_units()
    if inventory:
        owners = _unit_owner_numbers()
        for chapter, text, _rows in candidates:
            number = _chapter_number(chapter)
            for name, unit in inventory.items():
                if name in selected or len(name) < 2 or len(selected) >= cap:
                    continue
                if not _contains(name, text):
                    continue
                owner = owners.get(name, number)
                selected[name] = {
                    "term": name,
                    "definition": _unit_definition(unit, owner),
                    "chapters": [],
                }
    for entry in selected.values():
        term = entry["term"]
        refs: list[int] = []
        for chapter, text in chapters:
            number = _chapter_number(chapter)
            if number and _contains(term, text) and number not in refs:
                refs.append(number)
        entry["chapters"] = sorted(refs)
    _apply_package_definitions(selected, chapters)
    return sorted(selected.values(), key=lambda row: (row["term"].lower(), row["term"]))


def _letter(term: str) -> str:
    first = term[0].upper() if term else "?"
    return first if first.isalnum() else "其他"


def render_entries(entries: list[dict]) -> str:
    """Markdown entries grouped by first letter; every line carries its evidence refs."""
    lines: list[str] = []
    group = ""
    for entry in entries:
        letter = _letter(entry["term"])
        if letter != group:
            group = letter
            lines += [f"## {letter}", ""]
        refs = "、".join(f"第{number}章" for number in entry["chapters"])
        tail = f"（{refs}）" if refs else ""
        lines.append(f"- **{entry['term']}**：{entry['definition']}{tail}")
        lines.append("")
    return "\n".join(lines).rstrip() + ("\n" if lines else "")


def _split_existing(text: str) -> tuple[str, str, str]:
    """(user_before, generated_block, user_after) around the auto marks, if present."""
    start = text.find(START_MARK)
    end = text.find(END_MARK)
    if start >= 0 and end > start:
        return text[:start], text[start : end + len(END_MARK)], text[end + len(END_MARK) :]
    return text, "", ""


def _manual_glossary_sufficient(existing: str) -> bool:
    """A hand-authored glossary already at its configured floor needs no auto block."""
    if START_MARK in existing or END_MARK in existing:
        return False
    return len(_mdutil.GLOSSARY_ENTRY_RE.findall(existing)) >= _glossary_floor()


def merge_glossary(existing: str, entries: list[dict]) -> str:
    """Put the generated section into an existing glossary without touching user entries."""
    if _manual_glossary_sufficient(existing):
        return existing
    before, _block, after = _split_existing(existing)
    user_text = (
        (before + after)
        if (before or after) and (START_MARK in existing or END_MARK in existing)
        else existing
    )
    user_terms = {term.strip().lower() for term in _mdutil.GLOSSARY_ENTRY_RE.findall(user_text)}
    generated = [entry for entry in entries if entry["term"].lower() not in user_terms]
    if not generated and not _block:
        return existing
    block_lines = [START_MARK]
    block_body = render_entries(generated)
    if block_body:
        block_lines.append(block_body.rstrip("\n"))
    block_lines.append(END_MARK)
    block = "\n".join(block_lines) + "\n"
    if _block:
        prefix = before.rstrip("\n")
        suffix = after.lstrip("\n")
        out = f"{prefix}\n\n{block.rstrip()}\n" if prefix else block
        if suffix:
            out = out.rstrip("\n") + "\n\n" + suffix.rstrip("\n") + "\n"
        return out
    if user_terms:
        base = existing.rstrip("\n")
        return f"{base}\n\n{block}"
    header = "# 术语表\n\n"
    return header + block


def write_glossary(outline: dict | None = None, *, dry_run: bool = False) -> dict:
    """Generate, merge and optionally write the glossary; returns a small summary."""
    data = _load_outline() if outline is None else outline
    entries = select_entries(data)
    path = _config.glossary_path()
    existing = _fsutil.read_text(path) if os.path.isfile(path) else ""
    merged = merge_glossary(existing, entries) if entries else existing
    changed = merged != existing
    if changed and not dry_run:
        _fsutil.ensure_dir(path)
        _fsutil.write_text(path, merged)
    return {
        "path": path,
        "entries": len(entries),
        "written": bool(changed and not dry_run),
        "changed": changed,
        "dry_run": dry_run,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 glossary written (or would be), 2 usage/environment error",
    )
    parser.add_argument("--dry-run", action="store_true", help="report without writing")
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    args = parser.parse_args(argv)
    summary = write_glossary(dry_run=args.dry_run)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        state = "would write" if args.dry_run else ("wrote" if summary["written"] else "unchanged")
        print(f"glossary {state}: {summary['entries']} entries → {summary['path']}")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
