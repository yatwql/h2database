#!/usr/bin/env python3
"""Move finished material into ``docs/archive``: while it finishes, or whole.

Archiving happens twice in a version's life, and both shapes are one script:

* **while the version is in flight** — ``--topic`` without ``--version`` moves the
  finished iteration directories into the version directory of whatever the tree
  declares (``0.10-dev`` → ``docs/archive/v0.10/``); by default it also moves the
  ``plan-N``/``rf-N`` rows those directories name and the changelog entries naming
  them, while ``--no-ledger`` leaves every live ledger untouched;
* **when the version closes** — ``--version`` takes that version's own changelog
  section and fixed-issue table out of the live documents, snapshots the plan, and
  moves the iteration directories named by ``--topic`` in the same run.

The rule this tool enforces is mechanical only: the records land in
``docs/archive/v<major>.<minor>/``, and the live documents keep a single index line
per archived version. What counts as "finished" stays a human decision — the tool
takes the topic names it is given and never guesses, and ``--dry-run`` prints every
action without writing.

Layout produced for version ``0.1``::

    docs/archive/v0.1/
      archived_changelog.0.1.md        # the release's own section, moved
      archived_plan.0.1.md             # snapshot of plan.md at release
      archived_review-findings.0.1.md  # that version's fixed-issue table, moved
      multi-book/                      # finished iteration designs (moved whole)

Usage::

    python core/docs_archive.py --version 0.1 --dry-run
    python core/docs_archive.py --version 0.1 --topic multi-book --date 2026-11-22
    python core/docs_archive.py --topic multi-book --dry-run   # 开发中：迭代目录与目录点名的台账行一起迁
    python core/docs_archive.py --topic multi-book --no-ledger --dry-run   # 只迁迭代目录
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import shutil
import sys

_sys = sys
_sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _docs_meta, _errors, _fsutil, _mdutil  # noqa: E402
from lib._docs_meta import (  # noqa: E402
    LIVE_PLAN_RE,
    LIVE_PLAN_SECTION_RE,
    LIVE_RF_SECTION_RE,
)

ARCHIVE_REL = ("archive",)
LEDGERS = ("changelog", "plan", "review-findings")
VERSION_DIR_RE = _docs_meta.VERSION_DIR_RE
SECTION_RE = _docs_meta.LIVE_SECTION_RE
ANY_SECTION_RE = _mdutil.HEADING_LEVEL_RE[2]
RF_BLOCK_RE = _docs_meta.LIVE_RF_RE
TOPIC_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
INDEX_HEADING = "## 归档"
# A closed item is archived as a row, not as a whole section: the plan's 已完成 row and
# the finding ledger's 已修复 row are addressed by their id, and the entry that names
# that id goes with them. That is the coupling the tool keeps: 归档跟着台账走.
ITEM_ROW_RE = re.compile(r"^\|\s*`?(plan|rf)-(\d+)`?\s*\|")
ITEM_MENTION_RE = re.compile(r"`((?:plan|rf)-\d+)`")
ITEM_FILES = {"plan": "plan", "rf": "review-findings"}
ARCHIVE_HEADER_VERSION = "> 涵盖版本：{}"
ARCHIVE_HEADER_TIME = "> 归档时间：{}"
# Beijing has no daylight saving time, so a fixed offset needs no tz database.
BEIJING_TZ = datetime.timezone(datetime.timedelta(hours=8))


class ArchiveError(RuntimeError):
    """Raised when the documents are not in a state the tool can act on."""


# ---- pure helpers ----------------------------------------------------------


def today_beijing() -> str:
    """Today's date in Beijing (UTC+8), independent of the machine's timezone."""
    return datetime.datetime.now(BEIJING_TZ).date().isoformat()


def minor_of(version: str) -> str:
    """``0.1.2`` -> ``0.1``; a version without a minor part is an error."""
    parts = str(version).strip().lstrip("v").split(".")
    if len(parts) < 2 or not all(part.isdigit() for part in parts[:2]):
        raise ArchiveError(f"版本号 {version!r} 不是 X.Y[.Z] 形态")
    return f"{parts[0]}.{parts[1]}"


def version_dir_name(version: str) -> str:
    return f"v{minor_of(version)}"


def archive_names(version: str) -> dict[str, str]:
    """Archive file name per ledger, keyed by live document name."""
    minor = minor_of(version)
    return {name: f"archived_{name}.{minor}.md" for name in LEDGERS}


def render_header(version: str, today: str) -> str:
    return f"{ARCHIVE_HEADER_VERSION.format(version)}\n{ARCHIVE_HEADER_TIME.format(today)}\n"


def apply_header(text: str, version: str, today: str) -> str:
    """Append this release to the archive header, or write it when absent."""
    text = re.sub(r"^> 涵盖版本：.*$", f"> 涵盖版本：{version}", text, flags=re.M)
    text = re.sub(r"^> 归档时间：.*$", f"> 归档时间：{today}", text, flags=re.M)
    if ARCHIVE_HEADER_VERSION.format("")[:-1] not in text:
        text = render_header(version, today) + text.lstrip("\n")
    return text


def current_version() -> str:
    """The version the live documents are writing, `-dev` removed: `0.9-dev` -> `0.9`.

    Archiving finished iterations during development files them under the version the
    tree declares, so the in-flight shape needs no version on the command line.
    """
    declared = str(_config.tool_version() or "").strip()
    if not declared:
        raise ArchiveError("无法确定当前版本：TOOL_VERSION 为空")
    return heading_version(declared)


def heading_version(text: str) -> str:
    """The version a heading names, without a `v` prefix or a `-dev` suffix.

    A section is written `## [0.3-dev]` while the release is in progress; the tool
    archives it as `0.3`, and matching the raw text would skip the section entirely.
    """
    return str(text).strip().lstrip("v").removesuffix("-dev")


def _cut_section(text: str, section, version: str, archived_heading: str) -> tuple[str, str]:
    """Cut an unversioned `## …` section, filing its rows under a versioned heading.

    The live ledgers name the version in the heading only once it is released, so an
    archive taken while the version is in flight reads the plain section and files it
    under `### 本版本…（<version>）` — that is the shape the archive side always has.
    """
    following = re.search(r"^## ", text[section.end() :], re.M)
    end = section.end() + following.start() if following else len(text)
    body = text[section.end() : end]
    heading = f"{archived_heading}（{version}）"
    # The plain heading stays in the live document: it is where the next version's
    # rows go, and the version is named in the heading only at release.
    rows = [
        line
        for line in body.splitlines()
        if line.startswith("|") and not re.fullmatch(r"\|[\s\-:|]+\|", line.strip())
    ]
    if not rows:  # nothing but the header and its rule: the rows already moved
        raise ArchiveError("该小节没有可归档的行")
    kept = text[: section.end()].rstrip("\n") + "\n\n"
    return kept + text[end:].lstrip("\n"), heading + body


def split_version_section(text: str, version: str) -> tuple[str, str]:
    """Cut the ``## [<version>]`` section out; returns (rest, section)."""
    wanted = {minor_of(version), heading_version(version)}
    for match in SECTION_RE.finditer(text):
        if heading_version(match.group(1)) not in wanted:
            continue
        following = ANY_SECTION_RE.search(text, match.end())
        end = following.start() if following else len(text)
        return text[: match.start()] + text[end:], text[match.start() : end]
    raise ArchiveError(f"变更日志里没有 [{version}] 段")


def split_rf_block(text: str, version: str) -> tuple[str, str]:
    """Cut the ``### 本版本已修复（<version>）`` table out; returns (rest, block)."""
    minor = minor_of(version)
    for match in RF_BLOCK_RE.finditer(text):
        if heading_version(match.group(1)) != minor and heading_version(
            match.group(1)
        ) != heading_version(version):
            continue
        following = re.search(r"^### ", text[match.end() :], re.M)
        end = match.end() + following.start() if following else len(text)
        return text[: match.start()] + text[end:], text[match.start() : end]
    section = LIVE_RF_SECTION_RE.search(text)
    if section is not None:
        return _cut_section(text, section, version, "### 本版本已修复")
    raise ArchiveError(f"问题台账里没有「本版本已修复（{version}）」小节")


def split_plan_block(text: str, version: str) -> tuple[str, str]:
    """Cut the ``### 本版本已完成（<version>）`` table out; returns (rest, block).

    The plan used to be archived as a whole-file snapshot only, so every released
    item stayed in the live plan and the next release copied it again. The moving
    half is the same as the finding ledger's: the version's block leaves, the live
    document keeps the heading for the version in flight.

    The cut stops at the next level-2 or level-3 heading: the block is the last `###`
    of its `##` section, and a trailing `## 归档` belongs to the live document's index.
    """
    minor = minor_of(version)
    for match in LIVE_PLAN_RE.finditer(text):
        stamped = heading_version(match.group(1))
        if stamped != minor and stamped != heading_version(version):
            continue
        following = re.search(r"^#{2,3} ", text[match.end() :], re.M)
        end = match.end() + following.start() if following else len(text)
        return text[: match.start()] + text[end:], text[match.start() : end]
    section = LIVE_PLAN_SECTION_RE.search(text)
    if section is not None:
        return _cut_section(text, section, version, "### 本版本已完成")
    raise ArchiveError(f"计划里没有「本版本已完成（{version}）」小节")


def index_line(name: str, version_dir: str, note: str) -> str:
    return f"- [`{name}`](../archive/{version_dir}/{name}) — {note}"


def ensure_index(text: str, entries: list[str]) -> str:
    """Keep one ``## 归档`` section listing every archived version."""
    if not entries:
        return text
    entries = list(dict.fromkeys(entries))
    block = INDEX_HEADING + "\n" + "\n".join(entries) + "\n"
    pattern = re.compile(r"^## 归档\n(?:(?!^## ).*\n)*", re.M)
    if pattern.search(text):
        return pattern.sub(block, text, count=1)
    return text.rstrip("\n") + "\n\n" + block


# ---- actions ---------------------------------------------------------------


class ArchivePlan:
    """What the tool would do, so ``--dry-run`` and ``apply`` share one list."""

    def __init__(self, version: str, docs: str, today: str, cut_ledgers: bool = True) -> None:
        self.version = version
        self.minor = minor_of(version)
        self.docs = docs
        self.today = today
        # False is the in-flight shape (`--topic` alone): the whole-version
        # ledger sections stay live while the rows named by the topic move.
        self.cut_ledgers = cut_ledgers
        # tracking ids (plan-N / rf-N), and whether their rows move with the topic
        self.items: set[str] = set()
        self.cut_rows = False
        self.target = os.path.join(docs, "archive", version_dir_name(version))
        self.names = archive_names(version)
        self.steps: list[str] = []
        self.errors: list[str] = []

    def path(self, ledger: str) -> str:
        return os.path.join(self.target, self.names[ledger])

    def live(self, ledger: str) -> str:
        return os.path.join(self.docs, "managements", f"{ledger}.md")

    def check(self) -> None:
        if not os.path.isdir(self.docs):
            self.errors.append(f"文档目录不存在：{self.docs}")
        for ledger in LEDGERS:
            if not os.path.isfile(self.live(ledger)):
                self.errors.append(f"缺少主文档：{self.live(ledger)}")

    def describe(self) -> list[str]:
        return list(self.steps)


def build_plan(
    version: str,
    docs: str,
    topics: list[str],
    today: str,
    cut_ledgers: bool = True,
    items: set[str] | None = None,
) -> ArchivePlan:
    plan = ArchivePlan(version, docs, today, cut_ledgers)
    plan.items = set(items or ())
    plan.cut_rows = bool(plan.items) and not cut_ledgers
    plan.check()
    if plan.errors:
        return plan
    plan.steps.append(f"建立版本目录 {os.path.relpath(plan.target, docs)}")
    if cut_ledgers:
        plan.steps.append(f"迁出变更日志 [{version}] 段 → {plan.names['changelog']}")
        plan.steps.append(
            f"迁出问题台账「本版本已修复（{version}）」→ {plan.names['review-findings']}"
        )
        plan.steps.append(f"快照计划文件 → {plan.names['plan']}")
    if plan.cut_rows:
        for identifier in sorted(plan.items):
            plan.steps.append(f"迁出台账行 {identifier} 及其变更条目 → v{plan.minor}")
    for topic in topics:
        if not TOPIC_RE.match(topic):
            plan.errors.append(f"迭代目录名不合规：{topic}")
            continue
        source = os.path.join(docs, "plan", topic)
        archived = os.path.join(plan.target, topic)
        if not os.path.isdir(source):
            # Already filed under this version: a second run of the same release
            # (the work that finished afterwards) must not fail on the topics it
            # moved the first time.
            if os.path.isdir(archived):
                plan.steps.append(f"迭代目录 {topic} 已在归档中")
                continue
            plan.errors.append(f"迭代目录不存在：{os.path.relpath(source, docs)}")
            continue
        plan.steps.append(f"移动迭代目录 {topic} → {version_dir_name(version)}/{topic}")
    plan.steps.append("刷新三份主文档的「## 归档」索引")
    return plan


def _move_section(plan: ArchivePlan, name: str, splitter) -> None:
    """Move one ledger section into the archive and leave the rest live.

    Idempotent: a second run finds the section gone and keeps what is already
    archived instead of failing.
    """
    live_text = _fsutil.read_text(plan.live(name))
    try:
        rest, section = splitter(live_text, plan.version)
    except ArchiveError:
        # second run: the section already moved, nothing left to take
        if not os.path.isfile(plan.path(name)):
            raise
        rest, section = live_text, ""
    section = re.sub(r"^## \[[^\]]+\]", f"## [{plan.version}]", section, count=1, flags=re.M)
    existing = _fsutil.read_text(plan.path(name)) if os.path.isfile(plan.path(name)) else ""
    body = existing if section.strip() in existing else existing + "\n" + section
    _fsutil.write_text(plan.path(name), apply_header(body, plan.version, plan.today))
    _fsutil.write_text(plan.live(name), rest)


def _move_topics(plan: ArchivePlan, topics: list[str]) -> None:
    for topic in topics:
        source = os.path.join(plan.docs, "plan", topic)
        destination = os.path.join(plan.target, topic)
        if os.path.isdir(destination):
            continue
        try:
            shutil.move(source, destination)
        except OSError as exc:
            raise ArchiveError(f"无法移动 {topic}：{exc}") from exc


def _refresh_indexes(plan: ArchivePlan) -> None:
    """Every ledger's archive index lists the versions now under data/archive."""
    try:
        archived = sorted(os.listdir(os.path.join(plan.docs, "archive")))
    except OSError as exc:
        raise ArchiveError(f"无法读取归档目录：{exc}") from exc
    versions = sorted(
        (
            name
            for name in archived
            if os.path.isdir(os.path.join(plan.docs, "archive", name))
            and VERSION_DIR_RE.match(name)
        ),
        key=lambda name: tuple(
            int(part) if part.isdigit() else 0 for part in name.lstrip("v").split(".")
        ),
    )
    # Each ledger indexes its own archived file: a changelog entry under the finding
    # ledger points at a file that ledger never wrote, which is what the archive gate
    # reports as a missing index line.
    for ledger in LEDGERS:
        entries = [
            index_line(archive_names(name.lstrip("v"))[ledger], name, name.lstrip("v"))
            for name in versions
        ]
        path = plan.live(ledger)
        _fsutil.write_text(path, ensure_index(_fsutil.read_text(path), entries))


TMP_PATH_RE = re.compile(r"`?data/tmp(?:/[A-Za-z0-9_.*{}/-]+)?/?`?")


def _archived_topic_versions(docs: str) -> dict[str, str]:
    """topic -> its archive version directory name (latest version wins)."""
    root = os.path.join(docs, "archive")
    out: dict[str, str] = {}
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return out
    for name in names:
        version_dir = os.path.join(root, name)
        if not (VERSION_DIR_RE.match(name) and os.path.isdir(version_dir)):
            continue
        try:
            entries = sorted(os.listdir(version_dir))
        except OSError:
            continue
        for entry in entries:
            if os.path.isdir(os.path.join(version_dir, entry)):
                out[entry] = name
    return out


def rewrite_archived_refs(text: str, docs: str, version: str) -> str:
    """Point moved-topic references at docs/archive and drop transient tmp citations."""
    versions = _archived_topic_versions(docs)
    for topic, version_dir in versions.items():
        target = f"docs/archive/{version_dir}/{topic}/"
        text = text.replace(f"docs/plan/{topic}/", target)
    current = f"v{version}"
    for topic in list(versions):
        if os.path.isdir(os.path.join(docs, "archive", current, topic)):
            text = text.replace(f"docs/archive/{versions[topic]}/{topic}/", f"docs/archive/{current}/{topic}/")
    return TMP_PATH_RE.sub("本地临时验证记录", text)


def _sanitize_archives(plan: ArchivePlan) -> None:
    for folder, _dirs, files in os.walk(plan.target):
        for name in files:
            if not name.endswith(".md"):
                continue
            path = os.path.join(folder, name)
            text = _fsutil.read_text(path)
            updated = rewrite_archived_refs(text, plan.docs, plan.version)
            if updated != text:
                _fsutil.write_text(path, updated)


def apply_plan(plan: ArchivePlan, topics: list[str]) -> None:
    """Perform the moves. Every write is idempotent: running twice changes nothing."""
    if plan.errors:
        raise ArchiveError("; ".join(plan.errors))
    _fsutil.ensure_dir(os.path.join(plan.target, plan.names["changelog"]))
    _move_items(plan)

    if plan.cut_ledgers:
        _move_ledgers(plan)

    _move_topics(plan, topics)
    _sanitize_archives(plan)
    _refresh_indexes(plan)


def collect_items(paths: list[str]) -> set[str]:
    """The ids an iteration's own documents name — the rows that belong to it."""
    ids: set[str] = set()
    for path in paths:
        if os.path.isfile(path):
            ids |= set(ITEM_MENTION_RE.findall(_fsutil.read_text(path)))
    return ids


def _cut_rows(text: str, ids: set[str]) -> tuple[str, list[str]]:
    """Drop the rows whose id is in `ids`; returns (rest, rows)."""
    keep, moved = [], []
    for line in text.splitlines():
        match = ITEM_ROW_RE.match(line)
        if match and f"{match.group(1)}-{match.group(2)}" in ids:
            moved.append(line)
        else:
            keep.append(line)
    return "\n".join(keep), moved


def _cut_bullets(text: str, ids: set[str]) -> tuple[str, list[str]]:
    """Drop the changelog entries that name an archived id."""
    keep, moved = [], []
    for line in text.splitlines():
        mentioned = set(re.findall(r"(?<![A-Za-z0-9_-])((?:plan|rf)-\d+)(?!\d)", line))
        if line.startswith("- **") and mentioned & ids:
            moved.append(line)
        else:
            keep.append(line)
    return "\n".join(keep), moved


def _append_rows(
    path: str, heading: str, rows: list[str], header: str, today: str, version: str
) -> None:
    """Append rows under `heading`, creating it with `header` when it is not there."""
    existing = _fsutil.read_text(path) if os.path.isfile(path) else ""
    payload = "\n".join(rows)
    if payload in existing:
        return
    if heading not in existing:
        block = f"{heading}\n\n{header}\n{payload}\n"
        existing = existing.rstrip("\n") + "\n\n" + block
    else:
        # insert at the end of that section (just before the next heading)
        start = existing.index(heading) + len(heading)
        following = re.search(r"^#{2,3} ", existing[start:], re.M)
        end = start + following.start() if following else len(existing)
        section = existing[start:end].rstrip("\n")
        existing = existing[:start] + section + "\n" + payload + "\n" + existing[end:]
    _fsutil.write_text(path, apply_header(existing, version, today))


def _move_items(plan: ArchivePlan) -> None:
    """Archive the rows an iteration owns, and the entries that name them."""
    if not plan.cut_rows or not plan.items:
        return
    for kind, ledger in ITEM_FILES.items():
        path = plan.live(ledger)
        rest, rows = _cut_rows(_fsutil.read_text(path), plan.items)
        if not rows:
            continue
        heading = f"### 本版本已完成（{plan.minor}）"
        header = "| # | 项 | 验收 |\n| --- | --- | --- |"
        if kind == "rf":
            heading = f"### 本版本已修复（{plan.minor}）"
            header = "| # | 问题 | 修复方向 | 证据 |\n| --- | --- | --- | --- |"
        _append_rows(plan.path(ledger), heading, rows, header, plan.today, plan.version)
        _fsutil.write_text(path, rest)
    rest, bullets = _cut_bullets(_fsutil.read_text(plan.live("changelog")), plan.items)
    if bullets:
        heading = f"## [{plan.minor}-dev]（已归档）"
        _append_rows(plan.path("changelog"), heading, bullets, "", plan.today, plan.version)
        _fsutil.write_text(plan.live("changelog"), rest)


def _move_ledgers(plan: ArchivePlan) -> None:
    """The whole-version half: the three ledgers leave the live documents."""
    _move_section(plan, "changelog", split_version_section)
    _move_section(plan, "review-findings", split_rf_block)
    # The plan is archived as a snapshot — the file as it stood at release — and the
    # finished block is cut from the live document in the same step, or every release
    # would copy the same rows again
    live = _fsutil.read_text(plan.live("plan"))
    snapshot = plan.path("plan")
    first_run = not os.path.isfile(snapshot)
    if first_run:
        _fsutil.write_text(snapshot, apply_header(live, plan.version, plan.today))
    block = ""
    try:
        rest, block = split_plan_block(live, plan.version)
    except ArchiveError:
        # a second run: the block is already in the archive, so the live side has
        # nothing left to cut. A first run that cannot find it is a real error.
        if first_run:
            raise
        rest = live
    _fsutil.write_text(plan.live("plan"), rest)
    if not first_run and block.strip():
        # A version can be archived more than once: the work that finished after the
        # first cut belongs to the same version, so the rows are appended to the
        # snapshot rather than dropped. Filing them twice is the failure mode, so the
        # check is on the rows themselves.
        archived = _fsutil.read_text(snapshot)
        if block.strip() not in archived:
            _fsutil.write_text(
                snapshot,
                apply_header(archived.rstrip("\n") + "\n\n" + block, plan.version, plan.today),
            )


# ---- cli -------------------------------------------------------------------


def _topic_items(docs: str, topics: list[str]) -> set[str]:
    """The ids each finished iteration's own documents name."""
    items: set[str] = set()
    for topic in topics:
        folder = os.path.join(docs, "plan", topic)
        try:
            names = sorted(os.listdir(folder))
        except OSError:  # a directory that vanished mid-run has no ids to collect
            continue
        items |= collect_items([os.path.join(folder, name) for name in names])
    return items


def _plan_for(args, docs: str, today: str) -> ArchivePlan:
    """The one place that decides which ledger rows travel with the topics."""
    version = args.version or current_version()
    rows = not args.version and not args.no_ledger
    items = set(args.item) | (_topic_items(docs, args.topic) if rows else set())
    return build_plan(
        version,
        docs,
        args.topic,
        today,
        cut_ledgers=bool(args.version) and not args.no_ledger,
        items=items if rows else set(),
    )


def _archive_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="把台账与完成的迭代设计移入 docs/archive")
    parser.add_argument(
        "--version",
        default="",
        help="整版归档的工具版本，如 0.10（开发中的 0.10-dev 也给 0.10）；省略时按当前开发版本归档 --topic 指定的迭代目录与台账行",
    )
    parser.add_argument(
        "--topic",
        action="append",
        default=[],
        help="已完成的迭代目录名（可重复），由人指定；默认连同目录文档里点名的 plan-N/rf-N 台账行与变更条目一起迁出",
    )
    parser.add_argument(
        "--item",
        action="append",
        default=[],
        help="要一并归档的台账编号，如 plan-73 / rf-385（可重复）；默认从 --topic 目录里自动收集",
    )
    parser.add_argument(
        "--no-ledger", action="store_true", help="只迁迭代目录，台账与变更日志一个字不动"
    )
    parser.add_argument(
        "--date", default="", help="归档日期 YYYY-MM-DD，缺省为北京时间（UTC+8）今天"
    )
    parser.add_argument("--dry-run", action="store_true", help="只打印动作，不写文件")
    parser.add_argument("--docs", default="", help="文档目录，缺省取 [paths].docs")
    return parser


def main(argv: list[str] | None = None) -> int:
    _fsutil.pin_stdout_utf8()
    args = _archive_parser().parse_args(argv)

    if not args.version and not args.topic:
        print("error: 需要 --version（整版归档）或至少一个 --topic（迁迭代目录与目录点名的台账行）")
        return 2
    docs = args.docs or _config.DOCS_DIR
    today = args.date or today_beijing()
    try:
        plan = _plan_for(args, docs, today)
    except ArchiveError as exc:
        print(f"error: {exc}")
        return 2
    for error in plan.errors:
        print(f"error: {error}")
    if plan.errors:
        return 2
    for step in plan.describe():
        print(("would " if args.dry_run else "") + step)
    if args.dry_run:
        return 0
    try:
        apply_plan(plan, args.topic)
    except ArchiveError as exc:
        print(f"error: {exc}")
        return 2
    target = os.path.relpath(plan.target, docs)
    if plan.cut_ledgers:
        print(f"已归档 {plan.version} → {target}")
    elif plan.cut_rows:
        print(f"已归档迭代目录 → {target}（台账行与变更条目一并迁出）")
    else:
        print(f"已归档迭代目录 → {target}（台账未动）")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main))
