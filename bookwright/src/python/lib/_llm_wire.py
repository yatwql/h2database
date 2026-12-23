#!/usr/bin/env python3
"""Pure provider wire helpers: headers, thinking switch and response parsing.

No configuration or ledger state lives here: the LLM client passes a resolved
provider spec in and gets a request/response switch back, so the same rules can be
tested without touching the network or the active book.
"""

from __future__ import annotations

import uuid

# ~3.5 characters per token is the usual rule of thumb for mixed Chinese/English

CHARS_PER_TOKEN = 3.5
ANTHROPIC_THINKING_BUDGETS = {"low": 1024, "medium": 2048, "high": 4096}


def _safe_float(value, default: float = 0.0) -> float:
    """Same contract as ``_safe_int`` for prices and ceilings."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value, default: int = 0) -> int:
    """Provider-reported numbers are untrusted: a malformed usage block must not
    turn a successful call into a crash."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def estimate_tokens(text: str) -> int:
    """Rough prompt size, good enough to choose between "cents" and "dollars"."""
    return max(1, int(len(text or "") / CHARS_PER_TOKEN))


_CLIENT_SESSION_ID = ""


def _client_session_id() -> str:
    """Stable per-process session id for providers that require a session header."""
    global _CLIENT_SESSION_ID
    if not _CLIENT_SESSION_ID:
        _CLIENT_SESSION_ID = uuid.uuid4().hex
    return _CLIENT_SESSION_ID


def _provider_headers(provider: str, spec: dict, base: dict[str, str]) -> dict[str, str]:
    """Base request headers plus any provider-declared extras.

    A provider spec may declare `headers`; the placeholders `{session_id}` and
    `{provider}` are expanded at request time so a routing endpoint that needs a
    session header gets a valid one without leaking that requirement into callers.
    """
    headers = dict(base)
    extra = spec.get("headers")
    if not isinstance(extra, dict):
        return headers
    for raw_name, raw_value in extra.items():
        value = str(raw_value)
        if "{session_id}" in value:
            value = value.replace("{session_id}", _client_session_id())
        if "{provider}" in value:
            value = value.replace("{provider}", provider)
        headers[str(raw_name)] = value
    return headers


def _anthropic_thinking(params: dict, spec: dict | None = None) -> dict:
    """Anthropic `thinking` switch for the resolved level.

    `off` disables the thinking block; higher levels arm it with a bounded budget that
    leaves room for the answer inside `max_tokens`. A level that cannot fit a separate
    budget (short summary calls) degrades to disabled instead of consuming the whole
    output allowance on thinking and returning no text. A provider can declare
    `supports_thinking: false` when its model ignores the budget.
    """
    if isinstance(spec, dict) and spec.get("supports_thinking") is False:
        return {"type": "disabled"}
    raw = params.get("thinking")
    if isinstance(raw, dict):
        return dict(raw)
    level = str(raw or "low").strip().lower()
    if level in ("off", "none", "disabled", "false"):
        return {"type": "disabled"}
    max_tokens = _safe_int(params.get("max_tokens"), 2048) or 2048
    budget = ANTHROPIC_THINKING_BUDGETS.get(level, 1024)
    if max_tokens <= 1024 or budget >= max_tokens:
        return {"type": "disabled"}
    return {"type": "enabled", "budget_tokens": min(budget, max(1024, max_tokens - 1024))}


def _response_usage(
    usage: object,
    prompt: str,
    text: str,
    params: dict,
    stop_reason: str = "",
) -> tuple[int, int]:
    """(prompt_tokens, completion_tokens) from a provider body, with a safe fallback."""
    values = usage if isinstance(usage, dict) else {}
    prompt_raw = values.get("input_tokens", values.get("prompt_tokens"))
    output_raw = values.get("output_tokens", values.get("completion_tokens"))
    prompt_tokens = _safe_int(prompt_raw, estimate_tokens(prompt))
    if output_raw is None:
        if not text and stop_reason == "max_tokens":
            output_raw = _safe_int(params.get("max_tokens"), 0)
        else:
            output_raw = estimate_tokens(text)
    return prompt_tokens, _safe_int(output_raw, estimate_tokens(text))


def _has_reported_usage(body: object) -> bool:
    """Whether a provider body actually carries token counts it reported."""
    if not isinstance(body, dict):
        return False
    usage = body.get("usage")
    if not isinstance(usage, dict):
        return False
    return any(
        usage.get(key) is not None
        for key in ("input_tokens", "output_tokens", "prompt_tokens", "completion_tokens")
    )


def _anthropic_text(data: object) -> str:
    blocks = data["content"]  # type: ignore[index]
    return "".join(
        part.get("text", "")
        for part in blocks
        if isinstance(part, dict) and part.get("type", "text") == "text"
    )


def _openai_text(data: object) -> str:
    return data["choices"][0]["message"]["content"]  # type: ignore[index]


def _provider_error(data: object) -> str:
    """The message of a provider error envelope, or '' when the body is not one."""
    if not isinstance(data, dict):
        return ""
    error = data.get("error")
    if isinstance(error, dict):
        parts = [str(error[key]) for key in ("type", "message") if error.get(key)]
        return ": ".join(parts)
    return str(error) if error else ""


def _response_content_types(data: object) -> list[str]:
    """Content block types returned by the provider (diagnostic metadata)."""
    if not isinstance(data, dict):
        return []
    blocks = data.get("content")
    if isinstance(blocks, list):
        return sorted(
            {str(part.get("type") or "text") for part in blocks if isinstance(part, dict)}
        )
    choices = data.get("choices")
    return ["text"] if isinstance(choices, list) and choices else []


def _thinking_only(data: object, stop_reason: str) -> bool:
    """Whether a response spent the whole output budget on thinking and gave no text."""
    if stop_reason != "max_tokens":
        return False
    try:
        return not _anthropic_text(data)
    except (KeyError, IndexError, TypeError):
        return False
