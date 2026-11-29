#!/usr/bin/env python3
"""§3.4 and §3.5 of a chapter body: what the packages raise, and what must hold.

Split out of `ingest/chapters.py` for the same reason `api_sections` is: these
sections are pure table assembly over the package inventory and reach the
renderer only through the two callables it passes in.

Both blocks read `failures` / `invariants` from the inventory, which a language
adapter may leave empty. An empty list is not an error: the block then says the
extraction recorded nothing, and the chapter still renders.

What the lead-in of each block owes the reader is the same four things: how many rows
there are, which of them the cap kept and by what rule, what a cut cell loses, and — for
the invariant block — the words the comment scan matched. Each of those is a claim a
table can silently break.
"""
from __future__ import annotations

from collections.abc import Callable

from api_sections import counted_packages
from lib import _mdutil

UNKNOWN_CELL = _mdutil.UNKNOWN_CELL   # a reason the source does not state is a dash
MODE_LABELS = {'throw': '`throw`', 'throws': '声明 `throws`'}
KIND_LABELS = {'assert': '`assert`', 'comment': '注释'}
# A cell that stops mid-token reads as a typo or a different identifier. The adapter cuts
# on a word boundary and appends `…`; the lead-in is where the elision is disclosed, since
# the character alone does not say the text goes on.
REASON_ELISION = '触发点一列过长时按词截断，以 `…` 结尾。'
TEXT_ELISION = '内容一列过长时按词截断，以 `…` 结尾。'


def failure_rows(pkgs_sorted: list) -> list[tuple[str, str, str, str, str]]:
    """(package, type, mode, reason, coordinate) for every recorded failure.

    The package travels with the row so the block can say which packages its capped
    table actually shows — the rows arrive in package order, so one package can fill
    the cap and leave the chapter's other packages without a single row.
    """
    rows: list[tuple[str, str, str, str, str]] = []
    for pkg, info in pkgs_sorted:
        for item in info.get('failures') or []:
            rel = item.get('rel') or ''
            rows.append((pkg, f"`{item['type']}`", MODE_LABELS.get(item['mode'], item['mode']),
                         item.get('reason') or UNKNOWN_CELL,
                         f"`{rel}:{item['line']}`" if rel else UNKNOWN_CELL))
    return rows


def invariant_rows(pkgs_sorted: list) -> list[tuple[str, str, str, str]]:
    """(package, kind, statement, coordinate) for every recorded invariant."""
    rows: list[tuple[str, str, str, str]] = []
    for pkg, info in pkgs_sorted:
        for item in info.get('invariants') or []:
            rel = item.get('rel') or ''
            text = item.get('text') or UNKNOWN_CELL
            rows.append((pkg, KIND_LABELS.get(item['kind'], item['kind']), f"`{text}`",
                         f"`{rel}:{item['line']}`" if rel else UNKNOWN_CELL))
    return rows


def _interleaved(rows: list[tuple], cap: int) -> list[tuple]:
    """At most `cap` rows, one per package in turn, each package in source order.

    Rows arrive grouped by package, so the first `cap` of them can all come from one
    package: a chapter with four packages showed twenty rows of the one that sorts first
    and not a row of the other three, which reads as "this is where the failures are".
    Taking one row per package in turn keeps every package in the table for as long as the
    cap allows, and `_cap_sentence` says the rule out loud.
    """
    buckets: dict[str, list[tuple]] = {}
    for row in rows:
        buckets.setdefault(row[0], []).append(row)
    queues = list(buckets.values())
    taken: list[tuple] = []
    while len(taken) < cap and any(queues):
        for queue in queues:
            if queue and len(taken) < cap:
                taken.append(queue.pop(0))
    return taken


def _shown(rows: list[tuple], cap: int) -> list[tuple]:
    """The rows the table prints: all of them, or one per package in turn when capped."""
    return list(rows) if len(rows) <= cap else _interleaved(rows, cap)


def _package_count(rows: list[tuple]) -> str:
    """The packages the rows came from, named: `` `a`、`b` 2 个包 ``.

    The blocks said `本章主责包`, which is true of a chapter file that holds a whole chapter
    and false of one that holds a part of it: a chapter split over three files owns more
    packages than any one of them carries, so the sentence claimed a scope the rows did not
    cover. Naming the packages cannot be wrong either way, and a reader can check them
    against the module map.
    """
    names = list(dict.fromkeys(row[0] for row in rows))
    listed = '、'.join(f'`{name}`' for name in names)
    return f'{listed} {len(names)} 个包'


def _cap_sentence(rows: list[tuple], cap: int) -> str:
    """Which rows the cap kept and by what rule, as one sentence.

    A lead-in that only counts the rows promises entries the reader will not find, and the
    packages after the cap vanish without a word. Naming both sides keeps the claim true at
    whatever `[generation].max_api_rows` is.
    """
    if len(rows) <= cap:
        return '下表全部列出。'
    shown = _shown(rows, cap)
    return (f'下表按 {cap} 行封顶、按包轮流取行（包内按源码顺序），'
            f'{counted_packages(shown)}；其余 {len(rows) - len(shown)} 条不在表内。')


def _breakdown(labels, rows: list[tuple], index: int) -> str:
    """`label n 条` for every label that occurs, in the order the labels are declared."""
    return '、'.join(f'{label} {sum(1 for row in rows if row[index] == label)} 条'
                     for label in labels
                     if any(row[index] == label for row in rows))


def failure_intro(rows: list[tuple[str, str, str, str, str]], cap: int) -> str:
    """What the failure block lists, split by how each site raises."""
    counted = _breakdown(MODE_LABELS.values(), rows, 2)
    head = f'{_package_count(rows)}共 {len(rows)} 条失败入口'
    if counted:
        head = f'{head}（{counted}）'
    return f'{head}。{_cap_sentence(rows, cap)}{REASON_ELISION}'


def _filter_note(rows: list[tuple], words: list[str]) -> str:
    """Where the comment rows came from: the words, and one row they matched.

    A word list is not a complete list of the rules a source states, so a lead-in that says
    every row is listed read as every invariant the packages hold — a claim the scan never
    made. The sentence names the words and points at a row they hit, which is evidence a
    reader can check.
    """
    if not words:
        return ''
    example = next((row for row in rows if row[1] == KIND_LABELS['comment']), None)
    at = f'（{example[3]} 是命中的一例）' if example else ''
    return (f'注释一项由 {" / ".join(words)} 这组词匹配而来{at}：'
            '表里是扫描命中的行，不是源码里全部的不变量。')


def invariant_intro(rows: list[tuple[str, str, str, str]], cap: int,
                    words: list[str]) -> str:
    """What the invariant block lists, split into assertions and comments."""
    counted = _breakdown(KIND_LABELS.values(), rows, 1)
    head = f'{_package_count(rows)}共 {len(rows)} 条不变量'
    if counted:
        head = f'{head}（{counted}）'
    return f'{head}。{_filter_note(rows, words)}{_cap_sentence(rows, cap)}{TEXT_ELISION}'


def _block(intro: str, headers: list[str], rows: list[list[str]], cap: int,
           table: Callable) -> list[str]:
    """One block body: the lead-in sentence, then the table when there are rows."""
    if not rows:
        return [intro]
    return [intro, '', *table(headers, rows[:cap])]


def risk_sections(cn: int, ctx: dict, *, table: Callable, mark: Callable,
                  cap: int) -> list[str]:
    """§3.4 failure sites and §3.5 invariants: the two blocks this stage adds.

    `cap` is the table cap the renderer applies (`[generation].max_api_rows`); both
    blocks need it to say how much of themselves the cap kept. `ctx['invariant_words']`
    is the word list the adapter's comment scan matched, and is empty for a language that
    records no comment invariants.
    """
    pkgs_sorted = ctx['pkgs_sorted']
    words = ctx.get('invariant_words') or []
    failures = failure_rows(pkgs_sorted)
    invariants = invariant_rows(pkgs_sorted)
    L: list[str] = [f'## {cn}.3.4 失败路径', '']
    L += mark('failure', _block(
        failure_intro(failures, cap) if failures
        else '本章主责包没有记录失败入口：适配器未抽取该语言的异常，或源码里没有抛出点。',
        ['类型', '抛出方式', '触发点', '源码坐标'],
        [list(row[1:]) for row in _shown(failures, cap)], cap, table))
    L += [f'## {cn}.3.5 不变量', '']
    L += mark('invariants', _block(
        invariant_intro(invariants, cap, words) if invariants
        else '本章主责包没有记录不变量：适配器未抽取该语言的断言与注释，或源码里没有。',
        ['类型', '内容', '源码坐标'],
        [list(row[1:]) for row in _shown(invariants, cap)], cap, table))
    return L
