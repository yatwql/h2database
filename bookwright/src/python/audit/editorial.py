"""Editorial profile audit: does the manuscript actually carry the agreed elements?

Seven elements are measurable without judging the prose, so each one is measured:

    learning_goals   list items under the chapter's goals block
    key_points       list items across the chapter's recap sections
    pitfalls         entries across the chapter's pitfalls sections
    code_listings    fenced blocks that show source
    term_pairs       distinct terms that carry their English original
    callouts         note / tip / warning blocks
    table_density    markdown tables per 1000 lines of the chapter

The shapes, and what a shape cannot see:

    code_listings  a fenced block that shows source: a body fenced in one of
                   `[sources].languages`, or a body that cites a `file:line` coordinate —
                   an excerpt quotes its source even when it is fenced as `text`, and the
                   coordinate is the only evidence of that. A body that draws is a figure
                   whatever its fence calls it (`_mdutil.draws_figure`), and a figure is
                   not a listing: a diagram tagged `java` and a coordinate index drawn
                   with tree connectors are both figures. A snippet in a language the book
                   does not analyse (a SQL statement shown to explain a query) counts only
                   when it cites one. Numbering and cross-references are not judged here:
                   a listing is numbered by the renderer, so a profile can only floor the
                   count.
    term_pairs     a term is 2-10 Chinese characters followed by a parenthesised Latin
                   name, or a `glossary.toml [aliases]` entry whose Chinese key and English
                   value both appear in the chapter. The count is of distinct English
                   originals: the Chinese run may carry a conjunction, and two terms filed
                   under one original are one original. Only the shape is counted, so
                   whether the Latin name is the term's accepted translation is a
                   reviewer's call — except for the aliases, where the book has said so.
                   Both sides are read from prose: a name used only inside a code block is
                   not a definition.
    callouts       a blockquote block, or a line introduced by a bold label, whose label
                   starts with one of the rule's `markers` (`注意` / `提示` / `警告` by
                   default). One blockquote counts once however many lines it spans; a
                   marker inside running prose, or inside a code block, is not a callout.
    table_density  a header row followed by a separator row is one table; the rows under
                   it are not counted separately, and a table inside a fenced block is
                   code. The ratio is computed over the file's lines, so a long code block
                   dilutes it — the ratchet below watches the count for that reason.

The profile comes from the book (`data/book/book.toml [editing]`); the shape of an
element comes from `lib/_editorial.PRESETS`. Two verdicts are possible:

    ENABLED    the element is part of the profile, so the measured count is compared with
               the configured minimum
    OFF        the profile does not ask for it; the count is reported and never judged

Because a book that has just adopted a profile is short everywhere, the shortfall is
recorded once in `data/baselines/editorial.json` and the gate then fails only when a count
*drops* — the same ratchet the other per-file baselines use. Raising the profile is a
configuration change, and the baseline is re-recorded deliberately when the content lands;
re-recording refuses to lower a count that is on record, unless `--accept-shrink` says the
drop is intended and `--reason` says why (the same two flags the volume gate uses).

The baseline records the profile it was measured under, because those numbers answer that
tier's floors. A baseline from another tier is refused rather than compared: the floors and
the ratchet of one shape say nothing about another, and silently passing against the wrong
ones is the failure switching tiers invites. Re-recording under the new profile is what
crosses tiers.

Exit codes:
    0  every enabled element meets its minimum, or nothing fell below the recorded baseline
    1  an enabled element is short, a chapter fell below its recorded count, or the recorded
       baseline belongs to a different profile
"""

import json
import os as _os
import re
import sys as _sys

_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

from typing import Any, cast

from lib import _baseline, _config, _editorial, _errors, _fsutil, _glossary, _mdutil

_fsutil.pin_stdout_utf8()

BASELINE_KEY = "editorial"
LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+\S")
# A fence line carries its info string (`java`, `text`), which `_mdutil.fence_mask`
# cannot report: the mask answers "code or prose", not "code in which language".
FENCE_RE = re.compile(r"^\s*```(\w*)")
BOLD_LEAD_RE = re.compile(r"^\*\*([^*]{1,12})\*\*")
# A Chinese term and its Latin name, the shape a first mention takes in this manuscript
# language: `写时复制（Copy-on-Write）`. The Latin part must start uppercase, or every
# parenthetical citation (`（A.1）`, `（v1.0）`) would read as a translation.
TERM_PAIR_RE = re.compile(
    r"([\u4e00-\u9fff]{2,10})\s*[（(]\s*([A-Z][A-Za-z0-9 .\-/+]{1,30}?)\s*[）)]"
)

# One row per element: the profile key, the measured field the ratchet watches, the field
# the floor compares (a ratio for `table_density`), and the unit that floor speaks in.
ELEMENTS: tuple[dict[str, str], ...] = (
    {
        "name": "learning_goals",
        "label": "学习目标",
        "field": "learning_goals",
        "floor": "min_items",
        "kind": "count",
    },
    {
        "name": "key_points",
        "label": "要点回顾",
        "field": "key_points",
        "floor": "min_items",
        "kind": "count",
    },
    {
        "name": "pitfalls",
        "label": "常见误区",
        "field": "pitfalls",
        "floor": "min_items",
        "kind": "count",
    },
    {
        "name": "code_listings",
        "label": "代码清单",
        "field": "code_listings",
        "floor": "min_items",
        "kind": "count",
    },
    {
        "name": "term_pairs",
        "label": "术语对照",
        "field": "term_pairs",
        "floor": "min_items",
        "kind": "count",
    },
    {
        "name": "callouts",
        "label": "提示区块",
        "field": "callouts",
        "floor": "min_items",
        "kind": "count",
    },
    {
        "name": "table_density",
        "label": "表格密度",
        "field": "tables",
        "floor_field": "table_density",
        "floor": "min_per_1000_lines",
        "kind": "ratio",
    },
)


def baseline_path() -> str:
    """The recorded counts, resolved when the audit runs (never at import time)."""
    return _baseline.path_for(BASELINE_KEY)


def element_field(spec: dict[str, str]) -> str:
    """The field the floor compares: the count itself, or the ratio derived from it."""
    return str(spec.get("floor_field") or spec["field"])


def section_items(text: str, heading: str) -> int:
    """Number of list items across every section naming `heading`.

    The label is searched inside the heading rather than compared to it: a real heading
    carries its number ("## 7.7 本章小结"), and the number is the chapter's business. A
    file may hold several chapters, so every matching section adds up, and a section ends
    at the next heading of any level — a subsection's items belong to the subsection. The
    heading positions come from `_mdutil.heading_lines`, so a heading inside a fenced
    block is not a heading and a `#`-led line of shell in a listing is not a section.
    """
    lines = text.splitlines()
    headings = _mdutil.heading_lines(lines)
    total = 0
    for order, (line, _level, title) in enumerate(headings):
        if heading not in title:
            continue
        end = headings[order + 1][0] if order + 1 < len(headings) else len(lines)
        total += sum(1 for row in lines[line + 1 : end] if LIST_ITEM_RE.match(row))
    return total


def blockquote_items(text: str, marker: str) -> int:
    """Bullet items in the blockquote block introduced by `marker`.

    Learning goals are a blockquote in this book's manuscript convention
    (`> **章节要点**:` followed by `> - …` lines), not a heading section, so they are
    counted where they actually live rather than demanding a second, duplicate section.
    """
    lines = text.splitlines()
    total = 0
    for index, line in enumerate(lines):
        if marker not in line:
            continue
        # a file may hold several chapters, each with its own goals block: sum them all,
        # the same way `section_items` sums every matching section
        for following in lines[index + 1 :]:
            stripped = following.lstrip()
            if not stripped.startswith(">"):
                break
            if re.match(r">\s*[-*]\s+\S", stripped):
                total += 1
    return total


def table_count(text: str) -> int:
    """Markdown tables in the prose, by the shape the renderer reads (`_mdutil.table_start`).

    A pipe table inside a fenced block is code, not a table in the manuscript: the fence
    mask comes from the shared helper, so the count and the renderer agree on what is code.
    """
    lines = text.splitlines()
    mask = _mdutil.fence_mask(lines)
    return sum(
        1 for index in range(len(lines)) if not mask[index] and _mdutil.table_start(lines, index)
    )


def table_density(text: str) -> float:
    """Markdown tables per 1000 lines.

    The density is reported; the ratchet watches the count, because adding prose lowers
    the ratio without removing a single table, and that is not a regression.
    """
    return round(table_count(text) * 1000 / max(len(text.splitlines()), 1), 2)


def fenced_blocks(text: str) -> list[tuple[str, list[str]]]:
    """(info string, body lines) for every fenced block, in document order.

    The fence rule is the shared one (`_mdutil.fence_mask`); the info string is read here
    because the mask answers only "code or prose", not "code in which language".
    """
    lines = text.splitlines()
    blocks: list[tuple[str, list[str]]] = []
    language: str | None = None
    body: list[str] = []
    for line, fenced in zip(lines, _mdutil.fence_mask(lines), strict=True):
        match = FENCE_RE.match(line)
        if fenced and match:
            if language is None:  # an opening fence
                language, body = match.group(1).lower(), []
            else:  # the closing one
                blocks.append((language, body))
                language = None
            continue
        if language is not None:
            body.append(line)
    return blocks


def listing_blocks(text: str, languages: tuple[str, ...], suffixes: tuple[str, ...]) -> int:
    """Fenced blocks that show source: a source language, or a cited coordinate.

    `languages` is `[sources].languages`; `suffixes` builds the coordinate shape, so an
    excerpt fenced as plain text still counts — it names its file and line. A body that
    draws is a figure (`_mdutil.draws_figure`) and a figure is not source, whatever its
    fence calls it: the diagram a chapter tagged `java` and the coordinate index it drew
    with tree connectors are both figures.
    """
    reference = _mdutil.source_ref_re(suffixes)
    total = 0
    for language, body in fenced_blocks(text):
        if _mdutil.draws_figure(body):
            continue
        if language in languages or any(reference.search(line) for line in body):
            total += 1
    return total


def prose_lines(text: str) -> list[str]:
    """The lines outside fenced blocks: a term or a marker is only read from prose."""
    lines = text.splitlines()
    mask = _mdutil.fence_mask(lines)
    return [line for line, fenced in zip(lines, mask, strict=True) if not fenced]


def term_pairs(text: str, aliases: dict[str, str]) -> int:
    """Distinct English originals carried by this chapter's terms.

    Keyed on the English side, because that is the side with a definition: the Chinese
    run before a parenthesis may carry a conjunction (`与写放大（Write Amplification）`),
    and two terms a book files under one original then count once — the element counts
    originals, not translations. The key is case-folded on both sides, because the
    glossary states the original the manuscript may spell differently (`Copy-on-Write`
    there, `Copy-On-Write` in the prose is one original, not two), and the alias is only
    looked for in prose, never in a code block.
    """
    prose = "\n".join(prose_lines(text))
    folded = prose.casefold()
    terms = {match.group(2).casefold() for match in TERM_PAIR_RE.finditer(prose)}
    terms |= {
        english.casefold()
        for chinese, english in aliases.items()
        if chinese in prose and english.casefold() in folded
    }
    return len(terms)


def label_of(content: str) -> str:
    """The label a line opens with: its bold lead when it has one, else the line itself."""
    match = BOLD_LEAD_RE.match(content.strip())
    return match.group(1).strip() if match else content.strip()


def starts_with_marker(label: str, markers: tuple[str, ...]) -> bool:
    """Whether a label opens with one of the profile's callout markers."""
    return bool(markers) and label.startswith(tuple(markers))


def callout_blocks(text: str, markers: tuple[str, ...]) -> int:
    """Note / tip / warning blocks, in their two shapes.

    A blockquote counts once however many lines it spans, and only when one of its lines
    opens with a marker (`> 提示：…`, `> **注意**：…`); outside a quote the marker has to
    be the line's bold lead (`**警告**：…`), because a paragraph that merely begins with
    the word is running prose.
    """
    lines = text.splitlines()
    mask = _mdutil.fence_mask(lines)
    total = 0
    quoted = False  # inside a blockquote block
    counted = False  # this blockquote already contributed its one callout
    for line, fenced in zip(lines, mask, strict=True):
        stripped = line.strip()
        if fenced:
            continue
        if stripped.startswith(">"):
            if not quoted:
                quoted, counted = True, False
            if not counted and starts_with_marker(label_of(stripped.lstrip(">")), markers):
                counted = True
                total += 1
            continue
        quoted = False
        if BOLD_LEAD_RE.match(stripped) and starts_with_marker(label_of(stripped), markers):
            total += 1
    return total


def load_aliases() -> dict[str, str]:
    """The book's `glossary.toml [aliases]`: Chinese term -> the English name it is filed
    under.

    A book whose terms do not take the `中文（English）` shape states the pairs here; the
    glossary already carries them, so nothing is declared twice. The reading lives in
    `lib/_glossary.py` because the draft side writes from the same table this gate counts.
    """
    return _glossary.aliases(_config.book_path("glossary.toml"))


def measure_files(
    paths: list[str],
    rules: dict[str, dict[str, Any]],
    aliases: dict[str, str] | None = None,
) -> list[dict]:
    """Per chapter-file counts for the given files, under the given rules.

    Kept separate from `measure` so a case can count a fixture file without binding the
    active book: the profile, the file list and the term aliases are inputs, not ambient
    state. Only the source languages and their suffixes come from `[sources]`, because
    that table is where a book says what its source is.
    """
    languages = tuple(name.lower() for name in _config.source_languages())
    suffixes = tuple(_config.source_suffixes())
    terms = load_aliases() if aliases is None else aliases
    markers = tuple(rules["callouts"].get("markers") or ())
    rows: list[dict] = []
    for path in paths:
        text = _fsutil.read_text(path)
        rows.append(
            {
                "file": _os.path.basename(path),
                "lines": len(text.splitlines()),
                "learning_goals": blockquote_items(text, _editorial.label(rules["learning_goals"])),
                "key_points": section_items(text, _editorial.label(rules["key_points"])),
                "pitfalls": section_items(text, _editorial.label(rules["pitfalls"])),
                "code_listings": listing_blocks(text, languages, suffixes),
                "term_pairs": term_pairs(text, terms),
                "callouts": callout_blocks(text, markers),
                "tables": table_count(text),
                "table_density": table_density(text),
            }
        )
    return rows


def measure() -> dict:
    """Per chapter-file counts, plus the profile that decides what is judged.

    Reference matter (appendices) is listed but not judged: a publisher asks a chapter for
    learning goals and a recap, not an appendix.
    """
    profile = _editorial.load_profile()
    rules = cast(dict[str, dict[str, Any]], profile["rules"])
    coverage = _config.chapter_coverage()
    paths = [
        path
        for path in _config.chapter_files(include_cover=False)
        if coverage.get(_os.path.basename(path))
    ]
    return {
        "profile": profile["profile"],
        "rules": rules,
        "files": measure_files(paths, rules),
        "problems": list(cast(list[str], profile["problems"])),
    }


def shortfalls(metrics: dict, baseline: dict | None = None) -> list[str]:
    """Enabled elements whose counts are below the configured minimum.

    A rule the profile does not carry is not judged: every preset carries all of
    `ELEMENTS` (a case asserts it), so only a hand-built rule table can be partial. An
    element a recorded row has no count for is not judged either: the baseline predates
    it, so there is no ratchet yet, and the floor would be the only thing judging a count
    the book never agreed to (`unratcheted` says so in the report).
    """
    recorded = {row["file"]: row for row in (baseline or {}).get("files", [])}
    rules = metrics["rules"]
    problems: list[str] = []
    for row in metrics["files"]:
        before = recorded.get(row["file"])
        for spec in ELEMENTS:
            rule = cast(dict[str, Any], rules.get(spec["name"]) or {})
            if not rule.get("enabled"):
                continue
            if before is not None and before.get(spec["field"]) is None:
                continue  # recorded before the element was measured: no floor yet
            measured = row.get(element_field(spec), 0)
            floor = rule.get(spec["floor"], 0)
            if measured < floor:
                if spec["kind"] == "ratio":
                    problems.append(
                        f"{row['file']}: {spec['name']} {measured} of {floor} per 1000 lines"
                    )
                else:
                    problems.append(
                        f"{row['file']}: {spec['name']} has {int(measured)} of {int(floor)}"
                    )
    return problems


def unratcheted(metrics: dict, baseline: dict) -> list[str]:
    """Enabled elements that some recorded row has no count for: no floor, no ratchet yet.

    The other half of the partial-baseline guard: `shortfalls` and `regressions` both skip
    what the baseline never recorded, so the report is the only place that says why an
    enabled element is not being judged. What the rows *did* record is the other container
    of the question, which `lib._baseline.unrecorded` answers for every gate that has one.
    """
    recorded = {row["file"]: row for row in baseline.get("files", [])}
    rules = metrics.get("rules") or {}
    enabled = [
        spec
        for spec in ELEMENTS
        if cast(dict[str, Any], rules.get(spec["name"]) or {}).get("enabled")
    ]
    before_rows = [recorded[row["file"]] for row in metrics["files"] if row["file"] in recorded]
    counted = {
        spec["name"]
        for spec in ELEMENTS
        if all(before.get(spec["field"]) is not None for before in before_rows)
    }
    return _baseline.unrecorded([spec["name"] for spec in enabled], counted)


def regressions(metrics: dict, baseline: dict) -> list[str]:
    """Chapters whose count fell below the recorded baseline."""
    recorded = {row["file"]: row for row in baseline.get("files", [])}
    problems: list[str] = []
    rules = metrics.get("rules") or {}
    for row in metrics["files"]:
        before = recorded.get(row["file"])
        if before is None:
            continue
        for spec in ELEMENTS:
            rule = cast(dict[str, Any], rules.get(spec["name"]) or {})
            if not rule.get("enabled", True):
                continue  # an element the profile does not require is reported, not judged
            field = spec["field"]
            was = before.get(field)
            if was is None:
                continue  # recorded before the element was measured: nothing to ratchet
            now = row.get(field, 0)
            if now < was:
                problems.append(f"{row['file']}: {field} fell from {was} to {now}")
    return problems


def profile_mismatch(metrics: dict, baseline: dict) -> str:
    """The recorded profile when it is not the one in force, else ''.

    Read before any verdict: `shortfalls` and `regressions` both ask what the recorded
    numbers mean for the current tier's rules, and a recording made under another tier
    answers a question nobody asked. An empty profile on either side is not a mismatch —
    a baseline written before the field existed says nothing about which tier it measured.
    """
    recorded = str(baseline.get("profile") or "")
    current = str(metrics.get("profile") or "")
    if not recorded or not current or recorded == current:
        return ""
    return f'baseline recorded under profile "{recorded}", the book now runs "{current}"'


def shrink(metrics: dict, baseline: dict) -> list[str]:
    """Counts that would fall if the current state replaced the recorded baseline.

    Re-recording is how a deliberate content change becomes the new floor, so it has to
    refuse to ratchet down on its own: `--accept-shrink` says the drop is intended and
    `--reason` says why, the same two flags the volume gate takes. What counts as a fall
    is `regressions`' rule, so a recording and a failing run cannot disagree about it.
    """
    return regressions(metrics, baseline)


def shape_masks() -> tuple[tuple[re.Pattern[str], str], ...]:
    """What `sentence_shape` masks, for the book in force now: a figure number, a name.

    Built per call rather than at import: the figure label is the book's
    (`_mdutil.figure_label`), and a process that switches books masks the second book's.
    """
    label = re.escape(_mdutil.figure_label())
    return (
        (re.compile(rf"{label}\s*[A-Z0-9]+-\d+[a-z]*"), "\u56fe\u00b7"),
        (_mdutil.INLINE_CODE_RE, "\u00b7"),
        (re.compile(r"[A-Za-z][A-Za-z0-9_.]{2,}"), "\u00b7"),
        (_mdutil.NUMBER_RE, "\u00b7"),
    )


SHAPE_MIN_CHARS = 5


def repetition_limit() -> int:
    """`style.json [repetition] max_same_shape`, the count at which a shape is a template."""
    value = (_config.STYLE_POLICY.get("repetition") or {}).get("max_same_shape", 20)
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return 20


def sentence_shape(sentence: str) -> str:
    """A sentence with its specifics taken out: what is left is the shape it was written from.

    Figure numbers, identifiers, code spans and numbers are what changes between two
    mechanically-written sentences; the frame around them is what repeats.
    """
    for pattern, replacement in shape_masks():
        sentence = pattern.sub(replacement, sentence)
    return re.sub(r"\s+", "", sentence)


def _count_paragraph(
    paragraph: list[tuple[int, str]], seen: dict[str, list[str]], name: str
) -> None:
    """Record the shape of a paragraph that is one sentence long.

    A one-sentence paragraph is the shape a template takes: the sentence stands alone in
    the text, so nothing around it varies the frame, and the reader meets the same line
    again and again. The same wording inside a longer paragraph is an ordinary reference
    and is left alone.
    """
    if len(paragraph) != 1:
        return
    index, stripped = paragraph[0]
    sentences = [part for part in re.split(r"(?<=[\u3002\uff01\uff1f])", stripped) if part]
    if (
        len(sentences) != 1
        or not sentences[0].endswith("\u3002")
        or len(sentences[0]) < SHAPE_MIN_CHARS
    ):
        return
    shape = sentence_shape(sentences[0])
    if len(shape) < SHAPE_MIN_CHARS or not re.search(r"[\u4e00-\u9fff]", shape):
        return
    seen.setdefault(shape, []).append(f"{name}:{index + 1}")


def repeated_shapes(paths: list[str], limit: int) -> list[str]:
    """Sentences sharing one shape more often than `limit` across the whole book.

    Mechanical prose passes every other gate: each sentence reads fine alone, refers to
    its figure, and its terms are defined. What it does not do is say anything the last
    one did not, and the only place that shows is a count across the book. A shape seen
    once is a sentence; seen fifty times it is a template, and the reader notices.
    """
    seen: dict[str, list[str]] = {}
    for path in paths:
        text = _fsutil.read_text(path)
        lines = text.splitlines()
        mask = _mdutil.fence_mask(lines)
        paragraph: list[tuple[int, str]] = []
        for index, raw in enumerate(lines):
            stripped = raw.strip()
            starts_over = (
                mask[index]
                or not stripped
                or stripped[0] in "#|->*!`"
                or _mdutil.figure_shapes()["caption"].match(stripped) is not None
            )
            if starts_over:
                _count_paragraph(paragraph, seen, _os.path.basename(path))
                paragraph = []
                continue
            paragraph.append((index, stripped))
        _count_paragraph(paragraph, seen, _os.path.basename(path))
    problems = [
        f"{len(places)} 句同形（首例 {places[0]}）：{shape}"
        for shape, places in sorted(seen.items(), key=lambda item: -len(item[1]))
        if len(places) > limit
    ]
    return problems


def _judged_paths() -> list[str]:
    """The chapter files the editorial floors judge: reference matter is listed, not judged."""
    coverage = _config.chapter_coverage()
    return [
        path
        for path in _config.chapter_files(include_cover=False)
        if coverage.get(_os.path.basename(path))
    ]


def render(metrics: dict, baseline: dict | None = None) -> str:
    rules = metrics["rules"]
    lines = [f"# 编辑要素度量（风格档：{metrics['profile']}）", ""]
    lines.append("| 元素 | 状态 | 下限 |")
    lines.append("| --- | --- | --- |")
    for spec in ELEMENTS:
        rule = cast(dict[str, Any], rules.get(spec["name"]) or {})
        state = "必选" if rule.get("enabled") else "本档未启用"
        if spec["kind"] == "ratio":
            floor = f"{rule.get(spec['floor'], 0)} 张/千行"
        else:
            floor = f"{rule.get(spec['floor'], 1)} 条"
        lines.append(f"| {spec['label']} | {state} | {floor} |")
    lines.append("")
    columns = [(element_field(spec), spec["label"]) for spec in ELEMENTS]
    lines.append("| 文件 | 行数 | " + " | ".join(label for _field, label in columns) + " |")
    lines.append("| --- | --- | " + " | ".join("---" for _field, _label in columns) + " |")
    for row in metrics["files"]:
        cells = " | ".join(str(row.get(field, 0)) for field, _label in columns)
        lines.append(f"| `{row['file']}` | {row['lines']} | {cells} |")
    labels = {spec["name"]: spec["label"] for spec in ELEMENTS}
    pending = unratcheted(metrics, baseline or {})
    if pending:
        lines.append("")
        lines.append(
            "> 基线还没有读数的必选元素："
            + "、".join(labels[name] for name in pending)
            + "——重记基线之前不判下限，也不判回落。"
        )
    return "\n".join(lines) + "\n"


def recorded_fields() -> tuple[str, ...]:
    """The row fields a baseline records: every measured element count, plus its ratio."""
    fields = ["file", "lines"]
    for spec in ELEMENTS:
        fields.append(spec["field"])
        if element_field(spec) != spec["field"]:
            fields.append(element_field(spec))
    return tuple(fields)


def save_baseline(metrics: dict, drops: list[str] | None = None, reason: str = "") -> None:
    """Write the baseline, keeping a record of any drop a reviewer accepted."""
    fields = recorded_fields()
    payload: dict[str, Any] = {
        "note": (
            "Recorded editorial element counts. A required element may rise, never fall; "
            "an element the profile does not require is reported only."
        ),
        "profile": metrics["profile"],
        "files": [{key: row[key] for key in fields} for row in metrics["files"]],
    }
    previous = list(load_baseline().get("accepted_shrinks") or [])
    if drops:
        previous.append({"reason": reason or "(no reason given)", "drops": list(drops)})
    if previous:
        # the record of accepted drops outlives a later clean re-record
        payload["accepted_shrinks"] = previous
    try:
        _baseline.save_at(
            baseline_path(),
            payload,
            note=payload["note"],
            gate="editorial",
            kind="counts",
            keyed_by="manuscript-path",
        )
    except OSError as exc:
        raise SystemExit(f"error: cannot write {baseline_path()}: {exc}") from exc


def load_baseline() -> dict:
    """The recorded counts, or {} when the file is absent or unreadable.

    An unreadable baseline is "nothing recorded yet" for this gate; `manuscript/baselines.py
    --check` is where a broken baseline file is reported as a problem.
    """
    try:
        with open(baseline_path(), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def option(args: list[str], name: str) -> str:
    """The value written after `name` on the command line, or '' when it is absent."""
    if name not in args:
        return ""
    at = args.index(name)
    return args[at + 1] if at + 1 < len(args) else ""


def main(argv: list[str] | None = None) -> int:
    args = list(_sys.argv[1:] if argv is None else argv)
    metrics = measure()
    baseline = load_baseline()
    mismatch = profile_mismatch(metrics, baseline)
    # neither verdict is read across tiers: the floors and the ratchet of one shape do not
    # speak for another, so a recording from elsewhere fails loudly instead of quietly
    short = [] if mismatch else shortfalls(metrics, baseline)
    regress = [] if mismatch else regressions(metrics, baseline)
    repeat = repeated_shapes(_judged_paths(), repetition_limit()) if not mismatch else []
    if "--json" in args:
        # the machine-readable view mirrors the human one: same verdict, same exit code
        print(
            json.dumps(
                {
                    "profile": metrics["profile"],
                    "baseline_profile": str(baseline.get("profile") or ""),
                    "profile_mismatch": mismatch,
                    "files": metrics["files"],
                    "problems": metrics["problems"],
                    "shortfalls": short,
                    "unratcheted": unratcheted(metrics, baseline),
                    "regressions": regress,
                    "repeated_shapes": repeat,
                    "has_baseline": bool(baseline),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if mismatch or regress or repeat or (not baseline and short) else 0
    print(render(metrics, baseline))
    for problem in metrics["problems"]:
        print(f"  configuration: {problem}")
    if "--update-baseline" in args:
        drops = shrink(metrics, baseline)
        if drops and "--accept-shrink" not in args:
            print(f"  REFUSE {len(drops)} 处低于已记录的计数，基线未改写：")
            for item in drops:
                print(f"    - {item}")
            print(
                '    确认是有意收缩后加 --accept-shrink --reason "<理由>"；'
                "要保留下限，就修回内容再重记。"
            )
            return 1
        save_baseline(metrics, drops, option(args, "--reason"))
        if mismatch:
            print(f"  RECORD {mismatch}：基线已按当前档重记")
        print(
            f"baseline written: {baseline_path()}"
            + (f"（接受 {len(drops)} 项收缩）" if drops else "")
        )
        return 0
    if mismatch:
        print(f"  FAIL {mismatch}")
        print(
            "    换档后先确认新档的下限，再跑 --update-baseline 重记；"
            "一档的读数不能拿去比另一档的下限。"
        )
        return 1
    if not baseline:
        for problem in short:
            print(f"  FAIL {problem}")
        print("  (no baseline yet: record the current state with --update-baseline once)")
        return 1 if short else 0
    for problem in short:
        print(f"  TODO {problem}  (recorded as an accepted shortfall; a count may not fall)")
    if regress:
        for problem in regress:
            print(f"  FAIL {problem}")
        return 1
    if repeat:
        for problem in repeat:
            print(f"  FAIL {problem}")
        print("    同形句是模板的痕迹：改写成说明该图/该段内容的句子，或合并进相邻段落。")
        return 1
    print("OK: nothing fell below the baseline")
    return 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    _sys.exit(_errors.run(main, _sys.argv[1:]))
