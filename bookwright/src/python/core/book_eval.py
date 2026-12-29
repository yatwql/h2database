#!/usr/bin/env python3
"""Run every fixed-corpus entry twice and verify deterministic, zero-write readings.

The evaluator reads a local fixed-corpus manifest (default
``data/tmp/bench-corpora/eval-manifest.json``), validates entry ids and paths, and
runs the existing ``core/book_benchmark.py`` twice per entry with the same
configuration. An entry may declare ``generate`` (``none`` or ``deterministic``) to
override ``--generate`` for that entry; existing books are read-only and require
``none``. Both reports are projected to the comparable sections and normalized for
timing and temporary scaffold roots, then compared strictly for metrics, protocol,
gates, failures, gaps, outcome, scope and ledger.

It also checks the language inventory golden fixtures and asserts LLM usage files are
byte-identical before and after the runs. Per-entry diff files, normalized hashes,
per-entry consistency and the full report are written under ``data/tmp/eval/`` (or
``--out-dir``). No book is written and no corpus tree is modified.

Usage:
  python core/book_eval.py
  python core/book_eval.py --manifest <manifest.json> --out-dir <dir>
  python core/book_eval.py --budget <budget.json>
  python core/book_eval.py --json

Exit codes: 0 every entry consistent and all checks passed, 1 report written with
differences or failed checks, 2 usage/manifest/environment error (nothing written).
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

from lib import _config, _errors, _evalpolicy, _fsutil
from lib._version import TOOL_VERSION

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCHMARK = os.path.join(PY_ROOT, "core", "book_benchmark.py")
GOLDEN_TEST = os.path.join(os.path.dirname(PY_ROOT), "test", "test_language_inventory_golden.py")
CHILD_TIMEOUT_S = 1800
DIFF_LIMIT = 200
USAGE_FILES = ("llm-usage.jsonl", "llm-ledger.jsonl")
PROJECTION_KEYS = (
    "metrics",
    "protocol",
    "gates",
    "failures",
    "gaps",
    "outcome",
    "scope",
    "ledger",
)
TIMING_KEYS = frozenset(
    {
        "generated_at",
        "runtime",
        "seconds",
        "duration_s",
        "total_s",
        "preparation_s",
        "gates_s",
    }
)
ENTRY_KINDS = ("book", "source")
GENERATE_MODES = ("none", "deterministic")


def _default_manifest() -> str:
    return os.path.join(
        _config.checkout_root(), "data", "tmp", "bench-corpora", "eval-manifest.json"
    )


def _default_out_dir() -> str:
    return os.path.join(_config.checkout_root(), "data", "tmp", "eval")


def _display_path(path: str) -> str:
    try:
        rel = os.path.relpath(path, _config.checkout_root())
    except ValueError:  # pragma: no cover - different drive on Windows
        return path
    return rel.replace(os.sep, "/") if not rel.startswith("..") else path


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1][:300] if lines else ""


def _ensure_dir(path: str) -> None:
    _fsutil.ensure_dir(os.path.join(os.path.abspath(path), "placeholder.json"))


def _resolve_entry_path(raw: str, manifest_dir: str) -> str:
    value = os.path.expanduser(raw.strip())
    if os.path.isabs(value):
        return os.path.normpath(value)
    candidate = os.path.normpath(os.path.join(_config.checkout_root(), value))
    if os.path.exists(candidate):
        return candidate
    alternative = os.path.normpath(os.path.join(manifest_dir, value))
    if os.path.exists(alternative):
        return alternative
    return candidate


def _payload_entries(payload: object, manifest_path: str) -> list:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("entries", "corpora", "items"):
            if isinstance(payload.get(key), list):
                return payload[key]
        raise _errors.ToolError(f"error: manifest missing entries list: {manifest_path}", 2)
    raise _errors.ToolError(f"error: manifest must be a JSON object or list: {manifest_path}", 2)


def _normalize_entry(raw: object, index: int, manifest_dir: str, manifest_path: str) -> dict:
    where = f"entry {index} of {manifest_path}"
    if not isinstance(raw, dict):
        raise _errors.ToolError(f"error: {where} must be an object", 2)
    entry_id = raw.get("id")
    if not isinstance(entry_id, str) or not entry_id.strip():
        raise _errors.ToolError(f"error: {where} missing non-empty id", 2)
    entry_id = entry_id.strip()
    where = f"entry {entry_id!r} of {manifest_path}"
    kind = raw.get("kind")
    if kind is None:
        kind = "book" if raw.get("book_root") else ("source" if raw.get("source") else "")
    if kind not in ENTRY_KINDS:
        raise _errors.ToolError(f"error: {where} kind must be one of {', '.join(ENTRY_KINDS)}", 2)
    role = raw.get("role", kind)
    if not isinstance(role, str) or not role.strip():
        raise _errors.ToolError(f"error: {where} role must be a non-empty string", 2)
    source_key = "book_root" if kind == "book" else "source"
    raw_path = raw.get(source_key)
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise _errors.ToolError(f"error: {where} missing {source_key}", 2)
    resolved = _resolve_entry_path(raw_path, manifest_dir)
    if not os.path.isdir(resolved):
        raise _errors.ToolError(
            f"error: {where} {source_key} not found: {raw_path} ({resolved})", 2
        )
    if kind == "book" and not _config.config_file_of(resolved):
        raise _errors.ToolError(f"error: {where} book_root is not a book: {resolved}", 2)
    entry = {
        "id": entry_id,
        "kind": kind,
        "role": role.strip(),
        "book_root": resolved if kind == "book" else "",
        "source": resolved if kind == "source" else "",
    }
    for field in ("chapter", "language", "slug", "title", "package_prefix"):
        value = raw.get(field)
        if value is None or value == "":
            continue
        if not isinstance(value, str):
            raise _errors.ToolError(f"error: {where} {field} must be a string", 2)
        entry[field] = value.strip() if field != "title" else value
    generate = raw.get("generate")
    if generate is not None:
        if not isinstance(generate, str) or generate.strip() not in GENERATE_MODES:
            raise _errors.ToolError(
                f"error: {where} generate must be one of {', '.join(GENERATE_MODES)}", 2
            )
        entry["generate"] = generate.strip()
    return entry


def _resolve_generate(entries: list[dict], default: str) -> list[str]:
    modes: list[str] = []
    for entry in entries:
        mode = entry.get("generate") or default
        if mode not in GENERATE_MODES:
            raise _errors.ToolError(
                f"error: generate must be one of {', '.join(GENERATE_MODES)}", 2
            )
        if entry["kind"] == "book" and mode != "none":
            raise _errors.ToolError(
                "error: existing book entries are read-only; use --generate none", 2
            )
        modes.append(mode)
    return modes


def _load_manifest(path: str) -> tuple[list[dict], str]:
    if not os.path.isfile(path):
        raise _errors.ToolError(f"error: manifest not found: {path}", 2)
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        raise _errors.ToolError(f"error: cannot read manifest {path}: {exc}", 2) from exc
    digest = hashlib.sha256(raw).hexdigest()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise _errors.ToolError(f"error: invalid manifest JSON {path}: {exc}", 2) from exc
    raw_entries = _payload_entries(payload, path)
    if not raw_entries:
        raise _errors.ToolError(f"error: manifest has no entries: {path}", 2)
    manifest_dir = os.path.dirname(os.path.abspath(path))
    entries = [
        _normalize_entry(raw, index, manifest_dir, path)
        for index, raw in enumerate(raw_entries, start=1)
    ]
    seen_ids: dict[str, int] = {}
    seen_paths: dict[str, str] = {}
    for entry in entries:
        if entry["id"] in seen_ids:
            raise _errors.ToolError(f"error: manifest duplicate entry id: {entry['id']}", 2)
        seen_ids[entry["id"]] = 1
        resolved = os.path.normcase(os.path.abspath(entry["book_root"] or entry["source"]))
        if resolved in seen_paths:
            raise _errors.ToolError(
                f"error: manifest duplicate path for entries {seen_paths[resolved]!r} and "
                f"{entry['id']!r}: {resolved}",
                2,
            )
        seen_paths[resolved] = entry["id"]
    return entries, digest


def _inside(path: str, parent: str) -> bool:
    target = os.path.abspath(path)
    root = os.path.abspath(parent)
    return target == root or target.startswith(root + os.sep)


def _benchmark_command(entry: dict, out_path: str, work_root: str, generate: str) -> list[str]:
    command = [sys.executable, BENCHMARK, "--out", out_path, "--generate", generate]
    if entry["kind"] == "book":
        command += ["--book", entry["book_root"]]
    else:
        command += [
            "--scaffold",
            "--source",
            entry["source"],
            "--work-root",
            work_root,
        ]
        for flag, field in (
            ("--slug", "slug"),
            ("--title", "title"),
            ("--language", "language"),
            ("--package-prefix", "package_prefix"),
        ):
            if entry.get(field):
                command += [flag, entry[field]]
    if entry.get("chapter"):
        command += ["--chapter", entry["chapter"]]
    return command


def _child_env(entry: dict, work_root: str) -> dict[str, str]:
    env = dict(os.environ)
    env["BOOK_LLM_OFFLINE"] = "1"
    if entry["kind"] == "book":
        env["BOOK_ROOT"] = entry["book_root"]
        env["BOOK_LOG_DIR"] = os.path.join(entry["book_root"], "tmp", "benchmark-logs")
    else:
        env.pop("BOOK_ROOT", None)
        env["BOOK_LOG_DIR"] = os.path.join(work_root, "logs")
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
            time.perf_counter() - started,
        )
    except subprocess.TimeoutExpired:
        return None, "", f"timeout after {CHILD_TIMEOUT_S}s", time.perf_counter() - started
    except OSError as exc:
        return None, "", str(exc), time.perf_counter() - started


def _run_golden() -> dict:
    env = dict(os.environ)
    env.pop("BOOK_ROOT", None)
    env["BOOK_LLM_OFFLINE"] = "1"
    code, stdout, stderr, seconds = _run(
        [sys.executable, GOLDEN_TEST], env, _config.checkout_root()
    )
    ok = code == 0
    summary = _last_line(stdout) or _last_line(stderr) or ("ok" if ok else f"exit {code}")
    return {
        "name": "language-inventory-golden",
        "ok": ok,
        "exit_code": code,
        "summary": summary[:300],
        "seconds": round(seconds, 3),
    }


def _state_dir(book_root: str) -> str:
    try:
        return _config.Config(book_root).state_dir()
    except (_config.ConfigError, OSError):
        return os.path.join(book_root, "state")


def _usage_snapshot(book_root: str) -> dict[str, dict]:
    state = _state_dir(book_root)
    snapshot: dict[str, dict] = {}
    for name in USAGE_FILES:
        path = os.path.join(state, name)
        if os.path.isfile(path):
            try:
                with open(path, "rb") as handle:
                    raw = handle.read()
            except OSError as exc:
                snapshot[name] = {
                    "exists": True,
                    "bytes": 0,
                    "sha256": None,
                    "error": str(exc),
                }
                continue
            snapshot[name] = {
                "exists": True,
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        else:
            snapshot[name] = {"exists": False, "bytes": 0, "sha256": None}
    return snapshot


def _temp_roots(report: dict, work_root: str) -> list[str]:
    roots: set[str] = set()
    if work_root:
        absolute = os.path.abspath(work_root)
        roots.add(absolute)
        roots.add(absolute.replace(os.sep, "/"))
        roots.add(_display_path(absolute))
    book = report.get("book") if isinstance(report, dict) else None
    root_value = book.get("root") if isinstance(book, dict) else None
    if isinstance(root_value, str) and root_value:
        roots.add(root_value)
        roots.add(root_value.replace("\\", "/"))
        absolute_book = (
            root_value
            if os.path.isabs(root_value)
            else os.path.join(_config.checkout_root(), root_value)
        )
        roots.add(os.path.abspath(absolute_book))
        roots.add(os.path.abspath(absolute_book).replace(os.sep, "/"))
    return sorted((root for root in roots if root and len(root) > 1), key=len, reverse=True)


def _normalize_value(value: object, roots: list[str]) -> object:
    if isinstance(value, dict):
        return {
            str(key): _normalize_value(item, roots)
            for key, item in value.items()
            if key not in TIMING_KEYS
        }
    if isinstance(value, list):
        return [_normalize_value(item, roots) for item in value]
    if isinstance(value, str):
        text = value
        for root in roots:
            text = text.replace(root, "<temp-root>")
        return text
    return value


def _project(report: object, work_root: str) -> dict | None:
    if not isinstance(report, dict):
        return None
    roots = _temp_roots(report, work_root)
    return {key: _normalize_value(report.get(key), roots) for key in PROJECTION_KEYS}


def _json_sha256(payload: object) -> str:
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _strict_equal(left: object, right: object) -> bool:
    if type(left) is not type(right):
        return False
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(
            _strict_equal(left[key], right[key]) for key in left
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            _strict_equal(a, b) for a, b in zip(left, right, strict=False)
        )
    return bool(left == right)


def _brief(value: object) -> object:
    if isinstance(value, str) and len(value) > 500:
        return value[:500] + "..."
    return value


def _diff_values(left: object, right: object, path: str = "", out: list | None = None) -> list:
    if out is None:
        out = []
    if len(out) >= DIFF_LIMIT:
        return out
    if type(left) is not type(right):
        out.append(
            {
                "path": path or "$",
                "run1": _brief(left),
                "run2": _brief(right),
            }
        )
        return out
    if isinstance(left, dict) and isinstance(right, dict):
        for key in sorted(set(left) | set(right)):
            child = f"{path}.{key}" if path else str(key)
            if key not in left:
                out.append({"path": child, "run1": "<missing>", "run2": _brief(right[key])})
            elif key not in right:
                out.append({"path": child, "run1": _brief(left[key]), "run2": "<missing>"})
            else:
                _diff_values(left[key], right[key], child, out)
            if len(out) >= DIFF_LIMIT:
                break
        return out
    if isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            out.append(
                {
                    "path": f"{path}.length" if path else "length",
                    "run1": len(left),
                    "run2": len(right),
                }
            )
        for index, (a, b) in enumerate(zip(left, right, strict=False)):
            _diff_values(a, b, f"{path}[{index}]", out)
            if len(out) >= DIFF_LIMIT:
                break
        return out
    if left != right:
        out.append({"path": path or "$", "run1": _brief(left), "run2": _brief(right)})
    return out


def _read_report(path: str, stdout: str) -> tuple[dict | None, str]:
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, ValueError) as exc:
            return None, f"invalid benchmark report {path}: {exc}"
        if not isinstance(payload, dict):
            return None, f"benchmark report is not a JSON object: {path}"
        return payload, ""
    text = (stdout or "").strip()
    if text:
        try:
            payload = json.loads(text)
        except ValueError:
            payload = None
        if isinstance(payload, dict):
            return payload, ""
    return None, ""


def _prepare_work_tree(work_tree: str) -> str:
    """A minimal container tree whose ``books/`` holds one scaffolded book."""
    config_dir = os.path.join(work_tree, "data", "config")
    _ensure_dir(config_dir)
    for name in ("base.json", "style.json"):
        target = os.path.join(config_dir, name)
        if not os.path.isfile(target):
            _fsutil.write_text(target, _fsutil.read_text(_config.default_path(name)))
    work_root = os.path.join(work_tree, "books")
    _fsutil.ensure_dir(os.path.join(work_root, "placeholder.json"))
    return work_root


def _run_one(
    entry: dict,
    index: int,
    run_no: int,
    runs_dir: str,
    work_dir: str,
    generate: str,
) -> dict:
    stem = f"{index:02d}-{_safe_id(entry['id'])}-run{run_no}"
    report_path = os.path.join(runs_dir, f"{stem}.json")
    work_root = ""
    if entry["kind"] == "source":
        work_root = _prepare_work_tree(os.path.join(work_dir, stem))
    command = _benchmark_command(entry, report_path, work_root, generate)
    env = _child_env(entry, work_root)
    code, stdout, stderr, seconds = _run(command, env, _config.checkout_root())
    report, error = _read_report(report_path, stdout)
    if code is None:
        error = _last_line(stderr or stdout) or "benchmark timed out or could not start"
        report = None
    elif report is None and not error:
        detail = _last_line(stderr or stdout)
        error = detail or f"benchmark report missing (exit {code})"
    return {
        "run": run_no,
        "exit_code": code,
        "report_path": report_path,
        "work_root": work_root,
        "report": report,
        "error": error,
        "projection": _project(report, work_root),
        "elapsed_s": seconds,
    }


def _safe_id(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "-_." else "-" for ch in value)
    return cleaned.strip("-.") or "entry"


def _run_hashes(run: dict) -> dict:
    projection = run["projection"]
    if projection is None:
        return {"metrics_sha256": None, "gates_sha256": None, "projection_sha256": None}
    return {
        "metrics_sha256": _json_sha256(projection.get("metrics")),
        "gates_sha256": _json_sha256(projection.get("gates")),
        "projection_sha256": _json_sha256(projection),
    }


def _llm_check(
    entry: dict,
    before: dict | None,
    after: dict | None,
    run1: dict,
    run2: dict,
) -> dict:
    projection1 = run1["projection"]
    projection2 = run2["projection"]
    llm1 = (projection1.get("metrics") or {}).get("llm") if isinstance(projection1, dict) else None
    llm2 = (projection2.get("metrics") or {}).get("llm") if isinstance(projection2, dict) else None
    if entry["kind"] == "book":
        unchanged = before == after and llm1 is not None and _strict_equal(llm1, llm2)
        return {
            "unchanged": unchanged,
            "before": before,
            "after": after,
            "metrics": {"run1": llm1, "run2": llm2},
        }
    unchanged = llm1 is not None and _strict_equal(llm1, llm2)
    return {
        "unchanged": unchanged,
        "before": llm1,
        "after": llm2,
        "metrics": {"run1": llm1, "run2": llm2},
    }


def _write_diff(
    entry: dict,
    index: int,
    diffs_dir: str,
    consistent: bool,
    run1: dict,
    run2: dict,
    hashes1: dict,
    hashes2: dict,
    differences: list,
    errors: list[str],
) -> str:
    diff_path = os.path.join(diffs_dir, f"{index:02d}-{_safe_id(entry['id'])}.json")
    diff_record = {
        "schema": 1,
        "id": entry["id"],
        "kind": entry["kind"],
        "role": entry["role"],
        "consistent": consistent,
        "exit_codes": [run1["exit_code"], run2["exit_code"]],
        "hashes": {"run1": hashes1, "run2": hashes2},
        "differences": differences,
        "errors": errors,
        "diff_path": _display_path(diff_path),
    }
    _fsutil.write_text(diff_path, json.dumps(diff_record, ensure_ascii=False, indent=2) + "\n")
    return diff_path


def _projection_difference(run1: dict, run2: dict, exit_consistent: bool) -> tuple[bool, list]:
    projection1 = run1["projection"]
    projection2 = run2["projection"]
    if projection1 is not None and projection2 is not None:
        consistent = exit_consistent and _strict_equal(projection1, projection2)
        differences = _diff_values(projection1, projection2)
        if not consistent and not differences:
            differences = [{"path": "$", "run1": "run1", "run2": "run2"}]
        return consistent, differences
    return False, [
        {
            "path": "$report",
            "run1": run1["error"] or "<missing>",
            "run2": run2["error"] or "<missing>",
        }
    ]


def _entry_runs(run1: dict, run2: dict, hashes1: dict, hashes2: dict) -> list[dict]:
    return [
        {
            "run": item["run"],
            "exit_code": item["exit_code"],
            "report_path": _display_path(item["report_path"]),
            **item["hashes"],
        }
        for item in ({**run1, "hashes": hashes1}, {**run2, "hashes": hashes2})
    ]


def _evaluate_entry(
    entry: dict,
    index: int,
    runs_dir: str,
    work_dir: str,
    diffs_dir: str,
    generate: str,
) -> dict:
    before = _usage_snapshot(entry["book_root"]) if entry["kind"] == "book" else None
    run1 = _run_one(entry, index, 1, runs_dir, work_dir, generate)
    run2 = _run_one(entry, index, 2, runs_dir, work_dir, generate)
    after = _usage_snapshot(entry["book_root"]) if entry["kind"] == "book" else None
    exit_consistent = run1["exit_code"] == run2["exit_code"] and run1["exit_code"] is not None
    consistent, differences = _projection_difference(run1, run2, exit_consistent)
    hashes1 = _run_hashes(run1)
    hashes2 = _run_hashes(run2)
    llm = _llm_check(entry, before, after, run1, run2)
    signals1 = _evalpolicy.run_signals(run1)
    signals2 = _evalpolicy.run_signals(run2)
    rollback = _evalpolicy.entry_rollback(
        run1, run2, signals1, signals2, consistent, differences, llm["unchanged"]
    )
    errors = [f"run {item['run']}: {item['error']}" for item in (run1, run2) if item["error"]]
    diff_path = _write_diff(
        entry, index, diffs_dir, consistent, run1, run2, hashes1, hashes2, differences, errors
    )
    runs = _entry_runs(run1, run2, hashes1, hashes2)
    return {
        "id": entry["id"],
        "kind": entry["kind"],
        "role": entry["role"],
        "generate": generate,
        "book_root": _display_path(entry["book_root"]) if entry["kind"] == "book" else None,
        "source": _display_path(entry["source"]) if entry["kind"] == "source" else None,
        "consistent": consistent,
        "exit_codes": [run1["exit_code"], run2["exit_code"]],
        "exit_consistent": exit_consistent,
        "metrics_sha256": hashes1["metrics_sha256"],
        "gates_sha256": hashes1["gates_sha256"],
        "projection_sha256": hashes1["projection_sha256"],
        "hashes": {"run1": hashes1, "run2": hashes2},
        "diff_path": _display_path(diff_path),
        "diff_count": len(differences),
        "llm_usage_unchanged": llm["unchanged"],
        "llm_usage": llm,
        "usage": {
            "run1": signals1["usage"],
            "run2": signals2["usage"],
            "book": signals1["book"],
        },
        "rollback": rollback,
        "errors": errors,
        "runs": runs,
    }


def _unique_report_stem(out_dir: str) -> str:
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    stem = f"eval-{stamp}"
    candidate = os.path.join(out_dir, f"{stem}.json")
    index = 2
    while os.path.exists(candidate) or os.path.isdir(os.path.join(out_dir, stem)):
        stem = f"eval-{stamp}-{index}"
        candidate = os.path.join(out_dir, f"{stem}.json")
        index += 1
    return stem


def _print_summary(report: dict) -> None:
    entries = report["entries"]
    consistent = sum(1 for entry in entries if entry["consistent"])
    golden = report["checks"]["language_golden"]
    llm_ok = report["checks"]["llm_usage"]["unchanged"]
    print(
        f"离线评估：{consistent}/{len(entries)} 条目两次一致 · "
        f"语言黄金夹具 {'通过' if golden['ok'] else '失败'} · "
        f"LLM 用量 {'未变' if llm_ok else '变化'}"
    )
    for entry in entries:
        state = "一致" if entry["consistent"] else "不一致"
        print(f"  - {entry['id']}: {state} · diff {entry['diff_path']}")
    for failure in report["failures"][:8]:
        print(f"  ! {failure}")
    rollback = report.get("rollback") or {}
    if rollback.get("required"):
        print(f"  ! 回滚条件触发：{', '.join(rollback.get('triggered') or [])}")
    budget = report.get("budget") or {}
    if not budget.get("ok", True):
        print("  ! 每轮预算超限")
    print(f"  报告：{report['report_path']}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 consistent and all checks passed, 1 report written with failures, "
        "2 usage/manifest/environment error",
    )
    parser.add_argument(
        "--manifest",
        default="",
        help="fixed-corpus manifest JSON (default data/tmp/bench-corpora/eval-manifest.json)",
    )
    parser.add_argument(
        "--out-dir",
        default="",
        help="output directory for report, diffs and raw runs (default data/tmp/eval)",
    )
    parser.add_argument(
        "--generate",
        choices=("none", "deterministic"),
        default="none",
        help="generation mode for entries without a manifest generate field; books require none",
    )
    parser.add_argument(
        "--budget",
        default="",
        help="budget JSON for per-round ceilings (default: llm_settings.json budget)",
    )
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    return parser


def _validate_out_dir(entries: list[dict], out_dir: str) -> None:
    for entry in entries:
        for field in ("book_root", "source"):
            if entry[field] and _inside(out_dir, entry[field]):
                raise _errors.ToolError(
                    f"error: --out-dir must be outside corpus entry {entry['id']!r} ({field})",
                    2,
                )


def _evaluate_all(
    entries: list[dict], modes: list[str], runs_dir: str, work_dir: str, diffs_dir: str
) -> tuple[dict, list[dict]]:
    golden = _run_golden()
    entry_results = [
        _evaluate_entry(entry, index, runs_dir, work_dir, diffs_dir, mode)
        for index, (entry, mode) in enumerate(zip(entries, modes, strict=True), start=1)
    ]
    return golden, entry_results


def _collect_checks(
    golden: dict, entry_results: list[dict], budget_report: dict
) -> tuple[list[str], bool, int, str]:
    failures: list[str] = []
    if not golden["ok"]:
        failures.append(f"language golden fixtures failed: {golden['summary']}")
    for entry in entry_results:
        for error in entry["errors"]:
            failures.append(f"entry {entry['id']}: {error}")
        if not entry["consistent"]:
            failures.append(
                f"entry {entry['id']}: two benchmark runs differ "
                f"({entry['diff_count']} difference(s), diff: {entry['diff_path']})"
            )
        if not entry["llm_usage_unchanged"]:
            failures.append(f"entry {entry['id']}: LLM usage changed during evaluation")
    for problem in budget_report["problems"]:
        failures.append(f"budget: {problem}")
    llm_unchanged = all(entry["llm_usage_unchanged"] for entry in entry_results)
    consistent_count = sum(1 for entry in entry_results if entry["consistent"])
    return failures, llm_unchanged, consistent_count, ("ok" if not failures else "failed")


def _report_protocol(args, budget_spec: dict) -> dict:
    return {
        "name": "unified-offline-corpus-evaluation",
        "runs_per_entry": 2,
        "generate": args.generate,
        "comparison": list(PROJECTION_KEYS),
        "excluded": sorted(TIMING_KEYS | {"temp_root"}),
        "budget": budget_spec,
        "rollback_conditions": [
            {"id": name, "rule": rule, "evaluated": evaluated}
            for name, rule, evaluated in _evalpolicy.ROLLBACK_CONDITIONS
        ],
    }


def _report_summary(
    entry_results: list[dict],
    consistent_count: int,
    golden: dict,
    llm_unchanged: bool,
    budget_report: dict,
    rollback_report: dict,
) -> dict:
    return {
        "total": len(entry_results),
        "consistent": consistent_count,
        "inconsistent": len(entry_results) - consistent_count,
        "language_golden_ok": golden["ok"],
        "llm_usage_unchanged": llm_unchanged,
        "budget_ok": budget_report["ok"],
        "rollback_required": rollback_report["required"],
    }


def _build_report(
    args,
    manifest_path: str,
    manifest_sha: str,
    entries: list[dict],
    out_dir: str,
    report_path: str,
    golden: dict,
    entry_results: list[dict],
    failures: list[str],
    llm_unchanged: bool,
    consistent_count: int,
    outcome: str,
    budget_spec: dict,
    budget_report: dict,
    rollback_report: dict,
    started: float,
) -> dict:
    return {
        "schema": 1,
        "generated_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "tool_version": TOOL_VERSION,
        "manifest": {
            "path": _display_path(manifest_path),
            "sha256": manifest_sha,
            "entries": len(entries),
        },
        "manifest_sha256": manifest_sha,
        "out_dir": _display_path(out_dir),
        "report_path": _display_path(report_path),
        "protocol": _report_protocol(args, budget_spec),
        "checks": {
            "language_golden": golden,
            "llm_usage": {"unchanged": llm_unchanged},
        },
        "budget": budget_report,
        "rollback": rollback_report,
        "entries": entry_results,
        "summary": _report_summary(
            entry_results, consistent_count, golden, llm_unchanged, budget_report, rollback_report
        ),
        "failures": failures,
        "outcome": outcome,
        "runtime": {"total_s": round(time.perf_counter() - started, 3)},
    }


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    started = time.perf_counter()
    manifest_path = (
        os.path.abspath(args.manifest) if args.manifest else os.path.abspath(_default_manifest())
    )
    entries, manifest_sha = _load_manifest(manifest_path)
    modes = _resolve_generate(entries, args.generate)
    try:
        budget_spec = _evalpolicy.budget_spec(args.budget)
    except ValueError as exc:
        raise _errors.ToolError(f"error: budget: {exc}", 2) from exc
    out_dir = os.path.abspath(args.out_dir) if args.out_dir else _default_out_dir()
    _validate_out_dir(entries, out_dir)
    _ensure_dir(out_dir)
    stem = _unique_report_stem(out_dir)
    report_path = os.path.join(out_dir, f"{stem}.json")
    run_dir = os.path.join(out_dir, stem)
    diffs_dir, runs_dir, work_dir = (
        os.path.join(run_dir, folder) for folder in ("diffs", "runs", "work")
    )
    for folder in (diffs_dir, runs_dir, work_dir):
        _ensure_dir(folder)
    golden, entry_results = _evaluate_all(entries, modes, runs_dir, work_dir, diffs_dir)
    budget_report, rollback_report = _evalpolicy.summarize_policy(
        budget_spec, golden, entry_results
    )
    failures, llm_unchanged, consistent_count, outcome = _collect_checks(
        golden, entry_results, budget_report
    )
    report = _build_report(
        args,
        manifest_path,
        manifest_sha,
        entries,
        out_dir,
        report_path,
        golden,
        entry_results,
        failures,
        llm_unchanged,
        consistent_count,
        outcome,
        budget_spec,
        budget_report,
        rollback_report,
        started,
    )
    _fsutil.write_text(report_path, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_summary(report)
    return 0 if outcome == "ok" else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
