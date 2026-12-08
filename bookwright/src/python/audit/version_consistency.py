#!/usr/bin/env python3
"""Keep the three versions coherent: tool, analyzed source, document.

  TOOL    lib/_version.py (or base.json [sources].tool_version) — semver
  SOURCE  base.json [sources].version or the source manifest (pom/pyproject/Cargo)
  DOC     book.toml [book].version — also written into management doc headers

Checks
  VERSION   tool/doc resolve and are non-empty; source resolves (warning if not)
  DOC_HEAD  every management document declares the software version (and only
            that one): the tool version lives in lib/_version.py, the book
            version in book.toml
  NAME      the book title is the single source: the delivery-facing management
            documents are titled after it, and the display fields in the config
            carry it too
  SOFTWARE  the toolchain name is the single source: every management and user
            document names it, and no program spells it out by hand
  COVER     the cover's "版本 vX" line repeats the configured document version
  SOURCE    the analysed source version is stated once (on the cover, and as the
            {{source_version}} token elsewhere): a chapter that repeats the literal
            cannot be updated when the tree moves, and drifts silently
  BOOKNAME  the two names stay apart: the tool documents never name one book,
            and the book never names the tool
  MANIFEST  the merged Markdown manifest line matches the current trio
  STAMP     each reading says which bytes it was taken against
            (`source=<version>@<digest8>`): a missing or stale one is reported, not red

Usage:
  python version_consistency.py
  python version_consistency.py --json
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _facts, _fsutil, _source_state
from lib._book_versions import source_stamp

DOC_HEAD_RE = re.compile(r"^\s*>?\s*版本\s*[:：]\s*v?([\d.]+(?:-dev)?)", re.MULTILINE)
MANIFEST_RE = re.compile(r"<!-- versions: tool=(\S+) source=(\S+) doc=(\S+) -->")
# A heading that names a version is a declaration nothing compares. The `> 版本：` header
# is read; the version history is the one document whose headings are versions on purpose.
HEADING_RE = re.compile(r"^#{1,6}\s+(.+)$", re.MULTILINE)
HEADING_VERSION_RE = re.compile(r"\bv\d+\.\d+(?:\.\d+)?(?:-dev)?\b|\b\d+\.\d+(?:\.\d+)?-dev\b")
VERSION_HISTORY_DOC = "changelog.md"


def management_docs() -> list[str]:
    """The documents that carry a version header.

    `bookwright/README.md` is the toolchain's front door and `CLAUDE.md` is where the agents
    working on it start; both state the version a reader is looking at, so they are held to
    the same rule as the management documents: one version, declared once, and it must be the
    one `TOOL_VERSION` says.
    """
    directory = os.path.join(_config.DOCS_DIR, "managements")
    roots = [os.path.join(_config.TOOLCHAIN_ROOT, name) for name in ("README.md", "CLAUDE.md")]
    docs = sorted(glob.glob(os.path.join(directory, "*.md")))
    return [*[path for path in roots if os.path.isfile(path)], *docs]


def doc_versions() -> list[dict]:
    """Management documents and the version each one declares."""
    findings = []
    for path in management_docs():
        match = DOC_HEAD_RE.search(_fsutil.read_text(path))
        findings.append(
            {
                "file": os.path.relpath(path, _config.TOOLCHAIN_ROOT),
                "version": match.group(1) if match else None,
            }
        )
    return findings


def heading_version_problems() -> list[str]:
    """A version in a heading is a second declaration that nothing reads.

    `> 版本：vX` is parsed and compared against `TOOL_VERSION`, so it cannot drift
    unnoticed; a title that repeats the version is a copy with no such reader. README's
    title sat at `v0.5` while the header said `v0.8-dev` for exactly this reason. The
    changelog is exempt: naming past versions in its headings is what it is for.
    """
    problems: list[str] = []
    for path in management_docs():
        if os.path.basename(path) == VERSION_HISTORY_DOC:
            continue
        rel = os.path.relpath(path, _config.TOOLCHAIN_ROOT)
        for heading in HEADING_RE.findall(_fsutil.read_text(path)):
            match = HEADING_VERSION_RE.search(heading)
            if match:
                problems.append(
                    f"{rel}: heading {heading.strip()!r} states a version "
                    f"({match.group(0)}); the '> 版本：' header is the only declaration"
                )
    return problems


# Documents of the toolchain itself. They describe the tool, so they must not
# hardcode one book's name: the book name is data (book.toml), and the same
# documents have to serve the next book unchanged.
TOOL_DOC_SUBDIRS = ("managements", "manuals")
# Config fields that are shown to a reader of the book and must carry the title.
TITLE_FIELDS = ("display_title_zh", "publisher", "running_head")


def spellings(text: str, name: str) -> bool:
    """Whether ``text`` spells ``name`` as a name rather than as a path prefix.

    The toolchain directory and the toolchain name are the same word, so a
    docstring that points at ``bookwright/src/...`` names a location; only the
    bare word is the display name that must come from lib._version.
    """
    return re.search(rf"{re.escape(name)}(?!/)", text) is not None


def software_problems() -> list[str]:
    """The toolchain names itself in one place; every surface repeats that name."""
    from lib._version import APP_NAME, APP_NAME_ZH

    problems: list[str] = []
    doc_dirs = (
        os.path.join(_config.DOCS_DIR, "managements"),
        os.path.join(_config.DOCS_DIR, "manuals"),
    )
    docs = [os.path.join(_config.TOOLCHAIN_ROOT, "README.md")]
    for directory in doc_dirs:
        if os.path.isdir(directory):
            docs += sorted(glob.glob(os.path.join(directory, "*.md")))
    # a book without documentation yet (a fresh scaffold, a test fixture) has no
    # surfaces to keep in sync; only what exists is checked
    docs = [path for path in docs if os.path.isfile(path)]
    if not docs:
        return problems
    for path in docs:
        text = _fsutil.read_text(path)
        rel = os.path.relpath(path, _config.TOOLCHAIN_ROOT)
        if APP_NAME not in text:
            problems.append(f"{rel}: does not name the software ({APP_NAME})")
        if APP_NAME_ZH not in text:
            problems.append(f"{rel}: does not carry the Chinese software name ({APP_NAME_ZH})")
    # No program may hardcode the name: it lives in lib/_version.py and is read
    # through _config.app_name()/app_title().
    src_root = os.path.join(_config.TOOLCHAIN_ROOT, "src", "python")
    for path in glob.glob(os.path.join(src_root, "**", "*.py"), recursive=True):
        if path.endswith(os.path.join("lib", "_version.py")):
            continue
        source = _fsutil.read_text(path)
        if spellings(source, APP_NAME) or spellings(source, APP_NAME_ZH):
            problems.append(
                f"{os.path.relpath(path, _config.TOOLCHAIN_ROOT)}: spells the "
                f"software name; read it from lib._version instead"
            )
    return problems


def title_problems() -> list[str]:
    """The tool's documents must stay book-agnostic; the config stays coherent."""
    title = _config.TITLE
    problems: list[str] = []
    if not title:
        return ["book.toml [book].title is empty"]
    for directory in TOOL_DOC_SUBDIRS:
        root = os.path.join(_config.DOCS_DIR, directory)
        for path in glob.glob(os.path.join(root, "**", "*.md"), recursive=True):
            if title in _fsutil.read_text(path):
                rel = os.path.relpath(path, _config.TOOLCHAIN_ROOT)
                problems.append(
                    f"{rel}: names one particular book; the tool documents must stay book-agnostic"
                )
    readme = os.path.join(_config.TOOLCHAIN_ROOT, "README.md")
    if os.path.isfile(readme) and title in _fsutil.read_text(readme):
        problems.append("README.md: names one particular book; keep it in book.toml")
    # the display fields are configuration for a book, so they must agree with it
    for field in TITLE_FIELDS:
        value = _config.project(field)
        if value and title not in value:
            problems.append(
                f"book.toml [project].{field} = {value!r} does not carry the book title {title!r}"
            )
    return problems


COVER_VERSION_RE = re.compile(r"版本\s+v([\d.]+(?:-dev)?)")


def _table_row(text: str, label: str) -> str:
    """The value cell of one `| label | value |` row, or '' when the row is absent."""
    if not label:
        return ""
    match = re.search(rf"^\|\s*{re.escape(label)}\s*\|\s*(.*?)\s*\|$", text, flags=re.MULTILINE)
    return match.group(1) if match else ""


def _row_count(cell: str) -> int:
    digits = re.sub(r"[^\d]", "", cell)
    return int(digits) if digits else 0


def source_info_problems(text: str, label: str) -> list[str]:
    """The cover's source-info table repeats what the digest measured, not what it once saw.

    `cover.py` writes those rows from the inventory and the source trees, so a row that
    disagrees with the inventory means the cover was edited by hand — and the first page
    of every artifact would then state the wrong version for the analyzed tree.
    """
    rows = _config.book_section("cover")
    if not rows:
        return []
    # the manuscript holds tokens, the artifact holds the numbers: judge what a reader
    # would see, and leave an unresolved token visible in the message (that is a real
    # finding — nothing filled it)
    text = _facts.fill(text)
    problems: list[str] = []
    version = _source_state.source_version()
    version_row = str(rows.get("version_row") or "")
    shown = _table_row(text, version_row)
    if shown and version and shown != version:
        problems.append(f"{label}: 源代码信息「{version_row}」= {shown}，源树为 {version}")
    inventory_path = _config.state_path("source-inventory.json")
    if not os.path.isfile(inventory_path):
        return problems
    try:
        totals = (json.loads(_fsutil.read_text(inventory_path)) or {}).get("totals") or {}
    except (OSError, ValueError):
        return problems
    for key, field in (("files_row", "files"), ("lines_row", "lines")):
        row = str(rows.get(key) or "")
        shown = _table_row(text, row)
        measured = int(totals.get(field) or 0)
        if shown and measured and _row_count(shown) != measured:
            problems.append(f"{label}: 源代码信息「{row}」= {shown}，清单为 {measured:,}")
    return problems


def rendered_cover_line() -> str:
    """The cover's `版本 ...` line as the artifact carries it, '' when nothing was rendered."""
    path = _config.merged_md()
    if not os.path.isfile(path):
        return ""
    for line in _fsutil.read_lines(path):
        if line.startswith("版本 v"):
            return line
    return ""


def cover_problems() -> list[str]:
    """The cover is a display surface: its version is the configured one.

    The manuscript writes `{{book_version}}` and the merge fills it, so the value worth
    judging is the one the artifact carries — the manuscript itself holds no number to
    compare. A cover that still spells the version out is judged where it stands.
    """
    path = _config.manuscript("cover.md")
    if not os.path.isfile(path):
        return []
    text = _fsutil.read_text(path)
    if "版本" not in text:
        return []
    label = os.path.relpath(path, _config.TOOLCHAIN_ROOT)
    if "{{book_version}}" in text:
        shown = rendered_cover_line()
        if not shown:
            return []  # nothing rendered yet; `token_problems` speaks for the tokens
        match = COVER_VERSION_RE.search(shown)
        if match is None:
            return [f'{label}: no "版本 vX" line in the rendered cover']
        if match.group(1) != _config.VERSION:
            return [f"{label}: renders v{match.group(1)}, config says v{_config.VERSION}"]
        return source_info_problems(text, label)
    match = COVER_VERSION_RE.search(text)
    if match is None:
        return [f'{label}: no "版本 vX" line']
    if match.group(1) != _config.VERSION:
        return [f"{label}: shows v{match.group(1)}, config says v{_config.VERSION}"]
    return source_info_problems(text, label)


# A version copied into the identity pages goes stale the moment the tree moves; the
# manuscript writes `{{source_version}}` / `{{book_version}}` and the merge fills them.
LITERAL_VERSION_RE = re.compile(r"\b\d+\.\d+\.\d+(?:-SNAPSHOT)?\b")
# the label may be emphasised: `**本书版本**: v5.6` still counts
LITERAL_BOOK_VERSION_RE = re.compile(r"版本\D{0,10}v\d+\.\d+")


def identity_page_problems() -> list[str]:
    """Cover and front matter name no version by hand: only the tokens do."""
    # cover.md is the generated table's home (checked against the inventory below), so the
    # hand-written rule belongs to the front matter, where the prose lives.
    folder = os.path.join(_config.MANUSCRIPT_DIR, "front")
    if not os.path.isdir(folder):
        return []
    pages = [os.path.join(folder, name) for name in sorted(glob.glob(os.path.join(folder, "*.md")))]
    problems: list[str] = []
    for path in pages:
        if not os.path.isfile(path):
            continue
        label = os.path.relpath(path, _config.TOOLCHAIN_ROOT)
        for lineno, line in enumerate(_fsutil.read_lines(path), start=1):
            if LITERAL_VERSION_RE.search(line) and "{{" not in line:
                problems.append(f"{label}:{lineno}: 手写版本号，改用 {{{{source_version}}}}")
            elif LITERAL_BOOK_VERSION_RE.search(line) and "{{" not in line:
                problems.append(f"{label}:{lineno}: 手写书籍版本，改用 {{{{book_version}}}}")
    return problems


def token_problems() -> list[str]:
    """The merged document carries no `{{...}}`: a name nothing resolves is a blank page."""
    path = _config.merged_md()
    if not os.path.isfile(path):
        return []
    left = _facts.remaining(_fsutil.read_text(path))
    if not left:
        return []
    return [f"dist/{os.path.basename(path)}: 未回填的令牌 {', '.join(left)}"]


def contents_problems() -> list[str]:
    """The preface's contents table is generated, and the numbering matches the H1s.

    Labels and titles come from the manuscript, so a regenerated block differs only
    when the book changed without the block being refreshed. The numbering table is
    the input of `ingest/` and `renumber.py`, and it drifted from the H1s for six
    files before either check existed.
    """
    problems: list[str] = []
    preface = os.path.join(_config.MANUSCRIPT_DIR, "front", "preface.md")
    if os.path.isfile(preface):
        label = os.path.relpath(preface, _config.TOOLCHAIN_ROOT)
        text = _fsutil.read_text(preface)
        if _facts.CONTENTS_BEGIN not in text:
            problems.append(f"{label}: 缺少 {_facts.CONTENTS_BEGIN} 块（内容概要是生成的）")
        elif _facts.replace_contents(text) != text:
            problems.append(f"{label}: 内容概要与章节 H1 不符，跑 cover_stats 重生成")
    declared = sorted(
        {
            int(number)
            for name, numbers in _config.chapter_numbering().items()
            if name.startswith("ch")
            for number in numbers
        }
    )
    found = sorted({int(row[0]) for row in _facts.contents_rows() if row[0].isdigit()})
    if declared and declared != found:
        problems.append(
            f"book.toml [chapters.numbering] 与章节 H1 不一致：配置 {declared}，手稿 {found}"
        )
    return problems


ACK_SECTION = "## 致谢"


def _outside_acknowledgements(text: str) -> str:
    """`text` without its acknowledgements section.

    A credit is not branding: naming the tool once in 致谢 is where a book
    conventionally thanks what produced it, and that sentence is invisible to a
    reader of the body. Everywhere else the rule stands — the book speaks for itself.
    """
    start = text.find(ACK_SECTION)
    if start < 0:
        return text
    end = text.find("\n## ", start + len(ACK_SECTION))
    return text[:start] + ("" if end < 0 else text[end:])


def book_name_problems() -> list[str]:
    """The book may carry its own name anywhere; the tool's name stays out of the body.

    The cover never names the tool: it is the book's own face, and the two names are
    what a reader would confuse. The acknowledgements are the one place a credit
    belongs, so the body check skips that section instead of banning the sentence
    outright. Artifacts are not scanned separately: they carry the manuscript, and a
    second scan of rendered text only re-reported the same sentence.
    """
    from lib._version import APP_NAME, APP_NAME_ZH

    problems: list[str] = []
    cover = _config.manuscript("cover.md")
    if os.path.isfile(cover):
        text = _fsutil.read_text(cover)
        label = os.path.relpath(cover, _config.TOOLCHAIN_ROOT)
        for name in (APP_NAME, APP_NAME_ZH):
            if name in text:
                problems.append(
                    f"{label}: carries the software name {name!r}; the book speaks for itself"
                )
    body_files = sorted(
        glob.glob(os.path.join(_config.MANUSCRIPT_DIR, "**", "*.md"), recursive=True)
    )
    for path in body_files:
        if os.path.basename(path) == "cover.md":
            continue
        text = _outside_acknowledgements(_fsutil.read_text(path))
        label = os.path.relpath(path, _config.TOOLCHAIN_ROOT)
        for name in (APP_NAME, APP_NAME_ZH):
            if name in text:
                problems.append(
                    f"{label}: carries the software name {name!r} outside 致谢; "
                    "the book speaks for itself"
                )
    return problems


def source_version_repeats(version: str) -> list[str]:
    """Files outside the cover that spell out the analysed version.

    The version belongs to the cover's generated table and to the `{{source_version}}`
    token; a literal in a chapter is a number nobody updates when the tree moves, and the
    reader has no way to tell which of the two is current.
    """
    number = (version or "").split("-")[0]
    if not number or number == "unknown":
        return []
    problems: list[str] = []
    for path in sorted(
        glob.glob(os.path.join(_config.MANUSCRIPT_DIR, "**", "*.md"), recursive=True)
    ):
        if os.path.basename(path) == "cover.md":
            continue  # the generated table is where the number lives
        text = _fsutil.read_text(path)
        for index, line in enumerate(text.split("\n"), 1):
            if number in line:
                label = os.path.relpath(path, _config.TOOLCHAIN_ROOT)
                problems.append(
                    f"{label}:{index}: restates the analysed source version {version!r}; "
                    "put it on the cover table and use {{source_version}} elsewhere"
                )
    return problems


def merged_manifest() -> tuple[str, str, str] | None:
    path = _config.merged_md()
    if not os.path.isfile(path):
        return None
    match = MANIFEST_RE.search(_fsutil.read_text(path)[:4096])
    return (match.group(1), match.group(2), match.group(3)) if match else None


def _manifest_source(field: str) -> tuple[str, str]:
    """The manifest's source field as (version, digest): the digest is '' when unstamped."""
    version, _, digest = field.partition("@")
    return version, digest


def stamp_findings(versions: dict) -> list[str]:
    """Readings carry `source=<version>@<digest8>`; a missing or stale one is reported only.

    The declared version does not move when the tree's files do, so a reading without
    the digest cannot say which bytes it was taken against — that is worth saying and
    is not worth failing: an inventory written before the record existed has no digest,
    and a gate that went red on that would block a book until it re-digested. A book
    with no inventory at all is not missing a stamp, it has nothing digested yet.
    """
    source = versions.get("source")
    if not isinstance(source, str) or not source or source == "unknown":
        return []  # several trees, or none: there is no single tree to stamp
    if not os.path.isfile(_config.state_path("source-inventory.json")):
        return []
    digest = str(versions.get("source_digest") or "")
    stamp = source_stamp(source, digest)
    if not digest:
        return [f"缺戳：清单没有 source_digest，读数只能记到 {stamp}（重跑 digest 补记）"]
    manifest = merged_manifest()
    if manifest is None:
        return []  # nothing rendered: there is no reading to compare the stamp with
    recorded = _manifest_source(manifest[1])[1]
    if recorded and recorded != digest:
        return [
            f"戳不一致：dist 的清单记的是 source={manifest[1]}，当前树是 {stamp}"
            "（读数取自另一棵树，重新渲染后再引用）"
        ]
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    problems: list[str] = []
    warnings: list[str] = []
    try:
        versions = _config.versions()
    except _config.ConfigError as exc:
        # a brand-new book has no source tree yet: that is one actionable finding, not a
        # traceback in the middle of a gate run
        problems.append(f"[sources] is not configured: {exc}")
        versions = {"tool": _config.tool_version(), "doc": _config.VERSION, "source": ""}

    for name in ("tool", "doc"):
        if not versions.get(name) or versions[name] == "unknown":
            problems.append(f"{name} version is not set")
    if versions.get("source") in (None, "", "unknown"):
        warnings.append("source version could not be determined (set [sources].version)")
    warnings += stamp_findings(versions)

    problems += title_problems()
    problems += heading_version_problems()
    problems += software_problems()
    problems += cover_problems()
    problems += identity_page_problems()
    problems += contents_problems()
    problems += token_problems()
    problems += source_version_repeats(str(versions.get("source") or ""))
    problems += book_name_problems()

    for header in doc_versions():
        if header["version"] is None:
            problems.append(
                f'{header["file"]}: no "> 版本：vX" header '
                f"(must carry the software version v{versions['tool']})"
            )
        elif header["version"] != versions["tool"]:
            problems.append(
                f"{header['file']}: header v{header['version']} is not the "
                f"software version v{versions['tool']} "
                f"(the book version belongs in book.toml)"
            )

    manifest = merged_manifest()
    if manifest:
        # the analysed source is external input: when its version cannot be
        # determined, compare only the components the book owns. The source field may
        # carry the stamp's `@digest`; which bytes that digest names is what
        # `stamp_findings` reports, so only the version part is compared here.
        expected = (versions["tool"], versions["source"], versions["doc"])
        known = [index for index, value in enumerate(expected) if value and value != "unknown"]
        shown = (manifest[0], _manifest_source(manifest[1])[0], manifest[2])
        mismatch = [index for index in known if shown[index] != expected[index]]
        if mismatch:
            problems.append(f"merged Markdown manifest {manifest} != {tuple(expected)}")

    if args.json:
        print(
            json.dumps(
                {"versions": versions, "problems": problems, "warnings": warnings},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if not problems else 1

    print(f"tool {versions['tool']} | source {versions['source']} | doc {versions['doc']}")
    for warning in warnings:
        print(f"  warn  {warning}")
    if problems:
        print(f"版本不一致 {len(problems)} 处：")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("✅ 三个版本一致")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
