#!/usr/bin/env python3
"""
Figure caption audit.

Validates `**图 X-Y: Title**` lines against the verb-object structure spec
in `bookwright/docs/manuals/how-to-write.md` §14, and against the figure the
caption sits on.

Seven readings are reported, one kind each:

  NO_VERB    — caption is a bare noun phrase (no leading action verb)
  TOO_SHORT  — caption body shorter than the configured minimum
  TOO_LONG   — caption body longer than the configured maximum
  VAGUE      — caption uses one of the banned vague nouns (过程/示例/架构)
               with no further qualifier
  TRAILING   — prose written after the caption's closing `**`
  TOPIC      — the caption's words belong to a neighbouring figure more than
               to its own (`lib.write_checks.topic_drifts`)
  BODY       — the caption and the figure beside it share no content word at
               all, so the caption describes some other figure

Captions inside fenced code blocks (```text``` / ```java```) are explicitly
skipped so layout-style ASCII inside diagrams cannot trigger false positives.

Usage:
  python captions.py                    # default (normal) threshold
  python captions.py --threshold strict # tighter limits
  python captions.py --threshold loose  # baseline-friendly limits
  python captions.py --json             # machine-readable summary
  python captions.py --diff baseline.json   # report delta vs baseline

Exit codes:
  0  No violations above the configured threshold's `fail_at` count.
  1  Violation count exceeds `fail_at`.
"""

from __future__ import annotations

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from glob import glob

from lib import _baseline, _config, _errors, _fsutil, _mdfigures, _mdutil, write_checks

# Pin stdout to UTF-8 so Chinese terminal output renders correctly on Windows.
_fsutil.pin_stdout_utf8()

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Verb dictionary — heuristic recognition. A caption "passes the verb gate" if
# its leading two characters match any of these. Keep this list close to the
# Vocabulary and presets come from bookwright/data/config/base.json (policy).
LEADING_VERBS = tuple(
    _config.CAPTIONS.get(
        "leading_verbs",
        (
            "展示",
            "对比",
            "拆解",
            "演示",
            "标注",
            "概览",
            "追踪",
        ),
    )
)

# Vague nouns in policy: a caption ending with one passes only when the
# prefix is long enough to qualify it ("Widget 四层架构" passes).
VAGUE_TRAILING = tuple(_config.CAPTIONS.get("vague_trailing", ()))


# Presets (min_chars / max_chars / fail_at) come from policy with safe defaults.
def thresholds() -> dict[str, dict]:
    """Caption length presets for this book, read when needed."""
    return _config.CAPTIONS.get("presets") or {
        "strict": {"min_chars": 8, "max_chars": 30, "fail_at": 0},
        "normal": {"min_chars": 6, "max_chars": 35, "fail_at": 30},
        "loose": {"min_chars": 4, "max_chars": 45, "fail_at": 80},
    }


@dataclass
class Violation:
    file: str
    line: int
    fig_id: str
    title: str
    kind: str  # NO_VERB / TOO_SHORT / TOO_LONG / VAGUE / TRAILING / TOPIC
    suggestion: str
    ident: str = ""  # `caption_identities`'s answer for this caption; '' when unknown

    def to_record(self) -> dict:
        d = asdict(self)
        d["file"] = os.path.relpath(self.file, _config.TOOLCHAIN_ROOT).replace(os.sep, "/")
        return d


def _classify(title: str, threshold: dict) -> tuple[str | None, str]:
    """Return (kind, suggestion) for a single title.

    `kind=None` means the title passes; otherwise one of the violation kinds
    plus a one-line rewrite hint. Order matters: VAGUE wins over NO_VERB so
    captions like "架构" surface the more useful diagnostic.
    """
    body = title.strip()
    length = len(body)

    if length < threshold["min_chars"]:
        return "TOO_SHORT", f"扩展至 ≥ {threshold['min_chars']} 字，补充对象与限定语"
    if length > threshold["max_chars"]:
        return "TOO_LONG", f"压缩至 ≤ {threshold['max_chars']} 字，把次要语境移到正文"

    # Vague trailing nouns with no qualifying prefix (e.g. just "Widget 架构")
    # are flagged. The body must be at least 6 chars before the trailing noun
    # for it to pass — a richer caption like "Widget 四层架构" is fine.
    for tail in VAGUE_TRAILING:
        if body.endswith(tail) and len(body) - len(tail) <= 4:
            return "VAGUE", f"去掉模糊后缀「{tail}」，补充具体动词或维度"

    # Verb gate. We accept a leading 2-char verb from the dictionary;
    # otherwise the caption is "no verb".
    head = body[:2]
    if head not in LEADING_VERBS:
        return "NO_VERB", "前置动词（展示 / 对比 / 拆解 / 标注 / 追踪 …）"

    return None, ""


# Caption and drawing have to name the same thing; the rule itself is
# `lib.write_checks`'s, because a rewrite has to be able to ask it *before* the caption is
# written (`lib/write_checks.write_checked`). These two names stay on this module: the
# gate's readers and its tests ask for them here, and re-exporting beats a second copy.
topic_thresholds = write_checks.topic_limits
topic_tokens = write_checks.topic_tokens
section_heading = write_checks.section_heading


# --- the caption has to name something the figure says ----------------------------------
# `_classify` reads the caption alone and `topic_drifts` reads it against its neighbours, so a
# caption that names a subject no drawing nearby shows passes both: the drift reading only
# fires when another figure echoes the caption *better*, and a group of figures that all sit
# under the wrong captions echoes nothing. This reading asks the absolute question instead —
# does the caption and the figure beside it have one word in common — and it is deliberately
# the weakest form of it. Measured on this book, requiring half of the caption's words in the
# drawing flags 351 of 507 figures, and requiring every identifier flags 40: the drawings
# label identifiers while the captions name topics, so those two rules describe a book this is
# not. What survives is one shared word.
#
# The drawing's words are the rows a reader sees plus the `示意：` row (the figure's own
# statement of what it sketches) and the `<text>` of the SVG drawn from it. `源：`、`省略：`
# and the fence id are left out: they say where the drawing came from, and a caption that only
# matches the provenance has not followed its figure — it still names the one that stood there
# before.
SVG_TEXT = re.compile(r">([^<]*)</text>")


def _without_leading_verb(title: str) -> str:
    """A caption's words without the house verb: the verb is scaffolding, not a subject."""
    for verb in LEADING_VERBS:
        if title.strip().startswith(verb):
            return title.strip()[len(verb) :]
    return title


def _svg_words(asset: str) -> str:
    """The text an SVG figure draws, '' when the asset is missing or not an SVG."""
    if not asset.endswith(".svg"):
        return ""
    payload = _mdfigures.asset_payload(asset)
    return " ".join(SVG_TEXT.findall(payload)) if payload else ""


def figure_words(lines: list[str], block: dict) -> set[str]:
    """The words a captioned figure itself carries: its drawing, its sketch row, its SVG."""
    rows = [
        row
        for row in block["body"]
        if not _mdfigures.statement_row(row) or _mdfigures.carries_conceptual(row)
    ]
    stop = _mdfigures.caption_block_end(lines, block["caption"])
    picture = _mdfigures.picture_asset(lines, block["caption"], stop)
    text = "\n".join(rows) + "\n" + _svg_words(picture)
    return write_checks.topic_tokens(text)


def body_violations(
    path: str, lines: list[str], idents: dict[int, str] | None = None
) -> list[Violation]:
    """Captions that share no content word with the figure they caption.

    A caption and the drawing under it speak different languages on purpose — the drawing
    labels identifiers, the caption names the topic — so nothing requires the caption's words
    to be the drawing's words. What cannot be true is that they share *none*: then the caption
    is describing some other figure, or the figure is drawing some other caption.
    """
    if idents is None:
        idents = caption_identities(lines)
    caption_re = _mdutil.figure_shapes()["caption"]
    out: list[Violation] = []
    for block in _mdfigures.figure_blocks(lines):
        line = block["caption"]
        match = caption_re.match(lines[line].strip())
        if match is None:
            continue
        words = write_checks.topic_tokens(_without_leading_verb(match.group(2)))
        if not words or words & figure_words(lines, block):
            continue
        out.append(
            Violation(
                file=path,
                line=line + 1,
                fig_id=block["figure"],
                title=match.group(2),
                kind="BODY",
                suggestion="图注与图体没有一处共同的实词：把标题改成图体真正画的东西",
                ident=idents.get(line + 1, ""),
            )
        )
    return out


# --- the identity a baseline key names ---------------------------------------------------
# A baseline records captions a person read and accepted, so the key has to name *that
# caption*. It used to name `file:figure-number:kind`, and a figure number is a fact about a
# position in the file: after the figures of a chapter were put in reading order, five
# accepted keys landed on five other captions that nobody had read, and the run called them
# recorded. The caption's own words do not move when the numbers do, so the key is a digest
# of them — folded first, because re-wrapping or re-spacing a title is not a new title.
CAPTION_ID_LEN = 10

# Two captions of one file can read the same (`关键字段分组` appears twice in one chapter), and
# a digest cannot tell them apart: the ordinal they are given in reading order does, and it
# is counted over every caption in the file, not only the violating ones — counting only the
# violations would renumber the survivors as soon as one of the pair was fixed.
CAPTION_ID_ORDINAL = "."

_WHITESPACE = re.compile(r"\s+")


def _folded_title(title: str) -> str:
    """A caption's words without the spacing a rewrite may change."""
    return _WHITESPACE.sub("", title.strip().lower())


def caption_identity(title: str) -> str:
    """The stable identity of one caption: a digest of its folded words."""
    digest = hashlib.sha256(_folded_title(title).encode("utf-8")).hexdigest()
    return digest[:CAPTION_ID_LEN]


def caption_identities(lines: list[str]) -> dict[int, str]:
    """One-based caption line -> the caption's identity within its file.

    Every caption gets one, whether it violates anything or not: a key is read against the
    file, so a key that only existed for violations would change when a violation beside it
    was fixed.
    """
    caption_re = _mdutil.figure_shapes()["caption"]
    in_fence = _mdutil.fence_mask(lines)
    found: list[tuple[int, str]] = []
    for index, raw in enumerate(lines):
        if in_fence[index]:
            continue
        match = caption_re.match(raw.rstrip("\n"))
        if match:
            found.append((index + 1, caption_identity(match.group(2))))
    totals = Counter(ident for _line, ident in found)
    seen: Counter[str] = Counter()
    out: dict[int, str] = {}
    for line, ident in found:
        if totals[ident] > 1:
            seen[ident] += 1
            ident = f"{ident}{CAPTION_ID_ORDINAL}{seen[ident]}"
        out[line] = ident
    return out


def topic_violations(
    path: str,
    lines: list[str],
    limits: dict | None = None,
    idents: dict[int, str] | None = None,
) -> list[Violation]:
    """Captions whose words belong to a figure other than the one beside them.

    `write_checks.topic_drifts` decides (its docstring is the three-reading rule); this
    function only restates a drift as the violation this gate reports, so the same drift is
    refused before a write and judged red after one.
    """
    if idents is None:
        idents = caption_identities(lines)
    return [
        Violation(
            file=path,
            line=drift.line,
            fig_id=drift.fig_id,
            title=drift.title,
            kind="TOPIC",
            suggestion=drift.message,
            ident=idents.get(drift.line, ""),
        )
        for drift in write_checks.topic_drifts(lines, limits)
    ]


def trailing_text(raw: str) -> str:
    """The prose a caption line carries after its closing bold, '' when there is none.

    `lib.write_checks` decides it: a caption line is the caption and nothing else, text
    written after the closing `**` is outside the span every caption reader keys on, and a
    rewrite that derives a caption has to give the same answer before it proposes one.
    """
    return write_checks.caption_trailing(raw)


def scan(threshold: dict, target_glob: str | None = None) -> list[Violation]:
    """Walk every .md file under bookwright/ and return ordered violations."""
    paths: list[str] = []
    if target_glob:
        paths = sorted(glob(os.path.join(_config.TOOLCHAIN_ROOT, target_glob)))
    else:
        paths.extend(sorted(glob(os.path.join(_config.MANUSCRIPT_DIR, "ch*.md"))))
        paths.extend(sorted(glob(os.path.join(_config.MANUSCRIPT_DIR, "appendix-*.md"))))

    out: list[Violation] = []
    for path in paths:
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                lines = fh.readlines()
        except OSError as exc:
            print(f"warning: cannot read {path}: {exc}", file=sys.stderr)
            continue
        in_fence = _mdutil.fence_mask(lines)
        caption_re = _mdutil.figure_shapes()["caption"]
        idents = caption_identities(lines)
        for idx, raw in enumerate(lines):
            if in_fence[idx]:
                continue
            m = caption_re.match(raw.rstrip("\n"))
            if not m:
                continue
            fig_id, title = m.group(1), m.group(2)
            trailing = trailing_text(raw)
            if trailing:
                # a caption line is the caption and nothing else: prose written after the
                # closing bold is invisible to the caption readers and to the figure
                # audits, which key on the caption's own span
                out.append(
                    Violation(
                        file=path,
                        line=idx + 1,
                        fig_id=fig_id,
                        title=title,
                        kind="TRAILING",
                        suggestion=f"把图注后的「{trailing[:12]}…」另起一段",
                        ident=idents.get(idx + 1, ""),
                    )
                )
                continue
            kind, hint = _classify(title, threshold)
            if kind:
                out.append(
                    Violation(
                        file=path,
                        line=idx + 1,
                        fig_id=fig_id,
                        title=title,
                        kind=kind,
                        suggestion=hint,
                        ident=idents.get(idx + 1, ""),
                    )
                )
        out.extend(topic_violations(path, lines, idents=idents))
        out.extend(body_violations(path, lines, idents=idents))
    return out


def render_report(violations: Iterable[Violation], threshold: dict) -> int:
    """Print a human-readable report; return total count."""
    by_file: dict[str, list[Violation]] = {}
    counts = {
        "NO_VERB": 0,
        "TOO_SHORT": 0,
        "TOO_LONG": 0,
        "VAGUE": 0,
        "TRAILING": 0,
        "TOPIC": 0,
        "BODY": 0,
    }
    for v in violations:
        by_file.setdefault(v.file, []).append(v)
        counts[v.kind] = counts.get(v.kind, 0) + 1

    total = sum(counts.values())
    print("=" * 72)
    print(
        f"图注质量审计 (how-to-write §14)  总违规：{total}  阈值："
        f"min={threshold['min_chars']}  max={threshold['max_chars']}"
    )
    print("=" * 72)

    for file, items in sorted(by_file.items()):
        rel = os.path.relpath(file, _config.TOOLCHAIN_ROOT).replace(os.sep, "/")
        print(f"\n## {rel}  ({len(items)} 项)")
        for v in items:
            print(f"  L{v.line:>5} 图 {v.fig_id:<6} [{v.kind}] {v.title}")
            print(f"         → {v.suggestion}")

    print()
    print("---")
    print("按类型汇总：")
    for k in ("NO_VERB", "VAGUE", "TOO_SHORT", "TOO_LONG", "TRAILING", "TOPIC", "BODY"):
        print(f"  {k:<10}: {counts[k]:>4}")
    print(f"  {'TOTAL':<10}: {total:>4}")
    return total


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--threshold",
        choices=list(thresholds()),
        default="normal",
        help="violation threshold preset (default: normal)",
    )
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable JSON summary instead of report"
    )
    parser.add_argument(
        "--diff", metavar="PATH", help="compare against a previously saved JSON baseline"
    )
    parser.add_argument(
        "--target", metavar="GLOB", help="restrict scan to files matching GLOB under bookwright/"
    )
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="accept the current violations as the reviewed backlog",
    )
    return parser


def _manuscript_rel(path: str) -> str:
    """Key fragment for a manuscript file: relative to the manuscript, forward slashes.

    Every accepted list keys by the manuscript-relative path, so moving the manuscript
    inside the book does not invalidate the backlog it was recorded against.
    """
    return os.path.relpath(path, _config.MANUSCRIPT_DIR).replace(os.sep, "/")


def _violation_keys(violations) -> set[str]:
    """Baseline identity: which caption, in which file, with which kind of problem.

    The figure number is deliberately absent — see `caption_identity`. The kind is part of
    the identity. Keyed without it, a figure already in the backlog for a length problem
    could grow a *new* kind of problem — prose after the caption, say — and the run would
    call it recorded and pass.
    """
    return {_violation_key(v) for v in violations}


def _violation_key(violation: Violation) -> str:
    """One baseline key: `file::caption-identity::kind`.

    A violation built without an identity (a caller that judged one caption rather than a
    file) falls back to the digest of its own words, so the key still names the caption
    instead of the number it happens to carry.
    """
    ident = violation.ident or caption_identity(violation.title)
    return f"{_manuscript_rel(violation.file)}::{ident}::{violation.kind}"


def save_baseline(keys: set[str]) -> str:
    """Record the accepted captions under the envelope the inventory reads.

    `keyed_by` says what a key means, so the next reader of the file does not have to
    reverse-engineer it from the strings.
    """
    return _baseline.save_at(
        _baseline.path_for("captions"),
        {"accepted": sorted(keys)},
        note="Reviewed caption backlog: figures written before the verb rule.",
        gate="captions",
        kind="accepted",
        keyed_by="manuscript-path::caption-identity::violation-kind",
    )


def _json_report(args, threshold: dict, violations) -> int:
    payload = {
        "threshold": args.threshold,
        "min_chars": threshold["min_chars"],
        "max_chars": threshold["max_chars"],
        "count": len(violations),
        "violations": [v.to_record() for v in violations],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if len(violations) <= threshold["fail_at"] else 1


def _diff_report(args, violations) -> int:
    """Compare the current run against a saved JSON baseline."""
    try:
        with open(args.diff, encoding="utf-8") as fh:
            baseline = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read baseline {args.diff}: {exc}", file=sys.stderr)
        return 2
    baseline_keys = {(v["file"], v["fig_id"]) for v in baseline["violations"]}
    current_keys = {(v.to_record()["file"], v.fig_id) for v in violations}
    fixed = baseline_keys - current_keys
    new = current_keys - baseline_keys
    print("与基线比较：")
    print(f"  基线违规：{baseline['count']}")
    print(f"  当前违规：{len(violations)}")
    print(f"  已修复  ：{len(fixed)}")
    print(f"  新引入  ：{len(new)}")
    if new:
        print("  新引入的违规：")
        for name, fig_id in sorted(new):
            print(f"    {name} 图 {fig_id}")
    return 0


def main(argv: list[str]) -> int:
    args = _parser().parse_args(argv)
    _config.current()  # an unconfigured book is a refusal, not an empty pass
    threshold = thresholds()[args.threshold]
    violations = scan(threshold, args.target)
    keys = _violation_keys(violations)

    if args.update_baseline:
        path = save_baseline(keys)
        print(f"图注基线已更新：{len(keys)} 项 → {os.path.relpath(path, _config.TOOLCHAIN_ROOT)}")
        return 0

    if args.json:
        return _json_report(args, threshold, violations)
    if args.diff:
        return _diff_report(args, violations)

    new, stale = _baseline.split("captions", keys)
    violations = [v for v in violations if _violation_key(v) in new]
    total = render_report(violations, threshold)
    if stale:
        print(f"  基线中有 {len(stale)} 项已不再出现（可用 --update-baseline 收缩）")
    return 0 if total <= threshold["fail_at"] else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
