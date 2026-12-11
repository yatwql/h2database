#!/usr/bin/env python3
"""
Figure caption audit.

Validates `**图 X-Y: Title**` lines against the verb-object structure spec
in `bookwright/docs/manuals/how-to-write.md` §14.

Three flavours of violation are reported:

  NO_VERB    — caption is a bare noun phrase (no leading action verb)
  TOO_SHORT  — caption body shorter than the configured minimum
  TOO_LONG   — caption body longer than the configured maximum
  VAGUE      — caption uses one of the banned vague nouns (过程/示例/架构)
               with no further qualifier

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
import json
import os
import re
import sys
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from glob import glob

from lib import _baseline, _config, _errors, _fsutil, _mdfigures, _mdutil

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
    kind: str  # NO_VERB / TOO_SHORT / TOO_LONG / VAGUE
    suggestion: str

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


PARENTHETICAL_RE = re.compile(r"^[（(][^（()）]*[）)]$")


# Caption and drawing have to name the same thing. A caption over an empty template can
# say anything and still look right, so nothing caught the pair drifting apart until the
# drawings carried content of their own. The vocabulary below
# is language scaffolding — connective bigrams and figure words — never book vocabulary.
TOPIC_STOP_CHARS = frozenset("的与和及在是按把被从对或为每个各这只那种其所能要会可等即较图")
TOPIC_STOP = frozenset("示例 示意 流程 结构 机制 管理 设计 实现 原理 分析 对比".split())


def topic_thresholds() -> dict:
    """How much of a caption its own drawing and its own section have to echo."""
    return {
        "min_overlap": float(_config.CAPTIONS.get("topic_min_overlap", 0.3)),
        "margin": float(_config.CAPTIONS.get("topic_margin", 0.15)),
        "section_min": float(_config.CAPTIONS.get("topic_section_min", 0.2)),
    }


def topic_tokens(text: str) -> set[str]:
    """Content words a reader would use to recognise what a text is about.

    ASCII identifiers are taken whole — an identifier is its own word — and CJK runs as
    overlapping bigrams: two characters are enough for a reader to hear the topic, and
    coarse enough to survive a different phrasing of it.
    """
    words = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9_.]{2,}", text)}
    for run in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        for i in range(len(run) - 1):
            gram = run[i : i + 2]
            if gram in TOPIC_STOP or (gram[0] in TOPIC_STOP_CHARS and gram[1] in TOPIC_STOP_CHARS):
                continue
            words.add(gram)
    return words


def _overlap(caption: set[str], drawing: set[str]) -> float:
    return len(caption & drawing) / len(caption) if caption else 0.0


def section_heading(lines: list[str], before: int) -> str:
    """The `###` heading of the section a caption at `before` sits in, '' when there is none.

    A `####` heading is a subsection of the `###` above it, so the search passes it; a `#`
    or `##` heading means the caption sits in no `###` section and the reader has nothing
    finer than the chapter to compare with.
    """
    for index in range(before - 1, -1, -1):
        found = _mdutil.HEADING_LINE_RE.match(lines[index].rstrip("\n"))
        if found is None:
            continue
        level = len(found.group(1))
        if level == 3:
            return found.group(2)
        if level < 3:
            return ""
    return ""


def topic_violations(path: str, lines: list[str], limits: dict | None = None) -> list[Violation]:
    """Captions whose words belong to something other than the figure a reader sees.

    Three readings, and the rule is: **the neighbour reading says no, and at least one of
    the caption's own two says no as well**.

      own      how much of the caption its own fence body echoes
               (`own < min_overlap` says no)
      heading  how much of it the `###` heading of the section it sits in echoes
               (`heading < section_min` says no; no `###` heading, no vote)
      neighbour  whether a drawing just before or after echoes the caption better than
               its own does (`best >= own + margin` says no)

    The neighbour reading is what makes the pair suspicious at all — a caption that its own
    drawing echoes and that no other drawing echoes is simply this figure's caption — so it
    is required. The second no is then either the heading or the body: through the body, a
    caption and a drawing written for two different figures stay caught; through the
    heading, a caption that names another section's topic is caught even when its own
    drawing happens to share enough vocabulary to look right.

    The heading vote is knowingly dormant on a book whose captions and section headings
    share no vocabulary — this one's captions name identifiers and its headings name section
    topics, so ~40% of them overlap zero and a vote counted on its own would fire on correct
    figures. Corroboration is the only shape that survives that measurement.
    """
    limits = topic_thresholds() if limits is None else limits
    blocks = _mdfigures.figure_blocks(lines)
    caption_re = _mdutil.figure_shapes()["caption"]
    bodies = [topic_tokens("\n".join(block["body"])) for block in blocks]
    out: list[Violation] = []
    for index, block in enumerate(blocks):
        match = caption_re.match(lines[block["caption"]].strip())
        if match is None:
            continue
        words = topic_tokens(match.group(2))
        if len(words) < 2:
            continue
        own = _overlap(words, bodies[index])
        neighbours = [bodies[i] for i in (index - 1, index + 1) if 0 <= i < len(bodies)]
        best = max((_overlap(words, body) for body in neighbours), default=0.0)
        away = best >= own + limits["margin"]
        if not away:
            continue
        heading = topic_tokens(section_heading(lines, block["caption"]))
        apart = own < limits["min_overlap"]
        shares = ""
        if heading:
            share = _overlap(words, heading)
            apart = apart or share < limits["section_min"]
            shares = f"、与所在小节标题 {share:.0%}"
        if not apart:
            continue
        out.append(
            Violation(
                file=path,
                line=block["caption"] + 1,
                fig_id=block["figure"],
                title=match.group(2),
                kind="TOPIC",
                suggestion=(
                    f"图注与本张图体重合 {own:.0%}、与相邻一张 {best:.0%}{shares}："
                    "让图注和图体同指一节，或把图移到它描述的那一节"
                ),
            )
        )
    return out


def trailing_text(raw: str) -> str:
    """The prose a caption line carries after its closing bold, '' when there is none.

    A caption line is the caption and nothing else: text written after the closing `**`
    is part of the line a reader sees but outside the span every caption reader keys on,
    so it is invisible to the length and verb checks and to the figure audits.
    """
    match = _mdutil.figure_shapes()["caption"].match(raw.rstrip("\n"))
    text = ((match.groups()[-1] if match else "") or "").strip()
    if text and PARENTHETICAL_RE.match(text):
        return ""  # （字段与访问器见 …）belongs to the caption; a sentence does not
    return text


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
                    )
                )
        out.extend(topic_violations(path, lines))
    return out


def render_report(violations: Iterable[Violation], threshold: dict) -> int:
    """Print a human-readable report; return total count."""
    by_file: dict[str, list[Violation]] = {}
    counts = {"NO_VERB": 0, "TOO_SHORT": 0, "TOO_LONG": 0, "VAGUE": 0, "TOPIC": 0}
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
    for k in ("NO_VERB", "VAGUE", "TOO_SHORT", "TOO_LONG", "TOPIC"):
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
    """Baseline identity: which figure, in which file, with which kind of problem.

    The kind is part of the identity. Keyed without it, a figure already in the backlog
    for a length problem could grow a *new* kind of problem — prose after the caption, say
    — and the run would call it recorded and pass.
    """
    return {f"{_manuscript_rel(v.file)}:{v.fig_id}:{v.kind}" for v in violations}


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
        path = _baseline.save(
            "captions", keys, "Reviewed caption backlog: figures written before the verb rule."
        )
        print(f"图注基线已更新：{len(keys)} 项 → {os.path.relpath(path, _config.TOOLCHAIN_ROOT)}")
        return 0

    if args.json:
        return _json_report(args, threshold, violations)
    if args.diff:
        return _diff_report(args, violations)

    new, stale = _baseline.split("captions", keys)
    violations = [v for v in violations if f"{_manuscript_rel(v.file)}:{v.fig_id}:{v.kind}" in new]
    total = render_report(violations, threshold)
    if stale:
        print(f"  基线中有 {len(stale)} 项已不再出现（可用 --update-baseline 收缩）")
    return 0 if total <= threshold["fail_at"] else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
