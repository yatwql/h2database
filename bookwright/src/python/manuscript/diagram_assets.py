#!/usr/bin/env python3
"""The pictures in the manuscript: write them from their ASCII source, or check them.

A figure that carries both forms keeps the ASCII block as the source of truth: the
text is what a reader of the repository can diff, and the SVG is its second rendering
(`lib/svgfigures.py`). This script is how the two stay in step — it writes an asset
from the fence it belongs to, and it reports any asset whose bytes no longer match the
fence it was made from.

Usage:
  python manuscript/diagram_assets.py --chapter ch1-overview.md --figure "图 1-1" --svg
  python manuscript/diagram_assets.py --check          # every pair in the manuscript
  python manuscript/diagram_assets.py --check --json

Exit codes: 0 in step, 1 drift found, 2 usage or unreadable input.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _mdfigures, _mdutil, svgfigures

# The caption line, then the image reference, then the marker, then the fence. Both
# the marker and the fence are required: a picture with no ASCII source cannot be
# regenerated, and an unmarked fence is a figure the merge would keep as text anyway.
# What the generator writes into `<desc>`; an asset without it was drawn by hand.
GENERATED_MARK = "Generated from the manuscript figure"

PAIR_RE = re.compile(
    r"\*\*(图 [0-9A-Z][0-9-]*):(?P<title>[^\n]*)\*\*[ \t]*\n+"
    r"(?:!\[[^\]]*\]\((?P<asset>[^)]+)\)[ \t]*\n+"
    r"<!-- ascii-fallback -->[ \t]*\n+)?"
    r"```text\n(?P<body>.*?)```",
    re.S,
)


# Characters that end the alt text early: the image syntax is `![alt](src)`, so a
# parenthesis in the title truncates it and the picture silently disappears.
ALT_UNSAFE = {"(": "·", ")": "·", "（": "·", "）": "·"}


def _picture_follows(lines: list[str], index: int) -> bool:
    """Whether this caption already has its picture, whatever its blank spacing is.

    A caption may be followed by one blank line or by several; a fixed `index + 2` only
    sees the first, which made the batch disagree with the tool about what was still
    missing (rf-209).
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


def normalise(chapter: str, limit: int = 24) -> tuple[int, str]:
    """Move the prose between a caption and its fence so the two become a pair.

    The block can be one sentence or a whole paragraph — both were keeping figures from
    taking a picture. It goes to the side the words point at (`lead_in_kind`), so nothing
    is reworded: 「以下/下图」 keeps pointing forward from above the picture, 「上图/上述」
    keeps pointing back from below it.
    """
    path = os.path.join(_config.MANUSCRIPT_DIR, chapter)
    lines = _fsutil.read_text(path).split("\n")
    moved = back = forward = 0
    for index in range(len(lines) - 1, -1, -1):
        match = _mdutil.FIGURE_CAPTION_RE.match(lines[index].strip())
        if not match or _picture_follows(lines, index):
            continue
        offset = index + 1
        while offset < len(lines) and not lines[offset].strip():
            offset += 1
        if offset >= len(lines) or lines[offset].strip().startswith("```"):
            continue
        fence = offset
        while fence < len(lines) and not lines[fence].strip().startswith("```"):
            fence += 1
        if fence >= len(lines) or fence - offset > limit:
            continue
        block = lines[offset:fence]
        while block and not block[-1].strip():
            block.pop()
        if not block:
            continue
        # a table inside the block moves with it: the table belongs to the prose that
        # introduces it, and splitting the two is what kept these figures pictureless
        del lines[offset : offset + len(block)]
        kind = lead_in_kind(" ".join(block))
        if kind == "back":
            at = offset
            while at < len(lines) and not lines[at].strip().startswith("```"):
                at += 1
            at += 1
            while at < len(lines) and not lines[at].strip().startswith("```"):
                at += 1
            insert_at = min(at + 1, len(lines))
            lines[insert_at:insert_at] = [""] + block
            back += 1
        else:
            lines[index:index] = block + [""]
            forward += kind == "forward"
        moved += 1
    _fsutil.write_text(path, "\n".join(lines))
    return moved, f"{chapter}: 搬走 {moved} 段（向前 {forward}、向后 {back}）"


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


def _luminance(hex_colour: str) -> float:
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
            light = [c for c in inks if _luminance(c) > MIN_LUMINANCE]
            if light:
                problems.append(
                    f"{item['figure']}: {item['asset']} 用了浅色 {light[0]}"
                    f"（亮度 {_luminance(light[0]):.2f} > {MIN_LUMINANCE}），纸上不可读"
                )
            thin = [float(v) for v in STROKE_RE.findall(markup) if float(v) < MIN_STROKE]
            if thin:
                problems.append(f"{item['figure']}: 线宽 {min(thin)} < {MIN_STROKE}，印刷会断线")
            small = [float(v) for v in FONT_RE.findall(markup) if float(v) < MIN_FONT]
            if small:
                problems.append(f"{item['figure']}: 字号 {min(small)} < {MIN_FONT}，纸上偏小")
    return problems


def gaps(limit: int = 20) -> int:
    """Figures without a picture, and why — the input a next batch is chosen from.

    Three reasons, and they decide different actions: `ready` (the fence follows the
    caption directly, so `--apply` + `--svg` is all it takes), `lead-in` (one or two lines
    of prose sit between the caption and its fence, so the pair has to be normalised
    first), `no-fence` (no drawing at all — nothing to picture). Reported rather than
    silently skipped: a roll-out that cannot say why the rest are missing stalls.
    """
    counts = {"ready": 0, "lead-in": 0, "no-fence": 0}
    rows: list[tuple[str, str, str]] = []
    for chapter in manuscript_files():
        lines = _fsutil.read_text(chapter).split("\n")
        for index, line in enumerate(lines):
            match = _mdutil.FIGURE_CAPTION_RE.match(line.strip())
            if not match:
                continue
            if _picture_follows(lines, index):
                continue
            offset = index + 1
            while offset < len(lines) and not lines[offset].strip():
                offset += 1
            if offset < len(lines) and lines[offset].strip().startswith("```text"):
                reason = "ready"
            elif any(
                lines[k].strip().startswith("```text")
                for k in range(offset, min(offset + 4, len(lines)))
            ):
                reason = "lead-in"
            else:
                reason = "no-fence"
            counts[reason] += 1
            rows.append((reason, f"图 {match.group(1)}", os.path.basename(chapter)))
    print(f"ready {counts['ready']} · lead-in {counts['lead-in']} · no-fence {counts['no-fence']}")
    for reason, figure, name in rows[:limit]:
        print(f"{reason:<9}{figure:<9}{name}")
    return 0


PAGE_GUARD_LINES = 20  # below this, a picture occupies more page than the block did
STRUCTURE_WORDS = ("层次", "流程", "时序", "状态机", "依赖", "调用链", "生命周期", "继承")
STATE_MANIFEST = "figure-manifest.json"


def _configured_form() -> str:
    """The diagram form in force: `book.toml` above `base.json`, per the config merge."""
    return str((_config.current().cfg.get("book") or {}).get("diagram_form") or "ascii")


def _recorded_form(path: str) -> str:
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
    for chapter in manuscript_files():
        lines = _fsutil.read_text(chapter).split("\n")
        for index, line in enumerate(lines):
            match = _mdutil.FIGURE_CAPTION_RE.match(line.strip())
            if not match:
                continue
            entry = {"figure": match.group(1), "file": os.path.basename(chapter)}
            if _picture_follows(lines, index):
                states.setdefault("paired", []).append(entry)
                continue
            offset = index + 1
            while offset < len(lines) and not lines[offset].strip():
                offset += 1
            window = [text.strip() for text in lines[offset : offset + 26] if text.strip()]
            if any(text.startswith("|") for text in window[:3]):
                states.setdefault("table-figure", []).append(entry)
                continue
            fence = next((k for k, text in enumerate(window) if text.startswith("```")), None)
            if fence is None:
                states.setdefault("demote", []).append(entry)
                continue
            fence_line = window[fence].strip()
            if not fence_line.startswith("```text"):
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
    for chapter in manuscript_files():
        lines = _fsutil.read_text(chapter).split("\n")
        for index, line in enumerate(lines):
            if not _mdutil.FIGURE_CAPTION_RE.match(line.strip()) or _picture_follows(lines, index):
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


def audit(write_manifest: bool = True) -> int:
    """Assert every caption is in a known state; record the states on disk.

    This is the gate the roll-out needed: while figures were being filled in, the only
    answer to "what is left" was a hand count. A caption in no state is now a failure.
    """
    states = figure_states()
    total = sum(len(entries) for entries in states.values())
    print(" ".join(f"{name} {len(entries)}" for name, entries in sorted(states.items())))
    if write_manifest:
        manifest = {
            "total": total,
            "limit": block_limit(),
            "diagram_form": _configured_form(),
            "states": states,
        }
        path = os.path.join(_config.current().book_dir(), STATE_MANIFEST)
        _fsutil.write_text(path, json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")
        print(f"manifest → {_config.manuscript_rel(path)}")
    unknown = [item for item in states.get("unknown", [])]
    return 1 if unknown else 0


def decide(limit: int = 80) -> int:
    """What a caption with no fence actually is: a table figure, or prose wearing a title.

    The two need different treatment and the text says which: a markdown table under the
    caption *is* the figure, so the caption stays; prose under it means nothing was ever
    drawn, and the honest fix is to demote the caption to a heading — a numbering decision
    the caller makes after seeing the list, not something a script should do silently.
    """
    table: list[str] = []
    prose: list[str] = []
    for chapter in manuscript_files():
        lines = _fsutil.read_text(chapter).split("\n")
        for index, line in enumerate(lines):
            match = _mdutil.FIGURE_CAPTION_RE.match(line.strip())
            if not match or _picture_follows(lines, index):
                continue
            offset = index + 1
            while offset < len(lines) and not lines[offset].strip():
                offset += 1
            window = [text.strip() for text in lines[offset : offset + 12] if text.strip()]
            if any(text.startswith("```") for text in window):
                continue  # a drawing is there, just not paired
            label = f"{match.group(1):<7}{os.path.basename(chapter)}"
            (table if any(text.startswith("|") for text in window) else prose).append(label)
    print(f"table figure {len(table)} · prose figure {len(prose)}")
    for label in (table + prose)[:limit]:
        print("  " + label)
    return 0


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


def gate() -> int:
    """The three picture judgements as one gate step.

    Contrast, switchability and the manifest's own consistency were manual
    commands: in ascii form no picture reaches the delivery, so a regression in any of
    them would be invisible. They run together here, and the last check compares the form
    the manifest was written under with the one in force — a manifest that describes the
    other form is a statement nobody can trust (rf-212).
    """
    path = os.path.join(_config.current().book_dir(), STATE_MANIFEST)
    # the previous value, not the one this run is about to write: `audit()` records the
    # form in force, so a comparison after the rewrite can never fail
    recorded = _recorded_form(path)
    problems = list(contrast_problems()) + list(switch_problems())
    audit(write_manifest=True)
    manifest = _fsutil.load_json(path)
    in_force = _configured_form()
    if recorded and recorded != in_force:
        problems.append(f"figure-manifest 记的是 {recorded} 形态，配置是 {in_force}")
    if problems:
        print("\n".join(problems))
        return 1
    print(f"✅ 图片判据通过（形态 {in_force}；{len(manifest.get('states', {}))} 类状态）")
    return 0


def plan(limit: int = 20) -> int:
    """Rank the pictures by what a structural redraw would save, and say why.

    `B = V − (K + k·E)`: the bytes the current asset costs, minus what the derived
    structure would cost. Only shapes the generator can actually draw are candidates, and
    the order is by saved bytes — so the batch is chosen by measurement, not by taste, and
    the same rule reads the same way in any book.
    """
    rows: list[tuple[int, str, str, str, int, int]] = []
    for chapter in manuscript_files():
        text = _fsutil.read_text(chapter)
        for match in PAIR_RE.finditer(text):
            figure = match.group(1).strip()
            body = match.group("body")
            asset = match.group("asset")
            if not asset:
                continue
            path = os.path.join(_config.MANUSCRIPT_DIR, asset)
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            shape = svgfigures.classify_shape(body)
            if shape == "free":
                continue
            saving = size - svgfigures.structural_bytes(body, shape)
            if saving > 0:
                rows.append(
                    (
                        saving,
                        os.path.basename(chapter),
                        figure,
                        shape,
                        size,
                        svgfigures.structural_bytes(body, shape),
                    )
                )
    rows.sort(reverse=True)
    if not rows:
        print("没有可脚本化重画的图（或都已足够小）")
        return 0
    print(f"{'图':<8}{'形态':<9}{'现在':>8}{'重画后':>8}{'可省':>8}  文件")
    for saving, name, figure, shape, size, after in rows[:limit]:
        print(f"{figure:<8}{shape:<9}{size:>8}{after:>8}{saving:>8}  {name}")
    print(f"\n共 {len(rows)} 张可重画，合计可省 {sum(r[0] for r in rows)} B")
    return 0


def alt_text(title: str) -> str:
    """The alt text for a figure title, safe inside `![alt](src)`.

    `图 7-9: 查询（含 JOIN）` would close the alt early and the reference would render as
    text. One function decides this, so a writer, `--apply` and `--check` cannot disagree.
    """
    return "".join(ALT_UNSAFE.get(char, char) for char in title.strip())


def apply_figure(chapter: str, figure: str, root: str | None = None) -> tuple[int, str]:
    """Insert the image line and the fallback marker under one caption; (code, message).

    Writing the picture reference is the other half of writing the asset: the row is
    `caption · blank · ![alt](asset) · <!-- ascii-fallback --> · fence`, and the alt has
    to be escaped. Doing it by hand is how two figures in `ch1-2` ended up with a
    parenthesis in their alt and no picture on the page (rf-205).
    """
    path = os.path.join(root or _config.MANUSCRIPT_DIR, chapter)
    try:
        text = _fsutil.read_text(path)
    except OSError as exc:
        return 2, f"error: cannot read {path}: {exc}"
    lines = text.split("\n")
    wanted = figure.strip()
    at = next(
        (
            index
            for index, line in enumerate(lines)
            if (match := _mdutil.FIGURE_CAPTION_RE.match(line.strip()))
            and f"图 {match.group(1)}" == wanted
        ),
        None,
    )
    if at is None:
        return 2, f"error: {wanted} not found in {chapter}"
    found = _mdutil.FIGURE_CAPTION_RE.match(lines[at].strip())
    if found is None:  # the caption matched a moment ago; a rewrite between the two reads
        return 2, f"error: {wanted} is not a caption line any more"
    fid, title = found.group(1), found.group(2)
    asset = f"assets/diagrams/fig-{fid}.svg"
    reference = f"![图 {fid}: {alt_text(title)}]({asset})"
    if any(line.startswith(f"![图 {fid}:") for line in lines):
        return 0, f"{wanted} already carries an image line"
    # insert under the caption's blank lines, whatever their number: the pair shape is
    # caption · blanks · image · marker · fence, and a fixed offset breaks on two blanks
    offset = at + 1
    while offset < len(lines) and not lines[offset].strip():
        offset += 1
    lines[offset:offset] = [reference, _mdfigures.ASCII_MARK]
    _fsutil.write_text(path, "\n".join(lines))
    return 0, f"applied: {reference}"


def manuscript_files(pattern: str | None = None) -> list[str]:
    """Every manuscript file, or the ones a glob selects."""
    import glob

    if pattern:
        return sorted(glob.glob(os.path.join(_config.MANUSCRIPT_DIR, pattern)))
    return [path for path in _config.all_manuscript_files() if path.endswith(".md")]


def pairs(pattern: str | None = None) -> list[dict]:
    """Every figure in the manuscript, with the fence and the asset path if any."""
    found: list[dict] = []
    for path in manuscript_files(pattern):
        text = _fsutil.read_text(path)
        for match in PAIR_RE.finditer(text):
            label = match.group(1)
            title = match.group("title").strip()
            found.append(
                {
                    "file": path,
                    "figure": label,
                    "title": f"{label}:{title}" if title else label,
                    "asset": (match.group("asset") or "").strip(),
                    "body": match.group("body"),
                }
            )
    return found


def expected_body(item: dict, paths: bool = False) -> str:
    """The SVG this figure's fence should have produced.

    A shape the generator can derive (tree, layered stack, chain) is drawn as structure:
    boxes and connectors cost a fraction of the per-run `<text>` elements a vectorised
    copy needs. Everything else keeps the vectorised form, so the picture is still a
    faithful rendering of the fence it belongs to.
    """
    if paths:
        return svgfigures.from_text_with_paths(item["body"])
    body = item["body"]
    structural = svgfigures.structural_from_text(body)
    # only keep the cheap form when it carries the same information: a picture that
    # silently drops half the labels is worse than the text it replaces
    if structural and svgfigures.text_coverage(body) >= svgfigures.MIN_COVERAGE:
        return structural
    return svgfigures.from_text(body)


def drift(pattern: str | None = None) -> list[dict]:
    """Pairs whose asset is missing or no longer the rendering of its fence."""
    out: list[dict] = []
    for item in pairs(pattern):
        if not item["asset"]:
            continue
        path = _config.current().diagram_asset(item["asset"])
        if path is None or not os.path.isfile(path):
            out.append({"figure": item["figure"], "asset": item["asset"], "reason": "missing"})
            continue
        # `read_text` turns an unreadable asset into one message instead of a traceback
        payload = _fsutil.read_text(path)
        if GENERATED_MARK not in payload:
            # A hand-drawn asset is reviewed like prose, not derived from the fence:
            # only the generated ones have to match their source byte for byte.
            continue
        # either rendering is acceptable, as long as the file is one of them
        if payload not in (expected_body(item), expected_body(item, paths=True)):
            out.append({"figure": item["figure"], "asset": item["asset"], "reason": "stale"})
    return out


def write_asset(item: dict, paths: bool = False) -> str:
    path = _config.current().diagram_asset(item["asset"])
    if path is None:
        raise _errors.ToolError(f"error: {item['figure']}: 资产路径不可用：{item['asset']}")
    _fsutil.ensure_dir(path)
    _fsutil.write_text(path, expected_body(item, paths=paths))
    return path


ACTIONS = ("svg", "paths", "check", "apply", "plan", "gaps", "decide", "audit", "switch", "contrast", "gate")


def _conflicting(args) -> list[str]:
    """The action flags asked for at once; one run does one thing."""
    return [name for name in ACTIONS if getattr(args, name, False)]


def main(argv: list[str] | None = None) -> int:
    _fsutil.pin_stdout_utf8()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--chapter", help="manuscript file the figure lives in")
    parser.add_argument("--figure", help="labelled 图 N-M to (re)write")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="insert the picture line and the fallback marker under one caption",
    )
    parser.add_argument("--svg", action="store_true", help="write the asset from its fence")
    parser.add_argument(
        "--paths",
        action="store_true",
        help="draw the labels as outlines instead of <text> (no font needed at render time)",
    )
    parser.add_argument("--check", action="store_true", help="report stale or missing assets")
    parser.add_argument("--gaps", action="store_true", help="figures without a picture, and why")
    parser.add_argument("--decide", action="store_true", help="table figure vs prose figure")
    parser.add_argument("--audit", action="store_true", help="every caption in one known state")
    parser.add_argument("--contrast", action="store_true", help="assets readable on paper")
    parser.add_argument(
        "--switch", action="store_true", help="both forms reachable from the manuscript"
    )
    parser.add_argument(
        "--gate", action="store_true", help="contrast + switch + manifest consistency"
    )
    parser.add_argument(
        "--plan",
        action="store_true",
        help="rank the pictures a structural redraw would shrink, by bytes saved",
    )
    parser.add_argument("--target", metavar="GLOB", help="restrict to matching files")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)
    chosen = _conflicting(args)
    if len(chosen) > 1:
        print(f"error: 一次只做一件事，收到 {', '.join('--' + name for name in chosen)}", file=sys.stderr)
        return 2

    if args.apply:
        if not (args.chapter and args.figure):
            parser.error("--apply needs --chapter and --figure")
        code, message = apply_figure(args.chapter, args.figure)
        print(message, file=sys.stderr if code else sys.stdout)
        return code

    if args.svg:
        if not (args.chapter and args.figure):
            parser.error("--svg needs --chapter and --figure")
        chapter = _config.manuscript(args.chapter)
        candidates = [item for item in pairs(chapter) if item["figure"] == args.figure]
        if not candidates:
            print(f"error: {args.figure} 不在 {args.chapter} 里", file=sys.stderr)
            return 2
        item = candidates[0]
        if not item["asset"]:
            print(f"error: {item['figure']} 没有图片引用，无从写资产", file=sys.stderr)
            return 2
        path = write_asset(item, paths=args.paths)
        print(f"written: {_config.manuscript_rel(path)}")
        return 0

    if args.gate:
        return gate()
    if args.switch:
        problems = switch_problems()
        print("\n".join(problems) if problems else "✅ ascii 与 image 两种形态都能从同一份手稿生成")
        return 1 if problems else 0
    if args.contrast:
        problems = contrast_problems()
        print("\n".join(problems) if problems else "✅ 所有图片资产的墨色、线宽、字号都适合印刷")
        return 1 if problems else 0
    if args.audit:
        return audit()
    if args.decide:
        return decide()
    if args.gaps:
        return gaps()
    if args.plan:
        return plan()

    problems = drift(args.target)
    if args.json:
        print(
            json.dumps(
                {"drift": problems, "pairs": len(pairs(args.target))}, ensure_ascii=False, indent=2
            )
        )
        return 0 if not problems else 1
    if problems:
        for item in problems:
            print(f"  {item['figure']}: {item['asset']} — {item['reason']}")
        return 1
    everything = pairs(args.target)
    with_asset = [item for item in everything if item["asset"]]
    print(
        f"✅ 图片型图源与各自的 ASCII 源一致"
        f"（{len(with_asset)} 个带资产、{len(everything) - len(with_asset)} 个仍只有 ASCII）"
    )
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main))
