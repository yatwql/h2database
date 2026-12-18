#!/usr/bin/env python3
"""Snapshot and diff a real source tree's normalized digest.

A snapshot stores one normalized inventory plus its content hash under the book's
temporary directory. Re-running after a change prints the hash comparison and the
field-level differences, so a parser change can be replayed against a real tree
without committing a large snapshot or an absolute path.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

VOLATILE_KEYS = frozenset({"root", "updated_at", "source_version"})
SHOW_LIMIT = 80


def _truncate(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= SHOW_LIMIT else text[: SHOW_LIMIT - 1] + "…"


def normalize(value: Any) -> Any:
    """Drop absolute roots and version/timestamp fields at every level."""
    if isinstance(value, dict):
        return {
            key: normalize(item)
            for key, item in value.items()
            if key not in VOLATILE_KEYS
        }
    if isinstance(value, list):
        return [normalize(item) for item in value]
    return value


def inventory_hash(normalized: Any) -> str:
    """Stable short hash of a normalized inventory."""
    text = json.dumps(normalized, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def field_diff(before: Any, after: Any, path: str = "") -> list[str]:
    """Readable leaf-level differences between two normalized inventories."""
    if type(before) is not type(after):
        return [f"{path or '.'}: {_truncate(before)} -> {_truncate(after)}"]
    if isinstance(before, dict):
        rows: list[str] = []
        for key in sorted(set(before) | set(after)):
            child = f"{path}.{key}" if path else key
            if key not in before:
                rows.append(f"{child}: (新增) {_truncate(after[key])}")
            elif key not in after:
                rows.append(f"{child}: (删除) {_truncate(before[key])}")
            else:
                rows.extend(field_diff(before[key], after[key], child))
        return rows
    if isinstance(before, list):
        rows = []
        if len(before) != len(after):
            rows.append(f"{path}[]: 长度 {len(before)} -> {len(after)}")
        for index, (left, right) in enumerate(zip(before, after, strict=False)):
            rows.extend(field_diff(left, right, f"{path}[{index}]"))
        return rows
    if before != after:
        return [f"{path}: {_truncate(before)} -> {_truncate(after)}"]
    return []


def read_snapshot(path: str) -> dict[str, Any]:
    try:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot read snapshot {path}: {exc}") from exc
    if not isinstance(payload, dict) or "digest" not in payload or "inventory" not in payload:
        raise ValueError("snapshot is missing digest or inventory")
    return payload


def write_snapshot(path: str, digest: str, inventory: Any) -> None:
    try:
        directory = os.path.dirname(os.path.abspath(path))
        os.makedirs(directory, exist_ok=True)
        payload = {"digest": digest, "inventory": inventory}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1, sort_keys=True)
            fh.write("\n")
    except OSError as exc:
        raise OSError(f"cannot write snapshot {path}: {exc}") from exc


def compare_or_save(
    inventory: Any, snapshot_path: str, update: bool = False, label: str = ""
) -> int:
    """Write the baseline or compare against it; returns the process exit code."""
    normalized = normalize(inventory)
    current = inventory_hash(normalized)
    existing: dict[str, Any] | None = None
    if os.path.isfile(snapshot_path) and not update:
        try:
            existing = read_snapshot(snapshot_path)
        except ValueError as exc:
            print(f"error: 无法读取快照 {snapshot_path}: {exc}", file=sys.stderr)
            return 2
    if existing is None:
        try:
            write_snapshot(snapshot_path, current, normalized)
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(f"snapshot -> {snapshot_path}")
        print(f"  digest {current}  (已记录{label}，改动后重跑比对)")
        return 0
    before = existing["inventory"]
    diffs = field_diff(before, normalized)
    if existing["digest"] == current and not diffs:
        print(f"digest {current} 一致")
        return 0
    print(f"digest {existing['digest']} -> {current}")
    for line in diffs[:40]:
        print(f"  - {line}")
    if len(diffs) > 40:
        print(f"  … 还有 {len(diffs) - 40} 处差异")
    return 1


def _bind_book(book: str | None):
    from lib import _config

    if book:
        root = _config.resolve_book_root(book)
        os.environ["BOOK_ROOT"] = root
        _config.reset(_config.Config(root, os.environ.get("BOOK_EDITION") or None))
    return _config


def _collect_inventory(config, args, selected: list[str] | None) -> dict:
    from ingest import digest as digest_module

    roots = config.current().source_roots()
    if args.root or len(roots) == 1:
        root = args.root or config.source_tree("src_main")
        return digest_module.digest(root, selected)
    per_root = [
        (
            entry["label"],
            digest_module.digest(config.source_tree(entry["label"]), selected),
        )
        for entry in roots
    ]
    return digest_module.merge_roots(per_root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--book", default=None, help="book directory or container name")
    parser.add_argument("--root", default=None, help="source root override")
    parser.add_argument(
        "--language",
        action="append",
        help="restrict to one language (repeatable)",
    )
    parser.add_argument("--snapshot", default=None, help="snapshot file path")
    parser.add_argument("--update", action="store_true", help="overwrite the snapshot")
    args = parser.parse_args(argv)

    config = _bind_book(args.book)
    from ingest import languages

    selected = args.language or None
    unknown = [name for name in selected or [] if name not in languages.ANALYZERS]
    if unknown:
        print(f"error: 未知语言 {'、'.join(unknown)}", file=sys.stderr)
        return 2
    try:
        inventory = _collect_inventory(config, args, selected)
    except (config.ConfigError, KeyError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    snapshot = args.snapshot or os.path.join(
        config.current().tmp_dir(),
        "realtree",
        f"{'-'.join(selected or config.source_languages())}-digest.json",
    )
    label = f"（{'-'.join(selected or config.source_languages())}）"
    return compare_or_save(inventory, snapshot, args.update, label)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
