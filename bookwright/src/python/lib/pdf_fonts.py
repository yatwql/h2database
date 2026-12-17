#!/usr/bin/env python3
"""Font dictionaries of one PDF: which families it draws with, which are embedded.

`render/verify_pdf.py` judges a delivery by these readers and
`audit/content_report.py` reports the same numbers; the parsing lives here so both
callers read one definition instead of two.
"""

from __future__ import annotations

import re

# The four keys a font dictionary uses to carry its glyph program.
FONT_PROGRAM_KEYS = (
    "/FontFile",
    "/FontFile2",
    "/FontFile3",
    "/FontFile4",
)


def _obj(value):
    """Resolve one pypdf reference, leaving a plain mapping as it is."""
    getter = getattr(value, "get_object", None)
    return getter() if getter else value


def _has_program(font) -> bool:
    """True when this font dictionary declares an embedded program."""
    descriptor = font.get("/FontDescriptor")
    if descriptor and any(key in descriptor for key in FONT_PROGRAM_KEYS):
        return True
    for child in font.get("/DescendantFonts") or []:
        # a composite face keeps its program on the descendant, not on the parent
        child_obj = child.get_object() if hasattr(child, "get_object") else child
        child_descriptor = child_obj.get("/FontDescriptor")
        if child_descriptor and any(key in child_descriptor for key in FONT_PROGRAM_KEYS):
            return True
    return False


def font_is_embedded(font) -> bool | None:
    """Whether one font dictionary carries its glyphs; None when unreadable.

    Type3 glyphs are drawn as procedures, which *is* embedding; a dictionary that
    cannot be read is unclassifiable, and the caller skips it rather than guessing.
    """
    try:
        if str(font.get("/Subtype", "")) == "/Type3":
            return True
        return _has_program(font)
    except (AttributeError, TypeError):
        return None


def non_embedded_fonts(reader) -> list[str]:
    """Names of fonts without an embedded font program."""
    seen: set[str] = set()
    missing: set[str] = set()
    for page in reader.pages:
        resources = _obj(page.get("/Resources") or {})
        fonts = _obj(resources.get("/Font") or {})
        try:
            items = fonts.values() if hasattr(fonts, "values") else []
        except AttributeError:
            items = []
        for font_ref in items:
            font = _obj(font_ref)
            try:
                name = str(font.get("/BaseFont", "")).strip()
            except (AttributeError, TypeError):
                continue
            if not name or name in seen:
                continue
            seen.add(name)
            if font_is_embedded(font) is False:
                missing.add(name)
    return sorted(missing)


def type3_fonts(reader) -> set[int]:
    """Object ids of Type3 fonts in use.

    A Type3 font is a set of glyph procedures, not an embedded font program, and
    Chromium only produces one when it cannot embed the face: a `.ttc` collection,
    a synthesised bold, or a missing glyph. A handful is tolerable; thousands mean
    the font stack resolved to something unembeddable and the file is bloated.
    """
    seen: set[int] = set()
    for page in reader.pages:
        resources = page.get("/Resources")
        if not resources:
            continue
        fonts = _obj(resources).get("/Font")
        if not fonts:
            continue
        for ref in _obj(fonts).values():
            try:
                if _obj(ref).get("/Subtype") == "/Type3":
                    seen.add(getattr(ref, "idnum", id(ref)))
            except (AttributeError, KeyError, TypeError):
                # a malformed font resource cannot be classified; skip it
                continue
    return seen


def type3_glyphs(reader) -> list[str]:
    """The characters a Type3 font had to draw, one entry per codepoint.

    A Type3 font is Chromium's last resort for a character no embeddable face covers,
    and the font welder refuses the whole document over one of them — so the useful
    message is not "there is a Type3 font" but "this character has no glyph" (one
    circled eleven cost 39% of the file). Best effort: a font without a `/ToUnicode`
    map contributes nothing rather than a guess.
    """
    found: list[str] = []
    seen: set[int] = set()
    for page in reader.pages:
        resources = page.get("/Resources")
        if not resources:
            continue
        fonts = _obj(resources).get("/Font")
        if not fonts:
            continue
        for ref in _obj(fonts).values():
            try:
                font = _obj(ref)
                if font.get("/Subtype") != "/Type3" or getattr(ref, "idnum", 0) in seen:
                    continue
                seen.add(getattr(ref, "idnum", 0))
                mapping = font.get("/ToUnicode")
                if mapping is None:
                    continue
                data = mapping.get_object().get_data().decode("latin-1")
                for _src, code in re.findall(r"<([0-9A-Fa-f]{2,4})>\s*<([0-9A-Fa-f]{4,8})>", data):
                    char = chr(int(code, 16))
                    if char not in found:
                        found.append(char)
            except (AttributeError, KeyError, TypeError, ValueError):
                continue
    return found


def font_families(reader) -> list[str]:
    """Every distinct font family the document draws with, sorted.

    The families, not the subset prefixes: `ABCDEF+DroidSansFallback` and
    `GHIJKL+DroidSansFallback` are the same face cut twice, which is exactly what a
    change of font would disturb.
    """
    families: set[str] = set()
    for page in reader.pages:
        resources = _obj(page.get("/Resources") or {})
        for font in _obj(resources.get("/Font") or {}).values():
            font = _obj(font)
            name = str(font.get("/BaseFont") or "")
            if name:
                families.add(name.split("+", 1)[-1])
    return sorted(families)
