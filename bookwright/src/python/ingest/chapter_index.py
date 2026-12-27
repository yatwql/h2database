#!/usr/bin/env python3
"""Cross-chapter index table split out of `ingest.chapter_sections`."""

from __future__ import annotations

from factblocks import mark_block as _gen
from ingest import lead_sections
from lib import _mdutil
from lib._lazy import config as _config


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    try:
        cap = int((_config.POLICY.get("generation") or {}).get("max_api_rows", 20))
    except (TypeError, ValueError):
        cap = 20
    return _mdutil.table(headers, rows, cap)


def cross_index_block(cn: int, packages: list[str], nxt: int) -> list[str]:
    """Navigation table: each referenced package -> every chapter that owns a unit of it."""
    owners = _config.chapter_packages()
    chapter_titles = _config.chapter_titles()
    numbering = _config.chapter_numbering()
    owner_of: dict[str, list[tuple[int, str]]] = {}
    for chapter, pkgs in owners.items():
        nums = numbering.get(chapter) or [0]
        names = chapter_titles.get(chapter) or [chapter]
        for package in pkgs:
            base = package.split("@", 1)[0]
            entry = (int(nums[0]), lead_sections.space_text(str(names[0])))
            bucket = owner_of.setdefault(base, [])
            if entry not in bucket:
                bucket.append(entry)
    rows = []
    for package in packages:
        candidates = owner_of.get(package.split("@", 1)[0]) or []
        if not candidates:
            continue
        refs = "、".join(f"第{number}章《{title}》" for number, title in candidates)
        rows.append([f"`{package}`", refs])
    if not rows:
        return []
    out = [f"## {cn}.{nxt} 跨章索引", ""]
    out += _gen(
        "cross-index",
        [
            (
                f"第{cn}章引用或共享的包如下；同一包拆成多章时列出全部主责章节（含本章），"
                "按章号顺序阅读。"
            ),
            "",
            *_table(["包", "主责章节"], rows),
        ],
    )
    return out
