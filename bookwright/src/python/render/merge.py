#!/usr/bin/env python3
"""Rebuild the merged Markdown from chapter files."""

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import glob
import os

from lib import _config, _facts, _fsutil, _mdutil

_fsutil.pin_stdout_utf8()

script_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.normpath(os.path.join(script_dir, "..", "..", "..", ".."))
docs_dir = _config.TOOLCHAIN_ROOT
src_dir = _config.MANUSCRIPT_DIR
dist_dir = _config.DIST_DIR

# Collect front matter (preface, copyright, reading guide)
front_dir = os.path.join(src_dir, "front")
front_matter = (
    sorted(glob.glob(os.path.join(front_dir, "*.md"))) if os.path.isdir(front_dir) else []
)

# Collect back matter (glossary, references, index)
back_dir = os.path.join(src_dir, "back")
back_matter = sorted(glob.glob(os.path.join(back_dir, "*.md"))) if os.path.isdir(back_dir) else []

chapters = front_matter + _config.chapter_files() + back_matter

# Tolerate the appendix file being absent during phased delivery: while U10/U11/
# U12 are mid-flight the file may not exist yet. Drop missing entries with a
# warning so pipeline runs that build only the merged doc still succeed.
existing_chapters = []
for path in chapters:
    if os.path.exists(path):
        existing_chapters.append(path)
    else:
        print(f"  [skip missing] {path}")
chapters = existing_chapters

output = _config.merged_md()

_fsutil.ensure_dir(output)

# The exercise-type markers are emoji, and no embeddable text font carries them:
# Chromium writes those glyphs as Type3 procedures (12 objects in the PDF) and an EPUB
# reader without an emoji font draws a box. The manuscript keeps the emoji — the author
# writes and reviews them in an editor — and the *delivery* copy says the same thing in
# words, so every export agrees and the PDF has no fallback face to draw.
TYPE_MARKS = {"🟢": "【理解】", "🔵": "【分析】", "🟠": "【动手】"}


# Circled digits (①..⑳) are the second glyph class with no embeddable coverage: they
# sit outside the CJK fallback's cmap, so Chromium draws them with its last-resort face
# and writes Type3 procedures (11 more objects). The derived copy says `(1)` instead, in
# the same place the emoji become words, so the manuscript keeps its typography.
CIRCLED = {chr(0x2460 + i): f"({i + 1})" for i in range(20)}


def plain_type_marks(text: str) -> str:
    """Replace the emoji markers and circled digits with text every font has."""
    for emoji, label in TYPE_MARKS.items():
        text = text.replace(emoji, label)
    for circled, plain in CIRCLED.items():
        text = text.replace(circled, plain)
    return text



# ── 图的形态：一张图两种源，一个开关决定用哪个 ────────────────────────────
# A figure may carry both: the image reference (what a reader sees once SVG is on)
# and an ASCII fallback fence right behind it, marked with `<!-- ascii-fallback -->`.
# `[toolchain] diagram_form` picks which of the two reaches the merged document, so a
# reader that cannot take SVG is answered by one config key instead of re-editing
# every figure. Default `ascii`: until an image actually renders, the text form is
# the only one that is true.
ASCII_MARK = "<!-- ascii-fallback -->"
_IMAGE_LINE = _mdutil.IMAGE_FIGURE_RE


def apply_diagram_form(text: str, form: str) -> tuple[str, dict[str, int]]:
    """Keep one figure source per figure; returns (text, counts).

    `ascii` drops the image line and the marker (the fence stays); `image` drops the
    marker and the fence (the image stays). A picture with no fallback is kept and
    counted: refusing to render it would be a worse answer than rendering what the
    book has.
    """
    lines = text.split("\n")
    out: list[str] = []
    counts = {"images": 0, "fallbacks": 0, "without_fallback": 0}
    index = 0
    while index < len(lines):
        line = lines[index]
        if _IMAGE_LINE.match(line):
            counts["images"] += 1
            fallback_start = index + 1
            if fallback_start < len(lines) and lines[fallback_start].strip() == ASCII_MARK:
                fallback_start += 1
            fence_end = _fence_end(lines, fallback_start)
            if fence_end is not None:
                counts["fallbacks"] += 1
                if form == "ascii":
                    out.extend(lines[fallback_start:fence_end])
                else:
                    out.append(line)
                index = fence_end
                continue
            if form == "ascii":
                counts["without_fallback"] += 1
            out.append(line)
            index += 1
            continue
        out.append(line)
        index += 1
    return "\n".join(out), counts


def _fence_end(lines: list[str], start: int) -> int | None:
    """Index just past the fenced block that begins at `start`, or None."""
    if start >= len(lines) or not lines[start].lstrip().startswith("```"):
        return None
    fence = lines[start].lstrip()[:3]
    for index in range(start + 1, len(lines)):
        if lines[index].lstrip().startswith(fence):
            return index + 1
    return None


total_lines = 0
parts: list[str] = []
for ch_path in chapters:
    content = plain_type_marks(_fsutil.read_text(ch_path))
    parts.append(content)
    if not content.endswith("\n"):
        parts.append("\n")
    lines = content.count("\n")
    total_lines += lines
    print(f"{ch_path}: {lines} lines")
versions = _config.versions()
_edition = _config.current().edition or "main"
_language = _config.current().language_code
manifest = (
    f"<!-- versions: tool={versions['tool']} source={versions['source']} "
    f"doc={versions['doc']} edition={_edition} language={_language} -->\n\n"
)
# `{{source_version}}` and friends are resolved here, not in the manuscript: the
# source keeps the reference, the artifact carries the value (lib/_facts.py).
# The book decides first: which reader its audience uses is a fact about the book,
# not about the tree it sits in. `base.json [toolchain]` is the fallback, and `ascii`
# is what the toolchain ships.
_book_form = str((_config.current().cfg.get("book") or {}).get("diagram_form") or "")
_form = _book_form or str((_config.POLICY.get("toolchain") or {}).get("diagram_form") or "ascii")
_merged_text, _figure_counts = apply_diagram_form("".join(parts), _form)
if _figure_counts["images"]:
    print(
        f"图源形态 [{_form}]：图片 {_figure_counts['images']} 个、"
        f"带 ASCII 回退 {_figure_counts['fallbacks']} 个"
        + (
            f"、无回退 {_figure_counts['without_fallback']} 个（照原样保留）"
            if _figure_counts["without_fallback"]
            else ""
        )
    )
_merged = _facts.fill(_facts.replace_contents(_merged_text))
_fsutil.write_text(output, manifest + _merged)

print(f"\nTotal: {total_lines} lines written to {output}")
