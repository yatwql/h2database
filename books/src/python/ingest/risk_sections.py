#!/usr/bin/env python3
"""§3.3 and §3.4 of a chapter body: what the packages raise, and what must hold.

Split out of `ingest/chapters.py` for the same reason `api_sections` is: these
sections are pure table assembly over the package inventory and reach the
renderer only through the two callables it passes in.

Both blocks read `failures` / `invariants` from the inventory, which a language
adapter may leave empty. An empty list is not an error: the block then says the
extraction recorded nothing, and the chapter still renders.
"""
from __future__ import annotations

from collections.abc import Callable

from api_sections import counted_packages
from lib import _mdutil

UNKNOWN_CELL = _mdutil.UNKNOWN_CELL   # a reason the source does not state is a dash
MODE_LABELS = {'throw': '`throw`', 'throws': '声明 `throws`'}
KIND_LABELS = {'assert': '`assert`', 'comment': '注释'}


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


def _capped_intro(head: str, rows: list[tuple], cap: int) -> str:
    """The block's lead-in: how many rows exist, and which of them the cap kept.

    A lead-in that only counts the rows promises entries the reader will not find,
    and the packages after the cap vanish without a word. Naming both sides keeps the
    claim true at whatever `[generation].max_api_rows` is.
    """
    if len(rows) <= cap:
        return f'{head}，全部列出。'
    shown, hidden = rows[:cap], rows[cap:]
    return (f'{head}；下表按 {cap} 行封顶，只列出 {counted_packages(shown)}，'
            f'其余 {len(hidden)} 条（{counted_packages(hidden)}）不在表内。')


def _breakdown(labels, rows: list[tuple], index: int) -> str:
    """`label n 条` for every label that occurs, in the order the labels are declared."""
    return '、'.join(f'{label} {sum(1 for row in rows if row[index] == label)} 条'
                     for label in labels
                     if any(row[index] == label for row in rows))


def failure_intro(rows: list[tuple[str, str, str, str, str]], cap: int) -> str:
    """What the failure block lists, split by how each site raises."""
    counted = _breakdown(MODE_LABELS.values(), rows, 2)
    head = f'本章主责包中 {len(rows)} 条失败入口'
    return _capped_intro(f'{head}（{counted}）' if counted else head, rows, cap)


def invariant_intro(rows: list[tuple[str, str, str, str]], cap: int) -> str:
    """What the invariant block lists, split into assertions and comments."""
    counted = _breakdown(KIND_LABELS.values(), rows, 1)
    head = f'本章主责包中 {len(rows)} 条不变量'
    return _capped_intro(f'{head}（{counted}）' if counted else head, rows, cap)


def _block(intro: str, headers: list[str], rows: list[list[str]], cap: int,
           table: Callable) -> list[str]:
    """One block body: the lead-in sentence, then the table when there are rows."""
    if not rows:
        return [intro]
    return [intro, '', *table(headers, rows[:cap])]


def risk_sections(cn: int, ctx: dict, *, table: Callable, mark: Callable,
                  cap: int) -> list[str]:
    """§3.3 failure sites and §3.4 invariants: the two blocks this stage adds.

    `cap` is the table cap the renderer applies (`[generation].max_api_rows`); both
    blocks need it to say how much of themselves the cap kept.
    """
    pkgs_sorted = ctx['pkgs_sorted']
    failures = failure_rows(pkgs_sorted)
    invariants = invariant_rows(pkgs_sorted)
    L: list[str] = [f'### {cn}.3.3 失败路径', '']
    L += mark('failure', _block(
        failure_intro(failures, cap) if failures
        else '本章主责包没有记录失败入口：适配器未抽取该语言的异常，或源码里没有抛出点。',
        ['类型', '抛出方式', '触发点', '源码坐标'],
        [list(row[1:]) for row in failures], cap, table))
    L += [f'### {cn}.3.4 不变量', '']
    L += mark('invariants', _block(
        invariant_intro(invariants, cap) if invariants
        else '本章主责包没有记录不变量：适配器未抽取该语言的断言与注释，或源码里没有。',
        ['类型', '内容', '源码坐标'],
        [list(row[1:]) for row in invariants], cap, table))
    return L
