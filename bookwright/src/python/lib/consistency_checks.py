#!/usr/bin/env python3
"""Structural consistency checks split out of audit/book_consistency.py."""

from __future__ import annotations

import re

from lib import _mdutil


def template_field_slot_violations(chapter: str, text: str) -> list[dict]:
    """Template sentences must name fields whose semantics match the slot."""
    out: list[dict] = []
    for match in re.finditer(r"受管标记：字段 `([^`]+)`", text):
        field = match.group(1)
        if not re.search(r"managed|guard|flag|writable|readonly|closed", field, re.I):
            out.append(
                {
                    "code": "template-slot-mismatch",
                    "file": chapter,
                    "message": f"managed-marker slot attached to field {field}",
                }
            )
    for match in re.finditer(r"脏页缓存：字段 `([^`]+)`", text):
        field = match.group(1)
        if not re.search(r"dirty|page", field, re.I):
            out.append(
                {
                    "code": "template-slot-mismatch",
                    "file": chapter,
                    "message": f"dirty-page-cache slot attached to field {field}",
                }
            )
    return out


def ragged_table_violations(chapter: str, text: str) -> list[dict]:
    """Markdown table header and body rows must agree on the column count."""
    blocks: list[list[str]] = []
    current: list[str] = []
    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            current.append(stripped)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    for block in blocks:
        body = [row for row in block if not _mdutil.TABLE_SEP_RE.match(row)]
        if len(body) < 2:
            continue
        width = len(_mdutil.table_cells(body[0]))
        if any(len(_mdutil.table_cells(row)) != width for row in body[1:]):
            return [
                {
                    "code": "ragged-table",
                    "file": chapter,
                    "message": "table rows disagree with header columns",
                }
            ]
    return []
