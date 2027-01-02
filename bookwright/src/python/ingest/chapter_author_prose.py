#!/usr/bin/env python3
"""Prose shape, repetition and coordinate-dedup checks for chapter drafts."""

from __future__ import annotations

import json
import os
import re

from ingest.chapter_author_context import _int, _normalise_path, _unique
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


_SYNC_CONDITION_RE = re.compile(r"fdatasync")
_SYNC_IMPLICIT_RE = re.compile(r"按条件|条件(?:决定)?是否|同样按条件")


def _flow_step_order(context: dict) -> tuple[dict[int, str], list[tuple[str, int, str]]]:
    """Main-step labels and branch positions from the chapter's planned flow diagram."""
    from ingest import narrative_plan  # noqa: PLC0415

    packages = context.get("packages") or {}
    if not isinstance(packages, dict) or not packages:
        return {}, []
    facts = context.get("facts") or {}
    try:
        plan = narrative_plan.build_narrative_plan(
            packages,
            paths=facts.get("paths") or None,
            invariants=facts.get("invariants") or None,
            failures=facts.get("failures") or None,
            max_mechanisms=1,
        )
    except Exception:
        return {}, []
    diagram = next((row for row in plan.get("diagrams") or [] if row.get("kind") == "flow"), None)
    if not isinstance(diagram, dict):
        return {}, []
    steps: dict[int, str] = {}
    for node in diagram.get("nodes") or []:
        if not isinstance(node, dict) or node.get("kind") != "main":
            continue
        match = re.search(r"第\s*(\d+)\s*步", str(node.get("detail") or ""))
        if match and node.get("label"):
            steps[int(match.group(1))] = str(node["label"])
    branches: list[tuple[str, int, str]] = []
    for node in diagram.get("nodes") or []:
        if not isinstance(node, dict) or node.get("kind") != "conditional":
            continue
        detail = str(node.get("detail") or "")
        match = re.search(r"位于主干第\s*(\d+)\s*步与第\s*(\d+)\s*步之间", detail)
        if match and node.get("label"):
            branches.append((str(node["label"]), int(match.group(2)), detail))
    return steps, branches


def _branch_order_problems(draft: dict, context: dict, state: dict) -> list[str]:
    """Reject prose placing a positioned branch after a main step it precedes."""
    if state.get("deterministic"):
        return []
    steps, branches = _flow_step_order(context)
    if not steps or not branches:
        return []
    last_step = max(steps)
    pieces = _prose_pieces(draft)
    problems: list[str] = []
    for label, before_step, detail in branches:
        short = label.rsplit(".", 1)[-1]
        names = {label, short} - {""}
        later_steps = [
            steps[number].rsplit(".", 1)[-1]
            for number in range(before_step, last_step + 1)
            if number in steps and steps[number].rsplit(".", 1)[-1]
        ]
        if not names or not later_steps:
            continue
        branch_alt = "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
        for text in pieces:
            for sentence in re.split(r"[。！？!?；;]+", text):
                if not any(name in sentence for name in names):
                    continue
                wrong = False
                for step_short in later_steps:
                    step = re.escape(step_short)
                    if re.search(
                        rf"{step}[^。；]{{0,24}}?(?:之后|以后|写完|完成后|已(?:经)?执行)",
                        sentence,
                    ) or re.search(
                        rf"(?:{branch_alt})[^。；]{{0,30}}?{step}[^。；]{{0,6}}?"
                        r"(?:之后|以后)",
                        sentence,
                    ):
                        wrong = True
                        break
                if wrong:
                    problems.append(
                        "branch order contradicts source order: "
                        f"{short} precedes step {before_step} ({detail}); "
                        "do not place it after a later main step"
                    )
                    break
    return _unique(problems)


def _architecture_unit_names(context: dict) -> list[str]:
    names: list[str] = []
    packages = context.get("packages") or {}
    if isinstance(packages, dict):
        for info in packages.values():
            if not isinstance(info, dict):
                continue
            for unit in info.get("key_classes") or info.get("classes") or []:
                if not isinstance(unit, dict):
                    continue
                name = str(unit.get("name") or "").strip()
                if name and name not in names:
                    names.append(name)
    demand = (context.get("constraints") or {}).get("mechanism_demand") or {}
    for key in ("entries", "core_methods", "helpers"):
        for item in demand.get(key) or []:
            name = str(item or "").strip().rsplit(".", 1)[-1]
            if name and name not in names:
                names.append(name)
    return names


def _sync_condition_problems(draft: dict, state: dict) -> list[str]:
    """Require the concrete NoSync/IgnoreNoSync condition whenever fdatasync is mentioned."""
    if state.get("deterministic"):
        return []
    problems: list[str] = []
    for text in _prose_pieces(draft):
        for sentence in re.split(r"[。！？!?；;]+", text):
            if not _SYNC_CONDITION_RE.search(sentence):
                continue
            if not _SYNC_IMPLICIT_RE.search(sentence):
                continue
            if "NoSync" in sentence and "IgnoreNoSync" in sentence:
                continue
            problems.append(
                "fdatasync condition must name both NoSync and IgnoreNoSync "
                "(the source checks !NoSync || IgnoreNoSync)"
            )
    return _unique(problems)


def _same_source_file(left: str, right: str) -> bool:
    left, right = _normalise_path(left), _normalise_path(right)
    if not left or not right:
        return False
    if left == right:
        return True
    if "/" in left and "/" in right:
        return False
    return os.path.basename(left) == os.path.basename(right)


def _excerpt_contains(entry: dict, line: int) -> bool:
    return entry["start"] <= line <= entry["end"] or entry["declaration"] == line


_CALL_VERBS = ("调用", "转调", "委托", "启动", "执行", "call ", "Call ")


def _method_mentions(sentence: str, names: list[str]) -> list[tuple[int, int, str]]:
    scan = re.sub(r'"[^"]*"|\'[^\']*\'', lambda match: " " * len(match.group(0)), sentence)
    mentions: list[tuple[int, int, str]] = []
    for name in names:
        pattern = rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])"
        for match in re.finditer(pattern, scan):
            mentions.append((match.start(), match.end(), name))
    return mentions


def _mention_subjects(
    sentence: str, mentions: list[tuple[int, int, str]]
) -> list[tuple[int, int, str]]:
    # A name introduced as the object of a call verb ("调用 checkBucket") or used
    # as a call expression (`tx.page(...)`) is a callee reference; the coordinate
    # belongs to the caller, not to that method.
    return [
        item
        for item in mentions
        if not any(verb in sentence[max(0, item[0] - 16) : item[0]] for verb in _CALL_VERBS)
        and not sentence[item[1] :].lstrip().startswith("(")
    ]


def _sentence_subject(
    sentence: str,
    mentions: list[tuple[int, int, str]],
    subjects: list[tuple[int, int, str]],
    active_subject: str | None,
) -> str:
    subject_names = {item[2] for item in subjects}
    all_names = {item[2] for item in mentions}
    if len(all_names) > 1:
        return ""
    if not all_names:
        return active_subject or ""
    only = next(iter(all_names))
    first = next(item for item in mentions if item[2] == only)
    if only not in subject_names:
        return active_subject or ""
    if re.fullmatch(r"[A-Za-z0-9_.]*", sentence[: first[0]]):
        return only
    return ""


def _ownership_hits(
    sentence: str,
    name: str,
    subjects: list[tuple[int, int, str]],
    entries: list[dict],
    regex: re.Pattern,
) -> list[str]:
    subject_names = {item[2] for item in subjects}
    problems: list[str] = []
    for match in regex.finditer(sentence):
        start = _int(match.group("start"))
        path = match.group("path")
        if not path or start <= 0:
            continue
        if name in subject_names:
            near = any(
                (end <= match.start() and match.start() - end <= 80)
                or (match.end() <= begin and begin - match.end() <= 80)
                for begin, end, mention_name in subjects
                if mention_name == name
            )
            if not near:
                continue
        same_file = [entry for entry in entries if _same_source_file(entry["rel"], path)]
        named = [entry for entry in same_file if entry["name"] == name]
        if not named or any(_excerpt_contains(entry, start) for entry in named):
            continue
        others = [
            entry
            for entry in same_file
            if entry["name"] != name and _excerpt_contains(entry, start)
        ]
        if others:
            problems.append(
                f"source coordinate {match.group(0)} belongs to {others[0]['name']}, not {name}"
            )
    return problems


def _coordinate_ownership_problems(text: str, state: dict) -> list[str]:
    """Reject a coordinate attributed to a method when it lies in another method's excerpt."""
    if state.get("deterministic") or not state["suffixes"]:
        return []
    entries = state.get("excerpt_methods") or []
    if not entries:
        return []
    names = sorted({str(entry["name"]) for entry in entries})
    regex = _mdutil.source_span_re(state["suffixes"])
    problems: list[str] = []
    active_subject: str | None = None
    for sentence in re.split(r"[。！？!?；;\n]+", text):
        if not sentence.strip():
            continue
        mentions = _method_mentions(sentence, names)
        subjects = _mention_subjects(sentence, mentions)
        leading = [
            item for item in subjects if re.fullmatch(r"[A-Za-z0-9_.]*", sentence[: item[0]])
        ]
        if leading:
            # Only a sentence led by its method name changes the active subject; a
            # trailing mention ("……最后 writeMeta 写元数据页") does not.
            active_subject = min(leading, key=lambda item: item[0])[2]
        name = _sentence_subject(sentence, mentions, subjects, active_subject)
        if not name:
            continue
        problems += _ownership_hits(sentence, name, subjects, entries, regex)
    return _unique(problems)
