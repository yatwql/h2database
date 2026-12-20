#!/usr/bin/env python3
"""Strong assertions must carry evidence.

A book about a source tree makes claims: *always*, *never*, *guarantees*, *the only*,
*the root cause*. Those are the sentences a reader trusts, and the ones that are cheapest to
get wrong — a book can be well formed, well captioned and still assert things the source
does not say. This gate asks one question per sentence:

    does this strong claim point at something a reader could check —
    a `path.ext:line` coordinate, a `Class.method(` symbol, or a backticked class?

A quoted misconception (`**误区**：…`) is exempt: it is written to be refuted by the sentence
that follows, not asserted by the book.

It is a ratchet, not a target. The first measurement records today's count (mostly
unevidenced), and the gate fails only when a file's count *rises*: new prose must bring its
evidence, old prose is a recorded debt.

Modes:
  default            per-file counts, and whether anything rose above the baseline
  --list             the findings themselves, with file and line
  --json             machine-readable counts and findings
  --update-baseline  record the current counts (reviewed change)

Exit codes: 0 ok, 1 a count rose (or the baseline is missing and there are findings), 2 usage.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _fsutil, _mdutil

# What this gate reads, for `audit/judgement_map.py`: 一条断言与它的出处要在同一行：拆行会把出处留在上一行.
READS = {
    "unit": 'line',
    "marks": '。！？',
    "baseline": 'claims',
    "writer": '--update-baseline',
}

BASELINE_KEY = "claims"
HEADING_RE = _mdutil.HEADING_PREFIX_RE
TABLE_RE = _mdutil.TABLE_PREFIX_RE
QUOTE_RE = re.compile(r"^\s*>")
COORDINATE_RE = _mdutil.source_span_re(tuple(_config.source_suffixes()))
# Defaults; a book may replace them through `style.json [claims]`.
DEFAULT_MARKERS = (
    "总是",
    "从不",
    "绝不",
    "必然",
    "一定",
    "唯一",
    "保证了",
    "避免了",
    "杜绝",
    "根本原因",
    "不可能",
    "永远",
)
# A sentence whose subject is a figure is evidence by pointing at the figure; judging the
# lead-in as an unsupported claim would report every caption in the book.
FIGURE_LEADINS = ("如图", "下图", "上图", "该图", "此图")


def markers() -> tuple[str, ...]:
    """The words that make a sentence a claim, from the book's own policy."""
    table = _config.current().style_policy.get("claims") or {}
    words = table.get("markers") or DEFAULT_MARKERS
    return tuple(str(word) for word in words)


def baseline_path() -> str:
    """Where the recorded counts live, resolved through this book's declarations.

    Resolved against the active book here rather than through `lib._baseline`: that module
    keeps the `_config` it was imported with, and in a long-lived process (tests, the TUI)
    the active book can change after the import — the file would then be written to the
    previous book's directory.
    """
    book = _config.current()
    declared = (book.base_policy.get("baselines") or {}).get(BASELINE_KEY) or ""
    if declared:
        # the floors live in the book, not in the tree: the map names the file only
        return book.baseline_path(BASELINE_KEY)
    return os.path.join(book.baseline_dir(), f"{BASELINE_KEY}.json")


def prose_sentences(text: str) -> list[tuple[int, str]]:
    """(line number, sentence) for running prose: fences, tables and headings are out.

    Code is not prose and a table cell is not a sentence; judging either would report the
    book's listings as unevidenced claims. Blockquotes are kept: the chapter lead is prose a
    reader trusts just as much.
    """
    endings = _config.sentence_endings()
    out: list[tuple[int, str]] = []
    lines = text.splitlines()
    in_fence = _mdutil.fence_mask(lines)
    buffer, started = "", 0
    for number, line in enumerate(lines, start=1):
        if in_fence[number - 1]:
            buffer = ""
            continue
        if HEADING_RE.match(line) or TABLE_RE.match(line):
            continue
        stripped = QUOTE_RE.sub("", line).strip() if not line.startswith("#") else line
        if not stripped:
            if buffer:
                out.append((started, buffer.strip()))
                buffer = ""
            continue
        if not buffer:
            started = number
        buffer += stripped
        if stripped and stripped[-1] in endings:
            out.append((started, buffer.strip()))
            buffer = ""
    if buffer.strip():
        out.append((started, buffer.strip()))
    return out


def asserted_markers(sentence: str, words: tuple[str, ...]) -> list[str]:
    """The markers a sentence really uses, with the book's known false positives masked.

    Chinese is written without spaces, so a marker is a substring of longer words by
    nature: `从不同层面` contains 从不, `不一定` contains 一定. Masking a short list of
    compounds the book declares (`style.json [claims] false_positives`) keeps the check
    from asking a plain sentence for evidence it does not owe, while `总是`/`唯一` in
    ordinary prose stay counted — a word boundary rule would have dropped those too,
    because the next character is a Chinese character in every real sentence.
    """
    text = sentence
    for compound in false_positives():
        text = text.replace(compound, "　" * len(compound))
    return [word for word in words if word in text]


def false_positives() -> tuple[str, ...]:
    """Compounds that merely contain a marker, from the language and the book.

    The list is a property of the language first: Chinese writes without spaces, so `从不`
    is a substring of `从不同层面` in every Chinese book, and asking each author to
    rediscover that is how a gate earns a reputation for false alarms. The pack carries the
    language's list; a book may append its own traps (`style.json [claims] false_positives`),
    and neither can silently switch the other off.
    """
    try:
        pack = (_config.current().language() or {}).get("claims") or {}
    except _config.ConfigError:
        pack = {}
    table = _config.current().style_policy.get("claims") or {}
    words = [str(w) for w in (pack.get("false_positives") or ())]
    words += [str(w) for w in (table.get("false_positives") or ()) if str(w) not in words]
    return tuple(words)


NEGATED_CLAIM_RE = re.compile(
    r"(?:不能|不可|无法|不应|不要|勿)[^。！？]{0,80}(?:断言|断定|认为|假定|预设|视作|视为)"
)


def asserted_in_context(sentence: str, word: str) -> bool:
    """Whether a marker occurrence is an assertion, not a negated hypothesis or compound."""
    start = 0
    while True:
        index = sentence.find(word, start)
        if index < 0:
            return False
        if not NEGATED_CLAIM_RE.search(sentence[:index]):
            return True
        start = index + len(word)


def has_evidence(sentence: str) -> bool:
    """Whether a sentence points at something the reader can look up."""
    return bool(
        COORDINATE_RE.search(sentence)
        or _mdutil.SYMBOL_RE.search(sentence)
        or _mdutil.CLASS_RE.search(sentence)
    )


def findings() -> dict[str, list[dict]]:
    """Unevidenced claims per manuscript file, in reading order."""
    words = markers()
    out: dict[str, list[dict]] = {}
    for path in _config.chapter_files(include_cover=True):
        name = os.path.basename(path)
        hits: list[dict] = []
        for line, sentence in prose_sentences(_fsutil.read_text(path)):
            if sentence.lstrip().startswith(FIGURE_LEADINS):
                continue
            # a 误区 line quotes a belief in order to refute it: it is the false claim the
            # next line corrects, so it is not the book asserting anything
            if "**误区**" in sentence:
                continue
            found = asserted_markers(sentence, words)
            if not any(asserted_in_context(sentence, word) for word in found):
                continue
            if has_evidence(sentence):
                continue
            hits.append({"line": line, "text": sentence[:160]})
        if hits:
            out[name] = hits
    return out


def measure() -> dict:
    found = findings()
    return {
        "files": {name: len(hits) for name, hits in sorted(found.items())},
        "total": sum(len(hits) for hits in found.values()),
    }


def load_baseline() -> dict:
    return _baseline.load_at(baseline_path())


def regressions(current: dict, baseline: dict) -> list[str]:
    """Files whose unevidenced-claim count rose above the recorded one."""
    recorded = baseline.get("files") or {}
    out: list[str] = []
    for name, count in current["files"].items():
        before = int(recorded.get(name, 0) or 0)
        if count > before:
            out.append(f"{name}: {count} unevidenced claims (baseline {before})")
    return out


def render(current: dict, rose: list[str]) -> str:
    lines = [f"# 强断言依据检查（{len(markers())} 个断言词）", ""]
    lines.append(
        f"- 未带依据的强断言：**{current['total']}** 条，分布在 {len(current['files'])} 个文件"
    )
    for name, count in sorted(current["files"].items(), key=lambda item: -item[1])[:10]:
        lines.append(f"  - `{name}`：{count} 条")
    if rose:
        lines.append("")
        for problem in rose:
            lines.append(f"  FAIL {problem}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--list", action="store_true", help="print the findings")
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args(argv)

    current = measure()
    found = findings()
    if args.update_baseline:
        path = _baseline.save_at(
            baseline_path(),
            {"files": current["files"], "total": current["total"]},
            note="Unevidenced strong claims per file; may only fall.",
            gate=BASELINE_KEY,
            kind="counts",
            keyed_by="manuscript-path",
        )
        print(f"baseline written: {path}")
        return 0
    baseline = load_baseline()
    recorded = bool(baseline.get("files"))
    # without a recorded count there is nothing to compare against: the run reports the
    # findings and asks for the baseline rather than calling every finding a regression
    rose = regressions(current, baseline) if recorded else []
    if args.json:
        print(
            json.dumps(
                {"counts": current, "regressions": rose, "findings": found},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if rose else 0
    print(render(current, rose))
    if args.list:
        for name, hits in found.items():
            for hit in hits:
                print(f"  {name}:{hit['line']}  {hit['text']}")
    if rose:
        return 1
    if not recorded and current["total"]:
        print("  (no baseline yet: record today's count with --update-baseline)")
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
