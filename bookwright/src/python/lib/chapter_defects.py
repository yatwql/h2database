#!/usr/bin/env python3
"""Detectors for generated-chapter defect classes that shape gates cannot see.

Canonical home for the generated-chapter detector contract: the renderer calls
`validate_generated_chapter` before writing, and `audit/book_quality.py` reads the same
detectors through `audit/quality_defects.py`.

Five reader-visible failures are counted here so `audit/book_quality.py` can fail on
them: an architecture figure missing a dependency arrow when the outline records an
internal edge, a table intro whose quoted count disagrees with the rows beneath it, a
missing numbered subsection, and a glossary bullet that is only a pointer. Two classes
have a single owner elsewhere: empty-shell figures belong to `audit/placeholders.py`,
and repeated template clauses are read by `lib/book_claims.py`.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence

from lib import _config, _mdutil, _prose_rules
from lib.book_claims import cross_section_template_lines
from lib.content_defects import (  # noqa: F401 - re-exported for audit.quality_defects
    TABLE_SEP_RE,
    chapter_number,
    dangling_pointers,
    duplicate_diagrams,
    public_entry_coverage,
    repeated_fact_sentences,
    section_numbers,
    uncovered_public_entries,
)

DEFECT_KEYS = (
    "edgeless_architecture_figures",
    "table_count_mismatches",
    "missing_subsection_numbers",
    "placeholder_glossary_lines",
    "cross_section_template_lines",
    "internal_jargon_lines",
    "diagram_count_mismatches",
    "missing_tradeoff_narratives",
    "failure_entry_mismatches",
    "branch_count_mismatches",
    "mangled_condition_expressions",
    "empty_branch_call_sentences",
    "repeated_evidence_paths",
    "repeated_unit_summaries",
    "phase_flow_conflicts",
    "pointer_table_count_mismatches",
    "repeated_pointer_clauses",
    "repeated_comment_clauses",
    "fact_classification_errors",
    "truncated_facts_without_omission",
    "missing_glossary_references",
    "missing_index_references",
    "template_scope_conflicts",
    "field_count_mismatches",
    "unclosed_quote_lines",
    "repeated_fact_sentences",
    "uncovered_public_entries",
    "dangling_pointers",
    "duplicate_diagrams",
)
GATE_DEFECT_LABELS = (
    ("architecture_figure_edges", "edgeless_architecture_figures"),
    ("table_heading_count", "table_count_mismatches"),
    ("subsection_numbering", "missing_subsection_numbers"),
    ("placeholder_glossary_lines", "placeholder_glossary_lines"),
    ("cross_section_template_lines", "cross_section_template_lines"),
    ("internal_jargon", "internal_jargon_lines"),
    ("diagram_edge_count", "diagram_count_mismatches"),
    ("tradeoff_narrative", "missing_tradeoff_narratives"),
    ("failure_entry_claims", "failure_entry_mismatches"),
    ("branch_count_consistency", "branch_count_mismatches"),
    ("condition_expression_fidelity", "mangled_condition_expressions"),
    ("empty_branch_call_sentence", "empty_branch_call_sentences"),
    ("repeated_evidence_paths", "repeated_evidence_paths"),
    ("repeated_unit_summaries", "repeated_unit_summaries"),
    ("phase_flow_consistency", "phase_flow_conflicts"),
    ("path_pointer_table_count", "pointer_table_count_mismatches"),
    ("repeated_pointer_clauses", "repeated_pointer_clauses"),
    ("repeated_comment_clauses", "repeated_comment_clauses"),
    ("fact_classification", "fact_classification_errors"),
    ("truncated_fact_omission", "truncated_facts_without_omission"),
    ("glossary_references", "missing_glossary_references"),
    ("cross_index_references", "missing_index_references"),
    ("template_scope_consistency", "template_scope_conflicts"),
    ("field_count_consistency", "field_count_mismatches"),
    ("quotation_completeness", "unclosed_quote_lines"),
)
CONDITION_EXPR_RE = re.compile(r"条件 `([^`\n]*)`")
PATH_BULLET_RE = re.compile(r"^\s*[-*+]\s+.*→.*跳")

ARCH_BLOCK_RE = re.compile(
    r"<!--\s*generated:architecture-map\s*-->(.*?)<!--\s*/generated\s*-->", re.S
)
ARROW_TOKENS = ("▶", "→", "->")
COUNT_CLAIM_RE = re.compile(r"(?<!节选)(?<!只列)前\s*(\d+)\s*(?:个|项)")
CAP_CLAIM_RE = re.compile(r"每包|最多|上限")
FAILURE_CAP_RE = re.compile(r"最多列出\s*(\d+)\s*行")
FAILURE_OMITTED_RE = re.compile(r"其余\s*(\d+)\s*条不在表内")
H2_RE = re.compile(r"^##\s+(\d+)\.(\d+)\s")
H3_RE = re.compile(r"^###\s+(\d+)\.(\d+)\.(\d+)\s")
DATAMODEL_BLOCK_RE = re.compile(
    r"<!--\s*generated:data-model\s*-->(.*?)<!--\s*/generated\s*-->", re.S
)
DATAMODEL_EDGE_RE = re.compile(
    r"([A-Za-z_]\w*(?:[.@]\w+)*)\s*──(?!字段)[^▶\n]*──▶\s*([A-Za-z_]\w*(?:[.@]\w+)*)"
)
CALL_DEGREE_SINGLE_RE = re.compile(r"调用关联\s*(?:为|是|共|有|约)?\s*(\d+)\s*条")
CALL_DEGREE_PAIR_RE = re.compile(
    r"`([A-Za-z_]\w*)`[^。\n]{0,60}?与\s*`([A-Za-z_]\w*)`"
    r"[^。\n]{0,80}?调用关联分别为\s*(\d+)\s*与\s*(\d+)\s*条"
)
CALL_DEGREE_MAX_RE = re.compile(r"调用关联最多的是\s*`([A-Za-z_]\w*)`\s*[（(]?\s*(\d+)\s*条")
FAILURE_BLOCK_RE = re.compile(r"<!--\s*generated:failure\s*-->(.*?)<!--\s*/generated\s*-->", re.S)
FAILURE_SECTION_RE = re.compile(r"(?m)^###[^\n]*失败路径[^\n]*\n(.*?)(?=^###\s|\Z)", re.S)
COST_LINE_RE = re.compile(
    r"`([A-Za-z_][\w.]*)`\s*代价与边界：\s*主干\s*(\d+)\s*步\s*、\s*分支\s*(\d+)\s*个"
)
TRADEOFF_HEADING_RE = re.compile(r"(?m)^##\s+[^\n]*(?:经典设计与权衡|设计取舍)[^\n]*$")
MAIN_COUNT_RE = re.compile(r"可证主干共\s*(\d+)\s*步")
PHASE_COUNT_RE = re.compile(r"共\s*(\d+)\s*个阶段")
PHASE_SEQ_RE = re.compile(r"按源码顺序[^。\n]*?调用[：:]\s*([^。\n]+)。")
FACT_CALL_RE = re.compile(r"(?:调用|\[主干\]|条件分支直达)\s*`([A-Za-z_][\w.]*)`")
LOOP_HEADER_COND_RE = re.compile(r"条件\s*`(?:for|while)\b[^`]*`")
POINTER_RE = re.compile(r"(?:职责|注释|实现|明细|原文|摘要)见\s*§\d+(?:\.\d+)*")
POINTER_TABLE_RE = re.compile(r"其余\s*(\d+)\s*条(?:可解析)?(?:调用)?路径[^。\n]*?见\s*§([\d.]+)")
COST_FACT_RE = re.compile(
    r"`([A-Za-z_][\w.]*)`[^。\n]{0,20}?主干\s*(\d+)\s*步\s*、\s*分支\s*(\d+)\s*个\s*、\s*(\d+)\s*写入"
)
TERM_LINK_RE = re.compile(r"^\s*-\s+\*\*(?!误区\*\*)([^*]+)\*\*（第\d+章）：")
GLOSSARY_REF_RE = re.compile(r"`([A-Za-z_]\w*)`（第(\d+)章）")
READ_SCOPE_RE = re.compile(r"读第\d+章\s*`([^`]+)`\s*的\s*(\d+)\s*个生产文件")
LEAD_SCOPE_RE = re.compile(r"(?:覆盖|围绕)\s*\d+\s*个包中的\s*\d+\s*个核心单元（(\d+)\s*个文件")
HEADING_SECTION_RE = re.compile(r"^#{2,4}\s+")
QUOTED_COMMENT_RE = re.compile(r"源码注释(?:写明|称|写|为|是)?[:：]?「([^」]{12,})」")
FIELDS_CLAIM_RE = re.compile(r"读取字段\s+([^（。；\n]+?)（共\s*(\d+)\s*个([^）]*)）")
GRAPH_ARG_RE = re.compile(r"\[实参求值\]\s*`?([A-Za-z_][\w.]*)`?（([\w./-]+:\d+)）")
GRAPH_STEP_RE = re.compile(r"\[第\s*\d+\s*步\]\s*`?([A-Za-z_][\w.]*)`?（([\w./-]+:\d+)）")
FACT_LABEL_RE = re.compile(
    r"\[(主干|清理|持久化|校验|状态写入|实参求值)\]\s*`([A-Za-z_][\w.]*)`（([\w./-]+:\d+)）"
)
BRANCH_EXCERPT_RE = re.compile(r"节选\s*(\d+)\s*/\s*(\d+)\s*个分支条件")


def _lines_outside_fences(text: str) -> list[tuple[int, str]]:
    rows: list[tuple[int, str]] = []
    in_fence = False
    for index, raw in enumerate(text.splitlines()):
        stripped = raw.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            rows.append((index, raw))
    return rows


def _arch_blocks(text: str) -> list[str]:
    out: list[str] = []
    for match in ARCH_BLOCK_RE.finditer(text):
        body: list[str] = []
        in_fence = False
        saw_fence = False
        for line in match.group(1).splitlines():
            if line.strip().startswith("```"):
                in_fence = not in_fence
                saw_fence = True
                continue
            if in_fence:
                body.append(line)
        out.append("\n".join(body) if saw_fence else match.group(1))
    return out


def edgeless_architecture_figures(text: str, *, expected_edges: int = 0) -> int:
    """Count architecture figures missing an arrow when facts record internal edges.

    Empty single-card/shell figures are `audit/placeholders.py`'s class, so this test
    fires only when the outline says an edge exists that the figure failed to draw.
    """
    count = 0
    for body in _arch_blocks(text):
        has_arrow = any(token in body for token in ARROW_TOKENS)
        if not has_arrow and expected_edges > 0:
            count += 1
    return count


def _table_rows_after(lines: list[str], start: int) -> int | None:
    """Data rows of the first markdown table after `start` within the same H2."""
    for pos in range(start, min(len(lines), start + 80)):
        line = lines[pos]
        if line.startswith("## "):
            return None
        if not TABLE_SEP_RE.match(line.strip()):
            continue
        rows = 0
        for nxt in lines[pos + 1 : min(len(lines), pos + 200)]:
            stripped = nxt.strip()
            if not stripped.startswith("|"):
                break
            if TABLE_SEP_RE.match(stripped):
                continue
            rows += 1
        return rows
    return None


def table_count_mismatches(text: str) -> int:
    """Claim lines such as '前 N 个类型' whose following table row count disagrees."""
    rows = [(index, line) for index, line in _lines_outside_fences(text)]
    lines = [line for _index, line in rows]
    mismatch = 0
    for pos, (_index, line) in enumerate(rows):
        match = COUNT_CLAIM_RE.search(line)
        if not match:
            continue
        count = _table_rows_after(lines, pos + 1)
        if count is None:
            continue
        claimed = int(match.group(1))
        if CAP_CLAIM_RE.search(line):
            if count > claimed or count == 0:
                mismatch += 1
        elif count != claimed:
            mismatch += 1
    return mismatch


def _gaps(numbers: list[int]) -> int:
    if not numbers:
        return 0
    expected = set(range(1, max(numbers) + 1))
    return len(expected - set(numbers))


def missing_subsection_numbers(text: str) -> int:
    """Numbered H3 gaps inside each numbered H2 (e.g. 1, 2, 3, 5 misses 4)."""
    missing = 0
    section: tuple[str, str] | None = None
    seen: list[int] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            missing += _gaps(seen)
            match = H2_RE.match(stripped)
            section = (match.group(1), match.group(2)) if match else None
            seen = []
            continue
        if stripped.startswith("### "):
            match = H3_RE.match(stripped)
            if match and section and (match.group(1), match.group(2)) == section:
                seen.append(int(match.group(3)))
    missing += _gaps(seen)
    return missing


def placeholder_glossary_lines(text: str) -> int:
    """Term bullets whose only content is a pointer to the glossary."""
    count = 0
    for _index, line in _lines_outside_fences(text):
        if "术语表" not in line or "详见" not in line:
            continue
        cleaned = re.sub(r"\[[^\]]*\]\([^)]*\)", "", line)
        cleaned = re.sub(r"\*\*[^*]+\*\*", "", cleaned)
        cleaned = re.sub(r"（第\d+章）", "", cleaned)
        cleaned = re.sub(r"详见|对应条目|术语表|[-*+:#\s。；;，,、()（）]", "", cleaned)
        if len(cleaned) < 3:
            count += 1
    return count


def internal_jargon_lines(text: str) -> int:
    """Reader-facing lines carrying internal generator wording or template jargon."""
    return sum(
        1
        for _index, line in _lines_outside_fences(text)
        if _prose_rules.internal_jargon_fragments(line)
    )


def _diagram_neighbours(text: str) -> dict[str, set[str]]:
    neighbours: dict[str, set[str]] = {}
    for block in DATAMODEL_BLOCK_RE.findall(text):
        for source, target in DATAMODEL_EDGE_RE.findall(block):
            a, b = source.rsplit("@", 1)[-1], target.rsplit("@", 1)[-1]
            neighbours.setdefault(a, set()).add(b)
            neighbours.setdefault(b, set()).add(a)
    return neighbours


def diagram_count_mismatches(text: str) -> int:
    """Count claims (`调用关联 N 条`) contradicted by the data-model diagram's edges."""
    neighbours = _diagram_neighbours(text)
    if not neighbours:
        return 0

    def expected(name: str) -> int | None:
        return len(neighbours[name]) if name in neighbours else None

    mismatches = 0
    for _index, line in _lines_outside_fences(text):
        for match in CALL_DEGREE_PAIR_RE.finditer(line):
            pairs = ((match.group(1), int(match.group(3))), (match.group(2), int(match.group(4))))
            for name, claimed in pairs:
                actual = expected(name)
                if actual is not None and actual != claimed:
                    mismatches += 1
        for match in CALL_DEGREE_MAX_RE.finditer(line):
            actual = expected(match.group(1))
            if actual is not None and actual != int(match.group(2)):
                mismatches += 1
        for match in CALL_DEGREE_SINGLE_RE.finditer(line):
            prefix = line[: match.start()]
            names = [name for name in re.findall(r"`([A-Za-z_]\w*)`", prefix) if name in neighbours]
            if not names:
                continue
            actual = expected(names[-1])
            if actual is not None and actual != int(match.group(1)):
                mismatches += 1
    return mismatches


def missing_tradeoff_narratives(text: str) -> int:
    """Trade-off sections that only restate facts and carry no constraint/cost reasoning."""
    missing = 0
    for match in TRADEOFF_HEADING_RE.finditer(text):
        start = match.end()
        following = text.find("\n## ", start)
        section = text[start : following if following >= 0 else len(text)]
        body = re.sub(r"```.*?```", "", section, flags=re.S)
        if not _prose_rules.has_tradeoff_narrative(body):
            missing += 1
    return missing


def _failure_table_rows(block: str) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for raw in block.splitlines():
        line = raw.strip()
        if not line.startswith("|") or TABLE_SEP_RE.match(line):
            continue
        cells = _mdutil.table_cells(line)
        if len(cells) < 2 or cells[0].strip("` ") in ("类型", "---"):
            continue
        rows.append((cells[0].strip("` "), cells[1].strip("` ")))
    return rows


def failure_entry_mismatches(text: str, expected_failures: int = 0) -> int:
    """Failure-entry blocks whose `all listed`/count claim misses recorded failures."""
    blocks = [match.group(1) for match in FAILURE_BLOCK_RE.finditer(text)]
    if not blocks:
        blocks = [match.group(1) for match in FAILURE_SECTION_RE.finditer(text)]
    mismatches = 0
    for block in blocks:
        rows = _failure_table_rows(block)
        claimed = re.search(r"共\s*(\d+)\s*条失败入口", block)
        cap_match = FAILURE_CAP_RE.search(block)
        omitted_match = FAILURE_OMITTED_RE.search(block)
        capped = bool(cap_match or omitted_match)
        if claimed:
            total = int(claimed.group(1))
            if capped:
                cap = int(cap_match.group(1)) if cap_match else None
                omitted = int(omitted_match.group(1)) if omitted_match else None
                consistent = cap is None or len(rows) <= cap
                if omitted is not None:
                    consistent = consistent and len(rows) + omitted == total
                elif cap is not None:
                    consistent = consistent and len(rows) == min(total, cap)
                if not consistent:
                    mismatches += 1
            elif total != len(rows):
                mismatches += 1
        claims_all = "全部列出" in block and not capped
        if expected_failures and claims_all and len(rows) < expected_failures:
            mismatches += 1
            continue
        only_panic = bool(rows) and all(
            "panic" in mode.lower() or "panic" in kind.lower() for kind, mode in rows
        )
        expected_matches = bool(expected_failures) and len(rows) >= expected_failures
        if (
            only_panic
            and claims_all
            and not expected_matches
            and re.search(r"(?<![\w.])(?:_?assert\w*\s*\(|断言\s*`)", text)
        ):
            mismatches += 1
    return mismatches


def branch_count_mismatches(text: str) -> int:
    """`分支 N 个` claims, excerpt denominators and branch rows that disagree."""
    entries: dict[str, int] = {}
    occurrences: dict[str, int] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            continue
        cells = _mdutil.table_cells(line)
        if len(cells) < 3 or "条件分支" not in cells[2]:
            continue
        label = cells[0].strip("` ")
        if not label:
            continue
        detail = cells[2]
        count = len(re.findall(r"条件 `", detail)) + detail.count("分支调用")
        entries[label] = entries.get(label, 0) + count
        occurrences[label] = occurrences.get(label, 0) + 1
    mismatches = 0
    for match in COST_LINE_RE.finditer(text):
        label = match.group(1)
        actual = entries.get(label)
        if actual is None:
            short = label.rsplit(".", 1)[-1]
            candidates = [key for key in entries if key.rsplit(".", 1)[-1] == short]
            if len(candidates) == 1 and occurrences.get(candidates[0]) == 1:
                actual = entries[candidates[0]]
        claimed = int(match.group(3))
        if actual is not None and actual != claimed:
            mismatches += 1
        # The paragraph just before the cost line must quote the same branch total.
        prefix = text[: match.start()].rsplit("\n\n", 1)[-1]
        for excerpt in BRANCH_EXCERPT_RE.finditer(prefix):
            if int(excerpt.group(2)) != claimed:
                mismatches += 1
    return mismatches


def mangled_condition_expressions(text: str) -> int:
    """Condition expressions that lost source syntax (`||` turned into `//`) or ended clipped."""
    count = 0
    for _index, line in _lines_outside_fences(text):
        for match in CONDITION_EXPR_RE.finditer(line):
            expr = match.group(1)
            if "//" in expr or expr.rstrip().endswith(("…", "...")):
                count += 1
    return count


EMPTY_BRANCH_CALL_RE = re.compile(r"(?:该条件下|成立时|分支)调用\s*(?=[；。，、]|$)")


def empty_branch_call_sentences(text: str) -> int:
    """Branch sentences whose action clause lost its call target (empty slot)."""
    return sum(
        1
        for _index, line in _lines_outside_fences(text)
        for _match in EMPTY_BRANCH_CALL_RE.finditer(line)
    )


def repeated_evidence_paths(text: str) -> int:
    """Path bullets repeated across two sections of the same chapter."""
    seen: set[str] = set()
    excess = 0
    for _index, line in _lines_outside_fences(text):
        stripped = line.strip()
        if not PATH_BULLET_RE.match(stripped):
            continue
        key = re.sub(r"\s+", " ", stripped)
        if key in seen:
            excess += 1
        else:
            seen.add(key)
    return excess


def _summary_key(value: object) -> str:
    text = " ".join(str(value or "").split()).strip("。.;；，,")
    return text[:60].lower()


def repeated_unit_summaries(text: str, summaries: Sequence[str] | None = None) -> int:
    """Excess occurrences of the same type comment/summary inside one chapter.

    Each unit summary (from the outline's recorded source comments) should be quoted
    once; later prose and tables point back to that first occurrence. Code fences are
    excluded because they hold source excerpts, not narrative repetition.
    """
    keys = sorted(
        {_summary_key(item) for item in (summaries or []) if len(_summary_key(item)) >= 12}
    )
    if not keys:
        return 0
    body = " ".join(
        line.strip()
        for _index, line in _lines_outside_fences(text)
        if line.strip() and not line.lstrip().startswith("|")
    ).lower()
    excess = 0
    for key in keys:
        count = body.count(key)
        if count > 1:
            excess += count - 1
    return excess


def _table_data_rows(block: str) -> int:
    rows = 0
    in_table = False
    for raw in block.splitlines():
        stripped = raw.strip()
        if stripped.startswith("|"):
            if TABLE_SEP_RE.match(stripped):
                in_table = True
                continue
            if in_table:
                rows += 1
            continue
        if in_table and stripped:
            in_table = False
    return rows


def _section_body(text: str, number: str) -> str:
    lines = text.splitlines()
    start = None
    for index, line in enumerate(lines):
        if re.match(rf"^###\s+{re.escape(number)}\s", line.strip()):
            start = index + 1
            break
    if start is None:
        return ""
    end = len(lines)
    for index in range(start, len(lines)):
        if HEADING_SECTION_RE.match(lines[index].strip()):
            end = index
            break
    return "\n".join(lines[start:end])


def _fact_table_calls(text: str) -> tuple[dict[str, set[str]], set[str]]:
    """(conditional calls by mechanism label, main-path calls from source-order rows)."""
    conditional: dict[str, set[str]] = {}
    main_calls: set[str] = set()
    for raw in text.splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            continue
        cells = _mdutil.table_cells(line)
        if len(cells) < 3:
            continue
        label = cells[0].strip("` ")
        detail = cells[2]
        if "条件分支" in detail or "成立时调用" in detail:
            calls = conditional.setdefault(label, set())
            for match in re.finditer(r"(?:成立时调用|条件分支直达)\s*([^；|]+)", detail):
                calls.update(re.findall(r"`([^`]+)`", match.group(1)))
        for match in re.finditer(r"\[主干\]\s*`([^`]+)`", detail):
            main_calls.add(match.group(1))
    return conditional, main_calls


def _entry_counts(text: str, pattern: re.Pattern[str]) -> dict[str, set[int]]:
    found: dict[str, set[int]] = {}
    for match in pattern.finditer(text):
        prefix = text[max(0, match.start() - 260) : match.start()]
        entries = re.findall(r"机制 `([^`]+)`", prefix)
        key = entries[-1].split(".")[-1] if entries else ""
        if not key:
            continue
        found.setdefault(key, set()).add(int(match.group(1)))
    return found


def phase_flow_conflicts(text: str) -> int:
    """Main step counts disagreeing with phase counts, or conditional calls in a phase chain."""
    conflicts = 0
    mains = _entry_counts(text, MAIN_COUNT_RE)
    phases = _entry_counts(text, PHASE_COUNT_RE)
    for entry, values in mains.items():
        claimed = phases.get(entry)
        if claimed and values != claimed:
            conflicts += 1
    conditional_by_label, main_calls = _fact_table_calls(text)
    for match in PHASE_SEQ_RE.finditer(text):
        prefix = text[max(0, match.start() - 120) : match.start()]
        entry = re.findall(r"机制 `([^`]+)`", prefix)
        short = entry[-1].split(".")[-1] if entry else ""
        conditional: set[str] = set()
        for label, calls in conditional_by_label.items():
            if not short or label == entry[-1] or label.split(".")[-1] == short:
                conditional.update(calls)
        calls = re.findall(r"`([^`]+)`", match.group(1))
        if any(call in conditional and call not in main_calls for call in calls):
            conflicts += 1
    return conflicts


def pointer_table_count_mismatches(text: str) -> int:
    """A pointer claiming remaining rows the targeted capped table does not list."""
    mismatches = 0
    for match in POINTER_TABLE_RE.finditer(text):
        claimed = int(match.group(1))
        body = _section_body(text, match.group(2))
        if not body:
            mismatches += 1
            continue
        if _table_data_rows(body) < claimed:
            mismatches += 1
    return mismatches


def repeated_pointer_clauses(text: str) -> int:
    """Excess occurrences of the same section-pointer clause (`职责见 §3.1` ×17)."""
    counts: dict[str, int] = {}
    for _index, line in _lines_outside_fences(text):
        for match in POINTER_RE.finditer(line):
            key = re.sub(r"\s+", "", match.group(0))
            counts[key] = counts.get(key, 0) + 1
    return sum(count - 1 for count in counts.values() if count > 1)


def repeated_comment_clauses(text: str, summaries: Sequence[str] | None = None) -> int:
    """Excess repeated unit-summary or source-comment clauses in running prose."""
    lines = [
        line.strip()
        for _index, line in _lines_outside_fences(text)
        if line.strip() and not line.lstrip().startswith("|")
    ]
    body = " ".join(lines).lower()
    excess = 0
    keys = {_summary_key(item) for item in (summaries or []) if len(_summary_key(item)) >= 12}
    for key in keys:
        count = body.count(key)
        if count > 1:
            excess += count - 1
    quoted: dict[str, int] = {}
    for match in QUOTED_COMMENT_RE.finditer("\n".join(lines)):
        key = _summary_key(match.group(1))
        if len(key) >= 12:
            quoted[key] = quoted.get(key, 0) + 1
    excess += sum(count - 1 for count in quoted.values() if count > 1)
    return excess


def fact_classification_errors(text: str) -> int:
    """Misclassified calls/conditions: type conversions, loop headers and graph/table labels."""
    errors = 0
    for _index, line in _lines_outside_fences(text):
        for match in FACT_CALL_RE.finditer(line):
            if match.group(1) in _prose_rules.TYPE_CONVERSION_NAMES:
                errors += 1
        errors += len(LOOP_HEADER_COND_RE.findall(line))
    argument_calls = set(GRAPH_ARG_RE.findall(text))
    main_steps = set(GRAPH_STEP_RE.findall(text))
    for raw in text.splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            continue
        for label, call, anchor in FACT_LABEL_RE.findall(line):
            if (call, anchor) in argument_calls and label in ("主干", "清理", "持久化", "校验"):
                errors += 1
            elif (
                label == "清理"
                and (call, anchor) in main_steps
                and call.rsplit(".", 1)[-1] != "close"
            ):
                errors += 1
    return errors


def field_count_mismatches(text: str) -> int:
    """`读取字段 ...（共 N 个）` claims whose listed names count differs without a marker."""
    mismatches = 0
    for _index, line in _lines_outside_fences(text):
        for match in FIELDS_CLAIM_RE.finditer(line):
            segment = match.group(1)
            claimed = int(match.group(2))
            marker = match.group(3) or ""
            names = [item for item in re.split(r"[、,，]", segment) if item.strip()]
            if "节选" in marker or "只列" in marker:
                continue
            if len(names) != claimed:
                mismatches += 1
    return mismatches


def unclosed_quote_lines(text: str) -> int:
    """Reader-facing prose lines with an unclosed quotation mark (truncated quote)."""
    count = 0
    for _index, line in _lines_outside_fences(text):
        if _prose_rules.unclosed_quote(line):
            count += 1
    return count


def truncated_facts_without_omission(text: str) -> int:
    """Fact paragraphs whose shown steps/writes omit the cost-line total without a marker."""
    missing = 0
    previous = 0
    matches = list(COST_FACT_RE.finditer(text))
    for index, match in enumerate(matches):
        block = text[previous : match.start()]
        if index == 0:
            block = text[: match.start()]
        previous = match.end()
        steps_claimed = int(match.group(2))
        writes_claimed = int(match.group(4))
        steps_shown = len(set(re.findall(r"步骤\s*(\d+)\s*调用", block)))
        step_marker = re.search(r"节选\s*(\d+)\s*/\s*(\d+)\s*步", block)
        if steps_shown < steps_claimed and not (
            step_marker
            and int(step_marker.group(1)) == steps_shown
            and int(step_marker.group(2)) == steps_claimed
        ):
            missing += 1
        writes_shown = block.count("状态变化写入") + block.count("再写")
        write_marker = re.search(r"节选\s*(\d+)\s*/\s*(\d+)\s*项写入", block)
        if writes_shown < writes_claimed and not (
            write_marker
            and int(write_marker.group(1)) == writes_shown
            and int(write_marker.group(2)) == writes_claimed
        ):
            missing += 1
    return missing


def missing_glossary_references(text: str, glossary_terms: Sequence[str] | None = None) -> int:
    """Referenced terms absent from the glossary and term bullets missing their link."""
    missing = 0
    known = {str(term) for term in (glossary_terms or [])}
    if glossary_terms is not None:
        referenced = {
            match.group(1)
            for match in GLOSSARY_REF_RE.finditer(text)
            if match.group(1) not in known
        }
        missing += len(referenced)
    lines = [line for _index, line in _lines_outside_fences(text)]
    for index, line in enumerate(lines):
        if not TERM_LINK_RE.match(line):
            continue
        block = [line]
        for nxt in lines[index + 1 :]:
            if not nxt.strip() or TERM_LINK_RE.match(nxt):
                break
            block.append(nxt)
        joined = " ".join(block)
        if "术语表" not in joined or "back/glossary.md" not in joined:
            missing += 1
    return missing


def reference_packages(packages: object) -> list[str]:
    if not isinstance(packages, dict):
        return []
    names: list[str] = []
    for name, info in packages.items():
        if str(name) not in names:
            names.append(str(name))
        if not isinstance(info, dict):
            continue
        for dep in info.get("reverse_dependencies") or []:
            if str(dep) not in names:
                names.append(str(dep))
        for dep in info.get("internal_depends_on") or {}:
            if str(dep) not in names:
                names.append(str(dep))
    return names


def missing_index_references(
    text: str,
    packages: object = None,
    expected_packages: Sequence[str] | None = None,
) -> int:
    """Cross-chapter index table omitting a referenced package (inbound included)."""
    expected = (
        list(expected_packages) if expected_packages is not None else reference_packages(packages)
    )
    if not expected:
        return 0
    try:
        mapping = _config.chapter_packages() or {}
        owned = {str(item).split("@", 1)[0] for rows in mapping.values() for item in rows}
        if owned:
            filtered = [name for name in expected if name in owned]
            if filtered:
                expected = filtered
    except Exception:
        pass
    if not expected:
        return 0
    start = None
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if "跨章索引" in line and line.lstrip().startswith("#"):
            start = index + 1
            break
    if start is None:
        return len(expected)
    end = len(lines)
    for index in range(start, len(lines)):
        if HEADING_SECTION_RE.match(lines[index].strip()):
            end = index
            break
    block = "\n".join(lines[start:end])
    return sum(1 for name in expected if f"`{name}`" not in block and name not in block)


def template_scope_conflicts(text: str) -> int:
    """Reading-path template naming the package file count instead of the chapter slice."""
    lead = LEAD_SCOPE_RE.search(text)
    if not lead:
        return 0
    chapter_files = int(lead.group(1))
    return sum(1 for match in READ_SCOPE_RE.finditer(text) if int(match.group(2)) != chapter_files)


def chapter_defects(
    text: str,
    *,
    expected_edges: int = 0,
    expected_failures: int = 0,
    unit_summaries: Sequence[str] | None = None,
    packages: object = None,
    glossary_terms: Sequence[str] | None = None,
    expected_packages: Sequence[str] | None = None,
    fact_min_chars: int = 12,
    chapter_numbers: Collection[int] | None = None,
    known_sections: Collection[str] | None = None,
) -> dict[str, int]:
    """All generated-chapter defect counts for one chapter file."""
    return {
        "edgeless_architecture_figures": edgeless_architecture_figures(
            text, expected_edges=expected_edges
        ),
        "table_count_mismatches": table_count_mismatches(text),
        "missing_subsection_numbers": missing_subsection_numbers(text),
        "placeholder_glossary_lines": placeholder_glossary_lines(text),
        "cross_section_template_lines": cross_section_template_lines(text),
        "internal_jargon_lines": internal_jargon_lines(text),
        "diagram_count_mismatches": diagram_count_mismatches(text),
        "missing_tradeoff_narratives": missing_tradeoff_narratives(text),
        "failure_entry_mismatches": failure_entry_mismatches(text, expected_failures),
        "branch_count_mismatches": branch_count_mismatches(text),
        "mangled_condition_expressions": mangled_condition_expressions(text),
        "empty_branch_call_sentences": empty_branch_call_sentences(text),
        "repeated_evidence_paths": repeated_evidence_paths(text),
        "repeated_unit_summaries": repeated_unit_summaries(text, unit_summaries),
        "phase_flow_conflicts": phase_flow_conflicts(text),
        "pointer_table_count_mismatches": pointer_table_count_mismatches(text),
        "repeated_pointer_clauses": repeated_pointer_clauses(text),
        "repeated_comment_clauses": repeated_comment_clauses(text, unit_summaries),
        "fact_classification_errors": fact_classification_errors(text),
        "truncated_facts_without_omission": truncated_facts_without_omission(text),
        "missing_glossary_references": missing_glossary_references(text, glossary_terms),
        "missing_index_references": missing_index_references(text, packages, expected_packages),
        "template_scope_conflicts": template_scope_conflicts(text),
        "field_count_mismatches": field_count_mismatches(text),
        "unclosed_quote_lines": unclosed_quote_lines(text),
        "repeated_fact_sentences": repeated_fact_sentences(text, min_chars=fact_min_chars),
        "uncovered_public_entries": uncovered_public_entries(text),
        "dangling_pointers": dangling_pointers(
            text, chapter_numbers=chapter_numbers, known_sections=known_sections
        ),
        "duplicate_diagrams": duplicate_diagrams(text),
    }


def chapter_expectations(packages: object) -> tuple[int, int]:
    """(internal_edges, failure_count) the chapter's packages record for defect checks."""
    if not isinstance(packages, dict):
        return 0, 0
    edges: set[tuple[str, str]] = set()
    failures = 0
    for name, info in packages.items():
        if not isinstance(info, dict):
            continue
        pkg = str(name)
        for target in info.get("internal_depends_on") or {}:
            edges.add((min(pkg, str(target)), max(pkg, str(target))))
        for caller in info.get("reverse_dependencies") or []:
            edges.add((min(str(caller), pkg), max(str(caller), pkg)))
        rows = info.get("failures")
        if isinstance(rows, list):
            failures += len(rows)
    return len(edges), failures


def _package_summaries(packages: object) -> list[str]:
    if not isinstance(packages, dict):
        return []
    rows: list[str] = []
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        for cls in info.get("key_classes") or []:
            if isinstance(cls, dict) and str(cls.get("summary") or "").strip():
                rows.append(str(cls["summary"]))
    return rows


def validate_generated_chapter(
    text: str,
    packages: object = None,
    *,
    expected_edges: int | None = None,
    expected_failures: int | None = None,
    unit_summaries: Sequence[str] | None = None,
    glossary_terms: Sequence[str] | None = None,
) -> dict[str, int]:
    """Non-zero generated-chapter defects for one chapter about to be written.

    The write path and the book-quality gate share these detectors and expectation
    counting, so a chapter the renderer validates is judged by the same contract.
    """
    if packages is not None:
        edges, failures = chapter_expectations(packages)
        if expected_edges is None:
            expected_edges = edges
        if expected_failures is None:
            expected_failures = failures
    if unit_summaries is None:
        unit_summaries = _package_summaries(packages)
    counts = chapter_defects(
        text,
        expected_edges=int(expected_edges or 0),
        expected_failures=int(expected_failures or 0),
        unit_summaries=unit_summaries,
        packages=packages,
        glossary_terms=glossary_terms,
    )
    return {key: value for key, value in counts.items() if value}


def totals(per_file: dict[str, dict]) -> dict[str, int]:
    return {key: sum(int(row.get(key) or 0) for row in per_file.values()) for key in DEFECT_KEYS}
