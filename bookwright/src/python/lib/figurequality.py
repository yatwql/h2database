#!/usr/bin/env python3
"""What each caption's picture is, judged from the manuscript itself.

`manuscript/diagram_assets.py` writes the assets and reports drift; the judgements it
applies live here, because they are about the text rather than about the command that
reached them: which state a caption is in, how long the prose between a caption and its
fence may be, whether an asset is printable, whether both forms are still reachable from
the same manuscript, and in which direction a lead-in sentence points.

Reading the manuscript is part of the judgement: the painters of this module need the
same file list and the same caption/fence pairing, so those live here too and the CLI
imports them back. Nothing here reads a book title or a chapter name — only what sits
between a caption and its fence.
"""

from __future__ import annotations

import glob
import os
import re

from lib import _config, _errors, _fsutil, _mdfigures, _mdutil, svgfigures

# The caption line, then the image reference, then the marker, then the fence, adjacent.
# Both the marker and the fence are required. This is the shape `--plan` measures a
# redraw of, one caption standing next to one fence — not who owns which drawing, which
# is `pairs()` and `_mdfigures.owned_fence`. The fence language comes from
# `_mdfigures.FIGURE_FENCE`, the constant ownership and the form switch read: a caption
# over any other fence owns a listing, not a drawing.
PAIR_RE = re.compile(
    r"\*\*(图 [0-9A-Z][0-9-]*):(?P<title>[^\n]*)\*\*[ \t]*\n+"
    r"(?:!\[[^\]]*\]\((?P<asset>[^)]+)\)[ \t]*\n+"
    r"<!-- ascii-fallback -->[ \t]*\n+)?"
    rf"```{_mdfigures.FIGURE_FENCE}\n(?P<body>.*?)```",
    re.S,
)


def picture_follows(lines: list[str], index: int) -> bool:
    """Whether this caption already has its picture, whatever its blank spacing is.

    A caption may be followed by one blank line or by several; a fixed `index + 2` only
    sees the first, which made the batch disagree with the tool about what was still
    missing.
    """
    offset = index + 1
    while offset < len(lines) and not lines[offset].strip():
        offset += 1
    return offset < len(lines) and lines[offset].startswith("![")


BACKWARD = ("上图", "上表", "上述", "前一图")
FORWARD = ("以下", "下图", "下面", "下列", "下方")


def lead_in_kind(text: str) -> str:
    """Which way a lead-in points: `back` (上图), `forward` (以下), or `neutral`.

    It decides where the sentence goes when the picture moves under the caption: a
    forward-looking sentence stays valid above the picture, a backward-looking one is
    still valid *after* it. No human review needed — the words say which.
    """
    if any(word in text for word in BACKWARD):
        return "back"
    if any(word in text for word in FORWARD):
        return "forward"
    return "neutral"


def manuscript_files(pattern: str | None = None) -> list[str]:
    """Every manuscript file, or the ones a glob selects."""
    if pattern:
        return sorted(glob.glob(os.path.join(_config.MANUSCRIPT_DIR, pattern)))
    return [path for path in _config.all_manuscript_files() if path.endswith(".md")]


def pairs(pattern: str | None = None) -> list[dict]:
    """Every caption that owns a drawing, with its fence body and the asset path if any.

    Ownership is `_mdfigures.owned_fence`, the one answer to "which fence does this
    caption own": a caption under its drawing is paired with the fence above it exactly
    when that fence is its own and its asset renders it, and a caption whose neighbour
    owns the drawing is not paired at all. Reading the same question off adjacency —
    caption, picture, marker, fence — paired `图 X-Y` with the fence under `图 X-Z`'s
    caption, and nothing in the file said so.
    """
    found: list[dict] = []
    caption_re = _mdutil.figure_shapes()["caption"]
    for path in manuscript_files(pattern):
        lines = _fsutil.read_text(path).split("\n")
        for index, line in enumerate(lines):
            match = caption_re.match(line.strip())
            if match is None:
                continue
            fence, _reason = _mdfigures.owned_fence(lines, index)
            if fence is None:
                continue
            start, _end, body = fence
            label = f"图 {match.group(1)}"
            title = match.group(2).strip()
            stop = start if start > index else _mdfigures.caption_block_end(lines, index)
            found.append(
                {
                    "file": path,
                    "figure": label,
                    "title": f"{label}:{title}" if title else label,
                    "asset": picture_asset(lines, index, stop),
                    "body": "".join(row + "\n" for row in body),
                }
            )
    return found


# Print readability: the figures are printed on white paper, so an asset's ink has to
# be dark and its strokes thick enough to survive 300 dpi. Light-on-dark colours (a dark
# theme's near-white text) are invisible here — measured once in a real PDF, where every
# figure was unreadable ().
MIN_LUMINANCE = 0.55  # 0 = black, 1 = white; lighter than this is not ink
MIN_STROKE = 1.2
MIN_FONT = 11
COLOR_RE = re.compile(r"#([0-9a-fA-F]{6})")
STROKE_RE = re.compile(r'stroke-width="([0-9.]+)"')
FONT_RE = re.compile(r'font-size="([0-9.]+)"')


def luminance(hex_colour: str) -> float:
    """Relative luminance; anything that is not a six-digit hex is treated as white."""
    digits = hex_colour.lstrip("#")
    if len(digits) != 6:
        return 1.0
    try:
        r, g, b = (int(digits[i : i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return 1.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_problems(pattern: str | None = None) -> list[str]:
    """Assets whose ink would be invisible or too thin on paper."""
    problems: list[str] = []
    for chapter in manuscript_files(pattern):
        for item in pairs(os.path.basename(chapter)):
            path = _config.current().diagram_asset(item["asset"])
            if path is None or not os.path.isfile(path):
                continue
            markup = _fsutil.read_text(path)
            # ink is what is *drawn*: text (the `<g fill>`) and lines (`stroke=`). A
            # rectangle's fill is a background, and a light one is correct.
            inks = re.findall(r'<(?:text|g)[^>]*fill="(#[0-9a-fA-F]{6})"', markup)
            inks += re.findall(r'stroke="(#[0-9a-fA-F]{6})"', markup)
            inks = [c for c in inks if c.lower() != svgfigures.FILL.lower()]
            light = [c for c in inks if luminance(c) > MIN_LUMINANCE]
            if light:
                problems.append(
                    f"{item['figure']}: {item['asset']} 用了浅色 {light[0]}"
                    f"（亮度 {luminance(light[0]):.2f} > {MIN_LUMINANCE}），纸上不可读"
                )
            thin = [float(v) for v in STROKE_RE.findall(markup) if float(v) < MIN_STROKE]
            if thin:
                problems.append(f"{item['figure']}: 线宽 {min(thin)} < {MIN_STROKE}，印刷会断线")
            small = [float(v) for v in FONT_RE.findall(markup) if float(v) < MIN_FONT]
            if small:
                problems.append(f"{item['figure']}: 字号 {min(small)} < {MIN_FONT}，纸上偏小")
    return problems


PAGE_GUARD_LINES = 20  # below this, a picture occupies more page than the block did
STRUCTURE_WORDS = ("层次", "流程", "时序", "状态机", "依赖", "调用链", "生命周期", "继承")
STATE_MANIFEST = "figure-manifest.json"


def configured_form() -> str:
    """The diagram form in force: `book.toml` above `base.json`, per the config merge."""
    return str((_config.current().cfg.get("book") or {}).get("diagram_form") or "ascii")


def recorded_form(path: str) -> str:
    """The `diagram_form` the manifest on disk was written under, or "" if it has none."""
    if not os.path.isfile(path):
        return ""
    try:
        payload = _fsutil.load_json(path)
    except (_errors.ToolError, ValueError):
        return ""
    if not isinstance(payload, dict):
        return ""
    return str(payload.get("diagram_form") or "")


def figure_states() -> dict[str, list[dict]]:
    """Every caption in exactly one state: what the text says about its picture.

    The states and their actions are the roll-out's whole policy (`design.md` §2.12).
    Nothing here reads a book title or a chapter name — only what sits between a caption
    and its fence: an image line, a prose block, a table, or nothing at all.
    """
    states: dict[str, list[dict]] = {}
    caption_re = _mdutil.figure_shapes()["caption"]
    for chapter in manuscript_files():
        lines = _fsutil.read_text(chapter).split("\n")
        for index, line in enumerate(lines):
            match = caption_re.match(line.strip())
            if not match:
                continue
            entry = {"figure": match.group(1), "file": os.path.basename(chapter)}
            if picture_follows(lines, index):
                states.setdefault("paired", []).append(entry)
                continue
            offset = index + 1
            while offset < len(lines) and not lines[offset].strip():
                offset += 1
            # the same windows `owned_fence` reads a caption with: how far under a caption
            # a drawing may sit, and how many of those lines may hold a table
            window = [
                text.strip()
                for text in lines[offset : offset + _mdfigures.FENCE_WINDOW]
                if text.strip()
            ]
            if any(text.startswith("|") for text in window[: _mdfigures.TABLE_WINDOW]):
                states.setdefault("table-figure", []).append(entry)
                continue
            fence = next((k for k, text in enumerate(window) if text.startswith("```")), None)
            if fence is None:
                states.setdefault("demote", []).append(entry)
                continue
            if not _mdfigures.drawing_fence(window[fence]):
                # a code listing under a caption is not a drawing: nothing to picture
                states.setdefault("code-fence", []).append(entry)
                continue
            height = 0
            for text in lines[offset + fence + 1 :]:
                if text.strip().startswith("```"):
                    break
                height += 1
            if height < PAGE_GUARD_LINES:
                # a short block costs more page as a picture than it does as ASCII
                states.setdefault("short-fence", []).append(entry)
                continue
            block = window[:fence]
            if any(word in " ".join(block) for word in STRUCTURE_WORDS) or any(
                char in " ".join(block) for char in "\u2192\u251c\u250c"
            ):
                states.setdefault("prose-figure", []).append(entry)
            else:
                states.setdefault("movable", []).append(entry)
    return states


def block_limit() -> int:
    """p95 of the prose-block lengths between caption and fence: the book's own scale."""
    lengths: list[int] = []
    caption_re = _mdutil.figure_shapes()["caption"]
    for chapter in manuscript_files():
        lines = _fsutil.read_text(chapter).split("\n")
        for index, line in enumerate(lines):
            if not caption_re.match(line.strip()) or picture_follows(lines, index):
                continue
            offset = index + 1
            while offset < len(lines) and not lines[offset].strip():
                offset += 1
            fence = offset
            while fence < len(lines) and not lines[fence].strip().startswith("```"):
                fence += 1
            count = sum(1 for text in lines[offset:fence] if text.strip())
            if count:
                lengths.append(count)
    if not lengths:
        return 0
    lengths.sort()
    return lengths[min(len(lengths) - 1, int(len(lengths) * 0.95))]


def adjacent_pairs() -> list[dict]:
    """Captions that are immediately followed by another caption, with both titles.

    This shape is *legitimate* in a book: a normal number and a descriptive one may
    share a single drawing. It is also the shape a lost drawing leaves behind — `图 X-Y`
    and `图 X-Z` both read this way after their blocks were damaged. Shape alone cannot
    tell the two apart, so this reports the pairs and their titles for a reader (or a
    cross-check against an earlier snapshot) to judge; it is not a verdict.
    """
    found: list[dict] = []
    caption_re = _mdutil.figure_shapes()["caption"]
    for chapter in manuscript_files():
        lines = _fsutil.read_lines(chapter)
        mask = _mdutil.fence_mask(lines)
        captions: list[tuple[int, str, str]] = []
        for index, line in enumerate(lines):
            if mask[index]:
                continue
            caption = caption_re.match(line.strip())
            if caption:
                captions.append((index, caption.group(1), caption.group(2).strip()))
        for index, figure, title in captions[:-1]:
            cursor = index + 1
            while cursor < len(lines) and (
                not lines[cursor].strip()
                or lines[cursor].lstrip().startswith("![")
                or lines[cursor].strip() == _mdfigures.ASCII_MARK
            ):
                cursor += 1
            following = caption_re.match(lines[cursor].strip())
            if not following:
                continue
            found.append(
                {
                    "file": os.path.basename(chapter),
                    "line": index + 1,
                    "figure": figure,
                    "title": title,
                    "next_figure": following.group(1),
                    "next_title": following.group(2).strip(),
                }
            )
    return found


def switch_problems() -> list[str]:
    """Both forms must be reachable from the same manuscript, at any time.

    The switch is a property of the text, not of a build that happened to run once: for
    every chapter, `ascii` must leave no picture that has a fence behind it, and `image`
    must leave every picture a picture, whatever it removes around it. A manuscript that
    only renders correctly in one of the two forms is the defect this checks for.
    """
    problems: list[str] = []
    for chapter in manuscript_files():
        text = _fsutil.read_text(chapter)
        name = os.path.basename(chapter)
        ascii_text, ascii_counts = _mdfigures.apply_diagram_form(text, "ascii")
        image_text, _ = _mdfigures.apply_diagram_form(text, "image")
        stale = sum(1 for line in ascii_text.split("\n") if line.lstrip().startswith("!["))
        if stale:
            problems.append(
                f"{name}: ascii 形态仍留 {stale} 张图片（应有 {ascii_counts['fallbacks']} 张退回围栏）"
            )
        # a fence may legitimately belong to a figure without a picture, so the fences
        # are not counted; `ascii` visits every picture line, `image` skips whole spans,
        # and a picture inside such a span is one this form silently loses
        kept = sum(1 for line in image_text.split("\n") if line.lstrip().startswith("!["))
        if kept < ascii_counts["images"]:
            problems.append(
                f"{name}: image 形态少 {ascii_counts['images'] - kept} 张图片"
                f"（手稿有 {ascii_counts['images']} 张）"
            )
        # a picture with no fence has nothing to fall back to: ascii keeps the image,
        # which is the only useful answer, so this is reported, not failed
        if ascii_counts["without_fallback"]:
            print(
                f"  {name}: {ascii_counts['without_fallback']} 张图没有兜底围栏，ascii 形态保留图片"
            )
    return problems


def states_by_figure() -> dict[tuple[str, str], str]:
    """Each caption's state, keyed by (chapter, figure): the machine, looked up."""
    return {
        (entry["file"], entry["figure"]): state
        for state, entries in figure_states().items()
        for entry in entries
    }


def picture_asset(lines: list[str], index: int, stop: int) -> str:
    """The asset path the caption's picture line names, or "" when it carries none.

    The scan itself is `_mdfigures.picture_asset`: ownership reads the same row to ask
    whether the asset renders the fence above the caption, and a second reader of
    `![…](…)` is how the three pairing rules came apart.
    """
    return _mdfigures.picture_asset(lines, index, stop)


DECL_LINE_RE = re.compile(
    r"^\s*(?:(?:pub(?:\([^)]*\))?|public|private|protected|static|final|abstract|sealed|"
    r"non-sealed)\s+)*(?:func\s+(?:\([^)]*\)\s*)?[A-Za-z_]"
    r"|(?:fn|def|class|interface|struct|type|enum|record)\s+[A-Za-z_])"
)
DIAGRAM_ANCHOR_RE = re.compile(
    r"`?([A-Za-z0-9_./\\-]*[A-Za-z_][A-Za-z0-9_./\\-]*\.[A-Za-z][A-Za-z0-9_]*):(\d+)`?"
)


def diagram_source_roots(inventory: dict) -> list[str]:
    roots: list[str] = []
    raw = inventory.get("root") if isinstance(inventory, dict) else None
    if raw and os.path.isdir(str(raw)):
        roots.append(str(raw))
    try:
        for entry in _config.source_roots() or []:
            label = str(entry.get("label") or "")
            try:
                path = _config.source_tree(label)
            except Exception:
                continue
            if label and os.path.isdir(path) and path not in roots:
                roots.append(path)
    except Exception:
        pass
    return roots


def _diagram_file_index(roots: list[str]) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    for root in roots:
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "node_modules")
            for name in files:
                index.setdefault(name, []).append(os.path.join(dirpath, name))
    return index


def _locate_diagram_source(rel: str, roots: list[str], index: dict[str, list[str]]) -> str | None:
    for root in roots:
        candidate = os.path.join(root, rel)
        if os.path.isfile(candidate):
            return candidate
    matches = index.get(os.path.basename(rel)) or []
    return matches[0] if len(matches) == 1 else None


def _diagram_coordinate_violations(
    chapter: str, block: str, roots: list[str], index: dict[str, list[str]]
) -> list[dict]:
    if not roots:
        return []
    out: list[dict] = []
    cache: dict[str, list[str]] = {}

    def add(code: str, message: str) -> None:
        out.append({"code": code, "file": chapter, "message": message})

    for match in DIAGRAM_ANCHOR_RE.finditer(block):
        rel, lineno = match.group(1).replace("\\", "/"), int(match.group(2) or 0)
        located = _locate_diagram_source(rel, roots, index)
        if not located:
            candidates = index.get(os.path.basename(rel)) or []
            suffix = [p for p in candidates if p.replace("\\", "/").endswith("/" + rel)]
            if len(suffix) == 1:
                located = suffix[0]
            elif len(candidates) > 1:
                continue
        if not located:
            add("diagram-coordinate-missing", f"图内坐标 {rel}:{lineno} 找不到源文件")
            continue
        if located not in cache:
            try:
                cache[located] = _fsutil.read_text_raw(located).splitlines()
            except OSError:
                cache[located] = []
        lines = cache[located]
        if lineno <= 0 or lineno > len(lines):
            add(
                "diagram-coordinate-missing", f"图内坐标 {rel}:{lineno} 超出源文件行数 {len(lines)}"
            )
            continue
        raw = str(lines[lineno - 1])
        coordinate = re.compile(rf"{re.escape(rel)}:{lineno}(?!\d)")
        for _index, row_line in diagram_logical_lines(block):
            if (
                coordinate.search(row_line)
                and ("▼" in row_line or "├─" in row_line or "──▶" in row_line)
                and DECL_LINE_RE.match(raw)
            ):
                add(
                    "diagram-anchor-declaration",
                    f"图边/步骤坐标 {rel}:{lineno} 落在声明行而非调用点",
                )
    return out


def diagram_source_index(roots: list[str]) -> dict[str, list[str]]:
    return _diagram_file_index(roots)


def diagram_coordinate_violations(
    chapter: str, block: str, inventory: dict, roots: list[str] | None = None
) -> list[dict]:
    roots = roots if roots is not None else diagram_source_roots(inventory)
    return _diagram_coordinate_violations(chapter, block, roots, _diagram_file_index(roots))


def diagram_blocks(rows: list[tuple[str, int, str]]) -> list[tuple[str, str, str, bool]]:
    pattern = re.compile(r"<!-- 围栏 [^\n]+-->\n(.*?)\n```", re.S)
    generated = re.compile(r"<!-- generated:[^>]*-->.*?<!-- /generated -->", re.S)
    out: list[tuple[str, str, str, bool]] = []
    for chapter, _number, text in rows:
        spans = [(m.start(), m.end()) for m in generated.finditer(text)]
        for match in pattern.finditer(text):
            in_generated = any(
                start <= match.start() and match.end() <= end for start, end in spans
            )
            out.append(
                (
                    chapter,
                    match.group(1),
                    text[max(0, match.start() - 500) : match.start()],
                    in_generated,
                )
            )
    return out


_DIAGRAM_CONTINUATION_MARKERS = ("──▶", "▼", "├─")


def diagram_logical_lines(block: str | list[str]) -> list[tuple[int, str]]:
    """Diagram lines with wrapped continuation lines joined to their logical line.

    The width wrapper breaks long edges and flow steps after a marker or a condition;
    the continuation starts at column 0 and carries the coordinate or target. Checking
    physical lines separately lost that relationship, so a valid wrapped step looked
    like a standalone declaration. Each entry keeps its first physical line index.
    """
    lines = block.splitlines() if isinstance(block, str) else list(block)
    logical: list[tuple[int, str]] = []
    for index, raw in enumerate(lines):
        if (
            logical
            and raw
            and not raw[0].isspace()
            and not raw.startswith(("│", "┌", "└", "<!--", "```", "<"))
            and any(marker in logical[-1][1] for marker in _DIAGRAM_CONTINUATION_MARKERS)
        ):
            start, text = logical[-1]
            logical[-1] = (start, text.rstrip() + raw)
            continue
        logical.append((index, raw))
    return logical


EDGE_LINE_RE = re.compile(r"^\s*(\S+?)\s*──[^▶]*──▶\s*(\S+)")
METHOD_NODE_RE = re.compile(r"\b[A-Za-z_]\w*\.[A-Za-z_]\w*\(\)")
BOX_CHARS = frozenset("─│┌┐└┘├┤┬┴┼▶ ")


_HONEST_EMPTY_NOTES = (
    "未记录直接源码调用点",
    "未记录到项目内跨包调用",
    "未记录到项目内包依赖",
    "未记录到项目内包间依赖",
    "未记录直接调用边",
    "未记录到可解析的生产调用路径",
)


def _is_layer_diagram(block: str, *, is_flow: bool) -> bool:
    """Whether the block is a package layers map (including single-package titles)."""
    return not is_flow and (
        "模块分层与依赖方向" in block
        or "模块分层与包依赖关系" in block
        or "模块分层（依赖方向" in block
        or "系统地图与协作边界" in block
        or "单包内部单元与依赖关系" in block
    )


def _diagram_edges_violations(chapter: str, block: str) -> list[dict]:
    out: list[dict] = []
    is_flow = "主路径与条件分支" in block or "条件/失败分支" in block
    is_structure = "核心类型与协作关系" in block or "类型协作" in block
    is_layers = _is_layer_diagram(block, is_flow=is_flow)

    def add(code: str, message: str) -> None:
        out.append({"code": code, "file": chapter, "message": message})

    for _index, line in diagram_logical_lines(block):
        if "──声明──▶" in line or "──实现──▶" in line:
            add("diagram-declaration-edge", f"图出现非调用声明边：{line.strip()[:80]}")
        match = EDGE_LINE_RE.match(line)
        if match:
            source = match.group(1).strip("` ")
            target = match.group(2).split("（", 1)[0].strip("` ")
            if source.strip("".join(BOX_CHARS)) and target.strip("".join(BOX_CHARS)):
                prefix_self = False
                for outer, inner in ((target, source), (source, target)):
                    if not outer.startswith(inner + "."):
                        continue
                    # A dotted parent/child package pair (org.example.core -> org.example)
                    # is a subpackage dependency, not a Type.member self edge.
                    prefix_self = not (is_layers or "." in inner)
                    break
                if source == target or prefix_self:
                    add("diagram-self-edge", f"图出现自反边：{line.strip()[:80]}")
                if (
                    "──▶" in line
                    and not DIAGRAM_ANCHOR_RE.search(line)
                    and not re.search(r"──(?:\d+|入向)──▶", line)
                ):
                    add("diagram-edge-unanchored", f"图边没有源码调用点坐标：{line.strip()[:80]}")
        if (is_structure or is_layers) and METHOD_NODE_RE.search(line):
            add("diagram-method-node", f"模块/类型图混入方法节点：{line.strip()[:80]}")
        if (is_structure or is_layers) and re.search(r"│\s*[A-Za-z_][\w.]*\(\s*│", line):
            add("diagram-label-truncated", f"节点标签在词中断行/截断：{line.strip()[:80]}")
    if (is_structure or is_layers) and re.search(
        r"│[^│\n]*[A-Za-z0-9_]\s*│[^\n]*\n[^\n]*│\s*[a-z][A-Za-z0-9_]*\(\)\s*│", block
    ):
        add("diagram-label-truncated", "节点标签在词中断行/截断")
    honest_empty = any(note in block for note in _HONEST_EMPTY_NOTES)
    if (
        "▶" not in block
        and block.count("┌") >= 2
        and (is_structure or is_layers)
        and not honest_empty
    ):
        add("diagram-no-edges", "协作/分层图有多个节点却没有任何调用边")
    return out


def _layer_package_boxes(block: str) -> int:
    """Count only source-package nodes; skip internal-group and out-of-chapter sections."""
    count = 0
    skipped = False
    for raw in block.splitlines():
        stripped = raw.strip()
        if stripped.startswith("内部单元分组（按源码文件）"):
            skipped = True
            continue
        if skipped:
            continue
        if stripped.startswith(("入向依赖", "章外依赖")):
            skipped = True
            continue
        if raw != raw.lstrip():
            continue  # indented boxes are file/type cards inside a package node
        if " · 包 " in stripped:
            count += 1
            continue
        count += stripped.count("┌")
    return count


def _diagram_counts_violations(chapter: str, block: str, context: str) -> list[dict]:
    out: list[dict] = []
    is_flow = "主路径与条件分支" in block or "条件/失败分支" in block
    is_structure = "核心类型与协作关系" in block
    is_layers = _is_layer_diagram(block, is_flow=is_flow)
    stated = actual = None
    if is_flow:
        match = re.search(r"(\d+)\s*条(?:关键|代表性).*?(?:调用路径|路径)", context)
        if match:
            stated = int(match.group(1) or 0)
            lines = block.splitlines()
            samples = sum(1 for line in lines if "▼ [" in line and "条路径" in line)
            steps = sum(1 for line in lines if "▼ [第" in line and "条路径" not in line)
            actual = samples if samples else (1 if steps else 0)
    elif is_structure:
        match = re.search(r"(\d+)\s*个核心类型", context)
        if match:
            stated, actual = int(match.group(1) or 0), block.count("┌")
    elif is_layers:
        match = re.search(r"(\d+)\s*个源码包", context)
        if match:
            stated, actual = int(match.group(1) or 0), _layer_package_boxes(block)
    if stated is not None and actual is not None and stated != actual:
        out.append(
            {
                "code": "diagram-count-mismatch",
                "file": chapter,
                "message": f"图题声明 {stated}，实际绘制 {actual}",
            }
        )
    return out


def diagram_block_violations(
    chapter: str, block: str, context: str, roots: list[str], index: dict[str, list[str]]
) -> list[dict]:
    out = _diagram_coordinate_violations(chapter, block, roots, index)
    out.extend(_diagram_edges_violations(chapter, block))
    out.extend(_diagram_counts_violations(chapter, block, context))
    return out
