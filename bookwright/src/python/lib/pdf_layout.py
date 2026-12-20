#!/usr/bin/env python3
"""Typography measured from a PDF: body size, leading, column, density.

A page count says a book got longer; it does not say whether the type got smaller. The
numbers here answer that, and each one is producer-independent:

  * font size — normalised by the text matrix, because Chromium writes a 0.1 base
    transform plus a 10x restore, so the raw `/Tf` operand is not a point size;
  * line pitch — the distance between consecutive baselines, in points, read in the
    same space as the size: a producer may push the page scale into `/cm` instead of
    baking it into the text matrix, and a pitch measured in the text's own space then
    pairs with a size measured in device space — two spaces, two units, a ratio that
    means nothing;
  * lines per page and characters per line — geometry and text only;
  * text width is reported for reference, never as a criterion: text split into several
    runs can only be estimated from its start positions.

`render/pdf_metrics.py` renders and compares these; `lib/metrics.py` puts the same
numbers next to the rest of a build. Two readers of one rule, so the rule lives here.
"""

from __future__ import annotations

import bisect
import os
import statistics
from collections import Counter

from pypdf import PdfReader

SAMPLE_PAGES = 80
# a gap outside this range is not leading: it is a margin, a figure, or a page break
MIN_GAP_PT = 4
MAX_GAP_PT = 40


def sample(reader: PdfReader, first: int = 40) -> list:
    """Pages to measure: evenly reachable past the front matter, never all of them."""
    pages = reader.pages
    if len(pages) <= SAMPLE_PAGES:
        return list(pages)
    start = min(first, len(pages) - SAMPLE_PAGES)
    return list(pages[start : start + SAMPLE_PAGES])


def is_mono_font(font_dict) -> bool:
    """True when the font is a monospace face (listings, not running text)."""
    try:
        name = str((font_dict or {}).get("/BaseFont") or "")
    except Exception:
        return False
    return "Mono" in name or "Courier" in name


def _page_runs(page) -> dict:
    """One page's glyph runs, split into "everything" and "running text vs listing"."""
    state: dict = {
        "sizes": Counter(),
        "ys": set(),
        "xs": [],
        "prose_ys": set(),
        "prose_sizes": Counter(),
        "prose_chars": 0,
        "prose_runs": [],
        "code_ys": set(),
        "code_sizes": Counter(),
        "code_runs": [],
    }

    def visit(text, cm, tm, font_dict, font_size, state=state):
        if not text.strip():
            return
        scale = abs(cm[0] or 1) * abs(tm[0] or 1)
        size = round(font_size * scale, 1)
        # the baseline in the same space as `size`: the text matrix carries the origin
        # and the CTM carries the page scale, so only their product is a point on the
        # paper. Chromium splits the two (0.579 base scale, text matrix in scaled
        # units); ghostscript normalises them into the text matrix. Reading `tm[5]`
        # alone inflated every gap by 1/0.579 in the first case and by 1.0 in the
        # second, which is a producer-dependent criterion, not a typographic one.
        if not (cm[1] or cm[3]):  # a collapsed matrix puts every run on one baseline
            return
        baseline = round(tm[4] * cm[1] + tm[5] * cm[3] + cm[5], 1)
        state["sizes"][size] += len(text)
        state["ys"].add(baseline)
        start_x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
        advance = len(text) * font_size * abs(tm[0] or 1) * abs(cm[0] or 1)
        state["xs"].append(start_x + advance)
        # the printed body size only governs running text: a listing is sized by its
        # column width, so its leading must not decide the prose judgement
        if is_mono_font(font_dict):
            state["code_runs"].append((baseline, size, len(text)))
        else:
            state["prose_ys"].add(baseline)
            state["prose_sizes"][size] += len(text)
            state["prose_chars"] += len(text)
            end_x = start_x + advance
            state["prose_runs"].append((baseline, start_x, end_x, size, text))

    try:
        page.extract_text(visitor_text=visit)
    except Exception:  # a page whose text cannot be read contributes no glyph runs
        state["ys"].add(0.0)
    # A code setting (leading) is judged on listing rows, not on inline `code` spans:
    # an inline run shares its line with prose and takes the prose font size, which
    # would otherwise become the "top code size" and turn a healthy 1.23 listing
    # leading into a false 0.77 ratio.
    prose = sorted(state["prose_ys"])
    for baseline, size, chars in state.pop("code_runs"):
        at = bisect.bisect_left(prose, baseline)
        near = prose[max(0, at - 1) : at + 1]
        if any(abs(baseline - other) <= SAME_LINE_PT for other in near):
            continue
        state["code_ys"].add(baseline)
        state["code_sizes"][size] += chars
    return state


def _page_text(page) -> str:
    """A page's text, or nothing when the page cannot be read."""
    try:
        return page.extract_text() or ""
    except Exception:  # a damaged content stream is a measurement, not a failure
        return ""


# One visual line can carry several runs whose baselines differ by a fraction of a
# point (a superscript, a CJK span set on a slightly different origin). Counting them as
# separate rows inflated "lines per page" past what 12pt type can physically fit on A4
# (62 rows at 16pt pitch is 1019pt of text on an 842pt sheet). Rows within this distance
# are one line.
SAME_LINE_PT = 1.0


def _rows(ys: set[float]) -> list[float]:
    """Distinct baselines, nearest-first, with near-duplicates of one line collapsed."""
    rows: list[float] = []
    for y in sorted(ys, reverse=True):
        if not rows or rows[-1] - y > SAME_LINE_PT:
            rows.append(y)
    return rows


def _gaps(ordered: list[float]) -> list[float]:
    """Baseline-to-baseline distances that are leading rather than layout."""
    return [
        ordered[i - 1] - ordered[i]
        for i in range(1, len(ordered))
        if MIN_GAP_PT < ordered[i - 1] - ordered[i] < MAX_GAP_PT
    ]


def _top(counter: Counter) -> float:
    """The most used value; 0 when nothing was measured."""
    return counter.most_common(1)[0][0] if counter else 0.0


def _ratio(gaps: list[float], size: float) -> float:
    return round(statistics.median(gaps) / size, 3) if gaps and size else 0.0


TERMINAL_PUNCTUATION = ("。", "！", "？", ".", "!", "?", "；", ";", "：", ":")


def _prose_rows(runs: list[tuple]) -> list[dict]:
    """Group runs into visual prose rows with geometry and text."""
    ordered = sorted(runs, key=lambda run: -run[0])
    rows: list[dict] = []
    for baseline, start_x, end_x, size, text in ordered:
        if rows and abs(rows[-1]["y"] - baseline) <= SAME_LINE_PT:
            row = rows[-1]
            row["runs"].append((start_x, end_x, size, text))
            continue
        rows.append(
            {
                "y": baseline,
                "runs": [(start_x, end_x, size, text)],
            }
        )
    out: list[dict] = []
    for row in rows:
        runs_sorted = sorted(row["runs"])
        sizes = Counter()
        for _x0, _x1, size, text in runs_sorted:
            sizes[size] += len(text)
        size = _top(sizes) or 0.0
        gaps = [
            runs_sorted[index][0] - runs_sorted[index - 1][1]
            for index in range(1, len(runs_sorted))
        ]
        # A table row has runs in several columns separated by a wide gap; a paragraph
        # line may be split into many runs (markup, CJK spans) but never across columns.
        multi_column = any(gap > 2.5 * max(size, 1.0) for gap in gaps)
        text = "".join(item[3] for item in runs_sorted).strip()
        out.append(
            {
                "y": row["y"],
                "x": runs_sorted[0][0],
                "size": size,
                "multi": multi_column,
                "text": text,
            }
        )
    return out


def _prose_gaps(rows: list[dict], body: float) -> list[float]:
    """Baseline gaps within wrapped running text, never table or block margins."""
    gaps: list[float] = []
    for previous, current in zip(rows, rows[1:], strict=False):
        gap = previous["y"] - current["y"]
        if not MIN_GAP_PT < gap < MAX_GAP_PT:
            continue
        if previous["multi"] or current["multi"]:
            continue
        if abs(previous["size"] - body) > 0.1 or abs(current["size"] - body) > 0.1:
            continue
        if abs(previous["x"] - current["x"]) > 2.0:
            continue
        if previous["text"].endswith(TERMINAL_PUNCTUATION):
            continue
        gaps.append(gap)
    return gaps


def measure(path: str) -> dict:
    """Layout metrics for one PDF; empty dict when the file cannot be read."""
    reader = PdfReader(path)
    pages = sample(reader)
    runs = [_page_runs(page) for page in pages]

    sizes: Counter = Counter()
    prose_sizes: Counter = Counter()
    code_sizes: Counter = Counter()
    pitches: list[float] = []
    prose_pitches_by_page: list[list[dict]] = []
    code_pitches: list[float] = []
    baselines: list[int] = []
    prose_baselines: list[int] = []
    widths: list[float] = []
    prose_chars = 0
    for page_run in runs:
        sizes.update(page_run["sizes"])
        prose_sizes.update(page_run["prose_sizes"])
        code_sizes.update(page_run["code_sizes"])
        prose_chars += page_run["prose_chars"]
        baseline_rows = _rows(page_run["ys"])
        baselines.append(len(baseline_rows))
        pitches.extend(_gaps(baseline_rows))
        prose_rows = _prose_rows(page_run["prose_runs"])
        prose_baselines.append(len(prose_rows))
        prose_pitches_by_page.append(prose_rows)
        code_pitches.extend(_gaps(_rows(page_run["code_ys"])))
        if page_run["xs"]:
            widths.append(max(page_run["xs"]) - min(page_run["xs"]))

    total = sum(sizes.values()) or 1
    # the sample decides the density: reading all 900+ pages for one average cost 14 of
    # the 17 seconds `verify_pdf` spent, and the answer did not change
    sample_chars = sum(len(_page_text(page)) for page in pages)
    body = _top(sizes)
    prose_body = _top(prose_sizes)
    prose_pitches = [gap for rows in prose_pitches_by_page for gap in _prose_gaps(rows, prose_body)]
    prose_line_count = sum(prose_baselines)
    return {
        "path": path,
        "pages": len(reader.pages),
        # the denominator of every per-page figure below: the counters are drawn from
        # `sample()`, so a rate over the whole document would be wrong
        "sampled_pages": len(pages),
        "mb": os.path.getsize(path) / (1024 * 1024),
        "chars_per_page": round(sample_chars / len(pages)) if pages else 0,
        "body_pt": body,
        "heading_pt": max(sizes) if sizes else 0.0,
        "body_share": round(sizes.get(body, 0) * 100 / total),
        "lines_per_page": round(statistics.median(baselines)) if baselines else 0,
        # what the adaptive print step solves against: how many characters a line
        # actually holds (moves when the font changes) and the set leading ratio
        "chars_per_line": round(sample_chars / max(1, sum(baselines)))
        if baselines and pages
        else 0,
        "pitch_ratio": _ratio(pitches, body),
        # running text only: what a change to the printed body size actually moves
        "prose_body_pt": prose_body,
        "prose_chars_per_line": round(prose_chars / max(1, prose_line_count))
        if prose_line_count and prose_chars
        else 0,
        "prose_pitch_ratio": _ratio(prose_pitches, prose_body),
        "code_pitch_ratio": _ratio(code_pitches, _top(code_sizes)),
        # how many gaps the two ratios were drawn from: a ratio over three gaps is
        # noise, and a reader of this dict must be able to tell before judging it
        "prose_lines": len(prose_pitches),
        "code_lines": len(code_pitches),
        "pitch_pt": round(statistics.median(pitches), 1) if pitches else 0.0,
        "text_width_pt": round(statistics.median(widths), 1) if widths else 0.0,
    }
