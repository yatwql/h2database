#!/usr/bin/env python3
"""Build a scoped review packet: only the failures, only the lines around them.

The manuscript is several megabytes; a review that reads it whole burns tokens on
text that already passes every gate. This command runs the JSON-capable gates,
keeps the failing items, and emits a compact packet with a few lines of context
around each failure — the unit an LLM (or a reviewer) actually needs.

With `--chapter <file>` it builds the other packet a review needs: a self-contained
single-chapter packet for blind diagnosis. It inlines the target chapter, the
end-of-book glossary, read-only snapshots of the chapters the target explicitly
references (`第N章`), the book-level map/TOC and the source lines cited by
`file:line` coordinates. Only those whitelisted inputs are read: no benchmark
report, automatic score, gate verdict or other review reaches the packet.

Nothing here decides anything: the gates already decided. The packet only makes
the decision cheap to act on, and an audit script writes no files — redirect the
output to `data/tmp/<batch>/packet.md`.

Usage:
  python review_packet.py > bookwright/logs/review-packet.md
  python review_packet.py --json             # summary only (counts per gate)
  python review_packet.py --gates content_depth,structure --context 3
  python review_packet.py --max-bytes 60000  # cap the packet size
  python review_packet.py --chapter <file> > data/tmp/<batch>/packet.md
  python review_packet.py --chapter <file> --json  # input manifest (digests)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _excerpt, _fsutil, _log, _mdfigures, _mdutil

LOG = _log.get_logger("review_packet")
TOOLS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIT_DIR = os.path.join(TOOLS_DIR, "audit")
DEFAULT_GATES = ("content_depth", "structure", "captions", "style_rules")
GATE_PACKET_BYTES = 120000
CHAPTER_PACKET_BYTES = 0  # single-chapter packets are complete by default; 0 = no cap
SOURCE_CONTEXT_LINES = 3
SOURCE_LIST_LIMIT = 200
BARE_SOURCE_MAX_LINES = 40
SKIP_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "__pycache__",
        ".venv",
        "venv",
        "node_modules",
        "target",
        "build",
        "dist",
    }
)
FENCE_RE = _mdutil._FENCE_RE
HEADING_RE = _mdutil.HEADING_LINE_RE
NUMBERED_H1_RE = re.compile(r"^第(\d+)章\s*(.*)$")

# gate -> the JSON keys that carry individual findings
FINDING_KEYS = ("problems", "findings", "violations", "issues")


def run_gate(name: str) -> list[dict]:
    """Run one gate with --json and return its findings as flat records.

    A gate that passes contributes nothing: its accepted backlog is already
    reviewed, and shipping it in the packet would only dilute the failures.
    """
    path = os.path.join(AUDIT_DIR, f"{name}.py")
    if not os.path.exists(path):
        return []
    proc = subprocess.run(
        [sys.executable, path, "--json"], cwd=TOOLS_DIR, capture_output=True, text=True, check=False
    )
    if proc.returncode == 0:
        return []
    if not proc.stdout.strip():
        LOG.debug("gate %s produced no JSON (rc=%s)", name, proc.returncode)
        return []
    text = proc.stdout[proc.stdout.find("{") :] if "{" in proc.stdout else ""
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        # Some gates are aggregate reports without a JSON schema; their FAIL
        # lines are still actionable, so keep them as plain findings.
        return [
            {"gate": name, "message": line.strip()[len("FAIL: ") :]}
            for line in proc.stdout.splitlines()
            if line.strip().startswith("FAIL:")
        ]
    records: list[dict] = []
    items = payload if isinstance(payload, list) else []
    if isinstance(payload, dict):
        for key in FINDING_KEYS:
            value = payload.get(key)
            if isinstance(value, list):
                items = items + value
    for item in items:
        if isinstance(item, str):
            records.append({"gate": name, "message": item})
        elif isinstance(item, dict):
            records.append({"gate": name, **item})
    return records


def locate(record: dict) -> tuple[str | None, int | None]:
    """(relative manuscript path, line) for a finding, best effort."""
    name = record.get("file") or record.get("path")
    line = record.get("line") or record.get("lineno")
    if not name:
        return None, None
    base = name if os.path.isabs(name) else None
    for root in (_config.MANUSCRIPT_DIR, _config.TOOLCHAIN_ROOT):
        candidate = base or os.path.join(root, name)
        if os.path.exists(candidate):
            return os.path.relpath(candidate, _config.TOOLCHAIN_ROOT).replace(os.sep, "/"), line
    return None, line


def excerpt(path: str, line: int | None, context: int) -> str:
    if line is None:
        return ""
    lines = _fsutil.read_lines(os.path.join(_config.TOOLCHAIN_ROOT, path))
    start = max(1, line - context)
    end = min(len(lines), line + context)
    out = []
    for number in range(start, end + 1):
        marker = ">" if number == line else " "
        out.append(f"{marker}{number:>6}| {lines[number - 1][:200]}")
    return "\n".join(out)


def build(gates: tuple[str, ...], context: int, max_bytes: int) -> str:
    records: list[dict] = []
    for gate in gates:
        records += run_gate(gate)
    if not records:
        return "# 复核包\n\n门禁全部通过，无需复核。\n"
    grouped: dict[str, list[dict]] = {}
    unplaced: list[dict] = []
    for record in records:
        path, line = locate(record)
        if path is None:
            unplaced.append(record)
            continue
        grouped.setdefault(path, []).append({**record, "line": line})
    chunks: list[str] = []
    size = 0
    chunks.append(
        f"# 复核包\n\n门禁失败 {len(records)} 项，按文件归并。每项只带 {context} 行上下文。\n"
    )
    for path in sorted(grouped):
        items = grouped[path]
        section = [f"\n## {path}（{len(items)} 项）\n"]
        for record in items:
            summary = record.get("message") or record.get("detail") or ""
            section.append(
                f"\n- [{record['gate']}] {record.get('kind', '')} "
                f"L{record.get('line')}: {str(summary)[:160]}\n"
            )
            body = excerpt(path, record.get("line"), context)
            if body:
                section.append(f"\n```\n{body}\n```\n")
        text = "".join(section)
        if size + len(text) > max_bytes:
            chunks.append("\n> 已达 --max-bytes 上限，其余文件未纳入；收紧 --gates 或调大上限。\n")
            break
        chunks.append(text)
        size += len(text)
    if unplaced:
        chunks.append(f"\n## 未定位到文件的发现（{len(unplaced)} 项）\n")
        for record in unplaced[:50]:
            summary = record.get("message") or record.get("detail") or ""
            chunks.append(f"- [{record['gate']}] {str(summary)[:160]}\n")
    return "".join(chunks)


def _sha256(path: str) -> str:
    """Hex digest of a file's bytes: the identity a reviewer records for an input."""
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                digest.update(chunk)
    except OSError:
        return ""
    return digest.hexdigest()


def _reader_text(path: str) -> str:
    """Reader-facing copy of one manuscript file: internal refresh markers removed."""
    return _mdfigures.strip_internal_markers(_fsutil.read_text(path))


def _headings(text: str) -> list[tuple[int, str]]:
    """(level, title) for every Markdown heading outside a fenced block."""
    found: list[tuple[int, str]] = []
    fenced = False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        match = HEADING_RE.match(line)
        if match:
            found.append((len(match.group(1)), match.group(2).strip()))
    return found


def _numbered_h1(headings: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """(chapter number, title) for `# 第N章 ...` headings, in reading order."""
    found: list[tuple[int, str]] = []
    for level, title in headings:
        if level != 1:
            continue
        match = NUMBERED_H1_RE.match(title)
        if match:
            found.append((int(match.group(1)), match.group(2).strip()))
    return found


def _chapter_catalog(cfg) -> list[dict]:
    """Body chapters in reading order, with the numbering and titles read from disk."""
    numbering = cfg.chapter_numbering()
    rows: list[dict] = []
    for path in cfg.chapter_files(include_cover=False):
        name = os.path.basename(path)
        if not os.path.isfile(path):
            continue
        text = _reader_text(path)
        headings = _headings(text)
        numbered = _numbered_h1(headings)
        numbers = [number for number, _title in numbered]
        if not numbers:
            numbers = [int(number) for number in numbering.get(name, [])]
        title = (
            numbered[0][1]
            if numbered
            else next((value for level, value in headings if level == 1), name)
        )
        rows.append(
            {
                "name": name,
                "path": path,
                "text": text,
                "numbers": numbers,
                "title": title,
                "headings": headings,
            }
        )
    return rows


def _first_heading(path: str) -> str:
    """The first heading of a front/back-matter file, or its file name."""
    headings = _headings(_reader_text(path))
    return headings[0][1] if headings else os.path.basename(path)


def _input_record(role: str, display: str, path: str, **extra: object) -> dict:
    """One whitelisted input: role, relative path, byte count and digest."""
    return {
        "role": role,
        "path": display,
        "bytes": os.path.getsize(path),
        "sha256": _sha256(path),
        **extra,
    }


def _derived_record(role: str, display: str, text: str) -> dict:
    """Digest of a packet section generated from the book without a single source file."""
    payload = text.encode("utf-8")
    return {
        "role": role,
        "path": display,
        "bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def _resolve_chapter(cfg, value: str) -> str:
    """Validate the requested chapter file against the book's chapter table."""
    name = os.path.basename(str(value or "").strip())
    if not name:
        raise _errors.ToolError("error: --chapter needs a chapter file name", 2)
    if name not in cfg.chapter_names(include_cover=False):
        raise _errors.ToolError(f"error: unknown chapter {name!r}", 2)
    if not os.path.isfile(cfg.manuscript(name)):
        raise _errors.ToolError(f"error: chapter file missing: {name}", 2)
    return name


def _book_map(cfg, catalog: list[dict], target: str) -> str:
    """Book-level map/TOC: front matter, every chapter in order, back matter."""
    lines = ["## 书级地图 / 目录（只读）", ""]
    for path in cfg.front_matter():
        if os.path.isfile(path):
            lines.append(f"- 前置：`{cfg.manuscript_rel(path)}` — {_first_heading(path)}")
    for row in catalog:
        numbers = "/".join(str(number) for number in row["numbers"])
        prefix = f"第{numbers}章 " if numbers else ""
        mark = "（目标章）" if row["name"] == target else ""
        lines.append(f"- {prefix}`{row['name']}` — {row['title']}{mark}")
    for path in cfg.back_matter():
        if os.path.isfile(path):
            lines.append(f"- 书末：`{cfg.manuscript_rel(path)}` — {_first_heading(path)}")
    return "\n".join(lines) + "\n"


def _glossary_section(cfg) -> tuple[str, list[dict]]:
    """The end-of-book glossary as a read-only snapshot."""
    path = cfg.glossary_path()
    if not os.path.isfile(path):
        return "## 书末术语表（只读快照）\n\n> 本书未提供书末术语表文件。\n", []
    rel = cfg.manuscript_rel(path)
    record = _input_record("glossary", rel, path)
    text = _reader_text(path)
    header = (
        f"## 书末术语表（只读快照）\n\n"
        f"- 文件：`{rel}`（{record['bytes']} 字节，sha256 `{record['sha256']}`）\n\n"
    )
    return header + text.rstrip() + "\n", [record]


def _referenced_numbers(target: dict) -> list[int]:
    """Other chapter numbers the target explicitly names (`第N章`), sorted."""
    found = {int(number) for number in _mdutil.CHAPTER_REF_RE.findall(target["text"])}
    return sorted(found - set(target["numbers"]))


def _referenced_snapshots(catalog: list[dict], refs: list[int]) -> tuple[str, list[dict]]:
    """Read-only snapshots (directory + body) of the explicitly referenced chapters."""
    lines = ["## 被本章明确引用的章节快照（只读）", ""]
    if not refs:
        lines.append("本章没有对其他章节的明确引用（`第N章`）。")
        return "\n".join(lines) + "\n", []
    records: list[dict] = []
    for number in refs:
        rows = [row for row in catalog if number in row["numbers"]]
        if not rows:
            lines += [f"> 引用第{number}章，但本书章节表中没有对应章节。", ""]
            continue
        for row in rows:
            record = _input_record("referenced", row["name"], row["path"], chapter=number)
            records.append(record)
            lines += [
                f"### 第{number}章《{row['title']}》 — `{row['name']}`",
                "",
                f"- 只读快照：`{row['name']}`（{record['bytes']} 字节，"
                f"sha256 `{record['sha256']}`）",
                "- 目录：",
            ]
            outline = [f"  - {'#' * level} {title}" for level, title in row["headings"]]
            lines += outline or ["  - （无标题）"]
            lines += ["", "#### 快照正文", "", row["text"].rstrip(), ""]
    return "\n".join(lines) + "\n", records


def _source_roots(cfg) -> list[tuple[str, str]]:
    """Configured source roots that exist on disk, as (label, absolute path) pairs."""
    try:
        declared = cfg.source_roots()
    except _config.ConfigError:
        return []
    roots: list[tuple[str, str]] = []
    for entry in declared:
        label = str(entry.get("label") or "")
        raw = str(entry.get("path") or "")
        try:
            path = cfg.source_tree(label)
        except (_config.ConfigError, OSError):
            path = os.path.normpath(os.path.join(cfg.tree_root, raw)) if raw else ""
        if path and os.path.isdir(path):
            roots.append((label, path))
    return roots


def _walk_source(root: str) -> list[str]:
    """Every file under one source root, sorted, skipping build and vendor trees."""
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        found.extend(os.path.join(dirpath, name) for name in sorted(filenames))
    return found


def _source_index(roots: list[tuple[str, str]]) -> dict[tuple[str, str], str]:
    """(root label, root-relative path) -> absolute path for every source file."""
    index: dict[tuple[str, str], str] = {}
    for label, root in roots:
        for path in _walk_source(root):
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            index[(label, rel)] = path
    return index


def _match_source(ref_path: str, keys: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Source files a cited `path/Name.ext` refers to: exact, path suffix, then basename."""
    norm = ref_path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    exact = [key for key in keys if key[1] == norm]
    if exact:
        return exact
    suffix = [key for key in keys if key[1].endswith("/" + norm) or norm.endswith("/" + key[1])]
    if suffix:
        return suffix
    base = os.path.basename(norm)
    return [key for key in keys if os.path.basename(key[1]) == base]


def _merge_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Merge overlapping or adjacent 1-based line ranges."""
    merged: list[tuple[int, int]] = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _declaration_header(line: str) -> bool:
    """Whether a brace-opening line starts a declaration/function rather than a block."""
    text = str(line or "").strip()
    if not text:
        return False
    if re.match(
        r"^(?:if|else|for|while|switch|catch|do|try|finally|synchronized|lock|case)\b",
        text,
    ):
        return False
    if re.match(r"^(?:func|def|fn|function|class|interface|struct|enum|type)\b", text):
        return True
    return "(" in text and "{" in text


def _enclosing_blocks(lines: list[str]) -> list[tuple[int, int]]:
    """Brace-delimited blocks as 1-based inclusive (start, end) line pairs."""
    stack: list[int] = []
    blocks: list[tuple[int, int]] = []
    for number, raw in enumerate(lines, start=1):
        code = _excerpt._strip_code_line(raw)
        for char in code:
            if char == "{":
                stack.append(number)
            elif char == "}" and stack:
                blocks.append((stack.pop(), number))
    return blocks


def _expand_cited_ranges(lines: list[str], ranges) -> list[tuple[int, int]]:
    """Broaden cited line windows to the complete enclosing declaration when present.
    A reviewer needs the full method body behind a cited statement (for example the
    freelist counters read before a lock is released), not a three-line fragment whose
    intervening lines are missing.
    """
    expanded = [(int(start), int(end)) for start, end in ranges]
    blocks = [
        (start, end, str(lines[start - 1] if 0 < start <= len(lines) else ""))
        for start, end in _enclosing_blocks(lines)
    ]
    for start, end in list(expanded):
        covering = [
            (block_start, block_end)
            for block_start, block_end, header in blocks
            if block_start <= start and block_end >= end and _declaration_header(header)
        ]
        if covering:
            expanded.append(min(covering, key=lambda item: item[1] - item[0]))
    return expanded


def _source_snapshot(label: str, rel: str, path: str, ranges, lines) -> tuple[str, dict]:
    """One source file snapshot: digest, line count and the cited line windows."""
    record = _input_record("source", f"{label}/{rel}", path)
    text = [
        f"### 源码：`{rel}`（根 `{label}`，{len(lines)} 行，sha256 `{record['sha256']}`）",
        "",
        "```text",
    ]
    windows = [
        (max(1, start - SOURCE_CONTEXT_LINES), min(len(lines), end + SOURCE_CONTEXT_LINES))
        for start, end in _expand_cited_ranges(lines, ranges)
    ]
    for start, end in _merge_ranges(windows):
        for number in range(start, end + 1):
            text.append(f"{number:>6}| {lines[number - 1].rstrip()[:200]}")
    text += ["```", ""]
    return "\n".join(text), record


def _source_tree_listing(roots: list[tuple[str, str]]) -> list[str]:
    """Read-only directory listing of every configured source root."""
    lines = ["### 源码目录（只读）", ""]
    for label, root in roots:
        rels = sorted(
            os.path.relpath(path, root).replace(os.sep, "/") for path in _walk_source(root)
        )
        lines.append(f"- 根 `{label}`：{len(rels)} 个文件")
        lines.extend(f"  - `{rel}`" for rel in rels[:SOURCE_LIST_LIMIT])
        if len(rels) > SOURCE_LIST_LIMIT:
            lines.append(f"  - …其余 {len(rels) - SOURCE_LIST_LIMIT} 个文件未列出")
    lines.append("")
    return lines


def _rel_matches(left: str, right: str) -> bool:
    """Whether two root-relative source paths name the same file (exact or suffix)."""
    a = str(left or "").replace("\\", "/").lstrip("./")
    b = str(right or "").replace("\\", "/").lstrip("./")
    if not a or not b:
        return False
    return a == b or a.endswith("/" + b) or b.endswith("/" + a)


def _call_step_targets(cfg) -> dict[tuple[str, int], list[str]]:
    """Cited call site `(file, line)` -> declared callee coordinates from the inventory.

    A chapter often cites the call site in the calling file (for example `tx.go:386`)
    but not the declaration of the callee it relies on; the reviewer then cannot verify
    the claim against the snapshot. The package's own call-path inventory already records
    each step's declaration anchor, so the packet includes those declaration windows.
    """
    target = cfg.state_path("source-inventory.json")
    if not os.path.isfile(target):
        return {}
    try:
        with open(target, encoding="utf-8") as handle:
            inventory = json.load(handle)
    except (OSError, ValueError):
        return {}
    packages = inventory.get("packages") if isinstance(inventory, dict) else None
    found: dict[tuple[str, int], list[str]] = {}
    for info in (packages or {}).values():
        if not isinstance(info, dict):
            continue
        for row in info.get("paths") or []:
            if not isinstance(row, dict) or str(row.get("broken_at") or "").strip():
                continue
            steps = [step for step in (row.get("steps") or []) if isinstance(step, dict)]
            sink_rel = str(row.get("sink_rel") or "")
            sink_line = row.get("sink_line")
            for step in steps:
                rel = str(step.get("rel") or "").replace("\\", "/")
                line = step.get("line")
                if not rel or not isinstance(line, int) or line <= 0:
                    continue
                anchors: list[str] = []
                decl_rel = str(step.get("decl_rel") or "").replace("\\", "/")
                decl_line = step.get("decl_line")
                if decl_rel and isinstance(decl_line, int) and decl_line > 0:
                    anchors.append(f"{decl_rel}:{decl_line}")
                if sink_rel and isinstance(sink_line, int) and sink_line > 0:
                    anchors.append(f"{sink_rel}:{sink_line}")
                found.setdefault((rel, line), []).extend(anchors)
    return found


def _include_bare_source_files(
    target_text: str,
    suffixes: tuple[str, ...],
    keys: list[tuple[str, str]],
    index: dict[tuple[str, str], str],
    groups: dict[tuple[str, str], list[tuple[int, int]]],
) -> None:
    """Include short files named in figures whole when they carry no cited window.

    Bare file names named in a figure (`bolt_linux.go`) are not line citations, so the
    coordinate scan misses them; larger files stay out of the packet.
    """
    suffix_alt = "|".join(re.escape(item) for item in sorted(suffixes, key=len, reverse=True))
    bare = re.compile(
        r"(?<![A-Za-z0-9_./-])((?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+(?:"
        + suffix_alt
        + r"))(?![A-Za-z0-9_.-])"
    )
    for match in bare.finditer(target_text):
        for key in _match_source(match.group(1), keys):
            if key in groups:
                continue
            lines = _fsutil.read_lines(index[key])
            if 0 < len(lines) <= BARE_SOURCE_MAX_LINES:
                groups[key] = [(1, len(lines))]


def _include_step_targets(
    cfg,
    groups: dict[tuple[str, str], list[tuple[int, int]]],
    keys: list[tuple[str, str]],
) -> None:
    """Resolve cited call sites to callee declarations recorded in the call-path inventory."""
    step_targets = _call_step_targets(cfg)
    for key, ranges in list(groups.items()):
        rel = key[1]
        for (step_rel, step_line), anchors in step_targets.items():
            if not _rel_matches(rel, step_rel):
                continue
            if not any(start <= step_line <= end for start, end in ranges):
                continue
            for anchor in anchors:
                anchor_rel, _sep, anchor_line = anchor.rpartition(":")
                if not anchor_rel or not anchor_line.isdigit():
                    continue
                try:
                    line_no = int(anchor_line)
                except ValueError:
                    continue
                for target_key in _match_source(anchor_rel, keys):
                    groups.setdefault(target_key, []).append((line_no, line_no))


def _source_section(cfg, target_text: str) -> tuple[str, list[dict]]:
    """Source snapshots for the `file:line` coordinates the target chapter cites."""
    suffixes = tuple(cfg.source_suffixes())
    roots = _source_roots(cfg)
    head = ["## 源码快照（只读）", ""]
    if not roots:
        head.append("> 本书未配置可用的源码树，源码快照不可用。")
        return "\n".join(head) + "\n", []
    if not suffixes:
        head.append("> 本书未声明源码后缀，无法识别 `文件:行号` 坐标。")
        return "\n".join(head) + "\n", []
    pattern = _mdutil.source_span_re(suffixes)
    index = _source_index(roots)
    keys = sorted(index)
    groups: dict[tuple[str, str], list[tuple[int, int]]] = {}
    unresolved: set[str] = set()
    for match in pattern.finditer(target_text):
        start = int(match.group("start"))
        end = int(match.group("end") or start)
        start, end = min(start, end), max(start, end)
        matched = _match_source(match.group("path"), keys)
        if not matched:
            unresolved.add(match.group("path"))
            continue
        for key in matched:
            groups.setdefault(key, []).append((start, end))
    _include_bare_source_files(target_text, suffixes, keys, index, groups)
    _include_step_targets(cfg, groups, keys)
    records: list[dict] = []
    blocks: list[str] = []
    for key in sorted(groups):
        path = index[key]
        block, record = _source_snapshot(
            key[0], key[1], path, groups[key], _fsutil.read_lines(path)
        )
        blocks.append(block)
        records.append(record)
    if not blocks:
        head += ["> 本章未出现可解析的源码坐标（`文件:行号`）。", ""]
    if unresolved:
        names = "、".join(f"`{name}`" for name in sorted(unresolved)[:10])
        head += [f"> 未在源码树中解析到的坐标：{names}。", ""]
    head.extend(blocks)
    listing = _source_tree_listing(roots)
    head.extend(listing)
    records.append(_derived_record("source_directory", "源码目录清单（生成）", "\n".join(listing)))
    return "\n".join(head), records


def _chapter_header(manifest: dict) -> str:
    """Packet header: target, protocol and the digest table that pins the inputs."""
    numbers = "/".join(str(number) for number in manifest["numbers"])
    numbered = f"第{numbers}章《{manifest['title']}》" if numbers else manifest["title"]
    lines = [
        "# 单章评审包（自包含 · 只读快照）",
        "",
        f"- 目标章：`{manifest['chapter']}`（{numbered}）",
        "- 协议：单章诊断口径，见 `docs/managements/benchmark-rubric.md`；"
        "单章诊断不替代整书最终盲评。",
        "- 输入范围：目标章、书末术语表、被本章明确引用的章节快照、书级地图/目录、"
        "本章坐标对应的源码快照。",
        "- 隔离：生成器只读上述白名单输入，不读取基准报告、自动评分、门禁结论或他人评审。",
        "",
        "### 输入清单（sha256）",
        "",
        "| 角色 | 路径 | 字节 | sha256 |",
        "| --- | --- | ---: | --- |",
    ]
    for item in manifest["inputs"]:
        role = item["role"]
        if item.get("chapter"):
            role += f" 第{item['chapter']}章"
        lines.append(f"| {role} | `{item['path']}` | {item['bytes']} | `{item['sha256']}` |")
    lines.append("")
    return "\n".join(lines) + "\n"


def _target_section(target: dict, record: dict) -> str:
    """The target chapter itself, as a read-only snapshot."""
    numbers = "/".join(str(number) for number in target["numbers"])
    prefix = f"第{numbers}章" if numbers else ""
    header = (
        f"## 目标章：{prefix}《{target['title']}》 — `{target['name']}`\n\n"
        f"- 只读快照：`{target['name']}`（{record['bytes']} 字节，"
        f"sha256 `{record['sha256']}`）\n\n"
    )
    return header + target["text"].rstrip() + "\n"


def collect_chapter_packet(cfg, chapter_name: str) -> dict:
    """Whitelisted inputs and rendered sections for one self-contained chapter packet."""
    name = _resolve_chapter(cfg, chapter_name)
    catalog = _chapter_catalog(cfg)
    target = next(row for row in catalog if row["name"] == name)
    target_record = _input_record("target", target["name"], target["path"])
    inputs = [target_record]
    glossary_text, glossary_inputs = _glossary_section(cfg)
    inputs.extend(glossary_inputs)
    refs = _referenced_numbers(target)
    refs_text, ref_inputs = _referenced_snapshots(catalog, refs)
    inputs.extend(ref_inputs)
    map_text = _book_map(cfg, catalog, name)
    inputs.append(_derived_record("book_map", "书级地图/目录（生成）", map_text))
    source_text, source_inputs = _source_section(cfg, target["text"])
    inputs.extend(source_inputs)
    sections = [
        ("目标章", _target_section(target, target_record)),
        ("书末术语表", glossary_text),
        ("被引用章节快照", refs_text),
        ("书级地图/目录", map_text),
        ("源码快照", source_text),
    ]
    manifest = {
        "chapter": name,
        "title": target["title"],
        "numbers": target["numbers"],
        "referenced_chapters": refs,
        "inputs": inputs,
    }
    return {"manifest": manifest, "sections": sections}


def _assemble_chapter(header: str, sections: list[tuple[str, str]], max_bytes: int) -> str:
    """Join sections under the optional UTF-8 byte cap; 0 keeps every section complete."""
    chunks = [header]
    size = len(header.encode("utf-8"))
    omitted: list[str] = []
    for index, (_title, text) in enumerate(sections):
        block = "\n" + text.rstrip() + "\n"
        block_bytes = len(block.encode("utf-8"))
        if max_bytes <= 0 or size + block_bytes <= max_bytes:
            chunks.append(block)
            size += block_bytes
            continue
        remaining = max_bytes - size
        if remaining > 200:
            kept = block.encode("utf-8")[:remaining].decode("utf-8", errors="ignore")
            chunks.append(kept.rstrip() + f"\n\n> 已达 --max-bytes 上限（{max_bytes}）。\n")
        omitted = [name for name, _text in sections[index:]]
        break
    if omitted:
        chunks.append("\n> 未纳入的段落：" + "、".join(omitted) + "\n")
    return "".join(chunks)


def _chapter_main(cfg, args) -> int:
    """`--chapter` entry: manifest as JSON, or the self-contained packet on stdout."""
    packet = collect_chapter_packet(cfg, args.chapter)
    if args.json:
        print(json.dumps(packet["manifest"], ensure_ascii=False, indent=2))
        return 0
    max_bytes = args.max_bytes if args.max_bytes > 0 else CHAPTER_PACKET_BYTES
    header = _chapter_header(packet["manifest"])
    print(_assemble_chapter(header, packet["sections"], max_bytes), end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--gates",
        default=",".join(DEFAULT_GATES),
        help="comma-separated gate names (audit/<name>.py)",
    )
    parser.add_argument("--context", type=int, default=2, help="lines around a finding")
    parser.add_argument(
        "--max-bytes",
        type=int,
        default=0,
        help="packet size cap (0 = complete chapter packet, gate default)",
    )
    parser.add_argument(
        "--chapter",
        default="",
        help="build a self-contained single-chapter packet for this chapter file",
    )
    parser.add_argument("--json", action="store_true", help="summary counts instead of the packet")
    args = parser.parse_args(argv)

    if args.chapter:
        try:
            cfg = _config.current()
        except _config.ConfigError as exc:
            raise _errors.ToolError(f"error: cannot load book config: {exc}", 2) from exc
        return _chapter_main(cfg, args)

    gates = tuple(name.strip() for name in args.gates.split(",") if name.strip())
    records: list[dict] = []
    for gate in gates:
        records += run_gate(gate)
    if args.json:
        per_gate: dict[str, int] = {}
        for record in records:
            per_gate[record["gate"]] = per_gate.get(record["gate"], 0) + 1
        print(
            json.dumps({"total": len(records), "per_gate": per_gate}, ensure_ascii=False, indent=2)
        )
        return 0
    max_bytes = args.max_bytes if args.max_bytes > 0 else GATE_PACKET_BYTES
    # The packet goes to stdout: the audit layer reads files, it never writes.
    print(build(gates, args.context, max_bytes), end="")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
