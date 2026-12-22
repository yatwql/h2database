#!/usr/bin/env python3
"""Shared actions for the CLI, TUI and Web entry points.

Every channel funnels into these functions so behaviour stays identical
regardless of how the toolchain is started.

The snapshot actions take their arguments as keyword arguments of `run`, and every
channel passes them the same way: `label` (the edition label; `""` means today),
`force` (a label already in use is replaced; the old snapshot goes to the trash) and
`suffix` (take `<label>-2` instead of replacing). `snapshot-delete` takes `label`
only. The work itself is `core/snapshots.py`; this module renders it.
"""

from __future__ import annotations

import contextlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import subprocess
import threading
import time

from lib import _config, _errors, _fsutil, _llm, _log

from core import archives, ingest_report, progress, rebuild_book, snapshots, source_sync, template_sync
from core import snapshot_compare as compare_service

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# How often a silent child reports that it is still working. Ten seconds is short
# enough to feel alive and long enough not to flood a two-minute render.
HEARTBEAT_S = 10.0


def repo_root() -> str:
    """Parent of the active book — the directory child scripts run in.

    A function, not a constant: an installed toolchain has no checkout, and the
    book is only known once the entry point has parsed --book.
    """
    return os.path.dirname(_config.current().root)


MAKE = os.path.join(PY_ROOT, "make.py")
LOG = _log.get_logger("app")

ACTIONS = {
    "status": "显示书籍、配置与 LLM 状态",
    "analyze": "源码 → 手稿：缺文件的章写整章骨架，已有文件只重算标记块",
    "analyze-llm": "源码 → 手稿（导读/小结用 LLM 润色，事实仍确定性）",
    "replan-chapters": "重新规划章节（LLM 按源码清单重写章节映射，旧章节先备份）",
    "plan-chapters": "预览章节规划（LLM 给出分章方案但不写入）",
    "longform-review": "LLM 长文审稿（计费）：起草/审稿/修复，只读报告（不改手稿）",
    "analyze-refresh": "重算手稿里的表格与坐标：只改已标记的事实块，正文不动",
    "analyze-markers": "预览事实块标记的插入位置（不写入）；按提示用 --block/--at 逐章应用",
    "build": "手稿 → 合并 Markdown + HTML",
    "check": "运行全部质量门禁",
    "test": "运行测试套件",
    "deliver": "构建 PDF 与 EPUB（按需）",
    "deliver-all": "手稿 → Markdown + HTML + EPUB + 标准版与印刷版 PDF",
    "print": "生成印刷版 PDF（章封面、点线目录、页眉页脚）",
    "llm-ask": "用配置的 provider 回答一个问题",
    "doctor": "检查依赖与环境：缺什么、怎么装",
    "settings": "查看可修改的配置项",
    "content-audit": "检查手稿中图的编号与引用：图号顺序、图注章号、图注与图源、未被引用与悬空引用",
    "content-check": "检查手稿中全文内容：本书 content 类全部判据（用当前合并稿）",
    "content-report": "产物与手稿的全维度分析报告",
    "artifact-check": "核对产物是否过期（不重建）：已生成的 PDF / EPUB / 印刷版与当前正文对不上就点名",
    "snapshot-list": "列出当前书的快照：单边／成对、是否同批、文件与字节",
    "snapshot-manuscript": "冻结当前手稿为一个快照（<标签>-manuscript）",
    "snapshot-artifacts": "冻结当前产物（dist）为一个快照（<标签>）",
    "snapshot-pair": "成对冻结手稿与产物：互记关联、共享同一个批次",
    "snapshot-delete": "把快照移进快照根下的 .trash（可找回，不删除）",
    "snapshot-trash-list": "列出回收站里的快照：原标签、删除时间、大小",
    "snapshot-restore": "把回收站里的某一份恢复回书里（同名在用时 --force 先移走现在那份）",
    "snapshot-empty-trash": "清空回收站：彻底删除里面所有快照",
    "compare-snapshot": "与一份快照比对：只比它承载的那一侧（手稿／产物／两侧）",
    "archive-list": "列出这本书的归档副本：日期、含手稿还是产物、文件数与占用",
    "archive-delete": "把一份归档副本移进归档目录下的 .trash（可恢复，不删除）",
    "archive-trash-list": "列出归档回收站：目录名、原日期、删除时间、文件与占用",
    "archive-restore": "把回收站里的一份归档按原日期放回去（日期已被占用就拒绝）",
    "archive-empty-trash": "清空归档回收站：彻底删除里面所有副本",
    "sync-templates": "同步模板与默认配置：补齐缺失项并记录版本",
    "rebuild-book": "从打包默认重建当前书：保留书名/目录/源码，刷新配置与占位稿",
}

# Snapshot actions, split by whether they write: only a creation takes a label plus the
# two name switches, which is what the CLI validates its flags against.
SNAPSHOT_CREATE_ACTIONS = frozenset({"snapshot-manuscript", "snapshot-artifacts", "snapshot-pair"})
SNAPSHOT_TRASH_ACTIONS = frozenset(
    {"snapshot-trash-list", "snapshot-restore", "snapshot-empty-trash"}
)
# Only these take `force`: creating over a label, and restoring over a live snapshot.
SNAPSHOT_FORCE_ACTIONS = frozenset({*SNAPSHOT_CREATE_ACTIONS, "snapshot-restore"})
# The archive manager: one listing, one deletion by date. No `force` and no suffix —
# a date happens once, so there is nothing to overwrite.
ARCHIVE_ACTIONS = frozenset(
    {
        "archive-list",
        "archive-delete",
        "archive-trash-list",
        "archive-restore",
        "archive-empty-trash",
    }
)
SNAPSHOT_ACTIONS = frozenset(
    {
        "snapshot-list",
        "snapshot-delete",
        "compare-snapshot",
        *SNAPSHOT_CREATE_ACTIONS,
        *SNAPSHOT_TRASH_ACTIONS,
    }
)


# The book (and edition) the current run works on. Every child process reads it
# from the environment, which is how one selection reaches thirty scripts without
# threading a parameter through each of them.
_SELECTION: dict[str, str] = {"book": "", "edition": ""}


def select(book: str = "", edition: str = "") -> None:
    """Pin the book and edition for this run (empty clears the pin)."""
    _SELECTION["book"] = book
    _SELECTION["edition"] = edition


def child_env() -> dict[str, str]:
    """Environment for a child process: the inherited one plus the selection."""
    env = dict(os.environ)
    if _SELECTION["book"]:
        env["BOOK_ROOT"] = _SELECTION["book"]
    if _SELECTION["edition"]:
        env["BOOK_EDITION"] = _SELECTION["edition"]
    return env


def _unbuffered(command: list[str], env: dict) -> list[str]:
    """Put `-u` on the child and ask it for unbuffered output.

    A pipe makes the child block-buffer its own prints, so a three-minute render
    arrives in one lump at the end; both halves of the fix are needed.
    """
    env["PYTHONUNBUFFERED"] = "1"
    if len(command) > 1 and command[1] != "-u":
        return command[:1] + ["-u"] + command[1:]
    return command


def _stream(stream, on_line, clock=None) -> list[str]:
    """Forward the child's lines as they arrive; returns them all.

    A UI callback must never break the run it is reporting on, so a raising callback
    is suppressed instead of aborting the child.
    """
    chunks: list[str] = []
    for line in stream:
        chunks.append(line)
        if on_line is not None:
            with contextlib.suppress(Exception):
                on_line(line.rstrip())
    return chunks


def _heartbeat(on_line, started: float) -> tuple[threading.Event, threading.Thread]:
    """Start a thread that says 'still working' while the child is silent."""
    finished = threading.Event()

    def beat() -> None:
        while not finished.wait(HEARTBEAT_S):
            with contextlib.suppress(Exception):
                on_line(f"… 已用 {_clock(time.perf_counter() - started)}，仍在执行")

    thread = threading.Thread(target=beat, daemon=True)
    thread.start()
    return finished, thread


def _invoke(command: list[str], on_line=None) -> tuple[int, str]:
    """Run a child process, optionally reporting its output as it arrives.

    A build or a delivery can take minutes; a UI that only learns the outcome at the
    end can show nothing but a spinner. Streaming the child's own lines is the one
    honest progress signal — it is the same text that ends up in the report.
    """
    if on_line is None:
        proc = subprocess.run(
            command, capture_output=True, text=True, cwd=repo_root(), check=False, env=child_env()
        )
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    env = child_env()
    command = _unbuffered(command, env)
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        cwd=repo_root(),
        env=env,
    )
    stream = process.stdout
    if stream is None:  # pragma: no cover - PIPE was requested just above
        return process.wait(), ""
    finished, _beater = _heartbeat(on_line, time.perf_counter())
    try:
        chunks = _stream(stream, on_line)
        return process.wait(), "".join(chunks)
    finally:
        finished.set()


def _clock(seconds: float) -> str:
    """Elapsed time with its unit spelled out: `40 秒`, `1 分 40 秒`, `1 小时 5 分`."""
    total = int(seconds)
    if total < 60:
        return f"{total} 秒"
    if total < 3600:
        return f"{total // 60} 分 {total % 60:02d} 秒"
    return f"{total // 3600} 小时 {total % 3600 // 60} 分"


def _run(script: str, *args: str, on_line=None) -> tuple[int, str]:
    command = [sys.executable, os.path.join(PY_ROOT, script), *args]
    return _invoke(command, on_line)


def _make(*args: str, on_line=None) -> tuple[int, str]:
    return _invoke([sys.executable, MAKE, *args], on_line)


def artifact_sizes() -> list[tuple[str, str]]:
    """(label, "920 页 / 7.49 MB") for every deliverable that exists.

    A run that ends in "done" tells the operator nothing about what they got; the page
    count and the file size are the two numbers that do. PDFs are read with pypdf when
    it is installed — a sampled page count, not a full extraction.
    """
    entries = (
        ("Markdown", _config.merged_md()),
        ("HTML", _config.merged_html()),
        ("EPUB", _config.merged_epub()),
        ("标准版 PDF", _config.merged_pdf()),
        ("印刷版 PDF", _config.merged_print_pdf()),
    )
    out: list[tuple[str, str]] = []
    for label, path in entries:
        if not os.path.isfile(path):
            continue
        mb = os.path.getsize(path) / 1048576
        detail = f"{mb:.2f} MB"
        if label.endswith("PDF"):
            pages = _page_count(path)
            if pages:
                detail = f"{pages} 页 / {detail}"
        out.append((label, detail))
    return out


def _page_count(path: str) -> int:
    """Pages in a PDF, or 0 when pypdf is absent or the file cannot be read."""
    try:
        from pypdf import PdfReader  # noqa: PLC0415 - optional dependency
    except ImportError:  # pragma: no cover - the venv always has pypdf
        return 0
    try:
        return len(PdfReader(path).pages)
    except Exception:  # pragma: no cover - a half-written file is not an error here
        return 0


def status() -> tuple[int, str]:
    """Book identity, configuration layers and LLM routing."""
    versions = _config.versions()
    # The source column carries the content identity, not only the declared version: a
    # tree can change without its manifest moving.
    from lib._book_versions import source_stamp  # noqa: PLC0415 - one status call

    stamp = source_stamp(str(versions["source"]), str(versions.get("source_digest") or ""))
    # the line already labels the column, so drop the stamp's own `source=` prefix
    source = (
        stamp.split("=", 1)[1] if stamp.startswith("source=") else (stamp or versions["source"])
    )
    lines = [
        f"app       : {_config.app_title()}",
        f"book      : {_config.TITLE or '(untitled)'} v{_config.VERSION}",
        (f"versions  : tool {versions['tool']}  source {source}  doc {versions['doc']}"),
        f"manuscript: {_config.MANUSCRIPT_DIR}",
        f"dist      : {_config.DIST_DIR}",
        f"chapters  : {len(_config.chapter_files())} file(s)",
    ]
    try:
        llm = _llm.status()
        lines.append(
            f"llm       : default={llm['default_provider']} providers={', '.join(llm['providers'])}"
        )
        lines.append(f"scenarios : {', '.join(llm['scenarios'])}")
    except _llm.LLMError as exc:
        lines.append(f"llm       : {exc}")
    return 0, "\n".join(lines) + "\n"


VOLUME_SCRIPT = ingest_report.VOLUME_SCRIPT
_volume_line = ingest_report.volume_line


def _llm_lines(before: dict | None = None, rows: list[dict] | None = None) -> str:
    """What this run cost, and the ceiling warning when one is configured."""
    try:
        lines = []
        if rows:
            lines.append(_llm.summary_rows(rows))
        elif before is not None:
            lines.append(_llm.summary_line(before))
        else:
            line = _llm.usage_line()
            if line:
                lines.append(line)
        warning = _llm.budget_line()
        if warning:
            lines.append(warning)
        return "\n".join(line for line in lines if line)
    except (_llm.LLMError, OSError) as exc:
        return f"LLM：用量记账不可用（{exc}）"


def _fresh_placeholder_book() -> bool:
    first_ingest = not os.path.exists(_config.state_path("source-inventory.json"))
    return first_ingest and any(
        os.path.isfile(_config.manuscript(name))
        and "scaffold:placeholder" in _fsutil.read_text(_config.manuscript(name))
        for name in _config.chapter_names(include_cover=False)
    )


def _chapter_args(
    script: str, use_llm: bool, force: bool, refresh: bool, markers: bool, placeholder: bool
) -> list[str]:
    if not script.endswith("chapters.py"):
        return []
    # Both modes are explicit: a deterministic run must not inherit `[llm].ingest_prose`
    # from the book config, and an LLM run must not depend on that config being true.
    extra = ["--llm"] if use_llm else ["--no-llm"]
    # Markers are inserted first and only added: the blocks a hand-written chapter
    # never carried become refreshable from then on. Preview only: a block that does
    # not belong in that chapter (an appendix) must not be written on one keypress.
    extra += ["--insert-markers"] if markers else []
    if placeholder:
        # A brand-new book only has the placeholder chapter: any first analyze writes
        # the first marked skeleton, whether it asks for refresh or not.
        return [*extra, "--force"]
    return [*extra, *(["--refresh-facts"] if refresh else (["--force"] if force else []))]


def _llm_report(out: list[str], use_llm: bool, before, cursor) -> None:
    """Append the LLM usage line and the honest reason when no prose was drafted."""
    if not use_llm:
        return
    rows = _llm.usage_since(cursor) if cursor else []
    out.append(_llm_lines(before, rows))
    if rows:
        return
    try:
        spent = _llm.since(before or {})
    except (_llm.LLMError, OSError):
        spent = {"calls": 0}
    if spent.get("calls"):
        return
    wrote = any(
        marker in block for block in out for marker in ("chapters written:", "覆盖 ", "wrote ")
    )
    if wrote:
        out.append(
            "说明：正文已生成，但 provider 未返回可用文案（见上文警告）；"
            "可检查 LLM provider/key 后重试。"
        )
    else:
        out.append(
            "说明：本轮没有生成或重写的章节，因此没有触发导读/小结润色；"
            "要对已有正文润色加 --force（旧文件先备份），或按章用 --only。"
        )


def analyze(
    use_llm: bool = False, force: bool = False, refresh: bool = False, markers: bool = False
) -> tuple[int, str]:
    """Run stage 1: digest the source tree, plan the outline, render chapters.

    With ``use_llm`` the chapter lead-in and summary paragraphs may be drafted by
    the configured provider; facts, coordinates, tables and exercises stay
    deterministic either way. ``force`` lets the renderer overwrite chapters that
    already carry written prose (backing each one up first); ``refresh`` swaps
    only the marked generated blocks and leaves every other word in place.

    The run ends with the volume comparison, so "did the manuscript survive this
    ingest" is answered in the same report instead of a later gate.
    """
    out, written = [], False
    llm_before = _llm.take_totals() if use_llm else None
    llm_cursor = _llm.usage_cursor() if use_llm else None
    scaffold_only = _fresh_placeholder_book()
    scripts = ["ingest/digest.py"]
    if scaffold_only:
        scripts.append("ingest/chapter_plan.py")
    scripts += ["ingest/outline.py", "ingest/chapters.py"]
    for script in scripts:
        extra = _chapter_args(script, use_llm, force, refresh, markers, scaffold_only)
        if script.endswith("chapter_plan.py"):
            extra = ["--llm"] if use_llm else []
        code, text = _run(script, *extra)
        out.append(text)
        written = written or ingest_report.chapters_written(text)
        if code != 0:
            return code, "\n".join(out)
    if scaffold_only:
        code, text = _run("manuscript/cover.py")
        out.append(text)
        if code != 0:
            return code, "\n".join(out)
    _code, report = _run(VOLUME_SCRIPT, "--json")
    volume_code, line = _volume_line(report)
    out.append(line)
    if (refresh or use_llm) and not markers:
        sync_code, sync_text = _run("core/source_sync.py")
        out.append(sync_text)
        if sync_code != 0 and volume_code == 0:
            volume_code = sync_code
    ingest_report.after_ingest(out, use_llm, written)
    _llm_report(out, use_llm, llm_before, llm_cursor)
    return volume_code, "\n".join(out)


def build(on_line=None) -> tuple[int, str]:
    return _make("build", on_line=on_line)


def check(on_line=None) -> tuple[int, str]:
    return _make("check", on_line=on_line)


def content_check(on_line=None) -> tuple[int, str]:
    """这本书的内容门禁：`make.py check --category content`。

    内容属于书、不属于工具链：工具链的发布由 `scripts/check-*.sh` 判定，一本书写得好
    不好由这里判定，也因此每本书有自己的 CI 任务跑同一条命令。
    """
    return _make("check", "--category", "content", "--keep-going", on_line=on_line)


def artifact_check(on_line=None) -> tuple[int, str]:
    """现成产物的判据：`make.py check --category artifact`（不重建，只判既有产物）。"""
    return _make("check", "--category", "artifact", "--keep-going", on_line=on_line)


def content_audit(on_line=None) -> tuple[int, str]:
    """手稿自己的契约：图号顺序、图注与图源是否配对、有没有图没人引用。

    Advisory on purpose: the manuscript belongs to the author, and the fixes (a mass
    renumber, re-pairing a figure with its source) are review decisions. The operator
    sees the counts here, and decides.
    """
    return _make("check", "--only", "content_contract", on_line=on_line)


CONTENT_REPORT_SCRIPT = "audit/content_report.py"


def content_report(json: bool = False, on_line=None, width: int = 0) -> tuple[int, str]:
    """产物与手稿的全维度分析报告：Markdown（默认）或 `--json` 的结构化结果。

    `width` > 0 renders the compact bullet layout for a terminal of that many columns.
    """
    args = ["--json"] if json else []
    if not json and width > 0:
        args += ["--width", str(int(width))]
    return _run(CONTENT_REPORT_SCRIPT, *args, on_line=on_line)


def test(on_line=None) -> tuple[int, str]:
    return _make("test", on_line=on_line)


def deliver(on_line=None) -> tuple[int, str]:
    return _make("deliver", on_line=on_line)


def print_edition(on_line=None) -> tuple[int, str]:
    """The print-grade PDF: render it, then judge it by the same rules as delivery.

    This is `make.py print` — one definition of the pipeline, so the TUI cannot
    produce a paper artifact that the step table would reject.
    """
    return _make("print", on_line=on_line)


def _duration(seconds: float) -> str:
    """A duration with units: `1 分 40 秒` reads the same to an operator as to a log reader."""
    whole = int(round(seconds))
    if whole < 60:
        return f"{whole} 秒"
    return f"{whole // 60} 分 {whole % 60} 秒"


def deliver_all(on_line=None) -> tuple[int, str]:
    """Every artifact in one run: Markdown + HTML, EPUB + PDF, then the print edition.

    Three steps in the order the dependencies force (a PDF renders from the HTML,
    the print edition renders from the same HTML), stopping at the first failure so
    a broken build cannot leave a half-updated `dist/` looking complete.
    """
    started = time.perf_counter()
    LOG.info("action deliver-all start (pid=%d)", os.getpid())
    output = []
    for step in (build, deliver, print_edition):
        code, text = step(on_line=on_line)
        output.append(text)
        if code != 0:
            LOG.info(
                "action deliver-all done rc=%s (in %s)",
                code,
                _duration(time.perf_counter() - started),
            )
            return code, "".join(output)
    LOG.info("action deliver-all done rc=0 (in %s)", _duration(time.perf_counter() - started))
    return 0, "".join(output)


def estimate_line(prompt: str, scenario: str = "summary") -> str:
    """What one call is expected to cost, shown before the call is made."""
    guess = _llm.estimate(prompt, scenario)
    low, high = guess["cost_low"], guess["cost_high"]
    currency = guess["currency"]
    if low is None:
        money = "未定价"
    else:
        money = f"≈ {low:.4f}-{high:.4f} {currency}"
    spent = _llm.today_cost()
    today = f"；今日已用 ≈ {spent:.4f} {currency}" if spent else ""
    return (
        f"预计：{guess['model'] or '?'} 入 ~{guess['prompt_tokens']} token、"
        f"出 ≤{guess['max_tokens']} token，{money}{today}"
    )


def llm_ask(prompt: str, scenario: str = "summary") -> tuple[int, str]:
    """Ask the configured provider (mock by default), and report what it cost."""
    try:
        head = estimate_line(prompt, scenario)
    except _llm.LLMError as exc:
        head = f"预计：无法估价（{exc}）"
    try:
        text = _llm.complete(prompt, scenario=scenario)
    except _llm.LLMError as exc:
        return 2, f"{head}\nerror: {exc}\n"
    return 0, f"{head}\n{text}\n{_llm_lines()}\n"


def doctor() -> tuple[int, str]:
    return _make("doctor")


# How a record reads in a channel's listing: the words themselves are the service's, so
# a CLI table and a terminal row cannot end up calling the same half two things.
HOLDS_TEXT = snapshots.HOLDS_TEXT
BATCH_TEXT = snapshots.BATCH_TEXT


def _shown_path(path: str) -> str:
    """A path the way the rest of the tool prints them: relative to the tree."""
    return os.path.relpath(path, _config.TOOLCHAIN_ROOT)


def snapshot_list() -> tuple[int, str]:
    """Every snapshot of the current book, with what each one is and how big."""
    records = snapshots.list_snapshots()
    if not records:
        return 0, "这本书还没有快照\n"
    rows = [("标签", "日期", "内容", "成对", "同批", "文件", "字节")]
    for record in records:
        rows.append(
            (
                record["label"],
                record["date"] or "-",
                HOLDS_TEXT.get(record["holds"], record["holds"]),
                ", ".join(record["companions"]) or "单边",
                BATCH_TEXT[record["batch_agrees"]],
                str(record["files"]),
                str(record["bytes"]),
            )
        )
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    lines = ["  " + "  ".join(text.ljust(widths[i]) for i, text in enumerate(row)) for row in rows]
    return 0, "\n".join(lines) + "\n"


def snapshot_create(
    action: str, label: str = "", force: bool = False, suffix: bool = False
) -> tuple[int, str]:
    """Create one snapshot of the current book and report what was frozen.

    `force` replaces a label already in use; `suffix` takes the next free number
    instead. Neither asks a question: that is the interactive channel's step.
    """
    creator = {
        "snapshot-manuscript": snapshots.create_manuscript,
        "snapshot-artifacts": snapshots.create_artifacts,
        "snapshot-pair": snapshots.create_pair,
    }[action]
    try:
        records = creator(label=label, force=force, suffix=suffix)
    except snapshots.SnapshotError as exc:
        return 2, f"error: {exc}\n"
    lines = [
        f"快照已建立：{record['label']}（{HOLDS_TEXT.get(record['holds'], record['holds'])}，"
        f"{record['files']} 个文件，{record['bytes']} 字节）"
        for record in records
    ]
    return 0, "\n".join(lines) + "\n"


def archive_list() -> tuple[int, str]:
    """Every dated archive of this book, newest first, with what each one holds."""
    try:
        records = archives.list_archives()
    except OSError as exc:
        return 2, f"error: 读不出归档目录：{exc}\n"
    if not records:
        return 0, "这本书还没有归档副本（`make.py build` 每次会留一份）\n"
    rows = [("日期", "内容", "文件", "占用", "保留")]
    for record in records:
        rows.append(
            (
                record["date"],
                archives.holds_text(record["kinds"]),
                str(record["files"]),
                _megabytes(record["bytes"]),
                f"{record['retention_days']} 天",
            )
        )
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    lines = ["  " + "  ".join(text.ljust(widths[i]) for i, text in enumerate(row)) for row in rows]
    gone = archives.trash()
    if gone:
        lines.append(
            f"\n回收站里还有 {len(gone)} 份（{archives._shown(os.path.dirname(gone[0]['path']))}）"
        )
    return 0, "\n".join(lines) + "\n"


def archive_delete(date: str = "") -> tuple[int, str]:
    """Move one dated archive into the trash and say where it went."""
    try:
        record = archives.delete(date)
    except archives.ArchiveError as exc:
        return 2, f"error: {exc}\n"
    return 0, (
        f"已移进归档回收站：{record['date']} → {record['moved_to']}\n"
        f"回收站：{record['trash']}（手动 mv 回去即可恢复）；还剩下 {record['remaining']} 份归档\n"
    )


def archive_trash_list() -> tuple[int, str]:
    """Every trashed archive of this book, newest first, and where each one sits."""
    try:
        records = archives.trash()
    except OSError as exc:
        return 2, f"error: 读不出归档回收站：{exc}\n"
    if not records:
        return 0, "归档回收站是空的\n"
    rows = [("目录", "原日期", "文件", "占用")]
    for record in records:
        rows.append(
            (record["entry"], record["date"], str(record["files"]), _megabytes(record["bytes"]))
        )
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    lines = ["  " + "  ".join(text.ljust(widths[i]) for i, text in enumerate(row)) for row in rows]
    lines.append("\n恢复：archive-restore --archive-date <目录名>；彻底删掉：archive-empty-trash")
    return 0, "\n".join(lines) + "\n"


def archive_restore(entry: str = "") -> tuple[int, str]:
    """Put one trashed archive back under its own date."""
    try:
        record = archives.restore(entry)
    except archives.ArchiveError as exc:
        return 2, f"error: {exc}\n"
    return 0, f"已恢复：{record['entry']} → {record['date']}\n"


def archive_empty_trash() -> tuple[int, str]:
    """Remove every trashed archive for good."""
    try:
        gone = archives.empty_trash()
    except archives.ArchiveError as exc:
        return 2, f"error: {exc}\n"
    return 0, f"归档回收站已清空：{len(gone)} 份（{', '.join(gone) or '—'}）\n"


def _megabytes(count: int) -> str:
    """Bytes as MB with one decimal: the unit an archive size is read in."""
    return f"{count / (1024 * 1024):.1f} MB"


def snapshot_trash_list() -> tuple[int, str]:
    """Every trashed snapshot of this book, newest first, and where each one sits."""
    records = snapshots.list_trash()
    if not records:
        return 0, "回收站是空的\n"
    rows = [("目录", "原标签", "删除于", "文件", "字节")]
    for record in records:
        rows.append(
            (
                record["entry"],
                record["label"],
                record["deleted_at"] or "-",
                str(record["files"]),
                str(record["bytes"]),
            )
        )
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    lines = ["  " + "  ".join(text.ljust(widths[i]) for i, text in enumerate(row)) for row in rows]
    return 0, "\n".join(lines) + "\n"


def snapshot_restore(label: str = "", force: bool = False) -> tuple[int, str]:
    """Put one trashed snapshot back; `force` moves a live one of that label aside first."""
    try:
        restored = snapshots.restore(label, force=force)
    except snapshots.SnapshotError as exc:
        return 2, f"error: {exc}\n"
    return 0, f"已恢复：{restored}\n"


def snapshot_empty_trash() -> tuple[int, str]:
    """Delete everything in the trash for good, and report each directory that went."""
    try:
        gone = snapshots.empty_trash()
    except snapshots.SnapshotError as exc:
        return 2, f"error: {exc}\n"
    if not gone:
        return 0, "回收站已经是空的\n"
    return 0, "已清空回收站：\n" + "\n".join(f"  {entry}" for entry in gone) + "\n"


def snapshot_delete(label: str = "") -> tuple[int, str]:
    """Move one snapshot of the current book into the trash, and say where it went."""
    try:
        moved = snapshots.delete(label)
    except snapshots.SnapshotError as exc:
        return 2, f"error: {exc}\n"
    return 0, f"已移入回收站：{_shown_path(moved)}（可以手工移回来）\n"


def snapshot_compare_detail(label: str = "") -> dict:
    """The comparison with one snapshot, and where its report went.

    The side is the snapshot's own (`core/snapshot_compare.py`); the report file is
    `make.py compare`'s. A refusal — no such snapshot, or nothing to measure on either
    end — comes back as code 2 with the responsible sentence, so a channel can quote it
    instead of inventing a second wording for the same refusal.
    """
    try:
        return compare_service.compare(label, lambda args: _make("compare", *args))
    except snapshots.SnapshotError as exc:
        return {
            "label": label,
            "sides": (),
            "code": 2,
            "text": f"error: {exc}\n",
            "report": "",
        }


def snapshot_compare(label: str = "") -> tuple[int, str]:
    """Compare with one snapshot: its side's report as text, plus where it was saved."""
    result = snapshot_compare_detail(label)
    return int(result["code"]), str(result["text"])


def settings_table() -> tuple[int, str]:
    """List the writable settings with their current values."""
    from core import settings as settings_module

    lines = [f"{'key':<14}{'value':<28}说明"]
    for row in settings_module.list_settings():
        lines.append(f"{row['key']:<14}{row['value']:<28}{row['description']}")
    return 0, "\n".join(lines) + "\n"


def replan_chapters() -> tuple[int, str]:
    """Re-plan the book's chapters from the inventory, then rewrite chapters (with backups)."""
    out, written = [], False
    before = _llm.take_totals()
    cursor = _llm.usage_cursor()
    for script, extra in (
        ("ingest/digest.py", ()),
        ("ingest/chapter_plan.py", ("--llm",)),
        ("ingest/outline.py", ()),
        ("ingest/chapters.py", ("--llm", "--force")),
        ("manuscript/cover.py", ()),
    ):
        code, text = _run(script, *extra)
        out.append(text)
        written = written or ingest_report.chapters_written(text)
        if code != 0:
            return code, "\n".join(out)
    _code, report = _run(VOLUME_SCRIPT, "--json")
    volume_code, line = _volume_line(report)
    out.append(line)
    ingest_report.after_ingest(out, True, written)
    _llm_report(out, True, before, cursor)
    return volume_code, "\n".join(out)


def longform_review() -> tuple[int, str]:
    """Run the bounded read-only longform review over the current chapters."""
    return ingest_report.review_action()


def plan_chapters() -> tuple[int, str]:
    """Preview the chapter plan from the current inventory without writing anything."""
    return _run("ingest/chapter_plan.py", "--llm", "--dry-run")


DISPATCH = {
    "status": status,
    "doctor": doctor,
    "settings": settings_table,
    "analyze": analyze,
    "analyze-llm": lambda: analyze(use_llm=True),
    "analyze-refresh": lambda: analyze(refresh=True),
    "analyze-markers": lambda: analyze(markers=True),
    "replan-chapters": replan_chapters,
    "plan-chapters": plan_chapters,
    "longform-review": longform_review,
    "build": build,
    "check": check,
    "content-audit": content_audit,
    "content-check": content_check,
    "content-report": content_report,
    "artifact-check": artifact_check,
    "test": test,
    "deliver": deliver,
    "deliver-all": deliver_all,
    "print": print_edition,
    "snapshot-list": snapshot_list,
    "snapshot-manuscript": lambda: snapshot_create("snapshot-manuscript"),
    "snapshot-artifacts": lambda: snapshot_create("snapshot-artifacts"),
    "snapshot-pair": lambda: snapshot_create("snapshot-pair"),
    "snapshot-delete": snapshot_delete,
    "snapshot-trash-list": snapshot_trash_list,
    "snapshot-restore": snapshot_restore,
    "snapshot-empty-trash": snapshot_empty_trash,
    "compare-snapshot": snapshot_compare,
    "sync-templates": template_sync.action,
    "rebuild-book": rebuild_book.action,
}

# Actions whose renderer step takes switches; forwarded to `analyze` as-is.
ANALYZE_ACTIONS = frozenset({"analyze", "analyze-llm", "analyze-refresh", "analyze-markers"})
ARTIFACT_ACTIONS = frozenset({"build", "deliver", "print", "deliver-all"})
# Actions the UI marks as provider-dependent (badge, confirmation).
LLM_ACTIONS = frozenset(
    {"analyze-llm", "replan-chapters", "plan-chapters", "longform-review", "llm-ask"}
)
# `analyze` may draft prose via `[llm].ingest_prose`, so it reports usage without the LLM badge.
LLM_USAGE_ACTIONS = LLM_ACTIONS | {"analyze"}


def _llm_summary(text: str, cursor) -> str:
    """Append the run's tokens and cost unless a summary line is already there."""
    if any(line.startswith("LLM：") for line in (text or "").splitlines()):
        return text
    try:
        rows = _llm.usage_since(cursor) if cursor is not None else []
        line = _llm.summary_rows(rows)
    except (_llm.LLMError, OSError, _errors.ToolError) as exc:
        line = f"LLM：用量记账不可用（{exc}）"
    sep = "" if not text or text.endswith("\n") else "\n"
    return f"{text}{sep}{line}\n"


def run(action: str, **kwargs) -> tuple[int, str]:
    """Execute one action by name (used by every channel); book/edition select the target."""
    book = str(kwargs.get("book") or "")
    select(book, str(kwargs.get("edition") or ""))
    with contextlib.ExitStack() as stack:
        if book:
            stack.enter_context(_config.use(_config.Config(book, _SELECTION["edition"] or None)))
        cursor = _llm.session_track() if action in LLM_USAGE_ACTIONS else None
        code, text = _dispatch(action, **kwargs)
        return code, _llm_summary(text, cursor) if action in LLM_USAGE_ACTIONS else text


def _dispatch_build(action: str, on_line) -> tuple[int, str]:
    """The four report-producing actions, run so a caller can follow along.

    Each is wrapped in the same `action … start` / `done` pair the analysis actions use.
    Without it the log showed three `make` runs and no sentence saying they were one
    menu action, and there was nowhere to read the verdict or the wall-clock total.
    """
    started = time.perf_counter()
    LOG.info("action %s start (pid=%d, parent=%d)", action, os.getpid(), os.getppid())
    code, text = _run_build_action(action, on_line)
    LOG.info("action %s done rc=%s (in %s)", action, code, _duration(time.perf_counter() - started))
    return code, text


def _run_build_action(action: str, on_line) -> tuple[int, str]:
    if action == "build":
        return build(on_line)
    if action == "check":
        return check(on_line)
    if action == "test":
        return test(on_line)
    if action == "print":
        return print_edition(on_line)
    return deliver(on_line)


def _dispatch_snapshot(action: str, kwargs) -> tuple[int, str]:
    """Route a snapshot action's `label`/`force`/`suffix` to the service.

    The arguments are keyword arguments of `run` rather than of the action table, because
    a channel that has no label to give (or asks for one itself) must be able to call the
    same name and get the same refusal.
    """
    label = str(kwargs.get("label") or "")
    if action == "snapshot-delete":
        return snapshot_delete(label)
    if action == "snapshot-list":
        return snapshot_list()
    if action == "snapshot-trash-list":
        return snapshot_trash_list()
    if action == "snapshot-empty-trash":
        return snapshot_empty_trash()
    if action == "snapshot-restore":
        return snapshot_restore(label, force=bool(kwargs.get("force")))
    if action == "compare-snapshot":
        return snapshot_compare(label)
    return snapshot_create(
        action, label=label, force=bool(kwargs.get("force")), suffix=bool(kwargs.get("suffix"))
    )


def _dispatch(action: str, **kwargs) -> tuple[int, str]:
    if action in SNAPSHOT_ACTIONS:
        LOG.info("action %s start (pid=%d, parent=%d)", action, os.getpid(), os.getppid())
        code, text = _dispatch_snapshot(action, kwargs)
        LOG.info("action %s done rc=%s (%d chars, pid=%d)", action, code, len(text), os.getpid())
        return code, text
    if action in ARCHIVE_ACTIONS:
        if action == "archive-delete":
            return archive_delete(kwargs.get("date", ""))
        if action == "archive-trash-list":
            return archive_trash_list()
        if action == "archive-restore":
            return archive_restore(kwargs.get("date", ""))
        if action == "archive-empty-trash":
            return archive_empty_trash()
        return archive_list()
    if action == "llm-ask":
        return llm_ask(kwargs.get("prompt", ""), kwargs.get("scenario", "summary"))
    if action in ("sync-templates", "rebuild-book"):
        module = rebuild_book if action == "rebuild-book" else template_sync
        return module.action(**kwargs)
    if action == "content-report":
        LOG.info("action %s start (pid=%d, parent=%d)", action, os.getpid(), os.getppid())
        code, text = content_report(
            json=bool(kwargs.get("json")),
            on_line=kwargs.get("on_progress"),
            width=int(kwargs.get("width") or 0),
        )
        LOG.info("action %s done rc=%s (%d chars, pid=%d)", action, code, len(text), os.getpid())
        return code, text
    if action in ("build", "check", "test", "deliver", "print"):
        code, text = _dispatch_build(action, kwargs.get("on_progress"))
        if action in ARTIFACT_ACTIONS:
            text = progress.format_output(action, text)
        return code, text
    if action == "deliver-all":
        # the longest action: without a callback the caller sees silence for minutes
        code, text = deliver_all(on_line=kwargs.get("on_progress"))
        return code, progress.format_output(action, text)
    if action in ANALYZE_ACTIONS:
        LOG.info("action %s start", action)
        code, text = analyze(
            use_llm=action == "analyze-llm" or bool(kwargs.get("use_llm")),
            refresh=action == "analyze-refresh" or bool(kwargs.get("refresh")),
            markers=action == "analyze-markers" or bool(kwargs.get("markers")),
            force=bool(kwargs.get("force")),
        )
        LOG.info("action %s done rc=%s (%d chars, pid=%d)", action, code, len(text), os.getpid())
        return code, text
    handler = DISPATCH.get(action)
    if handler is None:
        LOG.warning("unknown action %r", action)
        return 2, f"error: unknown action {action!r}; known: {', '.join(sorted(DISPATCH))}\n"
    LOG.info("action %s start (pid=%d, parent=%d)", action, os.getpid(), os.getppid())
    code, text = handler()
    LOG.info("action %s done rc=%s (%d chars, pid=%d)", action, code, len(text), os.getpid())
    return code, text
