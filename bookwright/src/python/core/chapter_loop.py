#!/usr/bin/env python3
"""Unattended chapter loop: author -> gates -> packet -> two blind reviews -> revise.

This runner is a resumable batch job, not a chat turn: it copies a book into an
isolated working tree, asks the chapter author workflow for a structured chapter,
renders the hybrid chapter, runs the deterministic gates, builds the scoped review
packet, collects two independent model reviews with the public rubric, and feeds
defects back into the next author attempt until the blind threshold is reached or a
cost/call ceiling stops the batch.

State, logs, packets, drafts and reviews stay under ``--out``; the source book is
never modified. Re-running the same command resumes from the next iteration and
reuses the existing isolated copy.

Usage:
  python core/chapter_loop.py --book books/<id> --chapter <chapter file> --out data/tmp/<batch>
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime

_SRC_PY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SRC_PY not in sys.path:
    sys.path.insert(0, _SRC_PY)

from core import chapter_digest  # noqa: E402

DEFAULT_MAX_ITERATIONS = 0  # 0 = run until PASSED or explicitly capped
DEFAULT_MAX_COST = 0.0  # 0 = no spend ceiling unless passed explicitly
DEFAULT_MAX_CALLS = 0  # 0 = no call ceiling unless passed explicitly
STALL_FALLBACK_LIMIT = 0  # 0 = disabled by default; only an explicit flag stops on fallbacks
DEFAULT_STALL_PATIENCE = 5  # consecutive no-best-score iterations before agent triage
GATES = ("book_consistency", "book_quality")
WEIGHTS = {
    "architecture": 20,
    "coverage": 20,
    "diagrams": 15,
    "traceability": 15,
    "depth": 10,
    "readability": 10,
    "boilerplate": 5,
}
REVIEW_JSON_HINT = """
最后必须输出一个 ```json 代码块，内容严格为：
{
  "dimensions": {
    "architecture": 0-5,
    "coverage": 0-5,
    "diagrams": 0-5,
    "traceability": 0-5,
    "depth": 0-5,
    "readability": 0-5,
    "boilerplate": 0-5
  },
  "defects": [
    {"severity": "high|medium|low", "dimension": "维度键或中文维度名", "evidence": "包内位置或原文片段", "issue": "缺陷现象", "fix": "最小修法"}
  ],
  "factual_errors": [
    {"claim": "稿件中的错误事实断言", "evidence": "包内源码/清单证据", "problem": "为什么错"}
  ],
  "summary": "2-3 句总评与是否达到 80 分门槛"
}
只输出这一个 JSON 对象，不要正文、解释段落或 Markdown 表格；不要省略任何键。
"""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _read_json(path: str) -> object:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _write_json(path: str, payload: object) -> None:
    from lib import _fsutil  # noqa: PLC0415

    _fsutil.ensure_dir(path)
    _fsutil.dump_json(path, payload)


def _write_text(path: str, text: str) -> None:
    from lib import _fsutil  # noqa: PLC0415

    _fsutil.ensure_dir(path)
    _fsutil.write_text(path, text)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--book", required=True, help="source book directory to isolate")
    parser.add_argument("--chapter", required=True, help="chapter file name inside the book")
    parser.add_argument("--out", required=True, help="batch output directory")
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=DEFAULT_MAX_ITERATIONS,
        help="hard iteration cap; 0 = unlimited until PASSED or manual stop",
    )
    parser.add_argument(
        "--max-cost",
        type=float,
        default=DEFAULT_MAX_COST,
        help="spend ceiling in display currency; 0 = no ceiling unless passed explicitly",
    )
    parser.add_argument(
        "--max-calls",
        type=int,
        default=DEFAULT_MAX_CALLS,
        help="model-call ceiling; 0 = no ceiling unless passed explicitly",
    )
    parser.add_argument(
        "--stall-fallbacks",
        type=int,
        default=STALL_FALLBACK_LIMIT,
        help="optional fallback-stall stop (0 = disabled; default keeps running)",
    )
    parser.add_argument(
        "--stall-patience",
        type=int,
        default=DEFAULT_STALL_PATIENCE,
        help="stop after N iterations with no new best blind score (0 disables)",
    )
    parser.add_argument("--rounds", type=int, default=3, help="author validation repair rounds")
    return parser.parse_args(argv)


def _extract_json(text: str) -> dict | None:
    blocks = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text or "", re.S)
    for block in reversed(blocks):
        try:
            value = json.loads(block)
        except ValueError:
            continue
        if isinstance(value, dict):
            return value
    start = (text or "").find("{")
    if start >= 0:
        try:
            value, _end = json.JSONDecoder().raw_decode(text[start:])
            if isinstance(value, dict):
                return value
        except ValueError:
            pass
    return None


def _normalise_keys(dimensions: object) -> dict[str, float] | None:
    if not isinstance(dimensions, dict):
        return None
    aliases = {
        "architecture": ("architecture", "架构准确性与系统地图"),
        "coverage": ("coverage", "组件、数据模型、流程与经典设计覆盖"),
        "diagrams": ("diagrams", "图示与表格解释力"),
        "traceability": ("traceability", "引用可追溯性"),
        "depth": ("depth", "深度与篇幅均衡"),
        "readability": ("readability", "可读性与叙事"),
        "boilerplate": ("boilerplate", "样板与占位率"),
    }
    out: dict[str, float] = {}
    for key, names in aliases.items():
        value = None
        for name in names:
            if name in dimensions:
                value = dimensions[name]
                break
        if value is None:
            return None
        try:
            out[key] = float(value)
        except (TypeError, ValueError):
            return None
    return out


def _score_review(text: str) -> dict:
    payload = _extract_json(text)
    if not isinstance(payload, dict):
        return {"parsed": False, "error": "review reply is not a JSON object", "raw": text[:2000]}
    dims = _normalise_keys(payload.get("dimensions"))
    if dims is None:
        return {
            "parsed": False,
            "error": "review JSON misses dimensions",
            "raw": text[:2000],
        }
    weighted = sum(WEIGHTS[key] * dims[key] / 5.0 for key in WEIGHTS)
    converted = round(weighted / 95.0 * 100.0, 1)
    return {
        "parsed": True,
        "dimensions": dims,
        "weighted": round(weighted, 2),
        "converted": converted,
        "defects": payload.get("defects") if isinstance(payload.get("defects"), list) else [],
        "factual_errors": (
            payload.get("factual_errors") if isinstance(payload.get("factual_errors"), list) else []
        ),
        "summary": str(payload.get("summary") or ""),
    }


def _review_prompt(rubric: str, packet: str, reviewer: int) -> str:
    lens = (
        "先按章节顺序通读评审包，再逐维度记录证据与扣分点；特别核对源码坐标、"
        "类型字段、调用分支与本文结论是否一致。"
        if reviewer == 1
        else "以挑剔的技术审稿人视角寻找事实错误、覆盖缺口、样板化段落、"
        "重复叙述与失效引用；不要被篇幅和表格数量迷惑，再给出分数。"
    )
    return "\n".join(
        [
            f"你是独立盲评评审 {reviewer}。只读取下面的评审包和评分量表，不得读取仓库、"
            "自动分数、门禁结论或其他评审。",
            "任务口径：" + lens,
            "评审范围：单章诊断（§5 协议）；按 §2.2 的七维 0–5 分逐维评分（成本维 N/A），"
            "折算总分 = 七维加权分 ÷ 95 × 100，保留 1 位小数。",
            "硬门槛：折算总分 ≥80；七维每一项 ≥3；无维度 <2；事实错误零容忍。",
            "输出纪律：唯一输出是一个合法 JSON 对象（不要 Markdown 正文、不要表格、不要解释段落）；"
            "defects 最多 8 条、factual_errors 最多 8 条，evidence 与 fix 各写一句，避免超长导致 JSON 截断。",
            "评分量表：",
            "<<<RUBRIC",
            rubric,
            "RUBRIC>>>",
            "评审包：",
            "<<<PACKET",
            packet,
            "PACKET>>>",
            REVIEW_JSON_HINT,
        ]
    )


def _run_step(cmd: list[str], env: dict, cwd: str, timeout: int | None = None) -> dict:
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=False,
        cwd=cwd,
        env=env,
        timeout=timeout,
    )
    return {
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def _tail(text: str, lines: int = 30, chars: int = 3000) -> str:
    body = "\n".join(str(text or "").strip().splitlines()[-lines:])
    return body[-chars:]


def _feedback_text(
    validation: dict,
    gate_results: dict,
    reviews: list[dict],
    previous_draft: object,
    scores: dict,
) -> str:
    parts: list[str] = []
    problems = validation.get("problems") or []
    if problems:
        parts.append("校验问题：\n" + "\n".join(f"- {item}" for item in problems[:30]))
    for name, result in gate_results.items():
        if result.get("returncode") != 0:
            parts.append(f"门禁 {name} 失败：\n{_tail(result.get('stdout', ''), 25)}")
    if not scores.get("passed"):
        parts.append(
            "盲评读数："
            + json.dumps(
                {
                    "mean": scores.get("mean"),
                    "reviews": [
                        {
                            "converted": row.get("converted"),
                            "dimensions": row.get("dimensions"),
                        }
                        for row in reviews
                    ],
                },
                ensure_ascii=False,
            )
        )
    for index, row in enumerate(reviews, start=1):
        if not row.get("parsed"):
            raw = str(row.get("raw") or "")
            if raw:
                parts.append(f"评审 {index} 无法解析，原文节选：\n{raw[:4000]}")
            continue
        defects = row.get("defects") or []
        facts = row.get("factual_errors") or []
        block = {
            "reviewer": index,
            "converted": row.get("converted"),
            "dimensions": row.get("dimensions"),
            "defects": defects[:12],
            "factual_errors": facts[:10],
            "summary": row.get("summary"),
        }
        parts.append(f"评审 {index}：\n" + json.dumps(block, ensure_ascii=False, indent=1))
    if previous_draft is not None:
        try:
            draft_text = json.dumps(previous_draft, ensure_ascii=False)
        except TypeError:
            draft_text = str(previous_draft)
        parts.append("上一稿 JSON（仅作改写基线）：\n" + draft_text[:12000])
    return "\n\n".join(parts)


def _summarise_scores(reviews: list[dict]) -> dict:
    parsed = [row for row in reviews if row.get("parsed")]
    converted = [float(row["converted"]) for row in parsed]
    mean = round(sum(converted) / len(converted), 1) if converted else 0.0
    ordered = sorted(converted)
    median = (
        round((ordered[0] + ordered[1]) / 2.0, 1)
        if len(ordered) == 2
        else (ordered[len(ordered) // 2] if ordered else 0.0)
    )
    dims = [row.get("dimensions") or {} for row in parsed]
    dim_min = {key: min((float(row.get(key, 0)) for row in dims), default=0.0) for key in WEIGHTS}
    factual = sum(len(row.get("factual_errors") or []) for row in parsed)
    passed = (
        len(parsed) == 2
        and mean >= 80.0
        and median >= 80.0
        and all(float(row["converted"]) >= 80.0 for row in parsed)
        and all(value >= 3.0 for value in dim_min.values())
        and factual == 0
    )
    return {
        "mean": mean,
        "median": median,
        "dimension_min": dim_min,
        "factual_errors": factual,
        "passed": passed,
    }


def _usage_from_rows(rows: list[dict]) -> dict:
    return {
        "calls": len(rows),
        "prompt_tokens": sum(int(row.get("prompt_tokens") or 0) for row in rows),
        "completion_tokens": sum(int(row.get("completion_tokens") or 0) for row in rows),
        "cost_display": round(
            sum(float(row.get("cost_display") or row.get("cost") or 0.0) for row in rows), 6
        ),
        "display_currency": str(rows[0].get("display_currency") or "") if rows else "",
    }


def _add_usage(left: dict, right: dict) -> dict:
    return {
        "calls": int(left.get("calls") or 0) + int(right.get("calls") or 0),
        "prompt_tokens": int(left.get("prompt_tokens") or 0) + int(right.get("prompt_tokens") or 0),
        "completion_tokens": int(left.get("completion_tokens") or 0)
        + int(right.get("completion_tokens") or 0),
        "cost_display": round(
            float(left.get("cost_display") or 0.0) + float(right.get("cost_display") or 0.0), 6
        ),
        "display_currency": left.get("display_currency") or right.get("display_currency") or "",
    }


def _existing_iterations(out_dir: str) -> list[str]:
    if not os.path.isdir(out_dir):
        return []
    try:
        entries = os.listdir(out_dir)
    except OSError:
        return []
    names = [
        name
        for name in entries
        if re.fullmatch(r"iter-\d+", name) and os.path.isdir(os.path.join(out_dir, name))
    ]
    return sorted(names)


def _load_totals(out_dir: str) -> dict:
    totals = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "cost_display": 0.0}
    for name in _existing_iterations(out_dir):
        summary = _read_json(os.path.join(out_dir, name, "summary.json"))
        if isinstance(summary, dict) and isinstance(summary.get("usage"), dict):
            totals = _add_usage(totals, summary["usage"])
    return totals


def _prepare_loop(args: argparse.Namespace) -> tuple[dict | None, int | None]:
    repo = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    )
    src_py = os.path.join(repo, "src", "python")
    sys.path.insert(0, src_py)
    source_book = os.path.abspath(args.book)
    if not os.path.isdir(source_book):
        print(f"error: source book not found: {source_book}", file=sys.stderr)
        return None, 2
    out_dir = os.path.abspath(args.out)
    work_book = os.path.join(out_dir, "work", "books", os.path.basename(source_book.rstrip(os.sep)))
    os.environ["BOOK_ROOT"] = work_book
    from lib import _fsutil, _llm  # noqa: PLC0415
    _fsutil.ensure_dir(work_book)
    if not os.path.isdir(work_book):
        shutil.copytree(source_book, work_book)
    passed_marker = os.path.join(out_dir, "PASSED")
    if os.path.isfile(passed_marker):
        print(f"already passed: {passed_marker}")
        return None, 0
    chapter_file = os.path.basename(args.chapter)
    stem = os.path.splitext(chapter_file)[0]
    chapter_path = os.path.join(work_book, "manuscript", chapter_file)
    if not os.path.isfile(chapter_path):
        print(f"error: chapter not found in isolated book: {chapter_path}", file=sys.stderr)
        return None, 2
    rubric_path = os.path.join(repo, "docs", "managements", "benchmark-rubric.md")
    status_path = os.path.join(out_dir, "status.json")
    env = dict(os.environ)
    env["BOOK_ROOT"] = work_book
    existing = _existing_iterations(out_dir)
    feedback_path = os.path.join(out_dir, "feedback.txt")
    if not os.path.isfile(feedback_path) and existing:
        previous = _read_json(os.path.join(out_dir, existing[-1], "feedback-next.txt"))
        if isinstance(previous, dict) and previous.get("text"):
            _write_text(feedback_path, str(previous["text"]))
    return {
        "args": args,
        "repo": repo,
        "src_py": src_py,
        "out_dir": out_dir,
        "work_book": work_book,
        "chapter_file": chapter_file,
        "stem": stem,
        "chapter_path": chapter_path,
        "rubric": _fsutil.read_text(rubric_path),
        "status_path": status_path,
        "env": env,
        "author_script": os.path.join(src_py, "core", "author_chapter.py"),
        "packet_script": os.path.join(src_py, "audit", "review_packet.py"),
        "audit_dir": os.path.join(src_py, "audit"),
        "passed_marker": passed_marker,
        "feedback_path": feedback_path,
        "fsutil": _fsutil,
        "llm": _llm,
        "iteration": len(existing) + 1,
        "totals": _load_totals(out_dir),
        "progress": chapter_digest.load_progress(out_dir),
    }, None


def _budget_stop(ctx: dict, iteration: int) -> int | None:
    args = ctx["args"]
    totals = ctx["totals"]
    status_path = ctx["status_path"]
    if float(args.max_cost) > 0 and totals["cost_display"] >= float(args.max_cost):
        status = {
            "phase": "stopped-budget",
            "iteration": iteration - 1,
            "updated_at": _now(),
            "usage": totals,
        }
        _write_json(status_path, status)
        print(json.dumps(status, ensure_ascii=False))
        return 3
    if int(args.max_calls) > 0 and totals["calls"] >= int(args.max_calls):
        status = {
            "phase": "stopped-calls",
            "iteration": iteration - 1,
            "updated_at": _now(),
            "usage": totals,
        }
        _write_json(status_path, status)
        print(json.dumps(status, ensure_ascii=False))
        return 3
    return None


def _author_iteration(ctx: dict, iter_dir: str) -> dict:
    args = ctx["args"]
    cmd = [
        sys.executable,
        ctx["author_script"],
        "--chapter",
        ctx["chapter_file"],
        "--out",
        iter_dir,
        "--rounds",
        str(max(1, min(4, int(args.rounds)))),
        "--max-calls",
        "6",
        "--json",
    ]
    feedback_path = ctx["feedback_path"]
    if os.path.isfile(feedback_path) and os.path.getsize(feedback_path) > 0:
        cmd += ["--feedback", feedback_path]
    author_result = _run_step(cmd, dict(ctx["env"]), ctx["repo"], timeout=None)
    _write_text(
        os.path.join(iter_dir, "author.stdout.txt"),
        author_result.get("stdout") or "",
    )
    if author_result.get("stderr"):
        _write_text(
            os.path.join(iter_dir, "author.stderr.txt"),
            author_result["stderr"],
        )
    report_path = os.path.join(iter_dir, f"{ctx['stem']}.report.json")
    report = _read_json(report_path)
    report = report if isinstance(report, dict) else {}
    raw_usage = report.get("usage")
    author_usage: dict = dict(raw_usage) if isinstance(raw_usage, dict) else {}
    chapter_md = os.path.join(iter_dir, f"{ctx['stem']}.chapter.md")
    draft_path = os.path.join(iter_dir, f"{ctx['stem']}.draft.json")
    draft = _read_json(draft_path)
    if os.path.isfile(chapter_md):
        ctx["fsutil"].ensure_dir(ctx["chapter_path"])
        shutil.copyfile(chapter_md, ctx["chapter_path"])
    raw_validation = report.get("validation")
    validation: dict = dict(raw_validation) if isinstance(raw_validation, dict) else {}
    return {
        "report": report,
        "author_usage": author_usage,
        "chapter_md": chapter_md,
        "draft_path": draft_path,
        "draft": draft,
        "validation": validation,
    }


def _gate_iteration(ctx: dict, iter_dir: str) -> dict[str, dict]:
    gate_results: dict[str, dict] = {}
    for gate in GATES:
        gate_script = os.path.join(ctx["audit_dir"], f"{gate}.py")
        result = _run_step([sys.executable, gate_script], ctx["env"], ctx["repo"], timeout=None)
        _write_text(
            os.path.join(iter_dir, f"gate-{gate}.log"),
            (result.get("stdout") or "") + "\n" + (result.get("stderr") or ""),
        )
        gate_results[gate] = {
            "returncode": result.get("returncode"),
            "tail": _tail(result.get("stdout") or "", 12, 1200),
        }
    return gate_results


def _packet_iteration(ctx: dict, iter_dir: str, fallback_used: bool) -> tuple[str, str]:
    packet_path = os.path.join(iter_dir, "packet.md")
    manifest_path = os.path.join(iter_dir, "packet.manifest.json")
    if fallback_used:
        return packet_path, ""
    packet_result = _run_step(
        [sys.executable, ctx["packet_script"], "--chapter", ctx["chapter_file"]],
        ctx["env"],
        ctx["repo"],
        timeout=None,
    )
    if packet_result.get("returncode") == 0:
        _write_text(packet_path, packet_result.get("stdout") or "")
    manifest_result = _run_step(
        [sys.executable, ctx["packet_script"], "--chapter", ctx["chapter_file"], "--json"],
        ctx["env"],
        ctx["repo"],
        timeout=None,
    )
    if manifest_result.get("returncode") == 0:
        _write_text(manifest_path, manifest_result.get("stdout") or "")
    return packet_path, packet_result.get("stdout") or ""


def _review_iteration(
    ctx: dict, iter_dir: str, packet: str, fallback_used: bool
) -> tuple[list[dict], list[dict]]:
    reviews: list[dict] = []
    review_usage_rows: list[dict] = []
    if packet.strip():
        llm = ctx["llm"]
        for reviewer in (1, 2):
            cursor = llm.usage_cursor()
            prompt = _review_prompt(ctx["rubric"], packet, reviewer)
            try:
                reply = llm.complete(prompt, scenario="review")
            except Exception as exc:  # provider failure is logged as a defect, not a crash
                reply = f"review call failed: {exc}"
            review_usage_rows.extend(llm.usage_since(cursor))
            _write_text(
                os.path.join(iter_dir, "reviews", f"reviewer-{reviewer}.md"),
                reply,
            )
            scored = _score_review(reply)
            scored["reviewer"] = reviewer
            reviews.append(scored)
    else:
        reason = "skipped: author fell back" if fallback_used else "review packet unavailable"
        reviews = [{"reviewer": i, "parsed": False, "error": reason} for i in (1, 2)]
    return reviews, review_usage_rows


def _attempt_problems(report: dict) -> list[str]:
    attempt_problems: list[str] = []
    for attempt in report.get("attempts") or []:
        if not isinstance(attempt, dict):
            continue
        for problem in attempt.get("problems") or []:
            attempt_problems.append(f"author attempt round {attempt.get('round')}: {problem}")
    return attempt_problems


def _finish_passed(
    ctx: dict, iteration: int, iter_dir: str, scores: dict, gates_ok: dict, author: dict
) -> int:
    final_dir = os.path.join(ctx["out_dir"], "final")
    fsutil = ctx["fsutil"]
    fsutil.ensure_dir(os.path.join(final_dir, "placeholder"))
    chapter_md = author["chapter_md"]
    packet_path = os.path.join(iter_dir, "packet.md")
    if os.path.isfile(chapter_md):
        shutil.copyfile(chapter_md, os.path.join(final_dir, ctx["chapter_file"]))
    if os.path.isfile(packet_path):
        shutil.copyfile(packet_path, os.path.join(final_dir, "packet.md"))
    if os.path.isfile(os.path.join(iter_dir, "reviews", "scores.json")):
        shutil.copyfile(
            os.path.join(iter_dir, "reviews", "scores.json"),
            os.path.join(final_dir, "scores.json"),
        )
    _write_text(ctx["passed_marker"], f"passed at iteration {iteration}\n")
    status = {
        "phase": "passed",
        "iteration": iteration,
        "updated_at": _now(),
        "scores": scores,
        "gates": gates_ok,
        "usage": ctx["totals"],
        "final": final_dir,
    }
    _write_json(ctx["status_path"], status)
    print(json.dumps(status, ensure_ascii=False))
    return 0


def _stalled_score(
    ctx: dict, iteration: int, scores: dict, fallback_streak: int
) -> tuple[int, int]:
    progress = ctx.get("progress") or {}
    try:
        digest_paths = chapter_digest.write_digest(ctx, iteration, scores, progress)
    except Exception as exc:  # digest failure must not hide the stop reason
        digest_paths = {"error": str(exc)}
    status = {
        "phase": "stalled-score",
        "iteration": iteration,
        "updated_at": _now(),
        "scores": scores,
        "best_score": progress.get("best_score"),
        "best_iteration": progress.get("best_iteration"),
        "stall_streak": progress.get("stall_streak"),
        "digest": digest_paths,
        "usage": ctx["totals"],
        "reason": (
            "no blind-score improvement for consecutive iterations; "
            "triage defect_digest.md before resuming"
        ),
    }
    _write_json(ctx["status_path"], status)
    print(json.dumps(status, ensure_ascii=False))
    return 5, fallback_streak


def _stall_or_exhausted(
    ctx: dict, iteration: int, fallback_streak: int, scores: dict, last_scores: dict
) -> tuple[int | None, int]:
    args = ctx["args"]
    if int(args.stall_patience) > 0 and int(
        (ctx.get("progress") or {}).get("stall_streak") or 0
    ) >= int(args.stall_patience):
        return _stalled_score(ctx, iteration, scores, fallback_streak)
    if int(args.stall_fallbacks) > 0 and fallback_streak >= int(args.stall_fallbacks):
        status = {
            "phase": "stalled-validation",
            "iteration": iteration,
            "updated_at": _now(),
            "scores": scores,
            "usage": ctx["totals"],
            "reason": "author output rejected for consecutive iterations; fix validator/prompt before resuming",
        }
        _write_json(ctx["status_path"], status)
        print(json.dumps(status, ensure_ascii=False))
        return 4, fallback_streak
    if int(args.max_iterations) > 0 and iteration >= int(args.max_iterations):
        status = {
            "phase": "exhausted",
            "iteration": iteration,
            "updated_at": _now(),
            "scores": last_scores,
            "usage": ctx["totals"],
        }
        _write_json(ctx["status_path"], status)
        print(json.dumps(status, ensure_ascii=False))
        return 1, fallback_streak
    return None, fallback_streak


def _run_iteration(
    ctx: dict, iter_dir: str, last_scores: dict, fallback_streak: int
) -> tuple[int | None, int]:
    fsutil = ctx["fsutil"]
    fsutil.ensure_dir(os.path.join(iter_dir, "placeholder"))
    status = {
        "phase": "authoring",
        "iteration": ctx["iteration"],
        "updated_at": _now(),
        "out": ctx["out_dir"],
        "work_book": ctx["work_book"],
        "chapter": ctx["chapter_file"],
        "usage": ctx["totals"],
        "last_scores": last_scores,
    }
    _write_json(ctx["status_path"], status)
    author = _author_iteration(ctx, iter_dir)
    report = author["report"]
    validation = author["validation"]
    gate_results = _gate_iteration(ctx, iter_dir)
    status = {
        **status,
        "phase": "reviewing",
        "updated_at": _now(),
        "validation": validation,
        "gates": {key: value.get("returncode") for key, value in gate_results.items()},
    }
    _write_json(ctx["status_path"], status)
    fallback_used = bool(report.get("fallback_used")) or report.get("status") == "fallback"
    packet_path, packet = _packet_iteration(ctx, iter_dir, fallback_used)
    reviews, review_usage_rows = _review_iteration(ctx, iter_dir, packet, fallback_used)
    scores = _summarise_scores(reviews)
    review_usage = _usage_from_rows(review_usage_rows)
    iter_usage = _add_usage(author["author_usage"], review_usage)
    ctx["totals"] = _add_usage(ctx["totals"], iter_usage)
    _write_json(
        os.path.join(iter_dir, "reviews", "scores.json"),
        {"scores": scores, "reviews": reviews, "usage": iter_usage},
    )
    outcome = {
        "author": author,
        "report": report,
        "validation": validation,
        "gate_results": gate_results,
        "packet_path": packet_path,
        "reviews": reviews,
        "scores": scores,
        "iter_usage": iter_usage,
        "fallback_used": fallback_used,
    }
    return _conclude_iteration(ctx, iter_dir, fallback_streak, outcome)


def _write_iteration_feedback(
    ctx: dict,
    iter_dir: str,
    report: dict,
    validation: dict,
    gate_results: dict,
    reviews: list[dict],
    draft: object,
    scores: dict,
    fallback_used: bool,
) -> None:
    validation_for_feedback = dict(validation)
    if fallback_used:
        attempt_problems = _attempt_problems(report)
        if attempt_problems:
            validation_for_feedback["ok"] = False
            validation_for_feedback["problems"] = list(validation.get("problems") or []) + [
                "LLM draft was rejected and fallback was used:",
                *attempt_problems,
            ]
    next_feedback = _feedback_text(validation_for_feedback, gate_results, reviews, draft, scores)
    _write_json(os.path.join(iter_dir, "feedback-next.txt"), {"text": next_feedback})
    _write_text(ctx["feedback_path"], next_feedback)


def _write_iteration_summary(ctx: dict, iter_dir: str, outcome: dict, passed: bool) -> None:
    author = outcome["author"]
    iteration = ctx["iteration"]
    summary = {
        "iteration": iteration,
        "finished_at": _now(),
        "chapter": ctx["chapter_file"],
        "passed": passed,
        "author_status": outcome["report"].get("status"),
        "validation": outcome["validation"],
        "gates": outcome["gate_results"],
        "scores": outcome["scores"],
        "reviews": outcome["reviews"],
        "usage": outcome["iter_usage"],
        "totals": ctx["totals"],
        "outputs": {
            "draft": author["draft_path"],
            "chapter": author["chapter_md"],
            "packet": outcome["packet_path"],
            "manifest": os.path.join(iter_dir, "packet.manifest.json"),
            "reviews": os.path.join(iter_dir, "reviews"),
        },
    }
    _write_json(os.path.join(iter_dir, "summary.json"), summary)


def _conclude_iteration(
    ctx: dict, iter_dir: str, fallback_streak: int, outcome: dict
) -> tuple[int | None, int]:
    validation = outcome["validation"]
    gate_results = outcome["gate_results"]
    fallback_used = outcome["fallback_used"]
    scores = outcome["scores"]
    iteration = ctx["iteration"]
    gates_ok = all(result.get("returncode") == 0 for result in gate_results.values())
    passed = (
        gates_ok and bool(validation.get("ok")) and bool(scores.get("passed")) and not fallback_used
    )
    _write_iteration_feedback(
        ctx,
        iter_dir,
        outcome["report"],
        validation,
        gate_results,
        outcome["reviews"],
        outcome["author"]["draft"],
        scores,
        fallback_used,
    )
    _write_iteration_summary(ctx, iter_dir, outcome, passed)
    gates_ok_map = {key: value.get("returncode") for key, value in gate_results.items()}
    if passed:
        return (
            _finish_passed(ctx, iteration, iter_dir, scores, gates_ok_map, outcome["author"]),
            fallback_streak,
        )
    progress = chapter_digest.update_progress(ctx.get("progress") or {}, iteration, scores)
    ctx["progress"] = progress
    status = {
        "phase": "revise",
        "iteration": iteration,
        "updated_at": _now(),
        "out": ctx["out_dir"],
        "work_book": ctx["work_book"],
        "chapter": ctx["chapter_file"],
        "validation": validation,
        "gates": gates_ok_map,
        "scores": scores,
        "best_score": progress.get("best_score"),
        "best_iteration": progress.get("best_iteration"),
        "stall_streak": progress.get("stall_streak"),
        "usage": ctx["totals"],
        "last_scores": ctx.get("last_scores", {}),
    }
    _write_json(ctx["status_path"], status)
    ctx["last_scores"] = scores
    fallback_streak = fallback_streak + 1 if fallback_used else 0
    rc, fallback_streak = _stall_or_exhausted(ctx, iteration, fallback_streak, scores, scores)
    return rc, fallback_streak


def main(argv: list[str] | None = None) -> int:
    ctx, early = _prepare_loop(_parse_args(argv))
    if early is not None:
        return early
    assert ctx is not None
    progress = ctx.get("progress") or {}
    patience = int(ctx["args"].stall_patience)
    if patience > 0 and int(progress.get("stall_streak") or 0) >= patience:
        return _stalled_score(
            ctx,
            int(progress.get("last_iteration") or max(1, ctx["iteration"] - 1)),
            progress.get("last_scores") or {},
            0,
        )[0]
    last_scores: dict = progress.get("last_scores") or {}
    fallback_streak = 0
    while True:
        iteration = ctx["iteration"]
        stopped = _budget_stop(ctx, iteration)
        if stopped is not None:
            return stopped
        iter_dir = os.path.join(ctx["out_dir"], f"iter-{iteration:02d}")
        rc, fallback_streak = _run_iteration(ctx, iter_dir, last_scores, fallback_streak)
        if rc is not None:
            return rc
        if ctx.get("last_scores"):
            last_scores = ctx["last_scores"]
        ctx["iteration"] = iteration + 1


if __name__ == "__main__":
    sys.exit(main())
