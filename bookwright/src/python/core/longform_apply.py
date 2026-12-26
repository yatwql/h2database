#!/usr/bin/env python3
"""Apply accepted longform drafts/repairs to the manuscript only behind `--apply`.

The orchestrator calls `apply_report` after drafting, review and bounded repair. Only
accepted drafts or repairs are eligible; their contract and citations are re-validated,
the target section is located by its generated marker (or heading as a fallback), and
the candidate text is written only after a deterministic backup. Post-edit citation
gates run on the candidate; any failure restores every original file. The returned
report records what was applied, skipped, backed up, or rolled back.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import (
    _config,
    _fsutil,
    _llm_contract,
    _mdutil,
    _prereq,
    _prose_dedupe,
    _prose_format,
    reader,
)

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKUP_SUBDIR = "longform-backup"
CITATION_RE = _mdutil.SOURCE_CITATION_RE
CITATION_GATES = (
    ("source_refs", "audit/source_refs.py", ("--json",)),
    ("crossrefs", "audit/crossrefs.py", ()),
)
HEADING_RE = re.compile(r"^(#{2,4})\s+(?:\d+(?:\.\d+)*\s+)?(.*?)\s*$")
BOUNDARY_BOLD_RE = re.compile(r"^\*\*[^*]+\*\*$")


def _check_facts(task: dict) -> dict:
    facts = dict(task.get("facts") or {})
    facts["symbols"] = list(task.get("symbols") or [])
    facts["anchors"] = list(task.get("anchors") or [])
    return facts


def _task_citations(task: dict) -> set[str]:
    """Coordinates supplied in a task's facts/anchors are valid evidence."""
    allowed = {str(anchor) for anchor in task.get("anchors") or [] if anchor}
    for value in (task.get("facts") or {}).values():
        if isinstance(value, (list, tuple)):
            text = "\n".join(str(item) for item in value)
        else:
            text = str(value)
        allowed.update(CITATION_RE.findall(text))
    return allowed


def _citation_problems(text: str, task: dict) -> list[str]:
    allowed = _task_citations(task)
    unknown = sorted(set(CITATION_RE.findall(text or "")) - allowed)
    return ["citations absent from the evidence: " + ", ".join(unknown)] if unknown else []


def _marker_kind(task: dict) -> str:
    kind = str(task.get("prompt_kind") or task.get("kind") or "")
    if kind == "section":
        name = str(task.get("section") or "").split("·", 1)[-1].strip()
        return f"section:{name}" if name else "section"
    return kind


def _replace_marked(text: str, marker_kind: str, draft_lines: list[str]) -> tuple[str, str] | None:
    lines = text.split("\n")
    start_mark = f"<!-- longform:{marker_kind} -->"
    end_mark = f"<!-- /longform:{marker_kind} -->"
    starts = [i for i, line in enumerate(lines) if line.strip() == start_mark]
    ends = [i for i, line in enumerate(lines) if line.strip() == end_mark]
    if len(starts) != 1 or len(ends) != 1 or ends[0] <= starts[0]:
        return None
    new_lines = lines[: starts[0] + 1] + ["", *draft_lines, ""] + lines[ends[0] :]
    return "\n".join(new_lines), "marker"


def _heading_region(lines: list[str], title: str) -> tuple[int, int] | None:
    heading_index = None
    for index, line in enumerate(lines):
        match = HEADING_RE.match(line.strip())
        if match and match.group(2).strip() == title.strip():
            heading_index = index
            break
    if heading_index is None:
        return None
    end = len(lines)
    for index in range(heading_index + 1, len(lines)):
        stripped = lines[index].strip()
        if re.match(r"^#{1,4}\s", stripped):
            end = index
            break
        if stripped.startswith("<!-- generated:") or BOUNDARY_BOLD_RE.match(stripped):
            end = index
            break
    return heading_index, end


def _replace_heading_section(
    text: str, task: dict, draft_lines: list[str]
) -> tuple[str, str] | None:
    title = str(task.get("section") or "")
    if not title:
        return None
    lines = text.split("\n")
    region = _heading_region(lines, title)
    if region is None:
        return None
    heading_index, end = region
    groups: list[tuple[int, int]] = []
    cursor = heading_index + 1
    while cursor < end:
        while cursor < end and not lines[cursor].strip():
            cursor += 1
        if cursor >= end:
            break
        start = cursor
        while cursor < end and lines[cursor].strip():
            cursor += 1
        groups.append((start, cursor))
    kind = str(task.get("prompt_kind") or task.get("kind") or "")
    if kind in ("flows", "tradeoffs") and len(groups) > 1:
        groups = groups[1:]
    if not groups:
        insert_at = heading_index + 1
        new_lines = lines[:insert_at] + ["", *draft_lines] + lines[insert_at:]
        return "\n".join(new_lines), "heading"
    start, stop = groups[0][0], groups[-1][1]
    new_lines = lines[:start] + draft_lines + lines[stop:]
    return "\n".join(new_lines), "heading"


def _replace_section(text: str, task: dict, draft: str) -> tuple[str, str] | None:
    rules = _config.current().style_policy.get("style_rules") or {}
    paragraph_limit = int(rules.get("max_paragraph_chars") or 0)
    draft_lines = _prose_format.normalize_markdown(
        draft, paragraph_limit=paragraph_limit
    ).split("\n")
    replaced = _replace_marked(text, _marker_kind(task), draft_lines)
    if replaced is not None:
        return replaced
    return _replace_heading_section(text, task, draft_lines)


def _post_edit_gates(files: list[str]) -> list[str]:
    """Run the citation/crossref gates on the temporarily written manuscript."""
    env = dict(os.environ)
    try:
        env["BOOK_ROOT"] = _config.current().root
    except Exception:  # a fixture without config surfaces through the child gate
        pass
    problems: list[str] = []
    for name, script, extra in CITATION_GATES:
        proc = subprocess.run(
            [sys.executable, os.path.join(PY_ROOT, script), *extra],
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )
        if proc.returncode != 0:
            detail = [
                line.strip() for line in (proc.stderr or proc.stdout).splitlines() if line.strip()
            ]
            problems.append(f"{name}: {detail[-1][:200] if detail else f'exit {proc.returncode}'}")
    return problems


def _eligible(row: dict) -> bool:
    return (
        bool(row.get("accepted"))
        and row.get("source") in ("llm", "repair")
        and row.get("status") in ("accepted", "repaired")
    )


def _validate_draft(row: dict, task: dict) -> list[str]:
    draft = str(row.get("draft") or "")
    kind = str(task.get("prompt_kind") or task.get("kind") or "")
    problems = _llm_contract.check(kind, draft, _check_facts(task))
    problems += _citation_problems(draft, task)
    if any(line.lstrip().startswith(("#", "```")) for line in draft.splitlines()):
        problems.append("draft carries a heading or fence")
    return problems


def _error_row(row: dict, reason: str) -> dict:
    return {
        "stage": "apply",
        "task": row.get("kind"),
        "file": row.get("file"),
        "chapter": row.get("chapter"),
        "section": row.get("section"),
        "reason": reason,
    }


def _collect_candidates(
    report: dict, tasks: list[dict], info: dict
) -> tuple[dict[str, str], dict[str, str], list[dict]]:
    by_key = {
        (str(task.get("file")), str(task.get("section")), str(task.get("kind"))): task
        for task in tasks
    }
    candidates: dict[str, str] = {}
    originals: dict[str, str] = {}
    applied_rows: list[dict] = []
    for row in report.get("tasks") or []:
        if not _eligible(row):
            continue
        draft = str(row.get("draft") or "")
        task = by_key.get((str(row.get("file")), str(row.get("section")), str(row.get("kind"))))
        if task is None or not draft.strip():
            continue
        problems = _validate_draft(row, task)
        if problems:
            report["errors"].append(_error_row(row, "; ".join(problems)))
            info["reasons"].append(f"{row.get('file')} · {row.get('section')}: 校验失败")
            continue
        path = reader.manuscript_path(str(row.get("file")))
        if not os.path.isfile(path):
            info["skipped"].append(
                {"file": row.get("file"), "section": row.get("section"), "reason": "file missing"}
            )
            continue
        current = candidates.get(path, _fsutil.read_text(path))
        originals.setdefault(path, current)
        replaced = _replace_section(current, task, draft)
        if replaced is None:
            info["skipped"].append(
                {
                    "file": row.get("file"),
                    "section": row.get("section"),
                    "reason": "section not found",
                }
            )
            continue
        new_text, method = replaced
        allowed = set(CITATION_RE.findall(current)) | _task_citations(task)
        unknown = sorted(set(CITATION_RE.findall(new_text)) - allowed)
        if unknown:
            report["errors"].append(
                _error_row(row, "citations absent from the evidence: " + ", ".join(unknown))
            )
            continue
        candidates[path] = new_text
        applied_rows.append(
            {
                "file": str(row.get("file")),
                "section": str(row.get("section")),
                "kind": str(row.get("kind")),
                "method": method,
            }
        )
    owners = _prereq.owner_map()
    numbering = _config.chapter_numbering()
    for path, text in list(candidates.items()):
        numbers = numbering.get(os.path.basename(path)) or [0]
        signed = _prereq.signpost_text(text, int(numbers[0]), owners)
        # A longform draft replaces one section of an already assembled chapter: run the
        # same cross-section clause dedupe the first render uses, so a walkthrough that
        # earlier sections already tell is not told again by the replacement text.
        lines = _prose_dedupe.dedupe_step_chains(signed.splitlines())
        lines = _prose_dedupe.dedupe_cross_section_clauses(lines)
        candidates[path] = "\n".join(lines)
    return candidates, originals, applied_rows


def _backup_and_write(
    candidates: dict[str, str],
    originals: dict[str, str],
    applied_rows: list[dict],
    info: dict,
    report: dict,
    gate_runner,
) -> None:
    backup_root = os.path.join(_config.tmp_dir(), BACKUP_SUBDIR)
    backups: list[str] = []
    for path, original in originals.items():
        folder = os.path.join(backup_root, _llm_contract.digest(original)[:12])
        target = os.path.join(folder, os.path.basename(path))
        _fsutil.ensure_dir(target)
        _fsutil.write_text(target, original)
        backups.append(os.path.relpath(target, _config.current().root).replace(os.sep, "/"))
    for path, text in candidates.items():
        _fsutil.write_text(path, text)
    problems = gate_runner(list(candidates))
    if problems:
        for path, original in originals.items():
            _fsutil.write_text(path, original)
        report["errors"].append(
            {
                "stage": "apply",
                "file": ", ".join(sorted(os.path.basename(p) for p in candidates)),
                "reason": "post-edit gates failed: " + "; ".join(problems),
            }
        )
        info.update(
            {
                "status": "rolled_back",
                "applied": [],
                "backups": sorted(backups),
                "reasons": problems,
            }
        )
    else:
        applied_rows.sort(key=lambda row: (row["file"], row["section"], row["kind"]))
        info.update({"status": "applied", "applied": applied_rows, "backups": sorted(backups)})


def apply_report(report: dict, tasks: list[dict], *, gate_runner=None) -> None:
    """Write accepted, re-validated drafts into sections after backup and gates."""
    info: dict = {
        "requested": True,
        "status": "no_changes",
        "applied": [],
        "skipped": [],
        "backups": [],
        "reasons": [],
    }
    candidates, originals, applied_rows = _collect_candidates(report, tasks, info)
    if candidates:
        _backup_and_write(
            candidates,
            originals,
            applied_rows,
            info,
            report,
            gate_runner or _post_edit_gates,
        )
    report["apply"] = info
    report["counts"]["errors"] = len(report.get("errors") or [])
