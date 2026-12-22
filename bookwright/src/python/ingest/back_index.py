#!/usr/bin/env python3
"""Generate a hierarchical concept index from the outline and chapter text.

The scaffold starts with an empty `back/index.md` skeleton (`# 索引` and one letter
heading). This module fills it deterministically: section headings and packages become
main entries, every public substantive unit becomes a main entry with its public API
entries as sub-entries, and each unit cross-references its package with a `参见：` line
that resolves to a real main entry. Entry text and chapter/section references come from
the outline and the rendered chapters, never from invented prose.

Usage:
  python ingest/back_index.py [--dry-run] [--json]

Exit codes: 0 index written (or would be), 2 no outline/chapters.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Iterable

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ingest import reference_brief, source_model
from lib import _config, _errors, _fsutil

START_MARK = "<!-- auto-index:start -->"
END_MARK = "<!-- auto-index:end -->"
HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
NUMBERED_HEADING_RE = re.compile(r"^(\d+(?:\.\d+)*)\s+(.+)$")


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


def _chapter_number(chapter: dict) -> int:
    name = str(chapter.get("file") or "")
    numbering = _config.chapter_numbering().get(name) or [0]
    try:
        return int(numbering[0])
    except (TypeError, ValueError, IndexError):
        return 0


def _chapter_texts(chapters: Iterable[dict]) -> list[tuple[dict, int, str]]:
    rows: list[tuple[dict, int, str]] = []
    for chapter in chapters:
        if not isinstance(chapter, dict):
            continue
        name = str(chapter.get("file") or "")
        if not name:
            continue
        path = _config.manuscript(name)
        if not os.path.isfile(path):
            continue
        rows.append((chapter, _chapter_number(chapter), _fsutil.read_text(path)))
    return rows


def _letter(term: str) -> str:
    first = term[0].upper() if term else "?"
    return first if "A" <= first <= "Z" else "其他"


def _add_entry(
    entries: dict[str, dict],
    term: str,
    ref: str,
    chapter: int,
    *,
    kind: str = "main",
    weight: float = 0.0,
) -> None:
    term = " ".join(str(term or "").split()).strip()
    if not term or len(term) > 80:
        return
    entry = entries.setdefault(
        term,
        {
            "term": term,
            "refs": [],
            "chapters": [],
            "sub_entries": [],
            "see_also": [],
            "weight": weight,
        },
    )
    if ref and ref not in entry["refs"]:
        entry["refs"].append(ref)
    if chapter and chapter not in entry["chapters"]:
        entry["chapters"].append(chapter)
    entry["weight"] = max(float(entry.get("weight") or 0.0), float(weight))


def _parse_headings(text: str, chapter: int) -> list[tuple[str, str]]:
    """(title, section_ref) for headings in one chapter manuscript."""
    out: list[tuple[str, str]] = []
    for line in text.splitlines():
        match = HEADING_RE.match(line)
        if not match:
            continue
        level = len(match.group(1))
        title = match.group(2).strip().replace("`", "")
        if level == 1:
            if title.startswith("第") and "章" in title:
                out.append((title, f"第{chapter}章"))
            continue
        if level > 3:
            continue
        numbered = NUMBERED_HEADING_RE.match(title)
        if numbered:
            ref = f"§{numbered.group(1)}"
            title = numbered.group(2).strip() or title
        else:
            ref = f"第{chapter}章"
        if title:
            out.append((title[:60], ref))
    return out


def _section_refs(text: str, chapter: int) -> tuple[str, str, list[tuple[str, str]]]:
    """(core-types ref, API/declaration ref, parsed headings) for one chapter file."""
    parsed = _parse_headings(text, chapter)
    core = next(
        (ref for title, ref in parsed if "核心类型" in title),
        reference_brief.section_ref("core_types", chapter),
    )
    detail = next((ref for title, ref in parsed if "源码坐标明细" in title), "")
    if not detail:
        detail = next(
            (ref for title, ref in parsed if "关键 API" in title or "源码坐标" in title),
            reference_brief.section_ref("api_coords", chapter),
        )
    return core, detail, parsed


def collect_entries(outline: dict) -> list[dict]:
    """All main entries, their sub-entries and see-also targets, deduplicated."""
    chapters = _chapter_texts(outline.get("chapters") or [])
    entries: dict[str, dict] = {}
    package_terms: dict[str, dict] = {}
    unit_terms: list[tuple[str, str, int, dict]] = []
    api_refs: dict[int, str] = {}
    for chapter, number, text in chapters:
        core_ref, api_ref, headings = _section_refs(text, number)
        api_refs[number] = api_ref
        for title, ref in headings:
            _add_entry(entries, title, ref, number, weight=1.0)
        packages = chapter.get("packages")
        if not isinstance(packages, dict):
            continue
        for pkg, info in packages.items():
            if not isinstance(info, dict):
                continue
            pkg = str(pkg)
            pkg_ref = next(
                (ref for title, ref in headings if "模块版图" in title),
                f"第{number}章",
            )
            _add_entry(entries, pkg, pkg_ref, number, weight=float(info.get("lines") or 0))
            package_terms.setdefault(pkg, info)
            units = list(info.get("key_classes") or []) + list(info.get("unit_surface") or [])
            seen_units: set[str] = set()
            for unit in units:
                if not isinstance(unit, dict):
                    continue
                unit_name = str(unit.get("name") or unit.get("unit") or "")
                if not unit_name or unit_name in seen_units:
                    continue
                seen_units.add(unit_name)
                if source_model.is_test_unit(unit) or source_model.unit_kind(unit) == "const":
                    continue
                _add_entry(
                    entries,
                    unit_name,
                    core_ref,
                    number,
                    weight=float(unit.get("lines") or 0),
                )
                unit_terms.append((pkg, unit_name, number, unit))
            # API rows are sub-entries of their unit below; adding them as main entries
            # too duplicated `Unit.member` in the index and inflated entry counts.
    # Attach API sub-entries and see-also targets now that every main key is known.
    main_keys = set(entries)
    for pkg, unit_name, number, unit in unit_terms:
        entry = entries.get(unit_name)
        if entry is None:
            continue
        ref = api_refs.get(number) or reference_brief.section_ref("api_coords", number)
        api_names = [str(item) for item in (unit.get("api") or []) if str(item)]
        if not api_names:
            api_lines = unit.get("api_lines")
            if isinstance(api_lines, dict):
                api_names = [str(item) for item in api_lines if str(item)]
        if not api_names and unit.get("kind") == "function":
            api_names = [unit_name]
        for api in sorted(set(api_names))[:16]:
            kind = source_model.unit_kind(unit)
            label = api if kind == "function" and api == unit_name else f"{unit_name}.{api}"
            if not any(row["label"] == label for row in entry["sub_entries"]):
                entry["sub_entries"].append({"label": label, "ref": ref})
        target = pkg if pkg in main_keys and pkg != unit_name else ""
        if target and target not in entry["see_also"]:
            entry["see_also"].append(target)
    for _pkg, info in package_terms.items():
        for row in info.get("api_surface") or []:
            if not isinstance(row, dict):
                continue
            unit_name = str(row.get("unit") or "")
            api = str(row.get("api") or "")
            if not unit_name or not api or unit_name not in entries:
                continue
            label = unit_name if api == unit_name else f"{unit_name}.{api}"
            entry = entries[unit_name]
            if not any(sub["label"] == label for sub in entry["sub_entries"]):
                chapter = int((entry.get("chapters") or [1])[0])
                entry["sub_entries"].append(
                    {
                        "label": label,
                        "ref": api_refs.get(chapter)
                        or reference_brief.section_ref("api_coords", chapter),
                    }
                )
    for pkg, _info in package_terms.items():
        entry = entries.get(pkg)
        if entry is None:
            continue
        related = sorted(
            {
                unit_name
                for p, unit_name, _n, _u in unit_terms
                if p == pkg and unit_name in main_keys and unit_name != pkg
            }
        )
        for target in related[:3]:
            if target not in entry["see_also"]:
                entry["see_also"].append(target)

    def ref_key(value: str) -> tuple:
        numbers = [int(part) for part in re.findall(r"\d+", str(value))]
        return (0 if str(value).startswith("§") else 1, numbers, str(value))

    for entry in entries.values():
        entry["refs"] = sorted(dict.fromkeys(entry["refs"]), key=ref_key)
        entry["chapters"] = sorted(set(entry["chapters"]))
        entry["sub_entries"] = sorted(
            {row["label"]: row for row in entry["sub_entries"]}.values(),
            key=lambda row: (row["label"].lower(), row["label"]),
        )
        entry["see_also"] = sorted(dict.fromkeys(entry["see_also"]))
    return sorted(entries.values(), key=lambda row: (row["term"].lower(), row["term"]))


def render_entries(entries: list[dict]) -> str:
    """Markdown bodies grouped by first letter; entries carry refs, subs and 参见 lines."""
    groups: dict[str, list[dict]] = {}
    for entry in entries:
        groups.setdefault(_letter(entry["term"]), []).append(entry)
    letter_order = sorted(key for key in groups if key != "其他") + (
        ["其他"] if "其他" in groups else []
    )
    lines: list[str] = []
    for letter in letter_order:
        lines += [f"## {letter}", ""]
        for entry in sorted(
            groups[letter],
            key=lambda row: (-float(row.get("weight") or 0.0), row["term"].lower(), row["term"]),
        ):
            refs = "、".join(entry["refs"]) or f"第{entry['chapters'][0]}章"
            lines.append(f"- {entry['term']} —— {refs}")
            for sub in entry.get("sub_entries") or []:
                lines.append(f"  - {sub['label']} —— {sub['ref']}")
            if entry.get("see_also"):
                lines.append(f"  {_see_also_label()}： " + ", ".join(entry["see_also"]))
            lines.append("")
    return "\n".join(lines).rstrip() + ("\n" if lines else "")


def _see_also_label() -> str:
    try:
        return str(_config.current().term("see_also_label", "参见"))
    except Exception:
        return "参见"


def _split_existing(text: str) -> tuple[str, str, str]:
    start = text.find(START_MARK)
    end = text.find(END_MARK)
    if start >= 0 and end > start:
        return text[:start], text[start : end + len(END_MARK)], text[end + len(END_MARK) :]
    return text, "", ""


def _manual_index_sufficient(existing: str) -> bool:
    """A hand-authored index already clearing every configured floor needs no auto block."""
    if START_MARK in existing or END_MARK in existing:
        return False
    lines = existing.splitlines()
    main = sum(1 for line in lines if line.startswith("- "))
    sub = sum(1 for line in lines if re.match(r"^\s{2,}- ", line))
    see = sum(1 for line in lines if re.search(r"参见\s*[:：]", line))
    total = main + sub
    try:
        return (
            main >= int(_config.THRESHOLDS.get("index_main_min", 150))
            and sub >= int(_config.THRESHOLDS.get("index_sub_min", 50))
            and see >= int(_config.THRESHOLDS.get("index_see_also_min", 30))
            and total >= int(_config.THRESHOLDS.get("index_total_min", 120))
        )
    except (TypeError, ValueError):
        return False


def merge_index(existing: str, entries: list[dict]) -> str:
    """Put the generated index into the book, preserving user-authored entries.

    A legacy hand-authored index that already satisfies the configured floors is kept
    as-is; appending a full generated block would duplicate its letter groups and bloat
    the back matter without improving coverage.
    """
    if _manual_index_sufficient(existing):
        return existing
    before, block, after = _split_existing(existing)
    body = render_entries(entries)
    new_block = f"{START_MARK}\n{body}{END_MARK}\n"
    if block:
        prefix = before.rstrip("\n")
        suffix = after.lstrip("\n")
        out = f"{prefix}\n\n{new_block.rstrip()}\n" if prefix else new_block
        if suffix:
            out = out.rstrip("\n") + "\n\n" + suffix.rstrip("\n") + "\n"
        return out
    user_lines = [
        line
        for line in existing.splitlines()
        if line.strip().startswith("- ") and line.startswith("- ")
    ]
    if user_lines:
        return existing.rstrip("\n") + "\n\n" + new_block
    return "# 索引\n\n" + new_block


def write_index(outline: dict | None = None, *, dry_run: bool = False) -> dict:
    data = _load_outline() if outline is None else outline
    entries = collect_entries(data)
    path = _config.index_path()
    existing = _fsutil.read_text(path) if os.path.isfile(path) else ""
    merged = merge_index(existing, entries) if entries else existing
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
        epilog="Exit codes: 0 index written (or would be), 2 usage/environment error",
    )
    parser.add_argument("--dry-run", action="store_true", help="report without writing")
    parser.add_argument("--json", action="store_true", help="print summary as JSON")
    args = parser.parse_args(argv)
    summary = write_index(dry_run=args.dry_run)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        state = "would write" if args.dry_run else ("wrote" if summary["written"] else "unchanged")
        print(f"index {state}: {summary['entries']} entries → {summary['path']}")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
