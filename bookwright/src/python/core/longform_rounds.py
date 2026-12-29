#!/usr/bin/env python3
"""Draft, review and repair longform sections from evidence, without touching the manuscript.

One chapter's evidence context (`ingest/longform_evidence.py` over the outline and
`ingest/design_sections.py`) supplies the same prompt facts and deterministic fallbacks
the chapter generator uses. For every longform task (`architecture`, `flows`,
`tradeoffs`, and the top `section` walkthroughs) the orchestrator:

  1. drafts with the configured language-pack prompt through `_llm_contract`, rejecting
     drafts that break the length/paragraph budget, cite nothing from the evidence, or
     invent a source coordinate; rejected drafts fall back to the deterministic text;
  2. runs the technical, structure and reader review lenses (the same prompts and
     verbatim-quote check as `core/review_rounds.py`) on each accepted draft;
  3. retries a bounded repair pass with the collected findings (at most `--rounds - 1`
     repairs), re-validating the repaired draft under the same contract and reviewing
     it again;
  4. folds duplicate findings across lenses and rounds by
     `(file, chapter, section, quote, reason)` and writes a deterministic report at
     `state/longform-report.json` (or the edition's state directory).

The manuscript, baselines and gate verdicts are never written unless `--apply` is
given: the report stays read-only by default. With `--apply`, accepted drafts or repairs
whose citations and contracts re-validate are written into their section after a
backup; post-edit citation gates run on the candidate and a failing edit is rolled back.
Every model call is recorded in the book's LLM ledger; findings are kept only when their
quote appears verbatim in the reviewed draft.

Usage:
  python core/longform_rounds.py
  python core/longform_rounds.py --chapter ch1-topic.md
  python core/longform_rounds.py --chapter ch1-topic.md --section flows --rounds 2
  python core/longform_rounds.py --chapter ch1-topic.md --apply --rounds 1
  python core/longform_rounds.py --chapter ch1-topic.md --dry-run --json

With `--apply` (off by default) accepted, citation-validated draft/repair text is written
into its section after a backup; if the post-edit citation gates fail the originals are
restored and the report records the rejection. Without `--apply` the report stays
read-only and the manuscript is never written.

Exit codes: 0 every target produced usable drafts and the report was written,
1 a model call failed or a draft/reply was rejected (or an apply was rejected/rolled
back), 2 usage error (bad rounds/section, missing manuscript file or no
chapter/evidence to work on).
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import (
    _config,
    _errors,
    _fsutil,
    _llm,
    _llm_contract,
    _llm_prompts,
    _mdutil,
    _runscope,
    reader,
)

from core import longform_apply, review_paragraph, review_rounds

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_NAME = "longform-report.json"
EVIDENCE_SCRIPT = os.path.join(PY_ROOT, "ingest", "longform_evidence.py")
SCENARIO = "chapter-draft"
REVIEW_SCENARIO = review_rounds.SCENARIO
LENS_PROMPTS = review_rounds.LENS_PROMPTS
LENS_ORDER = review_rounds.LENS_ORDER
DEFAULT_ROUNDS = 2
MAX_ROUNDS = 3
# Bounds for the automatic post-generation pass: first chapters, longform tasks per
# chapter, and total tasks. With rounds=1 that is at most 6 * 4 = 24 model calls.
POST_CHAPTER_LIMIT = 3
POST_TASK_LIMIT = 6
POST_TASKS_PER_CHAPTER = 3
TEXT_LIMIT = review_paragraph.TEXT_LIMIT
CITATION_RE = _mdutil.SOURCE_CITATION_RE


def report_path() -> str:
    """Where the deterministic report lands: the book's derived state directory."""
    return _config.state_path(REPORT_NAME)


def _rounds(value: int) -> int:
    if value < 1 or value > MAX_ROUNDS:
        raise _errors.ToolError(
            f"error: --rounds must be between 1 and {MAX_ROUNDS}, got {value}", 2
        )
    return value


def chapter_files(name: str | None) -> list[str]:
    """The single named chapter file, else every configured chapter present on disk."""
    if name:
        return [reader.manuscript_path(name)]
    paths = [path for path in _config.chapter_files(include_cover=False) if os.path.isfile(path)]
    if not paths:
        raise _errors.ToolError("error: no chapter files to work on", 2)
    return paths


def post_generation_files() -> list[str]:
    """Existing chapter files for a bounded post-generation pass (first N chapters)."""
    paths = [path for path in _config.chapter_files(include_cover=False) if os.path.isfile(path)]
    return paths[:POST_CHAPTER_LIMIT] if POST_CHAPTER_LIMIT > 0 else paths


def _bounded_tasks(
    tasks: list[dict], max_tasks: int | None, max_per_chapter: int | None
) -> list[dict]:
    """Cap tasks per chapter and overall, spreading the overall cap across chapters."""
    if max_per_chapter is not None and max_per_chapter > 0:
        kept: list[dict] = []
        counts: dict[str, int] = {}
        for task in tasks:
            name = task["file"]
            if counts.get(name, 0) >= max_per_chapter:
                continue
            counts[name] = counts.get(name, 0) + 1
            kept.append(task)
        tasks = kept
    if max_tasks is None:
        return tasks
    if max_tasks <= 0:
        return []
    groups: dict[str, list[dict]] = {}
    for task in tasks:
        groups.setdefault(task["file"], []).append(task)
    order = list(groups)
    selected: list[dict] = []
    index = 0
    while len(selected) < max_tasks:
        added = False
        for name in order:
            if index < len(groups[name]):
                selected.append(groups[name][index])
                added = True
                if len(selected) >= max_tasks:
                    break
        if not added:
            break
        index += 1
    return selected


def _evidence_context(chapter_file: str) -> dict:
    """Ask the ingest seam for one chapter's evidence context (no LLM involved)."""
    env = dict(os.environ)
    try:
        env["BOOK_ROOT"] = _config.current().root
    except Exception:  # a config-less environment surfaces through the child's error
        pass
    proc = subprocess.run(
        [sys.executable, EVIDENCE_SCRIPT, "--chapter", chapter_file, "--json"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    try:
        payload = json.loads(proc.stdout)
    except ValueError:
        payload = None
    if (
        proc.returncode != 0
        or not isinstance(payload, dict)
        or not isinstance(payload.get("tasks"), list)
    ):
        detail = (proc.stderr or proc.stdout or "empty answer").strip().splitlines()
        message = detail[-1] if detail else "empty answer"
        raise _errors.ToolError(
            f"error: longform evidence unavailable for {chapter_file}: {message}", 2
        )
    return payload


def _select_section(tasks: list[dict], value: str | None) -> list[dict]:
    """Filter tasks by kind or section title; an unmatched value is a usage error."""
    if value is None or not value.strip():
        return tasks
    wanted = value.strip().lower()
    matched = [
        task
        for task in tasks
        if any(
            wanted in str(task.get(key) or "").lower() for key in ("kind", "prompt_kind", "section")
        )
    ]
    if not matched:
        choices = sorted({str(task.get("section") or task.get("kind")) for task in tasks})
        raise _errors.ToolError(
            f"error: no longform task matches section {value!r}; choose from {', '.join(choices)}",
            2,
        )
    return matched


def collect_tasks(files: list[str], section_filter: str | None) -> tuple[list[dict], list[dict]]:
    """(contexts, tasks) for the target chapters, filtered to the requested section."""
    contexts: list[dict] = []
    tasks: list[dict] = []
    for path in files:
        name = os.path.basename(path)
        context = _evidence_context(name)
        chapter = context.get("chapter") or {}
        title = str(chapter.get("title") or name)
        contexts.append({"file": name, "chapter": title, "number": chapter.get("number", 1)})
        for task in context.get("tasks") or []:
            if isinstance(task, dict):
                tasks.append({**task, "file": name, "chapter": title})
    return contexts, _select_section(tasks, section_filter)


def _clean_reply(raw: str, kind: str, facts: dict | None = None) -> str:
    """Reduce a model reply to one plain paragraph (or list) under the task budget.

    Shared with `chapter_body.prose`: truncation keeps a fact reference when the full
    reply had one, so a long draft is not rejected for losing its citation to the cut.
    """
    return _llm_contract.clean_reply(raw, kind, facts)


def _citation_problems(text: str, task: dict) -> list[str]:
    """Reject citations that are not among the evidence's own coordinates."""
    return longform_apply._citation_problems(text, task)


def _check_facts(task: dict) -> dict:
    """The task's facts with symbol/anchor lists the contract can check one by one."""
    return longform_apply._check_facts(task)


def _accept_draft(
    task: dict, prompt: str, raw: str, *, repair_of: str = ""
) -> tuple[str, list[str]]:
    """Clean and validate one draft; returns ('', problems) when it must be dropped."""
    kind = str(task["prompt_kind"])
    facts = _check_facts(task)
    cleaned = _clean_reply(raw, kind, facts)
    rules = _llm_contract.contract(kind)
    if len(cleaned) < int(rules["min_chars"]):
        _llm_contract.record(
            kind, prompt, cleaned, "provider", ["too short to use"], repair_of=repair_of
        )
        return "", ["too short to use"]
    problems = _llm_contract.check(kind, cleaned, facts)
    if (
        cleaned
        and cleaned.rstrip("`\"'）)】」』》 ").rstrip()[-1:] not in _llm_contract.SENTENCE_ENDS
    ):
        problems.append("does not end at a sentence boundary")
    problems += _citation_problems(cleaned, task)
    _llm_contract.record(kind, prompt, cleaned, "provider", problems, repair_of=repair_of)
    return (cleaned if not problems else ""), problems


def _complete(prompt: str, scenario: str, record_kind: str, note: str, chapter: str = "") -> str:
    try:
        with _runscope.chapter_scope(chapter):
            return _llm.complete(prompt, scenario=scenario)
    except _llm.LLMError as exc:
        _llm_contract.record(record_kind, prompt, "", "provider", ["model call failed"])
        exc.add_note(note)
        raise


def _repair_prompt(task: dict, base_prompt: str, draft: str, findings: list[dict]) -> str:
    lines = [
        base_prompt,
        "",
        "当前草稿：",
        "<<<",
        draft,
        ">>>",
        "",
        "评审发现的问题：",
    ]
    for item in findings:
        lines.append(
            f"- 引文：{item.get('quote') or ''}；原因：{item.get('reason') or ''}；"
            f"依据：{item.get('evidence') or ''}"
        )
    lines += [
        "",
        "请根据以上发现重写这一段，保留原提示词的证据要求与引用约束，同时删除与前文重复的"
        "句子、套话和空泛模板句，保持单段连续散文，不要标题、列表或代码块。只输出改写后的正文。",
    ]
    return "\n".join(lines)


def _draft_reader_context(text: str, chapter_title: str) -> dict:
    lines = [f"# {chapter_title or '章节'}", *text.splitlines()]
    return review_paragraph.reader_context(lines)


def _finding_key(task: dict, item: dict) -> tuple[str, str, str, str, str]:
    return (
        task["file"],
        task["chapter"],
        str(item.get("section") or task["section"]),
        _mdutil.flat_quote(item.get("quote") or ""),
        str(item.get("reason") or "").strip(),
    )


def _review_call(
    task: dict,
    text: str,
    lens: str,
    round_no: int,
    seen: dict[tuple[str, str, str, str, str], dict],
    findings: list[dict],
) -> tuple[dict, int, list[dict], dict | None]:
    kind = LENS_PROMPTS[lens]
    target = {
        "file": task["file"],
        "chapter": task["chapter"],
        "section": task["section"],
        "text": text[:TEXT_LIMIT],
        "truncated": len(text) > TEXT_LIMIT,
    }
    context = _draft_reader_context(text, str(task.get("chapter") or ""))
    facts = review_paragraph.prompt_facts(target, context)
    facts["lens"] = lens
    facts["round"] = round_no
    prompt = _llm_prompts.render(kind, facts)
    note = f"lens={lens} round={round_no} task={task['kind']}"
    chapter = str(task.get("file") or "")
    try:
        asked, reply, raw, repaired = review_paragraph.findings_with_repair(
            lambda text: _complete(text, REVIEW_SCENARIO, kind, note, chapter=chapter), prompt
        )
    except _llm.LLMError:
        raise
    repair_of = _llm_contract.digest(prompt) if repaired else ""
    prompt = asked
    call = {
        "task": task["kind"],
        "kind": task["kind"],
        "lens": lens,
        "prompt": kind,
        "round": round_no,
        "stage": "review",
        "file": task["file"],
        "chapter": task["chapter"],
        "section": task["section"],
    }
    if raw is None:
        _llm_contract.record(
            kind,
            prompt,
            reply,
            "provider",
            ["reply is not an array of finding objects"],
            repair_of=repair_of,
        )
        call.update({"kept": 0, "dropped": 0, "accepted": False})
        error = {
            "stage": "review",
            "task": task["kind"],
            "lens": lens,
            "prompt": kind,
            "round": round_no,
            "file": task["file"],
            "chapter": task["chapter"],
            "section": task["section"],
            "reason": "reply is not an array of finding objects",
        }
        return call, 0, [], error
    kept, dropped = review_paragraph.verify(raw, text)
    problems = [f"{dropped} finding(s) quoted text that is not in the draft"] if dropped else []
    _llm_contract.record(kind, prompt, reply, "provider", problems, repair_of=repair_of)
    call.update({"kept": len(kept), "dropped": dropped, "accepted": not problems})
    duplicates = 0
    added: list[dict] = []
    for item in kept:
        row_section = str(item.get("section") or task["section"])
        row = {
            "task": task["kind"],
            "file": task["file"],
            "chapter": task["chapter"],
            "section": row_section,
            "quote": item["quote"],
            "reason": item["reason"],
            "evidence": item["evidence"],
            "lenses": [lens],
            "rounds": [round_no],
        }
        key = _finding_key(task, row)
        existing = seen.get(key)
        if existing is None:
            seen[key] = row
            findings.append(row)
            added.append(row)
            continue
        duplicates += 1
        if lens not in existing["lenses"]:
            existing["lenses"].append(lens)
        if round_no not in existing["rounds"]:
            existing["rounds"].append(round_no)
    return call, duplicates, added, None


def _review_round(
    task: dict,
    text: str,
    round_no: int,
    seen: dict[tuple[str, str, str, str, str], dict],
    findings: list[dict],
) -> tuple[list[dict], list[dict], int, int, list[dict]]:
    calls: list[dict] = []
    errors: list[dict] = []
    duplicates = 0
    dropped = 0
    added: list[dict] = []
    for lens in LENS_ORDER:
        call, folded, found, error = _review_call(task, text, lens, round_no, seen, findings)
        calls.append(call)
        duplicates += folded
        dropped += int(call.get("dropped") or 0)
        added.extend(found)
        if error is not None:
            errors.append(error)
    return calls, errors, duplicates, dropped, added


def _draft_task(
    task: dict, calls: list[dict], errors: list[dict]
) -> tuple[str, bool, list[str], dict]:
    """One initial draft call; returns (text to keep, accepted, problems, report row)."""
    report = {
        "file": task["file"],
        "chapter": task["chapter"],
        "section": task["section"],
        "kind": task["kind"],
        "prompt_kind": task["prompt_kind"],
        "status": "accepted",
        "source": "llm",
        "draft": "",
        "accepted": False,
        "problems": [],
        "history": [],
    }
    if not task.get("grounded", True):
        report.update(
            {
                "status": "ungrounded",
                "source": "deterministic",
                "draft": task.get("fallback") or "",
                "accepted": True,
            }
        )
        return report["draft"], False, [], report
    prompt = _llm_prompts.render(task["prompt_kind"], task["facts"])
    reply = _complete(
        prompt,
        SCENARIO,
        task["prompt_kind"],
        f"task={task['kind']} draft",
        chapter=str(task.get("file") or ""),
    )
    cleaned, problems = _accept_draft(task, prompt, reply)
    accepted = bool(cleaned)
    calls.append(
        {
            "task": task["kind"],
            "kind": task["kind"],
            "stage": "draft",
            "prompt": task["prompt_kind"],
            "round": 1,
            "file": task["file"],
            "chapter": task["chapter"],
            "section": task["section"],
            "accepted": accepted,
            "problems": problems,
        }
    )
    if not accepted and _llm_contract.repair_needed(problems):
        repair_prompt = _llm_contract.repair_prompt(
            prompt, cleaned or reply, problems, _check_facts(task)
        )
        repair_reply = _complete(
            repair_prompt,
            SCENARIO,
            task["prompt_kind"],
            f"task={task['kind']} contract-repair",
            chapter=str(task.get("file") or ""),
        )
        cleaned, problems = _accept_draft(
            task, repair_prompt, repair_reply, repair_of=_llm_contract.digest(prompt)
        )
        accepted = bool(cleaned)
        calls.append(
            {
                "task": task["kind"],
                "kind": task["kind"],
                "stage": "repair",
                "prompt": task["prompt_kind"],
                "round": 1,
                "file": task["file"],
                "chapter": task["chapter"],
                "section": task["section"],
                "accepted": accepted,
                "problems": problems,
            }
        )
    text = cleaned or str(task.get("fallback") or "")
    report.update(
        {
            "status": "accepted" if accepted else "rejected",
            "source": "llm" if accepted else "deterministic",
            "draft": text,
            "accepted": accepted,
            "problems": problems,
        }
    )
    report["history"].append(
        {"round": 1, "stage": "draft", "accepted": accepted, "problems": problems, "text": text}
    )
    return text, accepted, problems, report


def _repair_task(
    task: dict,
    base_prompt: str,
    current: str,
    current_round: int,
    findings: list[dict],
    calls: list[dict],
    errors: list[dict],
) -> tuple[str, bool]:
    """One bounded repair attempt with findings; returns (text, accepted)."""
    prompt = _repair_prompt(task, base_prompt, current, findings)
    reply = _complete(
        prompt,
        SCENARIO,
        task["prompt_kind"],
        f"task={task['kind']} repair",
        chapter=str(task.get("file") or ""),
    )
    cleaned, problems = _accept_draft(
        task, prompt, reply, repair_of=_llm_contract.digest(base_prompt)
    )
    accepted = bool(cleaned)
    calls.append(
        {
            "task": task["kind"],
            "kind": task["kind"],
            "stage": "repair",
            "prompt": task["prompt_kind"],
            "round": current_round + 1,
            "file": task["file"],
            "chapter": task["chapter"],
            "section": task["section"],
            "accepted": accepted,
            "problems": problems,
        }
    )
    if accepted:
        return cleaned, True
    return current, False


def _post_edit_gates(files: list[str]) -> list[str]:
    """Post-edit citation gates (indirection kept here so tests can mock one seam)."""
    return longform_apply._post_edit_gates(files)


def run_rounds(
    files: list[str],
    section_filter: str | None,
    rounds: int,
    *,
    max_tasks: int | None = None,
    max_per_chapter: int | None = None,
    apply: bool = False,
) -> dict:
    """Draft, review and bounded-repair every selected task; returns the report payload."""
    _contexts, tasks = collect_tasks(files, section_filter)
    if max_tasks is not None or max_per_chapter is not None:
        tasks = _bounded_tasks(tasks, max_tasks, max_per_chapter)
    seen: dict[tuple[str, str, str, str, str], dict] = {}
    findings: list[dict] = []
    calls: list[dict] = []
    errors: list[dict] = []
    duplicates = 0
    dropped = 0
    task_reports: list[dict] = []
    for task in tasks:
        current, accepted, _problems, report = _draft_task(task, calls, errors)
        base_prompt = ""
        if task.get("grounded", True):
            base_prompt = _llm_prompts.render(task["prompt_kind"], task["facts"])
        current_round = 1
        while accepted and current_round <= rounds:
            round_calls, round_errors, folded, lost, found = _review_round(
                task, current, current_round, seen, findings
            )
            calls.extend(round_calls)
            errors.extend(round_errors)
            duplicates += folded
            dropped += lost
            report["history"][-1]["review"] = {
                "round": current_round,
                "lenses": [call["lens"] for call in round_calls],
                "findings": len(found),
            }
            if not found or current_round >= rounds:
                break
            repaired, ok = _repair_task(
                task, base_prompt, current, current_round, found, calls, errors
            )
            report["history"].append(
                {
                    "round": current_round + 1,
                    "stage": "repair",
                    "accepted": ok,
                    "problems": calls[-1].get("problems") or [],
                    "text": repaired,
                }
            )
            if not ok:
                break
            current = repaired
            report.update(
                {"status": "repaired", "source": "repair", "draft": current, "accepted": True}
            )
            current_round += 1
        report["draft"] = current
        task_reports.append(report)
    findings.sort(
        key=lambda row: (
            row["file"],
            row["chapter"],
            row["section"],
            row["quote"],
            row["reason"],
        )
    )
    for row in findings:
        row["lenses"] = [lens for lens in LENS_ORDER if lens in row["lenses"]]
        row["rounds"] = sorted(set(row["rounds"]))
    report = {
        "schema": 1,
        "read_only": not apply,
        "chapters": [os.path.basename(path) for path in files],
        "targets": [
            {
                "file": task["file"],
                "chapter": task["chapter"],
                "section": task["section"],
                "kind": task["kind"],
            }
            for task in tasks
        ],
        "sections": [task["kind"] for task in tasks],
        "rounds": rounds,
        "lens_prompts": {lens: LENS_PROMPTS[lens] for lens in LENS_ORDER},
        "counts": {
            "tasks": len(task_reports),
            "calls": len(calls),
            "draft_calls": sum(1 for call in calls if call["stage"] == "draft"),
            "repair_calls": sum(1 for call in calls if call["stage"] == "repair"),
            "review_calls": sum(1 for call in calls if call["stage"] == "review"),
            "accepted_drafts": sum(
                1 for call in calls if call["stage"] in ("draft", "repair") and call.get("accepted")
            ),
            "rejected_drafts": sum(
                1
                for call in calls
                if call["stage"] in ("draft", "repair") and not call.get("accepted")
            ),
            "findings": len(findings),
            "dropped": dropped,
            "duplicates": duplicates,
            "errors": len(errors),
        },
        "tasks": task_reports,
        "calls": calls,
        "findings": findings,
        "errors": errors,
    }
    if apply:
        longform_apply.apply_report(report, tasks, gate_runner=_post_edit_gates)
    else:
        report["apply"] = {
            "requested": False,
            "status": "read_only",
            "applied": [],
            "skipped": [],
            "backups": [],
            "reasons": [],
        }
    return report


def bounded_review(
    files: list[str] | None = None, rounds: int = 1, *, apply: bool = False
) -> tuple[dict, str]:
    """Bounded post-generation pass over existing chapters; writes and returns its report."""
    rounds = _rounds(rounds)
    selected = list(files) if files is not None else post_generation_files()
    if POST_CHAPTER_LIMIT > 0:
        selected = selected[:POST_CHAPTER_LIMIT]
    if not selected:
        raise _errors.ToolError("error: no chapter files to work on", 2)
    report = run_rounds(
        selected,
        None,
        rounds,
        max_tasks=POST_TASK_LIMIT,
        max_per_chapter=POST_TASKS_PER_CHAPTER,
        apply=apply,
    )
    return report, write_report(report)


def _default_bounds(chapter: str | None) -> tuple[list[str], int | None, int | None]:
    """Chapter files and task caps: an explicit chapter is exact, the default is bounded."""
    if chapter:
        return chapter_files(chapter), None, None
    return post_generation_files(), POST_TASK_LIMIT, POST_TASKS_PER_CHAPTER


def plan_payload(
    files: list[str],
    section_filter: str | None,
    rounds: int,
    *,
    max_tasks: int | None = None,
    max_per_chapter: int | None = None,
) -> dict:
    """The --dry-run plan: targets and cost bounds, with no model call or write."""
    contexts, tasks = collect_tasks(files, section_filter)
    if max_tasks is not None or max_per_chapter is not None:
        tasks = _bounded_tasks(tasks, max_tasks, max_per_chapter)
    return {
        "dry_run": True,
        "chapters": [os.path.basename(path) for path in files],
        "contexts": [context["chapter"] for context in contexts],
        "targets": [
            {
                "file": task["file"],
                "chapter": task["chapter"],
                "section": task["section"],
                "kind": task["kind"],
            }
            for task in tasks
        ],
        "sections": [task["kind"] for task in tasks],
        "rounds": rounds,
        "lens_prompts": {lens: LENS_PROMPTS[lens] for lens in LENS_ORDER},
        "max_calls": len(tasks) * (1 + rounds * (len(LENS_ORDER) + 1)),
        "report": report_path(),
    }


def write_report(report: dict) -> str:
    """Write the report deterministically (sorted keys, no timestamps)."""
    path = report_path()
    _fsutil.ensure_dir(path)
    _fsutil.write_text(
        path, json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    return path


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 report written, 1 model/reply rejection or failure, 2 usage error",
    )
    parser.add_argument("--chapter", help="manuscript file name to draft (default: all chapters)")
    parser.add_argument(
        "--section",
        help="longform section kind (architecture/flows/tradeoffs/section) or title substring",
    )
    parser.add_argument(
        "--rounds",
        type=int,
        default=DEFAULT_ROUNDS,
        help=f"draft/review/repair rounds, 1..{MAX_ROUNDS} (default: {DEFAULT_ROUNDS})",
    )
    parser.add_argument("--dry-run", action="store_true", help="print the plan, call nothing")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="write accepted, citation-validated drafts into their sections (backup first, rollback on gate failure)",
    )
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    return parser


def _summary_lines(report: dict, written: str, apply: bool) -> list[str]:
    counts = report["counts"]
    lines = [
        f"长文编排完成：{counts['tasks']} 个任务 · {counts['calls']} 次调用 · "
        f"{counts['findings']} 条 findings（丢弃 {counts['dropped']}，"
        f"去重 {counts['duplicates']}，拒绝草稿 {counts['rejected_drafts']}）",
        f"  写到 {os.path.relpath(written, _config.TOOLCHAIN_ROOT)}",
    ]
    if not apply:
        return [*lines, "  只读报告：手稿、基线与门禁结论未改"]
    apply_info = report.get("apply") or {}
    lines.append(
        f"  应用：{apply_info.get('status', 'unknown')}，"
        f"写入 {len(apply_info.get('applied') or [])} 节、"
        f"跳过 {len(apply_info.get('skipped') or [])} 节"
    )
    if apply_info.get("backups"):
        lines.append("  备份：" + "、".join(apply_info["backups"]))
    return lines


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    rounds = _rounds(args.rounds)
    files, max_tasks, max_per_chapter = _default_bounds(args.chapter)
    if not files:
        raise _errors.ToolError("error: no chapter files to work on", 2)
    if args.dry_run:
        plan = plan_payload(
            files,
            args.section,
            rounds,
            max_tasks=max_tasks,
            max_per_chapter=max_per_chapter,
        )
        print(json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    try:
        report = run_rounds(
            files,
            args.section,
            rounds,
            max_tasks=max_tasks,
            max_per_chapter=max_per_chapter,
            apply=args.apply,
        )
    except _llm.LLMError as exc:
        message = f"模型调用失败：{exc}"
        if args.json:
            payload = {"drafts": None, "findings": None, "reason": message}
            print(json.dumps(payload, ensure_ascii=False))
        else:
            print(message, file=sys.stderr)
        return 1
    written = write_report(report)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print("\n".join(_summary_lines(report, written, args.apply)))
    return 0 if not report["errors"] else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
