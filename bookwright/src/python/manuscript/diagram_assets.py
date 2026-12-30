#!/usr/bin/env python3
"""The pictures in the manuscript: write them from their ASCII source, or check them.

A figure that carries both forms keeps the ASCII block as the source of truth: the
text is what a reader of the repository can diff, and the SVG is its second rendering
(`lib/svgfigures.py`). This script is how the two stay in step — it writes an asset
from the fence it belongs to, and it reports any asset whose bytes no longer match the
fence it was made from.

Usage:
  python manuscript/diagram_assets.py --chapter ch1-topic.md --figure "图 X-Y" --svg [--paths]
  python manuscript/diagram_assets.py --regenerate [--target GLOB] [--form svg|ascii] [--paths]
  python manuscript/diagram_assets.py --check          # every pair in the manuscript
  python manuscript/diagram_assets.py --check --json

Exit codes: 0 in step, or a batch whose remaining figures are reported as skips;
1 drift found or a fence/asset that could not be written; 2 usage or unreadable input —
including a `--target` glob that selects no manuscript.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import (
    _baseline,
    _config,
    _errors,
    _fsutil,
    _mdfigures,
    _mdutil,
    figurenames,
    figurenumbers,
    figurequality,
    svgfigures,
)

# The judgements and the manuscript enumeration live in `lib/figurequality.py`; this
# module is the command that reaches them, so they are imported back under the names
# its entry points call.
from lib.figurequality import (
    PAIR_RE,
    STATE_MANIFEST,
    block_limit,
    configured_form,
    contrast_problems,
    figure_states,
    lead_in_kind,
    manuscript_files,
    pairs,
    picture_asset,
    picture_follows,
    recorded_form,
    states_by_figure,
    switch_problems,
)

# The caption a statement row implies; the row and the caption are then one source read twice.
from manuscript import figures

# What the generator writes into `<desc>`; an asset without it was drawn by hand. The
# constant lives beside the comparison that reads it (`lib/_mdfigures.py`), so ownership
# and drift ask the same thing of the same bytes.
GENERATED_MARK = _mdfigures.GENERATED_MARK

# Characters that end the alt text early: the image syntax is `![alt](src)`, so a
# parenthesis in the title truncates it and the picture silently disappears.
ALT_UNSAFE = {"(": "·", ")": "·", "（": "·", "）": "·"}


def normalise(chapter: str, limit: int = 24) -> tuple[int, str]:
    """Move the prose between a caption and its fence so the two become a pair.

    The block can be one sentence or a whole paragraph — both were keeping figures from
    taking a picture. It goes to the side the words point at (`lead_in_kind`), so nothing
    is reworded: 「以下/下图」 keeps pointing forward from above the picture, 「上图/上述」
    keeps pointing back from below it.

    `limit` is not the ownership window (`_mdfigures.FENCE_WINDOW`): it bounds how much
    prose this command is willing to relocate in one edit, which is a question about the
    paragraph, not about which fence belongs to which caption.
    """
    path = os.path.join(_config.MANUSCRIPT_DIR, chapter)
    lines = _fsutil.read_text(path).split("\n")
    moved = back = forward = 0
    for index in range(len(lines) - 1, -1, -1):
        match = _mdutil.figure_shapes()["caption"].match(lines[index].strip())
        if not match or picture_follows(lines, index):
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
        # `offset` stops on a non-blank line, so the block can never be all blank
        if not block:  # pragma: no cover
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


def gaps(limit: int = 20) -> int:
    """Figures without a picture, and why — the input a next batch is chosen from.

    Four reasons, and they decide different actions: `ready` (the fence follows the
    caption directly, so `--apply` + `--svg` is all it takes), `lead-in` (the caption owns
    a fence but prose sits between them, so the pair has to be normalised first),
    `table-figure` (the table under the caption *is* the figure: no asset to draw, and
    nothing missing) and `no-fence` (no drawing under the caption — nothing to picture).
    Reported rather than silently skipped: a roll-out that cannot say why the rest are
    missing stalls.

    One caption has one drawing, so the question is asked of `_mdfigures.owned_fence` and
    answered with its window (`FENCE_WINDOW`): a four-line look-ahead here used to call a
    caption pictureless while the state machine pairing it found the fence. That function
    reports no 「has a lead-in」 reason — its answer is the fence itself — so `lead-in` is
    derived from where that fence starts: anything between the caption and the fence is
    prose to move.
    """
    counts = {"ready": 0, "lead-in": 0, "table-figure": 0, "no-fence": 0}
    rows: list[tuple[str, str, str]] = []
    for chapter in manuscript_files():
        lines = _fsutil.read_text(chapter).split("\n")
        for index, line in enumerate(lines):
            match = _mdutil.figure_shapes()["caption"].match(line.strip())
            if not match:
                continue
            if picture_follows(lines, index):
                continue
            offset = index + 1
            while offset < len(lines) and not lines[offset].strip():
                offset += 1
            owned, owned_reason = _mdfigures.owned_fence(lines, index)
            if owned is None:
                # the machine's own word for a table figure, not the missing-drawing bucket
                reason = "table-figure" if owned_reason == "table-figure" else "no-fence"
            elif owned[0] == offset:
                reason = "ready"
            else:
                reason = "lead-in"
            counts[reason] += 1
            rows.append((reason, f"图 {match.group(1)}", os.path.basename(chapter)))
    print(" · ".join(f"{reason} {count}" for reason, count in counts.items()))
    for reason, figure, name in rows[:limit]:
        print(f"{reason:<9}{figure:<9}{name}")
    return 0


def audit(write_manifest: bool = True) -> int:
    """Assert every caption is in a known state; record the states on disk.

    This is the gate the roll-out needed: while figures were being filled in, the only
    answer to "what is left" was a hand count. A caption in no state is now a failure.
    """
    states = figure_states()
    total = sum(len(entries) for entries in states.values())
    print(" ".join(f"{name} {len(entries)}" for name, entries in sorted(states.items())))
    path = os.path.join(_config.current().book_dir(), STATE_MANIFEST)
    if write_manifest:
        manifest = {
            "total": total,
            "limit": block_limit(),
            "diagram_form": configured_form(),
            "states": states,
        }
        payload = json.dumps(manifest, ensure_ascii=False, indent=1) + "\n"
        try:
            with open(path, encoding="utf-8") as handle:
                current = handle.read()
        except OSError:
            current = None
        if current != payload:
            _fsutil.write_text(path, payload)
        print(f"manifest → {_config.manuscript_rel(path)}")
    unknown = [item for item in states.get("unknown", [])]
    return 1 if unknown else 0


def decide(limit: int = 80) -> int:
    """What a caption with no fence actually is: a table figure, or prose wearing a title.

    The two need different treatment and the text says which: a markdown table under the
    caption *is* the figure, so the caption stays; prose under it means nothing was ever
    drawn, and the honest fix is to demote the caption to a heading — a numbering decision
    the caller makes after seeing the list, not something a script should do silently.

    The window is `_mdfigures.owned_fence`'s, so this reading counts the same `table-figure`
    bucket the manifest records instead of re-deriving it three lines further out.
    """
    table: list[str] = []
    prose: list[str] = []
    for chapter in manuscript_files():
        lines = _fsutil.read_text(chapter).split("\n")
        for index, line in enumerate(lines):
            match = _mdutil.figure_shapes()["caption"].match(line.strip())
            if not match or picture_follows(lines, index):
                continue
            _fence, reason = _mdfigures.owned_fence(lines, index)
            if reason not in ("table-figure", "no-fence"):
                continue  # a drawing is there, or a listing: not this question
            label = f"{match.group(1):<7}{os.path.basename(chapter)}"
            (table if reason == "table-figure" else prose).append(label)
    print(f"table figure {len(table)} · prose figure {len(prose)}")
    for label in (table + prose)[:limit]:
        print("  " + label)
    return 0


def gate() -> int:
    """The four picture judgements as one gate step.

    Contrast, switchability and the manifest's own consistency were manual
    commands: in ascii form no picture reaches the delivery, so a regression in any of
    them would be invisible. They run together here, and the last check compares the form
    the manifest was written under with the one in force — a manifest that describes the
    other form is a statement nobody can trust.

    Drift is the fourth: an asset's bytes are a statement about which fence the figure
    is, and 110 of them disagreed with their fence while no gate looked. It is a ratchet
    over `baselines/figure-assets.json` — a file's count may fall, never rise — because
    a backlog of drawings to re-render is not something one pass can clear.

    The captions `drift()` cannot reach are reported beside it: a caption whose own picture
    line renders a different fence owns no fence at all, so there is nothing to compare and
    the pair that disagrees most loudly stayed silent. They are printed by figure and
    counted on their own line, never added into the ratchet's number: one total would let a
    fall among the stale assets hide a rise among these (`elsewhere`).
    """
    path = os.path.join(_config.current().book_dir(), STATE_MANIFEST)
    # the previous value, not the one this run is about to write: `audit()` records the
    # form in force, so a comparison after the rewrite can never fail
    recorded = recorded_form(path)
    problems = list(contrast_problems()) + list(switch_problems())
    audit(write_manifest=True)
    manifest = _fsutil.load_json(path)
    in_force = configured_form()
    if recorded and recorded != in_force:
        problems.append(f"figure-manifest 记的是 {recorded} 形态，配置是 {in_force}")
    stale = drift()
    accepted = accepted_drift()
    problems.extend(drift_rises(stale_counts(stale), accepted))
    mismatched = elsewhere()
    print(
        f"  资产与围栏不一致 {len(stale)} 张"
        f"（已接受 {sum(accepted.values())} 张，分章见 baselines/{ASSET_BASELINE}.json）"
        f" + 图注与其资产不符 {len(mismatched)} 张（单独计数，逐条见下）"
    )
    for row in mismatched:
        print(f"    图注与资产不符 {row['figure']} {row['file']} — {row['asset']}")
    pairs = figurequality.adjacent_pairs()
    if pairs:
        # not a verdict: a caption followed by another caption is this book's own shape
        print(f"  {len(pairs)} 处图注紧邻（共用一张图或是丢了图，需对照标题判断），例如：")
        for item in pairs[:3]:
            print(
                f"    图 {item['figure']}「{item['title']}」→ 图 {item['next_figure']}「{item['next_title']}」"
            )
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

    `图 X-Y: 查询（含 JOIN）` would close the alt early and the reference would render as
    text. One function decides this, so a writer, `--apply` and `--check` cannot disagree.
    """
    return "".join(ALT_UNSAFE.get(char, char) for char in title.strip())


def apply_figure(chapter: str, figure: str, root: str | None = None) -> tuple[int, str]:
    """Insert the image line and the fallback marker under one caption; (code, message).

    Writing the picture reference is the other half of writing the asset: the row is
    `caption · blank · ![alt](asset) · <!-- ascii-fallback --> · fence`, and the alt has
    to be escaped. Doing it by hand is how two figures ended up with a
    parenthesis in their alt and no picture on the page.
    """
    path = os.path.join(root or _config.MANUSCRIPT_DIR, chapter)
    try:
        text = _fsutil.read_text(path)
    # read_text turns its own OSError into a ToolError, so this handler cannot be reached
    except OSError as exc:  # pragma: no cover
        return 2, f"error: cannot read {path}: {exc}"
    lines = text.split("\n")
    wanted = figure.strip()
    at = next(
        (
            index
            for index, line in enumerate(lines)
            if (match := _mdutil.figure_shapes()["caption"].match(line.strip()))
            and f"图 {match.group(1)}" == wanted
        ),
        None,
    )
    if at is None:
        return 2, f"error: {wanted} not found in {chapter}"
    found = _mdutil.figure_shapes()["caption"].match(lines[at].strip())
    # the line matched a moment ago, so only a concurrent rewrite could unmake it
    if found is None:  # pragma: no cover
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


def expected_body(item: dict, paths: bool = False) -> str:
    """The SVG this figure's fence should have produced.

    The rendering is `_mdfigures.rendered_body`, which ownership reads as well: an asset
    that is the rendering of another fence is evidence about which fence this caption
    owns, and a second renderer here would make that evidence a third opinion.
    """
    return _mdfigures.rendered_body(item["body"], paths=paths)


def drift(pattern: str | None = None) -> list[dict]:
    """Pairs whose asset is missing or no longer the rendering of its fence.

    The comparison is `_mdfigures.renders_fence`, the same bytes test the ownership
    predicate uses to say a caption whose drawing is above it is still its own. A
    hand-drawn asset is reviewed like prose, not derived from the fence: only the
    generated ones have to match their source byte for byte.
    """
    out: list[dict] = []
    for item in pairs(pattern):
        if not item["asset"]:
            continue
        payload = _mdfigures.asset_payload(item["asset"])
        if payload is None:
            out.append(_drift_row(item, "missing"))
            continue
        if _mdfigures.renders_fence(payload, item["body"]):
            continue
        if GENERATED_MARK not in payload:
            continue
        out.append(_drift_row(item, "stale"))
    return out


def _drift_row(item: dict, reason: str) -> dict:
    """One drift finding, keyed by the manuscript file the baseline counts."""
    return {
        "file": os.path.basename(item["file"]),
        "figure": item["figure"],
        "asset": item["asset"],
        "reason": reason,
    }


def elsewhere(pattern: str | None = None) -> list[dict]:
    """Captions whose own picture line renders a different fence than the one above them.

    Ownership refuses an upward claim when the caption's asset draws another fence, and
    that refusal was the one judgement nothing read: `drift()` compares an asset only
    against the fence its caption *owns*, so a caption that owns none — because its asset
    says the drawing above is somebody else's — disappeared from the reading entirely.
    These are the pairs whose two statements provably disagree, and a reader can name them
    without opening a single file, so the gate reports every one of them.

    They are not stale assets: nothing can be re-rendered until the caption or the drawing
    moves, and the fix is an editorial decision about which of the two is right. They are
    therefore counted beside the ratchet rather than in it — one number holding both would
    let a fall among the stale assets hide a rise among these.
    """
    rows: list[dict] = []
    for path in manuscript_files(pattern):
        lines = _fsutil.read_text(path).split("\n")
        for index, line in enumerate(lines):
            match = _mdutil.figure_shapes()["caption"].match(line.strip())
            if match is None:
                continue
            _fence, reason = _mdfigures.owned_fence(lines, index)
            if reason != _mdfigures.OWNED_ELSEWHERE:
                continue
            stop = _mdfigures.caption_block_end(lines, index)
            rows.append(
                {
                    "file": os.path.basename(path),
                    "figure": f"图 {match.group(1)}",
                    "asset": picture_asset(lines, index, stop),
                }
            )
    return rows


# ── 资产字节的存量：不一致的图记成棘轮 ───────────────────────────
# 110 个资产的字节与它们的围栏不一致，而没有一个门禁因此判红：字节是第四种「配对意见」，
# 不记进棘轮就只能靠人再数一次。每文件的存量记在 baselines/figure-assets.json，
# 只许降不许升。
ASSET_BASELINE = "figure-assets"


def stale_counts(rows: list[dict]) -> dict[str, int]:
    """Stale or missing assets per manuscript file: the key the baseline records."""
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["file"]] = counts.get(row["file"], 0) + 1
    return counts


def accepted_drift() -> dict[str, int]:
    """The stale assets this book has accepted, per manuscript file."""
    files = _baseline.load_raw(ASSET_BASELINE).get("files") or {}
    return {str(name): int(count) for name, count in files.items()}


def drift_rises(counts: dict[str, int], accepted: dict[str, int]) -> list[str]:
    """Files whose stale assets exceed what was accepted: a rise fails, a fall passes."""
    return [
        f"{name} {count} 张资产与围栏不一致 > 已接受 {accepted.get(name, 0)} 张"
        for name, count in sorted(counts.items())
        if count > accepted.get(name, 0)
    ]


def write_asset(item: dict, paths: bool = False) -> str:
    path = _config.current().diagram_asset(item["asset"])
    if path is None:
        raise _errors.ToolError(f"error: {item['figure']}: 资产路径不可用：{item['asset']}")
    payload = expected_body(item, paths=paths)
    if not carries_drawing(payload):
        # an asset nothing was drawn into is not a picture: refusing it here names the
        # figure in the batch report, where overwriting a good asset with an empty box
        # would name nothing at all
        raise _errors.ToolError(f"渲染结果没有画出任何内容：{item['asset']}")
    _fsutil.ensure_dir(path)
    _fsutil.write_text(path, payload)
    return path


# The elements the two renderers draw with: an asset holding none of them is an empty
# frame — its `<svg>`, its `<desc>` and the ink colour, and nothing a reader can see.
DRAWN_ELEMENTS = ("<path ", "<text ", "<rect ", "<line ")


def carries_drawing(svg: str) -> bool:
    """Whether an asset holds a drawn element at all, or only its empty frame.

    Asked of the rendered text, not of the fence, because `--paths` draws each run's
    outlines and `from_text_with_paths` skips a run whose face or glyph it cannot read:
    fontTools is optional and the two faces are files on the machine, so without them
    every label disappears. Both checks that look at an asset then agree with it —
    `--check` compares it against the renderer that produced it, and the contrast gate
    finds no `font-size` to judge — which is why the writer asks before it writes.
    """
    return any(tag in svg for tag in DRAWN_ELEMENTS)


# ── 批量重生成：一条命令写一种形态 ────────────────────────────────────────────
# The two forms are one pipeline with one entry point (`design.md`): the caption finds
# the fence it owns (`_mdfigures.owned_fence`), and what differs is only the product —
# a second rendering of the block, or the block itself, re-anchored under its caption.
FORMS = ("svg", "ascii")
SKIP_DETAIL_LIMIT = 20


def _report(written: int, moved: int | None, skips: list[tuple[str, str, str]]) -> None:
    """One summary line, then the skips themselves: a skip is a statement, not a failure.

    A skip is one statement about one action, so a figure can appear in two counts (a body
    the state machine calls a table or a listing, and a fence that may not be moved).
    """
    parts = [f"写 {written}"] + ([f"移动 {moved}"] if moved is not None else [])
    counts = _mdfigures.skip_counts(skips)
    parts.append(f"跳过 {len(skips)}" + (f"（{counts}）" if counts else ""))
    print(" / ".join(parts))
    for reason, figure, name in skips[:SKIP_DETAIL_LIMIT]:
        print(f"  跳过 图 {figure} {name} — {reason}")
    if len(skips) > SKIP_DETAIL_LIMIT:
        print(f"  …… 另有 {len(skips) - SKIP_DETAIL_LIMIT} 条在汇总里计数，未逐条列出")


def source_tree() -> figurenames.SourceTree | None:
    """The book's tree, or None when it declares none a run can read — and said out loud.

    A writer with no tree has nothing to refuse a name with; a run that kept quiet about
    it would read as a clean check, which is how the figures naming members the tree never
    had got written. What a refusal means is `lib/figurenames.py`'s.
    """
    tree = figurenames.SourceTree.of_book()
    if tree is None:
        print("  成员名校验跳过：这本书没有可读的源码树")
    return tree


def unknown_members(tree: figurenames.SourceTree | None, figure: str, body: list[str]) -> bool:
    """Whether the fence names a member this tree never declares; reports it when it does."""
    absent = tree.absent(body) if tree else []
    if not absent:
        return False
    print(f"error: 图 {figure}: 正文点名了树里没有的成员：{'、'.join(absent)}", file=sys.stderr)
    return True


def regenerate_svg(target: str | None = None, paths: bool = False) -> int:
    """Write every figure's asset from the fence its caption owns; count the skips.

    The fence is found by ownership rather than by the picture pairing: an asset already
    present, or a row whose spacing has moved since the figure was written, no longer
    hides the drawing from the writer. The asset path still comes from the picture line
    as it always has — a figure without one is written by `--apply` first, not guessed
    here — and those labels are reported as skips instead of failing the run.
    """
    written = failed = 0
    skips: list[tuple[str, str, str]] = []
    tree = source_tree()
    for chapter in manuscript_files(target):
        name = os.path.basename(chapter)
        lines = _fsutil.read_text(chapter).split("\n")
        for index, line in enumerate(lines):
            match = _mdutil.figure_shapes()["caption"].match(line.strip())
            if match is None:
                continue
            figure = match.group(1)
            fence, reason = _mdfigures.owned_fence(lines, index)
            if fence is None:
                skips.append((reason, figure, name))
                continue
            asset = picture_asset(lines, index, fence[0])
            if not asset:
                skips.append(("no-image-line", figure, name))
                continue
            if unknown_members(tree, figure, fence[2]):
                failed += 1
                continue
            item = {"figure": figure, "asset": asset, "body": "\n".join(fence[2])}
            try:
                write_asset(item, paths=paths)
            except (_errors.ToolError, OSError) as exc:
                failed += 1
                print(f"error: 图 {figure}: {exc}", file=sys.stderr)
                continue
            written += 1
    _report(written, None, skips)
    return 1 if failed else 0


def _switches_form(row: str) -> bool:
    """Whether the row is the picture line or its fallback marker: the `diagram_form` switch.

    These two rows are the whole of the "switch form with one config line" contract: with
    `diagram_form = "image"` the picture lives only here, so a rewrite of the fence below
    them carries them along instead of dropping them.
    """
    return bool(_mdfigures.IMAGE_FIGURE_RE.match(row)) or row.strip() == _mdfigures.ASCII_MARK


def regenerate_ascii(target: str | None = None) -> int:
    """Rewrite every fence body in place, and move the drawings a reader cannot find.

    Two things happen per caption, and both are stated rather than invented: the body is
    re-emitted with the source range it declares, and a drawing the state machine calls
    `movable` is moved up under its caption so a reader meets the picture where the
    numbering says it is. The statement row is written here rather than kept from the
    manuscript (`_mdfigures.figure_rows`): the range the fence declares, the one its
    surroundings name, or the sketch it is when neither speaks for the drawing. Only the
    prose changes place:
    the picture line and the fallback marker above the fence travel with the drawing,
    untouched. A block
    the machine calls something else (a bridge paragraph, a listing) is never
    restructured: the prose says which way it points, and a rewrite that guesses is worse
    than the shape it found.
    """
    states = states_by_figure()
    written = moved = failed = 0
    skips: list[tuple[str, str, str]] = []
    tree = source_tree()
    for chapter in manuscript_files(target):
        name = os.path.basename(chapter)
        lines = _fsutil.read_text(chapter).split("\n")
        before = "\n".join(lines)
        # bottom-up: every edit lands below the caption it belongs to, so the indexes of
        # the captions still to visit stay valid
        for index in range(len(lines) - 1, -1, -1):
            match = _mdutil.figure_shapes()["caption"].match(lines[index].strip())
            if match is None:
                continue
            figure = match.group(1)
            fence, reason = _mdfigures.owned_fence(lines, index)
            if fence is None:
                skips.append((reason, figure, name))
                continue
            start, end, body = fence
            if unknown_members(tree, figure, body):
                failed += 1
                continue
            across = bool(tree and tree.spans_types(body))
            rows = _mdfigures.figure_rows(lines, index, start, body, across, chapter=chapter)
            if rows != body:
                lines[start + 1 : end] = [*rows, lines[end - 1]]
                end = start + len(rows) + 2
                written += 1
                implied = figures.suggested(lines, index, rows)  # the row this run wrote
                if implied:
                    print(f"  建议图注 图 {figure} → {implied}")
            prefix = lines[index + 1 : start]
            anchor = [row for row in prefix if _switches_form(row)]
            between = [row for row in prefix if not _switches_form(row)]
            while between and not between[0].strip():
                between.pop(0)
            while between and not between[-1].strip():
                between.pop()
            if not between:
                continue
            movable = states.get((name, figure), "") == "movable"
            if not movable or lead_in_kind(" ".join(between)) == "forward":
                skips.append(("anchored", figure, name))
                continue
            head = ["", *anchor, ""] if anchor else [""]
            lines[index + 1 : end] = [*head, *lines[start:end], "", *between]
            moved += 1
        if "\n".join(lines) != before:
            try:
                _fsutil.write_text(chapter, "\n".join(lines))
            except (_errors.ToolError, OSError) as exc:
                failed += 1
                print(f"error: {name}: {exc}", file=sys.stderr)
    _report(written, moved, skips)
    return 1 if failed else 0


def regenerate(target: str | None = None, form: str = "svg", paths: bool = False) -> int:
    """Rewrite every figure in one form, then keep the book's numbering honest.

    A figure inserted or deleted shifts every number after it, and the references to them
    are prose in whichever chapter quotes them — `ef921d71d2` edited eleven files by hand
    for one figure. The pass is `lib/figurenumbers.py`, the one `renumber_figures.py` runs,
    and it is book-wide: the reference that has to follow a renumbered figure is in the
    chapter quoting it, not in the one this run rewrote. A book already numbered 1…N is
    written to nowhere.
    """
    if form == "ascii":
        code = regenerate_ascii(target)
    else:
        code = regenerate_svg(target, paths=paths)
    report = figurenumbers.renumber(write=True)
    print(figurenumbers.summary(report, True))
    return code or (0 if report["verified"] else 1)


ACTIONS = (
    "svg",
    "check",
    "apply",
    "plan",
    "gaps",
    "decide",
    "audit",
    "switch",
    "contrast",
    "gate",
    "regenerate",
)


def _conflicting(args) -> list[str]:
    """The action flags asked for at once; one run does one thing."""
    return [name for name in ACTIONS if getattr(args, name, False)]


def _writes_svg(args) -> bool:
    """Whether this run writes SVG assets: the only thing `--paths` changes."""
    return bool(args.svg or (args.regenerate and (args.form or "svg") == "svg"))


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
        help="draw the labels as outlines instead of <text> (no font needed at render time);"
        " an option of --svg and --regenerate --form svg, not an action of its own",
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
        "--gate",
        action="store_true",
        help="contrast + switch + manifest consistency + asset drift (ratcheted)",
    )
    parser.add_argument(
        "--plan",
        action="store_true",
        help="rank the pictures a structural redraw would shrink, by bytes saved",
    )
    parser.add_argument(
        "--regenerate",
        action="store_true",
        help="rewrite every figure in one form (see --form), skip reasons included",
    )
    parser.add_argument(
        "--form",
        choices=FORMS,
        help="what --regenerate writes: svg assets (default) or ascii fence bodies",
    )
    parser.add_argument("--target", metavar="GLOB", help="restrict to matching files")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)
    if args.form and not args.regenerate:
        print("error: --form 只与 --regenerate 一起用", file=sys.stderr)
        return 2
    chosen = _conflicting(args)
    if len(chosen) > 1:
        print(
            f"error: 一次只做一件事，收到 {', '.join('--' + name for name in chosen)}",
            file=sys.stderr,
        )
        return 2
    # `--paths` is an option of the SVG writer, not an action: it changes how an asset is
    # drawn, so asking for it beside a run that writes no asset is a usage error rather
    # than a flag silently ignored.
    if args.paths and not _writes_svg(args):
        print(
            "error: --paths 只用在写 SVG 资产时：--svg，或 --regenerate（--form svg）",
            file=sys.stderr,
        )
        return 2
    # A glob that selects no manuscript is a typo, not an empty batch: reporting "wrote 0"
    # for it would read as a clean run over a target that does not exist.
    if args.target and not manuscript_files(args.target):
        print(f"error: --target {args.target} 没有匹配的手稿文件", file=sys.stderr)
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
    if args.regenerate:
        return regenerate(args.target, args.form or "svg", paths=args.paths)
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
