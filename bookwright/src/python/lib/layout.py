#!/usr/bin/env python3
"""Layout parameters as one validated object.

Density used to be a scatter of literals: a margin here, a font size there, a
spacing multiplier read straight out of the thresholds dictionary. That made the
renderer depend on the shape of the config, and a typo turned into a silently
different book. This module is the single place where the numbers are read,
coerced, range-checked and handed to the CSS layer.

All vertical spacing is expressed in `em` and multiplied by one scale: the rhythm
follows the type size automatically, and a calibration run only ever moves
`spacing_scale`.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, fields
from typing import Any

from lib import _mdutil

# key in `[toolchain]` -> default, so a missing key is a default rather than a crash
LAYOUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_defaults", "layout.json")
# the `[toolchain]` key that names a profile; the other profile keys are fields of `Layout`,
# this one only selects the table they fall back to
PROFILE_KEY = "layout_profile"


def _load_layout() -> tuple[dict[str, dict], str, dict]:
    """The packaged profiles, the profile an unset `layout_profile` means, and the
    print-only knobs.

    The file ships with the package, so a missing or malformed one is a broken install,
    not a book's mistake: it is raised here, at import, with the path in the message.
    """
    try:
        with open(LAYOUT_FILE, encoding="utf-8") as fh:
            data = json.load(fh)
        return data["profiles"], data["default_profile"], data["print"]
    except (OSError, KeyError, ValueError) as exc:
        raise RuntimeError(f"版式数据不可用：{LAYOUT_FILE}（{exc}）") from exc


PROFILES, DEFAULT_PROFILE, PRINT_DEFAULTS = _load_layout()

# The print-only keys that are also `Layout` fields: they are not per profile, so their
# packaged default is the `print` block's single row rather than one copy per profile
# that could drift. The rest of the `print` block is read through `print_knob`.
PRINT_ONLY_KEYS = ("layout_print_code_min_px",)

# key in `[toolchain]` -> default, so a missing key is a default rather than a crash; the
# values are the default profile plus the print-only fields, so a book that names none
# renders today's layout
DEFAULTS = dict(PROFILES[DEFAULT_PROFILE])
DEFAULTS.update({key: PRINT_DEFAULTS[key] for key in PRINT_ONLY_KEYS})

# Every `[toolchain]` key a book may write, straight from the file and in its order: the
# config registry derives its `layout_*` rows from this tuple, so a key added to
# `layout.json` is registered without a second list to keep in step.
KEYS = (PROFILE_KEY, *DEFAULTS, *[key for key in PRINT_DEFAULTS if key not in DEFAULTS])


def print_knob(mapping, key: str):
    """One print-only knob: the book's value, else the packaged default in `layout.json`.

    The defaults live in the same file as the profile keys so a knob cannot be
    documented in one place and defaulted in another; an explicit value is returned as
    written, including `0`.
    """
    raw = (mapping or {}).get(key)
    return PRINT_DEFAULTS[key] if raw is None or raw == "" else raw


def _resolve_profile(mapping: dict) -> tuple[dict, list[str]]:
    """The profile a book's `[toolchain]` names, or the default one with a problem.

    An unknown name is reported rather than silently treated as the default: a book that
    asked for `compact` and got `reading` renders a different book, and the only place a
    reader could notice is a page count nobody can explain.
    """
    name = mapping.get(PROFILE_KEY, DEFAULT_PROFILE)
    text = str(name).strip() if name is not None else ""
    if text in PROFILES:
        return PROFILES[text], []
    known = "、".join(sorted(PROFILES))
    return PROFILES[DEFAULT_PROFILE], [
        f"{PROFILE_KEY} = {name!r} 不是已知版式档位（可选 {known}），使用默认档位 {DEFAULT_PROFILE}"
    ]


# field name -> the thresholds key it is read from
_FIELD_KEYS = {name[len("layout_") :]: name for name in DEFAULTS}

# field -> (minimum, maximum); anything outside is a configuration error, not a
# silently different page count
RANGES = {
    "body_px": (0, 24),  # 0 means 'derive it'
    "body_min_ratio": (0.5, 1.0),
    "chars_per_line": (20, 80),
    "chars_per_line_min": (10, 60),
    "chars_per_line_max": (20, 90),
    "lead_ratio": (0.05, 0.6),
    "code_min_ratio": (0.3, 1.0),
    "print_cells": (30.0, 120.0),
    "epub_line_height": (1.0, 2.4),
    "code_px": (5, 18),
    "code_line_height": (0, 2.4),  # 0 means 'derive it'
    "column_px": (0, 1600),  # 0 = derive it
    "spacing_scale": (0.3, 2.0),
    "para_gap_em": (0.0, 3.0),
    "heading_gap_before_em": (0.0, 4.0),
    "heading_gap_after_em": (0.0, 2.0),
    "list_gap_em": (0.0, 2.0),
    "table_gap_em": (0.0, 3.0),
    "epub_code_em": (0.4, 1.2),
    "print_mono_advance": (0.3, 1.2),
    "print_code_min_px": (4, 14),
    "print_wrap": (0, 1),
    "print_margin_min_mm": (5.0, 40.0),
    "print_chars_per_line": (10, 40),
    "prose_line_height": (1.0, 2.4),
}

# sheet sizes in millimetres; an unknown name falls back to A4 rather than guessing
PAGE_SIZES_MM = {
    "A3": (297.0, 420.0),
    "A4": (210.0, 297.0),
    "A5": (148.0, 210.0),
    "B4": (250.0, 353.0),
    "B5": (176.0, 250.0),
    "LETTER": (215.9, 279.4),
    "LEGAL": (215.9, 355.6),
}
PX_PER_MM = 96 / 25.4
PT_PER_MM = 72 / 25.4
_UNIT_MM = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72, "px": 25.4 / 96}


def _mm(token: str) -> float:
    """One CSS length in millimetres; a bare number is millimetres."""
    text = str(token).strip().lower()
    for unit, factor in _UNIT_MM.items():
        if text.endswith(unit):
            return float(text[: -len(unit)]) * factor
    return float(text)


@dataclass(frozen=True)
class TypeScale:
    """How text is sized, in units both formats can use.

    PDF and EPUB disagree about almost everything, but not about the type: the
    ratio between body and code, the heading ladder, the rhythm between blocks.
    Those live here, expressed in `em` — the one unit that means the same thing on
    a page and in a reflowable column. Anything in pixels belongs to
    `PageGeometry`; a fixed pixel size in an EPUB stops the reader from enlarging
    the text, which is the whole point of the format.
    """

    body_em: float = 1.0
    code_em: float = DEFAULTS["layout_epub_code_em"]
    code_line_height: float = 1.0 + DEFAULTS["layout_lead_ratio"]
    heading_em: tuple[float, ...] = (1.6, 1.3, 1.1, 1.0)
    body_line_height: float = DEFAULTS["layout_epub_line_height"]
    code_block_line_height: float = 1.35
    spacing_scale: float = 1.0
    para_gap_em: float = 0.8
    heading_gap_before_em: float = 1.5
    heading_gap_after_em: float = 0.5
    list_gap_em: float = 0.5
    table_gap_em: float = 1.0

    @classmethod
    def from_layout(cls, layout: Layout) -> TypeScale:
        """Derive the shared scale from one validated layout."""
        return cls(
            body_em=1.0,
            body_line_height=round(float(layout.epub_line_height), 3),
            code_em=round(float(layout.epub_code_em), 4),
            code_line_height=layout.code_line_height_value(),
            spacing_scale=layout.spacing_scale,
            para_gap_em=layout.para_gap_em,
            heading_gap_before_em=layout.heading_gap_before_em,
            heading_gap_after_em=layout.heading_gap_after_em,
            list_gap_em=layout.list_gap_em,
            table_gap_em=layout.table_gap_em,
        )

    @staticmethod
    def _em(value: float) -> str:
        """Format a multiple without a trailing `.0`: `1em`, not `1.0em`."""
        text = f"{round(float(value), 3)}"
        return (text[:-2] if text.endswith(".0") else text) + "em"

    def gap(self, name: str) -> str:
        """One vertical gap, scaled and formatted in em."""
        return self._em(float(getattr(self, name)) * self.spacing_scale)

    def css_substitutions(self) -> dict[str, str]:
        """Replacement pairs for the EPUB stylesheet, all in relative units."""
        subs = {
            "body { line-height: 1.55;": f"body {{ line-height: {self.body_line_height};",
            "font-size: 1.6em;": f"font-size: {self._em(self.heading_em[0])};",
            "font-size: 1.3em;": f"font-size: {self._em(self.heading_em[1])};",
            "font-size: 1.1em;": f"font-size: {self._em(self.heading_em[2])};",
            "font-size: 0.85em;": f"font-size: {self._em(self.code_em)};",
            "h4 { font-size: 1em;": f"h4 {{ font-size: {self._em(self.heading_em[3])};",
            "line-height: 1.35;": f"line-height: {self.code_block_line_height};",
            "margin: 1em 0;": f"margin: {self.gap('table_gap_em')} 0;",
        }
        return subs

    def apply(self, css: str) -> str:
        """Substitute the shared scale into an EPUB stylesheet."""
        for literal, replacement in self.css_substitutions().items():
            css = css.replace(literal, replacement)
        return css

    def describe(self) -> str:
        return (
            f"type: body={self.body_em}em, code={self.code_em}em, "
            f"headings={'/'.join(str(x) for x in self.heading_em)}em, "
            f"spacing_scale={self.spacing_scale}"
        )


@dataclass(frozen=True)
class PageGeometry:
    """What only a fixed page can have: a sheet, margins, a column, pixels.

    An EPUB has none of this — the reader owns the viewport — so keeping these
    fields here rather than in `TypeScale` is what stops paged values from leaking
    into the reflowable output.
    """

    page_size: str
    page_margin: str
    column_px: int
    body_px: int
    body_line_height: float
    code_px: int
    code_line_height: float


@dataclass(frozen=True)
class Layout:
    """Every dimension that decides density, in one immutable object."""

    page_size: str = DEFAULTS["layout_page_size"]
    page_margin: str = DEFAULTS["layout_page_margin"]
    body_px: int = DEFAULTS["layout_body_px"]
    body_min_ratio: float = DEFAULTS["layout_body_min_ratio"]
    body_min_px: int = DEFAULTS["layout_body_min_px"]
    body_max_px: int = DEFAULTS["layout_body_max_px"]
    code_px: int = DEFAULTS["layout_code_px"]
    code_line_height: float = DEFAULTS["layout_code_line_height"]
    column_px: int = DEFAULTS["layout_column_px"]
    spacing_scale: float = DEFAULTS["layout_spacing_scale"]
    para_gap_em: float = DEFAULTS["layout_para_gap_em"]
    heading_gap_before_em: float = DEFAULTS["layout_heading_gap_before_em"]
    heading_gap_after_em: float = DEFAULTS["layout_heading_gap_after_em"]
    list_gap_em: float = DEFAULTS["layout_list_gap_em"]
    table_gap_em: float = DEFAULTS["layout_table_gap_em"]
    # the EPUB column is narrower and the reader may zoom; its code size is
    # tuned separately from the page's px ratio, so it is a key of its own
    epub_code_em: float = DEFAULTS["layout_epub_code_em"]
    chars_per_line: int = DEFAULTS["layout_chars_per_line"]
    lead_ratio: float = DEFAULTS["layout_lead_ratio"]
    code_min_ratio: float = DEFAULTS["layout_code_min_ratio"]
    print_cells: float = DEFAULTS["layout_print_cells"]
    # the reflowable column sets its own leading: a reader may zoom, and the
    # page's 1 + lead_ratio would look cramped there
    epub_line_height: float = DEFAULTS["layout_epub_line_height"]
    # width of one monospace character in em, for fitting a printed code column
    print_mono_advance: float = DEFAULTS["layout_print_mono_advance"]
    print_code_min_px: int = DEFAULTS["layout_print_code_min_px"]
    # wrap instead of shrinking: one diagram row becomes several text rows
    print_wrap: int = DEFAULTS["layout_print_wrap"]
    print_margin_min_mm: float = DEFAULTS["layout_print_margin_min_mm"]
    print_chars_per_line: int = DEFAULTS["layout_print_chars_per_line"]
    prose_line_height: float = DEFAULTS["layout_prose_line_height"]
    chars_per_line_min: int = DEFAULTS["layout_chars_per_line_min"]
    chars_per_line_max: int = DEFAULTS["layout_chars_per_line_max"]

    @classmethod
    def from_mapping(cls, mapping) -> tuple[Layout, list[str]]:
        """Build from `[toolchain]`, collecting problems instead of raising.

        A bad value keeps its default and is reported: the build continues with a
        known-good layout and the operator sees exactly which key is wrong, rather
        than a page count nobody can explain.
        """
        profile, problems = _resolve_profile(mapping or {})
        values: dict[str, Any] = {}
        for name, key in _FIELD_KEYS.items():
            # a print-only field has no profile row: its packaged default is the
            # `print` block's, and the book's value overrides it all the same
            raw = (mapping or {}).get(key, profile.get(key, DEFAULTS[key]))
            default = DEFAULTS[key]
            if isinstance(default, str):
                text = str(raw).strip() if raw is not None else ""
                if not text:
                    problems.append(f"{key} 为空，使用默认值 {default!r}")
                    text = default
                values[name] = text
                continue
            try:
                number = float(raw)
            except (TypeError, ValueError):
                problems.append(f"{key} 不是数字（{raw!r}），使用默认值 {default}")
                number = float(default)
            low, high = RANGES.get(name, (None, None))
            if low is not None and not low <= number <= high:
                problems.append(f"{key} = {number} 超出 [{low}, {high}]，使用默认值 {default}")
                number = float(default)
            values[name] = number if isinstance(default, float) else int(round(number))
        return cls(**values), problems

    def gap(self, name: str) -> str:
        """One vertical gap, scaled by `spacing_scale`, formatted in em."""
        base = float(getattr(self, name))
        return f"{round(base * self.spacing_scale, 3)}em"

    def css_substitutions(self) -> dict[str, str]:
        """Literal in the stylesheet -> replacement, so the CSS stays declarative."""
        return {
            "  @page { size: A4; margin: 24mm 20mm; }": f"  @page {{ size: {self.page_size}; margin: {self.page_margin}; }}",
            "flex: 1; max-width: 960px;": f"flex: 1; max-width: {self.column()}px;",
            "body {\n    font-size: 16px;": f"body {{\n    font-size: {self.body_size_px()}px;",
            "  pre { font-size: 10px; }": f"  pre {{ font-size: {self.code_px}px; line-height: {self.code_line_height}; }}",
            "p { margin: 0.8em 0; text-align: justify; }": f"p {{ margin: {self.gap('para_gap_em')} 0; text-align: justify; }}",
            "margin-top: 1.5em; margin-bottom: 0.5em; font-family:": f"margin-top: {self.gap('heading_gap_before_em')}; "
            f"margin-bottom: {self.gap('heading_gap_after_em')}; font-family:",
            "ul, ol { margin: 0.5em 0; padding-left: 2em; }": f"ul, ol {{ margin: {self.gap('list_gap_em')} 0; padding-left: 2em; }}",
            "table { border-collapse: collapse; width: 100%; margin: 1em 0; }": f"table {{ border-collapse: collapse; width: 100%; margin: {self.gap('table_gap_em')} 0; }}",
        }

    def apply(self, css: str) -> str:
        """Substitute every configured dimension into a stylesheet."""
        for literal, replacement in self.css_substitutions().items():
            css = css.replace(literal, replacement)
        return css

    def page_size_mm(self) -> tuple[float, float]:
        """The sheet in millimetres, by name or as `WxH` lengths."""
        key = str(self.page_size).strip().upper()
        if key in PAGE_SIZES_MM:
            return PAGE_SIZES_MM[key]
        parts = [p for p in re.split(r"[xX×\s]+", key) if p]
        if len(parts) == 2:
            try:
                return _mm(parts[0]), _mm(parts[1])
            except ValueError:
                # a size the sheet cannot parse is not a size; the A4 default below wins
                return PAGE_SIZES_MM["A4"]
        return PAGE_SIZES_MM["A4"]

    def printable_width_px(self) -> float:
        """What the sheet leaves for text, in CSS pixels.

        A column wider than this prints outside the margins, and a column that only
        fits because the renderer clips the overflow loses the end of every long
        line. Both are the same defect, so the printable width is the budget every
        printed column is measured against. On a derived layout the horizontal margin
        is what the column does not use, so this is the column.
        """
        _top_bottom, horizontal = self.print_margins_mm()
        return max(0.0, (self.page_size_mm()[0] - 2 * horizontal) * PX_PER_MM)

    def print_margins_mm(self) -> tuple[float, float]:
        """Vertical and horizontal margin for paper, in millimetres.

        The horizontal margin is what the column does not use, never less than the
        configured floor: the reading measure decides how wide the text is, and the
        sheet then has to carry it. A column that does not fit at the floor is
        clipped by `print_column` instead of eating into the edge.
        """
        tokens = [t for t in re.split(r"\s+", str(self.page_margin).strip()) if t]
        try:
            vertical = _mm(tokens[0]) if tokens else 0.0
        except ValueError:
            vertical = 0.0
        requested = self.column() / PX_PER_MM
        horizontal = max(float(self.print_margin_min_mm), (self.page_size_mm()[0] - requested) / 2)
        return vertical, round(horizontal, 2)

    def print_page_margin(self) -> str:
        """The `@page` margin for paper, as a CSS shorthand."""
        vertical, horizontal = self.print_margins_mm()
        return f"{round(vertical, 2)}mm {horizontal}mm"

    def column(self) -> int:
        """The column, in CSS pixels — the same rule on screen and on paper.

        A line holds a fixed number of `em`, so the column is the reading measure
        times the type size. `em` is the one unit that means the same thing in another
        font, on another OS and in another book: 40em is 40 CJK characters and about
        80 Latin ones, whichever face is installed. `layout_column_px` still overrides
        it for a screen that wants a fixed width.
        """
        if self.column_px:
            return int(self.column_px)
        return max(1, int(round(self.chars_per_line * self.body_size_px())))

    def print_column(self) -> int:
        """The printed column: the same measure, clipped to the sheet at the margin floor.

        The literal this replaces was the viewport minus its padding (794 minus a bit
        = 760px, leaving 4.5mm of paper margin), so the column was never derived from
        anything and the text sat in the margin.
        """
        requested = self.column() / PX_PER_MM
        floor = float(self.print_margin_min_mm)
        horizontal = max(floor, (self.page_size_mm()[0] - requested) / 2)
        available = (self.page_size_mm()[0] - 2 * horizontal) * PX_PER_MM
        return max(1, int(min(self.column(), round(available))))

    def measure_em(self) -> float:
        """`em` per printed line: the reading measure, measured rather than assumed."""
        return round(self.print_column() / max(1, self.body_size_px()), 2)

    def measure_problems(self) -> list[str]:
        """The reading measure and the sheet, judged by one book-free invariant.

        `chars_per_line_min <= column / body <= chars_per_line_max`: a line too long
        tires the eye and a line too short breaks the rhythm, and both are properties
        of the text, not of the page it lands on. The second half is the sheet: the
        column must still fit what the margins leave, or the print clips it.
        """
        problems: list[str] = []
        band = f"[{self.chars_per_line_min}, {self.chars_per_line_max}]"
        if not self.chars_per_line_min <= self.chars_per_line <= self.chars_per_line_max:
            problems.append(f"阅读度量 {self.chars_per_line}em 超出阅读区间 {band}")
        measure = self.measure_em()
        if not self.chars_per_line_min <= measure <= self.chars_per_line_max:
            problems.append(f"实际每行 {measure:g}em 超出阅读区间 {band}")

        printable = self.printable_width_px()
        if self.column() > printable + 1:
            problems.append(
                f"栏宽 {self.column()}px 超出这张纸的可印宽度 "
                f"{printable:.0f}px（左右各 {self.print_margins_mm()[1]:g}mm，"
                f"实际落到 {self.print_column()}px）"
            )
        return problems

    def _print_fit_px(self, columns: int) -> float:
        """Code size at which `columns` characters exactly fill the printable width."""
        return self.printable_width_px() / max(1, int(columns)) / max(0.1, self.print_mono_advance)

    def print_code_px(self, columns: int) -> float:
        """Largest code type that keeps `columns` characters inside the sheet.

        Capped by the screen size: printing code larger than the screen edition was
        never the intent, and the cap keeps this a pure fit calculation. Fitting the
        column wins here — a size that overflows is clipped — and `print_wraps()`
        decides the case where fitting would make the listing unreadable.
        """
        return round(
            max(
                float(self.print_code_min_px), min(float(self.code_px), self._print_fit_px(columns))
            ),
            2,
        )

    def print_block_fit(self, cells: float, size_px: float, box_px: float = 0.0) -> float | None:
        """The print size that brings a block of `cells` cells inside the column.

        `size_px` is what the block prints at when it fits — the code size for a listing,
        the body size for a table — and `None` means it already fits: only the blocks that
        would otherwise overflow are shrunk, so a book whose widest block fits prints at
        one size throughout. `box_px` is width the block spends whatever its type size —
        a table charges one cell's padding and border per column — and it is subtracted
        from the column rather than scaled by the size, because the stylesheet sets it in
        pixels.

        A block wider than the printed column used to make Chromium scale the whole
        rendered part, and a part is a chapter: one wide listing printed its chapter's
        prose smaller than the chapter next door. The block gives instead, by the same
        arithmetic the column itself is built from — `cells * advance * size + box <=
        column` — and never below `print_code_min_px`: a fit under the floor is the floor,
        and `print_fit_overflows` is what says the block still does not fit at it.
        """
        return self.print_fit_for_em(float(cells) * self._print_advance(), size_px, box_px)

    def print_fit_for_text(self, text: str, size_px: float, box_px: float = 0.0) -> float | None:
        """The print size at which `text` fits the column, or `None` if it already does.

        The measure here is the text itself, not the cell count derived from it. A
        listing is charged per glyph because the mono face does not draw what a diagram
        is drawn with: a box-drawing glyph, an arrow or an ideograph comes from the
        fallback face at about one em, so charging it `0.6em` computes a block at 60% of
        the width paper shows, and the block never gets the size that would have fitted.
        """
        return self.print_fit_for_em(self.print_text_em(text), size_px, box_px)

    def print_text_fit_overflows(self, text: str, size_px: float, box_px: float = 0.0) -> bool:
        """Whether `text` is still wider than the column at the readable floor.

        A table row is not judged as one line: it breaks at its cell dividers and inside a
        cell (`render/html_shell.py` prints cells with `overflow-wrap: anywhere`), so what
        can still leave the column is one run — an identifier or a path. A table takes no
        print fit either, so the question for it is whether that run fits at the size the
        table prints at, not at the floor the fit could shrink to. Everything else — a
        listing, a drawing — is measured line for line, because a listing is printed as it
        was written.
        """
        if _mdutil.table_row(text):
            run = self.print_text_em(_mdutil.widest_run(text))
            return self.print_fit_for_em(run, size_px, box_px) is not None
        return self.print_fit_overflows(self.print_text_em(text), size_px, box_px)

    def print_text_em(self, text: str) -> float:
        """The widest line's width in em of its face.

        One em per wide glyph (box drawing, arrow, block, ideograph) and
        `print_mono_advance` per ASCII one; the classification is `_mdutil`'s, so the
        renderer and the overflow judge charge a diagram by one rule. A tab is not one
        narrow glyph on paper: without an explicit `tab-size` the browser advances to the
        next eight-space stop, so charging it as `\t` under-measured code listings and
        let a whole chapter scale. Each line is measured separately; a multiline block is
        as wide as its widest line, never the sum of its lines.
        """
        widest = 0.0
        for line in text.split("\n"):
            wide, narrow = _mdutil.print_width_counts(line.replace("\t", " " * 8))
            widest = max(widest, float(wide) + narrow * self._print_advance())
        return widest

    def print_fit_for_em(self, em: float, size_px: float, box_px: float = 0.0) -> float | None:
        """The size at which `em` em of type fits the column, or `None` if `size_px` does.

        The one place the fit is solved: a block is `em * size + box` pixels wide, so the
        size that fills what is left of the column is that width over `em`. Truncated
        rather than rounded, because the product has to stay inside the column and a
        hundredth of a pixel over is still over.

        The answer is never below `print_code_min_px`: a computed fit under the floor is
        emitted as the floor, and `print_fit_overflows` says whether the block fits even
        there. Refusing the fit and printing at the original size would scale the whole
        chapter instead, so the floor is the smaller harm — but it is not a silent one:
        the caller reports every block it clamps.
        """
        budget = self.print_column() - max(0.0, float(box_px))
        fit = budget / max(1e-6, float(em))
        if fit >= float(size_px):
            return None
        return max(float(self.print_code_min_px), int(fit * 100) / 100)

    def print_fit_overflows(self, em: float, size_px: float, box_px: float = 0.0) -> bool:
        """Whether a block of `em` em is still wider than the column at the readable floor.

        The companion of `print_fit_for_em`: the clamped answer is a size, and this says
        the block does not fit at it either. A block that already prints at or below the
        floor is not an overflow of the fit — it is the size the book asked for.
        """
        budget = self.print_column() - max(0.0, float(box_px))
        if budget / max(1e-6, float(em)) >= float(size_px):
            return False
        floor = float(self.print_code_min_px)
        return float(em) * floor > budget and float(size_px) > floor

    def _print_advance(self) -> float:
        """The mono advance in em, floored so a malformed key cannot divide by zero."""
        return max(0.1, float(self.print_mono_advance))

    def print_wraps(self, columns: int) -> bool:
        """Whether the printed code column wraps instead of shrinking further.

        Wrapping keeps every line inside the sheet but turns one diagram row into
        several text rows, so it is a decision with a page cost — taken only when
        the alternative is type too small to read. "Too small" is measured against the
        body size, not an absolute minimum: a listing at a third of the prose size is
        unreadable whatever the page geometry is, and that ratio is what changes when a
        book sets its body type differently.
        """
        floor = max(float(self.print_code_min_px), self.body_size_px() * self.code_min_ratio)
        return bool(self.print_wrap) or self._print_fit_px(columns) < floor

    def sheet_width_px(self) -> float:
        """What the sheet leaves for text at the margin floor, in CSS pixels.

        The floor, not `print_margins_mm()`: the margin follows from the column, the
        column follows from the body size, so reading the page here would close that
        circle. The floor is the one width that depends on the paper alone.
        """
        return (self.page_size_mm()[0] - 2 * float(self.print_margin_min_mm)) * PX_PER_MM

    def body_size_px(self) -> int:
        """The body size: explicit when configured, else solved from the sheet.

        A fixed pixel size only suits one column width. The invariant is the sheet: the
        text area is the sheet less the margin floor, and a line holds `chars_per_line`
        em of it, so the type size follows from the paper. The solve rounds down, so the
        column it produces never exceeds the sheet and the margins are not quietly eaten.

        Reading it off `column()` was a cycle — `column()` is `chars_per_line` times this
        function — so with neither key configured the pair recursed instead of deriving
        anything, and the "derived from the column" promise was never kept: the answer
        was the 16px default. The sheet cannot depend on the answer, so it is the input.

        The floor keeps a narrow sheet or a long measure from solving to type nobody can
        read: no less than `body_min_ratio` of what the longest line the reading band
        allows would give on the same sheet.
        """
        if self.body_px:
            return int(self.body_px)
        if self.column_px:
            # an explicit column is an independent input, so the size is read off it and
            # the sheet has no vote: its floor is a different rule, and mixing the two
            # produced a size larger than the configured column asked for
            derived = self.column_px / max(1, self.chars_per_line)
            # an absolute readable minimum, the floor this branch always had; the
            # sheet-relative floor belongs to the branch that reads the sheet
            return max(8, min(24, int(derived)))
        # the floor keeps a long measure from solving to type nobody can read, but it
        # obeys the same cap as the solve: a floor that pushed the size past 24px would
        # also push the column past the paper, and the two documented invariants
        # (size within the range, column inside the sheet) would contradict each other
        measure = max(1, int(self.chars_per_line))
        allowed = int(self.sheet_width_px() / measure)  # the largest size the column allows
        derived = int(self.sheet_width_px() / measure)
        longest = max(1, int(self.chars_per_line_max))
        floor = round(self.body_min_ratio * self.sheet_width_px() / longest)
        # and the answer is held inside the readable range the book declares: below it the
        # line count buys pages at the reader's expense, above it the measure stops fitting
        derived = max(int(self.body_min_px), min(int(self.body_max_px), derived))
        floor = max(int(self.body_min_px), min(int(self.body_max_px), floor))
        # the floor raises the size for a narrow sheet or a long measure, but it may not
        # push the column past the paper: when the two disagree the sheet wins and the
        # measure conflict is reported by `measure_problems`, not hidden in a wide column
        return max(1, min(24, min(allowed, max(derived, floor))))

    def code_line_height_value(self) -> float:
        """Leading inside a code block: explicit, or the prose leading.

        A block of code set at 1.0 is cramped, and in a source-code book the blocks
        dominate the page — which is exactly what a density check sees.
        """
        if self.code_line_height:
            return float(self.code_line_height)
        return self.body_line_height()

    def body_line_height(self) -> float:
        """Leading as a multiple of the body size, from the configured lead ratio."""
        return round(1.0 + float(self.lead_ratio), 3)

    def typescale(self) -> TypeScale:
        """The part of this layout that EPUB shares."""
        return TypeScale.from_layout(self)

    def geometry(self) -> PageGeometry:
        """The part of this layout only a fixed page can use."""
        return PageGeometry(
            page_size=self.page_size,
            page_margin=self.page_margin,
            column_px=self.column(),
            body_px=self.body_size_px(),
            body_line_height=self.body_line_height(),
            code_px=self.code_px,
            code_line_height=self.code_line_height_value(),
        )

    def describe(self) -> str:
        """One line for the build log: what this run used."""
        parts = [f"{f.name}={getattr(self, f.name)}" for f in fields(self)]
        return "layout: " + ", ".join(parts)
