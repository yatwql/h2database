#!/usr/bin/env python3
"""LLM access layer: configuration, provider routing and a thin client.

Configuration lives in two files so policy and secrets stay separate:

  data/config/llm_provider.json   providers, models, routing (scenario/book/chapter)
  data/config/llm_settings.json   generation parameters per scenario/book/chapter

Secrets come from two places, resolved in this order:

  1. the environment variable named by the provider entry (``api_key_env``)
  2. ``data/config/llm_key.json`` (gitignored, shape: ``{"keys": {provider: key}}``)

Nothing secret is ever committed: ``llm_key.json`` is ignored by git and the
``llm_policy`` gate fails if a key file is tracked. The shipped config points
at real providers; a ``kind: mock`` entry can be added for offline runs and is
what the test fixtures use.

Routing precedence: chapter > book > scenario > default_provider.
"""

from __future__ import annotations

import contextlib
import http.client
import json
import os
import time
from datetime import UTC
from urllib.parse import urlsplit

from lib import _fsutil, _llm_status, _log, _runscope
from lib._llm_wire import (
    _anthropic_text,
    _anthropic_thinking,
    _has_reported_usage,
    _openai_text,
    _provider_error,
    _provider_headers,
    _response_usage,
    _safe_float,
    _safe_int,
    _thinking_only,
    estimate_tokens,
)


def _conf():
    """The active book's config, resolved per call."""
    from lib import _config as config_module  # noqa: PLC0415 - resolved per call

    return config_module


def provider_path() -> str:
    """LLM routing table of the active book (resolved per call, not at import)."""
    return os.path.join(_conf().current().config_dir, "llm_provider.json")


def settings_path() -> str:
    """LLM generation settings of the active book."""
    return os.path.join(_conf().current().config_dir, "llm_settings.json")


class LLMError(RuntimeError):
    """Raised when a provider cannot be used (missing config or credentials)."""


def _load(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except OSError as exc:
        raise LLMError(f"missing LLM config: {path}") from exc
    except json.JSONDecodeError as exc:
        raise LLMError(f"invalid JSON in {path}: {exc}") from exc


def providers() -> dict:
    """Provider table with routing rules."""
    return _load(provider_path())


def settings() -> dict:
    """Generation settings per scenario/book/chapter."""
    return _load(settings_path())


def _pick(mapping: dict | None, key: str | None) -> str | None:
    if not mapping or not key:
        return None
    return mapping.get(key)


def resolve(scenario: str, book: str | None = None, chapter: str | None = None) -> dict:
    """Resolve provider + parameters for one call (chapter > book > scenario)."""
    cfg = providers()
    routing = cfg.get("routing") or {}
    entry = (
        _pick(routing.get("chapter"), chapter)
        or _pick(routing.get("book"), book)
        or _pick(routing.get("scenario"), scenario)
    )
    thinking_route = None
    if isinstance(entry, dict):
        thinking_route = entry.get("thinking")
        provider = entry.get("provider")
    else:
        provider = entry
    provider = provider or cfg.get("default_provider")
    if not provider:
        raise LLMError("no provider resolved and no default_provider configured")
    spec = (cfg.get("providers") or {}).get(provider)
    if spec is None:
        raise LLMError(f"unknown provider {provider!r}")

    cfg_settings = settings()
    merged = {
        **(cfg_settings.get("defaults") or {}),
        **((cfg_settings.get("scenarios") or {}).get(scenario) or {}),
        **((cfg_settings.get("books") or {}).get(book or "") or {}),
        **((cfg_settings.get("chapters") or {}).get(chapter or "") or {}),
    }
    thinking = (
        thinking_route
        or ((cfg_settings.get("thinking") or {}).get(chapter or ""))
        or ((cfg_settings.get("thinking") or {}).get(book or ""))
        or ((cfg_settings.get("thinking") or {}).get(scenario))
        or merged.get("thinking")
        or "low"
    )
    levels = cfg.get("thinking_levels") or ["off", "low", "medium", "high"]
    if thinking not in levels:
        raise LLMError(f"unknown thinking level {thinking!r}; expected one of {levels}")
    merged["thinking"] = thinking
    return {"provider": provider, "spec": spec, "settings": merged}


def _ordered_providers(preferred: str) -> list[str]:
    """Preferred provider first, then the rest by ascending ``priority``."""
    table = providers().get("providers") or {}
    others = sorted(
        (name for name in table if name != preferred),
        key=lambda name: (table[name].get("priority", 100), name),
    )
    return [preferred, *others]


_LAST_CALL: dict[str, float] = {}


def _respect_pacing(provider: str, spec: dict) -> None:
    """Honour a provider's declared min_interval (subscription endpoints).

    This is honest client-side throttling: the provider's own pacing numbers are
    applied before the request instead of hammering the endpoint.
    """
    pacing = spec.get("pacing") or {}
    interval = _safe_float(pacing.get("min_interval"))
    if interval <= 0:
        return
    previous = _LAST_CALL.get(provider)
    now = time.monotonic()
    if previous is not None and now - previous < interval:
        time.sleep(interval - (now - previous))
    _LAST_CALL[provider] = time.monotonic()


def _mock(prompt: str, spec: dict, params: dict) -> str:
    """Deterministic offline answer: enough to exercise the pipeline."""
    return (
        f"[mock:{spec.get('kind', 'mock')}/{params.get('thinking', 'low')}] "
        f"{prompt.strip()[:80]} …（{params.get('max_tokens', 0)} tokens 预算）"
    )


def _post_json(
    url: str, payload: dict, api_key: str, timeout: float, headers: dict | None = None
) -> dict:
    """POST JSON to an https endpoint and return the decoded response."""
    parts = urlsplit(url)
    if parts.scheme != "https":
        raise LLMError(f"provider endpoint must be https: {url}")
    body = json.dumps(payload).encode("utf-8")
    headers = dict(
        headers or {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
    )
    connection = http.client.HTTPSConnection(
        parts.hostname or "", parts.port or 443, timeout=timeout
    )
    try:
        connection.request("POST", parts.path or "/", body=body, headers=headers)
        response = connection.getresponse()
        raw = response.read()
    except OSError as exc:
        raise LLMError(f"provider request failed: {exc}") from exc
    finally:
        connection.close()
    try:
        return json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise LLMError(f"provider returned invalid JSON: {exc}") from exc


def key_file() -> dict:
    """Contents of the local key file (empty when it is absent)."""
    path = _conf().key_file()
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _key_block(provider: str, spec: dict) -> dict:
    """Credential block for a provider (``providers.<ref>`` in the key file)."""
    data = key_file()
    ref = spec.get("credentials_ref") or provider
    block = (data.get("providers") or {}).get(ref)
    if isinstance(block, dict):
        return block
    flat = data.get("keys") or {}
    return {"api_key": flat.get(provider, "")} if flat else {}


def _api_key(provider: str, spec: dict) -> str:
    """Environment variable first, then the gitignored key file."""
    env_name = spec.get("api_key_env")
    if env_name:
        value = os.environ.get(env_name, "")
        if value:
            return value
    block = _key_block(provider, spec)
    if block.get("api_key"):
        return str(block["api_key"])
    return str((key_file().get("keys") or {}).get(provider, "") or "")


def _model_for(provider: str, spec: dict, override: str | None = None) -> str:
    """Caller override > key-file override > the provider's configured model."""
    if override:
        return override
    block = _key_block(provider, spec)
    if block.get("model"):
        return str(block["model"])
    models = spec.get("models") or [""]
    return str(models[0] or "")


def _endpoint_for(provider: str, spec: dict) -> str:
    """Provider config is authoritative; a key-file endpoint is an override."""
    block = _key_block(provider, spec)
    return str(block.get("endpoint") or spec.get("base_url") or "").rstrip("/")


_UNSUPPORTED_THINKING: set[tuple[str, str]] = set()


def _record_failed_response(
    provider: str,
    model: str,
    scenario: str,
    prompt: str,
    body: object,
    params: dict,
    stop_reason: str,
    error: str,
) -> None:
    """Record a failed response without charging estimated tokens for error envelopes.

    A real response that reported usage (for example a thinking-only reply truncated at
    `max_tokens`) keeps its provider-reported tokens. An error envelope has no usage
    block: it is recorded with an error flag, zero tokens and zero cost so it cannot
    inflate token or budget totals.
    """
    try:
        if _has_reported_usage(body):
            usage = body.get("usage") if isinstance(body, dict) else {}
            prompt_tokens, completion_tokens = _response_usage(
                usage, prompt, "", params, stop_reason
            )
            _record(provider, model, scenario, prompt_tokens, completion_tokens, error=error)
        else:
            _record(provider, model, scenario, 0, 0, error=error, billed=False)
    except Exception:  # accounting must never replace the provider failure
        LOG.debug("cannot record failed provider response", exc_info=True)


def _provider_text(
    data: object,
    extract,
    provider: str,
    model: str,
    scenario: str,
    prompt: str,
    params: dict,
    stop_reason: str,
) -> str:
    """Extract answer text; a malformed or empty body is recorded then refused."""
    try:
        text = extract(data)
    except (KeyError, IndexError, TypeError) as exc:
        detail = _provider_error(data)
        message = (
            f"unexpected provider response: {detail}" if detail else "unexpected provider response"
        )
        _record_failed_response(
            provider, model, scenario, prompt, data, params, stop_reason, message
        )
        raise LLMError(f"{message}: {data!r}") from exc
    if not text:
        detail = _provider_error(data)
        message = (
            f"provider returned no text (stop_reason={stop_reason})"
            if stop_reason
            else "provider returned no text"
        )
        if detail:
            message += f": {detail}"
        _record_failed_response(
            provider, model, scenario, prompt, data, params, stop_reason, message
        )
        raise LLMError(f"{message}: {data!r}")
    return str(text)


def _send_anthropic(
    prompt: str,
    provider: str,
    spec: dict,
    api_key: str,
    model_name: str,
    params: dict,
    switch: dict,
) -> tuple[dict, dict, str]:
    """POST one Anthropic Messages payload and return (payload, body, stop_reason)."""
    request = {
        "model": model_name,
        "max_tokens": params.get("max_tokens", 2048),
        "temperature": params.get("temperature", 0.3),
        "messages": [{"role": "user", "content": prompt}],
        "thinking": switch,
    }
    headers = _provider_headers(
        provider,
        spec,
        {
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": spec.get("anthropic_version", "2023-06-01"),
        },
    )
    body = _post_json(
        _endpoint_for(provider, spec) + "/v1/messages",
        request,
        api_key,
        _safe_float(params.get("timeout_s"), 60.0) or 60.0,
        headers=headers,
    )
    return request, body, str(body.get("stop_reason") or "")


def _complete_anthropic(
    prompt: str, provider: str, spec: dict, params: dict, model: str | None
) -> str:
    """Anthropic Messages API (``/v1/messages``) with x-api-key auth."""
    api_key = _api_key(provider, spec)
    if not api_key:
        raise LLMError(
            f"provider {provider!r} has no key: set "
            f"${spec.get('api_key_env')} or add it to "
            f"data/config/llm_key.json"
        )
    model_name = _model_for(provider, spec, model)
    key = (provider, model_name)
    thinking = (
        {"type": "disabled"} if key in _UNSUPPORTED_THINKING else _anthropic_thinking(params, spec)
    )
    scenario = str(params.get("scenario", ""))
    _payload, data, stop_reason = _send_anthropic(
        prompt, provider, spec, api_key, model_name, params, thinking
    )
    if (
        _thinking_only(data, stop_reason)
        and thinking.get("type") == "enabled"
        and not _runscope.controlled()
    ):
        # The model ignored the thinking budget and spent max_tokens without an answer.
        # Record the real response, remember the model cannot think explicitly, and
        # retry once with thinking disabled so review/high calls still complete.
        _record_failed_response(
            provider,
            model_name,
            scenario,
            prompt,
            data,
            params,
            stop_reason,
            f"thinking-only response (stop_reason={stop_reason}); retrying disabled",
        )
        _UNSUPPORTED_THINKING.add(key)
        _payload, data, stop_reason = _send_anthropic(
            prompt, provider, spec, api_key, model_name, params, {"type": "disabled"}
        )
    text = _provider_text(
        data, _anthropic_text, provider, model_name, scenario, prompt, params, stop_reason
    )
    prompt_tokens, completion_tokens = _response_usage(
        data.get("usage") or {}, prompt, text, params, stop_reason
    )
    _record(provider, model_name, scenario, prompt_tokens, completion_tokens)
    return text


def _attempt_replay(prompt: str, spec: dict, params: dict) -> str:
    """One scripted replay-provider attempt (offline fixture, no network)."""
    from lib import _llm_replay

    try:
        return _llm_replay.response(prompt, spec, params)
    except ValueError as exc:
        raise LLMError(str(exc)) from exc


def _attempt(prompt: str, provider: str, spec: dict, params: dict, model: str | None) -> str:
    """One provider attempt (mock / replay / anthropic / openai-compatible)."""
    replay_env = os.environ.get("BOOKWRIGHT_LLM_REPLAY", "")
    if replay_env:
        spec = {**spec, "kind": "replay", "replay_file": replay_env}
    kind = spec.get("kind", "mock")
    if kind == "mock":
        return _mock(prompt, spec, params)
    if kind == "replay":
        return _attempt_replay(prompt, spec, params)

    _respect_pacing(provider, spec)
    if kind == "anthropic":
        return _complete_anthropic(prompt, provider, spec, params, model)

    api_key = _api_key(provider, spec)
    if not api_key:
        hint = spec.get("api_key_env") or "llm_key.json"
        raise LLMError(
            f"provider {provider!r} has no key: "
            f"set ${spec.get('api_key_env')} or add it to "
            f"data/config/llm_key.json ({hint})"
        )

    payload = {
        "model": _model_for(provider, spec, model),
        "messages": [{"role": "user", "content": prompt}],
        "temperature": params.get("temperature", 0.3),
        "max_tokens": params.get("max_tokens", 2048),
    }
    if spec.get("supports_thinking") is not False:
        payload["reasoning_effort"] = params.get("thinking", "low")
    headers = _provider_headers(
        provider,
        spec,
        {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
    )
    data = _post_json(
        _endpoint_for(provider, spec) + "/chat/completions",
        payload,
        api_key,
        _safe_float(params.get("timeout_s"), 60.0) or 60.0,
        headers=headers,
    )
    stop_reason = (
        str(data.get("choices", [{}])[0].get("finish_reason") or "")
        if isinstance(data, dict) and data.get("choices")
        else ""
    )
    scenario = str(params.get("scenario", ""))
    text = _provider_text(
        data, _openai_text, provider, payload["model"], scenario, prompt, params, stop_reason
    )
    prompt_tokens, completion_tokens = _response_usage(
        data.get("usage") or {}, prompt, text, params, stop_reason
    )
    _record(provider, payload["model"], scenario, prompt_tokens, completion_tokens)
    return text


LOG = _log.get_logger("llm")


def pricing_path() -> str:
    """Resolved per call: the book root can change (fixtures, multi-book)."""
    return _conf().config_path("llm_pricing.json")


def usage_log() -> str:
    """The book's spend ledger: append-only, in `state/`, never pruned with the logs.

    A log rotates at midnight and is deleted after the retention window; a spend record
    that disappears with it cannot answer what a book cost to produce. It also sits
    beside the call ledger (`state/llm-ledger.jsonl`), so the two halves of one account
    are read from one directory. A file written by an older build under `logs/` is moved
    once rather than abandoned.
    """
    path = os.path.join(_conf().current().state_dir(), "llm-usage.jsonl")
    legacy = os.path.join(_conf().BOOK_ROOT, "logs", "llm-usage.jsonl")
    if os.path.exists(legacy) and not os.path.exists(path):
        try:
            _fsutil.ensure_dir(path)
            os.replace(legacy, path)
        except OSError:  # a read-only tree: keep reading the old place
            return legacy
    return path


_last_usage: dict = {}
_totals: dict = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "cost": 0.0}
# `None` means no session was started; a list tracks one (path, cursor) per book ledger.
_SESSION_CURSORS: list[tuple[str, int]] | None = None


def pricing() -> dict:
    """Model price table, or an empty table when the book ships none."""
    path = pricing_path()
    if not os.path.isfile(path):
        return {}
    try:
        return _load(path)
    except LLMError:
        return {}


def price_of(model: str) -> dict:
    """Price entry for one model, empty when unpriced.

    Exact names win; a key ending in ``-`` is a prefix rule for dated variants
    (``claude-sonnet-5-`` covers ``claude-sonnet-5-5-20260928``), longest first.
    """
    models = pricing().get("models") or {}
    if model in models:
        return models[model] or {}
    candidates = sorted(
        (key for key in models if key.endswith("-") and model.startswith(key)),
        key=len,
        reverse=True,
    )
    return (models[candidates[0]] or {}) if candidates else {}


def cost_of(model: str, prompt_tokens: int, completion_tokens: int) -> float | None:
    """Cost of one call in the pricing file's currency; None when unpriced."""
    entry = price_of(model)
    if not entry:
        return None
    return (
        prompt_tokens * _safe_float(entry.get("input_per_mtok"))
        + completion_tokens * _safe_float(entry.get("output_per_mtok"))
    ) / 1_000_000


def estimate(prompt: str, scenario: str = "chapter-draft") -> dict:
    """Pre-run guess: prompt tokens now, completion up to the scenario budget."""
    resolved = resolve(scenario)
    budget = _safe_int(resolved["settings"].get("max_tokens"), 2048) or 2048
    prompt_tokens = estimate_tokens(prompt)
    model = _model_for(resolved["provider"], providers()["providers"][resolved["provider"]])
    low = cost_of(model, prompt_tokens, budget // 2)
    high = cost_of(model, prompt_tokens, budget)
    return {
        "model": model,
        "prompt_tokens": prompt_tokens,
        "max_tokens": budget,
        "cost_low": convert(low, pricing().get("currency", "USD")) if low is not None else None,
        "cost_high": convert(high, pricing().get("currency", "USD")) if high is not None else None,
        "currency": display_currency(),
    }


SYMBOLS = {"CNY": "¥", "USD": "$", "EUR": "€"}


def display_currency() -> str:
    """Currency the reports are shown in (default CNY)."""
    return str(pricing().get("display_currency") or "CNY")


def fx_rates() -> dict:
    """Currency -> CNY anchor. A missing rate means "no conversion known"."""
    rates = dict(pricing().get("fx") or {})
    rates.setdefault("CNY", 1.0)
    return rates


def convert(value: float, source: str, target: str | None = None) -> float | None:
    """Convert between currencies through the CNY anchor; None when unknown."""
    target = target or display_currency()
    if source == target:
        return value
    rates = fx_rates()
    if source not in rates or target not in rates:
        return None
    return value * rates[source] / rates[target]


def _money(value: float | None, currency: str | None = None) -> str:
    """Format an amount in the display currency, naming the model's own one too."""
    if value is None:
        return "未定价"
    source = currency or display_currency()
    shown = display_currency()
    converted = convert(value, source, shown)
    if converted is None:
        return f"{value:.4f} {source}"
    symbol = SYMBOLS.get(shown, "")
    return f"{symbol}{converted:.4f}" + ("" if symbol else f" {shown}")


def _record(
    provider: str,
    model: str,
    scenario: str,
    prompt_tokens: int,
    completion_tokens: int,
    *,
    error: str = "",
    billed: bool = True,
    chapter: str = "",
    duration_s: float | None = None,
) -> None:
    """Remember one call: module totals, a one-line log row, and the last usage.

    A provider response that arrived and failed validation still spent tokens; `error`
    marks that row as a failed attempt while keeping the same accounting path. An error
    envelope that reported no usage passes `billed=False`: it stays visible in the ledger
    at zero tokens and zero cost and never reaches the daily budget.
    """
    if not billed:
        prompt_tokens = 0
        completion_tokens = 0
    cost = cost_of(model, prompt_tokens, completion_tokens) if billed else 0.0
    currency = pricing().get("currency", "USD")
    shown_currency = display_currency()
    cost_display = (convert(cost, currency) if cost is not None else None) if billed else 0.0
    global _last_usage
    _last_usage = {
        "provider": provider,
        "model": model,
        "scenario": scenario,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost": cost,
        "currency": currency,
        "cost_display": cost_display,
        "display_currency": shown_currency,
        **_runscope.call_meta(chapter, duration_s),
    }
    _totals["calls"] += 1
    _totals["prompt_tokens"] += prompt_tokens
    _totals["completion_tokens"] += completion_tokens
    _totals["cost"] += cost_display or 0.0
    row = {"at": _utcnow(), **_last_usage}
    if error:
        row["ok"] = False
        row["error"] = error
    if not billed:
        row["billed"] = False
    try:
        log = usage_log()
        _fsutil.ensure_dir(log)
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        _runscope.append_row(row)
    except OSError as exc:  # pragma: no cover - a read-only log dir must not break a call
        LOG.debug("cannot record usage: %s", exc)


def _utcnow() -> str:
    from datetime import datetime

    return datetime.now(UTC).isoformat(timespec="seconds")


def usage_line() -> str:
    """One line for the result area: what this call cost, and what today costs."""
    if not _last_usage:
        return ""
    tokens = _last_usage["prompt_tokens"] + _last_usage["completion_tokens"]
    spent = _money(_last_usage["cost"], _last_usage["currency"])
    return (
        f"LLM：{_last_usage['model'] or '?'} 本次 {tokens} token"
        f"（入 {_last_usage['prompt_tokens']} / 出 {_last_usage['completion_tokens']}）"
        f" ≈ {spent}；今日累计 ≈ {_money(today_cost(), _last_usage['currency'])}"
    )


def take_totals() -> dict:
    """Snapshot the session totals, for diffing around a multi-call run."""
    return dict(_totals)


def usage_cursor() -> tuple[str, int]:
    """Where the append-only usage log ends now; child processes append past it."""
    path = ""
    try:
        path = usage_log()
        with open(path, encoding="utf-8") as fh:
            return path, sum(1 for _fh in fh)
    except Exception:
        return path, 0


def usage_since(cursor: tuple[str, int]) -> list[dict]:
    """Usage rows appended after ``cursor``, across the child process boundary."""
    path, start = cursor
    rows: list[dict] = []
    try:
        with open(path, encoding="utf-8") as fh:
            for index, line in enumerate(fh):
                if index < start:
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        return []
    return rows


def session_start() -> tuple[str, int]:
    """Mark where the active book's usage log stands at application launch.

    Switching books mid-session adds that book's ledger through ``session_track()``;
    one launch total spans every ledger it touched.
    """
    global _SESSION_CURSORS
    _SESSION_CURSORS = []
    try:
        cursor = usage_cursor()
    except Exception:
        return "", 0
    if cursor[0]:
        _SESSION_CURSORS.append(cursor)
    return cursor


def session_track() -> tuple[str, int] | None:
    """Register the active book's ledger from now if untracked; returns its cursor."""
    try:
        cursor = usage_cursor()
    except Exception:
        return None
    path, _start = cursor
    if not path:
        return cursor
    if _SESSION_CURSORS is not None and not any(
        known == path for known, _cursor in _SESSION_CURSORS
    ):
        _SESSION_CURSORS.append(cursor)
    return cursor


def session_rows() -> list[dict]:
    """Usage rows appended since ``session_start()``, across every tracked ledger."""
    if not _SESSION_CURSORS:
        return []
    rows: list[dict] = []
    for cursor in list(_SESSION_CURSORS):
        rows.extend(usage_since(cursor))
    return rows


def _safe_display_currency(default: str = "CNY") -> str:
    try:
        return display_currency()
    except Exception:
        return default


def _safe_money(value: float, currency: str | None = None) -> str:
    try:
        return _money(value, currency)
    except Exception:
        return "未定价"


def _rows_totals(rows: list[dict]) -> dict:
    prompt = sum(_safe_int(row.get("prompt_tokens")) for row in rows)
    completion = sum(_safe_int(row.get("completion_tokens")) for row in rows)
    currency = (rows[-1].get("display_currency") if rows else None) or _safe_display_currency()
    cost = 0.0
    unconverted: dict[str, float] = {}
    for row in rows:
        value = _safe_float(row.get("cost_display") or row.get("cost"))
        source = str(row.get("display_currency") or row.get("currency") or currency)
        if source == currency:
            cost += value
            continue
        try:
            converted = convert(value, source, currency)
        except Exception:
            converted = None
        if converted is None:
            unconverted[source] = unconverted.get(source, 0.0) + value
        else:
            cost += converted
    totals = {
        "calls": len(rows),
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "tokens": prompt + completion,
        "cost": cost,
        "currency": currency,
    }
    if unconverted:
        totals["unconverted_cost"] = unconverted
    return totals


def _session_cost_text(totals: dict) -> str:
    """Money cell for a session, keeping currencies that had no conversion rate."""
    parts = [_safe_money(totals.get("cost", 0.0), totals.get("currency"))]
    for source, amount in sorted((totals.get("unconverted_cost") or {}).items()):
        parts.append(_safe_money(amount, source))
    return " + ".join(parts)


def session_totals() -> dict:
    """Cumulative calls, tokens and cost since launch; never raises for the UI."""
    try:
        return _rows_totals(session_rows())
    except Exception:
        return {
            "calls": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "tokens": 0,
            "cost": 0.0,
            "currency": "CNY",
        }


def session_compact() -> str:
    """Compact cumulative usage line for UI headers; safe when LLM is unavailable."""
    totals = session_totals()
    if not totals["calls"]:
        return "本次启动：未调用"
    return (
        f"本次启动：{totals['calls']} 次调用 · {totals['tokens']} token"
        f" · ≈ {_session_cost_text(totals)}"
    )


def session_summary() -> str:
    """Full cumulative usage line since launch; safe when LLM is unavailable."""
    totals = session_totals()
    if not totals["calls"]:
        return "本次启动：未调用"
    return (
        f"本次启动：{totals['calls']} 次调用，{totals['tokens']} token"
        f"（入 {totals['prompt_tokens']} / 出 {totals['completion_tokens']}）"
        f" ≈ {_session_cost_text(totals)}"
    )


def log_session_usage() -> str:
    """Append the launch-to-exit usage line to the log; returns the line."""
    totals = session_totals()
    line = (
        f"LLM 本次应用启动到结束：{totals['calls']} 次调用，{totals['tokens']} token"
        f"（入 {totals['prompt_tokens']} / 出 {totals['completion_tokens']}）"
        f" ≈ {_session_cost_text(totals)}"
    )
    with contextlib.suppress(Exception):  # a broken log handler must not break exit
        LOG.info(line)
    return line


def summary_rows(rows: list[dict]) -> str:
    """One summary line built from the usage rows one run appended."""
    if not rows:
        return "LLM：本次未调用"
    prompt = sum(_safe_int(row.get("prompt_tokens")) for row in rows)
    completion = sum(_safe_int(row.get("completion_tokens")) for row in rows)
    tokens = prompt + completion
    cost = sum(_safe_float(row.get("cost_display") or row.get("cost")) for row in rows)
    currency = rows[-1].get("display_currency") or display_currency()
    return (
        f"LLM：本次 {len(rows)} 次调用，{tokens} token"
        f"（入 {prompt} / 出 {completion}）"
        f" ≈ {_money(cost, currency)}；今日累计 ≈ {_money(today_cost(), currency)}"
    )


def since(marker: dict) -> dict:
    """Calls, tokens and cost added since a ``take_totals()`` snapshot."""
    return {key: _totals[key] - marker.get(key, 0) for key in _totals}


def summary_line(marker: dict) -> str:
    """One line summarising everything a multi-call run spent."""
    delta = since(marker)
    if not delta["calls"]:
        return "LLM：本次未调用"
    tokens = delta["prompt_tokens"] + delta["completion_tokens"]
    currency = display_currency()
    return (
        f"LLM：本次 {delta['calls']} 次调用，{tokens} token"
        f"（入 {delta['prompt_tokens']} / 出 {delta['completion_tokens']}）"
        f" ≈ {_money(delta['cost'], currency)}；今日累计 ≈ "
        f"{_money(today_cost(), currency)}"
    )


def today_cost() -> float:
    """Sum of today's recorded calls, read from the usage log (survives restarts)."""
    path = usage_log()
    if not os.path.isfile(path):
        return 0.0
    today = _utcnow()[:10]
    total = 0.0
    try:
        for line in _fsutil.read_lines(path):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if str(row.get("at", "")).startswith(today):
                total += _safe_float(row.get("cost_display") or row.get("cost"))
    except OSError:
        return 0.0
    return total


def daily_limit() -> float:
    """Soft daily money ceiling from llm_settings.json (0 disables it)."""
    return _safe_float(settings().get("daily_cost_limit"))


def budget_line() -> str:
    """A warning line once today's spend reaches the configured ceiling."""
    limit = daily_limit()
    if not limit:
        return ""
    spent = today_cost()
    if spent < limit:
        return ""
    currency = display_currency()
    return (
        f"⚠ 今日 LLM 花费 ≈ {_money(spent, currency)} 已达上限 "
        f"{_money(limit, currency)}（llm_settings.json → daily_cost_limit）"
    )


def complete(
    prompt: str,
    scenario: str = "chapter-draft",
    book: str | None = None,
    chapter: str | None = None,
    model: str | None = None,
) -> str:
    """Send a prompt, falling back along the priority chain on failure."""
    resolved = resolve(scenario, book=book, chapter=chapter)
    try:
        chapter_name = _runscope.authorize(chapter or "", resolved, prompt, model)
    except _runscope.RunScopeError as exc:
        raise LLMError(str(exc)) from exc
    params = resolved["settings"]
    table = providers().get("providers") or {}
    chain = [name for name in _ordered_providers(resolved["provider"]) if name in table]
    if _runscope.controlled():
        chain = chain[:1]
    last_error: Exception | None = None
    params = {**params, "scenario": scenario, "chapter": chapter_name}
    for provider in chain:
        try:
            _runscope.begin_call()
            text = _attempt(prompt, provider, table[provider], params, model)
            if _runscope.guarded() and table[provider].get("kind") in ("mock", "replay"):
                _record(
                    provider,
                    _model_for(provider, table[provider], model),
                    scenario,
                    estimate_tokens(prompt),
                    estimate_tokens(text),
                )
            return text
        except LLMError as exc:
            last_error = exc
            if _runscope.controlled():
                _runscope.record_failure(provider, scenario, str(exc), chapter_name)
                raise LLMError(f"provider failed (no retry): {exc}") from exc
            continue
    raise LLMError(f"all providers failed, last error: {last_error}")


def status() -> dict:
    """Non-secret summary for CLIs and the web UI."""
    return _llm_status.status(providers(), key_file(), settings(), _conf().key_file())
