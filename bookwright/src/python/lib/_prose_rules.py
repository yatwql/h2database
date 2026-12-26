"""Shared sentence-fragment rules for the drafting contract and manuscript audit.

Both the LLM contract (before a draft is accepted) and `audit/book_consistency.py`
(after the manuscript exists) must agree on what a truncated sentence is; keeping the
patterns in one module prevents one gate from accepting what the other rejects. The
mechanism contract adds the same kind of shared checks for cross-chapter placeholders,
counted claims and unclosed quotations.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

ACTION_TRUNCATION_RE = re.compile(r"(?:得到|返回|传入|指向|调用|落入|转为)\s+[A-Za-z_]\w*[.。]")
SUBJECTLESS_RE = re.compile(r"^是[^，。；]{1,20}[。]$")
# A sentence opening with `则` lost the condition it hangs on; `从而…` is ordinary prose.
LEADING_LEAD_RE = re.compile(r"^则(?!是)")
BROKEN_TOKEN_SPACE_RE = re.compile(r"\)\.\s+(?=[a-z_])")

QUOTE_PAIRS = {"「": "」", "『": "』", "“": "”"}
# Builtin/primitive names that read as calls in source but build values (type conversions).
TYPE_CONVERSION_NAMES = frozenset(
    {
        "any",
        "bool",
        "byte",
        "char",
        "complex64",
        "complex128",
        "double",
        "error",
        "float",
        "float32",
        "float64",
        "int",
        "int8",
        "int16",
        "int32",
        "int64",
        "long",
        "rune",
        "short",
        "size_t",
        "string",
        "str",
        "uint",
        "uint8",
        "uint16",
        "uint32",
        "uint64",
        "uintptr",
        "unsafe.Pointer",
    }
)
PLACEHOLDER_PATTERNS = (
    re.compile(r"详见(?:第[0-9一二三四五六七八九十百]+章|别章|其他章节|书末(?:的)?术语表|术语表)"),
    re.compile(r"参见(?:别章|其他章节|术语表)"),
    re.compile(r"见(?:书末的?)?术语表"),
    re.compile(r"详见别处"),
)
COUNT_CLAIM_PATTERNS = {
    "paths": re.compile(r"(\d+)\s*(?:条|个)?\s*(?:可解析|代表性|生产)?(?:调用)?路径"),
    "mechanisms": re.compile(r"(\d+)\s*(?:个|组|条)\s*机制(?:档案|族)?(?:链)?"),
    "units": re.compile(r"(\d+)\s*(?:个|类)\s*(?:核心|实质)?单元"),
    "invariants": re.compile(r"(\d+)\s*条\s*不变量"),
    "failures": re.compile(r"(\d+)\s*(?:条|个|处)\s*(?:失败入口|失败点|失败分支)"),
    "dependencies": re.compile(r"(\d+)\s*条\s*(项目内|外部|包级|依赖)"),
    "packages": re.compile(r"(\d+)\s*个\s*包(?!级|内|含|装|括)"),
}
COUNT_KEYS = tuple(COUNT_CLAIM_PATTERNS)
# Internal generator wording and template phrases that must never reach a reader.
INTERNAL_JARGON_PATTERNS = (
    re.compile(r"候选单元表同源|候选单元表"),
    re.compile(r"\d+\s*行封顶|行封顶"),
    re.compile(r"覆盖矩阵"),
    re.compile(r"扫描命中行"),
    re.compile(r"同源"),
)
# Evidence that a trade-off section states a constraint, choice or cost rather than
# only restating counts/coordinates.
TRADEOFF_CUE_RE = re.compile(
    r"(?:约束|取舍|代价|换取|避免|否则|因为|宁可|而不是|风险边界|"
    r"trade-?off|constraint|\bcost\b|otherwise|\bavoid(?:s|ed|ing)?\b)",
    re.IGNORECASE,
)


def internal_jargon_fragments(text: str) -> list[str]:
    """Internal generator wording/template phrases leaked into reader-facing prose."""
    found: list[str] = []
    for pattern in INTERNAL_JARGON_PATTERNS:
        for match in pattern.finditer(text):
            phrase = match.group(0)
            if phrase and phrase not in found:
                found.append(phrase)
    return found


def has_tradeoff_narrative(text: str) -> bool:
    """Whether a trade-off section says why a design choice costs something."""
    return bool(TRADEOFF_CUE_RE.search(text))


def sentence_fragment_code(piece: str) -> str:
    """Return the fragment kind for one sentence, or empty when it is complete."""
    text = piece.strip()
    if ACTION_TRUNCATION_RE.fullmatch(text):
        return "action"
    if len(text) <= 24 and SUBJECTLESS_RE.match(text):
        return "subjectless"
    if LEADING_LEAD_RE.match(text):
        return "subjectless"
    return ""


def sentence_fragments(text: str) -> list[tuple[str, str]]:
    """All fragment sentences in a paragraph, in source order."""
    found: list[tuple[str, str]] = []
    for sentence in re.split(r"(?<=[。！？])", text):
        piece = sentence.strip()
        if not piece:
            continue
        code = sentence_fragment_code(piece)
        if code:
            found.append((code, piece))
    return found


def unclosed_quote(text: str) -> str:
    """The first unclosed quotation opening in `text`, or '' when balanced."""
    stack: list[str] = []
    for char in text:
        if char in QUOTE_PAIRS:
            stack.append(QUOTE_PAIRS[char])
        elif stack and char == stack[-1]:
            stack.pop()
    return stack[-1] if stack else ""


def placeholder_fragments(text: str) -> list[str]:
    """Cross-chapter / glossary pointer placeholders that hide mechanism facts."""
    found: list[str] = []
    for pattern in PLACEHOLDER_PATTERNS:
        match = pattern.search(text)
        if match and match.group(0) not in found:
            found.append(match.group(0))
    return found


def parse_counts(value: object) -> dict[str, int]:
    """Parse the single-count fact string (`paths=2；units=3`) into integers."""
    if isinstance(value, Mapping):
        parsed: dict[str, int] = {}
        for key, raw in value.items():
            try:
                parsed[str(key)] = int(raw)  # type: ignore[arg-type]
            except (TypeError, ValueError):
                continue
        return parsed
    text = str(value or "")
    parsed = {}
    for part in re.split(r"[；;、,\n]+", text):
        key, sep, raw = part.partition("=")
        if not sep:
            continue
        try:
            parsed[key.strip()] = int(raw.strip())
        except ValueError:
            continue
    return parsed


def count_conflicts(text: str, counts: object) -> list[str]:
    """Claimed mechanism counts in `text` that contradict the single count source."""
    known = parse_counts(counts)
    if not known:
        return []
    problems: list[str] = []
    for key, pattern in COUNT_CLAIM_PATTERNS.items():
        if key not in known:
            continue
        for match in pattern.finditer(text):
            claimed = int(match.group(1))
            claim_key = key
            qualifier = match.group(2) if key == "dependencies" and match.lastindex == 2 else ""
            if qualifier.startswith(("项目内", "包级")) and "dependencies_internal" in known:
                claim_key = "dependencies_internal"
            elif qualifier.startswith("外部") and "dependencies_external" in known:
                claim_key = "dependencies_external"
            if claim_key not in known:
                continue
            if claimed != known[claim_key]:
                problems.append(
                    f"count conflict: claimed {claimed} for {claim_key}, "
                    f"facts say {known[claim_key]}"
                )
                break
    return problems


SUMMARY_TRADEOFF_RE = re.compile(
    r"(?:设计上|取舍(?:上|是|为|在于)|代价(?:是|为)|成本(?:是|为)|"
    r"调用方(?:需|需要|必须|应)|维护一致性|保持一致|职责分离|互相独立)"
)


def summary_tradeoff_problems(text: str, allowed: str, citation_re: re.Pattern[str]) -> list[str]:
    """A summary trade-off claim needs its own source coordinate, not a general nod."""
    for sentence in re.split(r"[。！？；\n]+", text):
        sentence = sentence.strip()
        if not sentence:
            continue
        match = SUMMARY_TRADEOFF_RE.search(sentence)
        if not match:
            continue
        phrase = match.group(0)
        if phrase in allowed or citation_re.search(sentence):
            continue
        return [f"unverified summary trade-off claim without a coordinate: {phrase}"]
    return []


