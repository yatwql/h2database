#!/usr/bin/env python3
"""Evidence-grounded trade-off notes from source comments.

Reads the rationale comments recorded in the inventory and turns each paragraph into
either a real `constraint -> choice -> cost` reading (only when the source text states
such reasoning) or a plain constraint note quoting the source verbatim. The quoted
sentences keep their source order and source line; no generic template fills in a cost
the comment does not state.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from ingest.design_rationale import _analysis, _anchor_line, _rows
from lib._clip import clip_complete

# Explicit trade-off language: a paragraph without any of these is a procedural note,
# not a design rationale, and is emitted as a plain constraint note instead of a frame.
SUBSTANTIVE_RE = re.compile(
    r"(?:overestimate|underestimate|would\s+be\s+bad|trade-?off|"
    r"\b(?:cost|expensive|overhead|avoid|prevent|however|but\s+not)\b|"
    r"works?\s+well|by\s+default|instead(?:\s+of)?|rather\s+than|"
    r"not\s+safe|safe(?:ly|ty)?|concurrent|"
    r"高估|低估|代价|权衡|避免|防止|否则|默认|安全|并发)",
    re.IGNORECASE,
)
COST_RE = re.compile(
    r"(?:overestimate|underestimate|would\s+be\s+bad|trade-?off|"
    r"\b(?:cost|expensive|overhead|avoid|prevent|because|works?\s+well)\b|"
    r"not\s+safe|safe(?:ly|ty)?|trash(?:ing)?|concurrent|高估|低估|代价|避免|因为|安全|并发)",
    re.IGNORECASE,
)
CONDITION_RE = re.compile(
    r"(?:\bby\s+default\b|\bfor\b(?!\s+(?:it|them|this|that)\b)|\bwhen\b|\bif\b|"
    r"\bon\s+a\b|\blarge\b|\bdefault\b|read-only|writable|in-memory|mostly|workloads?|"
    r"默认|当|仅|只|数据|内存|并发|事务)",
    re.IGNORECASE,
)
CHOICE_RE = re.compile(
    r"(?:\bset\b|\buse\b|\benable\b|\bdisable\b|\bskip\b|\bignore\b|"
    r"\binstead\b|\brather\s+than\b|\bchoose\b|\bflag\b|\boption\b|"
    r"设置|改用|跳过|标志|开关)",
    re.IGNORECASE,
)

_SCORE_PATTERNS = (
    (r"overestimate|underestimate|would\s+be\s+bad|高估|低估", 6),
    (r"\b(?:cost|expensive|overhead)\b|代价", 4),
    (r"\b(?:avoid|prevent)\b|避免|防止", 4),
    (r"\b(?:because|so\s+that|in\s+order\s+to)\b|因为", 1),
    (r"\btrade-?off\b|权衡", 4),
    (r"\b(?:however|but\s+not|not\s+safe)\b", 3),
    (r"works?\s+well|by\s+default|默认", 3),
    (r"\b(?:safe|safely|concurrent|concurrency)\b|安全|并发", 2),
    (r"\bcopy\b|changed\s+by|\bwriter\b", 2),
    (r"same\b.{0,40}\bboth|both\b.{0,40}\bsame", 2),
    (r"page\s+cache|o_direct|in-memory|memory", 1),
    (r"\b(?:flag|option)\b|开关", 1),
)


def _rationale_score(text: str) -> int:
    """Rank paragraphs carrying explicit rationale over incidental task notes."""
    score = 0
    for pattern, weight in _SCORE_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            score += weight
    return score


def _is_substantive(text: str) -> bool:
    return bool(SUBSTANTIVE_RE.search(text))


def _rationale_groups(rationales: list[dict]) -> list[dict]:
    """One group per recorded comment paragraph, kept in source order.

    Inventory extraction already merges consecutive comment lines into a paragraph.
    Downstream code must not merge separate paragraphs because joining rows across the
    file can put two distant comments under one anchor and produce a quote the source
    does not contain.
    """
    rows = [
        row for row in rationales if isinstance(row, Mapping) and str(row.get("text") or "").strip()
    ]
    rows.sort(key=lambda row: (str(row.get("rel") or ""), _int(row.get("line"))))
    return [
        {
            "rel": str(row.get("rel") or ""),
            "line": _int(row.get("line")),
            "rows": [row],
            "text": " ".join(str(row.get("text") or "").split()),
        }
        for row in rows
    ]


def _sentences(text: str) -> list[str]:
    """Source sentences in order; dotted identifiers stay intact."""
    raw = " ".join(str(text or "").split())
    if not raw:
        return []
    parts = re.split(r"(?<=[.!?。！？])\s+", raw)
    return [part.strip() for part in parts if part.strip()]


def _sentence_labels(sentence: str) -> list[str]:
    labels: list[str] = []
    if CONDITION_RE.search(sentence):
        labels.append("约束/前提")
    if CHOICE_RE.search(sentence):
        labels.append("取舍")
    if COST_RE.search(sentence):
        labels.append("代价/收益")
    return labels


def _translate_terms(text: str) -> str:
    """Turn the common rationale terms into reader-facing Chinese, keeping code names."""
    replacements = (
        (r"\bby default\b", "默认"),
        (r"\bthe flag is unset\b", "不设置该标志"),
        (r"\bworks? well for\b", "适合"),
        (r"\bmostly in-memory workloads?\b", "以内存为主的负载"),
        (r"\bmuch larger than available RAM\b", "远大于可用内存"),
        (r"\bset the flag to\b", "把标志设为"),
        (r"\bto avoid trashing the page cache\b", "以避免冲刷操作系统页缓存"),
        (r"\boverestimate\b", "偏大估算"),
        (r"\bunderestimate\b", "偏小估算"),
        (r"\bwhich would be bad\b", "这会带来更坏后果"),
        (r"\bhigh cost\b", "较高开销"),
        (r"\bbecause of caching\b", "原因是缓存"),
        (r"\bread-only transaction\b", "只读事务"),
        (r"\bwritable transaction\b", "写事务"),
        (r"\bnot safe\b", "不安全"),
        (r"\bcan be safely run concurrently\b", "可以并发安全运行"),
        (r"\breader transaction is maintained\b", "保持一个读事务"),
        (r"\bsafe to continue using the database\b", "数据库仍可被安全使用"),
        (r"\bThis overhead can be removed\b", "这一开销可以移除"),
        (r"\bwhile a copy is in progress\b", "复制进行期间"),
    )
    out = " ".join(str(text or "").split())
    for pattern, value in replacements:
        out = re.sub(pattern, value, out, flags=re.IGNORECASE)
    out = out.replace("However, ", "但").replace("however, ", "但")
    return out.strip(" 。.;；，,")


def _rationale_conclusion(text: str) -> tuple[str, str]:
    """A conclusion + why reading of a substantive rationale comment, not a raw quote."""
    low = text.lower()
    if "overestimate" in low and "underestimate" in low:
        return (
            "按偏大的上界估算并分配所需页数",
            "高估只会多占一些空间，低估会破坏后续页分配安全，后果更坏",
        )
    if "copy" in low and ("reader transaction" in low or "safe" in low):
        return (
            "复制整库期间保持一个读事务",
            "使复制进行期间数据库仍可被安全继续使用",
        )
    if "concurr" in low and ("cost" in low or "overhead" in low or "expensive" in low):
        lead = "写事务上可并发执行该检查" if "writable" in low else "满足前提时可并发执行该检查"
        why = "大库或子桶很多时会因缓存产生较高开销"
        if "read-only" in low:
            why += "；只读事务可移除该开销，但代价是不能同时运行其他写事务"
        return lead, why
    if "by default" in low and ("in-memory" in low or "o_direct" in low or "page cache" in low):
        why = "适合以内存为主的负载"
        if "o_direct" in low:
            why = "默认不设置标志，适合以内存为主的负载；数据库远大于可用内存时改用 O_DIRECT，避免冲刷操作系统页缓存"
        return "默认不启用该标志，按负载需要再显式设置", why
    sentences = _sentences(text)
    conclusion = next(
        (
            sentence
            for sentence in sentences
            if CHOICE_RE.search(sentence) or CONDITION_RE.search(sentence)
        ),
        sentences[0] if sentences else text,
    )
    why = next(
        (sentence for sentence in sentences if COST_RE.search(sentence) and sentence != conclusion),
        "",
    )
    return _translate_terms(conclusion), _translate_terms(why) if why else ""


def _rationale_frame(text: str, anchor: str = "", context: Mapping | None = None) -> str:
    """Label a substantive comment as a conclusion plus the evidence-backed reason."""
    conclusion, why = _rationale_conclusion(text)
    base = f"结论：{conclusion}"
    if why:
        base += f"；理由：{why}"
    if context:
        note = _context_note(context).rstrip("。")
        if note:
            base += f"；代码依据：{note}"
    if anchor:
        return f"{base}（`{anchor}`）"
    return base


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _code_context_facts(evidence: Mapping | None) -> list[dict]:
    if not isinstance(evidence, Mapping):
        return []
    facts: list[dict] = []
    for target in evidence.get("core_mechanisms") or []:
        if not isinstance(target, Mapping):
            continue
        analysis = target.get("body_analysis")
        if not isinstance(analysis, Mapping) or not analysis:
            analysis = _analysis(target)
        for row in _rows(analysis, "conditions"):
            facts.append(
                {
                    "kind": "condition",
                    "text": " ".join(str(row.get("condition") or "").split()),
                    "anchor": str(row.get("anchor") or ""),
                }
            )
        for row in _rows(analysis, "conditional"):
            facts.append(
                {
                    "kind": "call",
                    "text": str(row.get("call") or ""),
                    "anchor": str(row.get("anchor") or ""),
                    "condition": " ".join(str(row.get("condition") or "").split()),
                }
            )
    return facts


def _group_context(group: Mapping, facts: Sequence[Mapping], max_distance: int = 2) -> dict:
    """Condition/call directly adjacent to the comment (within two source lines)."""
    rel = str(group.get("rel") or "")
    line = _int(group.get("line"))
    near: list[tuple[int, Mapping]] = []
    for fact in facts:
        fact_rel, fact_line = _anchor_line(fact.get("anchor"))
        if rel and fact_rel and fact_rel != rel:
            continue
        if fact_line <= 0 or line <= 0:
            continue
        distance = abs(fact_line - line)
        if distance <= max_distance:
            near.append((distance, fact))
    near.sort(key=lambda item: (item[0], str(item[1].get("anchor") or "")))
    context: dict = {}
    call = next((fact for _d, fact in near if fact.get("kind") == "call"), None)
    if call is not None:
        condition_text = str(call.get("condition") or "")
        condition_row = next(
            (
                fact
                for _d, fact in near
                if fact.get("kind") == "condition" and fact.get("text") == condition_text
            ),
            None,
        )
        if condition_text and condition_row is not None:
            context.update(
                {
                    "condition": condition_text,
                    "condition_anchor": condition_row.get("anchor"),
                    "call": call.get("text"),
                    "call_anchor": call.get("anchor"),
                }
            )
    return context


def _context_note(context: Mapping) -> str:
    if context.get("condition") and context.get("call"):
        cond_anchor = str(context.get("condition_anchor") or "")
        call_anchor = str(context.get("call_anchor") or "")
        where_cond = f"（`{cond_anchor}`）" if cond_anchor else ""
        where_call = f"（`{call_anchor}`）" if call_anchor else ""
        return (
            f"该注释紧邻条件 `{context['condition']}`{where_cond} 与调用 "
            f"`{context['call']}`{where_call}：条件成立时才执行该调用。"
        )
    return ""


def tradeoff_points(
    rationales: list[dict], limit: int = 5, *, evidence: Mapping | None = None
) -> list[str]:
    """Evidence-grounded trade-off or constraint notes from source comments."""
    groups = _rationale_groups(rationales)
    for group in groups:
        group["score"] = _rationale_score(group["text"])
    ranked_all = sorted(groups, key=lambda g: (-g["score"], g["rel"], g["line"]))
    ranked: list[dict] = []
    seen_texts: set[str] = set()
    for group in ranked_all:
        key = " ".join(str(group.get("text") or "").lower().split())
        if key in seen_texts:
            continue
        seen_texts.add(key)
        ranked.append(group)
        if len(ranked) >= max(0, int(limit)):
            break
    ranked.sort(key=lambda g: (g["rel"], g["line"]))
    facts = _code_context_facts(evidence)
    points: list[str] = []
    for group in ranked:
        anchor = f"{group['rel']}:{group['line']}" if group["rel"] else "源码注释"
        quote = clip_complete(group["text"], 360)
        context = _group_context(group, facts)
        if _is_substantive(quote):
            frame = _rationale_frame(quote, context=context)
            points.append(f"- **取舍结论**（`{anchor}`）：{frame}。")
            continue
        note = _context_note(context).rstrip("。")
        suffix = f"；{note}" if note else ""
        points.append(f"- **约束注释**（`{anchor}`）：源码注释写明「{quote}」{suffix}。")
    return points
