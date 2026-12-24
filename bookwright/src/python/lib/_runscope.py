#!/usr/bin/env python3
"""Controlled-run chapter scope, budget gate and append-only run ledger.

One module owns the three facts a paid chapter run needs before and during a call:

  scope   which chapter may reach a provider; a call from any other chapter (or
          from an unbound context) is refused before the provider is contacted;
  budget  configured ceilings for calls, tokens and cost; the check runs both
          before a run (`audit/paid_gate.py`) and before every provider call;
  ledger  the JSONL record under `data/tmp/` (path passed via `BOOK_RUN_LEDGER`)
          with per-call scope/chapter/tokens/cost/duration, rejected drafts,
          failures and gate results.

The environment carries the state across the benchmark and ingest child processes;
no configuration is hard-coded for one book.
"""

from __future__ import annotations

import contextlib
import functools
import json
import os
import time

from lib import _config, _fsutil

SCOPE_ENV = "BOOK_RUN_SCOPE"
SCOPE_CHAPTER_ENV = "BOOK_RUN_SCOPE_CHAPTER"
CONTROLLED_ENV = "BOOK_CONTROLLED_RUN"
LEDGER_ENV = "BOOK_RUN_LEDGER"
BUDGET_ENV = "BOOK_BUDGET_FILE"
_RUN_KEYS = (SCOPE_ENV, SCOPE_CHAPTER_ENV, CONTROLLED_ENV, LEDGER_ENV, BUDGET_ENV)

_CHAPTER_STACK: list[str] = []
_CALL_STARTED: float | None = None


class RunScopeError(RuntimeError):
    """A call or run was refused before any provider request was attempted."""


def _basename(value: object) -> str:
    return os.path.basename(str(value or "").strip())


@contextlib.contextmanager
def chapter_scope(value: object):
    """Bind the chapter whose rendering owns every LLM call inside the block."""
    _CHAPTER_STACK.append(_basename(value))
    try:
        yield
    finally:
        _CHAPTER_STACK.pop()


def current_chapter() -> str:
    """The chapter currently rendering in this process, or ''."""
    return _CHAPTER_STACK[-1] if _CHAPTER_STACK else ""


def scope_chapter() -> str:
    """The chapter this run is restricted to, or '' for an unscoped run."""
    return _basename(os.environ.get(SCOPE_CHAPTER_ENV, ""))


def controlled() -> bool:
    """Whether the process runs as a controlled command (no automatic retry)."""
    return os.environ.get(CONTROLLED_ENV) == "1"


def ledger_path() -> str:
    """Path of the run ledger when one is configured, else ''."""
    return os.environ.get(LEDGER_ENV, "")


def budget_active() -> bool:
    """Whether budget and failure guards must run in this process."""
    return bool(controlled() or ledger_path() or os.environ.get(BUDGET_ENV))


def guarded() -> bool:
    """Whether this process should record scope/chapter/duration on calls."""
    return bool(scope_chapter() or budget_active())


def env_for(
    chapter: str = "",
    budget: str = "",
    ledger: str = "",
    *,
    controlled_run: bool = False,
) -> dict[str, str]:
    """Environment variables that carry one controlled scope to child processes."""
    values: dict[str, str] = {}
    if chapter:
        values[SCOPE_ENV] = "chapter"
        values[SCOPE_CHAPTER_ENV] = _basename(chapter)
    if budget:
        values[BUDGET_ENV] = os.path.abspath(budget)
    if ledger:
        values[LEDGER_ENV] = os.path.abspath(ledger)
    if controlled_run:
        values[CONTROLLED_ENV] = "1"
    return values


@contextlib.contextmanager
def environment(
    chapter: str = "",
    budget: str = "",
    ledger: str = "",
    *,
    controlled_run: bool = False,
):
    """Apply the controlled-run environment to this process for one block."""
    values = env_for(chapter, budget, ledger, controlled_run=controlled_run)
    previous = {key: os.environ.get(key) for key in _RUN_KEYS}
    for key in _RUN_KEYS:
        os.environ.pop(key, None)
    os.environ.update(values)
    try:
        yield values
    finally:
        for key in _RUN_KEYS:
            value = previous[key]
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def scoped_by(key: str):
    """Decorate a chapter renderer so its LLM calls see the chapter being rendered."""

    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            chapter = kwargs.get(key)
            if chapter is None and args and isinstance(args[0], dict):
                chapter = args[0].get(key)
            with chapter_scope(chapter):
                return fn(*args, **kwargs)

        return inner

    return wrap


def check_chapter(explicit: str = "") -> str:
    """Resolve the call's chapter and refuse when it is outside the run scope."""
    name = _basename(explicit) or current_chapter()
    scope = scope_chapter()
    if scope and name != scope:
        where = name or "an unbound context"
        raise RunScopeError(f"chapter scope is {scope!r}; refusing LLM call from {where!r}")
    return name


def utcnow() -> str:
    from datetime import UTC, datetime  # noqa: PLC0415 - one timestamp field

    return datetime.now(UTC).isoformat(timespec="seconds")


def begin_call() -> None:
    """Mark the start of one provider attempt, for the ledger's duration field."""
    global _CALL_STARTED
    _CALL_STARTED = time.perf_counter()


def take_duration() -> float:
    """Seconds since ``begin_call`` (rounded), and clear the marker."""
    global _CALL_STARTED
    started = _CALL_STARTED
    _CALL_STARTED = None
    return round(time.perf_counter() - started, 3) if started is not None else 0.0


def call_meta(chapter: str = "", duration_s: float | None = None) -> dict:
    """Scope/chapter/duration fields shared by usage rows and the run ledger."""
    scoped = scope_chapter()
    name = _basename(chapter) or current_chapter() or scoped
    return {
        "kind": "call",
        "scope": "chapter" if scoped else "book",
        "chapter": name,
        "duration_s": round(duration_s, 3) if duration_s is not None else take_duration(),
    }


def append_row(row: dict, path: str = "") -> bool:
    """Append one JSONL row to the run ledger; never breaks a caller on I/O errors."""
    target = path or ledger_path()
    if not target:
        return False
    try:
        _fsutil.ensure_dir(target)
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        return True
    except OSError:
        return False


def read_ledger(path: str = "") -> list[dict]:
    """Rows of a run ledger; missing/unreadable files read as empty."""
    target = path or ledger_path()
    if not target or not os.path.isfile(target):
        return []
    rows: list[dict] = []
    try:
        with open(target, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except ValueError:
                    continue
                if isinstance(item, dict):
                    rows.append(item)
    except OSError:
        return []
    return rows


def _is_call(row: dict) -> bool:
    return row.get("kind") == "call" or (row.get("kind") is None and "prompt_tokens" in row)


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


def _unresolved_rejections(drafts: list[dict]) -> set[tuple[str, ...]]:
    """Attempt identities rejected without a matching accepted repair.

    A prompt digest is the attempt identity: two same-kind section drafts rejected on
    different prompts stay two unresolved rejections even when a later accepted draft
    shares their chapter and task. An accepted row whose `repair_of` matches the rejected
    prompt resolves it; a rejected repair attempt does not add another original draft.
    Legacy rows without a prompt digest keep the latest-per-(chapter, task) reading.
    """
    accepted_repairs = {
        str(row.get("repair_of") or "")
        for row in drafts
        if row.get("accepted") is True and row.get("repair_of")
    }
    unresolved: set[tuple[str, ...]] = set()
    legacy_latest: dict[tuple[str, str], dict] = {}
    for row in drafts:
        prompt = str(row.get("prompt") or "")
        if not prompt:
            legacy_latest[(str(row.get("chapter") or ""), str(row.get("task") or ""))] = row
            continue
        if row.get("accepted") is not False or row.get("repair_of"):
            continue
        if prompt not in accepted_repairs:
            unresolved.add(("prompt", prompt))
    for (chapter, task), row in legacy_latest.items():
        if row.get("accepted") is False:
            unresolved.add(("legacy", chapter, task))
    return unresolved


def unresolved_rejected_drafts(rows: list[dict]) -> int:
    """Count unresolved draft rejections (same rule as summarize)."""
    return len(_unresolved_rejections([row for row in rows if row.get("kind") == "draft"]))


def summarize(rows: list[dict]) -> dict:
    """Aggregate ledger rows into the report's accounting block."""
    calls = [row for row in rows if _is_call(row)]
    drafts = [row for row in rows if row.get("kind") == "draft"]
    gates = [row for row in rows if row.get("kind") == "gate"]
    refusals = [row for row in rows if row.get("kind") == "refusal"]
    blocking = [
        row
        for row in rows
        if row.get("kind") in ("failure", "refusal") or (_is_call(row) and row.get("ok") is False)
    ]
    rejected_attempts = sum(1 for row in drafts if row.get("accepted") is False)
    unresolved = _unresolved_rejections(drafts)
    unresolved_rejections = len(unresolved)
    prompt = sum(_int(row.get("prompt_tokens")) for row in calls)
    completion = sum(_int(row.get("completion_tokens")) for row in calls)
    cost = 0.0
    currency = None
    duration = 0.0
    for row in calls:
        amount = row.get("cost_display")
        if amount is None:
            amount = row.get("cost")
        cost += _float(amount)
        currency = row.get("display_currency") or row.get("currency") or currency
        duration += _float(row.get("duration_s"))
    return {
        "rows": len(rows),
        "calls": len(calls),
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "tokens": prompt + completion,
        "cost": round(cost, 6),
        "currency": currency,
        "duration_s": round(duration, 3),
        "drafts": len(drafts),
        "rejected_drafts": unresolved_rejections,
        "rejected_attempts": rejected_attempts,
        "refusals": len(refusals),
        "failures": [
            {
                "error": str(
                    row.get("error")
                    or ("run refused" if row.get("kind") == "refusal" else "provider failure")
                ),
                "at": str(row.get("at") or ""),
                "chapter": str(row.get("chapter") or ""),
                "scenario": str(row.get("scenario") or ""),
                "kind": "refusal" if row.get("kind") == "refusal" else "failure",
            }
            for row in blocking
        ],
        "gates": [{"name": str(row.get("name") or ""), "ok": row.get("ok")} for row in gates],
    }


def prior_failure(
    rows: list[dict],
    *,
    include_refusals: bool = True,
    include_drafts: bool = True,
) -> str:
    """Blocking reason already recorded in the ledger, or ''.

    Paid-gate preflight treats refusals and rejected drafts as blocking history;
    in-process call authorization only halts on provider failures so one rejected
    draft can fall back while the run continues.
    """
    drafts = [row for row in rows if row.get("kind") == "draft"]
    unresolved = _unresolved_rejections(drafts)
    for row in reversed(rows):
        kind = row.get("kind")
        if kind == "failure" or (_is_call(row) and row.get("ok") is False):
            return str(row.get("error") or "provider failure")
        if include_refusals and kind == "refusal":
            return str(row.get("error") or "run refused")
        if include_drafts and kind == "draft" and row.get("accepted") is False:
            prompt = str(row.get("prompt") or "")
            if prompt and ("prompt", prompt) not in unresolved:
                continue
            problems = row.get("problems")
            detail = (
                "; ".join(str(item) for item in problems)
                if isinstance(problems, list)
                else str(problems or "")
            )
            return str(row.get("error") or f"prior draft rejected: {detail or 'rejected'}")
    return ""


def record_refusal(reason: str, scenario: str = "", chapter: str = "") -> dict:
    """Append a refusal row (zero tokens/cost) so a blocked path stays auditable."""
    row = {
        "at": utcnow(),
        "kind": "refusal",
        "scope": "chapter" if scope_chapter() else "book",
        "chapter": _basename(chapter) or current_chapter() or scope_chapter(),
        "scenario": scenario,
        "error": reason,
        "duration_s": 0.0,
    }
    append_row(row)
    return row


def record_failure(
    provider: str,
    scenario: str,
    error: str,
    chapter: str = "",
    duration_s: float | None = None,
) -> dict:
    """Append one provider failure row; a later call sees it and refuses to retry."""
    row = {
        "at": utcnow(),
        "kind": "failure",
        "provider": provider,
        "scenario": scenario,
        "scope": "chapter" if scope_chapter() else "book",
        "chapter": _basename(chapter) or current_chapter() or scope_chapter(),
        "error": error,
        "duration_s": round(duration_s, 3) if duration_s is not None else take_duration(),
    }
    append_row(row)
    return row


def _number(value: object, kind: str) -> int | float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"budget {kind} must be a number")
    if value < 0:
        raise ValueError(f"budget {kind} must be non-negative")
    return int(value) if kind in ("max_calls", "max_tokens") else float(value)


def display_currency() -> str:
    """Currency the reports use, read without importing the LLM client."""
    try:
        data = json.loads(_fsutil.read_text_raw(_config.config_path("llm_pricing.json")))
        return str(data.get("display_currency") or "CNY")
    except (OSError, ValueError, TypeError):
        return "CNY"


def load_budget(path: str = "") -> dict:
    """Read a budget table from `--budget`, `BOOK_BUDGET_FILE` or llm_settings.json.

    A standalone budget file may hold the keys directly or under a `budget` object;
    llm_settings.json uses its `budget` table. Missing keys stay unlimited; an explicit
    zero ceiling refuses every call.
    """
    source = path or os.environ.get(BUDGET_ENV, "")
    table: object = {}
    if source:
        target = os.path.abspath(source)
        try:
            data = json.loads(_fsutil.read_text_raw(target))
        except OSError as exc:
            raise ValueError(f"cannot read budget {target}: {exc}") from exc
        except ValueError as exc:
            raise ValueError(f"invalid budget JSON in {target}: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError(f"budget {target} is not a JSON object")
        table = data.get("budget") if isinstance(data.get("budget"), dict) else data
    else:
        target = _config.config_path("llm_settings.json")
        try:
            data = json.loads(_fsutil.read_text_raw(target))
        except (OSError, ValueError):
            data = {}
        raw = data.get("budget") if isinstance(data, dict) else {}
        table = raw if isinstance(raw, dict) else {}
    if not isinstance(table, dict):
        table = {}
    return {
        "source": target,
        "configured": bool(table),
        "max_calls": _number(table.get("max_calls"), "max_calls"),
        "max_tokens": _number(table.get("max_tokens"), "max_tokens"),
        "max_cost": _number(table.get("max_cost"), "max_cost"),
        "currency": display_currency(),
    }


def budget_reasons(
    limits: dict,
    rows: list[dict],
    *,
    projected_calls: int = 0,
    projected_tokens: int = 0,
    projected_cost: float = 0.0,
) -> list[str]:
    """Reasons any configured ceiling would be exceeded by a projected call."""
    used = summarize(rows)
    values = (
        ("max_calls", used["calls"], projected_calls),
        ("max_tokens", used["tokens"], projected_tokens),
        ("max_cost", used["cost"], projected_cost),
    )
    reasons: list[str] = []
    for key, current, projected in values:
        limit = limits.get(key)
        if limit is None:
            continue
        if limit == 0:
            reasons.append(f"budget {key}=0 allows no calls")
            continue
        if current >= limit:
            reasons.append(f"budget {key} exhausted: used {current} of {limit}")
            continue
        if current + projected > limit:
            reasons.append(
                f"budget {key} would be exceeded: used {current} + projected {projected} > {limit}"
            )
    return reasons


def budget_report(limits: dict, rows: list[dict]) -> dict:
    """Configured ceilings plus current ledger usage, for gate decisions and reports."""
    used = summarize(rows)
    return {
        "source": limits.get("source"),
        "configured": bool(limits.get("configured")),
        "limits": {
            "max_calls": limits.get("max_calls"),
            "max_tokens": limits.get("max_tokens"),
            "max_cost": limits.get("max_cost"),
        },
        "used": {
            "calls": used["calls"],
            "tokens": used["tokens"],
            "cost": used["cost"],
            "currency": used["currency"] or limits.get("currency"),
        },
        "currency": limits.get("currency"),
    }


def authorize(
    chapter: str = "",
    resolved: dict | None = None,
    prompt: str = "",
    model: str | None = None,
) -> str:
    """Gate one LLM call on chapter scope, prior failure and budget before sending it."""
    try:
        name = check_chapter(chapter)
    except RunScopeError as exc:
        record_refusal(str(exc), chapter=chapter)
        raise
    rows = read_ledger()
    failure = prior_failure(rows, include_refusals=False, include_drafts=False)
    if controlled() and failure:
        reason = f"controlled run halted after prior failure: {failure}"
        record_refusal(reason, chapter=name)
        raise RunScopeError(reason)
    if not budget_active():
        return name
    try:
        limits = load_budget()
    except ValueError as exc:
        reason = f"budget invalid: {exc}"
        record_refusal(reason, chapter=name)
        raise RunScopeError(reason) from exc
    projected_tokens = 0
    projected_cost = 0.0
    if resolved:
        from lib import _llm  # noqa: PLC0415 - lazy: _llm imports this module

        params = resolved.get("settings") or {}
        max_tokens = int(params.get("max_tokens") or 2048)
        prompt_tokens = _llm.estimate_tokens(prompt)
        projected_tokens = prompt_tokens + max_tokens
        spec = resolved.get("spec") or {}
        provider = str(resolved.get("provider") or "")
        model_name = _llm._model_for(provider, spec, model)
        cost = _llm.cost_of(model_name, prompt_tokens, max_tokens)
        if cost is not None:
            shown = _llm.convert(cost, _llm.pricing().get("currency", "USD"))
            projected_cost = float(shown if shown is not None else cost)
    reasons = budget_reasons(
        limits,
        rows,
        projected_calls=1,
        projected_tokens=projected_tokens,
        projected_cost=projected_cost,
    )
    if reasons:
        reason = "budget refused: " + "; ".join(reasons)
        scenario = str(((resolved or {}).get("settings") or {}).get("scenario") or "")
        record_refusal(reason, scenario=scenario, chapter=name)
        raise RunScopeError(reason)
    return name


def chapter_snapshot(cfg) -> dict[str, str]:
    """Current text of every declared chapter, keyed by path, for scope diffing."""
    snapshot: dict[str, str] = {}
    for path in cfg.chapter_files(include_cover=False):
        try:
            snapshot[path] = _fsutil.read_text_raw(path) if os.path.isfile(path) else ""
        except OSError:
            snapshot[path] = ""
    return snapshot


def chapter_scope_report(cfg, before: dict[str, str], chapter: str) -> dict:
    """Which chapters the run changed, which stayed put, and any scope violation."""
    after = chapter_snapshot(cfg)
    paths = sorted(set(before) | set(after))

    def rel(path: str) -> str:
        try:
            return os.path.relpath(path, cfg.manuscript_dir).replace(os.sep, "/")
        except ValueError:  # pragma: no cover - different drive on Windows
            return path

    changed = [rel(path) for path in paths if before.get(path, "") != after.get(path, "")]
    all_names = [rel(path) for path in paths]
    target = _basename(chapter)
    violations = [name for name in changed if target and name != target]
    return {
        "mode": "chapter" if target else "book",
        "chapter": target or None,
        "allowed_llm_chapters": [target] if target else None,
        "changed_chapters": changed,
        "unchanged_chapters": [name for name in all_names if name not in changed],
        "affected_files": changed,
        "scope_violations": violations,
    }
