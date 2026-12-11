#!/usr/bin/env python3
"""Prove a prose edit did not cost the book anything it had.

Rewriting sentences is the one edit where a gate that only measures readability rewards
damage: split enough clauses, drop the hedges and the identifiers that made a sentence
long, and the ratio improves while the book gets vaguer. This compares the manuscript on
disk against a git revision and refuses the edit when anything the prose carried —
backticked identifiers, numbers, source coordinates, figure references, hedge words — came
out shorter, or when a paragraph came out with fewer sentences than it went in with and no
paragraph split accounts for it.

The hedge list errs toward false alarms on purpose: refusing a good edit costs a paragraph
of reading, letting a dropped qualifier through costs the claim. `约` is the one entry that
needed a guard: it is the second half of 节约 / 合约 / 违约 / 契约 / 条约 / 租约 / 续约 /
解约 / 履约 / 规约 / 制约, where the quantity behind it belongs to the word — `节约 10 度`
is a saving, not an approximation.

The comparison is of what the prose says, not of how it spelled it: a quantity counts by its
value (`10` and `十` are one quantity) and an approximation under one token (`约 10 块` bounds
the number the way `十块左右` does). Subtracting spellings refused a synonym rewrite that lost
nothing; dropping the quantity or the bound still loses the token.

It reports the reading that prompted the edit too (long-sentence ratio before and after,
measured the way `audit/prose_quality.py` measures it), so the improvement and its price
are on the same screen.

Exit codes: 0 nothing lost, 1 facts lost, 2 the comparison could not run (no git, an
unknown revision, or a root that is not a book) — a check that did not run is not a pass.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _fsutil, _mdutil

IDENT = re.compile(r"`([^`\n]{2,})`")
COORD = re.compile(r"[A-Za-z_][\w.]*\.(?:java|kt|py|go|rs|c|cs|ts):\d+(?:-\d+)?")
FIGURE = re.compile(r"图\s*\d+-\d+")
# A qualifier a rewrite must not quietly drop: dropping one turns a bounded claim into a
# general one, which is the failure mode a readability score cannot see. The list errs
# toward false alarms — a word listed here that was not a qualifier refuses one good edit,
# a qualifier left out passes one bad one. `约` only counts before a quantity, so 约束 and
# 约定 never qualify (`定` and `束` are not numbers). It also has to be the whole word: it
# is the second half of 节约 / 合约 / 违约 / 契约 / 条约 / 租约 / 续约 / 解约 / 履约 /
# 规约 / 制约, and the quantity behind any of them belongs to the word.
HEDGE = re.compile(
    r"一般来说|基本上|绝大多数|通常|往往|多数|大致|大概|一般"
    r"|(?<![节合违契条租续解履规制])约(?=\s*[\d一二三四五六七八九十百千万亿两半几])"
    r"|可能|应当|建议|只|仅|都|一律|所有"
)

# A quantity and an approximation are facts however they are spelled: `约 10 块` and
# `十块左右` bound the same number the same way. The tables below let a numeral state its
# value, which is what a digit already states.
NUMERAL_CHARS = "零一二三四五六七八九十百千万亿两"
NUMERAL_DIGITS = {
    "零": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}
NUMERAL_UNITS = {"十": 10, "百": 100, "千": 1000}
NUMERAL_SECTIONS = {"万": 10**4, "亿": 10**8}
SECTION_CHARS = "".join(NUMERAL_SECTIONS)
# What makes a numeral run a quantity rather than the first character of a word: a measure
# word behind it (十块, 五行, 三次), without which 一般, 一致, 一起 and 上下文 read as numbers.
MEASURE_WORDS = "块个行条张页次层位秒份种段章节处点倍成天年月日字列项句组套批篇根支只件台步轮类元人"
# A measure word behind the numeral, whitespace allowed: the digits branch already keeps
# the space a rewrite can put between value and word (`50 万`), and reading `十 块` as no
# quantity at all reported a notation rewrite as a lost one.
MEASURE_RE = re.compile(rf"\s*[{MEASURE_WORDS}]")
# A quantity is written as digits, as a numeral, or as digits scaled by a section word —
# `50 万` is one quantity and not fifty plus ten thousand.
QUANTITY_RE = re.compile(
    rf"(?P<digits>\d+(?:\.\d+)?)(?:\s*(?P<section>[{SECTION_CHARS}]))?"
    rf"|(?P<numeral>[{NUMERAL_CHARS}]+)"
)
# An approximation a rewrite may respell; the token the inventory counts is what it states.
APPROXIMATION = "≈"
APPROXIMATION_SPELLINGS = ("约", "大约", "大概", "大致")
# `左右` states an approximation only behind a quantity; on its own it is a left/right pair
# (左右子树), so it is read with the quantity in front of it.
SUFFIX_APPROXIMATION = re.compile(rf"(?<=[{NUMERAL_CHARS}\d])[^\s，。；：、！？]{{0,3}}\s*左右")
# git is a local child process; a hung `git show` must not hold the gate open
GIT_TIMEOUT_S = 60
GIT_QUERY_TIMEOUT_S = 30


class CannotCompare(RuntimeError):
    """The comparison could not run: no git, an unknown revision, or a root that is no book."""


def fence_stripped(text: str) -> str:
    """Prose only: the same reduction the prose gate measures sentences on.

    One authority for "what is a sentence here" — `lib._mdutil.prose_only` drops fenced
    blocks, table rows, headings, captions and HTML comments, so the before/after ratio
    this tool prints is the ratio `prose_quality` reports, not a second definition of it.
    """
    return _mdutil.prose_only(text)


def sentences(text: str) -> list[str]:
    """The sentences the reading is measured in: split and filtered as the gate does."""
    return [
        piece.strip()
        for piece in _mdutil.split_sentences(fence_stripped(text))
        if len(piece.strip()) > 6
    ]


def chinese_number(run: str) -> int:
    """The value a Chinese numeral states: 十 is 10, 二十五 is 25, 三千二百 is 3200."""
    total = section = digit = 0
    for char in run:
        if char in NUMERAL_DIGITS:
            digit = NUMERAL_DIGITS[char]
        elif char in NUMERAL_UNITS:
            # a bare 十 / 百 / 千 is one of them: 十五 is fifteen, not zero fifteen
            section += (digit or 1) * NUMERAL_UNITS[char]
            digit = 0
        elif char in NUMERAL_SECTIONS:
            section = (section + digit) or 1
            if char == "万":
                total += section * NUMERAL_SECTIONS[char]
            else:
                total = (total + section) * NUMERAL_SECTIONS[char]
            section = digit = 0
    return total + section + digit


def _scaled(digits: str, section: str | None) -> str:
    """The value a digit string states, scaled when a section word follows it."""
    if not section:
        return digits
    value = float(digits) * NUMERAL_SECTIONS[section]
    return str(int(value)) if value.is_integer() else str(value)


def quantities(prose: str) -> collections.Counter:
    """Every quantity the prose states, counted by value.

    A digit states its value and a numeral states the same one, so both are counted under
    the value: a rewrite that swaps the notation kept the quantity. A numeral is a quantity
    only in front of a measure word, which is what keeps 一般, 一致 and 一起 out of the count.
    """
    counts: collections.Counter = collections.Counter()
    for match in QUANTITY_RE.finditer(prose):
        digits, section, numeral = match.group("digits", "section", "numeral")
        if digits is not None:
            counts[_scaled(digits, section)] += 1
        elif MEASURE_RE.match(prose, match.end()):
            counts[str(chinese_number(numeral))] += 1
    return counts


def hedges(prose: str) -> collections.Counter:
    """Every qualifier the prose states, the spellings of an approximation as one token.

    `约` before a quantity and `左右` behind one bound it the same way; counting their
    spellings apart reported a rewrite that moved the bound as a lost qualifier, while a
    rewrite that dropped it still loses the token here.
    """
    tokens = [
        APPROXIMATION if token in APPROXIMATION_SPELLINGS else token
        for token in HEDGE.findall(prose)
    ]
    tokens += [APPROXIMATION] * len(SUFFIX_APPROXIMATION.findall(prose))
    return collections.Counter(tokens)


def inventory(text: str) -> dict[str, collections.Counter]:
    """What this prose carries, as counts, so a loss shows as a count that fell."""
    prose = fence_stripped(text)
    return {
        "identifiers": collections.Counter(IDENT.findall(prose)),
        "numbers": quantities(prose),
        "coordinates": collections.Counter(COORD.findall(prose)),
        "figures": collections.Counter(FIGURE.findall(prose)),
        "hedges": hedges(prose),
    }


def long_ratio(text: str) -> tuple[float, int, int]:
    """(ratio, long sentences, sentences) measured the way prose_quality measures it."""
    found = sentences(text)
    limit = int(_config.THRESHOLDS.get("long_sentence_chars", 60))
    long_sentences = sum(1 for sentence in found if len(sentence) > limit)
    return (100.0 * long_sentences / max(1, len(found)), long_sentences, len(found))


def paragraphs(text: str) -> list[str]:
    """Prose paragraphs, fenced blocks and their blank lines left out."""
    return [p for p in re.split(r"\n\s*\n", fence_stripped(text)) if p.strip()]


def _stderr(result: subprocess.CompletedProcess) -> str:
    """What git said, on one line, or its exit code when it said nothing."""
    return " ".join(result.stderr.split()) or f"退出码 {result.returncode}"


def repo_root() -> str:
    """The git root above the toolchain; the book lives somewhere below it."""
    try:
        result = subprocess.run(
            ["git", "-C", _config.TOOLCHAIN_ROOT, "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=GIT_QUERY_TIMEOUT_S,
        )
    except OSError as exc:
        raise CannotCompare(f"无法执行 git（{exc}）") from exc
    except subprocess.SubprocessError as exc:
        raise CannotCompare(f"git rev-parse 超时（{GIT_QUERY_TIMEOUT_S} 秒）") from exc
    root = result.stdout.strip()
    if result.returncode != 0 or not root:
        raise CannotCompare(f"「{_config.TOOLCHAIN_ROOT}」不在 git 仓库里：{_stderr(result)}")
    return root


def _git(*args: str, timeout: int = GIT_QUERY_TIMEOUT_S) -> str:
    """git's standard output, or CannotCompare carrying what git said."""
    try:
        result = subprocess.run(
            ["git", "-C", repo_root(), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except OSError as exc:
        raise CannotCompare(f"无法执行 git（{exc}）") from exc
    except subprocess.SubprocessError as exc:
        raise CannotCompare(f"git {' '.join(args)} 超时（{timeout} 秒）") from exc
    if result.returncode != 0:
        raise CannotCompare(f"git {' '.join(args)} 失败：{_stderr(result)}")
    return result.stdout


def at_revision(path: str, revision: str) -> str | None:
    """The file as it stood at `revision`, or None when it did not exist there.

    `changed_manuscripts` has already made git read `revision`, so a revision git cannot
    resolve is refused before this point: what is left is a path that commit does not
    hold, which is exactly the new-file case.
    """
    try:
        _git("cat-file", "-e", f"{revision}:{path}")
    except CannotCompare:
        return None
    return _git("show", f"{revision}:{path}", timeout=GIT_TIMEOUT_S)


def manuscript_pathspec(root: str | None) -> str:
    """The manuscript to compare, as a path git accepts: `--root` names a book, not a repo.

    The manuscript comes from the book's own `[paths]`, the way every other script reads
    it, so a `--root` that is not a book is refused here instead of quietly diffing a
    directory that holds no manuscript and reporting "nothing changed".
    """
    if root:
        book = os.path.abspath(root)
        if os.path.basename(book) == "meta":  # a book keeps its identity in `meta/`
            book = os.path.dirname(book)
        try:
            manuscript = _config.Config(book).manuscript_dir
        except _config.ConfigError as exc:
            raise CannotCompare(f"「{book}」不是一本书：{exc}") from exc
    else:
        manuscript = _config.MANUSCRIPT_DIR
    if not os.path.isdir(manuscript):
        raise CannotCompare(f"「{manuscript}」不是手稿目录")
    top = repo_root()
    try:
        inside = os.path.commonpath([top, os.path.abspath(manuscript)]) == top
    except ValueError:  # different drives or anchors: nothing to compare it against
        inside = False
    if not inside:
        raise CannotCompare(f"「{manuscript}」不在 git 仓库「{top}」里，没有可比对的版本")
    return os.path.relpath(manuscript, top)


def losses(
    before: dict[str, collections.Counter], after: dict[str, collections.Counter]
) -> list[str]:
    """Facts that were there and are not any more."""
    out: list[str] = []
    for kind, counts in before.items():
        missing = counts - after[kind]
        for token, count in sorted(missing.items()):
            out.append(f"{kind} 减少：{token}（少 {count}）")
    return out


def paragraph_losses(before: str, after: str) -> list[str]:
    """Paragraphs that came out with fewer sentences than they went in with.

    Paired by position, and only while the two sides hold the same number of paragraphs:
    a split adds one and a merge drops one, and either shifts every position after it, so
    reading the shift as a loss would refuse the edit that lost nothing.
    """
    was, now = paragraphs(before), paragraphs(after)
    if len(was) != len(now):
        return []
    out: list[str] = []
    for index, (old, new) in enumerate(zip(was, now, strict=True), start=1):
        missing = len(sentences(old)) - len(sentences(new))
        if missing > 0:
            lead = " ".join(new.split())[:30]
            out.append(f"第 {index} 段少了 {missing} 句（现在开头是「{lead}」）")
    return out


def compare(repo_path: str, disk_path: str, revision: str) -> dict:
    """One file's before/after: the reading, and anything it lost."""
    old = at_revision(repo_path, revision)
    new = _fsutil.read_text(disk_path)
    if old is None:
        return {"path": repo_path, "new": True}
    before, after = inventory(old), inventory(new)
    old_ratio, old_long, old_total = long_ratio(old)
    new_ratio, new_long, new_total = long_ratio(new)
    return {
        "path": repo_path,
        "long_before": round(old_ratio, 1),
        "long_after": round(new_ratio, 1),
        "sentences_before": old_total,
        "sentences_after": new_total,
        "paragraphs_before": len(paragraphs(old)),
        "paragraphs_after": len(paragraphs(new)),
        "lost": losses(before, after) + paragraph_losses(old, new),
    }


def changed_manuscripts(manuscript: str, revision: str) -> list[str]:
    """Manuscript files that differ from `revision`, relative to the toolchain root."""
    out = _git("diff", "--name-only", revision, "--", manuscript, timeout=GIT_TIMEOUT_S)
    return [line.strip() for line in out.splitlines() if line.strip().endswith(".md")]


def _repo_path(path: str) -> str:
    """`path` as git prints it (from the repo root) turned into a filesystem path."""
    return path if os.path.isabs(path) else os.path.join(repo_root(), path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="内容改写的前后比对：读数涨了，事实有没有掉")
    parser.add_argument(
        "--since", default="HEAD", metavar="REV", help="对照的 git 版本（默认 HEAD）"
    )
    parser.add_argument("--root", metavar="DIR", help="书籍目录，默认取配置")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        paths = changed_manuscripts(manuscript_pathspec(args.root), args.since)
        if not paths:
            print(f"自 {args.since} 起没有手稿改动")
            return 0
        rows = [compare(path, _repo_path(path), args.since) for path in paths]
    except CannotCompare as exc:
        print(f"error: {exc}")
        return 2
    failed = [row for row in rows if row.get("lost")]
    if args.json:
        print(json.dumps({"rows": rows, "ok": not failed}, ensure_ascii=False, indent=2))
    else:
        for row in rows:
            name = os.path.basename(row["path"])
            if row.get("new"):
                print(f"{name}：新文件")
                continue
            print(
                f"{name}：长句比 {row['long_before']}% → {row['long_after']}%"
                f"（{row['sentences_before']} → {row['sentences_after']} 句，"
                f"{row['paragraphs_before']} → {row['paragraphs_after']} 段）"
            )
            for line in row["lost"]:
                print(f"   LOST {line}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
