#!/usr/bin/env python3
"""Content-depth checks that structure and prose metrics cannot see.

  PREREQ    a chapter cites a type owned by a later chapter without naming that
            chapter (forward reference with no signpost)
  GLOSSARY  a public type is used repeatedly in the manuscript but has no
            glossary entry
  EXCERPT   a fenced code excerpt annotated with `path:LINE` no longer
            matches the source at that line, or one annotated with
            `path/Name.<suffix>:method` shows lines that method's body does not
            carry (or names a method the file does not declare)
  EXERCISE  an 延伸思考 item names neither a key type of its chapter nor a §anchor

Thresholds and toggles live in style.json [content_depth].

Usage:
  python content_depth.py
  python content_depth.py --json
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _baseline, _config, _errors, _facts, _fsutil, _mdutil, _prereq

SETTINGS = dict(_config.STYLE_POLICY.get("content_depth") or {})
try:
    MIN_USES = int(SETTINGS.get("glossary_min_uses", 3))
except (TypeError, ValueError):  # a mistyped knob falls back to the documented default
    MIN_USES = 3
IGNORE = set(SETTINGS.get("glossary_ignore") or [])
FENCE_RE = _mdutil.FENCE_OPEN_RE
EXCERPT_HEAD_RE = _mdutil.excerpt_head_re(tuple(_config.source_suffixes()))
EXERCISE_RE = re.compile(r"^\*\*\d+\.\s*[🟢🔵🟠]", re.MULTILINE)
ANCHOR_RE = _mdutil.SECTION_REF_RE


def inventory() -> dict:
    path = _config.state_path("source-inventory.json")
    if not os.path.isfile(path):
        return {}
    try:
        return json.loads(_fsutil.read_text(path))
    except (OSError, json.JSONDecodeError):
        return {}


def owner_map() -> dict[str, list[int]]:
    """Type name -> the chapter numbers of the file that owns its package.

    The mapping is `_prereq.owners_from()` itself: the writer that signs a forward
    reference and the gate that judges it must agree on which names have an owner,
    including the package-name collision exclusion and the union over chapters.
    """
    return _prereq.owners_from(inventory(), _config.chapter_packages(), _config.chapter_numbering())


def chapter_text(path: str) -> str:
    """Chapter text with generated type-index reference blocks masked."""
    return _facts.strip_type_index(_fsutil.read_text(path))


def prose_units(lines: list[str]) -> list[tuple[int, str]]:
    """(first line number, text) for every unit this gate reads as one statement.

    A wrapped paragraph is one unit: the manuscript is hard-wrapped, and a signpost is
    written once for the sentence it belongs to. Judging a wrapped paragraph line by line
    reported the same name the gate had already accepted under a different one — the first
    line of a three-line paragraph holds no signpost, so whichever name it happens to list
    became a finding of its own.

    A table row, a caption and a blockquote line stay units of their own. They are not one
    sentence that a line wrap cut in half, and `_mdutil.prose_paragraphs()` joins them
    (adjacent `| a | b |` rows become one paragraph), which would judge a whole table as
    one line and lose the rows that name a type on their own.
    """
    mask = _mdutil.fence_mask(lines)
    caption = _mdutil.figure_shapes()["caption"]
    units: list[tuple[int, str]] = []
    kept: list[str] = []
    first = 0

    def flush() -> None:
        if kept:
            units.append((first, "\n".join(kept)))
            kept.clear()

    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or mask[index] or _mdutil.HEADING_PREFIX_RE.match(stripped):
            flush()
            continue
        if (
            caption.match(stripped)
            or _mdutil.IMAGE_FIGURE_RE.match(line)
            or _mdutil.table_row(stripped)
        ):
            flush()
            units.append((index + 1, stripped))
            continue
        if _mdutil.LIST_OR_QUOTE_RE.match(stripped):
            # every item of a list is its own statement, and a wrapped one carries its
            # continuation on the lines below it
            flush()
        if not kept:
            first = index + 1
        kept.append(stripped)
    flush()
    return units


def _mentions_type(paragraph: str, name: str) -> bool:
    """Whether `name` appears as a type mention (not a member after 「的」 or a dot).

    A Go field line (`pages`: map[pgid]*page) names the field, not the type: it is a
    table/list cell and carries no signpost, so it is not a forward type reference.
    """
    needle = f"`{name}`"
    position = 0
    while True:
        position = paragraph.find(needle, position)
        if position < 0:
            return False
        if not paragraph[:position].rstrip().endswith(("的", ".")):
            tail = paragraph[position + len(needle):].lstrip()
            if tail[:1] in (":", "："):
                position += len(needle)
                continue
            return True
        position += len(needle)


def check_prerequisites(path: str, chapter_no: int, owners: dict[str, list[int]]) -> list[dict]:
    """Forward references that arrive without pointing at the chapter that explains them."""
    out = []
    text = chapter_text(path)
    for index, paragraph in prose_units(text.split("\n")):
        if "依次经过" in paragraph:
            continue
        for name, chapter_nos in owners.items():
            if (
                min(chapter_nos) <= chapter_no
                or len(name) < 4
                # A lowercase identifier is a field, parameter or package name (`pages`,
                # `pgid`), not the type the owner map names; only exported type names
                # take a forward signpost (same rule as `_prereq.signpost_text`).
                or not name[:1].isupper()
                or not _mentions_type(paragraph, name)
            ):
                continue
            if any(re.search(rf"第\s*{n}\s*章", paragraph) for n in chapter_nos):
                continue
            out.append(
                {
                    "file": os.path.basename(path),
                    "line": index,
                    "kind": "PREREQ",
                    "detail": f"{name} is owned by chapter {chapter_nos[0]}, no signpost",
                }
            )
            break
    return out


def check_glossary(
    files: list[str], min_uses: int | None = None, ignore: set[str] | None = None
) -> list[dict]:
    threshold = MIN_USES if min_uses is None else min_uses
    skipped = IGNORE if ignore is None else ignore
    glossary = _fsutil.read_text(_config.glossary_path())
    entries = set(re.findall(r"^- \*\*([^*]+)\*\*", glossary, re.MULTILINE))
    known = set(entries)
    for entry in entries:
        if "." in entry:
            member = entry.rsplit(".", 1)[-1]
            if member:
                known.add(member)
    counts: dict[str, int] = {}
    for path in files:
        for name in re.findall(r"\b([A-Z][A-Za-z0-9]{3,})\b", chapter_text(path)):
            counts[name] = counts.get(name, 0) + 1
    missing = [
        (name, count)
        for name, count in counts.items()
        if count >= threshold and name not in known and name not in skipped
    ]
    return [
        {
            "file": "(manuscript)",
            "line": 0,
            "kind": "GLOSSARY",
            "detail": f"{name} used {count}x, no glossary entry",
        }
        for name, count in sorted(missing, key=lambda item: -item[1])[:20]
    ]


COUNT_RE = re.compile(r"used \d+x")


def _without_count(entry: str) -> str:
    """One baseline entry with its use count taken out — the identity, not the reading."""
    return COUNT_RE.sub("used ·x", entry)


def _key(item: dict) -> str:
    """The baseline identity of one finding: file, kind and what it is about.

    A detail may carry a reading — GLOSSARY says how often the term appears — and a
    reading moves whenever the prose around it does. Keyed by the raw detail, the same
    term leaves a stale entry and arrives as a new one on every content edit, which
    fails the gate for a change that fixed nothing and broke nothing. The count is
    normalised out here and still printed in the report.
    """
    detail = COUNT_RE.sub("used ·x", str(item["detail"]))
    return f"{item['file']}:{item['kind']}:{detail}"


def _span_matches(body: list[str], source: list[str]) -> bool:
    """Whether the body honestly shows the span it cites (`_mdutil.excerpt_span_matches`)."""
    return _mdutil.excerpt_span_matches(body, source)


def _excerpt_body(lines: list[str], index: int) -> list[str]:
    """The body of the fence that starts after an excerpt header, stripped per line."""
    body: list[str] = []
    for row in lines[index + 1 :]:
        if FENCE_RE.match(row):
            if body:
                break  # the fence that closes the block
            continue  # an opening fence: the header was written above the block
        body.append(row.strip())
    while body and not body[-1]:
        body.pop()  # the blank line before the closing fence is layout, not source
    return body


_LITERAL_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
# Lines that mention the name inside a call or a condition, never a declaration.
_STATEMENT_PREFIXES = (
    "return ",
    "if ",
    "while ",
    "for ",
    "switch ",
    "new ",
    "throw ",
    "assert ",
    "else ",
)


def _code_lines(lines: list[str]) -> list[str]:
    """The lines with literals and comments blanked, one output line per input line.

    A brace inside a string or a comment is not a scope: counted as one, it moved the
    end of a method body and made an honest excerpt look drifted.
    """
    out: list[str] = []
    in_block_comment = False
    for line in lines:
        text = line
        if in_block_comment:
            close = text.find("*/")
            if close < 0:
                out.append("")
                continue
            text = text[close + 2 :]
            in_block_comment = False
        opened = text.find("/*")
        if opened >= 0:
            close = text.find("*/", opened + 2)
            if close < 0:
                in_block_comment = True
                text = text[:opened]
            else:
                text = text[:opened] + " " + text[close + 2 :]
        text = _LITERAL_RE.sub('""', text)
        out.append(_mdutil.excerpt_code(text))
    return out


def _declares(code_line: str, name: str) -> bool:
    """Whether the line declares method `name`, as opposed to calling it."""
    text = code_line.strip()
    if not re.search(rf"(?<![.\w$]){re.escape(name)}\s*\(", text):
        return False
    if text.startswith(_STATEMENT_PREFIXES):
        return False
    head = text.split(name, 1)[0]
    return "=" not in head and not head.rstrip().endswith(".")


def _body_close(code: list[str], index: int) -> int | None:
    """The line that closes the brace block opening on line `index`, if it opens one."""
    depth = 0
    opened = False
    for cursor in range(index, len(code)):
        for char in code[cursor]:
            if char == "{":
                depth += 1
                opened = True
            elif char == "}" and opened:
                depth -= 1
                if depth == 0:
                    return cursor
    return None


def _declaration_body(code: list[str], index: int) -> int | None:
    """Where the body declared on line `index` ends, or None when it has none.

    The brace may sit on a later line (a `throws` clause in between); a `;` before it
    ends a declaration without a body, which is not something an excerpt can quote.
    """
    for cursor in range(index, min(index + 6, len(code))):
        if "{" in code[cursor]:
            return _body_close(code, cursor)
        if ";" in code[cursor]:
            return None
    return None


def _method_regions(lines: list[str], name: str) -> list[tuple[int, int]]:
    """Every `(first, last)` line where method `name` is declared, 0-based inclusive.

    Overloads share one name, so a citation cannot and need not name the parameter
    types: the excerpt passes when any of the declarations carries it.
    """
    code = _code_lines(lines)
    regions: list[tuple[int, int]] = []
    for index, line in enumerate(code):
        if not _declares(line, name):
            continue
        end = _declaration_body(code, index)
        if end is not None:
            regions.append((index, end))
    return regions


def _fragment_groups(body: list[str]) -> list[list[str]]:
    """The body split at its whole-line elisions: one group per contiguous stretch."""
    groups: list[list[str]] = []
    current: list[str] = []
    for line in body:
        if _mdutil.excerpt_is_elision(line):
            if current:
                groups.append(current)
                current = []
            continue
        current.append(line)
    if current:
        groups.append(current)
    return groups


def check_method_excerpt(
    rel: str, method: str, body: list[str], source_lines: list[str]
) -> str | None:
    """What is wrong with an excerpt headed `Type.<suffix>:method`, or None when it holds.

    The head names the method the excerpt starts in, so the first stretch of the body has
    to sit inside that method's body. A `...` says the writer skipped ahead — a fence may
    go on into another member, so each later stretch only has to continue in source order.
    """
    cited = _method_regions(source_lines, method)
    if not cited:
        return f"{rel}:{method} method not found in source tree"
    source = [row.strip() for row in source_lines]
    groups = _fragment_groups(body)
    if not groups:
        return None  # nothing shown, nothing promised
    cursor = None
    for start, end in cited:
        last = _mdutil.excerpt_fragment_end(groups[0], source, start)
        if last is not None and last <= end:
            cursor = last + 1
            break
    if cursor is None:
        return f"{rel}:{method} excerpt drifted from source"
    for group in groups[1:]:
        last = _mdutil.excerpt_fragment_end(group, source, cursor)
        if last is None:
            return f"{rel}:{method} excerpt drifted from source"
        cursor = last + 1
    return None


def _candidate(rel: str, source_root: str) -> str | None:
    """The file a head's path names: the relative hit, else the first basename match."""
    direct = os.path.join(source_root, rel)
    if os.path.isfile(direct):
        return direct
    matches = glob.glob(os.path.join(source_root, "**", os.path.basename(rel)), recursive=True)
    return matches[0] if matches else None


def _head_drift(head: re.Match, body: list[str], candidate: str) -> str | None:
    """What the fence behind this head gets wrong, or None when it still holds."""
    rel = head.group("path")
    if head.group("method"):
        # the head names a method, so the extent is that method's body and the fence
        # promises a fragment of it, not a range of lines
        return check_method_excerpt(rel, head.group("method"), body, _fsutil.read_lines(candidate))
    start = int(head.group("start"))
    declared_end = int(head.group("end")) if head.group("end") else None
    source = _fsutil.read_lines(candidate)
    if declared_end is None:
        # the short form promises a starting line only: the first code line must be
        # the line it names (a blank line before it is layout, not source)
        shown = [row for row in body if row]
        source_lines = [row.strip() for row in source[start - 1 : start - 1 + len(shown)]]
        drifted = bool(shown and source_lines and shown[0] != source_lines[0])
        label = f"{rel}:{start}"
    else:
        # a range promises the whole span: same number of lines, each either the
        # source line or the source line with an annotation appended after `//`
        source_lines = [row.strip() for row in source[start - 1 : declared_end]]
        drifted = not _span_matches(body, source_lines)
        label = f"{rel}:{start}-{declared_end}"
    return f"{label} excerpt drifted from source" if drifted else None


def check_excerpts(files: list[str]) -> list[dict]:
    source_root = _config.source_tree("src_main")
    out = []
    for path in files:
        lines = _fsutil.read_lines(path)
        for index, line in enumerate(lines):
            head = EXCERPT_HEAD_RE.match(line)
            if not head:
                continue
            rel = head.group("path")
            candidate = _candidate(rel, source_root)
            detail = (
                f"{rel} not found in source tree"
                if candidate is None
                else _head_drift(head, _excerpt_body(lines, index), candidate)
            )
            if detail:
                out.append(
                    {
                        "file": os.path.basename(path),
                        "line": index + 1,
                        "kind": "EXCERPT",
                        "detail": detail,
                    }
                )
    return out


def check_exercises(
    files: list[str], owners: dict[str, list[int]], numbering: dict[str, list[int]]
) -> list[dict]:
    out = []
    for path in files:
        name = os.path.basename(path)
        chapter_no = (numbering.get(name) or [0])[0]
        key_types = [
            t for t, chapter_nos in owners.items() if chapter_no in chapter_nos and len(t) >= 4
        ]
        text = chapter_text(path)
        block = text.split("延伸思考", 1)
        if len(block) < 2:
            continue
        section = block[1]
        for match in EXERCISE_RE.finditer(section):
            chunk = section[match.start() : match.start() + 400]
            if ANCHOR_RE.search(chunk):
                continue
            if any(key in chunk for key in key_types):
                continue
            out.append(
                {
                    "file": name,
                    "line": section[: match.start()].count("\n") + 1,
                    "kind": "EXERCISE",
                    "detail": chunk.split("\n")[0][:60],
                }
            )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="accept the current findings as the reviewed backlog",
    )
    args = parser.parse_args(argv)

    files = sorted(glob.glob(os.path.join(_config.MANUSCRIPT_DIR, "ch*.md"))) + sorted(
        glob.glob(os.path.join(_config.MANUSCRIPT_DIR, "appendix-*.md"))
    )
    owners = owner_map()
    numbering = _config.chapter_numbering()

    findings: list[dict] = []
    for path in files:
        chapter_no = (numbering.get(os.path.basename(path)) or [0])[0]
        findings.extend(check_prerequisites(path, chapter_no, owners))
    findings.extend(check_glossary(files))
    findings.extend(check_excerpts(files))
    findings.extend(check_exercises(files, owners, numbering))

    by_kind: dict[str, int] = {}
    for item in findings:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1

    # Key by detail, not by line: inserting a section shifts every line number
    # below it and would resurrect a whole baseline as "new" findings.
    keys = {_key(item) for item in findings}
    if args.update_baseline:
        path = _baseline.save(
            "content-depth",
            keys,
            "Reviewed depth backlog: forward references that predate the gate.",
        )
        print(
            f"内容深度基线已更新：{len(keys)} 项 → {os.path.relpath(path, _config.TOOLCHAIN_ROOT)}"
        )
        return 0
    # the recorded side carries the count it was written with: normalise it the same
    # way *before* the diff, or every reading that moved shows up as one stale entry
    # plus one new one
    new, stale = _baseline.split("content-depth", keys, normalise=_without_count)
    findings = [item for item in findings if _key(item) in new]

    if args.json:
        print(
            json.dumps(
                {
                    "count": len(findings),
                    "by_kind": by_kind,
                    "new": len(new),
                    "stale": sorted(stale),
                    "findings": findings[:120],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if not findings else 1

    if not findings:
        print("✅ 内容深度检查通过（前提顺序/术语覆盖/摘录新鲜度/练习指向）")
        return 0
    print(
        f"内容深度问题 {len(findings)} 处："
        + "  ".join(f"{k}={v}" for k, v in sorted(by_kind.items()))
    )
    if stale:
        print(f"  基线中有 {len(stale)} 项已不再出现（可用 --update-baseline 收缩）")
    for item in findings[:15]:
        print(f"  {item['file']}:{item['line']}  [{item['kind']}] {item['detail']}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
