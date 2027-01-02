#!/usr/bin/env python3
"""Prose shape, repetition and coordinate-dedup checks for chapter drafts."""

from __future__ import annotations

import json
import os
import re

from ingest.chapter_author_context import _int, _normalise_path
from lib import _mdutil


def _coordinate_set(text: str, state: dict) -> set[str]:
    if not state.get("suffixes"):
        return set()
    regex = _mdutil.source_span_re(state["suffixes"])
    keys: set[str] = set()
    for match in regex.finditer(text):
        path = _normalise_path(match.group("path"))
        start = _int(match.group("start"))
        if path and start > 0:
            keys.add(f"{os.path.basename(path)}:{start}")
    return keys


def _tradeoff_shape_problems(draft: dict, state: dict) -> list[str]:
    """Reject a shelf of tradeoffs that all close with the same template tail."""
    if draft.get("deterministic"):
        return []
    rows = [row for row in draft.get("tradeoffs") or [] if isinstance(row, dict)]
    if len(rows) < 3:
        return []
    texts = [
        " ".join(
            str(row.get(key) or "").strip()
            for key in ("constraint", "choice", "cost")
            if str(row.get(key) or "").strip()
        )
        for row in rows
    ]
    if all(re.search(r"[；;，,。]\s*若", text) for text in texts if text):
        return [
            "tradeoffs share the same fixed counterfactual tail (若…); vary the wording "
            "and keep one concrete source-level consequence"
        ]
    return []


def _repeated_coordinate_problems(draft: dict, state: dict) -> list[str]:
    """Keep exercises/延伸思考 from re-listing the same coordinate set already in body prose."""
    if draft.get("deterministic") or not state.get("suffixes"):
        return []
    body = "\n".join(
        str(row.get("text") or "") for row in draft.get("paragraphs") or [] if isinstance(row, dict)
    )
    body_coords = _coordinate_set(body, state)
    sections = (
        ("exercises", "exercise", ("prompt", "hint", "review")),
        ("questions", "question", ("question", "answer")),
        ("tradeoffs", "tradeoff", ("constraint", "choice", "cost")),
    )
    problems: list[str] = []
    collected: list[tuple[str, int, set[str]]] = []
    for field, label, keys in sections:
        for index, row in enumerate(draft.get(field) or [], start=1):
            if not isinstance(row, dict):
                continue
            text = "；".join(str(row.get(key) or "") for key in keys)
            coords = _coordinate_set(text, state)
            if len(coords) < 3:
                continue
            collected.append((label, index, coords))
            overlap = coords & body_coords
            if len(overlap) / len(coords) >= 0.75:
                problems.append(
                    f"{label} {index} repeats coordinates already listed in body: "
                    + ", ".join(sorted(overlap)[:4])
                    + "; cross-reference the section instead"
                )
    for position, (label, index, coords) in enumerate(collected):
        for other_label, other_index, other_coords in collected[:position]:
            overlap = coords & other_coords
            if len(overlap) / min(len(coords), len(other_coords)) >= 0.75:
                problems.append(
                    f"{label} {index} repeats coordinates listed in "
                    f"{other_label} {other_index}: "
                    + ", ".join(sorted(overlap)[:4])
                    + "; cross-reference the section instead"
                )
                break
    return problems


def _draft_prose(draft: dict) -> str:
    parts: list[str] = []
    guide = draft.get("guide")
    if isinstance(guide, str) and guide.strip():
        parts.append(guide.strip())
    for row in draft.get("paragraphs") or []:
        if isinstance(row, dict) and str(row.get("text") or "").strip():
            parts.append(str(row["text"]).strip())
    for row in draft.get("tradeoffs") or []:
        if not isinstance(row, dict):
            continue
        text = " ".join(
            str(row.get(key) or "").strip() for key in ("constraint", "choice", "cost")
        ).strip()
        if text:
            parts.append(text)
    for row in draft.get("questions") or []:
        if not isinstance(row, dict):
            continue
        text = " ".join(str(row.get(key) or "").strip() for key in ("question", "answer")).strip()
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def _prompt_helper_methods(context: dict) -> list[str]:
    """Same-file helper excerpts supplied to the author must be explained, not just called."""
    prompt_facts = context.get("prompt_facts")
    if not isinstance(prompt_facts, dict):
        return []
    try:
        rows = json.loads(str(prompt_facts.get("source_excerpts") or "[]"))
    except (ValueError, TypeError):
        return []
    if not isinstance(rows, list):
        return []
    names: list[str] = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("helper"):
            continue
        name = str(row.get("method") or "").strip()
        if name and name not in names:
            names.append(name)
    return names


def _prose_pieces(draft: dict) -> list[str]:
    pieces: list[str] = []
    guide = draft.get("guide")
    if isinstance(guide, str) and guide.strip():
        pieces.append(guide.strip())
    summary = draft.get("summary")
    if isinstance(summary, str) and summary.strip():
        pieces.append(summary.strip())
    for row in draft.get("paragraphs") or []:
        if isinstance(row, dict) and str(row.get("text") or "").strip():
            pieces.append(str(row["text"]).strip())
    for row in draft.get("tradeoffs") or []:
        if not isinstance(row, dict):
            continue
        pieces.append(
            " ".join(
                str(row.get(key) or "").strip()
                for key in ("constraint", "choice", "cost")
                if str(row.get(key) or "").strip()
            )
        )
    for row in draft.get("questions") or []:
        if not isinstance(row, dict):
            continue
        pieces.append(
            " ".join(
                str(row.get(key) or "").strip()
                for key in ("question", "answer")
                if str(row.get(key) or "").strip()
            )
        )
    for row in draft.get("exercises") or []:
        if not isinstance(row, dict):
            continue
        pieces.append(
            " ".join(
                str(row.get(key) or "").strip()
                for key in ("prompt", "hint", "review")
                if str(row.get(key) or "").strip()
            )
        )
    return pieces


def _prose_shape_problems(draft: dict) -> list[str]:
    pieces = _prose_pieces(draft)
    problems: list[str] = []
    sentences: list[str] = []
    owners: dict[str, set[int]] = {}
    for index, piece in enumerate(pieces):
        for raw in re.split(r"[。！？!?]+", piece):
            sentence = raw.strip()
            if len(sentence) < 2:
                continue
            sentences.append(sentence)
            key = re.sub(r"\s+", "", sentence)
            if len(key) >= 16:
                owners.setdefault(key, set()).add(index)
    if sentences and not draft.get("deterministic"):
        avg = sum(len(item) for item in sentences) / len(sentences)
        if avg > 80:
            problems.append(
                f"sentences are too long on average ({avg:.1f} > 80); split long clauses"
            )
    duplicated = [key for key, seen in owners.items() if len(seen) >= 2]
    if duplicated:
        problems.append("repeated sentence across sections: " + duplicated[0][:60])
    paragraph_owners: dict[str, set[int]] = {}
    for index, row in enumerate(draft.get("paragraphs") or []):
        if not isinstance(row, dict):
            continue
        text = str(row.get("text") or "")
        for raw in re.split(r"[。！？!?]+", text):
            key = re.sub(r"\s+", "", raw.strip())
            if len(key) >= 24:
                paragraph_owners.setdefault(key, set()).add(index)
    repeated_paragraphs = [key for key, seen in paragraph_owners.items() if len(seen) >= 2]
    if repeated_paragraphs:
        problems.append("repeated sentence across paragraphs: " + repeated_paragraphs[0][:60])
    return problems
