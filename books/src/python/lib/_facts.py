#!/usr/bin/env python3
"""The identity facts a page may quote without copying them by hand.

A version number written into the manuscript goes stale the moment the tree is
re-digested, and no gate can tell an old version from a deliberate historical one.
Markdown may therefore write `{{source_version}}` (or `{{book_version}}`,
`{{book_date}}`), and the renderer fills them: the manuscript holds the reference,
the artifacts hold the value. Both sides read the same three facts here.
"""

from __future__ import annotations

import re

from lib import _fsutil, _source_state


class _LazyConfig:
    """Resolves `lib._config` on every attribute access, so a book switch is seen.

    A module-level `from lib import _config` binds the book that was active at import
    time; a process that switches books (the test fixture does) would read that one.
    Call sites stay `_config.<name>`; only the binding moves behind this proxy.
    """

    def __getattr__(self, name: str):
        from lib import _config as config_module  # noqa: PLC0415 - resolved per access

        return getattr(config_module, name)


_config = _LazyConfig()

TOKEN_RE = re.compile(r"\{\{([a-z_]+)\}\}")



def version_facts() -> dict[str, str]:
    """What the tokens resolve to, measured from the configuration and the digest."""
    return {
        "book_version": str(_config.VERSION or ""),
        "book_date": str(_config.book_updated() or ""),
        "source_version": _source_state.source_version(),
    }


def fill(text: str, facts: dict[str, str] | None = None) -> str:
    """Replace `{{fact}}` with its value; an unknown fact stays visible, not blank."""
    resolved = version_facts() if facts is None else facts
    return TOKEN_RE.sub(lambda match: resolved.get(match.group(1)) or match.group(0), text)


def remaining(text: str) -> list[str]:
    """Tokens left in `text` — a name nothing resolves, or a fill that never ran."""
    return sorted(set(TOKEN_RE.findall(text)))


# ---- the contents table -----------------------------------------------------
# The preface's chapter/appendix table used to be hand-written in three columns:
# labels and titles that the manuscript already carries as H1s, and one line of
# description that only a person can write. The first two are read from the
# manuscript, the third from `book.toml [chapters.blurbs]`, so the table cannot
# disagree with the book it describes.
CONTENTS_BEGIN = "<!-- generated:contents -->"
CONTENTS_END = "<!-- /generated -->"
_H1_RE = re.compile(r"^#\s+(?:第\s*(\d+)\s*章|附录\s*([A-Z]))\s*[：:]?\s*(.*)$")


def contents_rows() -> list[tuple[str, str, str]]:
    """(key, label, title) for every chapter and appendix H1, in reading order."""
    rows: list[tuple[str, str, str]] = []
    files = _config.chapter_files(include_cover=False) + _config.back_matter()
    for path in files:
        for line in _fsutil.read_lines(path):
            match = _H1_RE.match(line)
            if not match:
                continue
            if match.group(1):
                rows.append((match.group(1), f"第{match.group(1)}章", match.group(3).strip()))
            else:
                rows.append((match.group(2), f"附录 {match.group(2)}", match.group(3).strip()))
    return rows


def contents_block(labels: tuple[str, str, str] = ("章节", "主题", "核心内容")) -> str:
    """The generated contents block: counts, table, and the book's own blurbs."""
    rows = contents_rows()
    blurbs = dict(_config.book_section("chapters").get("blurbs") or {})
    chapters = [row for row in rows if row[0].isdigit()]
    appendices = [row for row in rows if not row[0].isdigit()]
    lines = [
        CONTENTS_BEGIN,
        "",
        f"本书共 {len(chapters)} 章 + {len(appendices)} 附录：",
        "",
        f"| {labels[0]} | {labels[1]} | {labels[2]} |",
        "|------|------|---------|",
    ]
    for key, label, title in rows:
        lines.append(f"| {label} | {title} | {blurbs.get(key, '')} |")
    lines += ["", CONTENTS_END]
    return "\n".join(lines)


def replace_contents(text: str, block: str | None = None) -> str:
    """Swap the generated block inside `text`; unchanged when the markers are absent."""
    start = text.find(CONTENTS_BEGIN)
    end = text.find(CONTENTS_END, start + 1) if start >= 0 else -1
    if start < 0 or end < 0:
        return text
    return text[:start] + (block if block is not None else contents_block()) + text[end + len(CONTENTS_END):]
