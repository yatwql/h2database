#!/usr/bin/env python3
"""Rebuild the merged Markdown from chapter files."""

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import glob
import os

from lib import _config, _facts, _fsutil, _mdfigures
from lib._mdfigures import apply_diagram_form  # noqa: F401 - re-export for callers and cases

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
_merged_text, _figure_counts = _mdfigures.apply_diagram_form("".join(parts), _form)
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
