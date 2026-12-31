#!/usr/bin/env python3
"""Chapter author workflow runner: context seam, multi-round LLM drafting, validation.

The deterministic chapter context, fact constraints and validation rules live in
`ingest/chapter_author.py` and are reached through a subprocess seam (core does not import
ingest). This runner builds the prompt from that context, calls the configured LLM
provider, parses a structured chapter draft JSON, validates it and retries a bounded
repair with the rejection reasons. When every attempt is rejected, it falls back to the
in-context deterministic draft and records why.

Nothing here writes the manuscript: the structured draft, context, Markdown rendering and
validation report stay under `--out` (default: the book's tmp directory). Every model call
is recorded in the LLM ledger by the shared contract ledger.

Usage:
  python core/author_chapter.py --chapter ch-3-topic.md --out data/tmp/author-ch3
  python core/author_chapter.py --chapter ch-3-topic.md --dry-run --json
  python core/author_chapter.py --chapter ch-3-topic.md --rounds 2 --max-calls 4

Exit codes: 0 a draft and report were written (accepted, repaired or deterministic
fallback), 1 the final draft still failed validation, 2 usage error or bad context seam.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _llm, _llm_contract, _llm_prompts

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTHOR_SCRIPT = os.path.join(PY_ROOT, "ingest", "chapter_author.py")
SCENARIO = "chapter-draft"
TASK = "chapter-author"
DEFAULT_ROUNDS = 3
MAX_ROUNDS = 4
DEFAULT_MAX_CALLS = 4
REPLY_LIMIT = 6000
PROBLEM_LIMIT = 10


def _rounds(value: int) -> int:
    if value < 1 or value > MAX_ROUNDS:
        raise _errors.ToolError(
            f"error: --rounds must be between 1 and {MAX_ROUNDS}, got {value}", 2
        )
    return value


def _max_calls(value: int) -> int:
    if value < 1 or value > 20:
        raise _errors.ToolError("error: --max-calls must be between 1 and 20", 2)
    return value


def _env() -> dict:
    env = dict(os.environ)
    try:
        env["BOOK_ROOT"] = _config.current().root
    except Exception:  # a config-less environment surfaces through the child's error
        pass
    return env


def _context_via_seam(chapter_file: str, env: dict) -> dict:
    proc = subprocess.run(
        [sys.executable, AUTHOR_SCRIPT, "--chapter", chapter_file, "--json"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    try:
        payload = json.loads(proc.stdout)
    except ValueError:
        payload = None
    if proc.returncode != 0 or not isinstance(payload, dict) or "fallback_draft" not in payload:
        detail = (proc.stderr or proc.stdout or "empty answer").strip().splitlines()
        message = detail[-1] if detail else "empty answer"
        raise _errors.ToolError(
            f"error: chapter author context unavailable for {chapter_file}: {message}", 2
        )
    return payload


def _validate_via_seam(context_path: str, draft: dict, env: dict) -> dict:
    proc = subprocess.run(
        [sys.executable, AUTHOR_SCRIPT, "--context", context_path, "--validate", "--json"],
        input=json.dumps(draft, ensure_ascii=False),
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    try:
        payload = json.loads(proc.stdout)
    except ValueError:
        payload = None
    if proc.returncode not in (0, 1) or not isinstance(payload, dict) or "ok" not in payload:
        detail = (proc.stderr or proc.stdout or "empty answer").strip().splitlines()
        message = detail[-1] if detail else "empty answer"
        raise _errors.ToolError(f"error: chapter draft validation unavailable: {message}", 2)
    payload["problems"] = [str(item) for item in payload.get("problems") or []]
    return payload


def _render_via_seam(context_path: str, draft: dict, env: dict) -> str:
    proc = subprocess.run(
        [sys.executable, AUTHOR_SCRIPT, "--context", context_path, "--render"],
        input=json.dumps(draft, ensure_ascii=False),
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    return proc.stdout if proc.returncode == 0 else ""


def _render_chapter_via_seam(context_path: str, draft: dict, env: dict) -> str:
    proc = subprocess.run(
        [sys.executable, AUTHOR_SCRIPT, "--context", context_path, "--render-chapter"],
        input=json.dumps(draft, ensure_ascii=False),
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    return proc.stdout if proc.returncode == 0 else ""


def _parse_reply(text: str) -> dict | None:
    raw = (text or "").strip()
    start = raw.find("{")
    if start < 0:
        return None
    try:
        value, _end = json.JSONDecoder().raw_decode(raw[start:])
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _build_prompt(context: dict, feedback: str = "") -> str:
    prompt = _llm_prompts.render(TASK, context.get("prompt_facts") or {})
    text = (feedback or "").strip()
    if not text:
        return prompt
    return "\n".join(
        [
            prompt,
            "",
            "## 上一轮修订意见",
            text,
            "",
            "请基于上述证据重写完整结构化章节稿 JSON，逐条修复意见中的高优先问题；",
            "保留有效事实与坐标，不要只做局部措辞替换。",
        ]
    )


def _repair_prompt(base_prompt: str, reply: str, problems: list[str]) -> str:
    lines = [
        base_prompt,
        "",
        "上一次输出未通过结构化章节稿校验，问题如下：",
        *[f"- {problem}" for problem in problems[:PROBLEM_LIMIT]],
        "",
        "上一次输出：",
        "<<<",
        (reply or "")[:REPLY_LIMIT],
        ">>>",
        "请只修复以上问题并重新输出完整 JSON 对象（只输出 JSON，不要代码围栏或说明）。",
    ]
    return "\n".join(lines)


def _call_once(
    prompt: str,
    context_path: str,
    chapter_file: str,
    env: dict,
    repair_of: str = "",
) -> dict:
    prompt_digest = _llm_contract.digest(prompt)
    try:
        reply = _llm.complete(prompt, scenario=SCENARIO, chapter=chapter_file)
    except _llm.LLMError as exc:
        problems = [f"model call failed: {exc}"]
        _llm_contract.record(TASK, prompt, "", "provider", problems, repair_of=repair_of)
        return {
            "prompt_digest": prompt_digest,
            "reply_digest": "",
            "reply": "",
            "draft": None,
            "problems": problems,
            "report": {"ok": False, "problems": problems},
            "error": str(exc),
        }
    draft = _parse_reply(reply)
    if draft is None:
        problems = ["reply is not a valid JSON object"]
        report = {"ok": False, "problems": problems}
    else:
        report = _validate_via_seam(context_path, draft, env)
        problems = list(report.get("problems") or [])
    _llm_contract.record(TASK, prompt, reply, "provider", problems, repair_of=repair_of)
    return {
        "prompt_digest": prompt_digest,
        "reply_digest": _llm_contract.digest(reply),
        "reply": reply,
        "draft": draft,
        "problems": problems,
        "report": report,
        "error": "",
    }


def _run_attempts(
    prompt: str,
    context_path: str,
    chapter_file: str,
    env: dict,
    rounds: int,
    max_calls: int,
) -> tuple[dict | None, dict | None, list[dict], list[str]]:
    attempts: list[dict] = []
    errors: list[str] = []
    accepted: dict | None = None
    final_report: dict | None = None
    current_prompt = prompt
    repair_of = ""
    total = min(rounds, max_calls)
    for round_no in range(1, total + 1):
        result = _call_once(current_prompt, context_path, chapter_file, env, repair_of=repair_of)
        problems = list(result["problems"])
        ok = result["draft"] is not None and not problems
        attempts.append(
            {
                "round": round_no,
                "kind": "initial" if round_no == 1 else "repair",
                "accepted": ok,
                "problems": problems[:PROBLEM_LIMIT],
                "prompt_digest": result["prompt_digest"],
                "reply_digest": result["reply_digest"],
            }
        )
        if result.get("error"):
            errors.append(str(result["error"]))
        if ok:
            accepted = result["draft"]
            final_report = result["report"]
            break
        if round_no < total:
            repair_of = result["prompt_digest"]
            current_prompt = _repair_prompt(prompt, result.get("reply") or "", problems)
    return accepted, final_report, attempts, errors


def _usage(cursor: tuple[str, int]) -> dict:
    rows = _llm.usage_since(cursor)
    prompt_tokens = sum(int(row.get("prompt_tokens") or 0) for row in rows)
    completion_tokens = sum(int(row.get("completion_tokens") or 0) for row in rows)
    cost = sum(float(row.get("cost_display") or row.get("cost") or 0.0) for row in rows)
    currency = str(rows[0].get("display_currency") or "") if rows else ""
    return {
        "calls": len(rows),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost_display": round(cost, 6),
        "display_currency": currency,
    }


def _paths(out_dir: str, stem: str) -> dict:
    base = os.path.join(out_dir, stem)
    return {
        "context": base + ".context.json",
        "draft": base + ".draft.json",
        "markdown": base + ".draft.md",
        "chapter": base + ".chapter.md",
        "report": base + ".report.json",
    }


def _report_payload(
    context: dict,
    status: str,
    attempts: list[dict],
    validation: dict,
    errors: list[str],
    usage: dict,
    fallback_used: bool,
    outputs: dict,
) -> dict:
    return {
        "schema": 1,
        "mode": "chapter-author",
        "chapter": context.get("chapter") or {},
        "status": status,
        "fallback_used": fallback_used,
        "validation": {
            "ok": bool(validation.get("ok")),
            "problems": list(validation.get("problems") or []),
        },
        "attempts": attempts,
        "errors": errors,
        "counts": {
            "calls": len(attempts),
            "accepted": sum(1 for row in attempts if row.get("accepted")),
            "rejected": sum(1 for row in attempts if not row.get("accepted")),
            "fallback_used": fallback_used,
        },
        "usage": usage,
        "outputs": outputs,
    }


def _write_final(paths: dict, draft: dict, report: dict, env: dict) -> None:
    _fsutil.ensure_dir(paths["draft"])
    _fsutil.dump_json(paths["draft"], draft)
    markdown = _render_via_seam(paths["context"], draft, env)
    if markdown:
        _fsutil.write_text(paths["markdown"], markdown)
    chapter = _render_chapter_via_seam(paths["context"], draft, env)
    if chapter:
        _fsutil.write_text(paths["chapter"], chapter)
    _fsutil.dump_json(paths["report"], report)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--chapter", required=True, help="chapter file name to author")
    parser.add_argument("--out", help="output directory (default: book tmp/author/<stem>)")
    parser.add_argument("--rounds", type=int, default=DEFAULT_ROUNDS, help="initial + repair calls")
    parser.add_argument("--max-calls", type=int, default=DEFAULT_MAX_CALLS, help="hard call cap")
    parser.add_argument("--dry-run", action="store_true", help="build context and report only")
    parser.add_argument("--feedback", help="file with reviewer/gate feedback for the next revision")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    return parser


def _dry_run_report(context: dict, outputs: dict) -> dict:
    return {
        "schema": 1,
        "mode": "chapter-author",
        "chapter": context.get("chapter") or {},
        "status": "dry-run",
        "fallback_used": False,
        "dry_run": True,
        "validation": {"ok": True, "problems": []},
        "attempts": [],
        "errors": [],
        "counts": {"calls": 0, "accepted": 0, "rejected": 0, "fallback_used": False},
        "usage": {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "cost_display": 0.0},
        "outputs": outputs,
    }


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    rounds = _rounds(args.rounds)
    max_calls = _max_calls(args.max_calls)
    chapter_file = os.path.basename(args.chapter)
    stem = os.path.splitext(chapter_file)[0]
    out_dir = os.path.abspath(args.out or os.path.join(_config.tmp_dir(), "author", stem))
    paths = _paths(out_dir, stem)
    env = _env()
    context = _context_via_seam(chapter_file, env)
    _fsutil.ensure_dir(paths["context"])
    _fsutil.dump_json(paths["context"], context)
    if args.dry_run:
        report = _dry_run_report(context, paths)
        _fsutil.dump_json(paths["report"], report)
        print(
            json.dumps(report, ensure_ascii=False, indent=2)
            if args.json
            else f"dry-run: {paths['report']}"
        )
        return 0
    cursor = _llm.usage_cursor()
    feedback = ""
    if args.feedback:
        try:
            feedback = _fsutil.read_text(args.feedback)
        except OSError as exc:
            raise _errors.ToolError(
                f"error: cannot read feedback {args.feedback}: {exc}", 2
            ) from exc
    prompt = _build_prompt(context, feedback)
    accepted, final_report, attempts, errors = _run_attempts(
        prompt, paths["context"], chapter_file, env, rounds, max_calls
    )
    usage = _usage(cursor)
    if accepted is None:
        fallback = context.get("fallback_draft") or {}
        validation = _validate_via_seam(paths["context"], fallback, env)
        final_draft = fallback
        status = "fallback"
        fallback_used = True
    else:
        validation = final_report or {"ok": True, "problems": []}
        final_draft = accepted
        status = "repaired" if len(attempts) > 1 else "accepted"
        fallback_used = False
    report = _report_payload(
        context, status, attempts, validation, errors, usage, fallback_used, paths
    )
    _write_final(paths, final_draft, report, env)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"chapter author {status}: {paths['draft']} · validation ok={validation.get('ok')}")
    return 0 if validation.get("ok") else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
