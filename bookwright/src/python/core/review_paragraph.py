#!/usr/bin/env python3
"""Cross-review one written section with the model, and keep only findings it can prove.

The gates answer "is it there, is it big enough, can it be checked". They cannot answer
"does the argument hold": a section can clear every floor and still jump from claim to
conclusion, use a term three paragraphs before defining it, or show an example that never
lands. This tool asks the model for exactly those findings — and for nothing the gates
already count.

It is read-only by construction: the manuscript is only read, findings go to
`data/tmp/llm/review/<file>.<chapter>.json` — one file per chapter, because one manuscript
file may hold several H1 chapters — and no gate verdict or baseline is touched. A finding
is kept only when its `quote` appears verbatim in the chapter text, so a claim about a
sentence nobody wrote is dropped instead of reported; every call is recorded in the ledger
`state/llm-ledger.jsonl`, accepted or not.

Usage:
  python core/review_paragraph.py --weakest
  python core/review_paragraph.py --chapter ch1-topic.md
  python core/review_paragraph.py --chapter ch1-topic.md --section '6.15 延展阅读'

Exit codes: 0 the review ran (findings are advisory, an empty result is a valid answer),
1 the model output could not be used, 2 usage error (no target, both targets, no such
manuscript, no such section).
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _llm, _llm_contract, _llm_prompts, _mdutil, reader

TASK = "review"
# One review is one prompt: a chapter is cut here rather than sent whole.
TEXT_LIMIT = 6000
FIELDS = _llm_contract.REVIEW_FIELDS

_fsutil.pin_stdout_utf8()


def target_text(
    path: str, lines: list[str], chapter: str, section: str | None, limit: int = TEXT_LIMIT
) -> dict:
    """What gets reviewed: the named section, else the chapter body.

    A named section is looked up across the whole file and brings its own chapter — the H1
    above it — because a file may hold several chapters and the section is the authority on
    which one is being reviewed. `text` is cut at `limit` characters so one review stays one
    prompt; `truncated` says so in the prompt rather than letting the model believe it saw
    the end of the section. The verbatim check runs against the whole chapter, so a quote
    from the cut part still counts.
    """
    name = os.path.basename(path)
    if section:
        found = reader.section_target(lines, section)
        if found is None:
            raise _errors.ToolError(f"error: section {section!r} not found in {name}", 2)
        chapter, _title, start, end = found
        body = "\n".join(lines[start:end]).strip()
        return _bounded(name, chapter, section, body, limit)
    start, end = _chapter_bounds(lines, chapter)
    block = lines[start:end]
    return _bounded(name, chapter, chapter, "\n".join(block).strip(), limit)


def _chapter_bounds(lines: list[str], chapter: str) -> tuple[int, int]:
    """(start, end) of the chapter's body; the whole file when it has no H1."""
    if not chapter:
        return 0, len(lines)
    return _mdutil.section_span(lines, chapter) or (0, len(lines))


def _bounded(name: str, chapter: str, section: str, body: str, limit: int) -> dict:
    return {
        "file": name,
        "chapter": chapter,
        "section": section,
        "text": body[:limit],
        "truncated": len(body) > limit,
    }


def reader_context(lines: list[str]) -> dict:
    """The measured context the prompt carries: gated reader rates and the floors they miss."""
    config = reader.settings()
    rows: list[dict] = []
    for title, block in reader.chapter_blocks(lines):
        row = reader.measure_chapter(title, block, config)
        rows.append({"chapter": title, **{key: row[key] for key in reader.GATED}})
    floors = reader.floors()
    labels = dict(reader.METRICS)
    below = [
        f"{row['chapter']} · {labels[key]} {row[key]:.1f}% < 下限 {floor:.1f}%"
        for row in rows
        for key in reader.GATED
        if (floor := floors.get(key, 0)) and row[key] < floor
    ]
    return {"rows": rows, "floors": floors, "labels": labels, "below": below}


def prompt_facts(target: dict, context: dict) -> dict:
    """The facts the review prompt is filled with: what was measured, and what to read."""
    labels = context["labels"]
    measured = "\n".join(
        f"  · {row['chapter']}："
        + "，".join(f"{labels[key]} {row[key]:.1f}%" for key in reader.GATED)
        for row in context["rows"]
    )
    cut = f"（正文过长，只截取了前 {len(target['text'])} 字。）" if target["truncated"] else ""
    return {
        "chapter": target["chapter"],
        "section": target["section"],
        "measured": measured,
        "below": "；".join(context["below"]) or "无",
        "text": target["text"],
        "cut": cut,
    }


def parse_findings(reply: str) -> list[dict] | None:
    """The findings a reply carries, or None when it cannot be read as findings at all.

    A bare array is tried first; otherwise the reply is scanned for arrays, because models
    wrap JSON in fences and in a line of prose often enough that requiring a bare array
    would waste calls. An object reply is read through its `findings` key.
    """
    try:
        whole = _finding_objects(json.loads(reply))
    except json.JSONDecodeError:
        whole = None
    if whole is not None:
        return whole
    decoder = json.JSONDecoder()
    position = reply.find("[")
    while position >= 0:
        try:
            payload, _end = decoder.raw_decode(reply, position)
        except json.JSONDecodeError:
            position = reply.find("[", position + 1)
            continue
        found = _finding_objects(payload)
        if found is not None:
            return found
        position = reply.find("[", position + 1)
    return None


REPAIR_NOTE = (
    "\n\n上一次回复不能被读成 findings 数组。重新回答：只输出 JSON 数组，"
    '每一项形如 {"section": "…", "quote": "…", "reason": "…", "evidence": "…"}；'
    "没有发现就输出 []，不要输出数组以外的任何文字。"
)


def findings_with_repair(ask, prompt: str) -> tuple[str, str, list[dict] | None, bool]:
    """Ask for findings; an unreadable reply gets one bounded shape repair.

    `ask(prompt)` sends one prompt and returns the reply text. A reply that cannot be read
    as a findings array is asked once more with `REPAIR_NOTE`, because a review that came
    back as prose is a reply-shape miss, not a reason to leave the section unreviewed. A
    second unreadable reply stays `None`, so a broken provider bound is reported rather
    than hidden. Returns `(used_prompt, reply, findings or None, repaired)`.
    """
    reply = ask(prompt)
    raw = parse_findings(reply)
    if raw is not None:
        return prompt, reply, raw, False
    second = prompt + REPAIR_NOTE
    reply = ask(second)
    return second, reply, parse_findings(reply), True


def _finding_objects(payload: object) -> list[dict] | None:
    """The finding objects in a decoded reply, or None when it is not that shape.

    An empty array is an answer — the model found nothing to report. A non-empty array
    holding no object is not: counting it as "no findings" would leave the run accepted
    while the reply never carried a finding, so it is rejected like any other wrong shape.
    """
    if isinstance(payload, dict):
        payload = payload.get("findings")
    if not isinstance(payload, list):
        return None
    found = [item for item in payload if isinstance(item, dict)]
    if payload and not found:
        return None
    return found


def verify(findings: list[dict], text: str) -> tuple[list[dict], int]:
    """Keep the findings whose quote is in the text verbatim; count the rest.

    The rule itself lives in `_llm_contract`, beside the rest of what a model's output
    must satisfy; the merge step applies the same one to a review read back from disk.
    """
    return _llm_contract.verify_quotes(findings, text)


def output_path(path: str, chapter: str) -> str:
    """Where the findings land: scratch space, keyed by the file and the chapter.

    A file may hold more than one H1 chapter, so the chapter is part of the name: keyed on
    the file alone, reviewing the second chapter overwrote the first chapter's findings and
    the merge that read them got the wrong chapter. A file without an H1 holds one chapter
    and keeps the plain `<file>.json`.
    """
    stem = os.path.splitext(os.path.basename(path))[0]
    slug = _mdutil.slugify(chapter)
    return os.path.join(
        _config.tmp_dir(), "llm", "review", f"{stem}.{slug}.json" if slug else f"{stem}.json"
    )


def _unusable(machine: bool, message: str) -> int:
    """Report a review that produced nothing: one JSON object for `--json`, else stderr."""
    if machine:
        print(json.dumps({"findings": None, "reason": message}, ensure_ascii=False))
    else:
        print(message, file=sys.stderr)
    return 1


def write_review(target: dict, kept: list[dict], dropped: int, context: dict, prompt: str) -> str:
    """Write the review file and return its path.

    `prompt` is stored as the same digest the ledger uses, so one file and one ledger row
    can be read against each other; the prompt text itself stays in neither.
    """
    payload = {
        **{key: target[key] for key in ("file", "chapter", "section", "truncated")},
        "prompt": _llm_contract.digest(prompt),
        "rates": context["rows"],
        "below": context["below"],
        "findings": kept,
        "dropped": dropped,
    }
    path = output_path(target["file"], target["chapter"])
    _fsutil.ensure_dir(path)
    _fsutil.dump_json(path, payload)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--chapter", help="manuscript file name to review")
    parser.add_argument("--weakest", action="store_true", help="review the weakest chapter")
    parser.add_argument("--section", help="section title to review (default: the whole chapter)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    path, chapter = reader.chapter_target(args.chapter, args.weakest)
    lines = _fsutil.read_lines(path)
    target = target_text(path, lines, chapter, args.section)
    context = reader_context(lines)
    prompt = _llm_prompts.render(TASK, prompt_facts(target, context))

    try:
        asked, reply, raw, repaired = findings_with_repair(
            lambda text: _llm.complete(text, scenario=TASK), prompt
        )
    except _llm.LLMError as exc:
        # the ledger keeps digests, not provider payloads: the cause goes to stderr, the
        # fact that this prompt was attempted and failed goes to the ledger
        _llm_contract.record(TASK, prompt, "", "provider", ["model call failed"])
        return _unusable(args.json, f"模型调用失败：{exc}")
    if raw is None:
        _llm_contract.record(
            TASK,
            asked,
            reply,
            "provider",
            ["reply is not an array of finding objects"],
            repair_of=_llm_contract.digest(prompt) if repaired else "",
        )
        return _unusable(
            args.json,
            "模型回稿不是 findings 数组（或数组里没有 finding 对象），本次评审未产出（已记账）",
        )

    kept, dropped = verify(raw, "\n".join(reader.chapter_block(lines, target["chapter"])))
    # a dropped finding is a run that did not honour its contract: the ledger says so,
    # otherwise "accepted" would claim the model proved something it did not
    problems = [f"{dropped} finding(s) quoted text that is not in the chapter"] if dropped else []
    _llm_contract.record(
        TASK,
        asked,
        reply,
        "provider",
        problems,
        repair_of=_llm_contract.digest(prompt) if repaired else "",
    )
    written = write_review(target, kept, dropped, context, asked)

    if args.json:
        print(
            json.dumps(
                {
                    **{key: target[key] for key in ("file", "chapter", "section")},
                    "findings": kept,
                    "dropped": dropped,
                    "output": written,
                },
                ensure_ascii=False,
            )
        )
        return 0
    print(
        f"评审完成：{target['file']} · 《{target['section']}》 · {len(kept)} 条 findings"
        f"（丢弃 {dropped} 条引用不到原文的）"
    )
    print(f"  写到 {os.path.relpath(written, _config.TOOLCHAIN_ROOT)}")
    print("  只作建议：手稿未改，任何门禁结论与基线未变")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
