#!/usr/bin/env python3
"""Run the repeatable book-quality benchmark and write one structured JSON report.

The benchmark measures one book the same way twice: optional preparation (scaffold
from a source tree, rebuild from packaged defaults, template sync, deterministic or
LLM ingest), then the existing content gates, manuscript readings, LLM usage and
timings. Every number comes from an existing owner in the toolchain; this module only
orchestrates and aggregates, and names no book, repository or language vocabulary.

Preparation is opt-in; existing books need ``--allow-write``. Default report is ignored `data/tmp/benchmarks/`.

Usage: see README; exit 0 report+all gates passed, 1 failures/no manuscript, 2 usage/missing target.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _gateclient, _sourceclass, metrics
from lib._benchcoverage import coverage_summary as _coverage_summary
from lib._version import TOOL_VERSION

from core import scaffold

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(PY_ROOT, "app", "cli.py")
GATE_TIMEOUT_S = 120
PREPARE_TIMEOUT_S = 900
FINDING_LIMIT = 20
TAIL_LIMIT = 8
GATE_SPECS = (
    ("crossrefs", "audit/crossrefs.py", ()),
    ("figure_facts", "audit/figure_facts.py", ("--json",)),
    ("diagrams", "audit/diagrams.py", ("--json",)),
    ("placeholders", "audit/placeholders.py", ("--json",)),
    ("baselines", "manuscript/baselines.py", ("--check",)),
    ("config_schema", "audit/config_schema.py", ("--json",)),
    ("style_schema", "audit/style_schema.py", ("--json",)),
    ("book_score", "audit/book_score.py", ("--json",)),
    ("source_coverage", "audit/source_coverage.py", ("--json",)),
    ("source_refs", "audit/source_refs.py", ("--json",)),
    ("book_consistency", "audit/book_consistency.py", ("--json",)),
)
TEXT_GATES = frozenset({"crossrefs", "baselines"})


def _int(value: object) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0


def _float(value: object) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0


def _dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def _display_path(path: str) -> str:
    try:
        rel = os.path.relpath(path, _config.checkout_root())
    except ValueError:  # pragma: no cover - different drive on Windows
        return path
    return rel.replace(os.sep, "/") if not rel.startswith("..") else path


def _book_path(cfg, path: str) -> str:
    try:
        return os.path.relpath(path, cfg.root).replace(os.sep, "/")
    except ValueError:  # pragma: no cover - different drive on Windows
        return path


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1][:300] if lines else ""


def _tail_lines(text: str, limit: int = TAIL_LIMIT) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-limit:]


def _child_env(book_root: str) -> dict[str, str]:
    env = dict(os.environ)
    env["BOOK_ROOT"] = os.path.abspath(book_root)
    env["BOOK_LOG_DIR"] = os.path.join(book_root, "tmp", "benchmark-logs")
    return env


def _run_process(
    command: list[str], book_root: str, *, timeout_s: float
) -> tuple[int | None, str, str, float]:
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            env=_child_env(book_root),
            timeout=timeout_s,
            check=False,
        )
        return (
            completed.returncode,
            completed.stdout,
            completed.stderr,
            time.perf_counter() - started,
        )
    except subprocess.TimeoutExpired:
        return None, "", f"timeout after {timeout_s}s", time.perf_counter() - started
    except OSError as exc:  # pragma: no cover - interpreter missing
        return None, "", str(exc), time.perf_counter() - started


def _unique_path(folder: str, stem: str) -> str:
    candidate = os.path.join(folder, stem)
    index = 2
    while os.path.exists(candidate):
        candidate = os.path.join(folder, f"{stem}-{index}")
        index += 1
    return candidate


def _slug_for(source: str) -> str:
    base = os.path.basename(os.path.normpath(source)).lower()
    slug = re.sub(r"[^a-z0-9_-]+", "-", base).strip("-")
    return slug or "book"


def _source_suffixes() -> dict[str, str]:
    try:
        payload = json.loads(_fsutil.read_text(_config.default_path("base.json")))
    except (OSError, ValueError, _errors.ToolError):
        return {}
    suffixes = (payload.get("sources") or {}).get("suffixes") or {}
    return {str(suffix): str(language) for language, suffix in suffixes.items() if suffix}


def detect_languages(source: str) -> list[str]:
    """Source languages with files under ``source``, largest file count first."""
    by_suffix = _source_suffixes()
    counts: collections.Counter[str] = collections.Counter()
    for _base, dirs, files in os.walk(source):
        dirs[:] = sorted(d for d in dirs if not _sourceclass.is_artifact_dir(d))
        for name in files:
            language = by_suffix.get(os.path.splitext(name)[1])
            if language:
                counts[language] += 1
    return [
        language
        for language, _count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]


def _languages(explicit: str, source: str) -> list[str]:
    if explicit:
        return [item.strip() for item in explicit.split(",") if item.strip()]
    return detect_languages(source)[:1]


def _gate_timeout_s() -> float:
    """Per-gate limit from `[toolchain] step_timeout_s`, else the module default."""
    try:
        value = float(_config.THRESHOLDS.get("step_timeout_s", GATE_TIMEOUT_S))
    except (TypeError, ValueError):
        return float(GATE_TIMEOUT_S)
    return value if value > 0 else float(GATE_TIMEOUT_S)


def _scaffold_book(args) -> tuple[str, dict]:
    source = os.path.abspath(args.source)
    if not os.path.isdir(source):
        raise _errors.ToolError(f"error: source tree not found: {args.source}", 2)
    work_root = (
        os.path.abspath(args.work_root)
        if args.work_root
        else os.path.join(_config.checkout_root(), "books")
    )
    try:
        os.makedirs(work_root, exist_ok=True)
    except OSError as exc:
        raise _errors.ToolError(f"error: cannot create work root {work_root}: {exc}", 2) from exc
    slug = args.slug or _slug_for(source)
    target = _unique_path(work_root, slug)
    languages = _languages(args.language, source)
    if not languages:
        raise _errors.ToolError("error: cannot detect a source language; pass --language <name>", 2)
    title = args.title or os.path.basename(source) or slug
    started = time.perf_counter()
    created = scaffold.scaffold(target, title, "zh", False, languages[0])
    try:
        scaffold.set_source(target, source)
        scaffold.set_languages(target, languages)
        if getattr(args, "package_prefix", ""):
            scaffold.set_package_prefix(target, args.package_prefix)
    except Exception:
        shutil.rmtree(target, ignore_errors=True)
        raise
    if not _config.config_file_of(target):
        try:
            shutil.rmtree(target)
        except OSError:
            pass
        raise _errors.ToolError(
            f"error: target {target} is not a book container the scaffold can use", 2
        )
    detail = {
        "step": "scaffold",
        "ok": True,
        "exit_code": 0,
        "seconds": round(time.perf_counter() - started, 3),
        "summary": f"created {len(created)} file(s) under {_display_path(target)}",
        "package_prefix": getattr(args, "package_prefix", "") or "",
    }
    return target, detail


def _prep_step(name: str, command: list[str], book_root: str) -> dict:
    code, out, err, seconds = _run_process(command, book_root, timeout_s=PREPARE_TIMEOUT_S)
    ok = code == 0
    summary = _last_line(out) or _last_line(err) or ("ok" if ok else f"exit {code}")
    return {
        "step": name,
        "ok": ok,
        "exit_code": code,
        "seconds": round(seconds, 3),
        "summary": summary,
    }


def _set_ingest_prose(root: str, enabled: bool) -> bool | None:
    """Set `[llm].ingest_prose` in the book config; return the previous value."""
    path = _config.Config(root).book_toml
    text = _fsutil.read_text(path)
    lines = text.splitlines()
    section = ""
    previous: bool | None = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped
            continue
        if section != "[llm]" or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        if key.strip() != "ingest_prose":
            continue
        previous = value.strip().lower() == "true"
        if previous != enabled:
            lines[index] = f"ingest_prose = {'true' if enabled else 'false'}"
            _fsutil.write_text(path, "\n".join(lines) + ("\n" if text.endswith("\n") else ""))
        break
    return previous


def _prepare(args, root: str, steps: list[dict]) -> None:
    if args.rebuild:
        steps.append(
            _prep_step(
                "rebuild",
                [sys.executable, CLI, "rebuild-book", "--book", root, "--force"],
                root,
            )
        )
    if args.sync_templates:
        steps.append(
            _prep_step(
                "sync-templates",
                [sys.executable, CLI, "sync-templates", "--book", root],
                root,
            )
        )
    if args.generate == "deterministic":
        # `analyze` passes `--no-llm` to its chapter child; toggling the book key as well
        # keeps a scaffolded book with ingest_prose=true from ever being a model call.
        previous = _set_ingest_prose(root, False)
        try:
            command = [sys.executable, CLI, "analyze", "--book", root, "--force"]
            step = _prep_step("analyze-deterministic", command, root)
        finally:
            if previous is not None:
                _set_ingest_prose(root, previous)
        step["prose_llm"] = "disabled"
        steps.append(step)
    elif args.generate == "llm":
        steps.append(
            _prep_step(
                "analyze-llm",
                [sys.executable, CLI, "analyze-llm", "--book", root, "--force"],
                root,
            )
        )


_read_jsonl = _gateclient.read_jsonl


def _llm_metrics(cfg) -> dict:
    state = cfg.state_dir()
    usage_path = os.path.join(state, "llm-usage.jsonl")
    rows, invalid = _read_jsonl(usage_path)
    ledger_rows, ledger_invalid = _read_jsonl(os.path.join(state, "llm-ledger.jsonl"))
    prompt = sum(_int(row.get("prompt_tokens")) for row in rows)
    completion = sum(_int(row.get("completion_tokens")) for row in rows)
    costs: dict[str, float] = collections.defaultdict(float)
    currencies: list[str] = []
    for row in rows:
        currency = str(row.get("display_currency") or row.get("currency") or "USD")
        amount = row.get("cost_display")
        if amount is None:
            amount = row.get("cost")
        costs[currency] += _float(amount)
        currencies.append(currency)
    primary = currencies[-1] if currencies else None
    rejected_rows = [row for row in ledger_rows if row.get("accepted") is False]
    review_tasks = {"review", "review_technical", "review_structure"}
    rejected_drafts = sum(1 for row in rejected_rows if str(row.get("task") or "") not in review_tasks)
    rejected_reviews = len(rejected_rows) - rejected_drafts
    return {
        "available": os.path.isfile(usage_path),
        "usage_path": _book_path(cfg, usage_path),
        "rows": len(rows),
        "ledger_rows": len(ledger_rows),
        "rejected": len(rejected_rows),
        "rejected_drafts": rejected_drafts,
        "rejected_reviews": rejected_reviews,
        "invalid_rows": invalid + ledger_invalid,
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "tokens": prompt + completion,
        "cost": round(costs.get(primary, 0.0), 6) if primary else 0.0,
        "currency": primary,
        "cost_by_currency": {key: round(value, 6) for key, value in sorted(costs.items())},
        "scenarios": dict(
            sorted(collections.Counter(str(r.get("scenario") or "") for r in rows).items())
        ),
        "models": dict(
            sorted(collections.Counter(str(r.get("model") or "") for r in rows).items())
        ),
    }


def _longform_metrics(cfg) -> dict:
    path = os.path.join(cfg.state_dir(), "longform-report.json")
    if not os.path.isfile(path):
        return {"available": False, "path": _book_path(cfg, path), "counts": {}, "ok": None}
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (OSError, ValueError) as exc:
        return {
            "available": True,
            "path": _book_path(cfg, path),
            "counts": {},
            "ok": False,
            "error": str(exc),
        }
    counts = payload.get("counts") if isinstance(payload, dict) else {}
    if not isinstance(counts, dict):
        counts = {}
    errors = payload.get("errors") if isinstance(payload, dict) else []
    error_rows = [str(item) for item in errors[:FINDING_LIMIT]] if isinstance(errors, list) else []
    ok = _int(counts.get("errors", len(error_rows))) == 0
    return {
        "available": True,
        "path": _book_path(cfg, path),
        "counts": {
            key: _int(value)
            for key, value in sorted(counts.items())
            if isinstance(value, (int, float))
        },
        "findings_count": _int(counts.get("findings", 0)),
        "errors": error_rows,
        "ok": ok,
    }


def _manuscript_metrics(cfg) -> dict:
    declared = [os.path.basename(path) for path in cfg.chapter_files(include_cover=False)]
    paths = [path for path in cfg.chapter_files(include_cover=False) if os.path.isfile(path)]
    rows: list[dict] = []
    for path in paths:
        try:
            text = _fsutil.read_text(path)
            measured = metrics.manuscript(path)
        except OSError:
            continue
        lines = text.splitlines()
        headings = measured.get("headings") or {}
        sections = sum(_int(headings.get(f"h{level}", 0)) for level in range(2, 7))
        title = next((line[2:].strip() for line in lines if line.startswith("# ")), "")
        rows.append(
            {
                "file": os.path.relpath(path, cfg.manuscript_dir).replace(os.sep, "/"),
                "title": title or os.path.basename(path),
                "lines": len(lines),
                "nonblank_lines": sum(1 for line in lines if line.strip()),
                "prose_lines": _int(measured.get("prose_lines")),
                "code_lines": _int(measured.get("code_lines")),
                "sections": sections,
                "level2": _int(headings.get("h2")),
                "level3": _int(headings.get("h3")),
                "fences": _int(measured.get("fences")),
                "figures": _int(measured.get("figures")),
                "diagram_blocks": _int(measured.get("diagram_blocks")),
                "image_figures": _int(measured.get("image_figures")),
                "tables": _int(measured.get("markdown_tables")),
                "table_rows": _int(measured.get("table_rows")),
                "coords": _int(measured.get("coords")),
                "symbols": _int(measured.get("symbols")),
            }
        )
    present_names = {row["file"] for row in rows}
    missing = [name for name in declared if name not in present_names]
    totals = {
        key: sum(row[key] for row in rows)
        for key in (
            "lines",
            "nonblank_lines",
            "prose_lines",
            "code_lines",
            "sections",
            "level2",
            "level3",
            "fences",
            "figures",
            "diagram_blocks",
            "image_figures",
            "tables",
            "table_rows",
            "coords",
            "symbols",
        )
    }
    return {
        "chapters": {
            "declared": len(declared),
            "present": len(rows),
            "missing": missing,
            "rows": rows,
        },
        "lines": {
            "total": totals["lines"],
            "nonblank": totals["nonblank_lines"],
            "prose": totals["prose_lines"],
            "code": totals["code_lines"],
            "average_nonblank_per_chapter": round(totals["nonblank_lines"] / len(rows), 1)
            if rows
            else 0.0,
        },
        "counts": {
            "chapters": len(rows),
            "sections": totals["sections"],
            "level2": totals["level2"],
            "level3": totals["level3"],
            "fences": totals["fences"],
            "figures": totals["figures"],
            "diagram_blocks": totals["diagram_blocks"],
            "image_figures": totals["image_figures"],
            "tables": totals["tables"],
            "table_rows": totals["table_rows"],
            "coords": totals["coords"],
            "symbols": totals["symbols"],
        },
        "shape": {
            "chapters": len(rows),
            **{
                f"{key.replace('_lines', '')}_per_chapter": round(
                    sum(_int(r.get(key)) for r in rows) / max(1, len(rows)), 2
                )
                for key in ("nonblank_lines", "level2", "level3", "fences", "table_rows")
            },
        },
    }


def _parse_gate(
    name: str, args: tuple[str, ...], code: int | None, stdout: str, stderr: str, seconds: float
) -> tuple[dict, dict | None]:
    payload: dict | None = None
    parse_error = ""
    if "--json" in args:
        candidate = stdout
        if name == "source_refs":
            start = stdout.find("{")
            candidate = stdout[start:] if start >= 0 else stdout
        try:
            decoded = json.loads(candidate)
            payload = decoded if isinstance(decoded, dict) else {"value": decoded}
        except ValueError as exc:
            parse_error = f"invalid JSON: {exc}"
    ok = code == 0 and not parse_error
    findings: list[str] = []
    summary = ""
    if name == "crossrefs":
        findings = [
            line.strip()
            for line in stdout.splitlines()
            if "-> actual" in line or "FAIL:" in line or "MISMATCHES:" in line
        ][:FINDING_LIMIT]
        summary = _last_line(stdout) or _last_line(stderr)
    elif name == "baselines":
        findings = [line.strip() for line in stdout.splitlines() if "PROBLEM" in line][
            :FINDING_LIMIT
        ]
        summary = (
            findings[0]
            if findings
            else ("ok" if ok else (_last_line(stdout) or _last_line(stderr)))
        )
    elif name == "figure_facts" and payload is not None:
        missing = payload.get("missing") or []
        unreadable = payload.get("unreadable") or []
        rises = payload.get("range_rises") or []
        findings = [f"missing:{item}" for item in missing[:FINDING_LIMIT]]
        findings += [f"unreadable:{item}" for item in unreadable[:FINDING_LIMIT]]
        findings += [f"range_rise:{item}" for item in rises[:FINDING_LIMIT]]
        summary = f"ok={payload.get('ok')} missing={len(missing)} unreadable={len(unreadable)}"
    elif name == "diagrams" and payload is not None:
        violations = payload.get("violations") or []
        findings = [
            f"{item.get('file')}:{item.get('line')} {item.get('kind')}"
            for item in violations
            if isinstance(item, dict)
        ][:FINDING_LIMIT]
        summary = f"count={payload.get('count', 0)} new={payload.get('new', 0)}"
    elif name == "placeholders" and payload is not None:
        over = payload.get("over") or []
        findings = [str(item) for item in over[:FINDING_LIMIT]]
        summary = f"count={payload.get('count', 0)} over={len(over)}"
    elif name == "config_schema" and payload is not None:
        problems = payload.get("findings") or []
        findings = [
            f"{item.get('file')} {item.get('kind')} {item.get('key')}: {item.get('detail')}"
            for item in problems
            if isinstance(item, dict)
        ][:FINDING_LIMIT]
        summary = f"problems={payload.get('count', 0)}"
    elif name == "style_schema" and payload is not None:
        problems = payload.get("problems") or []
        findings = [str(item) for item in problems[:FINDING_LIMIT]]
        summary = f"problems={payload.get('count', 0)}"
    elif name == "book_score" and payload is not None:
        findings = [str(item) for item in (payload.get("findings") or [])[:FINDING_LIMIT]]
        summary = f"score={payload.get('score')} status={payload.get('status')}"
    elif name == "source_coverage" and payload is not None:
        summary_data = payload.get("summary") or {}
        findings = []
        missing = payload.get("missing") or {}
        for key in ("packages", "units", "apis"):
            items = missing.get(key) or []
            if items:
                findings.append(f"{key}:{len(items)} missing ({', '.join(map(str, items[:3]))})")
        summary = (
            f"status={payload.get('status')} "
            f"packages={summary_data.get('packages', 0)} units={summary_data.get('units', 0)} "
            f"apis={summary_data.get('apis', 0)} missing={len(findings)}"
        )
    elif name == "book_consistency" and payload is not None:
        violations = payload.get("violations") or []
        findings = [
            f"{item.get('code')}:{item.get('file')}: {item.get('message')}"
            for item in violations
            if isinstance(item, dict)
        ][:FINDING_LIMIT]
        summary = (
            f"status={payload.get('status')} "
            f"violations={payload.get('counts', {}).get('violations', 0)}"
        )
    elif name == "source_refs" and payload is not None:
        for key in ("offset", "missing", "ambiguous", "symbol_new"):
            count = _int(payload.get(key))
            if count:
                findings.append(f"{key}:{count}")
        summary = (
            f"references={payload.get('references', 0)} ok={payload.get('ok', 0)} "
            f"missing={payload.get('missing', 0)} ambiguous={payload.get('ambiguous', 0)} "
            f"offset={payload.get('offset', 0)}"
        )
    if parse_error:
        summary = f"invalid JSON payload: {parse_error}"
        if not findings:
            findings = [parse_error]
    if not summary:
        summary = _last_line(stdout) or _last_line(stderr)
    if parse_error and code != 0:
        findings = [err_line.strip() for err_line in stderr.splitlines() if err_line.strip()][:3]
    gate = {
        "ok": ok,
        "exit_code": code,
        "seconds": round(seconds, 3),
        "summary": summary[:300],
        "findings": findings[:FINDING_LIMIT],
    }
    if parse_error:
        gate["payload_error"] = parse_error
    if name in TEXT_GATES:
        gate["output_tail"] = _tail_lines(stdout)
    return gate, payload


def _run_gates(book_root: str, metrics: dict, timeout_s: float) -> tuple[dict, float]:
    gates: dict[str, dict] = {}
    started = time.perf_counter()
    for name, script, args in GATE_SPECS:
        command = [sys.executable, os.path.join(PY_ROOT, script), *args]
        code, stdout, stderr, seconds = _run_process(command, book_root, timeout_s=timeout_s)
        gate, payload = _parse_gate(name, args, code, stdout, stderr, seconds)
        gate["limit_s"] = round(timeout_s, 3)
        gates[name] = gate
        if name == "book_score":
            metrics["score"] = (
                payload
                if payload is not None
                else {"status": "error", "score": None, "components": {}, "findings": []}
            )
        elif name == "source_coverage":
            metrics["coverage"] = _coverage_summary(payload)
    return gates, time.perf_counter() - started


_QUALITY_TOTAL_KEYS = (
    "files", "lines", "sentences", "avg_sentence_chars", "duplicate_sentences",
    "duplicate_ratio", "long_lines", "long_line_chars", "coords", "exercises", "table_rows",
    "narrative_lines", "structure_lines", "narrative_ratio", "mechanism_sections", "duplicate_fences", "mechanism_chains", "cross_chapter_duplicate_fences", "duplicate_excerpts", "mechanism_keyword_total", "mechanism_keyword_covered", "mechanism_keyword_coverage", "mechanism_paths", "mechanism_steps", "mechanism_sinks", "diagrams", "bare_diagrams",
)  # fmt: skip
_QUALITY_CHAPTER_KEYS = (
    "lines", "coords", "terms", "exercises", "max_table_rows", "cross_refs",
    "narrative_lines", "structure_lines", "narrative_ratio", "mechanism_sections", "duplicate_fences", "mechanism_chains",
)  # fmt: skip


# fmt: off
def _quality_readings(totals: dict, per_file: dict) -> dict:
    """Per-dimension readings from `book_quality`: readability, narrative, terms, length, coords."""
    chapters = {
        str(name): {key: round(_float(row.get(key)), 3) if key.endswith("ratio") else _int(row.get(key)) for key in _QUALITY_CHAPTER_KEYS}
        for name, row in sorted(per_file.items()) if isinstance(row, dict)
    }
    rows = list(chapters.values())
    def stat(key: str) -> dict:
        values = [row[key] for row in rows]
        return {"min": min(values, default=0), "total": sum(values), "average": round(sum(values) / len(rows), 1) if rows else 0.0}
    length = stat("lines")
    ratios = [float(row.get("narrative_ratio") or 0.0) for row in rows]
    mechanisms = [int(row.get("mechanism_sections") or 0) for row in rows]
    narrative = {"ratio": round(_float(totals.get("narrative_ratio")), 3), "narrative_lines": _int(totals.get("narrative_lines")), "structure_lines": _int(totals.get("structure_lines")), "min_ratio": round(min(ratios), 3) if ratios else 0.0, "max_ratio": round(max(ratios), 3) if ratios else 0.0, "mechanism_sections": _int(totals.get("mechanism_sections")), "min_mechanism_sections": min(mechanisms) if mechanisms else 0}
    readability = {"avg_sentence_chars": totals.get("avg_sentence_chars"), "sentences": _int(totals.get("sentences")), "long_lines": _int(totals.get("long_lines")), "long_line_chars": _int(totals.get("long_line_chars"))}
    return {
        "readability": readability, "narrative": narrative, "terms": stat("terms"), "exercises": stat("exercises"),
        "chapter_length": {"min": length["min"], "max": max((r["lines"] for r in rows), default=0), "average": length["average"], "chapters": len(rows)},
        "coords": {"min": stat("coords")["min"], "total": _int(totals.get("coords"))}, "per_chapter": chapters,
    }
# fmt: on


def _quality_metrics(book_root: str, timeout_s: float) -> dict:
    """Book-quality readings (readability, terms, exercises, length, coords) and problems."""
    code, stdout, stderr, _elapsed = _run_process(
        [sys.executable, os.path.join(PY_ROOT, "audit", "book_quality.py"), "--json"],
        book_root,
        timeout_s=timeout_s,
    )
    payload: object = None
    try:
        payload = json.loads(stdout)
    except (TypeError, ValueError):
        payload = None
    if not isinstance(payload, dict):
        detail = (stderr or stdout or "").strip()[-200:]
        return {"available": False, "exit_code": code, "error": detail}
    report = _dict(payload.get("report"))
    totals = _dict(report.get("totals"))
    per_file = _dict(report.get("per_file"))
    raw_merged = report.get("merged")
    merged = raw_merged if isinstance(raw_merged, dict) else None
    merged_keys = ("name", "duplicate_sentences", "duplicate_ratio")
    return {
        "available": True,
        "exit_code": code,
        "totals": {key: totals.get(key) for key in _QUALITY_TOTAL_KEYS},
        "readings": _quality_readings(totals, per_file),
        "reviewer_readiness": report.get("reviewer_readiness") or {},
        "merged": {key: merged.get(key) for key in merged_keys} if merged else None,
        "problems": list(payload.get("problems") or [])[:FINDING_LIMIT],
    }


def _longform_gate(longform: dict) -> dict:
    if not longform.get("available"):
        return {
            "ok": None,
            "available": False,
            "exit_code": None,
            "seconds": 0.0,
            "summary": "no longform report",
            "findings": [],
        }
    counts = longform.get("counts") or {}
    return {
        "ok": bool(longform.get("ok")),
        "available": True,
        "exit_code": 0 if longform.get("ok") else 1,
        "seconds": 0.0,
        "summary": (
            f"tasks={counts.get('tasks', 0)} calls={counts.get('calls', 0)} "
            f"findings={counts.get('findings', 0)} errors={counts.get('errors', 0)}"
        ),
        "findings": longform.get("errors") or [],
    }


def _gaps(report: dict) -> list[str]:
    metrics = report["metrics"]
    chapters = metrics["chapters"]
    gaps: list[str] = []
    if chapters["present"] == 0:
        gaps.append("no manuscript chapters present")
    elif chapters["missing"]:
        gaps.append(f"chapters missing: {', '.join(chapters['missing'])}")
    coverage = metrics.get("coverage") or {}
    if coverage.get("status") == "no-inventory":
        gaps.append("coverage unavailable: no source inventory")
    mechanism = coverage.get("mechanism") or {}
    if _int(mechanism.get("broken")) > 0:
        gaps.append(
            f"mechanism paths: {mechanism.get('broken')} broken of {mechanism.get('paths', 0)} "
            f"(resolved {mechanism.get('resolved_ratio')}, multi-hop {mechanism.get('multi_hop', 0)})"
        )
    elif coverage.get("percent") is not None and coverage["percent"] < 100.0:
        summary = coverage.get("summary") or {}
        gaps.append(
            f"coverage {coverage['percent']}%: missing packages={summary.get('missing_packages', 0)} "
            f"units={summary.get('missing_units', 0)} apis={summary.get('missing_apis', 0)}"
        )
    score = metrics.get("score") or {}
    for line in (score.get("findings") or [])[:FINDING_LIMIT]:
        gaps.append(f"score: {line}")
    depth = ((score.get("components") or {}).get("depth")) or {}
    if (
        depth.get("average_lines") is not None
        and depth.get("target_lines")
        and _float(depth.get("average_lines")) < _float(depth.get("target_lines"))
    ):
        gaps.append(
            f"depth: average {depth.get('average_lines')} nonblank lines/chapter "
            f"< target {depth.get('target_lines')}"
        )
    longform = metrics.get("longform") or {}
    if longform.get("available"):
        counts = longform.get("counts") or {}
        if counts.get("findings") or counts.get("errors"):
            gaps.append(
                f"longform: {counts.get('findings', 0)} findings, {counts.get('errors', 0)} errors"
            )
    quality = metrics.get("quality") or {}
    for problem in (quality.get("problems") or [])[:FINDING_LIMIT]:
        gaps.append(f"quality: {problem}")
    for name, gate in report["gates"].items():
        if gate.get("ok") is False:
            gaps.append(f"gate {name} failed: {gate.get('summary')}")
    return gaps[:30]


def _failures(report: dict) -> list[dict]:
    failures: list[dict] = []
    for step in report["protocol"].get("preparation", []):
        if not step.get("ok", True):
            failures.append(
                {
                    "gate": f"prepare:{step.get('step')}",
                    "exit_code": step.get("exit_code"),
                    "summary": step.get("summary", ""),
                    "findings": [],
                }
            )
    if report["metrics"]["chapters"]["present"] == 0:
        failures.append(
            {
                "gate": "manuscript",
                "exit_code": None,
                "summary": "no manuscript chapters present",
                "findings": [],
            }
        )
    for name, gate in report["gates"].items():
        if gate.get("ok") is False:
            failures.append(
                {
                    "gate": name,
                    "exit_code": gate.get("exit_code"),
                    "summary": gate.get("summary", ""),
                    "findings": gate.get("findings") or [],
                }
            )
    return failures


def _default_out(slug: str) -> str:
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = os.path.join(_config.checkout_root(), "data", "tmp", "benchmarks")
    return _unique_path(folder, f"{slug}-{stamp}.json")


def _print_summary(report: dict, out_path: str) -> None:
    metrics = report["metrics"]
    counts = metrics["counts"]
    lines = metrics["lines"]
    score = metrics.get("score") or {}
    coverage = metrics.get("coverage") or {}
    llm = metrics.get("llm") or {}
    gates = report["gates"]
    passed = sum(1 for gate in gates.values() if gate.get("ok") is True)
    total = sum(1 for gate in gates.values() if gate.get("ok") is not None)
    print(
        f"书质量基准 {report['book']['slug']}：{score.get('score')}/100 · "
        f"{metrics['chapters']['present']}/{metrics['chapters']['declared']} 章 · "
        f"{lines['nonblank']} 非空行 · 节 {counts['sections']} · 图 {counts['figures']} · "
        f"表 {counts['tables']}"
    )
    print(
        f"  覆盖 {coverage.get('percent')}% · LLM {llm.get('rows', 0)} 行 / "
        f"{llm.get('tokens', 0)} tokens / {llm.get('cost', 0.0)} {llm.get('currency') or ''} · "
        f"耗时 {report['runtime']['total_s']}s"
    )
    print(f"  门禁：{passed}/{total} 通过")
    for failure in report["failures"][:8]:
        print(f"  - {failure['gate']}: {failure['summary']}")
    print(f"  报告：{_display_path(out_path)}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 all gates passed, 1 report written with failures, 2 usage/environment error",
    )
    parser.add_argument("--book", default="", help="existing book root (default: active book)")
    parser.add_argument("--source", default="", help="source tree for a scaffolded book")
    parser.add_argument(
        "--scaffold", action="store_true", help="create a fresh temp book from --source"
    )
    parser.add_argument("--slug", default="", help="directory name for a scaffolded book")
    parser.add_argument("--title", default="", help="title for a scaffolded book")
    parser.add_argument(
        "--language", default="", help="source language(s), comma-separated; default auto"
    )
    parser.add_argument(
        "--package-prefix", default="", help="[sources].package_prefix on a scaffolded book"
    )
    parser.add_argument(
        "--gate-timeout", type=float, default=0.0, help="seconds per gate (default: step_timeout_s)"
    )
    parser.add_argument(
        "--work-root", default="", help="book container for --scaffold (default books/)"
    )
    parser.add_argument(
        "--rebuild", action="store_true", help="rebuild the target book before measuring"
    )
    parser.add_argument(
        "--sync-templates", action="store_true", help="sync packaged templates first"
    )
    parser.add_argument(
        "--generate",
        choices=("none", "deterministic", "llm"),
        default="none",
        help="optional ingest before measuring; deterministic runs analyze, llm runs analyze-llm",
    )
    parser.add_argument(
        "--allow-write",
        action="store_true",
        help="allow rebuild/sync-templates/generate on an existing book",
    )
    parser.add_argument("--round", type=int, choices=(1, 2), default=1, help="paid rerun round")
    parser.add_argument("--prior", default="", help="round-1 benchmark report for round 2")
    parser.add_argument("--out", default="", help="report path (default data/tmp/benchmarks/...)")
    parser.add_argument("--proxy-report", default="", help="also write the offline proxy report")
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    writes = bool(args.rebuild or args.sync_templates or args.generate != "none")
    if args.scaffold and not args.source:
        raise _errors.ToolError("error: --scaffold requires --source DIR", 2)
    if args.rebuild and args.scaffold:
        raise _errors.ToolError("error: --rebuild cannot be combined with --scaffold", 2)
    if writes and not args.scaffold and not args.allow_write:
        raise _errors.ToolError(
            "error: preparation writes the book; use --scaffold or pass --allow-write", 2
        )
    started = time.perf_counter()
    preparation: list[dict] = []
    if args.scaffold:
        root, detail = _scaffold_book(args)
        preparation.append(detail)
    else:
        root = os.path.abspath(args.book) if args.book else _config.resolve_book_root(None)
        if not os.path.isdir(root):
            raise _errors.ToolError(f"error: book root not found: {args.book or root}", 2)
        if not _config.config_file_of(root):
            raise _errors.ToolError(f"error: not a book (missing book.toml under {root})", 2)
    try:
        _config.Config(root)
    except _config.ConfigError as exc:
        raise _errors.ToolError(f"error: cannot load book config: {exc}", 2) from exc
    paid_decision: dict | None = None
    if args.generate == "llm":
        paid_decision = _gateclient.paid_gate_decision(root, args.round, args.prior)
        if not paid_decision.get("allowed"):
            missing = "; ".join(paid_decision.get("missing") or ["offline evidence failed"])
            raise _errors.ToolError(
                f"error: paid LLM run refused by offline gate: {missing[:800]}", 2
            )
    prep_started = time.perf_counter()
    _prepare(args, root, preparation)
    prep_elapsed = time.perf_counter() - prep_started
    try:
        cfg = _config.Config(root)
    except _config.ConfigError as exc:
        raise _errors.ToolError(f"error: cannot load book config: {exc}", 2) from exc
    slug = os.path.basename(root.rstrip(os.sep)) or "book"
    timeout_s = float(args.gate_timeout) if args.gate_timeout > 0 else _gate_timeout_s()
    with _config.use(cfg):
        manuscript_metrics = _manuscript_metrics(cfg)
        llm_metrics = _llm_metrics(cfg)
        longform_metrics = _longform_metrics(cfg)
    quality_metrics = _quality_metrics(root, timeout_s)
    metrics_payload: dict = {
        **manuscript_metrics,
        "llm": llm_metrics,
        "longform": longform_metrics,
        "quality": quality_metrics,
    }
    gates, gates_elapsed = _run_gates(root, metrics_payload, timeout_s)
    gates["longform_rounds"] = _longform_gate(longform_metrics)
    extra_protocol = _gateclient.protocol_extra(root, args.round, paid_decision, args.proxy_report)
    out_path = os.path.abspath(args.out) if args.out else _default_out(slug)
    report = {
        "schema": 1,
        "generated_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "tool_version": TOOL_VERSION,
        "protocol": {
            "name": "unfamiliar-repository-book-quality",
            "mode": args.generate,
            "scaffolded": bool(args.scaffold),
            "source": _display_path(os.path.abspath(args.source)) if args.source else None,
            "package_prefix": args.package_prefix
            or (getattr(cfg, "sources", {}) or {}).get("package_prefix")
            or "",
            "gate_timeout_s": round(timeout_s, 3),
            "preparation": preparation,
            **extra_protocol,
        },
        "book": {
            "slug": slug,
            "root": _display_path(root),
            "title": cfg.title,
            "languages": cfg.source_languages(),
        },
        "metrics": metrics_payload,
        "gates": gates,
        "runtime": {
            "total_s": round(time.perf_counter() - started, 3),
            "preparation_s": round(prep_elapsed, 3),
            "gates_s": round(gates_elapsed, 3),
            "gates": {name: gate.get("seconds", 0.0) for name, gate in gates.items()},
        },
    }
    report["failures"] = _failures(report)
    report["gaps"] = _gaps(report)
    report["outcome"] = "ok" if not report["failures"] else "failed"
    _fsutil.write_text(out_path, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_summary(report, out_path)
    return 0 if not report["failures"] else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
