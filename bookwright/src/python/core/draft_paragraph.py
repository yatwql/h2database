#!/usr/bin/env python3
"""Draft one paragraph with the model and leave it as a proposal — never as manuscript.

The pipeline this closes:

  lib/reader.py        which chapter is weakest, and in what
  this tool            one prompt, one reply, contract-checked, written to a proposal file
  core/apply_proposal  the valve: contract + fact anchor + re-measurement, then the file

Facts travel with the prompt and with the proposal: the model may phrase what the
measurement found, it may not introduce numbers. A reply that breaks the contract is
dropped here (the deterministic text would stand in during ingest); a reply that passes
still has to pass the valve.

Usage:
  python core/draft_paragraph.py --weakest --task lead
  python core/draft_paragraph.py --chapter ch6-3-query-algorithms.md --section '6.15 延展阅读'

Exit codes: 0 the proposal was written, 1 the reply broke the contract, 2 usage error (no
target, both targets, no such manuscript, no such section).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _llm, _llm_contract, _llm_prompts, _mdutil, reader

PACKAGE_RE = re.compile(r"\b(?:[a-z][a-z0-9_]*\.)+([A-Za-z][\w]*)")
# What a draft can carry back: every `file:line` the chapter cites and every `Class.member`
# it names, so the contract has something to hold the reply to (`_llm_contract.check`).
# The prompt names a few of them; the facts carry more, so citing any real one passes.
ANCHOR_LIMIT = 8
SYMBOL_LIMIT = 8
PROMPT_ANCHORS = 3


def chapter_facts(lines: list[str], title: str) -> dict:
    """The numbers a drafted paragraph may quote, all measured from the chapter.

    `lines` are the chapter's own lines and `title` its title: the prompt says 本章, so a
    count taken over the file would let a draft quote a number from a chapter it is not
    about. The symbols and coordinates travel as facts too: they are what the reply has to
    carry one of, so that the paragraph can still be checked after it is written.
    """
    text = "\n".join(lines)
    packages = PACKAGE_RE.findall(text)
    counts: dict[str, int] = {}
    for name in packages:
        counts[name] = counts.get(name, 0) + 1
    top = max(counts, key=lambda name: counts[name]) if counts else ""
    return {
        "pkgs": len(counts),
        "lines": len(lines),
        "title": title,
        "top": top,
        "symbols": symbols(lines),
        "anchors": anchors(lines, limit=ANCHOR_LIMIT),
    }


def symbols(lines: list[str], limit: int = SYMBOL_LIMIT) -> list[str]:
    """The `Class.member` names the chapter mentions — what a draft may carry back.

    Taken bare, without the call parenthesis `_mdutil.SYMBOL_RE` matches on: a draft that
    writes the name as a noun rather than as a call is still pointing at the same method,
    and the contract asks whether the reply points at it at all.
    """
    found: list[str] = []
    for raw in lines:
        for match in _mdutil.SYMBOL_RE.finditer(raw):
            name = f"{match.group(1)}.{match.group(2)}"
            if name in found:
                continue
            found.append(name)
            if len(found) >= limit:
                return found
    return found


def anchors(lines: list[str], limit: int = 3) -> list[str]:
    """Existing `file:line` references in the chapter — what a draft may cite."""
    ref_re = _mdutil.source_ref_re(tuple(_config.source_suffixes()))
    found: list[str] = []
    for raw in lines:
        for match in ref_re.finditer(raw):
            value = match.group(0)
            if value not in found:
                found.append(value)
            if len(found) >= limit:
                return found
    return found


def _default_section(lines: list[str], task: str) -> str:
    """Which section a draft targets when the caller names none.

    A summary goes to the section the language pack calls `summary` (本章小结); a lead
    goes to the first section under the H1 — replacing the H1's own body would draft
    over a whole chapter, which the valve would refuse on the re-measurement anyway.
    """
    headings = _mdutil.heading_lines(lines)
    if task == "summary":
        wanted = str((_config.language().get("sections") or {}).get("summary") or "")
        for _line, _level, title in headings:
            if wanted and wanted in title:
                return title
    for _line, level, title in headings:
        if level >= 2:
            return title
    return ""


def section_lines(
    lines: list[str], name: str, chapter: str, section: str | None, task: str = "lead"
) -> tuple[str, str, str]:
    """(owning chapter, section title, its current text): the named one, or the default.

    A named section is resolved across the whole file and brings its own chapter — the H1
    above it — because a file may hold several chapters and the named section is the
    authority on which one is being drafted. Without `--section` the search stays inside
    `chapter`: the default section belongs to the chapter that was measured.
    """
    if section:
        found = reader.section_target(lines, section)
        if found is None:
            raise _errors.ToolError(f"error: section {section!r} not found in {name}", 2)
        owner, title, start, end = found
        return owner, title, "\n".join(lines[start:end]).strip()
    bounds = _mdutil.section_span(lines, chapter) if chapter else None
    block = lines[bounds[0] : bounds[1]] if bounds else lines
    wanted = _default_section(block, task).strip()
    for _line, _level, title in _mdutil.heading_lines(block):
        if not wanted or wanted not in title:
            continue
        span = _mdutil.section_span(block, title) or (len(block), len(block))
        return chapter, title, "\n".join(block[span[0] : span[1]]).strip()
    raise _errors.ToolError(f"error: no section to draft for in {name}", 2)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--chapter", help="manuscript file name to draft for")
    parser.add_argument("--weakest", action="store_true", help="draft for the weakest chapter")
    parser.add_argument(
        "--section",
        help="section title to replace (default: the chapter "
        "summary for --task summary, else the first "
        "section of the chapter)",
    )
    parser.add_argument("--task", default="lead", choices=("lead", "summary"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    path, chapter = reader.chapter_target(args.chapter, args.weakest)
    lines = _fsutil.read_lines(path)
    chapter, title, current = section_lines(
        lines, os.path.basename(path), chapter, args.section, args.task
    )
    block = reader.chapter_block(lines, chapter)
    facts = chapter_facts(block, chapter)

    prompt = _llm_prompts.render(args.task, facts)
    cited = facts["anchors"][:PROMPT_ANCHORS]
    # the gate judges the first sentence's length; say so instead of letting a draft fail
    limit = int(reader.settings()["summary_sentence_chars"])
    instruction = (
        f"\n\n第一句不超过 {limit} 字（引用出处不计入长度），并且先给结论，"
        "不要用「下面」「本节将」开头。"
    )
    if cited:
        instruction += "\n\n必须引用下面其中一处出处（原样照抄，二选一即可）：" + "、".join(
            f"`{value}`" for value in cited
        )
    if current:
        instruction += f"\n\n现有文字（要替换的就是它，只输出替换文字）：\n{current[:1200]}\n"
    else:
        instruction += "\n"
    reply = _llm.complete(prompt + instruction, scenario="chapter-draft")
    accepted = _llm_contract.enforce(args.task, prompt, reply, facts)
    if not accepted:
        message = "模型回稿未通过契约，未生成提案"
        if args.json:
            print(json.dumps({"proposal": None, "reason": message}, ensure_ascii=False))
        else:
            print(message)
        return 1

    proposal = {
        "task": args.task,
        "file": os.path.basename(path),
        "section": title,
        "text": accepted.strip(),
        "facts": facts,
    }
    folder = os.path.join(_config.tmp_dir(), "llm", os.path.splitext(os.path.basename(path))[0])
    _fsutil.ensure_dir(os.path.join(folder, "proposal.json"))
    target = os.path.join(folder, f"{args.task}.json")
    _fsutil.dump_json(target, proposal)

    if args.json:
        print(json.dumps({"proposal": target, "facts": facts}, ensure_ascii=False))
        return 0
    print(f"提案已生成：{os.path.relpath(target, _config.TOOLCHAIN_ROOT)}")
    print(f"  章节 {proposal['file']} · 小节 {title} · 事实 {facts}")
    print(
        f"  下一步：python bookwright/src/python/core/apply_proposal.py "
        f"{os.path.relpath(target, _config.TOOLCHAIN_ROOT)} --dry-run"
    )
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
