"""The contract a drafted paragraph must satisfy, and the ledger that makes runs auditable.

A model may draft prose for chapter leads and section recaps; it may not add facts. Three
mechanisms keep that honest:

    contract   `book.toml [llm_tasks]` declares, per task, the length window and whether
               digits from outside the supplied facts are allowed. A draft that breaks the
               contract is rejected, and the deterministic text stands in for it.
    facts      a draft has to carry one reference back from the facts it was given — a
               symbol or a `file:line` — because a paragraph that cannot be checked
               against anything is a description, not a finding.
    ledger     every attempt — accepted or rejected — appends one line to
               `state/llm-ledger.jsonl` in the book's state with the prompt digest, the
               response digest,
               the model and a fingerprint of the resolved configuration. Same inputs give
               the same digests, so a run can be reproduced or explained later.

Both are configuration-driven: a book with no `[llm_tasks]` table gets the defaults below,
which are the toolchain's idea of a safe draft, not any particular book's style.

A review is the other half of the same contract: its findings are kept or dropped by where
`verify_quotes` finds their quote, never by how convincing their reason reads.
"""

import hashlib
import json
import os
import re
import sys

from lib import _mdutil, _prose_dedupe
from lib._lazy import config as _config

DEFAULT_TASK = {
    "min_chars": 20,
    "max_chars": 220,
    "allow_unknown_digits": False,
    "single_paragraph": True,
}
# A task may ask for a list instead of a paragraph: a chapter summary written as items is a
# shape the editorial profile counts (`key_points`), and flattening it into one paragraph
# destroys exactly what the profile asks for. `single_paragraph = false` is how a book says
# so; the guard against headings, fences and tables stays either way.
ITEM_MARK = "- "

DIGITS_RE = _mdutil.DIGITS_RE
LEDGER_NAME = "llm-ledger.jsonl"
# The facts that name something a draft can be checked against. A task whose facts carry
# neither (a count, a title) has nothing to anchor to, and the clause stays out of its way:
# the numbers rule is the whole contract it can have.
ANCHOR_KEYS = ("symbols", "anchors")
# What a review finding must carry to be usable: the section it names, the quoted sentence
# that proves it, and the two free-text fields a reader reads.
REVIEW_FIELDS = ("section", "quote", "reason", "evidence")


def task_table() -> dict:
    """The `[llm_tasks]` table of this book; empty when the book declares none."""
    return _config.current().book_section("llm_tasks")


def ledger_path() -> str:
    """The append-only call ledger, resolved when it is used (state, not source)."""
    return os.path.join(_config.state_dir(), LEDGER_NAME)


def contract(task: str) -> dict:
    """The rule set in force for one drafting task."""
    rules = dict(DEFAULT_TASK)
    if task == "section":
        rules.update({"min_chars": 60, "max_chars": 1200})
    elif task == "architecture":
        rules.update({"min_chars": 120, "max_chars": 1200})
    elif task in ("flows", "tradeoffs"):
        rules.update({"min_chars": 400, "max_chars": 1600})
    data = task_table()
    defaults = data.get("default") or {}
    rules.update({key: defaults[key] for key in DEFAULT_TASK if key in defaults})
    overrides = (data.get("tasks") or {}).get(task) or {}
    rules.update({key: overrides[key] for key in DEFAULT_TASK if key in overrides})
    return rules


def fact_references(facts: dict) -> list[str]:
    """The references the facts offer a draft to carry back: their symbols and coordinates.

    `symbols` are `Class.member` names a chapter's code actually shows, `anchors` are
    `file:line` spans it cites; both are what the drafting prompt tells the model to quote.
    Prompt facts may carry the list already joined for display (`、`-separated); each
    reference is checked on its own, not as one impossible mega-string.
    """
    out: list[str] = []
    for key in ANCHOR_KEYS:
        value = facts.get(key) or ()
        if isinstance(value, str):
            value = re.split(r"[、,;\n]+", value)
        out.extend(str(item).strip() for item in value if str(item).strip())
    return out


def _truncate_with_reference(
    text: str, limit: int, references: list[str], *, single_paragraph: bool
) -> str:
    """Cut a draft to its budget while keeping at least one fact reference visible."""
    if len(text) <= limit:
        return text
    head = text[:limit]
    if not references or any(reference in head for reference in references):
        return head
    present = next((reference for reference in references if reference in text), "")
    if not present:
        return head
    marker = f" {present}" if single_paragraph else f"\n- {present}"
    if len(marker) >= limit:
        return marker.strip()[:limit]
    return (text[: limit - len(marker)].rstrip() + marker)[:limit]


def clean_reply(raw: str, kind: str, facts: dict | None = None) -> str:
    """Reduce a model reply to one paragraph/list under the task budget.

    Truncation keeps a fact reference when the full reply carried one: the contract
    rejects drafts that cite nothing, so cutting the tail must not silently strip the
    only citation the model wrote.
    """
    rules = contract(kind)
    body: list[str] = []
    in_fence = False
    for line in (raw or "").splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        stripped = line.strip(" #>*\t")
        if stripped:
            body.append(stripped)
    limit = int(rules.get("max_chars") or 220)
    single = bool(rules.get("single_paragraph", True))
    if single:
        cleaned = " ".join(item.lstrip("- ").strip() for item in body)
        cleaned = _prose_dedupe.dedupe_sentences(cleaned).replace("`", "")
    else:
        cleaned = "\n".join(
            f"- {_prose_dedupe.dedupe_sentences(item.lstrip('- ').strip())}"
            for item in body
            if item.lstrip("- ").strip()
        )
    return _truncate_with_reference(
        cleaned, limit, fact_references(facts or {}), single_paragraph=single
    )


def check(task: str, text: str, facts: dict) -> list[str]:
    """Contract violations in a drafted paragraph; empty means the draft may be used.

    A number that is not in the supplied facts is the dangerous case: it reads like
    evidence and is not one, so it is rejected unless the task explicitly allows it. A
    paragraph carrying none of the facts' own symbols or coordinates is the other case —
    it described the code instead of pointing at it, which no reader and no gate can
    check — so it is rejected too.
    """
    rules = contract(task)
    problems: list[str] = []
    body = text.strip()
    if len(body) < int(rules["min_chars"]):
        problems.append(f"shorter than {rules['min_chars']} characters")
    if len(body) > int(rules["max_chars"]):
        problems.append(f"longer than {rules['max_chars']} characters")
    if rules["single_paragraph"] and "\n\n" in body:
        problems.append("more than one paragraph")
    if not rules["single_paragraph"]:
        if any(
            line.lstrip().startswith("#") or line.lstrip().startswith("```")
            for line in body.splitlines()
        ):
            problems.append("a drafted list may not carry headings or fences")
        if not any(line.startswith(ITEM_MARK) for line in body.splitlines()):
            problems.append(f"a list draft must start its lines with {ITEM_MARK!r}")
    if not rules["allow_unknown_digits"]:
        known = set()
        for value in facts.values():
            known.update(DIGITS_RE.findall(str(value)))
        # A digit inside a source coordinate is the anchor, not a claim: `Page:382`
        # carries 382 the facts never listed, and the manuscript is the reader's pointer to
        # the code. The anchor is checked where it belongs (the proposal valve).
        try:
            suffixes = tuple(_config.source_suffixes())
        except Exception:  # a book without [sources] has no coordinates to strip
            suffixes = ()
        scanned = _mdutil.source_ref_re(suffixes).sub("", body) if suffixes else body
        invented = sorted(set(DIGITS_RE.findall(scanned)) - known)
        if invented:
            problems.append("numbers absent from the facts: " + ", ".join(invented))
    references = fact_references(facts)
    if references and not any(reference in body for reference in references):
        problems.append(
            "carries none of the facts' symbols or source coordinates: " + ", ".join(references[:3])
        )
    return problems


def enforce(task: str, prompt: str, cleaned: str, facts: dict) -> str:
    """Record the attempt and return the text to keep, or '' when it must be dropped.

    The ledger records both outcomes, so a rejected draft stays explainable: the digest
    of what the model actually wrote survives even though the prose does not. A draft too
    short to be a paragraph, one that breaks the contract, and one that carries no fact
    reference all take this same path — dropped, and recorded as dropped.
    """
    if len(cleaned) < int(contract(task)["min_chars"]):
        record(task, prompt, cleaned, "provider", ["too short to use"])
        return ""
    problems = check(task, cleaned, facts)
    record(task, prompt, cleaned, "provider", problems)
    if problems:
        print(
            f"  [warn] drafted {task} violates its contract ({'; '.join(problems)}); "
            "using deterministic text",
            file=sys.stderr,
        )
        return ""
    return cleaned


def digest(value: str) -> str:
    """Stable short digest, used for both sides of a call."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def verify_quotes(findings: list[dict], text: str) -> tuple[list[dict], int]:
    """Keep the findings whose quote is in `text` verbatim, and count the rest.

    This is the whole of the review's contract, and the only hard rule in it: a finding
    about a sentence nobody wrote cannot be checked, so a quote that does not appear is
    dropped rather than reported. Whitespace is ignored on both sides so a re-wrapped
    quote still matches; a paraphrase does not, because that is a claim about different
    words. The returned count is what the caller reports as dropped.
    """
    body = _mdutil.flat_quote(text)
    kept: list[dict] = []
    dropped = 0
    for item in findings:
        quote = _mdutil.flat_quote(item.get("quote") or "")
        if not quote or quote not in body:
            dropped += 1
            continue
        kept.append({key: str(item.get(key) or "") for key in REVIEW_FIELDS})
    return kept, dropped


def record(task: str, prompt: str, response: str, model: str, problems: list[str]) -> None:
    """Append one attempt to the ledger; a ledger failure never breaks the ingest."""
    entry = {
        "task": task,
        "prompt": digest(prompt),
        "response": digest(response),
        "model": model,
        "accepted": not problems,
        "problems": problems,
        "config": _config.fingerprint(),
    }
    path = ledger_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError as exc:
        print(f"  [warn] cannot write the LLM ledger ({exc})")
