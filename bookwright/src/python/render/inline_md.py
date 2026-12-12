#!/usr/bin/env python3
"""Inline markdown to HTML: pictures, links, code spans and emphasis.

The line-level half of the renderer — fences, tables, lists, quotes and the `<p>` a
paragraph becomes — stays in `to_html.py`. What both of them call on every line is this:
one run of inline markdown in, the same text with its markup as HTML out. Nothing here
reads a file the renderer would not read, and nothing here decides structure.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re

from lib._lazy import config as _config

# A figure written as a picture. The inline-link rule below would swallow `![a](b)`
# and emit `!<a …>`, so pictures are taken first, and only sources inside the
# manuscript's diagram directory are inlined: a path outside it would either be a
# typo or an asset nobody declared.
IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
DIAGRAM_SUFFIXES = (".svg",)


def inline_asset(src: str) -> str:
    """The picture as one self-contained `data:` URI, or "" when it cannot be read.

    Inlining is what keeps the artifact a single file: `file://` still opens it, the
    PDF prints from the same HTML, and pandoc's EPUB carries the bytes rather than a
    link that only exists on this machine.
    """
    path = _config.diagram_asset(src)
    if path is None or not os.path.isfile(path):
        return ""
    if os.path.splitext(path)[1].lower() not in DIAGRAM_SUFFIXES:
        return ""
    try:
        with open(path, "rb") as handle:
            payload = base64.b64encode(handle.read()).decode("ascii")
    except OSError:
        return ""
    return f"data:image/svg+xml;base64,{payload}"


def assets_digest(text: str) -> str:
    """Digest of the picture bytes this chunk inlines, for the fragment key.

    The markdown is unchanged when an asset is redrawn, so the key has to see the
    bytes: otherwise the cache serves the previous picture under the same key.
    """
    digest = hashlib.sha256()
    for match in IMAGE_RE.finditer(text):
        digest.update(inline_asset(match.group(2)).encode("ascii"))
    return digest.hexdigest()[:16] if digest.digest() != hashlib.sha256().digest() else ""


def _figure_html(match: re.Match) -> str:
    alt, src = match.group(1), match.group(2)
    inline = inline_asset(src)
    if not inline:
        # Missing or unusable asset: say which file, in the text, instead of
        # rendering a broken image nobody notices until the PDF is printed.
        return f'<figure class="diagram"><p class="missing-asset">缺图：{src}</p></figure>'
    return f'<figure class="diagram"><img src="{inline}" alt="{alt}"></figure>'


def _code_span_html(text: str) -> str:
    """A backticked span as `<code>`, with the markup characters inside escaped.

    A code span may hold `<Table>` or `a && b`; written straight into the `<code>`
    element the browser reads them as a tag or an entity, and the printed page loses
    the characters a reader needs. Escaping here is what makes the code span literal.
    """

    def one(match):
        body = match.group(1)
        for raw, escaped in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;")):
            body = body.replace(raw, escaped)
        return f"<code>{body}</code>"

    return re.sub(r"`([^`]+)`", one, text)


def md_to_html(text: str) -> str:
    """One run of inline markdown as HTML."""
    # Pictures first: the link rule below matches their tail and would break them.
    text = IMAGE_RE.sub(_figure_html, text)
    # Inline link [label](url)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    text = _code_span_html(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", text)
    return text
