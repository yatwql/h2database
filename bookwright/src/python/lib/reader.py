#!/usr/bin/env python3
"""Reader-side metrics: six proxies for "can a reader follow this", per chapter.

The gate suite answers "is it there, is it big enough, can it be checked". It does not
answer "can a reader follow it": a section may clear every density floor and still open
with a sentence that says nothing, show code nobody explains, or place a figure the text
never refers to.

The measurement lives here rather than in the gate because several callers need it: the
gate (`audit/comprehension.py`) judges the floors, the proposal valve
(`core/apply_proposal.py`) re-measures before it accepts a rewritten paragraph, and the
two LLM tools pick the chapter they work on here (`chapter_target`, `section_target`), so
"weakest chapter" and "the chapter a section belongs to" mean the same thing to all of
them. Shapes come from `_mdutil`, thresholds from `style.json [comprehension]`, so another
book measures its own manuscript with the same code.
"""

from __future__ import annotations

import os

from lib import _baseline, _errors, _fsutil, _mdutil, _num
from lib._lazy import config as _config

BASELINE_NAME = "comprehension"

DEFAULTS = {
    "summary_sentence_chars": 40,  # a longer first sentence is not a summary
    "explain_window": 3,  # lines after a fence where the explanation must sit
    "empty_lead_markers": ("下面", "本节将", "我们来看", "首先", "接下来", "本章将", "让我们"),
    "definition_markers": ("是指", "指的是", "即", "：", ":"),
    "vague_openers": ("其", "该", "此", "这"),
    "prerequisite_marker": "前置知识",
}

METRICS = (
    ("first_sentence_rate", "首句结论率"),
    ("excerpt_explained_rate", "摘录解释率"),
    ("figure_referenced_rate", "图示引用率"),
    ("term_defined_rate", "术语首现定义率"),
    ("single_topic_rate", "段落单一主题率"),
    ("prerequisite_rate", "前置知识点名率"),
)

GLOSSARY_ENTRY_RE = _mdutil.GLOSSARY_ENTRY_RE


def settings() -> dict:
    """This book's overrides on top of the built-in defaults (0 floors = report only)."""
    merged = dict(DEFAULTS)
    merged.update(
        {
            key: value
            for key, value in (_config.STYLE_POLICY.get("comprehension") or {}).items()
            if value not in (None, "")
        }
    )
    return merged


def _rate(ok: int, total: int) -> float:
    return round(ok / total * 100, 1) if total else 0.0


def _first_sentence(text: str) -> str:
    parts = [part for part in _mdutil.sentence_re().split(text) if part.strip()]
    return parts[0].strip() if parts else ""


def _is_summary(sentence: str, config: dict) -> bool:
    """A short opening sentence that is not a lead-in.

    Citations do not count towards the length: a `file:line` or a `Class.method(` is the
    anchor a good lead carries, and charging it against the "is it short enough" rule would
    penalise exactly the sentences a reader can verify.
    """
    if not sentence:
        return False
    try:
        suffixes = tuple(_config.source_suffixes())
    except Exception:  # a book without [sources] has no coordinates to strip
        suffixes = ()
    prose = _mdutil.source_ref_re(suffixes).sub("", sentence) if suffixes else sentence
    prose = _mdutil.SYMBOL_RE.sub("", prose)
    try:
        limit = int(config["summary_sentence_chars"])
    except (KeyError, TypeError, ValueError):  # unconfigured: judge by the default
        limit = 48
    if len(prose.strip()) > limit:
        return False
    return not any(sentence.startswith(marker) for marker in config["empty_lead_markers"])


def _prose_line(raw: str) -> bool:
    stripped = raw.strip()
    return bool(stripped) and not stripped.startswith(("#", "|", "---"))


def _fence_announces_excerpt(lines: list[str], index: int, ref_re, head_re) -> bool:
    """Whether the line after a fence's opening line announces an excerpt.

    Two shapes announce one: a coordinate in prose (`Name.<suffix>:8` near a call) and
    a head line — `// <path><suffix>:12-20` or the method form a case study uses,
    `// <path><suffix>:method`.
    """
    if index + 1 >= len(lines):
        return False
    first = lines[index + 1]
    return bool(ref_re.search(first) or head_re.match(first))


def manuscript_path(name: str) -> str:
    """The manuscript file `name` points at, refusing anything outside manuscript/.

    A name is resolved before it is trusted: `../config/base.json` does exist, so an
    existence check alone would let a caller read a file the manuscript does not own and
    key its scratch output on that name.
    """
    root = os.path.normpath(_config.MANUSCRIPT_DIR)
    path = os.path.normpath(os.path.join(root, name))
    if not path.startswith(root + os.sep):
        raise _errors.ToolError(f"error: {name} is not a manuscript file", 2)
    if not os.path.isfile(path):
        raise _errors.ToolError(f"error: no manuscript file {name}", 2)
    return path


def chapter_target(name: str | None, weakest: bool) -> tuple[str, str]:
    """(manuscript file, chapter title in it): the named file, else the weakest chapter.

    The title travels with the path because one file may hold more than one H1 (a chapter
    split across files, an appendix): the score belongs to one chapter, so a caller that
    kept only the path would work on the file's first chapter instead of the measured one.
    """
    if name and weakest:
        raise _errors.ToolError("error: pass either --chapter or --weakest, not both", 2)
    if name:
        path = manuscript_path(name)
        titles = [title for title, _block in chapter_blocks(_fsutil.read_lines(path))]
        return path, (titles[0] if titles else "")
    if not weakest:
        raise _errors.ToolError("error: pass --chapter <file> or --weakest", 2)
    config = settings()
    worst: tuple[float, str, str] | None = None
    for path in _config.chapter_files(include_cover=False):
        lines = _fsutil.read_lines(path)
        for title, block in chapter_blocks(lines):
            row = measure_chapter(title, block, config)
            score = sum(row[key] for key in GATED)
            if worst is None or score < worst[0]:
                worst = (score, path, title)
    if worst is None:
        raise _errors.ToolError("error: no chapters to measure", 2)
    return worst[1], worst[2]


def chapter_span(lines: list[str]) -> list[tuple[str, int, int]]:
    """(chapter title, start, end) for every level-1 heading, in reading order.

    A range rather than the block itself, because a caller that knows where a paragraph
    starts has to say which chapter owns that line: the line before a paragraph is usually
    blank, and a blank line is in every chapter of the file, so comparing text cannot tell
    two chapters apart.
    """
    headings = [row for row in _mdutil.heading_lines(lines) if row[1] == 1]
    spans: list[tuple[str, int, int]] = []
    for order, (start, _level, title) in enumerate(headings):
        end = headings[order + 1][0] if order + 1 < len(headings) else len(lines)
        spans.append((title, start, end))
    return spans


def chapter_blocks(lines: list[str]) -> list[tuple[str, list[str]]]:
    """(chapter title, its lines) split on level-1 headings, in reading order."""
    return [(title, lines[start:end]) for title, start, end in chapter_span(lines)]


def chapter_at(lines: list[str], line: int) -> tuple[str, list[str]]:
    """(title, lines) of the chapter a line belongs to; the whole file when it has no H1.

    A line past the last chapter (a section heading that ends the file) belongs to that
    last chapter, and front matter before the first H1 to the first; a file with no H1 is
    one chapter, so a caller measuring it keeps working instead of indexing an empty list.
    """
    chosen = ("", lines)
    for title, start, end in chapter_span(lines):
        chosen = (title, lines[start:end])
        if line < end:
            break
    return chosen


def chapter_block(lines: list[str], title: str) -> list[str]:
    """The lines of the chapter titled `title`; the whole file when no H1 matches.

    `chapter_target` hands out the title and the caller then holds the same file again:
    measuring and quoting have to land on the chapter that title names, not on the file.
    """
    for candidate, block in chapter_blocks(lines):
        if candidate == title:
            return block
    return lines


def section_target(lines: list[str], section: str) -> tuple[str, str, int, int] | None:
    """(owning chapter, heading title, start, end) of the section `section` names.

    The lookup is file-wide, and the owning chapter is the H1 above the heading: a file may
    hold several chapters, so a caller naming a section still needs the facts and the rates
    of one chapter. `None` when no heading matches — only the caller knows whether that is
    a usage error or an empty target.
    """
    wanted = (section or "").strip()
    if not wanted:
        return None
    for line, _level, title in _mdutil.heading_lines(lines):
        if wanted not in title:
            continue
        start, end = _mdutil.section_span(lines, title) or (len(lines), len(lines))
        chapter, _block = chapter_at(lines, line)
        return chapter, title, start, end
    return None


def measure_chapter(title: str, lines: list[str], config: dict) -> dict:
    mask = _mdutil.fence_mask(lines)
    headings = [row for row in _mdutil.heading_lines(lines) if row[1] in (2, 3)]

    # 1. every section opens with a sentence that carries a conclusion
    sections = summaries = 0
    for order, (start, _level, _title) in enumerate(headings):
        end = headings[order + 1][0] if order + 1 < len(headings) else len(lines)
        text = " ".join(
            raw.strip()
            for index, raw in enumerate(lines[start + 1 : end], start + 1)
            if not mask[index] and _prose_line(raw)
        )
        if not text:
            continue
        sections += 1
        summaries += 1 if _is_summary(_first_sentence(text), config) else 0

    # 2. an excerpt is explained by a prose line shortly after its closing fence
    ref_re = _mdutil.source_ref_re(tuple(_config.source_suffixes()))
    head_re = _mdutil.excerpt_head_re(tuple(_config.source_suffixes()))
    excerpts = explained = 0
    index = 0
    while index < len(lines):
        if not mask[index] or (index and mask[index - 1]):
            index += 1
            continue
        # an excerpt announces itself either above the fence (prose line with a
        # coordinate) or as the fence's first line (`// File:1-2`, or the method form
        # a case study uses, `// <path><suffix>:method`)
        above = any(ref_re.search(raw) for raw in lines[max(0, index - 4) : index])
        inside = _fence_announces_excerpt(lines, index, ref_re, head_re)
        header = above or inside
        cursor = index + 1
        while cursor < len(lines) and mask[cursor]:
            cursor += 1
        body = lines[index + 1 : cursor]
        if header and not _mdutil.draws_figure(body):
            # an ASCII diagram is not a code excerpt: it needs no explanation of the
            # code it does not contain, and counting it as one made every figure near a
            # coordinate look like an unexplained paste
            excerpts += 1
            window = lines[cursor : cursor + _num.as_int(config["explain_window"], 4)]
            if any(_prose_line(raw) and not raw.lstrip().startswith("**图") for raw in window):
                explained += 1
        index = max(cursor, index + 1)

    # 3. every figure is referred to by the prose
    figures = referenced = 0
    caption_re = _mdutil.figure_shapes()["caption"]
    for raw in lines:
        caption = caption_re.match(raw)  # one caption per line, not a document scan
        if not caption:
            continue
        figures += 1
        referenced += 1 if _figure_referenced(caption.group(1), lines) else 0

    # 4. a glossary term's first mention sits in the paragraph that defines it
    terms = _glossary_terms()
    seen = defined = 0
    for term in terms:
        paragraph = _first_paragraph_with(lines, term)
        if paragraph is None:
            continue
        seen += 1
        defined += 1 if any(marker in paragraph for marker in config["definition_markers"]) else 0
    # 5. paragraphs carry one topic: they rarely open with a bare pronoun
    paragraphs: list[str] = []
    buffer: list[str] = []
    for cursor, raw in enumerate(lines):
        stripped = raw.strip()
        if mask[cursor] or not stripped or stripped.startswith(("#", "|", "---")):
            if buffer:
                paragraphs.append("".join(buffer))
                buffer = []
            continue
        buffer.append(stripped)
    if buffer:
        paragraphs.append("".join(buffer))
    openers = tuple(config["vague_openers"])
    focused = sum(1 for paragraph in paragraphs if not paragraph.lstrip().startswith(openers))

    # 6. the chapter lead names what a reader must already know
    lead = " ".join(lines[:12])
    prerequisite = 1 if str(config["prerequisite_marker"]) in lead else 0

    return {
        "chapter": title,
        "sections": sections,
        "first_sentence_rate": _rate(summaries, sections),
        "excerpts": excerpts,
        "excerpt_explained_rate": _rate(explained, excerpts),
        "figures": figures,
        "figure_referenced_rate": _rate(referenced, figures),
        "terms": seen,
        "term_defined_rate": _rate(defined, seen),
        "paragraphs": len(paragraphs),
        "single_topic_rate": _rate(focused, len(paragraphs)),
        "prerequisite_rate": _rate(prerequisite, 1),
    }


def term_details(lines: list[str], config: dict) -> list[dict]:
    """Every glossary term this chapter meets, and whether its first paragraph defines it.

    The rate alone says something fell; this says which term and what its first paragraph
    reads like, which is what a rewrite needs. The first paragraph is the whole judgement:
    a term whose later paragraphs define it still counts as undefined, because a reader
    meets the first one.
    """
    markers = config["definition_markers"]
    out: list[dict] = []
    for term in _glossary_terms():
        paragraph = _first_paragraph_with(lines, term)
        if paragraph is None:
            continue
        out.append(
            {
                "term": term,
                "defined": any(marker in paragraph for marker in markers),
                "paragraph": paragraph[:120],
            }
        )
    return out


def _figure_referenced(figure_id: str, lines: list[str]) -> bool:
    """Whether the prose says `图 X-Y` anywhere (the caption itself does not count)."""
    needle = f"{_mdutil.figure_label()} {figure_id}"
    caption_re = _mdutil.figure_shapes()["caption"]
    return any(needle in raw for raw in lines if not caption_re.match(raw))


def _glossary_terms() -> list[str]:
    path = _config.glossary_path()
    if not os.path.isfile(path):
        return []
    return GLOSSARY_ENTRY_RE.findall(_fsutil.read_text(path))


def _first_paragraph_with(lines: list[str], term: str) -> str | None:
    mask = _mdutil.fence_mask(lines)
    paragraph: list[str] = []
    for cursor, raw in enumerate(lines):
        stripped = raw.strip()
        if mask[cursor] or not stripped or stripped.startswith(("#", "|", "---")):
            if term in "".join(paragraph):
                return "".join(paragraph)
            paragraph = []
            continue
        paragraph.append(stripped)
    joined = "".join(paragraph)
    return joined if term in joined else None


GATED = ("first_sentence_rate", "excerpt_explained_rate", "figure_referenced_rate")


def floors() -> dict[str, float]:
    """Book-level floors in percent; 0 means "report only" for that metric."""
    configured = _config.STYLE_POLICY.get("comprehension") or {}
    return {key: _num.as_float(configured.get(key) or 0) for key in GATED}


def summarise(rows: list[dict]) -> dict[str, float]:
    """Book-level rates, weighted by the thing each rate is a share of."""

    def share(ok_key: str, total_key: str) -> float:
        total = sum(_num.as_int(row.get(total_key) or 0) for row in rows)
        ok = sum(round(row[ok_key] / 100 * _num.as_int(row.get(total_key) or 0)) for row in rows)
        return _rate(ok, total)

    return {
        "first_sentence_rate": share("first_sentence_rate", "sections"),
        "excerpt_explained_rate": share("excerpt_explained_rate", "excerpts"),
        "figure_referenced_rate": share("figure_referenced_rate", "figures"),
        "term_defined_rate": share("term_defined_rate", "terms"),
        "single_topic_rate": share("single_topic_rate", "paragraphs"),
        "prerequisite_rate": share("prerequisite_rate", "sections"),
    }


def baseline_path() -> str:
    """Where the recorded per-chapter rates live (resolved per call, per edition)."""
    return _baseline.path_for(BASELINE_NAME)


def save_baseline(rows: list[dict]) -> str:
    """Record the per-chapter rates (the ratchet); returns the file written."""
    return _baseline.save_at(
        baseline_path(),
        {"chapters": {row["chapter"]: {key: row[key] for key, _label in METRICS} for row in rows}},
        note="Recorded reader-side rates. The ratchet only rises.",
        gate=BASELINE_NAME,
        kind="records",
        keyed_by="chapter",
    )


def recorded() -> dict[str, dict[str, float]]:
    payload = _baseline.load_raw(BASELINE_NAME)
    return {str(name): dict(rates) for name, rates in (payload.get("chapters") or {}).items()}


def problems(rows: list[dict], limits: dict[str, float] | None = None) -> list[str]:
    """Book-level floors and the per-chapter ratchet: what got worse, and where."""
    limits = floors() if limits is None else limits
    book = summarise(rows)
    out: list[str] = []
    for key, label in METRICS:
        floor = limits.get(key, 0)
        if not floor:
            continue
        if book[key] < floor:
            out.append(f"全书{label} {book[key]:.1f}% < 下限 {floor:.1f}%")
    known = recorded()
    for row in rows:
        previous = known.get(row["chapter"]) or {}
        for key, label in METRICS:
            if key not in previous:
                continue
            if row[key] + 0.05 < _num.as_float(previous[key]):
                out.append(
                    f"{row['chapter']}：{label} {row[key]:.1f}% "
                    f"< 记录值 {_num.as_float(previous[key]):.1f}%"
                )
    return out


def obstacles(metrics: dict) -> list[tuple[str, float]]:
    """The three weakest rates of one chapter, weakest first."""
    return sorted(((label, metrics[key]) for key, label in METRICS), key=lambda item: item[1])[:3]
