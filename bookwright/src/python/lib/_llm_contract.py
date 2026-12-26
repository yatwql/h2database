"""The contract a drafted paragraph must satisfy, and the ledger that makes runs auditable.

A model may draft prose for chapter leads and section recaps; it may not add facts. Three
mechanisms keep that honest:

    contract   `book.toml [llm_tasks]` declares, per task, the length window and whether
               digits from outside the supplied facts are allowed. A draft that breaks the
               contract is rejected, and the deterministic text stands in for it.
    facts      a draft has to carry one reference back from the facts it was given — a
               symbol or a `file:line` — because a paragraph that cannot be checked
               against anything is a description, not a finding.
    ledger     every attempt — accepted or rejected — appends one line to
               `state/llm-ledger.jsonl` in the book's state with the prompt digest, the
               response digest,
               the model and a fingerprint of the resolved configuration. Same inputs give
               the same digests, so a run can be reproduced or explained later.

Both are configuration-driven: a book with no `[llm_tasks]` table gets the defaults below,
which are the toolchain's idea of a safe draft, not any particular book's style.

A review is the other half of the same contract: its findings are kept or dropped by where
`verify_quotes` finds their quote, never by how convincing their reason reads.
"""

import hashlib
import json
import os
import re
import sys

from lib import _mdutil, _prose_dedupe, _prose_format, _prose_rules, _runscope
from lib._lazy import config as _config

DEFAULT_TASK = {
    "min_chars": 20,
    "max_chars": 220,
    "allow_unknown_digits": False,
    "single_paragraph": True,
}
# A task may ask for a list instead of a paragraph: a chapter summary written as items is a
# shape the editorial profile counts (`key_points`), and flattening it into one paragraph
# destroys exactly what the profile asks for. `single_paragraph = false` is how a book says
# so; the guard against headings, fences and tables stays either way.
ITEM_MARK = "- "

DIGITS_RE = _mdutil.DIGITS_RE
LEDGER_NAME = "llm-ledger.jsonl"
# The facts that name something a draft can be checked against. A task whose facts carry
# neither (a count, a title) has nothing to anchor to, and the clause stays out of its way:
# the numbers rule is the whole contract it can have.
ANCHOR_KEYS = ("symbols", "anchors")
# What a review finding must carry to be usable: the section it names, the quoted sentence
# that proves it, and the two free-text fields a reader reads.
REVIEW_FIELDS = ("section", "quote", "reason", "evidence")


def task_table() -> dict:
    """The `[llm_tasks]` table of this book; empty when the book declares none."""
    return _config.current().book_section("llm_tasks")


def ledger_path() -> str:
    """The append-only call ledger, resolved when it is used (state, not source)."""
    return os.path.join(_config.state_dir(), LEDGER_NAME)


def contract(task: str) -> dict:
    """The rule set in force for one drafting task."""
    rules = dict(DEFAULT_TASK)
    data = task_table()
    defaults = data.get("default") or {}
    rules.update({key: defaults[key] for key in DEFAULT_TASK if key in defaults})
    if task == "section":
        rules.update({"min_chars": 60, "max_chars": 1200})
    elif task == "architecture":
        rules.update({"min_chars": 120, "max_chars": 4000})
    elif task in ("flows", "tradeoffs", "mechanism"):
        rules.update({"min_chars": 400, "max_chars": 4000})
    overrides = (data.get("tasks") or {}).get(task) or {}
    rules.update({key: overrides[key] for key in DEFAULT_TASK if key in overrides})
    return rules


def fact_references(facts: dict) -> list[str]:
    """The references the facts offer a draft to carry back: their symbols and coordinates.

    `symbols` are `Class.member` names a chapter's code actually shows, `anchors` are
    `file:line` spans it cites; both are what the drafting prompt tells the model to quote.
    Prompt facts may carry the list already joined for display (`、`-separated); each
    reference is checked on its own, not as one impossible mega-string.
    """
    out: list[str] = []
    for key in ANCHOR_KEYS:
        value = facts.get(key) or ()
        if isinstance(value, str):
            value = re.split(r"[、,;\n]+", value)
        out.extend(str(item).strip() for item in value if str(item).strip())
    return out


SENTENCE_ENDS = "。！？.!?…"
OPEN_TO_CLOSE = {"(": ")", "[": "]", "{": "}", "（": "）", "【": "】", "「": "」", "《": "》"}
# Sentences that carry no fact from the evidence: they are template filler a reader
# cannot check against the source. Rejected so the deterministic evidential fallback wins.
BOILERPLATE_PATTERNS = (
    r"共同构成.{0,12}(?:职责边界|整体结构|协作关系)",
    r"职责摘要与接口是理解",
    r"这条链把.{0,16}串成",
    r"设计取舍与风险集中在",
    r"流程约束与失败点落在",
    r"权衡集中在约束与失败处理",
    r"调用方沿这些入口进入",
    r"子系统协作围绕",
    r"为理解.{0,16}(?:奠定|提供).{0,8}基础",
    r"整体(?:设计|架构).{0,10}(?:清晰|合理|值得学习)",
    r"这类约束把实现自由度换成",
)
# Absolute/ranking claims the evidence never states: the blind review caught invented
# claims such as an "only public entry" or "largest component" that the facts contradict.
ABSOLUTE_CLAIM_RE = re.compile(
    r"(?:唯一(?:的)?(?:公开入口|入口|主入口|类型|方法|路径|实现|单元|组件)|"
    r"(?:仅|只)有(?:这|一|一个|该|此)?(?:个)?(?:公开)?(?:入口|类型|方法|路径|实现|功能|角色)|"
    r"仅为(?:这|该|此)?(?:一|二|三|四|五|六|两|几)?(?:个)?(?:导出)?(?:字段|入口|方法|类型|路径)|"
    r"最大(?:的)?(?:公开)?(?:类型|文件|包|组件|单元|入口)|最多(?:的)?(?:公开)?(?:入口|类型|方法)|"
    r"最小(?:的)?(?:类型|文件|包|单元)|最少(?:的)?(?:入口|类型|方法)|"
    r"排名第[一1]|之首|居首|首位|最高|最低)"
)
# A universal cleanup claim (`every failure branch closes`, `任一环节失败都关闭`) is
# only true when the source shows every branch doing it; a single close call on one path
# does not prove the others, so the claim is rejected unless the facts state it verbatim.
UNIVERSAL_CLEANUP_RE = re.compile(
    r"(?:(?:所有|全部|每一|每个|各个?|任一|任一步|无论哪一).{0,14}(?:失败|出错|分支|路径)"
    r".{0,18}(?:close|cleanup|close\(|关闭|清理|释放|回滚)|"
    r"(?:各步|每一步|全部)(?:失败|出错).{0,18}(?:close|关闭|清理|释放)|"
    r"all\s+(?:failure\s+)?(?:branches?|paths?)\s+.{0,12}(?:close|cleanup))",
    re.IGNORECASE,
)
# A mechanism claim that asserts a design guarantee (`这保证了…`, `因此一定…`) the
# source never states: it reads as proof of behaviour the excerpt does not show.
UNPROVEN_GUARANTEE_RE = re.compile(
    r"(?:这一?[^。]{0,6}顺序|这一?[^。]{0,6}设计|这一?[^。]{0,6}结构|这样)[^。]{0,6}(?:保证了|确保了|避免了|杜绝了)"
)
UNSUPPORTED_CONCEPT_RE = re.compile(r"事务日志|WAL|页面引用计数|引用计数|页面级锁|MVCC|快照隔离")
KNOWN_TYPE_RE = re.compile(
    r"\b(?:type|class|struct|interface|trait|enum|record|object|union)\s+([A-Za-z_]\w*)"
)
FRAGMENT_MARKERS = ("为什么：", "为什么:", "原因：", "原因:", "依据：", "依据:")


def balanced_text(text: str) -> bool:
    """Whether brackets and inline-code backticks close inside the text.

    A model reply cut mid-expression leaves an unclosed bracket or backtick; that is a
    truncated fragment, not a paragraph.
    """
    stack: list[str] = []
    in_code = False
    index = 0
    while index < len(text):
        char = text[index]
        if char == "`":
            in_code = not in_code
            index += 1
            continue
        if in_code:
            index += 1
            continue
        if char in OPEN_TO_CLOSE:
            stack.append(OPEN_TO_CLOSE[char])
        elif char in OPEN_TO_CLOSE.values():
            if not stack or stack.pop() != char:
                return False
        index += 1
    return not stack and not in_code


def _complete_prefix(text: str, limit: int, *, single_paragraph: bool) -> str:
    """Longest prefix <= ``limit`` that ends at a sentence/item boundary.

    An empty string means no complete unit fits the budget; the caller then falls back
    to deterministic text rather than publishing a mid-sentence fragment.
    """
    if len(text) <= limit:
        return text
    if not single_paragraph:
        items = text.splitlines()
        kept: list[str] = []
        used = 0
        for item in items:
            addition = len(item) + (1 if kept else 0)
            if used + addition > limit:
                break
            kept.append(item)
            used += addition
        return "\n".join(kept)
    window = text[:limit]
    boundaries: list[int] = []
    for index, char in enumerate(window):
        if char in "。！？…":
            boundaries.append(index + 1)
        elif char in "!?":
            after = index + 1
            # `!` in `!= 0` is an operator, not a sentence end: only whitespace/end closes.
            if after >= len(text) or text[after].isspace():
                boundaries.append(after)
        elif char == ".":
            after = index + 1
            before_ok = index > 0 and not window[index - 1].isspace()
            follow_ok = after >= len(window) or window[after].isspace()
            # A dot inside a dotted identifier (`Engine.Start`, `v1.2`) is not a stop.
            if before_ok and follow_ok:
                boundaries.append(after)
    for boundary in reversed(boundaries):
        prefix = window[:boundary].rstrip()
        if prefix and balanced_text(prefix):
            return prefix
    return ""


def _truncate_with_reference(
    text: str, limit: int, references: list[str], *, single_paragraph: bool
) -> str:
    """Cut a draft to its budget at a complete boundary while keeping a fact reference."""
    if len(text) <= limit:
        return text
    complete = _complete_prefix(text, limit, single_paragraph=single_paragraph)
    if not complete:
        return ""
    if not single_paragraph:
        if not references or any(reference in complete for reference in references):
            return complete
        present = next((reference for reference in references if reference in text), "")
        if not present:
            return complete
        lines = complete.splitlines() if complete else []
        marker = f"- {present}"
        while lines:
            trial = "\n".join([*lines, marker])
            if len(trial) <= limit:
                return trial
            lines.pop()
        return ""
    if not references or any(reference in complete for reference in references):
        return complete
    present = next((reference for reference in references if reference in text), "")
    if not present:
        return complete
    suffix = f"依据 {present}。"
    if len(complete) + len(suffix) <= limit:
        return complete + suffix
    # Trim the complete prefix sentence by sentence to make room for the citation.
    for index in range(len(complete) - 1, -1, -1):
        if complete[index] in SENTENCE_ENDS:
            prefix = complete[: index + 1]
            if len(prefix) + len(suffix) <= limit:
                return prefix + suffix
    return ""


CITATION_SPAN_RE = re.compile(r"`?[A-Za-z_][\w./-]*\.[A-Za-z0-9_]+:\d+(?:[-–—]\d+)?`?")
CITATION_GROUP_RE = re.compile(r"[（(]([^（）()]{1,120})[）)]")


def _citation_only_group(inner: str) -> bool:
    """Whether a parenthetical holds nothing but source coordinates and separators."""
    stripped = CITATION_SPAN_RE.sub("", inner)
    return not stripped.strip(" \t、，,；;见")


def trim_citation_wall(text: str, limit: int | None = None) -> str:
    """Keep a prose paragraph from becoming a wall of source coordinates.

    Only parenthetical groups that hold nothing but coordinates are dropped, and only
    once the paragraph carries more than `limit` citations; a coordinate that is part of
    a sentence (`tx.go:37 说明…`) or a range using an en dash is never cut by hand —
    cutting there leaves fragments like `（–290）` or missing subjects.
    """
    if limit is None:
        limit = max(6, len(text) // 120)
    groups = [
        match
        for match in CITATION_GROUP_RE.finditer(text)
        if _citation_only_group(match.group(1))
        and len(CITATION_SPAN_RE.findall(match.group(1))) > 0
    ]
    total = len(CITATION_SPAN_RE.findall(text))
    if total <= limit or not groups:
        return text
    out: list[str] = []
    cursor = 0
    remaining = limit
    budget_used = 0
    for match in groups:
        count = len(CITATION_SPAN_RE.findall(match.group(1)))
        if budget_used + count > remaining:
            out.append(text[cursor : match.start()])
            cursor = match.end()
            continue
        budget_used += count
    out.append(text[cursor:])
    cleaned = "".join(out)
    cleaned = re.sub(r"([、，,；;])\s*(?=[。！？!?])", "", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned


EXCERPT_META_RE = re.compile(
    r"(?:[^。]*?(?:节选|摘录|快照)[^。]{0,12}(?:未展示|仅给出|只展示|只给出)[^。]*。|"
    r"[^。]*?(?:无法从|不能从)[^。]{0,12}(?:摘录|节选|快照)[^。]*。)"
)


def strip_excerpt_meta(text: str) -> str:
    """Drop a sentence that only talks about what the excerpt does not show.

    The reader wants the chapter to speak, not meta-commentary about the snapshot;
    the surrounding draft is otherwise sound, so the sentence goes instead of the draft.
    """
    return EXCERPT_META_RE.sub("", text)


CALL_DOT_GAP_RE = re.compile(r"(\([A-Za-z_][\w.]*|,)\.[ \t]+(?=[A-Za-z_])")


def repair_call_arguments(text: str) -> str:
    """Put back the comma a model lost inside a call argument list.

    A reply that writes `free(tx.meta.txid. tx.db.page(x))` has turned the argument
    separator into a full stop; the call it describes is the source's own, and the
    coordinate in it still holds, so the separator is restored before the contract
    checks the sentence. Only a dot right after `(` or `,` — followed by a name — is
    touched, so an ordinary sentence stop (`... ). Then`) is left alone.
    """
    text = CALL_DOT_GAP_RE.sub(lambda m: f"{m.group(1)}, ", text)
    # Go's two-value return is written `nil, err`; the model writes `nil. err`, which has
    # no call-argument context, so that shape is restored separately.
    return re.sub(r"(?<![A-Za-z0-9_])(nil|true|false)\.[ \t]+(err|nil)\b", r"\1, \2", text)


def repair_call_brackets(text: str) -> str:
    """Close a sentence whose call lost its final `)` (one bracket only; else the gate)."""
    out: list[str] = []
    for sentence in re.split(r"(?<=[。！？])", text):
        if sentence.count("(") - sentence.count(")") == 1 and "(" in sentence:
            stripped = sentence.rstrip()
            sentence = stripped[:-1] + ")。" if stripped.endswith("。") else sentence + ")"
        out.append(sentence)
    return "".join(out)


def clean_reply(raw: str, kind: str, facts: dict | None = None) -> str:
    """Reduce a model reply to one paragraph/list under the task budget.

    Truncation keeps a fact reference when the full reply carried one: the contract
    rejects drafts that cite nothing, so cutting the tail must not silently strip the
    only citation the model wrote.
    """
    rules = contract(kind)
    body: list[str] = []
    in_fence = False
    for line in (raw or "").splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        stripped = line.strip(" #>*\t")
        if stripped:
            body.append(stripped)
    limit = int(rules.get("max_chars") or 220)
    single = bool(rules.get("single_paragraph", True))
    if single:
        cleaned = " ".join(item.lstrip("- ").strip() for item in body)
        cleaned = repair_call_arguments(cleaned)
        cleaned = repair_call_brackets(cleaned)
        cleaned = strip_excerpt_meta(cleaned)
        cleaned = cleaned.replace("交易", "事务")
        cleaned = _prose_dedupe.dedupe_sentences(cleaned).replace("`", "")
        cleaned = _prose_format.normalize_text(cleaned)
    else:
        items = []
        for item in body:
            text_item = item.lstrip("- ").strip()
            if not text_item:
                continue
            text_item = repair_call_arguments(text_item).replace("交易", "事务")
            cleaned_item = _prose_dedupe.dedupe_sentences(text_item)
            items.append(f"- {_prose_format.normalize_text(cleaned_item)}")
        cleaned = "\n".join(items)
    if single:
        cleaned = trim_citation_wall(cleaned)
    return _truncate_with_reference(
        cleaned, limit, fact_references(facts or {}), single_paragraph=single
    )


def _fragment_problems(text: str) -> list[str]:
    """Mid-sentence truncation, empty items and half-written explanations."""
    problems: list[str] = []
    if "…" in text:
        problems.append("contains truncation ellipsis")
    if re.search(r"(?m)^\s*(?:[-*]|\d+\.)\s*$", text):
        problems.append("contains an empty checklist item")
    for marker in FRAGMENT_MARKERS:
        for line in text.splitlines():
            if marker in line:
                tail = line.split(marker, 1)[1].strip()
                if not tail or tail in "。；;，,":
                    problems.append("contains a half-written explanation")
                    break
    if re.search(
        r"(?<![A-Za-z0-9_])(?:nil|err|tx\.[A-Za-z_][A-Za-z0-9_]*)[ \t]*\.[ \t]+[A-Za-z_][A-Za-z0-9_]*\b"
        r"|(?<![A-Za-z0-9_])(?:nil|err)[ \t]+\.[ \t]+[A-Za-z_][A-Za-z0-9_]*\b",
        text,
    ):
        problems.append("contains a broken token/space boundary")
    if re.search(r"[，,、；;]\s*$", text.rstrip()):
        problems.append("ends on a dangling clause")
    tail = text.rstrip()
    if re.search(r"[&|=+<>]$", tail) or re.search(r"(?<![A-Za-z0-9*])\s*!$", tail):
        problems.append("ends on a dangling operator")
    # `).` followed by an English word is ordinary sentence punctuation
    # (`... (see above). then`), not a token torn in half: only a code-like left side
    # with a space inside a dotted member is a broken boundary.
    if _prose_rules.BROKEN_TOKEN_SPACE_RE.search(text) and re.search(
        r"[A-Za-z_][A-Za-z0-9_]*\.[ \t]+[a-z_]", text
    ):
        problems.append("contains a broken token/space boundary")
    # 交易 is a wrong synonym for 事务 in this book's language; new drafts are corrected
    # in clean_reply, while a draft that still carries it is reported here.
    if re.search(
        r"(?:无法从|不能从)[^。]{0,12}(?:摘录|节选|快照)|未展示[^。]{0,8}(?:的)?(?:赋值|调用|路径)|节选未展示",
        text,
    ):
        problems.append("meta discourse about the excerpt in reader prose")
    if re.search(r"交易", text):
        problems.append("uses 交易 for a transaction; this book writes 事务")
    if re.search(r"\([A-Za-z_][\w.]*\.[ \t]+[A-Za-z_]", text):
        problems.append("contains a broken token/space boundary")
    for phrase in _prose_rules.internal_jargon_fragments(text):
        problems.append(f"leaks internal generator jargon: {phrase}")
        break
    for code, _piece in _prose_rules.sentence_fragments(text):
        label = (
            "subjectless sentence fragment"
            if code == "subjectless"
            else "truncated action fragment"
        )
        problems.append(f"contains a {label}")
        break
    return problems


def _boilerplate_problems(text: str) -> list[str]:
    found: list[str] = []
    for pattern in BOILERPLATE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            found.append(f"boilerplate sentence: {match.group(0)}")
    return found


def _claim_problems(text: str, facts: dict) -> list[str]:
    allowed = _allowed_text(facts)
    problems: list[str] = []
    for match in ABSOLUTE_CLAIM_RE.finditer(text):
        phrase = match.group(0)
        if phrase and phrase not in allowed:
            problems.append(f"unverified absolute/ranking claim: {phrase}")
            break
    negations = (
        "不构成",
        "不是",
        "并非",
        "不等于",
        "不声称",
        "不保证",
        "不覆盖",
        "without",
        "not ",
    )
    for match in UNIVERSAL_CLEANUP_RE.finditer(text):
        phrase = match.group(0)
        window = text[max(0, match.start() - 14) : match.start()] + phrase[:24]
        if phrase and phrase not in allowed:
            if any(word in window for word in negations):
                continue
            problems.append(f"unproven failure-branch cleanup claim: {phrase}")
            break
    for match in UNPROVEN_GUARANTEE_RE.finditer(text):
        phrase = match.group(0)
        if phrase and phrase not in allowed:
            problems.append(f"unproven design guarantee: {phrase}")
            break
    for match in UNSUPPORTED_CONCEPT_RE.finditer(text):
        phrase = match.group(0)
        if phrase and phrase not in allowed:
            problems.append(f"unverified architectural concept: {phrase}")
            break
    return problems


def check(task: str, text: str, facts: dict) -> list[str]:
    """Contract violations in a drafted paragraph; empty means the draft may be used.

    A number that is not in the supplied facts is the dangerous case: it reads like
    evidence and is not one, so it is rejected unless the task explicitly allows it. A
    paragraph carrying none of the facts' own symbols or coordinates is the other case —
    it described the code instead of pointing at it, which no reader and no gate can
    check — so it is rejected too.
    """
    rules = contract(task)
    problems: list[str] = []
    body = text.strip()
    if len(body) < int(rules["min_chars"]):
        problems.append(f"shorter than {rules['min_chars']} characters")
    if len(body) > int(rules["max_chars"]):
        problems.append(f"longer than {rules['max_chars']} characters")
    if rules["single_paragraph"] and "\n\n" in body:
        problems.append("more than one paragraph")
    if not rules["single_paragraph"]:
        if any(
            line.lstrip().startswith("#") or line.lstrip().startswith("```")
            for line in body.splitlines()
        ):
            problems.append("a drafted list may not carry headings or fences")
        if not any(line.startswith(ITEM_MARK) for line in body.splitlines()):
            problems.append(f"a list draft must start its lines with {ITEM_MARK!r}")
    if not rules["allow_unknown_digits"]:
        known = set()
        for value in facts.values():
            known.update(DIGITS_RE.findall(str(value)))
        # A digit inside a source coordinate is the anchor, not a claim: `Page:382`
        # carries 382 the facts never listed, and the manuscript is the reader's pointer to
        # the code. The anchor is checked where it belongs (the proposal valve).
        try:
            suffixes = tuple(_config.source_suffixes())
        except Exception:  # a book without [sources] has no coordinates to strip
            suffixes = ()
        scanned = _mdutil.source_ref_re(suffixes).sub("", body) if suffixes else body
        invented = sorted(set(DIGITS_RE.findall(scanned)) - known)
        if invented:
            problems.append("numbers absent from the facts: " + ", ".join(invented))
    references = fact_references(facts)
    if references and not _cites_any(body, facts):
        problems.append(
            "carries none of the facts' symbols or source coordinates: " + ", ".join(references[:3])
        )
    if not balanced_text(body) or any(
        not balanced_text(sentence)
        for sentence in re.split(r"[。！？；]", body)
        if sentence.strip()
    ):
        problems.append("unbalanced brackets or code spans (truncated fragment)")
    problems.extend(_boilerplate_problems(body))
    problems.extend(_fragment_problems(body))
    problems.extend(_claim_problems(body, facts))
    if task == "summary":
        problems.extend(_prose_rules.summary_tradeoff_problems(body, _allowed_text(facts), CITATION_SPAN_RE))
    if _prose_rules.unclosed_quote(body):
        problems.append("unbalanced quotation marks (truncated quote)")
    for placeholder in _prose_rules.placeholder_fragments(body):
        problems.append(f"contains cross-chapter/glossary placeholder: {placeholder}")
    problems.extend(_prose_rules.count_conflicts(body, facts.get("counts")))
    problems.extend(_foreign_symbol_problems(body, facts))
    problems.extend(_required_fact_problems(body, facts))
    if task == "tradeoffs" and not _prose_rules.has_tradeoff_narrative(body):
        problems.append("missing design-tradeoff narrative (constraint/choice/cost)")
    if rules.get("single_paragraph", True):
        stripped_end = body.rstrip("`\"'）)】」』》 ")
        if stripped_end and stripped_end[-1] not in SENTENCE_ENDS:
            problems.append("does not end at a sentence boundary")
    unknown = _unknown_identifiers(body, facts)
    if unknown:
        problems.append("identifiers absent from facts/excerpts: " + ", ".join(unknown[:5]))
    return problems


IDENTIFIER_RE = re.compile(r"`([^`]+)`|\b([A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*)\b")
CAMEL_RE = re.compile(r"\b([A-Z][A-Za-z0-9]*[A-Z][A-Za-z0-9]*)\b")
STOP_IDENTIFIERS = frozenset(
    {
        "API",
        "CLI",
        "LLM",
        "JSON",
        "HTML",
        "PDF",
        "EPUB",
        "SQL",
        "HTTP",
        "URL",
        "ID",
        "Interface",
        "MVCC",
        "Go",
        "Java",
        "Python",
        "Rust",
        "Kotlin",
        "C",
    }
)
DOTTED_PREFIX_RE = re.compile(r"(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]*)\.(?=[A-Za-z_])")


ALLOWED_SKIP_KEYS = frozenset({"foreign_symbols", "required_facts"})


def _allowed_text(facts: dict) -> str:
    return "\n".join(
        str(value)
        for key, value in facts.items()
        if value is not None and key not in ALLOWED_SKIP_KEYS
    )


def _known_owners(facts: dict) -> set[str]:
    """Type/unit namespaces the facts establish, for qualified-member checks."""
    owners: set[str] = set()
    for reference in fact_references(facts):
        if "." in reference:
            owners.add(reference.split(".", 1)[0])
        elif re.fullmatch(r"[A-Za-z_]\w*", reference):
            owners.add(reference)
    for key, value in facts.items():
        if value is None or key in ALLOWED_SKIP_KEYS:
            continue
        text = str(value)
        for found in re.finditer(r"@([A-Za-z_]\w*)", text):
            owners.add(found.group(1))
        for found in KNOWN_TYPE_RE.finditer(text):
            owners.add(found.group(1))
        # Every `owner.member` token in the facts/excerpts (for example `tx.meta.write`
        # or `sort.Sort`) establishes `owner` as a namespace the draft may qualify.
        for found in DOTTED_PREFIX_RE.finditer(text):
            owners.add(found.group(1))
    return owners


def _known_qualified(token: str, allowed: str, owners: set[str]) -> bool:
    """Whether `Owner.member` is grounded by a known owner and a fact member."""
    if token in allowed:
        return True
    owner, _, member = token.partition(".")
    if not owner or not member or owner not in owners:
        return False
    return bool(re.search(rf"(?<![A-Za-z0-9_]){re.escape(member)}(?![A-Za-z0-9_])", allowed))


def _cites_any(text: str, facts: dict) -> bool:
    """A draft cites a supplied reference, a fact coordinate or a grounded symbol."""
    references = fact_references(facts)
    if any(reference in text for reference in references):
        return True
    allowed = _allowed_text(facts)
    suffixes: tuple[str, ...] = ()
    try:
        suffixes = tuple(_config.source_suffixes())
    except Exception:
        suffixes = ()
    if suffixes:
        for found in _mdutil.source_ref_re(suffixes).finditer(allowed):
            if found.group(0) in text:
                return True
    owners = _known_owners(facts)
    for found in IDENTIFIER_RE.finditer(text):
        token = (found.group(1) or found.group(2) or "").strip()
        if token and ("." not in token and token in allowed):
            return True
        if "." in token and _known_qualified(token, allowed, owners):
            return True
    return False


def _fact_tokens(facts: dict, key: str) -> list[str]:
    value = facts.get(key)
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        rows = [str(item) for item in value]
    else:
        rows = re.split(r"[、；;,\n]+", str(value))
    return [item.strip() for item in rows if item.strip()]


def _foreign_symbol_problems(text: str, facts: dict) -> list[str]:
    foreign = _fact_tokens(facts, "foreign_symbols")
    if not foreign:
        return []
    allowed = re.sub(r"[A-Za-z0-9_./-]+:\d+", "", _allowed_text(facts))
    references = set(fact_references(facts))
    tokens: set[str] = set()
    for match in IDENTIFIER_RE.finditer(text):
        token = (match.group(1) or match.group(2) or "").strip()
        if not token:
            continue
        tokens.add(token)
        tokens.add(token.split(".")[0])
        tokens.update(part for part in re.split(r"[^A-Za-z0-9_]+", token) if part)
    for match in CAMEL_RE.finditer(text):
        tokens.add(match.group(1))
    found: list[str] = []
    for name in foreign:
        if name in references:
            continue
        if re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", allowed):
            continue
        if name not in tokens and not re.search(
            rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", text
        ):
            continue
        if name not in found:
            found.append(name)
    return ["references symbols from another chapter: " + ", ".join(found[:5])] if found else []


def _required_fact_problems(text: str, facts: dict) -> list[str]:
    required = _fact_tokens(facts, "required_facts")
    lowered = text.lower()
    missing: list[str] = []
    for item in required:
        if re.fullmatch(r"[A-Za-z0-9_.$]+", item):
            matched = bool(
                re.search(rf"(?<![A-Za-z0-9_]){re.escape(item)}(?![A-Za-z0-9_])", text, re.I)
            )
        else:
            matched = item.lower() in lowered
        if not matched:
            missing.append(item)
    if not missing:
        return []
    return ["missing required mechanism facts: " + ", ".join(missing[:5])]


def _unknown_identifiers(text: str, facts: dict) -> list[str]:
    """Code-like identifiers in a draft that do not occur in its supplied facts/excerpts.

    Only identifier-shaped tokens are checked: backticked tokens, dotted members and
    CamelCase names. Plain prose words and digits are left to the other checks.
    """
    has_excerpt = any(
        str(facts.get(key) or "").strip() not in ("", "无", "（无源码节选）")
        for key in ("excerpt", "excerpts")
    )
    if not fact_references(facts) and not has_excerpt:
        return []
    allowed = _allowed_text(facts)
    found: list[str] = []
    for match in IDENTIFIER_RE.finditer(text):
        token = (match.group(1) or match.group(2) or "").strip()
        if not token:
            continue
        # A dotted member (`Type.method`) is grounded when the exact pair is in the
        # facts/excerpts, or when its owner is a facts namespace and the member occurs in
        # the facts/excerpts (`DB.Begin`, `freelist.pending`). An unrelated dotted pair
        # (`Stats.Sub` against an Engine fixture) is still rejected.
        if "." in token:
            member = token.partition(".")[2]
            if member not in STOP_IDENTIFIERS and not _known_qualified(
                token, allowed, _known_owners(facts)
            ):
                if token not in found:
                    found.append(token)
            continue
        pieces = [token]
        pieces.extend(part for part in re.split(r"[^A-Za-z0-9_]+", token) if part)
        for piece in pieces:
            if len(piece) < 2 or piece in STOP_IDENTIFIERS:
                continue
            if not re.search(r"[A-Za-z]", piece):
                continue
            if piece not in allowed and not any(
                piece in str(source) for source in facts.values() if source is not None
            ):
                if piece not in found:
                    found.append(piece)
    for match in CAMEL_RE.finditer(text):
        token = match.group(1)
        if len(token) < 3 or token in STOP_IDENTIFIERS:
            continue
        if token not in allowed and token not in found:
            found.append(token)
    return found


def enforce(task: str, prompt: str, cleaned: str, facts: dict, *, repair_of: str = "") -> str:
    """Record the attempt and return the text to keep, or '' when it must be dropped.

    The ledger records both outcomes, so a rejected draft stays explainable: the digest
    of what the model actually wrote survives even though the prose does not. A draft too
    short to be a paragraph, one that breaks the contract, and one that carries no fact
    reference all take this same path — dropped, and recorded as dropped. A repaired
    attempt carries the digest of the prompt it repairs, so accounting can match it to
    the rejection that asked for it.
    """
    if len(cleaned) < int(contract(task)["min_chars"]):
        record(task, prompt, cleaned, "provider", ["too short to use"], repair_of=repair_of)
        return ""
    problems = check(task, cleaned, facts)
    record(task, prompt, cleaned, "provider", problems, repair_of=repair_of)
    if problems:
        print(
            f"  [warn] drafted {task} violates its contract ({'; '.join(problems)}); "
            "using deterministic text",
            file=sys.stderr,
        )
        return ""
    return cleaned


REPAIRABLE_PROBLEMS = (
    "missing required mechanism facts",
    "numbers absent from the facts",
    "does not end at a sentence boundary",
    "contains a broken token/space boundary",
    "ends on a dangling clause",
    "ends on a dangling operator",
    "citations absent from the evidence",
    "identifiers absent from facts/excerpts",
    "boilerplate sentence",
    "unverified absolute/ranking claim",
    "unproven failure-branch cleanup claim",
    "unverified architectural concept",
    "unproven design guarantee",
    "count conflict",
    "placeholder",
    "unbalanced quotation marks",
    "unbalanced brackets",
    "contains truncation ellipsis",
    "leaks internal generator jargon",
    "missing design-tradeoff narrative",
)


def repair_needed(problems: list[str]) -> bool:
    """Whether a bounded contract repair may fix this rejection."""
    return any(
        str(problem).startswith(prefix) for problem in problems for prefix in REPAIRABLE_PROBLEMS
    )


def repair_draft(complete, task: str, prompt: str, cleaned: str, facts: dict) -> str:
    """One bounded repair call for a fixable contract rejection; '' when not repaired."""
    if not cleaned:
        return ""
    try:
        problems = check(task, cleaned, facts)
    except (KeyError, TypeError):
        return ""
    if not repair_needed(problems):
        return ""
    repair = repair_prompt(prompt, cleaned, problems, facts)
    reply = complete(repair)
    repaired = clean_reply(reply or "", task, facts)
    return enforce(task, repair, repaired, facts, repair_of=digest(prompt))


def repair_prompt(base_prompt: str, draft: str, problems: list[str], facts: dict) -> str:
    """A bounded repair prompt: keep the evidence rules, fix the listed violations."""
    required = str(facts.get("required_facts") or "").strip()
    lines = [
        base_prompt,
        "",
        "上一版草稿未通过契约检查，请只重写这一段并修复以下问题：",
        *[f"- {problem}" for problem in problems[:6]],
        "",
        "上一版草稿：",
        "<<<",
        draft,
        ">>>",
    ]
    if required:
        lines.append(f"重写时必须逐字包含全部必含事实：{required}")
    guidance: list[str] = []
    joined = " ".join(problems)
    if "numbers absent from the facts" in joined:
        guidance.append("只使用给定事实中已经出现的数字，不写任何未经提供的新数字")
    if "unbalanced brackets" in joined:
        guidance.append("补齐或删除多余的括号/反引号，确保每一句内的括号与代码标记成对")
    if "ends on a dangling operator" in joined:
        guidance.append("删掉被截断的末尾运算符片段，把该句补成完整陈述")
    if "missing required mechanism facts" in joined:
        guidance.append("逐字补齐必含事实中的符号与坐标")
    if "citations absent from the evidence" in joined:
        guidance.append("只引用事实清单中出现的源码坐标")
    if "identifiers absent from facts/excerpts" in joined:
        guidance.append("只使用给定事实和源码节选中出现的标识符")
    if any(
        key in joined
        for key in (
            "boilerplate sentence",
            "unverified absolute/ranking claim",
            "unverified architectural concept",
        )
    ):
        guidance.append("删除无依据的套话、绝对排名与未证明的判断")
    if "unproven design guarantee" in joined:
        guidance.append("把「这保证了/这避免了」改成源码实际做的事与坐标，不写未证明的设计保证")
    if "unproven failure-branch cleanup claim" in joined:
        guidance.append(
            "把「所有/任一…失败…清理、关闭或回滚」的全称句改写为证据里具体的一步："
            "写明哪个调用点失败时返回什么、或调用哪个清理函数，不写覆盖所有分支的判断"
        )
    if "count conflict" in joined:
        guidance.append("计数必须与给定 counts 完全一致")
    if "placeholder" in joined:
        guidance.append("不得使用详见第X章/详见术语表等占位指向")
    if "missing design-tradeoff narrative" in joined:
        guidance.append("写清约束、取舍与代价")
    if guidance:
        lines.append("修复要求：" + "；".join(guidance) + "。")
    lines.append("只输出重写后的正文，不要标题、列表、代码块或解释。")
    return "\n".join(lines)


def digest(value: str) -> str:
    """Stable short digest, used for both sides of a call."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def verify_quotes(findings: list[dict], text: str) -> tuple[list[dict], int]:
    """Keep the findings whose quote is in `text` verbatim, and count the rest.

    This is the whole of the review's contract, and the only hard rule in it: a finding
    about a sentence nobody wrote cannot be checked, so a quote that does not appear is
    dropped rather than reported. Whitespace is ignored on both sides so a re-wrapped
    quote still matches; a paraphrase does not, because that is a claim about different
    words. The returned count is what the caller reports as dropped.
    """
    body = _mdutil.flat_quote(text)
    kept: list[dict] = []
    dropped = 0
    for item in findings:
        quote = _mdutil.flat_quote(item.get("quote") or "")
        if not quote or quote not in body:
            dropped += 1
            continue
        kept.append({key: str(item.get(key) or "") for key in REVIEW_FIELDS})
    return kept, dropped


def record(
    task: str,
    prompt: str,
    response: str,
    model: str,
    problems: list[str],
    *,
    repair_of: str = "",
) -> None:
    """Append one attempt to the ledger; a ledger failure never breaks the ingest."""
    response_digest = digest(response)
    prompt_digest = digest(prompt)
    entry = {
        "task": task,
        "prompt": prompt_digest,
        "response": response_digest,
        "model": model,
        "accepted": not problems,
        "problems": problems,
        "config": _config.fingerprint(),
    }
    if repair_of:
        entry["repair_of"] = repair_of
    run_row = {
        "at": _runscope.utcnow(),
        "kind": "review" if task.startswith("review") else "draft",
        "task": task,
        "prompt": prompt_digest,
        "accepted": entry["accepted"],
        "problems": problems,
        "chapter": _runscope.current_chapter() or _runscope.scope_chapter(),
        "scope": "chapter" if _runscope.scope_chapter() else "book",
    }
    if repair_of:
        run_row["repair_of"] = repair_of
    _runscope.append_row(run_row)
    path = ledger_path()
    response_dir = os.path.join(
        os.path.dirname(path), "llm-rejected" if problems else "llm-responses"
    )
    response_path = os.path.join(response_dir, f"{response_digest}.txt")
    try:
        os.makedirs(response_dir, exist_ok=True)
        with open(response_path, "w", encoding="utf-8") as fh:
            fh.write(response)
        entry["response_path"] = os.path.join(
            "llm-rejected" if problems else "llm-responses", f"{response_digest}.txt"
        )
    except OSError as exc:
        print(f"  [warn] cannot write LLM response ({exc})")
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError as exc:
        print(f"  [warn] cannot write the LLM ledger ({exc})")
