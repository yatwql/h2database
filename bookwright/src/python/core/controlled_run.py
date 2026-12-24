#!/usr/bin/env python3
"""One controlled single-chapter batch: offline gate, scoped run, gates, packet, ledger.

The batch is generic: the book comes from `--book` (or the active book), the target
chapter from `--chapter`, and the budget from `llm_settings.json` / `--budget`. It runs
the paid gate offline first, so a refusal or an exhausted budget exits without any
provider call. Only after the gate allows the run does it launch the chapter-scoped
`analyze-llm` through `core/book_benchmark.py`, then check the 12 benchmark gates,
render the self-contained review packet, and write `report.json` plus an append-only
`ledger.jsonl` under `data/tmp/controlled-runs/`.

For a long run, start it detached and read the result once:

  python core/run_long.py start controlled-<label> -- python src/python/core/controlled_run.py --book <书> --chapter <章>
  python core/run_long.py status controlled-<label>

Usage:
  python core/controlled_run.py --book <book-root> --chapter <chapter-file>
  python core/controlled_run.py --book <book-root> --chapter <chapter-file> --budget budget.json --json

Exit codes: 0 controlled run and 12/12 gates passed, 1 refused or failed (report written),
2 usage/environment error (nothing written).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _gateclient, _runscope
from lib._version import TOOL_VERSION

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAID_GATE = os.path.join(PY_ROOT, "audit", "paid_gate.py")
BENCHMARK = os.path.join(PY_ROOT, "core", "book_benchmark.py")
REVIEW_PACKET = os.path.join(PY_ROOT, "audit", "review_packet.py")
CHILD_TIMEOUT_S = 3600
EXPECTED_GATES = 12
TAIL_CHARS = 400
ACCEPTANCE_KEYS = (
    "zero_rejected_drafts",
    "gates_12_of_12",
    "scope_clean",
    "review_packet_complete",
    "zero_refusals",
)


def _slug(root: str) -> str:
    return os.path.basename(root.rstrip(os.sep)) or "book"


def _default_out_dir(slug: str, chapter: str) -> str:
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    stem = f"{slug}-{os.path.splitext(os.path.basename(chapter))[0]}-{stamp}"
    base = os.path.join(_config.checkout_root(), "data", "tmp", "controlled-runs")
    candidate = os.path.join(base, stem)
    index = 2
    while os.path.exists(candidate):
        candidate = os.path.join(base, f"{stem}-{index}")
        index += 1
    return candidate


def _child_env(
    root: str,
    chapter: str,
    budget: str = "",
    ledger: str = "",
    *,
    controlled: bool = True,
) -> dict[str, str]:
    env = dict(os.environ)
    env["BOOK_ROOT"] = os.path.abspath(root)
    env["BOOK_LOG_DIR"] = os.path.join(os.path.abspath(root), "logs")
    env.update(
        _runscope.env_for(
            chapter=chapter,
            budget=budget,
            ledger=ledger,
            controlled_run=controlled,
        )
    )
    return env


def _run(command: list[str], env: dict[str, str], cwd: str) -> tuple[int | None, str, str, float]:
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            env=env,
            cwd=cwd,
            timeout=CHILD_TIMEOUT_S,
            check=False,
        )
        return (
            completed.returncode,
            completed.stdout,
            completed.stderr,
            round(time.perf_counter() - started, 3),
        )
    except subprocess.TimeoutExpired:
        return (
            None,
            "",
            f"timeout after {CHILD_TIMEOUT_S}s",
            round(time.perf_counter() - started, 3),
        )
    except OSError as exc:  # pragma: no cover - interpreter missing
        return None, "", str(exc), round(time.perf_counter() - started, 3)


def _tail(stdout: str, stderr: str) -> str:
    lines = [line.strip() for line in (stderr or stdout).splitlines() if line.strip()]
    return lines[-1][:TAIL_CHARS] if lines else ""


def _parse_json(text: str) -> dict | None:
    try:
        payload = json.loads(text)
    except ValueError:
        return None
    return payload if isinstance(payload, dict) else None


def _write_json(path: str, payload: dict) -> None:
    _fsutil.ensure_dir(path)
    _fsutil.write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def _ledger_row(kind: str, chapter: str, **extra: object) -> dict:
    return {
        "at": _runscope.utcnow(),
        "kind": kind,
        "scope": "chapter",
        "chapter": os.path.basename(chapter),
        **extra,
    }


def _offline_gate(
    root: str, chapter: str, args, ledger_path: str
) -> tuple[dict, int | None, float]:
    command = [
        sys.executable,
        PAID_GATE,
        "--json",
        "--round",
        str(args.round),
        "--chapter",
        chapter,
        "--ledger",
        ledger_path,
    ]
    if args.prior:
        command += ["--prior", os.path.abspath(args.prior)]
    if args.budget:
        command += ["--budget", os.path.abspath(args.budget)]
    env = _child_env(root, chapter, args.budget, ledger_path, controlled=False)
    code, out, err, seconds = _run(command, env, root)
    decision = _parse_json(out)
    if decision is None:
        decision = {
            "allowed": False,
            "missing": [f"paid gate unavailable (exit {code}): {_tail(out, err) or 'no output'}"],
        }
    return decision, code, seconds


def _gate_summary(report: dict | None) -> dict:
    gates = (report or {}).get("gates") or {}
    results = {str(name): gate.get("ok") for name, gate in gates.items() if isinstance(gate, dict)}
    passed = sum(1 for value in results.values() if value is True)
    return {
        "expected": EXPECTED_GATES,
        "total": len(results),
        "passed": passed,
        "all_ok": len(results) == EXPECTED_GATES and passed == EXPECTED_GATES,
        "results": results,
    }


def _review_packet(
    root: str, chapter: str, packet_path: str, manifest_path: str, ledger_path: str
) -> dict:
    env = _child_env(root, chapter, ledger=ledger_path, controlled=False)
    command = [sys.executable, REVIEW_PACKET, "--chapter", chapter]
    code, out, err, seconds = _run(command, env, root)
    manifest_code, manifest_out, manifest_err, _ = _run([*command, "--json"], env, root)
    manifest = _parse_json(manifest_out) or {}
    detail = {
        "path": packet_path,
        "manifest_path": manifest_path,
        "chapter": chapter,
        "exit_code": code,
        "seconds": seconds,
        "ok": code == 0 and bool(out.strip()),
    }
    if detail["ok"]:
        _fsutil.ensure_dir(packet_path)
        _fsutil.write_text(packet_path, out)
        payload = out.encode("utf-8")
        detail["bytes"] = len(payload)
        detail["sha256"] = hashlib.sha256(payload).hexdigest()
    else:
        detail["error"] = _tail(out, err) or f"exit {code}"
    if manifest_code == 0 and manifest:
        _write_json(manifest_path, manifest)
        detail["manifest_inputs"] = len(manifest.get("inputs") or [])
    else:
        detail["manifest_error"] = _tail(manifest_out, manifest_err) or f"exit {manifest_code}"
    return detail


def _record_gates(ledger_path: str, chapter: str, report: dict | None, summary: dict) -> None:
    gates = (report or {}).get("gates") or {}
    for name, ok in summary["results"].items():
        gate = gates.get(name) if isinstance(gates, dict) else {}
        _runscope.append_row(
            _ledger_row(
                "gate",
                chapter,
                name=name,
                ok=ok,
                summary=str((gate or {}).get("summary") or "")[:200],
            ),
            ledger_path,
        )


def _budget_policy(args) -> tuple[bool, dict]:
    """Budget ceilings must be set before a paid batch can start."""
    try:
        budget = _runscope.load_budget(getattr(args, "budget", ""))
    except ValueError as exc:
        return False, {"ok": False, "problems": [str(exc)]}
    limits = {key: budget.get(key) for key in ("max_calls", "max_tokens", "max_cost")}
    problems: list[str] = []
    if not budget.get("configured"):
        problems.append("no budget configured; pass --budget or set llm_settings [budget]")
    elif all(value is None for value in limits.values()):
        problems.append("budget sets no ceiling (max_calls/max_tokens/max_cost)")
    return not problems, {
        "ok": not problems,
        "source": budget.get("source"),
        "limits": limits,
        "problems": problems,
    }


def _packet_complete(path: str) -> bool:
    """A review packet is complete when it exists and has no truncation marker."""
    if not os.path.isfile(path):
        return False
    try:
        text = _fsutil.read_text(path)
    except (OSError, _errors.ToolError):
        return False
    return "已达 --max-bytes" not in text and "其余文件未纳入" not in text


def acceptance_summary(
    ledger_summary: dict,
    gate_summary: dict,
    scope_violations: list[str],
    packet_ok: bool,
) -> dict:
    """The five acceptance criteria a controlled slice must satisfy."""
    return {
        "zero_rejected_drafts": int(ledger_summary.get("rejected_drafts") or 0) == 0,
        "gates_12_of_12": bool(gate_summary.get("all_ok")),
        "scope_clean": not scope_violations,
        "review_packet_complete": bool(packet_ok),
        "zero_refusals": int(ledger_summary.get("refusals") or 0) == 0,
    }


def acceptance_failures(acceptance: dict, ledger_summary: dict, gate_summary: dict) -> list[str]:
    """Human-readable failures for every unsatisfied acceptance criterion."""
    failures: list[str] = []
    if not acceptance.get("zero_rejected_drafts"):
        failures.append(
            f"rejected drafts: {ledger_summary.get('rejected_drafts')} (must be 0 for a slice)"
        )
    if not acceptance.get("gates_12_of_12"):
        failures.append(
            f"benchmark gates {gate_summary.get('passed')}/{gate_summary.get('expected')} passed"
        )
    if not acceptance.get("scope_clean"):
        failures.append("chapter scope changed non-target chapter")
    if not acceptance.get("review_packet_complete"):
        failures.append("review packet is missing or truncated")
    if not acceptance.get("zero_refusals"):
        failures.append(
            f"controlled run had {ledger_summary.get('refusals')} budget/scope refusals"
        )
    return failures


def _run_batch(root: str, chapter: str, args, out_dir: str) -> tuple[int, dict]:
    started = time.perf_counter()
    report_path = os.path.join(out_dir, "report.json")
    ledger_path = os.path.join(out_dir, "ledger.jsonl")
    benchmark_path = os.path.join(out_dir, "benchmark.json")
    packet_path = os.path.join(out_dir, "review-packet.md")
    manifest_path = os.path.join(out_dir, "review-packet.manifest.json")
    failures: list[str] = []

    decision, gate_code, gate_seconds = _offline_gate(root, chapter, args, ledger_path)
    allowed = bool(decision.get("allowed"))
    _runscope.append_row(
        _ledger_row(
            "offline_gate",
            chapter,
            allowed=allowed,
            exit_code=gate_code,
            missing=list(decision.get("missing") or []),
            seconds=gate_seconds,
        ),
        ledger_path,
    )
    report: dict = {
        "schema": 1,
        "generated_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "tool_version": TOOL_VERSION,
        "scope": {"mode": "chapter", "chapter": chapter, "allowed_chapters": [chapter]},
        "book": {"slug": _slug(root), "root": root},
        "chapter": chapter,
        "stage": "offline_gate",
        "offline_gate": {
            "allowed": allowed,
            "exit_code": gate_code,
            "seconds": gate_seconds,
            "decision": decision,
        },
        "run": None,
        "gates": _gate_summary(None),
        "review_packet": None,
        "budget_policy": None,
        "acceptance": None,
        "failures": failures,
    }
    if not allowed:
        failures.extend(str(item) for item in (decision.get("missing") or ["offline gate refused"]))
        report.update(
            {
                "stage": "offline_gate",
                "outcome": "refused",
                "duration_s": round(time.perf_counter() - started, 3),
            }
        )
        report["ledger"] = {
            "path": ledger_path,
            **_runscope.summarize(_runscope.read_ledger(ledger_path)),
        }
        report["paid_calls"] = report["ledger"]["calls"]
        _write_json(report_path, report)
        report["report_path"] = report_path
        return 1, report

    budget_ok, budget_policy = _budget_policy(args)
    report["budget_policy"] = budget_policy
    if not budget_ok:
        failures.extend(budget_policy.get("problems") or ["budget required"])
        report.update(
            {
                "stage": "budget",
                "outcome": "refused",
                "duration_s": round(time.perf_counter() - started, 3),
            }
        )
        report["ledger"] = {
            "path": ledger_path,
            **_runscope.summarize(_runscope.read_ledger(ledger_path)),
        }
        report["paid_calls"] = report["ledger"]["calls"]
        _write_json(report_path, report)
        report["report_path"] = report_path
        return 1, report

    command = [
        sys.executable,
        BENCHMARK,
        "--book",
        root,
        "--chapter",
        chapter,
        "--generate",
        "llm",
        "--allow-write",
        "--round",
        str(args.round),
        "--out",
        benchmark_path,
        "--ledger",
        ledger_path,
    ]
    if args.prior:
        command += ["--prior", os.path.abspath(args.prior)]
    if args.budget:
        command += ["--budget", os.path.abspath(args.budget)]
    if args.gate_timeout and args.gate_timeout > 0:
        command += ["--gate-timeout", str(args.gate_timeout)]
    env = _child_env(root, chapter, args.budget, ledger_path)
    run_code, run_out, run_err, run_seconds = _run(command, env, root)
    benchmark = None
    if os.path.isfile(benchmark_path):
        try:
            benchmark = _parse_json(_fsutil.read_text(benchmark_path))
        except OSError:
            benchmark = None
    benchmark_failures = list((benchmark or {}).get("failures") or [])
    report["run"] = {
        "exit_code": run_code,
        "seconds": run_seconds,
        "report_path": benchmark_path if os.path.isfile(benchmark_path) else None,
        "outcome": (benchmark or {}).get("outcome"),
        "failures": benchmark_failures[:10],
        "summary": _tail(run_out, run_err),
    }
    if run_code != 0 or benchmark is None:
        failures.append(
            f"benchmark exit {run_code}: {_tail(run_out, run_err) or 'no benchmark report'}"
        )
    report["scope"] = (benchmark or {}).get("scope") or report["scope"]
    gate_summary = _gate_summary(benchmark)
    report["gates"] = gate_summary
    _record_gates(ledger_path, chapter, benchmark, gate_summary)
    report["stage"] = "gates"
    if not gate_summary["all_ok"]:
        failures.append(
            f"benchmark gates {gate_summary['passed']}/{gate_summary['expected']} passed"
        )
    for name in (report["scope"] or {}).get("scope_violations") or []:
        failures.append(f"chapter scope changed non-target chapter: {name}")

    if benchmark is not None:
        report["review_packet"] = _review_packet(
            root, chapter, packet_path, manifest_path, ledger_path
        )
        if not report["review_packet"].get("ok"):
            failures.append(f"review packet failed: {report['review_packet'].get('error')}")
    report["stage"] = "complete"
    ledger_summary = _runscope.summarize(_runscope.read_ledger(ledger_path))
    if ledger_summary["failures"]:
        failures.append(
            "controlled LLM failures: "
            + "; ".join(str(item.get("error") or "") for item in ledger_summary["failures"][:3])
        )
    report["ledger"] = {**ledger_summary, "path": ledger_path}
    report["paid_calls"] = ledger_summary["calls"]
    scope_violations = list((report["scope"] or {}).get("scope_violations") or [])
    packet = report.get("review_packet") or {}
    packet_ok = bool(packet.get("ok")) and _packet_complete(packet_path)
    acceptance = acceptance_summary(ledger_summary, gate_summary, scope_violations, packet_ok)
    report["acceptance"] = acceptance
    failures.extend(acceptance_failures(acceptance, ledger_summary, gate_summary))
    report["failures"] = failures
    report["outcome"] = "ok" if all(acceptance.values()) and not failures else "failed"
    report["duration_s"] = round(time.perf_counter() - started, 3)
    _write_json(report_path, report)
    report["report_path"] = report_path
    return (0 if report["outcome"] == "ok" else 1), report


def _print_verdict(report: dict) -> None:
    if report["outcome"] == "ok":
        gates = report["gates"]
        ledger = report["ledger"]
        cost = f"{ledger.get('cost', 0.0)} {ledger.get('currency') or ''}".strip()
        print(
            f"✅ 受控单章运行完成：{report['chapter']} · 门禁 {gates['passed']}/{gates['expected']} · "
            f"调用 {ledger.get('calls', 0)} · {ledger.get('tokens', 0)} token · {cost} · "
            f"耗时 {report.get('duration_s')}s · 报告 {report.get('report_path')}"
        )
        return
    prefix = "被离线闸门拒绝（零调用）" if report["outcome"] == "refused" else "失败"
    detail = report["failures"][0] if report.get("failures") else "unknown"
    print(f"❌ 受控单章运行{prefix}：{detail} · 报告 {report.get('report_path')}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 passed, 1 refused or failed, 2 usage error",
    )
    parser.add_argument("--book", default="", help="book root (default: active book)")
    parser.add_argument("--chapter", required=True, help="chapter file name to run and review")
    parser.add_argument("--round", type=int, choices=(1, 2), default=1, help="paid run round")
    parser.add_argument("--prior", default="", help="round-1 report for round 2")
    parser.add_argument("--budget", default="", help="budget JSON (default: llm_settings budget)")
    parser.add_argument("--out-dir", default="", help="report/ledger folder (default data/tmp/...)")
    parser.add_argument(
        "--gate-timeout", type=float, default=0.0, help="seconds per benchmark gate"
    )
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    root = os.path.abspath(args.book) if args.book else _config.resolve_book_root(None)
    if not os.path.isdir(root):
        raise _errors.ToolError(f"error: book root not found: {args.book or root}", 2)
    if not _config.config_file_of(root):
        raise _errors.ToolError(f"error: not a book (missing book.toml under {root})", 2)
    try:
        cfg = _config.Config(root)
    except _config.ConfigError as exc:
        raise _errors.ToolError(f"error: cannot load book config: {exc}", 2) from exc
    chapter = _gateclient.chapter_name(cfg, args.chapter)
    if not chapter:
        raise _errors.ToolError("error: --chapter is required", 2)
    out_dir = (
        os.path.abspath(args.out_dir) if args.out_dir else _default_out_dir(_slug(root), chapter)
    )
    try:
        _fsutil.ensure_dir(os.path.join(out_dir, "report.json"))
    except (_errors.ToolError, OSError) as exc:
        raise _errors.ToolError(f"error: cannot create {out_dir}: {exc}", 2) from exc
    code, report = _run_batch(root, chapter, args, out_dir)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_verdict(report)
    return code


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
