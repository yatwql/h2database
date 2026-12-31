#!/usr/bin/env python3
"""Design-choice paragraph helpers split out of `ingest.design_rationale`."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from ingest import mechanism_dossier, mechanism_facts

UNDO_CALL_RE = re.compile(r"(?:^|[._])(?:rollback|restore|revert|undo)", re.IGNORECASE)
PRECONDITION_RE = re.compile(
    r"(?:\b(?:before|prior to|prerequisite|requires?|required|only if|only when|unless|"
    r"must first|in order to)\b|之前|以前|前提|仅在|除非|需要先|先.{0,8}再)",
    re.IGNORECASE,
)


def _is_undo_call(name: str) -> bool:
    return bool(UNDO_CALL_RE.search(str(name or "")))


def _states_precondition(text: str) -> bool:
    return bool(PRECONDITION_RE.search(str(text or "")))


def _format_coords(values: Sequence[object], *, limit: int = 4) -> str:
    coords: list[str] = []
    for value in values:
        text = str(value or "").strip().strip("`")
        if not text or text == "无源码坐标" or text in coords:
            continue
        coords.append(text)
    return "、".join(f"`{item}`" for item in coords[:limit]) or "无源码坐标"


def _returns_error_value(row: Mapping) -> bool:
    """A branch only earns the cleanup sentence when it returns an actual value."""
    text = str(row.get("text") or "")
    return any(
        match.group(1).strip(" };") for match in re.finditer(r"\breturn\b\s*([^;}\n]*)", text)
    )


def _has_cleanup_call(row: Mapping) -> bool:
    """Whether a failure branch records a cleanup-like recovery call."""
    for entry in row.get("recovery") or []:
        name = str(entry.get("call") or "") if isinstance(entry, Mapping) else str(entry or "")
        if set(mechanism_dossier.mechanism_name_parts(name)) & mechanism_facts.CLEANUP_VERBS:
            return True
    return False


def _early_branch_details(analysis: Mapping, early: Sequence[Mapping]) -> list[str]:
    """What each early condition actually does on its true branch, from recorded sites."""
    try:
        sites, _nested = mechanism_dossier.branch_sites(analysis)
    except Exception:
        sites = []
    by_condition: dict[str, list[Mapping]] = {}
    for site in sites:
        condition = " ".join(str(site.get("condition") or "").split())
        if condition:
            by_condition.setdefault(condition, []).append(site)
    details: list[str] = []
    seen: set[str] = set()
    for row in early:
        condition = " ".join(str(row.get("condition") or "").split())
        if not condition or condition in seen:
            continue
        seen.add(condition)
        line = int(row.get("line") or -1)
        candidates = by_condition.get(condition) or []
        site = (
            min(
                candidates,
                key=lambda candidate: abs(int(candidate.get("line") or -1) - line),
            )
            if candidates
            else {}
        )
        anchor = str(row.get("anchor") or row.get("condition_anchor") or "")
        where = f"`{anchor}`" if anchor else "入口坐标"
        parts: list[str] = []
        effect = " ".join(str(site.get("returns") or "").split()).rstrip(";")
        calls = [
            str(call.get("call") or "")
            for call in site.get("calls") or []
            if isinstance(call, Mapping) and str(call.get("call") or "")
        ]
        if effect:
            parts.append(f"成立时 `{effect}`")
        if calls:
            parts.append("成立时调用 " + "、".join(f"`{name}`" for name in calls[:2]))
        if not parts:
            parts.append("源码未记录成立时的显式返回或调用")
        details.append(f"条件 `{condition}`（{where}）{'，'.join(parts)}")
    return details


def _design_choice_paragraph(
    *,
    lead: str = "",
    problem: str,
    choice: str,
    invariant: str,
    consequence: str,
    coordinates: Sequence[object] = (),
) -> str:
    """One source-event paragraph framing the problem, choice, invariant and risk."""
    risk = consequence[1:] if consequence.startswith("若") else consequence
    return (
        f"{lead}要解决的是：{problem}。做法是：{choice}；必须满足的不变量是：{invariant}。"
        f"否则{risk}。坐标：{_format_coords(coordinates)}。"
    )


def _lock_quotes(_r, evidence: Mapping) -> list[tuple[str, str]]:
    quotes: list[tuple[str, str]] = []
    raw_re = re.compile(
        r"block|deadlock|re-?mmap|remap|mmap.{0,40}(?:resize|grow|remap)|阻塞|重映射",
        re.I,
    )
    for _name, item, analysis in _r._evidence_analyses(evidence):
        raw = str(item.get("entry_body") or item.get("body") or "")
        if not raw:
            continue
        rel, base = _r._anchor_line(
            item.get("anchor") or item.get("entry_anchor") or analysis.get("source_anchor")
        )
        for index, line in enumerate(raw.splitlines()):
            if "//" not in line and "#" not in line:
                continue
            comment = line.split("//", 1)[-1] if "//" in line else line.split("#", 1)[-1]
            text = " ".join(comment.split())
            if not text or not raw_re.search(text):
                continue
            anchor = f"{rel}:{base + index}" if rel and base > 0 else ""
            quotes.append((text, anchor))
            break
    return quotes


def lock_release_motivation(evidence: Mapping) -> str:
    """Lock releases in close paths and the blocking consequence of missing them."""
    from ingest import design_rationale as _r

    releases: list[tuple[str, Mapping]] = []
    for name, _item, analysis in _r._evidence_analyses(evidence):
        for key in ("main", "conditional"):
            for row in _r._rows(analysis, key):
                call = str(row.get("call") or "")
                low = call.lower()
                if "unlock" not in low or "lock" not in low:
                    continue
                releases.append((name, row))
    if not releases:
        return ""
    quotes = _lock_quotes(_r, evidence)
    bits: list[str] = []
    coordinates: list[str] = []
    seen: set[tuple[str, str]] = set()
    write_lock = False
    mmap_lock = False
    for name, row in releases:
        call = str(row.get("call") or "")
        key = (name, call)
        if key in seen:
            continue
        seen.add(key)
        anchor = str(row.get("anchor") or "")
        condition = " ".join(str(row.get("condition") or "").split())
        cond_text = f"在条件 `{condition}` 下" if condition else ""
        bits.append(f"`{name}` {cond_text}调用 `{call}`" + (f"（`{anchor}`）" if anchor else ""))
        coordinates.append(anchor)
        low = call.lower()
        if "rwlock" in low or "write" in low:
            write_lock = True
        if "mmaplock" in low or "mmap" in low:
            mmap_lock = True
    if not bits:
        return ""
    for text, anchor in quotes[:2]:
        where = f"（`{anchor}`）" if anchor else ""
        bits.append(f"源码注释写明「{text}」{where}")
        coordinates.append(anchor)
    kinds: list[str] = []
    if write_lock:
        kinds.append("写事务写锁")
    if mmap_lock:
        kinds.append("mmap 访问锁")
    scope = "、".join(kinds) or "事务持有的锁"
    return _design_choice_paragraph(
        lead="锁契约：",
        problem="写事务互斥与 mmap 重映射都依赖锁在事务结束时归还，持有者不释放会阻塞后续请求",
        choice="；".join(bits),
        invariant=f"关闭路径必须释放已获取的{scope}，恢复后续写事务与 mmap 重映射的进入条件",
        consequence=("漏掉收束会让后续写事务或 mmap 重映射被阻塞，写操作与数据库扩容无法推进"),
        coordinates=coordinates,
    )
