#!/usr/bin/env python3
"""The invisible markers that map a rendered PDF back to its headings.

Chromium gives no API to ask "on which page did this heading land", and searching the
text layer by title loses entries to line wrapping and to short repeated titles. The
render path therefore writes a marker into the text layer next to each heading — 3px,
white, invisible — and reads the page number back from the extracted text.

A marker has to live *inside* its heading. Sits between two blocks, it is an inline box
of its own: when the previous page happens to end there, the marker becomes the only
thing on the next page, and a chapter that starts on a fresh page then leaves a blank
sheet behind. Inside the heading it cannot be separated from what it marks.

Both the split renderer (`pdf_split`, the build) and the single-file renderer
(`pdf_from_html`) inject this same script; one spelling, so a fix lands in both.

The markers are needed only until the outline is written and the printed TOC's links are
targeted; after that they are litter in the text layer, and
`render/pdf_marker_text.py` takes them out again.
"""

from __future__ import annotations

import re

MARKER_RE = re.compile(r"__hdr_(\d+)__")
# What a marker reads as in an extracted text, in one spelling: the heading markers
# and the content anchor's. Read by the stripping pass and by `verify_pdf`'s gate.
MARKER_TEXT_RE = re.compile(r"__(?:hdr_\d+__|CONTENT__)")
# Kept as one function body: it runs inside the page, where nothing of the caller exists.
INJECT_JS = """() => {
    const content = document.getElementById('content');
    if (!content) return [];
    // 3px white text: invisible on paper, still real text in the layer
    const marker = (text) => {
        const span = document.createElement('span');
        span.className = 'pdf-marker';
        span.textContent = text;
        span.style.cssText = 'display:inline;font-size:3px;line-height:0;color:#ffffff;'
            + 'pointer-events:none;user-select:none;';
        return span;
    };
    const els = content.querySelectorAll('h1[id], h2[id], h3[id], h4[id]');
    return [...els].map((h, i) => {
        h.insertBefore(marker('__hdr_' + i + '__'), h.firstChild);
        if (i === 0) h.insertBefore(marker('__CONTENT__'), h.firstChild);
        return {index: i, id: h.id,
                text: h.textContent.replace(/__(?:CONTENT__|hdr_\\d+__)/g, '').trim(),
                level: parseInt(h.tagName.substring(1))};
    });
}"""
