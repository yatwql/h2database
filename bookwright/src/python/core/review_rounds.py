#!/usr/bin/env python3
"""Multi-round manuscript review over technical, structural and reader lenses.

One review lens sees one kind of problem. This orchestrator asks each lens for every
configured chapter (or the one named by `--chapter`), repeats the passes when `--rounds`
asks for more, keeps only findings whose quote appears verbatim in the chapter (the same
contract as `core/review_paragraph.py`), and folds duplicates across lenses and rounds
by `(file, chapter, section, quote, reason)`.

Lenses and their prompts:

  technical   `review_technical`  source evidence and citation contradictions
  structure   `review_structure`  architecture and narrative coherence
  reader      `review`            reader comprehension (the existing prompt)

The result is a deterministic JSON report at `state/review-report.json` (or the
edition's state directory): no timestamp, sorted findings, one row per call. The
manuscript, baselines and gate verdicts are never written; every model call goes through
`core/review_paragraph`'s facts/prompt helpers and is recorded in the book's LLM ledger
with the lens prompt kind.

Usage:
  python core/review_rounds.py
  python core/review_rounds.py --chapter ch1-topic.md --lens technical,reader
  python core/review_rounds.py --rounds 2 --dry-run
  python core/review_rounds.py --json

Exit codes: 0 every call produced usable findings and the report was written (an empty
findings list is valid), 1 a model call failed or a reply could not be read as findings,
2 usage error (bad lens/rounds, missing manuscript file or no chapter to review).
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _llm, _llm_contract, _llm_prompts, _mdutil, reader

from core import review_paragraph

SCENARIO = "review"
REPORT_NAME = "review-report.json"
LENS_PROMPTS = {
    "technical": "review_technical",
    "structure": "review_structure",
    "reader": "review",
}
LENS_ORDER = ("technical", "structure", "reader")
DEFAULT_ROUNDS = 1
MAX_ROUNDS = 3


def report_path() -> str:
    """Where the deterministic report lands: the book's derived state directory."""
    return _config.state_path(REPORT_NAME)


def _lenses(value: str | None) -> list[str]:
    """Validate `--lens` (one name or a comma-separated list), canonical order."""
    if value is None or not value.strip():
        return list(LENS_ORDER)
    requested = {part.strip() for part in value.split(",") if part.strip()}
    unknown = sorted(requested - set(LENS_ORDER))
    if unknown:
        raise _errors.ToolError(
            f"error: unknown lens {', '.join(unknown)}; choose from {', '.join(LENS_ORDER)}", 2
        )
    return [lens for lens in LENS_ORDER if lens in requested]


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
        raise _errors.ToolError("error: no chapter files to review", 2)
    return paths


def targets_for(path: str) -> list[dict]:
    """One target per H1 chapter, or the whole file when it carries no H1."""
    lines = _fsutil.read_lines(path)
    titles = [title for title, _block in reader.chapter_blocks(lines)]
    if not titles:
        titles = [""]
    found: list[dict] = []
    for title in titles:
        target = review_paragraph.target_text(path, lines, title, None)
        target["path"] = path
        target["lines"] = lines
        target["block_text"] = "\n".join(reader.chapter_block(lines, target["chapter"]))
        found.append(target)
    return found


def _dedupe_key(finding: dict) -> tuple[str, str, str, str, str]:
    return (
        str(finding.get("file") or ""),
        str(finding.get("chapter") or ""),
        str(finding.get("section") or "").strip(),
        _mdutil.flat_quote(finding.get("quote") or ""),
        str(finding.get("reason") or "").strip(),
    )


def _call_facts(target: dict, context: dict, lens: str, round_no: int) -> dict:
    facts = review_paragraph.prompt_facts(target, context)
    facts["lens"] = lens
    facts["round"] = round_no
    return facts


def _merge_finding(
    target: dict,
    item: dict,
    lens: str,
    round_no: int,
    seen: dict[tuple[str, str, str, str, str], dict],
    findings: list[dict],
) -> bool:
    """Add one verified finding, folding a duplicate key; True when folded."""
    row = {
        "file": target["file"],
        "chapter": target["chapter"],
        "section": item["section"],
        "quote": item["quote"],
        "reason": item["reason"],
        "evidence": item["evidence"],
        "lenses": [lens],
        "rounds": [round_no],
    }
    key = _dedupe_key(row)
    existing = seen.get(key)
    if existing is None:
        seen[key] = row
        findings.append(row)
        return False
    if lens not in existing["lenses"]:
        existing["lenses"].append(lens)
    if round_no not in existing["rounds"]:
        existing["rounds"].append(round_no)
    return True


def _review_call(
    target: dict,
    context: dict,
    lens: str,
    round_no: int,
    seen: dict[tuple[str, str, str, str, str], dict],
    findings: list[dict],
) -> tuple[dict, int, dict | None]:
    """One model call: (call summary, duplicates folded, error row or None)."""
    kind = LENS_PROMPTS[lens]
    prompt = _llm_prompts.render(kind, _call_facts(target, context, lens, round_no))
    try:
        asked, reply, raw, repaired = review_paragraph.findings_with_repair(
            lambda text: _llm.complete(text, scenario=SCENARIO), prompt
        )
    except _llm.LLMError as exc:
        _llm_contract.record(kind, prompt, "", "provider", ["model call failed"])
        exc.add_note(f"lens={lens} round={round_no} file={target['file']}")
        raise
    repair_of = _llm_contract.digest(prompt) if repaired else ""
    call = {
        "lens": lens,
        "prompt": kind,
        "round": round_no,
        "file": target["file"],
        "chapter": target["chapter"],
        "section": target["section"],
    }
    if raw is None:
        _llm_contract.record(
            kind,
            asked,
            reply,
            "provider",
            ["reply is not an array of finding objects"],
            repair_of=repair_of,
        )
        call.update({"kept": 0, "dropped": 0, "accepted": False})
        error = {
            **{key: call[key] for key in ("lens", "prompt", "round", "file", "chapter")},
            "reason": "reply is not an array of finding objects",
        }
        return call, 0, error
    kept, dropped = review_paragraph.verify(raw, target["block_text"])
    problems = [f"{dropped} finding(s) quoted text that is not in the chapter"] if dropped else []
    _llm_contract.record(kind, asked, reply, "provider", problems, repair_of=repair_of)
    call.update({"kept": len(kept), "dropped": dropped, "accepted": not problems})
    duplicates = sum(
        1 for item in kept if _merge_finding(target, item, lens, round_no, seen, findings)
    )
    return call, duplicates, None


def run_review(files: list[str], lenses: list[str], rounds: int) -> dict:
    """Ask every lens over every target and return the deterministic report payload."""
    targets: list[dict] = []
    for path in files:
        targets.extend(targets_for(path))
    context_by_file: dict[str, dict] = {}
    for target in targets:
        if target["file"] not in context_by_file:
            context_by_file[target["file"]] = review_paragraph.reader_context(target["lines"])
    seen: dict[tuple[str, str, str, str, str], dict] = {}
    findings: list[dict] = []
    calls: list[dict] = []
    errors: list[dict] = []
    duplicates = 0
    for round_no in range(1, rounds + 1):
        for lens in lenses:
            for target in targets:
                context = context_by_file[target["file"]]
                call, folded, error = _review_call(target, context, lens, round_no, seen, findings)
                calls.append(call)
                duplicates += folded
                if error is not None:
                    errors.append(error)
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
    return {
        "schema": 1,
        "chapters": [os.path.basename(path) for path in files],
        "targets": [
            {"file": target["file"], "chapter": target["chapter"], "section": target["section"]}
            for target in targets
        ],
        "lenses": list(lenses),
        "lens_prompts": {lens: LENS_PROMPTS[lens] for lens in lenses},
        "rounds": rounds,
        "counts": {
            "calls": len(calls),
            "findings": len(findings),
            "dropped": sum(int(call.get("dropped") or 0) for call in calls),
            "duplicates": duplicates,
            "errors": len(errors),
        },
        "calls": calls,
        "findings": findings,
        "errors": errors,
    }


def write_report(report: dict) -> str:
    """Write the report deterministically (sorted keys, no timestamps)."""
    path = report_path()
    _fsutil.ensure_dir(path)
    _fsutil.write_text(
        path, json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    return path


def _print_plan(files: list[str], lenses: list[str], rounds: int) -> None:
    plan = {
        "dry_run": True,
        "chapters": [os.path.basename(path) for path in files],
        "lenses": lenses,
        "lens_prompts": {lens: LENS_PROMPTS[lens] for lens in lenses},
        "rounds": rounds,
        "calls": len(files) * len(lenses) * rounds,
        "report": report_path(),
    }
    print(json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 report written, 1 model call or reply unusable, 2 usage error",
    )
    parser.add_argument("--chapter", help="manuscript file name to review (default: all chapters)")
    parser.add_argument(
        "--lens",
        help=f"comma-separated subset of {', '.join(LENS_ORDER)} (default: all)",
    )
    parser.add_argument(
        "--rounds",
        type=int,
        default=DEFAULT_ROUNDS,
        help=f"review passes per lens, 1..{MAX_ROUNDS} (default: {DEFAULT_ROUNDS})",
    )
    parser.add_argument("--dry-run", action="store_true", help="print the plan, call nothing")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)

    lenses = _lenses(args.lens)
    rounds = _rounds(args.rounds)
    files = chapter_files(args.chapter)
    if args.dry_run:
        _print_plan(files, lenses, rounds)
        return 0

    try:
        report = run_review(files, lenses, rounds)
    except _llm.LLMError as exc:
        message = f"模型调用失败：{exc}"
        if args.json:
            print(json.dumps({"findings": None, "reason": message}, ensure_ascii=False))
        else:
            print(message, file=sys.stderr)
        return 1
    written = write_report(report)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        counts = report["counts"]
        print(
            f"多轮评审完成：{counts['calls']} 次调用 · {counts['findings']} 条 findings "
            f"（丢弃 {counts['dropped']} 条引用不到原文的，去重 {counts['duplicates']} 条）"
        )
        print(f"  写到 {os.path.relpath(written, _config.TOOLCHAIN_ROOT)}")
        print("  只作建议：手稿、基线与门禁结论未改")
    return 0 if not report["errors"] else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
