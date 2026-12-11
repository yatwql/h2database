#!/usr/bin/env python3
"""Terminology, spacing, heading and punctuation rules.

Rules (opt-in via style.json [style_rules], except the last one):
  TERM      the same concept must use the preferred spelling (synonym map)
  LINK      link text must be descriptive (no "点击这里/这里/链接")
  HEADING   headings carry no trailing punctuation and are not bare labels
  CJK_SPACE a space is required between CJK and Latin/digits
  LIST      list items end consistently (all with 。 or all without)
  PARA      paragraphs stay under max_paragraph_chars (and over min_paragraph_chars,
            when the book sets one: a one-line paragraph is usually a fragment)
  PUNCT     two sentence marks in a row (`：。`, `。。`, `。；`, `。！`); not a wording
            choice, so it needs no entry: no Chinese sentence is written that way in any book

Usage:
  python style_rules.py
  python style_rules.py --json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _fsutil, _mdutil

RULES = _config.STYLE_POLICY.get("style_rules") or {}
HEADING_RE = _mdutil.HEADING_LINE_RE
LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
CJK = r"\u4e00-\u9fff"
CJK_LATIN_RE = re.compile(rf"[{CJK}][A-Za-z0-9]|[A-Za-z0-9][{CJK}]")
LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+(.*)$")
# Chinese typography keeps these tight: 第3章 / 图 6-12 / §6.2 / 附录 A
CJK_IDIOM_RE = re.compile(
    r"第\d+[章节题条个张]|图 [A-Z0-9]+-\d+|表 [A-Z0-9]+-\d+|§\d+(\.\d+)*|附录 [A-Z]"
)

# Two sentence marks in a row. `：。` stands apart from the rest: it is not a mark written
# twice but a split that stopped halfway — the colon promised a clause and the full stop
# closed the sentence without one. `……` is a single ellipsis written twice and stays
# legal, so the shapes are spelled out instead of read as "any two marks"; that is also
# why `。，`/`。；`/`。！`/`。？` are listed rather than derived from the mark set.
ADJACENT_MARKS = (
    "：。",
    "。。",
    "！！",
    "？？",
    "，，",
    "；，",
    "：，",
    "。，",
    "。；",
    "。！",
    "。？",
)
COLON_STOP = "：。"
# The marks a Chinese sentence can end on: anything after one of them starts a new one.
SENTENCE_FINAL = "。！？"


def files() -> list[str]:
    """Chapters plus appendices, in the configured reading order."""
    return _config.chapter_files(include_cover=False)


def _is_prose(line: str) -> bool:
    """Whether one line is prose the sentence-level rules read.

    The reading `lib._mdutil.prose_only` applies to a whole document — fences, headings,
    table rows, captions, image-only and label-only lines are layout, not sentences —
    kept per line because a finding names a line and `prose_only` returns text whose
    lines no longer line up with the file.
    """
    text = line.strip()
    if not text:
        return False
    if _mdutil.HEADING_PREFIX_RE.match(line) or _mdutil.TABLE_PREFIX_RE.match(line):
        return False
    if text.startswith("<!--"):
        return False
    if _mdutil.IMAGE_ONLY_RE.match(text) or _mdutil.LABEL_ONLY_RE.match(text):
        return False
    return not _mdutil.figure_shapes()["caption"].match(text)


def _punctuation_findings(line: str) -> list[tuple[str, str]]:
    """Adjacent sentence marks on one prose line, as (kind, detail) pairs."""
    found: list[tuple[str, str]] = []
    for pair in ADJACENT_MARKS:
        if pair not in line:
            continue
        if pair == COLON_STOP:
            found.append(("PUNCT", f"colon followed by a sentence-final mark: {pair}"))
        elif pair[0] == pair[1]:
            found.append(("PUNCT", f"doubled sentence mark: {pair}"))
        elif pair[0] in SENTENCE_FINAL:
            found.append(("PUNCT", f"sentence-final mark followed by another mark: {pair}"))
        else:
            found.append(("PUNCT", f"comma right after a sentence mark: {pair}"))
    return found


def _heading_findings(lineno: int, title: str, heading_rule: dict) -> list[tuple[str, str]]:
    """Trailing punctuation and bare-label headings, as (kind, detail) pairs."""
    found: list[tuple[str, str]] = []
    if heading_rule.get("no_trailing_punctuation") and re.search(r"[。：:，,；;]$", title):
        found.append(("HEADING", f"trailing punctuation: {title[:40]}"))
    if title in (heading_rule.get("forbid_bare") or []):
        found.append(("HEADING", f"bare label heading: {title}"))
    return found


def _line_findings(
    stripped: str, terminology: dict, banned_links: set | list
) -> list[tuple[str, str]]:
    """Link text, mixed spellings and CJK/Latin spacing for one prose line."""
    found: list[tuple[str, str]] = []
    for label in LINK_RE.findall(stripped):
        if label.strip() in banned_links:
            found.append(("LINK", f"non-descriptive link text: {label}"))
    for group in terminology:
        hits = [variant for variant in group if variant in stripped]
        if len(hits) > 1:
            found.append(("TERM", f"mixed spellings: {hits}"))
    if RULES.get("cjk_latin_spacing"):
        candidate = CJK_IDIOM_RE.sub("", stripped)
        if CJK_LATIN_RE.search(candidate):
            found.append(("CJK_SPACE", "missing space between CJK and Latin"))
    return found


def _paragraph_findings(lines: list[str]) -> list[str]:
    """Paragraphs outside the configured character range.

    `min_paragraph_chars` is off by default and a book turns it on to say what a fragment
    is for it: a paragraph of one short sentence — 「如图 4-28 所示。」 — reads as filler,
    and the only moment that is cheap to notice is while writing, not after the audit
    finds the same shape 271 times.
    """
    limit = RULES.get("max_paragraph_chars")
    lowest = RULES.get("min_paragraph_chars")
    if not limit and not lowest:
        return []
    problems = []
    for block in re.split(r"\n\s*\n", "\n".join(lines)):
        text = block.strip()
        if not text or text.startswith(("#", "|", "```", ">")):
            continue
        if limit and len(text) > int(limit):
            problems.append(f"paragraph {len(text)} chars > {limit}")
        if lowest and len(text) < int(lowest):
            problems.append(f"paragraph {len(text)} chars < {lowest}")
    return problems


def check_file(path: str) -> list[dict]:
    findings: list[dict] = []
    name = os.path.basename(path)
    lines = _fsutil.read_lines(path)
    in_fence = _mdutil.fence_mask(lines)
    list_blocks: list[list[bool]] = []
    list_endings: list[bool] = []

    def note(lineno: int, kind: str, detail: str) -> None:
        findings.append({"file": name, "line": lineno, "kind": kind, "detail": detail})

    terminology = RULES.get("terminology") or {}
    banned_links = RULES.get("banned_link_text") or []
    heading_rule = RULES.get("heading") or {}

    for lineno, raw in enumerate(lines, 1):
        stripped = raw.rstrip("\n")
        if in_fence[lineno - 1]:
            continue

        heading = HEADING_RE.match(stripped)
        if heading:
            for kind, detail in _heading_findings(lineno, heading.group(2).strip(), heading_rule):
                note(lineno, kind, detail)
            continue

        for kind, detail in _line_findings(stripped, terminology, banned_links):
            note(lineno, kind, detail)
        if _is_prose(stripped):
            for kind, detail in _punctuation_findings(stripped):
                note(lineno, kind, detail)

        item = LIST_ITEM_RE.match(stripped)
        if item:
            list_endings.append(item.group(1).rstrip().endswith("。"))
        elif list_endings:
            if len(set(list_endings)) > 1:
                list_blocks.append(list_endings)
            list_endings = []

    if list_endings and len(set(list_endings)) > 1:
        list_blocks.append(list_endings)
    if RULES.get("list_punctuation") == "consistent" and list_blocks:
        findings.append(
            {
                "file": name,
                "line": 0,
                "kind": "LIST",
                "detail": f"{len(list_blocks)} list(s) mix ending punctuation",
            }
        )

    for detail in _paragraph_findings(lines):
        findings.append({"file": name, "line": 0, "kind": "PARA", "detail": detail})
    return findings


def _key(item: dict) -> str:
    detail = re.sub(r"\s+", " ", item["detail"])[:60]
    return f"{item['file']}::{item['kind']}::{detail}"


def baseline_path() -> str:
    """The accepted-findings file, resolved per call so an edition keeps its own."""
    return _baseline.path_for("style-rules")


def load_baseline() -> set[str]:
    return _baseline.load_accepted(baseline_path())


def save_baseline(findings: list[dict]) -> None:
    _baseline.save_at(
        baseline_path(),
        {"accepted": sorted({_key(item) for item in findings})},
        note="Accepted style-rule findings. Refresh with --update-baseline.",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--update-baseline", action="store_true", help="record the current findings as accepted"
    )
    args = parser.parse_args(argv)

    findings: list[dict] = []
    for path in files():
        findings.extend(check_file(path))
    by_kind: dict[str, int] = {}
    for item in findings:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1

    if args.update_baseline:
        save_baseline(findings)
        print(
            f"baseline updated: {len(findings)} accepted -> "
            f"{os.path.relpath(baseline_path(), _config.TOOLCHAIN_ROOT)}"
        )
        return 0

    accepted = load_baseline()
    new = [item for item in findings if _key(item) not in accepted]

    if args.json:
        print(
            json.dumps(
                {
                    "count": len(findings),
                    "new": len(new),
                    "by_kind": by_kind,
                    "findings": findings[:200],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if not new else 1

    if not new:
        print(f"✅ 风格规则通过（已知 {len(findings)} 项在基线内）")
        return 0
    print(
        f"风格规则新增问题 {len(new)} 处（已知 {len(findings) - len(new)}）："
        + "  ".join(f"{k}={v}" for k, v in sorted(by_kind.items()))
    )
    for item in new[:20]:
        print(f"  {item['file']}:{item['line']}  [{item['kind']}] {item['detail']}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
