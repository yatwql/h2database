#!/usr/bin/env python3
"""图的内容保真：逐章数出处，把围栏自己点名的声明区间写成 `源：` 与 `省略：` 两行。

`audit/figure_facts.py` 判「有出处的图是否还等于它声称的源码」，而没有一条 `源：` 行时
它只能报「未标注」。这个命令负责补上那一条行：`--report` 逐章数，`--propose` 列出每张
无出处图能推出的候选，`--apply` 只把唯一的那些写进围栏。围栏归属与标记形状都来自
`lib/_mdfigures.py`——门禁读的是同一个函数，所以写进去的行不会被读成别的图。

候选从**围栏自己点名的成员**读，不从图注的散文读。`_mdfigures.asserted_names` 给出这张图
点到的名字（门禁 `audit/figure_members.py` 读的就是它），`lib/figurenames.py` 的
`declarations` 与 `file_index` 把每个名字落回声明它的文件与行，候选就是这些声明行在同一个
文件里的首尾。图注、图注上方那段、图注与围栏之间的导语都不是候选来源：它们写出的坐标常常
属于别的图，照抄就是给门禁递一条没人核过的声明。只有两个文件各自同样可能时才报 `多候选`；
围栏一个已声明成员都不点（`无候选`），或点的类型分属两个文件（那张图画的是一张跨类关系，
`audit/figure_facts.py` 要的是 `示意：`）时同样不猜。有疑问一律往「不写」倒。

写 `源：` 的同时写 `省略：`：区间里声明了、图上没画的成员，就是门禁要求列在 `省略：` 行里的
那串名字，所以两行从同一个区间算一次、写一次。已有 `源：` 或 `示意：` 的图不动——前者是已经
作过的声明，后者说的是这张图不渲染任何一段声明，再写一条 `源：` 只会自相矛盾；因而再跑一次
仍然写 0。

`docs/plan/figure-provenance/README.md` 那类台账把每张图的图注行与围栏行抄了一份（文末 json 围栏，
外加表里的 `（L####）`）：手稿上面一改，抄的那份就静默地过期。`--check` 按手稿实测比一遍，报
`图 N-M: caption 记 L#### 实测 L####`；`--write` 用同一次测量重写两半（json 与表），写前再核
一次，两半不可能各说各话。

Usage:
  python manuscript/figure_provenance.py --report [--chapter NAME]
  python manuscript/figure_provenance.py --propose [--chapter NAME]
  python manuscript/figure_provenance.py --apply [--chapter NAME]
  python manuscript/figure_provenance.py --check [--chapter NAME] [--ledger PATH]
  python manuscript/figure_provenance.py --write [--chapter NAME] [--ledger PATH]

Exit codes: 0 报告、候选列表，以及无处可写的 `--apply`；1 章节写不进去、台账行号与手稿不一致；2 用法。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _mdfigures, figurenames

# Why a figure is skipped by `--apply`: the two statements a fence may already carry, and
# the two answers `span_candidate` gives. The words are the report's words.
ALREADY_TRACED = "已有出处"
# A fence stating it draws no single declaration range (`示意：`) is answered: a `源：` row
# beside it would say the opposite of what the fence says, and `audit/figure_facts.py`
# reads the sketch claim first and skips the figure it applies to.
ALREADY_SKETCH = "已有示意"

# The ledger a campaign keeps: a document under the docs tree that records, per figure, the
# line its caption and its fence had. That copy is what a `--check` protects — the
# manuscript above it moves, and a number nobody re-measured reads like a measurement.
LEDGER = os.path.join("plan", "figure-provenance", "README.md")

# The two lines an entry records, and the word each is reported under.
POSITIONS = {"caption_line": "caption", "fence_line": "fence"}

JSON_FENCE = "```json"
FENCE_CLOSE = "```"
# A table row's first cell carries the figure and the line it was measured at.
TABLE_CELL_RE = re.compile(r"^\|\s*(?P<figure>[^（|]+?)（L(?P<line>\d+)）")
# A section whose heading is a manuscript name: the chapter its table rows belong to.
CHAPTER_HEADING_RE = re.compile(r"^###\s+(?P<chapter>\S+\.md)\s*$")
# The two halves of one json entry line: which figure it is about, and its numbers.
ENTRY_CHAPTER_RE = re.compile(r'"chapter":\s*"(?P<chapter>[^"]*)"')
ENTRY_FIGURE_RE = re.compile(r'"figure":\s*"(?P<figure>[^"]*)"')


def chapters(name: str | None = None) -> list[str]:
    """The chapters this command reads: the one it was given, or every one of the book.

    A book run sweeps the chapter list (`[chapters] files`), because that list is the set
    the provenance ratchet can name: `[figures] provenance_required` opens one chapter at
    a time, so a `源：` row written anywhere else is a claim no entry started. Front and back
    matter sit in their own files under `front`/`back` and are not entries of that list;
    `cover.md` is one, and is dropped on purpose — a title page built from placeholders has
    no captioned figure, so a row in it would belong to nothing. A file named on the
    command line is taken as it is — there a person has already said which file they mean.
    """
    if name:
        return [_config.manuscript(name)]
    return _config.chapter_files(include_cover=False)


class SourceDeclarations:
    """Where the source tree declares the names one drawing points at.

    The proposal has two halves and this is the join between them: `asserted_names` says
    what a fence names (`Type.member`, a call, a backticked name — the vocabulary
    `audit/figure_members.py` already reads), and `figurenames.declarations` says which of
    those names one source line declares. One walk of the tree answers both, so a figure
    is traced to declaration lines it actually names rather than to a coordinate found in
    the prose beside it.

    `files` is `figurenames.file_index` (basename -> paths) and `text` is the one read per
    file: `figurenames.named_types` — the question `audit/figure_facts.py` asks to decide
    whether a drawing spans several types — needs exactly those two.
    """

    def __init__(self, roots: list[str], suffixes: tuple[str, ...]) -> None:
        self.roots = roots
        self.suffixes = suffixes
        self.files = figurenames.file_index(roots)
        self.text: dict[str, str] = {}
        self.declared: dict[str, list[tuple[str, int]]] = {}
        for path in self._source_files():
            for number, line in enumerate(self.read(path).split("\n"), 1):
                for name in figurenames.declarations([line]):
                    self.declared.setdefault(name, []).append((path, number))

    @classmethod
    def of_book(cls) -> SourceDeclarations | None:
        """The tree this book declares, or None when this run can read none.

        A book that declares no `[sources]` — and every fixture book — has nothing to
        trace a drawing to, and `无候选` is the honest answer for it: an empty index would
        make every name look undeclared.
        """
        try:
            roots = [
                _config.source_tree(root["label"])
                for root in _config.source_roots()
                if root.get("path")
            ]
        except (_config.ConfigError, KeyError, TypeError):
            return None
        readable = [root for root in roots if os.path.isdir(root)]
        if not readable:
            return None
        return cls(readable, tuple(_config.source_suffixes()))

    def _source_files(self) -> list[str]:
        """Every file of the tree in a language the book analyses, once each."""
        return sorted(
            {
                path
                for paths in self.files.values()
                for path in paths
                if path.endswith(self.suffixes)
            }
        )

    def read(self, path: str) -> str:
        """One file's text, read once per run."""
        text = self.text.get(path)
        if text is None:
            text = self.text[path] = _fsutil.read_text(path)
        return text

    def lines(self, path: str, start: int, end: int) -> list[str]:
        """The source lines a range names, as the gate slices them."""
        return self.read(path).split("\n")[start - 1 : end]

    def relative(self, path: str) -> str:
        """The path a `源：` row writes: relative to the root that holds the file.

        `audit/figure_facts.py` reads a tag by joining it to each source root, so a path
        relative to its root is the one spelling both sides agree on.
        """
        for root in self.roots:
            found = os.path.relpath(path, root)
            if not found.startswith(".."):
                return found.replace(os.sep, "/")
        return os.path.basename(path)

    def absolute(self, relative: str) -> str | None:
        """The file a written path names, or None when no root has it."""
        for root in self.roots:
            candidate = os.path.join(root, relative)
            if os.path.isfile(candidate):
                return candidate
        return None


def span_candidate(
    body: list[str], tree: SourceDeclarations | None
) -> tuple[tuple[str, int, int] | None, str]:
    """The declaration range a fence names, or why there is no single one.

    The fence is asked because it is the only text that is about this drawing: the members
    it writes are what the drawing puts on the page, so a range containing their
    declarations is a range `audit/figure_facts.py` can compare it against. Each name is
    looked up in the declaration index and grouped by the file declaring it; the file
    declaring the most of them is the candidate and their first and last declaration lines
    are the span. Two files declaring as many names each is `多候选`: picking one would
    make the gate trust a coin flip.

    Two shapes are unwritable for reasons the gate states and this function honours. A fence
    naming no declared member is `无候选` — there is nothing to anchor a range to, and the
    prose beside it names another figure's range often enough that reading it is how a tag
    nobody checked got written. A drawing whose named types live in two files is a map
    across classes: no single file's range speaks for it, `audit/figure_facts.py` reports
    any tag on it (`UNRELATED_RANGE`), and the row it asks for instead is `示意：`.

    A book with no readable source tree (`tree is None`) has no range to offer either.
    """
    if tree is None:
        return None, _mdfigures.CANDIDATE_NONE
    by_file: dict[str, dict[str, list[int]]] = {}
    for name in _mdfigures.asserted_names(body):
        for path, line in tree.declared.get(name, ()):
            by_file.setdefault(path, {}).setdefault(name, []).append(line)
    if not by_file:
        return None, _mdfigures.CANDIDATE_NONE
    types = figurenames.named_types(body, tree.files, tree.suffixes, tree.text)
    if len({path for paths in types.values() for path in paths}) > 1:
        return None, _mdfigures.CANDIDATE_MANY
    deepest = max(len(names) for names in by_file.values())
    best = sorted(path for path, names in by_file.items() if len(names) == deepest)
    if len(best) > 1:
        return None, _mdfigures.CANDIDATE_MANY
    numbers = [line for lines in by_file[best[0]].values() for line in lines]
    return (tree.relative(best[0]), min(numbers), max(numbers)), ""


# A candidate is a range that speaks for the drawing. Two shapes name a figure without
# speaking for it, and both were found by reading real proposals and keeping one: a hull
# over declarations scattered across a file omits hundreds of members the drawing never
# shows (a whole file's range for a drawing of one write), and a hull far wider than the
# declarations it encloses is the file wearing a tag. The numbers are
# `base.json [toolchain]`; the defaults are the calibration of that review.
DEFAULT_OMIT_RATIO_MAX = 1.5
DEFAULT_SPAN_STRETCH_MAX = 10.0


def _limit(key: str, default: float) -> float:
    """One threshold from `base.json [toolchain]`, or the calibrated default."""
    raw = _config.THRESHOLDS.get(key, default)
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def veto_reason(body: list[str], span: tuple[str, int, int], omitted: list[str]) -> str:
    """Why this candidate does not speak for the drawing, or `""` when it does.

    Two readings, both relative to what the drawing itself names: the range may not omit
    more than `provenance_omit_ratio_max` members per drawn name, and it may not be wider
    than `provenance_span_stretch_max` lines per drawn name. A figure that names nothing
    is not judged here — it has no candidate in the first place. A vetoed figure is one a
    person writes `示意：` for, not one to trace against a range that says nothing.
    """
    named = len(_mdfigures.asserted_names(body))
    if not named:
        return ""
    if len(omitted) > _limit("provenance_omit_ratio_max", DEFAULT_OMIT_RATIO_MAX) * named:
        return _mdfigures.CANDIDATE_OMITTED
    width = span[2] - span[1] + 1
    if width > _limit("provenance_span_stretch_max", DEFAULT_SPAN_STRETCH_MAX) * named:
        return _mdfigures.CANDIDATE_STRETCHED
    return ""


def omitted_names(
    body: list[str], span: tuple[str, int, int], tree: SourceDeclarations | None
) -> list[str]:
    """The members the range declares that the drawing does not show, by name.

    This is exactly the list `audit/figure_facts.py` demands an `省略：` row for: every field,
    method and type declared between the two lines and absent from the drawing. It is
    computed from the same span the `源：` row will state, so the two rows written together
    describe one range; the search is a substring one for the same reason the gate's is —
    a name the drawing prints inside a longer word is drawn, not omitted.
    """
    if tree is None:
        return []
    path = tree.absolute(span[0])
    if path is None:
        return []
    declared = figurenames.declarations(tree.lines(path, span[1], span[2]))
    drawing = "\n".join(row for row in body if not _mdfigures.statement_row(row))
    return sorted(name for name in declared if name not in drawing)


def survey(lines: list[str], name: str, tree: SourceDeclarations | None = None) -> list[dict]:
    """Every figure in one chapter, with the range it declares or the one it can state.

    `candidate` and `reason` are filled only for a figure without a statement: a fence that
    carries `源：` or `示意：` is asked nothing, which is why a second `--apply` writes nothing.
    `omitted` is the range's other half — the declared members the drawing leaves out, the
    names the `省略：` row has to list — and is computed from the same candidate the `源：`
    row will state, so the two rows cannot describe different ranges.

    `tree` is the source tree the candidates are read from; None is a run that has none
    (a book with no `[sources]`), where every figure without a row is `无候选`.
    """
    out: list[dict] = []
    for block in _mdfigures.figure_blocks(lines):
        body = block["body"]
        declared = _mdfigures.provenance_row(body)
        candidate: tuple[str, int, int] | None = None
        omitted: list[str] = []
        if declared is not None:
            reason = ALREADY_TRACED
        elif _mdfigures.conceptual_row(body) is not None:
            reason = ALREADY_SKETCH
        else:
            candidate, reason = span_candidate(body, tree)
            if candidate is not None:
                omitted = omitted_names(body, candidate, tree)
                veto = veto_reason(body, candidate, omitted)
                if veto:
                    candidate, omitted, reason = None, [], veto
        out.append(
            {
                "chapter": name,
                "figure": block["figure"],
                "line": block["fence"] + 1,
                "close": block["fence"] + len(body) + 1,
                "declared": declared,
                "candidate": candidate,
                "omitted": omitted,
                "reason": reason,
            }
        )
    return out


def counts(rows: list[dict]) -> dict[str, int]:
    """`writable` / `多候选` / `无候选` / `已有示意` / `已有出处` for a set of figures."""
    tally: dict[str, int] = {"writable": 0, "traced": 0}
    for row in rows:
        if row["declared"] is not None:
            tally["traced"] += 1
        elif row["reason"] == ALREADY_SKETCH:
            tally["sketches"] = tally.get("sketches", 0) + 1
        elif row["candidate"] is not None:
            tally["writable"] += 1
        else:
            tally[row["reason"]] = tally.get(row["reason"], 0) + 1
    return tally


def report(selected: list[str]) -> int:
    """Per chapter: figures total, traced, sketches, and the ones with neither.

    A reading, never a verdict. `未标注` is the figures carrying no statement at all — the
    ones the per-chapter ratchet (`book.toml [figures].provenance_required`) would fail —
    while `示意` is a statement too, so a chapter whose sketches are written but whose
    ranges are not yet traced reads as what it is instead of as a hole.
    """
    total = traced = sketches = 0
    rows: list[str] = []
    for path in selected:
        name = _config.manuscript_rel(path)
        found = survey(_fsutil.read_text(path).split("\n"), name)
        with_tag = sum(1 for row in found if row["declared"] is not None)
        with_sketch = sum(1 for row in found if row["reason"] == ALREADY_SKETCH)
        total += len(found)
        traced += with_tag
        sketches += with_sketch
        rows.append(
            f"{name} · 图 {len(found)} · 有出处 {with_tag} · 示意 {with_sketch}"
            f" · 未标注 {len(found) - with_tag - with_sketch}"
        )
    print("\n".join(rows))
    print(
        f"合计 · 图 {total} · 有出处 {traced} · 示意 {sketches}"
        f" · 未标注 {total - traced - sketches}"
    )
    return 0


def propose(selected: list[str]) -> int:
    """每张无出处的图一行：唯一的候选与它的省略数，或为什么没有。"""
    tree = SourceDeclarations.of_book()
    tally: dict[str, int] = {"writable": 0, "traced": 0}
    for path in selected:
        name = _config.manuscript_rel(path)
        found = survey(_fsutil.read_text(path).split("\n"), name, tree)
        mine = counts(found)
        for key, value in mine.items():
            tally[key] = tally.get(key, 0) + value
        lines = [f"  图 {row['figure']} {_describe(row)}" for row in found if _open(row)]
        if lines:
            print(name)
            print("\n".join(lines))
    print(
        f"候选 {tally['writable']} · 多候选 {tally.get(_mdfigures.CANDIDATE_MANY, 0)} · "
        f"无候选 {tally.get(_mdfigures.CANDIDATE_NONE, 0)} · "
        f"省略过多 {tally.get(_mdfigures.CANDIDATE_OMITTED, 0)} · "
        f"跨度过宽 {tally.get(_mdfigures.CANDIDATE_STRETCHED, 0)} · "
        f"已有示意 {tally.get('sketches', 0)}"
    )
    return 0


def _open(row: dict) -> bool:
    """Whether this figure can still take a row: no `源：` and no `示意：` yet."""
    return row["declared"] is None and row["reason"] != ALREADY_SKETCH


SKETCH_HINT = "→ 建议写 示意："
# Reasons that mean "this drawing has no single declaration range behind it", so the answer
# is the sketch row rather than a `源：` row: too many members to cite, more than one range
# that fits, or none at all.
SKETCH_REASONS = frozenset(
    {
        _mdfigures.CANDIDATE_OMITTED,
        _mdfigures.CANDIDATE_MANY,
        _mdfigures.CANDIDATE_NONE,
        _mdfigures.CANDIDATE_STRETCHED,
    }
)


def _describe(row: dict) -> str:
    """One figure's line in `--propose`: the range it names, and what that range omits.

    A figure no single range can answer for gets the row that can answer for it: the
    suggestion is part of the report, because `--apply` writes only the unique candidate and
    a refusal without a next step is what left these drawings unlabelled.
    """
    if row["candidate"] is None:
        hint = f" {SKETCH_HINT}" if row["reason"] in SKETCH_REASONS else ""
        return f"{row['reason']}{hint}"
    tail = f" · 省略 {len(row['omitted'])}" if row["omitted"] else " · 无省略"
    return f"候选 {_tag(row['candidate'])}{tail}"


def _tag(found: tuple[str, int, int]) -> str:
    """The coordinates of a candidate, without the comment markers around them."""
    return f"{found[0]}:{found[1]}-{found[2]}"


def apply(selected: list[str]) -> int:
    """Write the one candidate each untraced figure states, and count what was skipped.

    Two rows go in, never one: the `源：` row states the range and the `省略：` row states
    what that range declares and the drawing leaves out — the two things
    `audit/figure_facts.py` compares a figure against. Both are computed from one span
    (`survey`), so the rows written together cannot describe different ranges; a span with
    nothing omitted gets no `省略：` row at all, and a row a person already wrote about the
    same drawing is replaced rather than kept beside the computed one.

    One figure is one edit: the `源：` row goes in as the first line inside the fence the
    gate reads, the `省略：` rows at its end, below the drawing. Figures are visited
    bottom-up, so an inserted row never invalidates the line numbers of a figure still to
    be written. Nothing else in the file is touched, and a chapter that writes nothing is
    not rewritten at all.
    """
    tree = SourceDeclarations.of_book()
    written = failed = 0
    skips: list[tuple[str, str, str]] = []
    for path in selected:
        name = _config.manuscript_rel(path)
        lines = _fsutil.read_text(path).split("\n")
        rows = survey(lines, name, tree)
        before = len(lines)
        for row in reversed(rows):
            if row["candidate"] is None:
                skips.append((row["reason"], row["figure"], name))
                continue
            close = _drop_omissions(lines, row)
            omissions = _mdfigures.omission_rows(row["omitted"], _mdfigures.column_budget())
            lines[close:close] = omissions
            lines.insert(row["line"], _mdfigures.source_tag(*row["candidate"]))
            written += 1
        if len(lines) == before:
            continue
        try:
            _fsutil.write_text(path, "\n".join(lines))
        except (_errors.ToolError, OSError) as exc:
            failed += 1
            print(f"error: {name}: {exc}", file=sys.stderr)
    counts = _mdfigures.skip_counts(skips)
    print(f"写 {written} / 跳过 {len(skips)}" + (f"（{counts}）" if counts else ""))
    return 1 if failed else 0


def _drop_omissions(lines: list[str], row: dict) -> int:
    """Remove the `省略：` rows this figure already carries; returns its closing fence.

    The computed row replaces what a person wrote about the same drawing instead of sitting
    beside it: two omission rows make one figure state two different lists, and the gate
    reads both. The closing fence comes back one line closer for each row taken out, which
    is where the new rows go.
    """
    dropped = [
        index
        for index in range(row["line"], row["close"])
        if _mdfigures.carries_omission(lines[index])
    ]
    for index in reversed(dropped):
        del lines[index]
    return row["close"] - len(dropped)


def ledger_path(given: str | None = None) -> str:
    """The document `--check`/`--write` read: the campaign ledger, or the one named."""
    return os.path.abspath(given) if given else os.path.join(_config.DOCS_DIR, LEDGER)


def measured(selected: list[str]) -> dict[tuple[str, str], dict[str, int]]:
    """`(chapter, figure)` -> the caption and fence line the manuscript has now.

    One measurement serves both halves of the ledger and the verdict: `figure_blocks` is
    the pairing `audit/figure_facts.py` reads and `--apply` writes into, so a line number
    that agrees here agrees with the fence a gate will look at.
    """
    out: dict[tuple[str, str], dict[str, int]] = {}
    for path in selected:
        chapter = os.path.basename(path)
        for block in _mdfigures.figure_blocks(_fsutil.read_text(path).split("\n")):
            out[(chapter, block["figure"])] = {
                "caption_line": block["caption"] + 1,
                "fence_line": block["fence"] + 1,
            }
    return out


def records(text: str) -> list[dict]:
    """Every line the ledger records for a figure: the json entries and the table cells.

    The json fence at the end is the machine-readable copy and carries both numbers; a
    table carries the caption line only (`图 N-M（L####）`). Both are copies of the same
    measurement, so both are read: a `--write` that touched one half would leave the
    document telling two stories about one figure.
    """
    lines = text.split("\n")
    out = [
        {
            "half": "表",
            "chapter": chapter,
            "figure": figure,
            "field": "caption_line",
            "recorded": line,
        }
        for chapter, figure, line in _table_cells(lines)
    ]
    for row in _entries(lines):
        for field in POSITIONS:
            out.append(
                {
                    "half": "json",
                    "chapter": row.get("chapter"),
                    "figure": row.get("figure"),
                    "field": field,
                    "recorded": row.get(field),
                }
            )
    return out


def drift(
    rows: list[dict], found: dict[tuple[str, str], dict[str, int]], scope: set[str]
) -> list[dict]:
    """Every recorded line the manuscript no longer has, in the ledger's order.

    `actual` is what the manuscript says now. A figure the manuscript no longer carries
    gets `None`: its recorded line addresses nothing, which is the same defect one step
    worse, and `--write` cannot invent a number for it.

    `scope` is the chapters this run measured, so `--chapter` narrows the ledger with it
    instead of calling every other chapter's rows stale.
    """
    out: list[dict] = []
    for row in rows:
        if row["chapter"] not in scope:
            continue
        here = found.get((row["chapter"], row["figure"]))
        actual = None if here is None else here[row["field"]]
        if actual != row["recorded"]:
            out.append({**row, "actual": actual})
    return out


def _problem_lines(problems: list[dict]) -> list[str]:
    """One line per figure and field: the same number sits in both halves."""
    seen: set[tuple[str, str, str]] = set()
    out: list[str] = []
    for row in problems:
        gone = row["actual"] is None
        key = (str(row["chapter"]), str(row["figure"]), "" if gone else row["field"])
        if key in seen:
            continue
        seen.add(key)
        out.append(_drift_line(row))
    return out


def _drift_line(row: dict) -> str:
    """One stale line as the report's line: `图 X-Y: caption 记 L308 实测 L305`."""
    if row["actual"] is None:
        return f"图 {row['figure']}: 手稿里没有这张图（{row['chapter']}）"
    word = POSITIONS[row["field"]]
    return f"图 {row['figure']}: {word} 记 L{row['recorded']} 实测 L{row['actual']}"


def check(selected: list[str], path: str) -> int:
    """Do the ledger's recorded lines still land on the manuscript? 1 when they do not."""
    scope = _scope(selected)
    rows = [row for row in records(_fsutil.read_text(path)) if row["chapter"] in scope]
    problems = drift(rows, measured(selected), scope)
    lines = _problem_lines(problems)
    for line in lines:
        print(line)
    figures = len({(row["chapter"], row["figure"]) for row in rows})
    if lines:
        print(f"台账 {figures} 张 · 行号不对 {len(lines)} 处（按手稿重写：--write）")
        return 1
    print(f"✅ 台账 {figures} 张图的行号与手稿一致")
    return 0


def write(selected: list[str], path: str) -> int:
    """Rewrite both halves from one measurement, and only once both agree.

    The json entries and the `（L####）` cells are two copies of one measurement, so they
    are written in one pass from one map: rewriting the caption in a table and the fence
    line in the json separately is how the two halves came to disagree. Nothing is written
    until the rewritten text passes the same comparison `--check` makes, so a line this
    command cannot reach stops it instead of leaving half a ledger behind.
    """
    text = _fsutil.read_text(path)
    found = measured(selected)
    scope = _scope(selected)
    lines = text.split("\n")
    first, last = _json_fence(lines)
    chapter = ""
    changed = json_half = table = 0
    for index, line in enumerate(lines):
        heading = CHAPTER_HEADING_RE.match(line)
        if heading:
            chapter = heading.group("chapter")
            continue
        if first <= index < last:
            new, wrote = _rewrite_entry(line, found, scope)
            json_half += wrote
        else:
            new, wrote = _rewrite_cell(line, chapter, found, scope)
            table += wrote
        if new != line:
            lines[index] = new
            changed += 1
    rewritten = "\n".join(lines)
    left = drift(records(rewritten), found, scope)
    if left:
        for line in _problem_lines(left):
            print(line)
        print(f"error: {len(left)} 处写不进去，台账未改动", file=sys.stderr)
        return 1
    if rewritten != text:
        _fsutil.write_text(path, rewritten)
    print(f"改 {changed} 行（json {json_half} · 表 {table}）")
    return 0


def _scope(selected: list[str]) -> set[str]:
    """The chapters this run measured, as the ledger names them."""
    return {os.path.basename(path) for path in selected}


def _json_fence(lines: list[str]) -> tuple[int, int]:
    """Where the ledger's json copy sits: `(first body line, one past the last)`.

    The last fence the document has, because that is the copy at its end; a ledger with
    no such fence is a document this command cannot compare anything against.
    """
    starts = [index for index, line in enumerate(lines) if line.strip() == JSON_FENCE]
    if not starts:
        raise _errors.ToolError(f"台账里没有 {JSON_FENCE} 围栏，无从比对行号")
    for end in range(starts[-1] + 1, len(lines)):
        if lines[end].strip() == FENCE_CLOSE:
            return starts[-1] + 1, end
    raise _errors.ToolError(f"台账的 {JSON_FENCE} 围栏没有闭合")


def _entries(lines: list[str]) -> list[dict]:
    """The json copy's `entries`: one record per figure."""
    first, last = _json_fence(lines)
    try:
        data = json.loads("\n".join(lines[first:last]))
    except json.JSONDecodeError as exc:
        raise _errors.ToolError(f"台账的 json 围栏解析不了：{exc}") from exc
    return [row for row in data.get("entries") or [] if isinstance(row, dict)]


def _table_cells(lines: list[str]) -> list[tuple[str, str, int]]:
    """`(chapter, figure, line)` for every `（L####）` cell, in document order.

    The chapter is the `### <name>.md` heading the row sits under: a figure number alone is
    only an answer inside its chapter.
    """
    out: list[tuple[str, str, int]] = []
    chapter = ""
    for line in lines:
        heading = CHAPTER_HEADING_RE.match(line)
        if heading:
            chapter = heading.group("chapter")
            continue
        found = TABLE_CELL_RE.match(line)
        if found and chapter:
            out.append((chapter, found.group("figure").strip(), int(found.group("line"))))
    return out


def _rewrite_entry(
    line: str, found: dict[tuple[str, str], dict[str, int]], scope: set[str]
) -> tuple[str, int]:
    """One json entry line with both numbers as measured; `(line, wrote a number)`."""
    chapter = ENTRY_CHAPTER_RE.search(line)
    figure = ENTRY_FIGURE_RE.search(line)
    if chapter is None or figure is None or chapter.group("chapter") not in scope:
        return line, 0
    here = found.get((chapter.group("chapter"), figure.group("figure")))
    if here is None:
        return line, 0
    out = line
    for field in POSITIONS:
        out = re.sub(rf'"{field}":\s*\d+', f'"{field}": {here[field]}', out)
    return out, int(out != line)


def _rewrite_cell(
    line: str, chapter: str, found: dict[tuple[str, str], dict[str, int]], scope: set[str]
) -> tuple[str, int]:
    """One table row's `（L####）` cell as measured; `(line, wrote a number)`."""
    if chapter not in scope:
        return line, 0
    cell = TABLE_CELL_RE.match(line)
    if cell is None:
        return line, 0
    here = found.get((chapter, cell.group("figure").strip()))
    if here is None:
        return line, 0
    out = f"{line[: cell.start('line')]}{here['caption_line']}{line[cell.end('line') :]}"
    return out, int(out != line)


def main(argv: list[str] | None = None) -> int:
    _fsutil.pin_stdout_utf8()
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--report", action="store_true", help="逐章数有出处、示意与未标注的图")
    actions.add_argument(
        "--propose", action="store_true", help="列出每张未标注的图：围栏点名的声明区间与省略数"
    )
    actions.add_argument(
        "--apply", action="store_true", help="把唯一的候选写成 `源：` 行与 `省略：` 行"
    )
    actions.add_argument(
        "--check", action="store_true", help="台账记的图注/围栏行号与手稿实测是否一致"
    )
    actions.add_argument(
        "--write", action="store_true", help="按手稿实测重写台账的行号（json 与表同一趟）"
    )
    parser.add_argument("--chapter", help="只做一个手稿文件（文件名）")
    parser.add_argument("--ledger", metavar="PATH", help=f"台账文档，默认 docs/{LEDGER}")
    args = parser.parse_args(argv)

    selected = chapters(args.chapter)
    missing = [path for path in selected if not os.path.isfile(path)]
    if missing or not selected:
        for path in missing:
            print(f"error: 没有这个手稿文件：{os.path.basename(path)}", file=sys.stderr)
        if not selected:
            print("error: 这本书没有列出任何手稿文件", file=sys.stderr)
        return 2

    if args.check:
        return check(selected, ledger_path(args.ledger))
    if args.write:
        return write(selected, ledger_path(args.ledger))
    if args.report:
        return report(selected)
    if args.propose:
        return propose(selected)
    return apply(selected)


if __name__ == "__main__":
    sys.exit(_errors.run(main))
