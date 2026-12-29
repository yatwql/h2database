#!/usr/bin/env python3
"""Cross-section fact claims: one count, one owner, one readable surface.

The consistency gate already reads package totals, unit tables and diagram structure.
This module holds the claim checks that compare prose and tables against the derived
facts instead of against each other:

  counts       mechanism path claims and call-path total claims agree with each other
               and with the outline's recorded paths;
  public API   a private type with exported methods (for example a container type) has
               those methods counted, and prose counts must match the inventory;
  ownership    a `Name（第N章）` claim names a chapter that owns the package or unit;
  hygiene      self-referential definitions, spaces inside a dotted token, unbalanced
               delimiters and questions asking for examples of zero-count items;
  coordinates  a diagram step's symbol appears at the cited source coordinate and an
               explicitly type-qualified `Type.member` cites that type's source file.

Nothing here invents an expected number: path totals come from the outline, public
entry counts from the inventory, and ownership from the chapter mapping plus outline.
"""

from __future__ import annotations

import os
import re
from collections import Counter

from lib import _config, _fsutil, _prose_dedupe, _prose_format, _prose_rules, figurequality
from lib._llm_contract import BOILERPLATE_PATTERNS

READER_MARKER_RE = re.compile(r"<!--\s*generated:|<!--\s*/generated|<!--\s*围栏|<!--\s*/?longform:")
TEMPLATE_LINE_MIN_CHARS = 16
AGGREGATE_PUBLIC_RE = re.compile(r"(?:本章|全章|全书|清单|合计|总计|共)")

MECHANISM_PATH_RE = re.compile(
    r"(?:机制\s*)?`?([A-Za-z_][\w.]*)`?"
    r"(?:"
    r"\s*（`?([\w./\\-]+\.[A-Za-z0-9_]+):(\d+)`?）"
    r"[^。\n；]{0,45}?"
    r"(?:记录|覆盖|聚合|共|有|含)?\s*(\d+)\s*条"
    r"(?:可解析|代表性|生产)*\s*(?:调用)?路径"
    r"|"
    r"[^。\n；]{0,45}?"
    r"(?:记录|覆盖|聚合|共|有|含)\s*(\d+)\s*条可解析(?:调用)?路径"
    r")"
)
TOTAL_PATH_RE = re.compile(r"(?:清单共记录|共记录|清单记录)\s*(\d+)\s*条(?:可解析)?(?:调用)?路径")
PUBLIC_COUNT_RE = re.compile(
    r"(?:公开入口|公开方法)(?:数)?(?:为|有|是|计|共)?\s*(\d+)\s*个|(\d+)\s*个公开(?:入口|方法)"
)
TABLE_OWNER_RE = re.compile(
    r"^\|\s*`?([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)`?\s*\|\s*([^|]*第\s*\d+\s*章[^|]*)\|"
)
OWNERSHIP_RE = re.compile(r"`?([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)`?\s*[（(]\s*第\s*(\d+)\s*章")
SELF_REF_RE = re.compile(
    r"(?<![A-Za-z0-9_.])`?([A-Za-z_]\w*)`?\s*(?:是|即|表示|指)\s*`?\1`?\s*(?:的|公开入口|方法|类型)"
)
DOTTED_SPACE_RE = _prose_rules.BROKEN_TOKEN_SPACE_RE
IMPOSSIBLE_RE = re.compile(r"0\s*(?:个|条|处)[^。\n]*?(?:各举一例|各举例|举例说明)")
ANCHOR_RE = figurequality.DIAGRAM_ANCHOR_RE
INVARIANT_TABLE_RE = re.compile(
    r"^\|\s*(?:`?注释`?)\s*\|\s*`[^`]+`\s*\|\s*`([^`\s]+):(\d+)`\s*\|\s*$"
)
CONDITION_COORD_RE = re.compile(r"条件\s*`([^`]+)`\s*[（(](?:见\s*)?`?([^`\s）)]+):(\d+)`?[）)]")
IDENT_RE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
FENCE_RE = re.compile(r"^```.*?^```", re.M | re.S)
EDGE_MARKERS = ("▶", "▼", "├─", "→", "──")


def _file_extensions() -> set[str]:
    """Source suffixes for token/extension checks, from the book's declared sources."""
    try:
        return {
            str(suffix).lstrip(".").lower()
            for suffix in _config.current().source_suffixes()
            if str(suffix).strip()
        }
    except Exception:
        return set()


def reader_view_markers() -> dict | None:
    """Internal refresh markers found in the reader-facing merged document.

    The manuscript source legitimately carries `generated:` refresh markers; the
    reader view (the merged document the blind packet and delivery share) must not.
    """
    path = _config.merged_md()
    if not os.path.isfile(path):
        return None
    text = _fsutil.read_text(path)
    generated = len(re.findall(r"<!--\s*generated:", text))
    fences = len(re.findall(r"<!--\s*围栏", text))
    return {
        "name": os.path.basename(path),
        "generated": generated,
        "fence": fences,
        "count": len(READER_MARKER_RE.findall(text)),
    }


def template_line_reading(texts: dict[str, str]) -> dict:
    """Share of running-prose lines that are cross-chapter repeats or boilerplate."""
    rows: list[tuple[str, str]] = []
    owners: dict[str, set[str]] = {}
    for name, text in texts.items():
        body = re.sub(r"^```.*?^```[ \t]*$", "", text, flags=re.M | re.S)
        for line in body.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith(("#", "|", "<!--")):
                continue
            # A line whose evidence is its source coordinates is a citation, not a
            # reusable template: the same path can legitimately appear in two chapters.
            if _prose_dedupe._is_protected(stripped):
                continue
            rows.append((name, stripped))
            if len(stripped) >= TEMPLATE_LINE_MIN_CHARS:
                owners.setdefault(stripped, set()).add(name)
    repeated = {line for line, chapters in owners.items() if len(chapters) > 1}
    boiler = {
        index
        for index, (_name, line) in enumerate(rows)
        if any(re.search(pattern, line) for pattern in BOILERPLATE_PATTERNS)
    }
    template_lines = sum(
        1 for index, (_name, line) in enumerate(rows) if index in boiler or line in repeated
    )
    return {
        "lines": len(rows),
        "template_lines": template_lines,
        "template_line_ratio": round(100 * template_lines / max(1, len(rows)), 1),
        "cross_chapter_template_lines": len(repeated),
        "cross_section_template_lines": sum(
            cross_section_template_lines(text) for text in texts.values()
        ),
    }


def _normalise_clause(clause: str) -> str:
    return _prose_dedupe.clause_key(clause)


def _is_quoted_evidence(clause: str) -> bool:
    """A clause that quotes source text is evidence, not a reusable template."""
    return _prose_dedupe.is_quoted_evidence(clause)


def cross_section_template_lines(text: str) -> int:
    """Excess occurrences of a clause repeated under two or more subsections."""
    owners: dict[str, set[str]] = {}
    counts: Counter[str] = Counter()
    section = ""
    in_fence = False
    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not stripped or stripped.startswith(("#", "|", "<!--", ">")):
            if stripped.startswith("#"):
                section = stripped
            continue
        for clause in _prose_dedupe._split_clauses_outside_spans(stripped):
            if _prose_dedupe._is_protected(clause) or _is_quoted_evidence(clause):
                continue
            key = _normalise_clause(clause)
            if len(key) < TEMPLATE_LINE_MIN_CHARS:
                continue
            owners.setdefault(key, set()).add(section)
            counts[key] += 1
    repeated = sum(counts[key] - 1 for key, sections in owners.items() if len(sections) > 1)
    return max(0, repeated)


def _exported_name(name: str) -> bool:
    return bool(name) and name[:1].isupper()


def public_api_count(unit: dict) -> int:
    """Public entries of one unit; exported members of a private type still count.

    A container type may itself be unexported while its methods are exported (the
    target language's naming convention decides this). The inventory lists those
    methods in `api`; counting the type as zero made `pgids` prose and tables disagree.
    """
    raw_names = unit.get("api")
    names = (
        {str(name) for name in raw_names if str(name)}
        if isinstance(raw_names, (list, tuple, set))
        else set()
    )
    raw_lines = unit.get("api_lines")
    if isinstance(raw_lines, dict):
        names.update(str(name) for name in raw_lines if str(name))
    raw_methods = unit.get("public_methods")
    methods = int(raw_methods) if isinstance(raw_methods, (int, float, str)) else 0
    if unit.get("public") is False:
        return len({name for name in names if _exported_name(name)})
    return max(len(names), methods)


def unit_index(inventory: dict) -> dict[str, list[dict]]:
    packages = inventory.get("packages") if isinstance(inventory, dict) else {}
    index: dict[str, list[dict]] = {}
    if not isinstance(packages, dict):
        return index
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        for row in info.get("classes") or info.get("key_classes") or []:
            if isinstance(row, dict) and row.get("name"):
                index.setdefault(str(row["name"]), []).append(row)
    return index


def _prose_lines(text: str) -> list[str]:
    text = FENCE_RE.sub("", text)
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith(("|", "<!--"))
    ]


def _prose_paragraphs(text: str) -> list[str]:
    """Join wrapped prose lines so a sentence split across lines keeps its unit name.

    A list item starts a new paragraph: two adjacent bullets describe two different
    units, and joining them would attribute one bullet's aggregate count to the
    previous bullet's unit.
    """
    text = FENCE_RE.sub("", text)
    paragraphs: list[str] = []
    current: list[str] = []

    def flush() -> None:
        if current:
            paragraphs.append(" ".join(current))
            current.clear()

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            flush()
        elif line.startswith(("|", "<!--", "#")):
            flush()
        elif _prose_format.LIST_MARK_RE.match(raw):
            flush()
            current.append(line)
        else:
            current.append(line)
    flush()
    return paragraphs


def _chapter_path_counts(
    rows: list[tuple[str, int, str]],
) -> dict[str, list[tuple[str, str, int, str]]]:
    """chapter file -> [(claim key, mechanism name, count, snippet)] for path claims."""
    claims: dict[str, list[tuple[str, str, int, str]]] = {}
    for chapter, _number, text in rows:
        for line in _prose_lines(text):
            for match in MECHANISM_PATH_RE.finditer(line):
                name = match.group(1)
                rel = match.group(2) or ""
                literal_line = match.group(3) or ""
                count = int(match.group(4) or match.group(5))
                key = f"{name}@{rel}:{literal_line}" if rel else name
                claims.setdefault(chapter, []).append((key, name, count, line[:120]))
    return claims


def _path_claims_by_chapter(
    by_chapter: dict[str, list[tuple[str, str, int, str]]],
) -> dict[str, dict[str, set[int]]]:
    by_key: dict[str, dict[str, set[int]]] = {}
    for chapter, rows_ in by_chapter.items():
        for key, _name, count, _snippet in rows_:
            by_key.setdefault(key, {}).setdefault(chapter, set()).add(count)
    return by_key


def _flag_path_conflicts(
    by_key: dict[str, dict[str, set[int]]],
    violations: list[dict],
) -> None:
    for key, per_chapter in sorted(by_key.items()):
        counts = {count for values in per_chapter.values() for count in values}
        if len(counts) <= 1:
            continue
        detail = ", ".join(
            f"{chapter}:{sorted(values)}" for chapter, values in sorted(per_chapter.items())
        )
        violations.append(
            {
                "code": "path-count-conflict",
                "file": "state/outline.json",
                "message": f"机制路径数 {key} 前后矛盾（{detail}）",
            }
        )


def _check_outline_path_totals(
    rows: list[tuple[str, int, str]], outline: object, violations: list[dict]
) -> None:
    expected = _outline_chapter_path_counts(outline)
    if not expected:
        return
    for chapter, _number, text in rows:
        totals = [
            int(match.group(1))
            for line in _prose_lines(text)
            for match in TOTAL_PATH_RE.finditer(line)
        ]
        if not totals:
            continue
        want = expected.get(chapter)
        if len(set(totals)) > 1:
            violations.append(
                {
                    "code": "path-count-conflict",
                    "file": chapter,
                    "message": f"清单路径总数前后不一致：{sorted(set(totals))}",
                }
            )
        if want is not None and any(value != want for value in totals):
            violations.append(
                {
                    "code": "path-count-mismatch",
                    "file": chapter,
                    "message": f"清单路径总数 {sorted(set(totals))} != outline {want}",
                }
            )


def _check_path_counts(
    rows: list[tuple[str, int, str]], outline: object, violations: list[dict]
) -> None:
    by_chapter = _chapter_path_counts(rows)
    by_key = _path_claims_by_chapter(by_chapter)
    _flag_path_conflicts(by_key, violations)
    _check_outline_path_totals(rows, outline, violations)


def _outline_chapter_path_counts(outline: object) -> dict[str, int]:
    if not isinstance(outline, dict):
        return {}
    out: dict[str, int] = {}
    for entry in outline.get("chapters") or []:
        if not isinstance(entry, dict):
            continue
        chapter = os.path.basename(str(entry.get("file") or ""))
        if not chapter:
            continue
        total = 0
        packages = entry.get("packages")
        if isinstance(packages, dict):
            for info in packages.values():
                if not isinstance(info, dict):
                    continue
                selected = info.get("selected_files")
                files = (
                    {str(name) for name in selected}
                    | {os.path.basename(str(name)) for name in selected}
                    if isinstance(selected, list)
                    else None
                )
                for row in info.get("paths") or []:
                    if not isinstance(row, dict) or str(row.get("broken_at") or "").strip():
                        continue
                    if files is not None:
                        entry_rel = str(row.get("entry_rel") or "")
                        if entry_rel not in files and os.path.basename(entry_rel) not in files:
                            continue
                    total += 1
        out[chapter] = total
    return out


def _check_public_prose(
    rows: list[tuple[str, int, str]], inventory: dict, violations: list[dict]
) -> None:
    units = unit_index(inventory)
    if not units:
        return
    names = sorted(units, key=len, reverse=True)
    patterns = {
        name: re.compile(rf"(?<![A-Za-z0-9_.@/\\]){re.escape(name)}(?![A-Za-z0-9_.@/\\])")
        for name in names
    }

    def mentions(text: str) -> list[tuple[int, int, str]]:
        hits = [
            (match.start(), match.end(), name)
            for name, pattern in patterns.items()
            for match in pattern.finditer(text)
        ]
        return sorted(hits)

    for chapter, _number, text in rows:
        for paragraph in _prose_paragraphs(text):
            if "公开入口" not in paragraph and "公开方法" not in paragraph:
                continue
            recent_unit = ""
            for sentence in _prose_dedupe.split_clauses(paragraph):
                sentence = sentence.strip()
                if not sentence:
                    continue
                hits = mentions(sentence)
                distinct = list(dict.fromkeys(name for _start, _end, name in hits))
                matches = list(PUBLIC_COUNT_RE.finditer(sentence))
                for match in matches:
                    count = int(match.group(1) or match.group(2))
                    before = [name for start, end, name in hits if end <= match.start()]
                    if before:
                        unit_name = before[-1]
                    elif AGGREGATE_PUBLIC_RE.search(sentence[: match.start()]):
                        # "清单列出 11 个公开单元、58 个公开入口" is a chapter total,
                        # not a claim about whichever unit was named earlier.
                        continue
                    elif recent_unit:
                        unit_name = recent_unit
                    elif len(distinct) == 1:
                        unit_name = distinct[0]
                    else:
                        continue
                    expected = {public_api_count(unit) for unit in units[unit_name]}
                    if expected and count not in expected:
                        violations.append(
                            {
                                "code": "unit-public-count",
                                "file": chapter,
                                "message": f"{unit_name}: prose public entries {count} != inventory {sorted(expected)}",
                            }
                        )
                if len(distinct) == 1:
                    recent_unit = distinct[0]
                elif len(distinct) > 1:
                    recent_unit = ""


def _package_owners() -> dict[str, set[int]]:
    mapping = _config.chapter_packages()
    numbering = _config.chapter_numbering()
    owners: dict[str, set[int]] = {}
    for file_name, selectors in mapping.items():
        numbers = numbering.get(file_name) or [0]
        try:
            number = int(numbers[0])
        except (TypeError, ValueError, IndexError):
            number = 0
        for selector in selectors:
            base = str(selector).split("@", 1)[0]
            owners.setdefault(base, set()).add(number)
    return owners


def _unit_owners(outline: object) -> dict[str, set[int]]:
    numbering = _config.chapter_numbering()
    owners: dict[str, set[int]] = {}
    if not isinstance(outline, dict):
        return owners
    for entry in outline.get("chapters") or []:
        if not isinstance(entry, dict):
            continue
        chapter = os.path.basename(str(entry.get("file") or ""))
        numbers = numbering.get(chapter) or [0]
        try:
            number = int(numbers[0])
        except (TypeError, ValueError, IndexError):
            number = 0
        packages = entry.get("packages")
        if not isinstance(packages, dict):
            continue
        for info in packages.values():
            if not isinstance(info, dict):
                continue
            for key in ("key_classes", "unit_surface"):
                for row in info.get(key) or []:
                    if isinstance(row, dict) and row.get("name"):
                        owners.setdefault(str(row["name"]), set()).add(number)
            for row in info.get("api_surface") or []:
                if isinstance(row, dict) and row.get("unit"):
                    owners.setdefault(str(row["unit"]), set()).add(number)
    return owners


def _check_ownership(
    rows: list[tuple[str, int, str]], outline: object, violations: list[dict]
) -> None:
    packages = _package_owners()
    units = _unit_owners(outline)
    if not packages and not units:
        return
    for chapter, _number, text in rows:
        body = FENCE_RE.sub("", text)
        for line in body.splitlines():
            for match in OWNERSHIP_RE.finditer(line):
                name, claimed = match.group(1), int(match.group(2))
                root = name.split(".", 1)[0]
                allowed = packages.get(name) or units.get(root)
                if allowed and claimed not in allowed:
                    violations.append(
                        {
                            "code": "ownership-mismatch",
                            "file": chapter,
                            "message": f"{name} 标注为第{claimed}章，归属章节为 {sorted(allowed)}",
                        }
                    )
            row = TABLE_OWNER_RE.match(line.strip())
            if not row:
                continue
            name = row.group(1)
            root = name.split(".", 1)[0]
            allowed = packages.get(name) or units.get(root)
            if not allowed:
                continue
            claimed = {int(token) for token in re.findall(r"第\s*(\d+)\s*章", row.group(2))}
            extra = sorted(claimed - allowed)
            if extra:
                violations.append(
                    {
                        "code": "ownership-mismatch",
                        "file": chapter,
                        "message": f"{name} 标注章节 {extra} 不在归属 {sorted(allowed)}",
                    }
                )


def _check_unbalanced_delimiters(body: str, chapter: str, violations: list[dict]) -> None:
    prose = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    prose = re.sub(r"`[^`\n]*`", "", prose)
    for paragraph in re.split(r"\n\s*\n", prose):
        lines = [
            line.strip()
            for line in paragraph.splitlines()
            if line.strip()
            and not line.strip().startswith(("#", "<!--"))
            and not (line.strip().startswith("|") and line.strip().endswith("|"))
        ]
        if not lines:
            continue
        joined = "".join(lines)
        tail = joined.rstrip()
        op_end = re.search(r"[&|=+<>-]$", tail) or re.search(r"(?<![A-Za-z0-9*])\s*!$", tail)
        if op_end and not tail.startswith(("**", "-", "*")):
            violations.append(
                {
                    "code": "truncated-prose",
                    "file": chapter,
                    "message": f"句子截断在运算符或 token 中途：{joined[-80:]}",
                }
            )
            continue
        if not any(mark in joined for mark in "。！？.!?"):
            continue
        if joined.count("（") != joined.count("）") or joined.count("(") != joined.count(")"):
            violations.append(
                {
                    "code": "unbalanced-delimiter",
                    "file": chapter,
                    "message": f"括号不成对：{joined[:80]}",
                }
            )


def _check_hygiene(text: str, chapter: str, violations: list[dict]) -> None:
    body = FENCE_RE.sub("", text)
    for match in SELF_REF_RE.finditer(body):
        violations.append(
            {
                "code": "self-reference",
                "file": chapter,
                "message": f"自指定义：{match.group(0)[:80]}",
            }
        )
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "|", "<!--")):
            continue
        if DOTTED_SPACE_RE.search(stripped):
            violations.append(
                {
                    "code": "broken-token-space",
                    "file": chapter,
                    "message": f"词内多于空格：{stripped[:80]}",
                }
            )
        if IMPOSSIBLE_RE.search(stripped):
            violations.append(
                {
                    "code": "impossible-exercise",
                    "file": chapter,
                    "message": f"零计数条目仍要求举例：{stripped[:80]}",
                }
            )
    _check_unbalanced_delimiters(body, chapter, violations)


def check_chapter_claims(
    rows: list[tuple[str, int, str]],
    inventory: dict,
    outline: object,
    violations: list[dict],
) -> None:
    """Run every prose/table claim check over the chapter rows."""
    _check_path_counts(rows, outline, violations)
    _check_public_prose(rows, inventory, violations)
    _check_ownership(rows, outline, violations)
    for chapter, _number, text in rows:
        _check_hygiene(text, chapter, violations)
    _check_fact_coordinates(rows, inventory, violations)
    _check_diagram_claims(rows, inventory, violations)


def check_back_matter(text: str, name: str, violations: list[dict]) -> None:
    """Hygiene checks for glossary/index style back matter."""
    _check_hygiene(text, name, violations)


def _source_lines(path: str, cache: dict[str, list[str]]) -> list[str]:
    if path not in cache:
        try:
            cache[path] = _fsutil.read_text(path).splitlines()
        except OSError:
            cache[path] = []
    return cache[path]


def _locate(rel: str, roots: list[str], index: dict[str, list[str]]) -> str | None:
    for root in roots:
        candidate = os.path.join(root, rel)
        if os.path.isfile(candidate):
            return candidate
    matches = index.get(os.path.basename(rel)) or []
    return matches[0] if len(matches) == 1 else None


def _diagram_unit_files(units: dict[str, list[dict]]) -> dict[str, set[str]]:
    unit_files: dict[str, set[str]] = {}
    for name, row_list in units.items():
        for row in row_list:
            rel = str(row.get("rel") or row.get("file") or "").replace("\\", "/")
            if rel:
                unit_files.setdefault(name, set()).add(rel)
    return unit_files


def _symbol_absent(token: str, symbol: str, rel: str, lineno: int, lines: list[str]) -> bool:
    if len(symbol) < 2:
        return False
    window = lines[max(0, lineno - 3) : min(len(lines), lineno + 2)]
    return not any(re.search(rf"\b{re.escape(symbol)}\b", row) for row in window)


def _check_call_site_tokens(
    tokens: list[str],
    rel: str,
    lineno: int,
    lines: list[str],
    chapter: str,
    violations: list[dict],
) -> None:
    extensions = _file_extensions()
    call_tokens = [
        token
        for token in tokens
        if "." in token and token.rsplit(".", 1)[-1].lower() not in extensions
    ]
    if not call_tokens:
        return
    token = call_tokens[-1]
    symbol = token.rsplit(".", 1)[-1]
    if _symbol_absent(token, symbol, rel, lineno, lines):
        violations.append(
            {
                "code": "diagram-coordinate-symbol",
                "file": chapter,
                "message": f"图步 {token} 在 {rel}:{lineno} 附近找不到符号 {symbol}",
            }
        )


def _explicit_type_missing(token: str, rel: str, unit_files: dict[str, set[str]]) -> list[str]:
    """Leading owner type of a dotted symbol must be declared in the anchored file.

    ``Type.Member`` claims the leading capitalised segment as its type; later
    segments are member names and may collide with unrelated unit names.
    ``pkg.Type`` starts with a package qualifier and is a type usage (a field's
    declared type or an argument expression) anchored where it is written, not
    at the type declaration.
    """
    if "." not in token:
        return []
    type_name = token.split(".", 1)[0]
    if not type_name[:1].isupper():
        return []
    known = unit_files.get(type_name)
    if known and not any(rel == item or rel.endswith("/" + item) for item in known):
        return [type_name]
    return []


def _check_declaration_tokens(
    tokens: list[str],
    rel: str,
    lineno: int,
    lines: list[str],
    unit_files: dict[str, set[str]],
    chapter: str,
    violations: list[dict],
) -> None:
    extensions = _file_extensions()
    token = tokens[-1]
    symbol = token.split(".")[-1]
    if "." in token and symbol.lower() in extensions:
        return
    if _symbol_absent(token, symbol, rel, lineno, lines):
        violations.append(
            {
                "code": "diagram-coordinate-symbol",
                "file": chapter,
                "message": f"图步 {token} 在 {rel}:{lineno} 附近找不到符号 {symbol}",
            }
        )
    for type_name in _explicit_type_missing(token, rel, unit_files):
        known = unit_files.get(type_name, set())
        violations.append(
            {
                "code": "diagram-coordinate-symbol",
                "file": chapter,
                "message": (
                    f"图步 {token} 坐标 {rel}:{lineno} "
                    f"不在类型 {type_name} 的源文件 {sorted(known)}"
                ),
            }
        )


def _card_label_tokens(block_lines: list[str], line_index: int, column: int) -> list[str]:
    """Declaration tokens of the boxed card whose interior holds ``column``."""
    line = block_lines[line_index]
    if "│" not in line:
        return []
    bars = [index for index, char in enumerate(line) if char == "│"]
    span = next(
        (
            (left, right)
            for left, right in zip(bars, bars[1:], strict=False)
            if left < column < right
        ),
        None,
    )
    if span is None:
        return []
    left, right = span
    for index in range(line_index - 1, -1, -1):
        row = block_lines[index]
        if len(row) <= right or row[left] != "│":
            if len(row) > left and row[left] in "┌└":
                break
            continue
        tokens = IDENT_RE.findall(row[left + 1 : right])
        if tokens:
            return tokens
    return []


def _normalise_source_text(text: str) -> str:
    return re.sub(r"\s+", "", text)


def _invariant_off_anchor(
    chapter: str,
    rel: str,
    lineno: int,
    words: list[str],
    roots: list[str],
    source_index: dict,
    cache: dict[str, list[str]],
) -> dict | None:
    """Violation dict when an invariant-table coordinate misses the rule-word line."""
    located = _locate(rel, roots, source_index)
    lines = _source_lines(located, cache) if located else []
    if not 0 < lineno <= len(lines):
        return None
    source_line = lines[lineno - 1]
    hit = any(
        (word.lower() in source_line.lower()) if word.isascii() else (word in source_line)
        for word in words
    )
    if hit:
        return None
    return {
        "code": "fact-coordinate",
        "file": chapter,
        "message": (f"不变量坐标 {rel}:{lineno} 不在含规则词的源码行：{source_line.strip()[:60]}"),
    }


def _condition_off_anchor(
    chapter: str,
    condition: str,
    rel: str,
    lineno: int,
    roots: list[str],
    source_index: dict,
    cache: dict[str, list[str]],
) -> dict | None:
    """Violation dict when a quoted condition's coordinate misses the condition line."""
    located = _locate(rel, roots, source_index)
    lines = _source_lines(located, cache) if located else []
    if lineno <= 0 or lineno > len(lines):
        return None
    source_line = _normalise_source_text(lines[lineno - 1])
    wanted = _normalise_source_text(condition)
    tokens = [
        token for token in re.findall(r"[A-Za-z_]\w*(?:\.\w+)*", condition) if len(token) >= 2
    ]
    matched = bool(wanted and wanted in source_line)
    if not matched and tokens:
        matched = all(_normalise_source_text(token) in source_line for token in tokens)
    if matched:
        return None
    return {
        "code": "fact-coordinate",
        "file": chapter,
        "message": (
            f"条件 `{condition}` 的坐标 {rel}:{lineno} 未落在该条件所在行："
            f"{lines[lineno - 1].strip()[:60]}"
        ),
    }


def _check_fact_coordinates(
    rows: list[tuple[str, int, str]], inventory: dict, violations: list[dict]
) -> None:
    """Coordinates in fact tables/prose must land on the line that states the fact.

    An invariant comment row must cite the line carrying the rule word, and a quoted
    condition must cite the ``if`` line that contains the condition expression. This
    catches off-by-one anchors that pointed at the return/body line instead.
    """
    try:
        roots = figurequality.diagram_source_roots(inventory)
    except Exception:
        roots = []
    if not roots:
        return
    source_index = figurequality.diagram_source_index(roots)
    words = [str(word) for word in (inventory.get("invariant_words") or []) if str(word)]
    cache: dict[str, list[str]] = {}
    for chapter, _number, text in rows:
        for raw in text.splitlines():
            line = raw.strip()
            table = INVARIANT_TABLE_RE.match(line)
            if table and words:
                bad = _invariant_off_anchor(
                    chapter,
                    table.group(1),
                    int(table.group(2)),
                    words,
                    roots,
                    source_index,
                    cache,
                )
                if bad:
                    violations.append(bad)
                continue
            for match in CONDITION_COORD_RE.finditer(line):
                bad = _condition_off_anchor(
                    chapter,
                    match.group(1),
                    match.group(2),
                    int(match.group(3)),
                    roots,
                    source_index,
                    cache,
                )
                if bad:
                    violations.append(bad)


def _check_diagram_claims(
    rows: list[tuple[str, int, str]], inventory: dict, violations: list[dict]
) -> None:
    roots = figurequality.diagram_source_roots(inventory)
    if not roots:
        return
    source_index = figurequality.diagram_source_index(roots)
    unit_files = _diagram_unit_files(unit_index(inventory))
    cache: dict[str, list[str]] = {}
    for chapter, block, _context, generated in figurequality.diagram_blocks(rows):
        if not generated:
            continue
        block_lines = block.splitlines()
        for line_index, line in figurequality.diagram_logical_lines(block_lines):
            if not ANCHOR_RE.search(line):
                continue
            call_site = any(marker in line for marker in ("▼", "├─"))
            edge_line = any(marker in line for marker in EDGE_MARKERS) and not call_site
            for match in ANCHOR_RE.finditer(line):
                rel = match.group(1).replace("\\", "/")
                lineno = int(match.group(2) or 0)
                located = _locate(rel, roots, source_index)
                if not located:
                    continue
                lines = _source_lines(located, cache)
                if lineno <= 0 or lineno > len(lines):
                    continue
                if call_site:
                    tokens = IDENT_RE.findall(line[: match.start()])
                    if not tokens:
                        continue
                    # Wrapped branch details can list many calls before the anchor; the
                    # symbol meant for this coordinate is the token right before it.
                    _check_call_site_tokens(tokens[-1:], rel, lineno, lines, chapter, violations)
                    continue
                if edge_line:
                    continue
                tokens = _card_label_tokens(block_lines, line_index, match.start())
                if not tokens:
                    if "源码参考" in line:
                        continue
                    prefix = line[: match.start()]
                    # Unit-index rows put `name` before `（pkg，kind） — coord`: check the unit
                    # name rather than the English kind keyword inside the parentheses.
                    if " — " in prefix and "（" in prefix:
                        prefix = prefix.split("（", 1)[0]
                    tokens = IDENT_RE.findall(prefix)
                if not tokens:
                    continue
                _check_declaration_tokens(
                    tokens, rel, lineno, lines, unit_files, chapter, violations
                )
