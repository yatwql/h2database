#!/usr/bin/env python3
"""Stage timings inside one step: printed for a person, read back by the runner.

A delivery step reports one `ok (<seconds>)` line, and where that time went is
invisible: the same HTML has rendered in 80s and in 187s with nothing saying which
phase moved. Each renderer marks its phases as it runs them (`Timer`), every mark
prints one line of a fixed shape, and `make.py` reads those lines back out of the
step's output and records them in the perf window beside the step total.

The line is the interface between the renderer and the runner — a person greps it, a
log reader splits it — so its shape lives here rather than in either side:

    stage <name> <seconds>s

`name` carries no spaces (a reader can split on them) and the seconds carry two
decimals, so the printed values add up to the step's own total to within rounding.

A name that breaks that rule is refused where it is written, not dropped where it is
read: `parse` cannot tell a stage line from a stray sentence, so a spaced name would
simply vanish from the readings.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import time

from lib import _artifacts

STAGE_RE = re.compile(r"^\s*stage\s+(\S+)\s+([0-9]+(?:\.[0-9]+)?)s\s*$")
"""`  stage <name> <seconds>s`, the one line `Timer.step` prints."""


def checked_name(name: str) -> str:
    """`name` if the line it prints would parse back, else a `ValueError`.

    The line is the interface (see the module docstring): `  stage <name> <seconds>s`,
    with the name one whitespace-free token. A name with a space, a tab, or nothing in
    it would produce a line `parse` skips — so the mistake is reported by whoever writes
    the name, at the line that wrote it.
    """
    if not name or name.split() != [name]:
        raise ValueError(f"阶段名必须是单个不含空白的词，否则 parse 会整行丢弃：{name!r}")
    return name


def format_line(name: str, seconds: float) -> str:
    """The line one stage prints."""
    return f"  stage {checked_name(name)} {float(seconds):.2f}s"


class Timer:
    """Marks the end of each phase a step runs; every mark prints what it cost.

    Linear on purpose: a render script is a sequence of blocks, so a mark between two
    of them costs one statement and no re-indentation. The phases are closed where
    they are known to be over, which is also where a reader would look for them.
    """

    def __init__(self, out=None) -> None:
        self._since = time.perf_counter()
        self._out = sys.stdout if out is None else out
        self.entries: list[tuple[str, float]] = []

    def step(self, name: str) -> float:
        """Close the current phase; returns its seconds, rounded as printed.

        Raises `ValueError` for a name the printed line could not carry: a phase that
        disappears from the readings is worse than a step that refuses to run.
        """
        checked_name(name)
        now = time.perf_counter()
        elapsed = round(now - self._since, 2)
        self._since = now
        self.entries.append((name, elapsed))
        print(format_line(name, elapsed), file=self._out, flush=True)
        return elapsed

    @contextlib.contextmanager
    def paused(self):
        """Suspend this timer: what runs inside reports itself through another one.

        A renderer calls a helper that marks its own phases (the split renderer's
        parts/merge/weld). Without this the outer phase would swallow them and the
        lines would add up to more than the step took.
        """
        resumed = time.perf_counter()
        try:
            yield
        finally:
            self._since += time.perf_counter() - resumed


def parse(text: str) -> list[tuple[str, float]]:
    """(name, seconds) for every stage line in `text`, in the order printed."""
    found: list[tuple[str, float]] = []
    for line in text.splitlines():
        match = STAGE_RE.match(line)
        if match:
            found.append((match.group(1), float(match.group(2))))
    return found


SKIP_MARK = "[skip]"
"""What a step puts in front of work it did *not* do; `render/epubcheck.py` prints one."""


def skip_lines(text: str) -> list[str]:
    """The `[skip]` lines a step printed, stripped — the work it did not do.

    A step's stdout is captured, so these lines reach nobody unless the runner reads
    them back. That is how a skipped reading gate came to look like a passed one.
    """
    return [line.strip() for line in text.splitlines() if line.strip().startswith(SKIP_MARK)]


def announce(
    text: str, step: str, log, into: list[tuple[str, float]] | None = None
) -> list[tuple[str, float]]:
    """A step's stage lines, said the one way they are said: printed and logged.

    `parse` finds them in a child's stdout, which is captured and gone once the step
    ends — so a finished run can only be analysed from the log. Every reading therefore
    `Timer` → stdout → log → (perf window).

    Names come back qualified with the step (`to_pdf.weld`): the log line and the perf key
    are then the same string, and a reader can tell two steps' `weld` apart.
    """
    found = [(f"{step}.{name}", seconds) for name, seconds in parse(text)]
    for name, seconds in found:
        print(format_line(name, seconds))
        log.info("stage %s %.2fs", name, seconds)
    if into is not None:
        into.extend(found)
    return found


def stage_table(stages: list[tuple[str, float]]) -> list[str]:
    """One line per step: its phases with their seconds, in the order they ran.

    The per-phase lines are printed as each step finishes, so a run's shape has to be
    reassembled by eye from a screenful. This is the same readings gathered under the
    step they belong to — one line per step, which is what a `deliver` should leave
    behind (`make.py` prints it and logs it). Stages are named `<step>.<phase>`, so the
    grouping needs no extra bookkeeping.
    """
    groups: dict[str, list[tuple[str, float]]] = {}
    for name, seconds in stages:
        step, _, phase = name.partition(".")
        groups.setdefault(step, []).append((phase, seconds))
    lines: list[str] = []
    for step, entries in groups.items():
        phases = " ".join(f"{phase} {seconds:.2f}s" for phase, seconds in entries)
        lines.append(f"{step}: {phases}（阶段合计 {sum(s for _, s in entries):.2f}s）")
    return lines


def _produced(command: str, folder: str) -> list[str]:
    """The files this command produced, in the order the artifact block lists them.

    Which edition is which comes from `lib/_artifacts.artifact_kind`, so the block, the
    comparison report and the stability gate cannot disagree about a name.
    """
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    kinds = {"deliver": ("md", "html", "epub", "pdf"), "print": ("pdf-print",)}[command]
    return [
        name
        for name in names
        if _artifacts.artifact_kind(name) in kinds and os.path.isfile(os.path.join(folder, name))
    ]


def artifact_lines(command: str, dist_dir: str | None = None, pages=None) -> list[str]:
    """What a delivery produced, in the words a reader of the screen cares about.

    Printed last, because that is what the person who pressed the key is looking for:
    which files exist, how big they are, how many pages. The per-step timings are logged
    (and printed above this block) — they explain the run, they are not its result.
    `pages` is injectable so a case can count pages without a PDF reader.
    """
    if command not in DELIVERY_COMMANDS:
        return []
    from lib import _config  # noqa: PLC0415 - importing the config loads a book

    folder = dist_dir or _config.DIST_DIR
    lines: list[str] = []
    for name in _produced(command, folder):
        path = os.path.join(folder, name)
        size = os.path.getsize(path) / (1024 * 1024)
        line = f"{name}  {size:.2f} MB"
        if name.endswith(".pdf"):
            count = (pages or _pdf_pages)(path)
            if count:
                line += f"  {count} 页"
        lines.append(line)
    return lines


WELD_SUMMARY = "pdf-font-merge.json"
"""What the font welder decided, beside the artifact it welded.

Written by `render/pdf_font_merge.py`, read here: the weld runs inside a render step and
its reason is a log line, so the artifact block could show a PDF that grew without
saying why. A file, because this layer may not import the renderer.
"""


def _editions(name: str) -> dict:
    """One state file's per-artifact entries; a missing or unreadable file holds none."""
    from lib import _config  # noqa: PLC0415 - importing the config loads a book

    try:
        with open(_config.state_path(name), encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return {}
    entries = payload.get("editions") if isinstance(payload, dict) else None
    return entries if isinstance(entries, dict) else {}


def _stamp(path: str) -> dict:
    """The artifact as it stands: the two numbers that say an entry describes it."""
    try:
        info = os.stat(path)
    except OSError:
        return {}
    return {"size": info.st_size, "mtime_ns": info.st_mtime_ns}


def _write_editions(name: str, editions: dict) -> str:
    """Store the entries; a state file that cannot be written is not a failed build."""
    from lib import _config  # noqa: PLC0415 - importing the config loads a book

    path = _config.state_path(name)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"editions": editions}, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except OSError:
        return ""
    return path


def weld_lines(command: str, dist_dir: str | None = None) -> list[str]:
    """One line per PDF artifact: whether the font weld took, and if not, why.

    The welder refuses the whole document over one character no embedded face covers,
    and the file then keeps every part's font subset — the size column shows that cost,
    this line names its cause down to the characters. Those come from
    `render/verify_pdf.type3_glyphs`, the same scan the FONTS reading uses, so the two
    answers cannot disagree. A summary entry carries the PDF's size and mtime: when they
    do not match the file on disk, the entry belongs to another build and the line says
    so instead of showing that build's verdict.

    The summary is read from the book's state, not from `dist/`: it is a record of what
    a build decided, and `dist/` holds deliverables. Entries are keyed by artifact name,
    so one file serves both editions.
    """
    if command not in DELIVERY_COMMANDS:
        return []
    from lib import _config  # noqa: PLC0415 - importing the config loads a book

    folder = dist_dir or _config.DIST_DIR
    editions = _editions(WELD_SUMMARY)
    lines: list[str] = []
    for name in _produced(command, folder):
        entry = editions.get(name) if name.endswith(".pdf") else None
        if not isinstance(entry, dict):
            continue
        path = os.path.join(folder, name)
        lines.append(_weld_line(entry) if _describes(entry, path) else WELD_UNRECORDED)
    return lines


WELD_GLYPHS_MAX = 6
WELD_UNRECORDED = "焊接：未记录"
"""Said instead of a verdict the summary cannot prove belongs to the file in `dist/`."""


def _describes(entry: dict, path: str) -> bool:
    """Whether the entry was written for this file as it stands: size and mtime agree.

    A build that did not rewrite the PDF leaves the previous entry beside it, and the
    verdict would then read as this build's. The numbers are what tell the two apart.
    """
    try:
        info = os.stat(path)
    except OSError:
        return False
    return entry.get("size") == info.st_size and entry.get("mtime_ns") == info.st_mtime_ns


def _weld_line(entry: dict) -> str:
    """The weld's verdict in one line: applied, or skipped with the reason."""
    if entry.get("applied"):
        return "焊接：生效"
    reason = str(entry.get("reason") or "").strip() or "原因未记"
    characters = [str(char) for char in entry.get("type3") or []]
    if not characters:
        return f"焊接：跳过（{reason}）"
    # a line for a person: six characters, then the count; the full list is in the log
    shown = "".join(characters[:WELD_GLYPHS_MAX])
    if len(characters) > WELD_GLYPHS_MAX:
        shown += f" 等 {len(characters)} 个"
    return f"焊接：跳过（{reason}：{shown}）"


PART_SCALE_SUMMARY = "pdf-part-scale.json"
# The only row shape reported: a scale read from the page transform, not predicted.
# The renderer imports this string rather than repeating it: two copies drift, and a
# drifted filter drops every real row in silence.
MEASURED_FROM = "pdf-page-transform"
"""How far each part of a produced PDF reads below 1:1 on the page.

Written by `render/pdf_split.py`, read here for the same reason as `WELD_SUMMARY`: a part
the printer shrank prints smaller type than the rest of the book, and nothing else on the
screen says so. The numbers are measured off the artifact's own page transforms, not
predicted from the content. A file, because this layer may not import the renderer.
"""


def measured_part_scales() -> dict[str, list[dict]]:
    """Every artifact's recorded part scales: artifact name -> the rows read off it.

    `record_part_scales` writes it per artifact and `scale_lines` reads it for the
    artifact block; a gate judging the depths (`audit/pdf_part_scale.py`) needs the same
    rows without the stamp check, so the shape is read here once rather than twice.
    """
    out: dict[str, list[dict]] = {}
    for name, entry in _editions(PART_SCALE_SUMMARY).items():
        if not isinstance(entry, dict):
            continue
        out[str(name)] = [row for row in entry.get("parts") or [] if isinstance(row, dict)]
    return out


def part_scale_entries() -> dict[str, dict]:
    """Every artifact's part-scale entry as written, stamp included.

    A gate that judges the rows has to know they describe the file on disk, and that is
    what the stamp is for (`_describes`); the rows alone cannot say whether the PDF was
    rebuilt afterwards.
    """
    return {
        str(name): entry
        for name, entry in _editions(PART_SCALE_SUMMARY).items()
        if isinstance(entry, dict)
    }


def record_part_scales(pdf_path: str, parts: list[dict]) -> str:
    """Store the parts the produced file prints below 1:1; returns the summary path.

    A render writes one entry per artifact, carrying the file's size and mtime, so a
    reading cannot be shown for a PDF that another build wrote (`_describes`). The entry
    lists the shrunk parts only: a render that needed no shrink stores an empty list, and
    an empty list and a missing entry then read the same on screen — nothing to warn
    about — while the log keeps the difference. Each row carries the pages that read at
    that scale and the field that says it was measured from the PDF rather than computed.
    """
    editions = _editions(PART_SCALE_SUMMARY)
    editions[os.path.basename(pdf_path)] = {"parts": list(parts), **_stamp(pdf_path)}
    return _write_editions(PART_SCALE_SUMMARY, editions)


def restamp_part_scales(pdf_path: str) -> None:
    """Re-date the entry to the artifact as it now stands on disk.

    The scales were read off the merged pages, not off the file: what changes afterwards
    is the artifact's bytes and its mtime, and an entry whose mtime no longer matches
    would be read as a reading about another build (`_describes`). Each edition's last
    writer calls this — `render/to_pdf.py` and `render/print_pdf.py` — which is the point
    where no further pass can rewrite the artifact out from under the stamp.
    """
    editions = _editions(PART_SCALE_SUMMARY)
    entry = editions.get(os.path.basename(pdf_path))
    if not isinstance(entry, dict):
        return
    entry.update(_stamp(pdf_path))
    _write_editions(PART_SCALE_SUMMARY, editions)


def scale_line(part: dict) -> str:
    """One shrunk part in one line: its name, the scale measured on the page, its pages."""
    name = str(part.get("name") or "未命名")
    scale = part.get("scale")
    if isinstance(scale, bool) or not isinstance(scale, (int, float)):
        return f"缩放：{name} 读数不可用"
    value = float(scale)
    pages = part.get("pages")
    extent = ""
    if isinstance(pages, int) and not isinstance(pages, bool) and pages > 0:
        extent = f"，{pages} 页"
    return f"缩放：{name} {value:.3f}（{value * 100:.1f}%{extent}）"


def scale_lines(command: str, dist_dir: str | None = None) -> list[str]:
    """One warning line per part the artifact prints below 1:1.

    A shrunk part prints its body smaller than the rest of the book — the columns here,
    the leading and the lines per page follow from that one scale — and the renderer's
    own output says nothing about it. Only shrunk parts are listed, so an all-1:1 render
    adds no line to the artifact block.
    """
    if command not in DELIVERY_COMMANDS:
        return []
    from lib import _config  # noqa: PLC0415 - importing the config loads a book

    folder = dist_dir or _config.DIST_DIR
    editions = _editions(PART_SCALE_SUMMARY)
    lines: list[str] = []
    for name in _produced(command, folder):
        entry = editions.get(name) if name.endswith(".pdf") else None
        if not isinstance(entry, dict) or not _describes(entry, os.path.join(folder, name)):
            continue
        # Only a part whose scale was read off the page transform is reported: an entry
        # written before the reading existed holds a prediction, and a prediction printed
        # as a measurement is worse than silence.
        lines.extend(
            scale_line(part)
            for part in entry.get("parts") or []
            if isinstance(part, dict) and part.get("measured_from") == MEASURED_FROM
        )
    return lines


def _pdf_pages(path: str) -> int:
    """Pages in a PDF, 0 when the file cannot be read (the size line still prints)."""
    try:
        from pypdf import PdfReader  # noqa: PLC0415 - only needed for a PDF artifact
    except ImportError:
        return 0
    try:
        return len(PdfReader(path).pages)
    except Exception:  # a damaged file is reported by verify_pdf, not here
        return 0


def delivery_summary(command: str, notes: list[str]) -> list[str]:
    """The closing lines a delivery prints about gates that may have judged nothing.

    Said once, at the end: the reading-side gate skips when its tool is absent, and a
    delivery log that says only `epub_check ok` leaves "not checked" reading as
    "checked and fine". Empty for every other command — the skip lines belong to the
    delivery, not to whatever ran before it.
    """
    if command != "deliver":
        return []
    if not notes:
        return [f"EPUB 阅读侧：已校验（读数见 {_summary_location()}）"]
    reasons = "；".join(note.split(SKIP_MARK, 1)[-1].strip() for note in notes)
    return [f"EPUB 阅读侧：跳过（{reasons}）——本次交付没有阅读侧读数"]


def _summary_location() -> str:
    """Where the reading side writes its summary, relative to the book root."""
    from lib import _config  # noqa: PLC0415 - importing the config loads a book

    return os.path.relpath(_config.dist("epubcheck.json"), _config.TOOLCHAIN_ROOT)


# The commands whose steps are timed as phases: their readings belong in the perf
# window beside the gate steps, and the names carry the command (`deliver.to_pdf.weld`)
# because the same step runs in `deliver` and `print` with different costs.
DELIVERY_COMMANDS = ("deliver", "print")


def record(
    command: str,
    timed: list[tuple[str, float]],
    total: float,
    stages: list[tuple[str, float]] | None = None,
) -> None:
    """Write one delivery run's step and phase timings to the perf window."""
    if command not in DELIVERY_COMMANDS or not (timed or stages):
        return
    from lib import _perfhistory

    steps = [{"step": f"{command}.{name}", "seconds": round(seconds, 2)} for name, seconds in timed]
    steps += [
        {"step": f"{command}.{name}", "seconds": round(seconds, 2)}
        for name, seconds in (stages or [])
    ]
    # the machine state rides along: a run sharing the host is not comparable to one
    # that had it, and no single step's reading shows the difference
    _perfhistory.record(command, total, steps, context=_perfhistory.machine_context())
