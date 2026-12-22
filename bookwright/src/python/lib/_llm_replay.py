"""Offline replay gate for known paid-LLM draft failures.

Each fixture case is the smallest real input that must be rejected by the drafting
contract before a paid rerun is allowed. `paid_gate.py` calls `verify()` so a
contract regression fails offline instead of spending model calls.
"""

from __future__ import annotations

import hashlib
import json
import os

from lib import _llm_contract

_FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_defaults", "llm_replay.json")


def verify(path: str = "") -> list[str]:
    """Return replay failures; empty means every recorded case is still handled."""
    fixture = path or _FIXTURE
    try:
        with open(fixture, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        return [f"replay fixture unreadable: {exc}"]
    cases = data.get("cases") if isinstance(data, dict) else None
    if not isinstance(cases, list) or not cases:
        return ["replay fixture has no cases"]
    problems: list[str] = []
    for row in cases:
        if not isinstance(row, dict):
            problems.append("replay case is not an object")
            continue
        case_id = str(row.get("id") or "?")
        task = str(row.get("task") or "")
        text = str(row.get("text") or "")
        raw_facts = row.get("facts")
        facts: dict = raw_facts if isinstance(raw_facts, dict) else {}
        expected = str(row.get("expect") or "")
        found = _llm_contract.check(task, text, facts)
        if expected and not any(expected in item for item in found):
            problems.append(f"{case_id}: expected {expected!r}, got {found or 'accepted'}")
        elif not expected and found:
            problems.append(f"{case_id}: expected accepted, got {found}")
    return problems


def response(prompt: str, spec: dict, params: dict) -> str:
    """Return a scripted provider response for offline replay.

    The provider spec names a local fixture (`replay_file`) or the environment names
    one (`BOOKWRIGHT_LLM_REPLAY`). Each entry may match a substring (`match`), an
    exact prompt digest (`prompt_digest`), and a scenario; the first match wins.
    """
    path = str(spec.get("replay_file") or os.environ.get("BOOKWRIGHT_LLM_REPLAY") or "")
    if not path:
        raise ValueError("replay provider has no replay_file or BOOKWRIGHT_LLM_REPLAY")
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise ValueError(f"replay fixture unreadable: {exc}") from exc
    rows = data.get("responses") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise ValueError("replay fixture has no responses list")
    scenario = str(params.get("scenario") or "")
    digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]
    for row in rows:
        if not isinstance(row, dict):
            continue
        wanted = str(row.get("scenario") or "")
        if wanted and wanted != scenario:
            continue
        wanted_digest = str(row.get("prompt_digest") or "")
        if wanted_digest and wanted_digest != digest:
            continue
        needle = str(row.get("match") or "")
        if needle and needle not in prompt:
            continue
        reply = row.get("response")
        if isinstance(reply, str):
            return reply
    dump = os.environ.get("BOOKWRIGHT_LLM_REPLAY_DUMP", "")
    if dump:
        try:
            os.makedirs(dump, exist_ok=True)
            with open(os.path.join(dump, f"{digest}.txt"), "w", encoding="utf-8") as handle:
                handle.write(prompt)
        except OSError:
            pass
    raise ValueError(f"replay fixture has no response for scenario {scenario!r} prompt {digest}")


def export_corpus(book_root: str, out_path: str) -> dict:
    """Export a book's recorded LLM responses into a replay fixture (for future runs).

    The ledger keeps prompt/response digests; raw accepted and rejected responses live
    beside it under `llm-responses/` and `llm-rejected/`. This gathers what a
    real run actually produced so it can be replayed offline with `kind: replay`.
    """
    candidates = [
        os.path.join(book_root, "state", "llm-ledger.jsonl"),
        os.path.join(book_root, "data", "state", "llm-ledger.jsonl"),
    ]
    ledger = next((path for path in candidates if os.path.isfile(path)), candidates[0])
    rows: list[dict] = []
    missing = 0
    if os.path.isfile(ledger):
        try:
            with open(ledger, encoding="utf-8") as handle:
                ledger_lines = handle.read().splitlines()
        except OSError:
            ledger_lines = []
        if True:
            for line in ledger_lines:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(row, dict):
                    continue
                rel = str(row.get("response_path") or "")
                if not rel:
                    missing += 1
                    continue
                path = os.path.join(os.path.dirname(ledger), rel)
                try:
                    with open(path, encoding="utf-8") as response_file:
                        response = response_file.read()
                except OSError:
                    missing += 1
                    continue
                rows.append(
                    {
                        "prompt_digest": str(row.get("prompt") or ""),
                        "response": response,
                        "task": str(row.get("task") or ""),
                        "accepted": bool(row.get("accepted")),
                        "problems": list(row.get("problems") or []),
                    }
                )
    payload = {
        "_note": "Exported real LLM responses for offline replay (rf-448).",
        "responses": rows,
        "meta": {
            "book": os.path.basename(os.path.abspath(book_root)),
            "accepted": sum(1 for row in rows if row["accepted"]),
            "rejected": sum(1 for row in rows if not row["accepted"]),
            "missing_files": missing,
        },
    }
    try:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except OSError as exc:
        raise ValueError(f"cannot write replay corpus: {exc}") from exc
    return payload["meta"]
