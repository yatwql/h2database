#!/usr/bin/env python3
"""Terminal UI: two menu levels, live configuration and a compact dashboard.

  python app/tui.py                # interactive
  python app/tui.py --once status  # one action, then exit (scriptable)

Keys: number = run action, 0/Esc = back (quit on the main screen), c = settings,
r = reload config, ? = help, q = quit. After a run its result stays on screen and any
key returns to the menu — except q, which quits. The screen tree lives in core.menu.
Colour is used only on a real terminal and can be disabled with NO_COLOR=1.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import threading
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import actions, menu, settings
from lib import _config, _errors, _fsutil, _source_state, status

from app import keys, tui_archives, tui_snapshots

_fsutil.pin_stdout_utf8()

USE_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")

# One palette, used everywhere: chrome is quiet, identity is bright, keys are
# the only saturated colour in the menu so the eye lands on what is actionable.
PALETTE = {
    "frame": "38;5;240",  # dim grey: borders and rules
    "label": "38;5;245",  # muted grey: field labels
    "value": "38;5;252",  # near-white: field values
    "product": "1;38;5;231",  # bold bright white: the software itself
    "product_accent": "1;38;5;45",  # bright cyan: product name
    "book": "1;38;5;222",  # bright warm yellow: the book being built
    "book_accent": "38;5;179",
    "group": "1;38;5;45",  # bright cyan: menu groups
    "key": "1;38;5;114",  # bright green: what you can press
    "ok": "38;5;114",
    "warn": "38;5;221",
    "error": "38;5;203",
    "hint": "38;5;244",
    "cursor": "1;38;5;231",  # the highlighted row
    "cursor_bar": "1;38;5;45",  # its leading marker
    "value_ok": "38;5;114",
    "llm_badge": "38;5;179",  # amber: this row spends LLM tokens
    "llm_key": "1;38;5;214",  # brighter amber: the LLM shortcut itself
    "shortcut": "1;38;5;51",  # bright cyan: the letter beside a digit
}


def _width(text: str) -> int:
    """Display width: CJK and fullwidth characters take two columns."""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _key(text: str, colour: str | None = None, letter_colour: str | None = None) -> str:
    """Render one shortcut as [key] so the pressable thing stands out.

    A ``1/A`` pair is drawn with the letter in its own colour: the two keys lead to
    the same action, and the colour is what makes that obvious at a glance.
    """
    if letter_colour and "/" in text:
        digit, letter = text.split("/", 1)
        return f"[{_c(digit, colour or PALETTE['key'])}/{_c(letter, letter_colour)}]"
    return _c(f"[{text}]", colour or PALETTE["key"])


def _c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def _header_facts(info: dict) -> list[tuple[str, str]]:
    """Label/value pairs: labels are muted, values near-white."""
    source = info["source_dir"] or "(未配置)"
    return [
        ("源码", f"{source}  {_c('(' + info['source_version'] + ')', PALETTE['hint'])}"),
        ("手稿", info["manuscript"]),
        ("产物", info["dist"]),
        (
            "语言",
            "{}   {} {}   {} {}".format(
                info["languages"],
                _c("日志", PALETTE["label"]),
                info["log_level"],
                _c("LLM", PALETTE["label"]),
                info["llm_provider"],
            ),
        ),
        (
            "用量",
            f"{_c('LLM 今日', PALETTE['label'])} {info['llm_spend']}   "
            f"{_c('手稿', PALETTE['label'])} {info['volume_margin']}",
        ),
    ]


def _header_titles(info: dict) -> tuple[str, str, str, str]:
    """(rendered product, plain product, rendered book, plain book) lines."""
    updated = _config.tool_updated()
    title = (
        _c(_config.app_name(), PALETTE["product_accent"])
        + f" · {_config.app_name_zh()}  "
        + _c("v" + info["tool_version"], PALETTE["hint"])
        + (f"  {_c('更新 ' + updated, PALETTE['hint'])}" if updated else "")
    )
    plain_title = f" {_config.app_name()} · {_config.app_name_zh()}  v{info['tool_version']}" + (
        f"  更新 {updated}" if updated else ""
    )
    book_date = _config.book_updated()
    book = (
        f" {_c('书籍', PALETTE['label'])} {_c(info['title'], PALETTE['book'])}"
        f"  {_c('v' + info['version'], PALETTE['hint'])}"
        + (f"  {_c('更新 ' + book_date, PALETTE['hint'])}" if book_date else "")
    )
    plain_book = f" 书籍 {info['title']}  v{info['version']}" + (
        f"  更新 {book_date}" if book_date else ""
    )
    return title, plain_title, book, plain_book


def header() -> str:
    """Identity on top, operational facts below, chrome kept quiet."""
    info = settings.summary()
    facts = _header_facts(info)
    label_width = max(_width(label) for label, _value in facts) + 1
    title_rendered, product_plain, book_rendered, book_plain = _header_titles(info)
    inner = (
        max(
            _width(product_plain),
            _width(book_plain),
            max(_width(f" {label} {value}") for label, value in facts),
        )
        + 1
    )

    def pad(plain: str, rendered: str) -> str:
        return f"{rendered}{' ' * (inner - _width(plain))}"

    def framed(plain: str, rendered: str) -> str:
        edge = _c("│", PALETTE["frame"])
        return edge + pad(plain, rendered) + edge

    def fact_line(label: str, value: str) -> str:
        gap = " " * (label_width - _width(label))
        return framed(f" {label}{gap}{value}", f" {_c(label, PALETTE['label'])}{gap}{value}")

    rows = [
        _c("╭" + "─" * inner + "╮", PALETTE["frame"]),
        framed(product_plain, " " + title_rendered),
        framed(book_plain, book_rendered),
        _c("├" + "─" * inner + "┤", PALETTE["frame"]),
        *[fact_line(label, value) for label, value in facts],
        _c("╰" + "─" * inner + "╯", PALETTE["frame"]),
    ]
    return "\n".join(rows)


def screen_rows(screen: str) -> list[tuple[str, str, str]]:
    """(key, action, label) rows for any screen; dynamic screens build theirs."""
    if screen == menu.SNAPSHOTS_SCREEN:
        return tui_snapshots.snapshot_rows()
    if screen == menu.SNAPSHOT_TRASH_SCREEN:
        return tui_snapshots.trash_rows()
    if screen == menu.ARCHIVES_SCREEN:
        return tui_archives.archive_rows()
    if screen == menu.ARCHIVE_TRASH_SCREEN:
        return tui_archives.trash_rows()
    if screen == menu.SETTINGS_SCREEN:
        rows = [
            (str(index), "@set:" + row["key"], f"{row['key']} = {row['value']}")
            for index, row in enumerate(settings.list_settings(), start=1)
        ]
        return rows + [(menu.BACK_KEY, menu.BACK_ACTION, "返回上一级")]
    if screen == menu.BOOKS_SCREEN:
        active = os.path.abspath(_config.current().root)
        rows = []
        for index, root in enumerate(_config.candidate_books(), start=1):
            try:
                cfg = _config.Config(root)
                name = f"{cfg.title or '（无标题）'}  [{os.path.basename(root)}]"
            except _config.ConfigError:
                name = f"（配置读不出）  [{os.path.basename(root)}]"
            rows.append(
                (
                    str(index),
                    menu.BOOK_ACTION_PREFIX + root,
                    ("● " if root == active else "  ") + name,
                )
            )
        return rows + [(menu.BACK_KEY, menu.BACK_ACTION, "返回上一级")]
    if screen == menu.PROVIDERS_SCREEN:
        rows = [
            (
                str(index),
                "@move:" + item["name"],
                f"{index}. {item['name']}  priority {item['priority']}",
            )
            for index, item in enumerate(settings.provider_order(), start=1)
        ]
        return rows + [(menu.BACK_KEY, menu.BACK_ACTION, "返回上一级")]
    return menu.entries(screen)


def _row_text(
    screen: str, index: int, key: str, action: str, label: str, cursor: int | None
) -> str:
    """One menu row: cursor, key, label, and the LLM badge where it applies."""
    marker = "❯" if cursor == index else " "
    label_style = PALETTE["cursor"] if cursor == index else PALETTE["value"]
    llm_row = menu.is_llm(action)
    badge = f" {_c('LLM', PALETTE['llm_badge'])}" if llm_row else ""
    key_label = menu.display_key(screen, key)
    key_colour = PALETTE["llm_key"] if llm_row else None
    return (
        f" {_c(marker, PALETTE['cursor_bar'])} "
        f"{_key(key_label, key_colour, None if llm_row else PALETTE['shortcut'])}  "
        f"{_c(label, label_style)}{badge}"
    )


# The one extra key a screen adds beyond digits and Enter; a screen that is only a list
# says nothing here, because `menu_text` already prints the generic hint.
SNAPSHOT_HINTS = {
    menu.SNAPSHOTS_SCREEN: (
        f"{_key('Enter')} 比对选中的快照（只比它承载的那一侧）· "
        f"{_key(menu.SNAPSHOT_DELETE_KEY)} 移进回收站 · {_key(menu.SNAPSHOT_TRASH_ROW)} 回收站"
    ),
    menu.SNAPSHOT_TRASH_SCREEN: (
        f"{_key('Enter')} 恢复选中的快照 · {_key('x')} 清空回收站（不可撤销）"
    ),
    menu.ARCHIVES_SCREEN: f"{_key('x')} 把光标那一份归档移进回收站（可恢复）",
    menu.ARCHIVE_TRASH_SCREEN: (
        f"{_key('Enter')} 恢复光标那一份（按原日期放回）· {_key('x')} 清空回收站（不可撤销）"
    ),
}


def menu_text(screen: str = "main", cursor: int | None = None) -> str:
    """One screen; `cursor` highlights a row (↑/↓ moves it).

    The main screen reads as groups (source → book, book management, settings);
    a row the groups do not name renders after the last one, so the exit key is
    never tucked inside a group.
    """
    lines: list[str] = []
    rows = screen_rows(screen)
    groups = menu.groups_for(screen)
    if groups:
        index_of = {key: index for index, (key, _action, _label) in enumerate(rows)}
        grouped = {key for _title, group_keys in groups for key in group_keys}
        for title, group_keys in groups:
            indices = [index_of[key] for key in group_keys if key in index_of]
            if not indices:
                continue
            lines.append("")
            lines.append(f"   {_c(title, PALETTE['group'])}")
            for index in indices:
                key, action, label = rows[index]
                lines.append(_row_text(screen, index, key, action, label, cursor))
        for index, (key, action, label) in enumerate(rows):
            if key in grouped:
                continue
            lines.append(_row_text(screen, index, key, action, label, cursor))
    else:
        for index, (key, action, label) in enumerate(rows):
            lines.append(_row_text(screen, index, key, action, label, cursor))
    lines.append("")
    hint = SNAPSHOT_HINTS.get(screen)
    if hint:
        lines.append(f"   {hint}")
    if screen == "main":
        lines.append(f"   {_key('0')} 退出  {_key('q')} / {_key('Ctrl+C')} 退出")
    else:
        lines.append(f"   {_key('0')} 返回上一级  {_key('q')} / {_key('Ctrl+C')} 退出")
    lines.append(f"   {_key('↑/↓')} 选择 · {_key('Enter')} 执行 · 数字键直达 · {_key('?')} 帮助")
    return "\n".join(lines)


def screen_title(screen: str) -> str:
    """Breadcrumb so the operator always knows which level they are on."""
    trail = [screen]
    while trail[0] != "main":
        trail.insert(0, menu.parent_of(trail[0]))
    names = [menu.TITLES.get(name, name) for name in trail]
    return _c(" › ".join(names), PALETTE["group"])


def help_text() -> str:
    return (
        "两级菜单：主菜单选类目，类目里选动作。二级目录按 `0` 回到上一级，\n"
        "主菜单按 `0` 或 `q` 退出。`c` 直接进配置项，`r` 重新读取配置。\n"
        "非交互场景用 `--once <动作>`，例如 `--once status`。\n"
        "用量行的「手稿」是本稿总行数；括号里是还能再少多少行就会判「内容变薄」"
        "（下限 = 已评审基线 × 0.95）。"
    )


def configure(reader=input) -> str:
    """Interactive editor for the writable settings (returns a log line)."""
    lines = ["可修改项："]
    rows = settings.list_settings()
    for index, row in enumerate(rows, start=1):
        lines.append(f"  {index}) {row['key']:<14} {row['value']:<24} {row['description']}")
    print("\n".join(lines))
    choice = (reader("选择要修改的序号（回车取消）: ") or "").strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(rows):
        return "未修改"
    key = rows[int(choice) - 1]["key"]
    value = (reader(f"{key} 的新值（当前 {rows[int(choice) - 1]['value']}）: ") or "").strip()
    if not value:
        return "未修改"
    try:
        stored = settings.set_value(key, value)
    except (KeyError, ValueError) as exc:
        return f"修改失败：{exc}"
    return f"已更新 {key} = {stored}"


def _duration(seconds: float) -> str:
    """Elapsed time with its unit spelled out.

    `1:40` reads as an hour to anyone skimming a progress line; `1 分 40 秒` does not.
    """
    total = int(seconds)
    if total < 60:
        return f"{total} 秒"
    if total < 3600:
        return f"{total // 60} 分 {total % 60:02d} 秒"
    return f"{total // 3600} 小时 {total % 3600 // 60} 分"


def confirm(question: str, reader=input, default_yes: bool = False) -> bool:
    """y/N prompt for actions worth a second look.

    `default_yes` is for the menu rows where pressing the key already said yes (`3`–`6`):
    the prompt turns into `[Y/n]` and an empty answer goes ahead. A refusal still wins —
    `n` or Ctrl+C means no in either shape.
    """
    hint = "[Y/n]" if default_yes else "[y/N]"
    try:
        answer = (reader(f"{question} {hint} ") or "").strip().lower()
    except (KeyboardInterrupt, EOFError):
        # Ctrl+C at a prompt means "no", and the menu stays where it was: exiting the
        # whole session from a confirmation is not what the key was asking for.
        print()
        return False
    if not answer:
        return default_yes
    return answer in ("y", "yes", "是")


def run_entry(action: str, label: str, force: bool = False) -> str:
    """Run one action and render the outcome core.menu reports.

    Every line names the artifacts: a confirmation says what is about to be
    overwritten, the progress line says what is being rebuilt, and the outcome says
    whether those files changed. "重建产物" is precise for nobody.
    """
    if action == "settings":
        return configure()
    rewritten = menu.artifacts(action)
    if menu.needs_confirmation(action):
        short = menu.short_artifacts(action)
        question = f"重建 {short}，覆盖同名文件？" if short else f"{label} 会重写产物，继续？"
        if not confirm(question, default_yes=menu.default_yes(action)):
            return _c(f"已取消，{rewritten or '产物'}未改动", PALETTE["hint"])
    short = menu.short_artifacts(action)
    if action in ("analyze", "analyze-llm", "analyze-refresh"):
        # what moved since the last ingest decides whether this run is worth it
        sys.stdout.write(
            _c(f"  {_source_state.change_line(*_source_state.state_paths())[0]}\n", PALETTE["hint"])
        )
        sys.stdout.flush()
    ordered = menu.plan(action)
    if ordered:
        sys.stdout.write(_c(f"  产物：{ordered}\n", PALETTE["hint"]))
        sys.stdout.flush()
    progress = f"⠿ 正在重建 {short}…" if short else f"⠿ 正在执行 {label}…"
    estimate = menu.estimate(action)
    if estimate:
        sys.stdout.write(
            _c(
                f"  预计 {_duration(estimate[0])}–{_duration(estimate[1])}"
                "（据最近几次同类运行；每步开始与每 10 秒会有进展）",
                PALETTE["hint"],
            )
            + "\n"
        )
    sys.stdout.write(_c(progress, PALETTE["hint"]) + "\n")
    sys.stdout.flush()
    outcome = _run_with_progress(action, label, force)
    summary = status.render(
        outcome.ok, outcome.label + ("  --force" if force else ""), outcome.elapsed, outcome.code
    )
    spent = f"用时 {_duration(outcome.elapsed)}"
    if estimate:
        spent += f"（预计 {_duration(estimate[0])}–{_duration(estimate[1])}）"
    if not rewritten:
        verdict = ("已完成" if outcome.ok else f"失败（退出码 {outcome.code}）") + f"，{spent}"
    else:
        verdict = (
            f"已重建：{rewritten}"
            if outcome.ok
            else f"失败（退出码 {outcome.code}）：{rewritten} 未更新"
        ) + f"，{spent}"
    # `make.py` prints the artifact block as its last lines; on this screen it belongs
    # *below* the verdict, so it is lifted out of the tail and printed once, at the end,
    # where the person who pressed the key is looking
    tail = outcome.tail or ""
    marker = "=== 产物（"
    if marker in tail:
        tail = tail[: tail.index(marker)].rstrip()
    sizes = actions.artifact_sizes() if menu.ORDERED_ARTIFACTS.get(action) else []
    got = ""
    if sizes:
        got = "".join(f"      {label:<10} {detail}\n" for label, detail in sizes)
    return (
        f"\n{tail}\n{verdict}\n{summary}\n{got}"
        f"{_c('详情见 ' + menu.log_location() + '/', PALETTE['hint'])}"
    )


# How often a run says it is still alive. The header promises ten seconds, so the
# ticker uses the same number rather than one the message does not know about.
TICK_SECONDS = 10

# A stage line in the log is the only honest progress an action can report; showing
# it beats a spinner that says nothing for two minutes.
LOG_LINE = re.compile(r"^\S+ \S+ \w+\s+[\w.]+\s+(.*)$")

# make.py names each step after its script. Someone waiting for five artifacts does not
# want `.. to_pdf`; they want to know which artifact is being built. Shared steps get
# the artifact they belong to, so the PDF pipeline reads as one artifact's stages.
STEP_ARTIFACT = {
    "cover_stats": "Markdown",
    "rebuild_merged": "Markdown",
    "to_html": "HTML",
    "archive": "归档",
    "to_pdf": "标准版 PDF",
    "pdf_toc_links": "标准版 PDF · 目录链接",
    "verify_pdf": "标准版 PDF · 校验",
    "to_epub": "EPUB",
    "verify_epub": "EPUB · 校验",
    "archive_release": "归档",
    "print_pdf": "印刷版 PDF",
    "verify_print": "印刷版 PDF · 校验",
    "unittest": "测试",
    "coverage": "覆盖率",
}
# An artifact can be built by more than one step (`Markdown` is cover_stats then
# rebuild_merged; `归档` is archive then archive_release). A reader wants to know when
# the *artifact* is finished, not when each of its steps stopped — two `完成` lines for
# one file read as two different files finishing.
ARTIFACT_STEPS: dict[str, tuple[str, ...]] = {}
for _step, _artifact in STEP_ARTIFACT.items():
    ARTIFACT_STEPS.setdefault(_artifact, ())
    ARTIFACT_STEPS[_artifact] += (_step,)


class _Completion:
    """Collapse per-step timings into one completion line per artifact."""

    def __init__(self) -> None:
        self.remaining = {name: set(steps) for name, steps in ARTIFACT_STEPS.items()}
        self.total = dict.fromkeys(ARTIFACT_STEPS, 0.0)

    def feed(self, line: str) -> str | None:
        """The line to show for this step result, or None while the artifact is unfinished."""
        done = STEP_OK.match(line)
        if done and done.group(1) in STEP_ARTIFACT:
            # the pattern only matches digits and a dot, so no parse guard is needed
            seconds = float(done.group(2))
            step = done.group(1)
            artifact = STEP_ARTIFACT[step]
            self.total[artifact] += seconds
            self.remaining[artifact].discard(step)
            if self.remaining[artifact]:
                return None  # its start line already said this step began
            return f"{artifact}：完成（{self.total[artifact]:.2f}s）"
        failed = STEP_FAIL.match(line)
        if failed and failed.group(1) in STEP_ARTIFACT:
            return f"{STEP_ARTIFACT[failed.group(1)]}：失败（{failed.group(2)}）"
        return None


STEP_START = re.compile(r"^\s*\.\.\s+(\w+)\s*$")
STEP_OK = re.compile(r"^\s*ok\s+(\w+)\s+\(([\d.]+)s\)\s*$")
STEP_FAIL = re.compile(r"^\s*FAIL\s+(\w+)\s+\(([^)]*)\)\s*$")
PHASE_LINE = re.compile(r"^=== make (\w+): (\d+) step")
# Detail worth a line in a terminal: what the renderer produced, and warnings. The
# rest of the child's output (per-file lines, resource counts) is for the log file.
DETAIL_LINE = re.compile(r"^\s*(?:Rendered|EPUB|Size|TOC links|WARN|\[WARN\]|\S+：)")


def _stage_text(line: str) -> str:
    """A user-readable stage line: which artifact, which stage.

    The child prints `.. to_pdf` and `ok to_pdf (12.3s)`; a reader waiting for five
    artifacts needs `标准版 PDF：开始/完成（12.3s）`, and the shared PDF steps need to be
    attributed to the artifact they belong to.
    """
    started = STEP_START.match(line)
    if started and started.group(1) in STEP_ARTIFACT:
        return f"{STEP_ARTIFACT[started.group(1)]}：开始"
    done = STEP_OK.match(line)
    if done and done.group(1) in STEP_ARTIFACT:
        return f"{STEP_ARTIFACT[done.group(1)]}：完成（{done.group(2)}s）"
    failed = STEP_FAIL.match(line)
    if failed and failed.group(1) in STEP_ARTIFACT:
        return f"{STEP_ARTIFACT[failed.group(1)]}：失败（{failed.group(2)}）"
    phase = PHASE_LINE.match(line)
    if phase:
        labels = {
            "build": "构建",
            "deliver": "交付",
            "print": "印刷版",
            "verify": "门禁",
            "check": "门禁",
            "test": "测试",
            "cover": "覆盖率",
        }
        label = labels.get(phase.group(1), phase.group(1))
        return f"{label}：{phase.group(2)} 步"
    match = LOG_LINE.match(line)
    text = (match.group(1) if match else line).strip()
    # an untranslated line is either a detail worth seeing or developer noise; the
    # log file keeps all of it, the terminal gets the first kind only
    return text if DETAIL_LINE.match(text) else ""


def _alive_text(where: str) -> str:
    """The heartbeat's subject: the artifact a step is working on, not the stage it entered.

    Repeating `标准版 PDF：开始` for two minutes reads as a stall; the reader wants to know
    what is still running, and the stage name adds nothing until it changes.
    """
    return (where or "准备中").replace("：开始", "")


def _run_with_progress(action: str, label: str, force: bool) -> menu.Outcome:
    """Run the action and print the child's own output as it happens.

    The log tail was a proxy; the child's lines are the real thing and they arrive
    without polling. Consecutive repeats are collapsed so a spinner-free progress
    list stays readable.
    """
    seen: set[str] = set()
    last = [""]
    began = [time.perf_counter()]
    stop = threading.Event()

    completion = _Completion()

    def show(line: str) -> None:
        text = completion.feed(line) or _stage_text(line)
        if not text or text == last[0] or text in seen:
            return
        seen.add(text)
        last[0] = text
        stamp = _duration(time.perf_counter() - began[0])
        sys.stdout.write(f"   [{stamp:>5}] {_c(text[:100], PALETTE['hint'])}\n")
        sys.stdout.flush()

    def heartbeat() -> None:
        """Say the run is alive every ten seconds — a step can legitimately take a minute.

        The line names the artifact, not the stage it entered: repeating `标准版 PDF：开始`
        for two minutes reads as a stall, while `正在构建：标准版 PDF` says what is happening.
        """
        while not stop.wait(TICK_SECONDS):
            stamp = _duration(time.perf_counter() - began[0])
            where = _alive_text(last[0])
            sys.stdout.write(f"   [{stamp:>5}] {_c(f'仍在进行：{where}', PALETTE['hint'])}\n")
            sys.stdout.flush()

    ticker = threading.Thread(target=heartbeat, daemon=True)
    ticker.start()
    try:
        outcome = menu.run_report(action, label, force=force, on_progress=show)
    finally:
        stop.set()
    count = len(menu.ORDERED_ARTIFACTS.get(action, ()))
    if outcome.code == 0:
        summary = f"完成 {count} 份产物" if count else "完成"
        sys.stdout.write(
            _c(f"   ✅ {summary}，用时 {_duration(outcome.elapsed)}\n", PALETTE["value_ok"])
        )
        if count:
            # what the operator actually got: pages and megabytes, one line each
            for label, detail in actions.artifact_sizes():
                sys.stdout.write(_c(f"      {label:<10} {detail}\n", PALETTE["hint"]))
    else:
        where = menu.short_artifacts(action) or label
        sys.stdout.write(
            _c(
                f"   ❌ 失败：{where}（退出码 {outcome.code}），"
                f"用时 {_duration(outcome.elapsed)}\n",
                PALETTE["warn"],
            )
        )
    sys.stdout.flush()
    return outcome


def edit_setting(key: str, reader=input) -> str:
    """Ask for one new value and write it through the settings layer."""
    rows = {row["key"]: row for row in settings.list_settings()}
    current = rows[key]["value"] if key in rows else ""
    value = (reader(f"{key} 的新值（当前 {current or '(空)'}，回车取消）: ") or "").strip()
    if not value:
        return "未修改"
    try:
        stored = settings.set_value(key, value)
    except (KeyError, ValueError) as exc:
        return f"修改失败：{exc}"
    return f"已更新 {key} = {stored}"


def edit_provider(name: str, reader=input) -> str:
    """Move one provider up or down in the fallback order."""
    step = (reader(f"{name}：上移(u) / 下移(d) / 回车取消: ") or "").strip().lower()
    delta = {"u": -1, "up": -1, "d": 1, "down": 1}.get(step)
    if delta is None:
        return "未修改"
    try:
        order = settings.move_provider(name, delta)
    except (KeyError, ValueError) as exc:
        return f"修改失败：{exc}"
    return f"优先级：{order}"


def create_snapshot(kind: str, reader=None) -> str:
    """Freeze one snapshot of the current book; a taken label asks about the old copy.

    The label is the operator's, the refusal is the service's: a name already in use
    comes back as a sentence naming it, and the only thing this screen decides is
    whether to ask the one question that answer makes possible.
    """
    action = menu.SNAPSHOT_KINDS.get(kind)
    if action is None:
        return _c(f"未知的快照类型 {kind!r}", PALETTE["warn"])
    ask = reader or input
    label = (ask("快照标签（回车用今天的日期）：") or "").strip()
    code, text = actions.run(action, label=label)
    if code != 0:
        if not confirm(f"{text.strip()}\n用同一个标签覆盖（旧的先移进回收站）？"):
            return _c(text.strip(), PALETTE["warn"])
        code, text = actions.run(action, label=label, force=True)
    return _c(text.strip(), PALETTE["value_ok"] if code == 0 else PALETTE["warn"])


def delete_snapshot(label: str) -> str:
    """Move one snapshot into the trash, after the one question worth asking."""
    if not label:
        return _c("这一行不是快照：先把光标移到要删的那一份", PALETTE["warn"])
    if not confirm(f"把快照 {label} 移进回收站？（不删除，可以恢复）"):
        return _c(f"已取消，{label} 未移动", PALETTE["hint"])
    code, text = actions.run("snapshot-delete", label=label)
    return _c(text.strip(), PALETTE["value_ok"] if code == 0 else PALETTE["warn"])


def restore_snapshot(entry: str) -> str:
    """Put one trashed snapshot back; a live copy of the label asks before it moves."""
    if not entry:
        return _c("这一行不是回收站里的快照", PALETTE["warn"])
    code, text = actions.run("snapshot-restore", label=entry)
    if code != 0:
        if not confirm(f"{text.strip()}\n把书里现在那份移进回收站再恢复？"):
            return _c(text.strip(), PALETTE["warn"])
        code, text = actions.run("snapshot-restore", label=entry, force=True)
    return _c(text.strip(), PALETTE["value_ok"] if code == 0 else PALETTE["warn"])


def empty_trash() -> str:
    """Delete everything in the trash for good — the one step that cannot be undone."""
    if not confirm("彻底删除回收站里的所有快照？这一步不能撤销。"):
        return _c("已取消，回收站未改动", PALETTE["hint"])
    code, text = actions.run("snapshot-empty-trash")
    return _c(text.strip(), PALETTE["value_ok"] if code == 0 else PALETTE["warn"])


def _viewer_height() -> int:
    """Lines the report viewer shows at once, leaving room for its header and footer."""
    try:
        rows = os.get_terminal_size().lines
    except OSError:  # piped output: the size is nobody's answer, a default is
        rows = 24
    return max(5, rows - 5)


def viewer(text: str, title: str = "", reader=None) -> None:
    """Show a long text and let the reader scroll it.

    A report is many screens long; printing it once leaves the reader looking at its
    last page. ↑/↓ (or j/k) move a line, Space and b a page, and q/Esc/Enter close —
    the same keys the menu itself uses, so nothing new has to be learned.
    """
    lines = text.splitlines() or ["（报告是空的）"]
    read = reader or keys.read_key
    height = _viewer_height()
    top = 0
    while True:
        clear_screen()
        window = lines[top : top + height]
        head = f" {title}  {top + 1}-{min(top + height, len(lines))}/{len(lines)}"
        footer = (
            f" {_key('↑/↓')} 滚动 · {_key('空格')} 翻页 · {_key('q')} 关闭"
        )
        sys.stdout.write(
            "\n".join([_c(head, PALETTE["group"]), "", *window, "", _c(footer, PALETTE["hint"])])
            + "\n"
        )
        sys.stdout.flush()
        pressed = keys.normalize(read())
        if pressed in ("q", keys.KEY_ESC, keys.KEY_ENTER, "0"):
            return
        last = max(0, len(lines) - height)
        if pressed in (keys.KEY_UP, "k"):
            top = max(0, top - 1)
        elif pressed in (keys.KEY_DOWN, "j"):
            top = min(last, top + 1)
        elif pressed == " ":
            top = min(last, top + height)
        elif pressed == "b":
            top = max(0, top - height)


def compare_snapshot(label: str) -> str:
    """Compare the book with one snapshot, on the side that snapshot carries.

    The side is the service's decision (`core/snapshot_compare.py`); this screen opens
    the report it produced and names the file, so the same numbers can be found again
    without re-running anything.
    """
    if not label:
        return _c("这一行不是快照：先把光标移到要比对的那一份", PALETTE["warn"])
    # The measurement takes seconds and prints nothing until it is done: say what is
    # being measured, so the keypress has an answer even before the report exists.
    sys.stdout.write(
        _c(
            f"⠿ 正在比对 {label}…（只比它承载的那一侧；手稿与产物都要量一遍，通常十几秒）",
            PALETTE["hint"],
        )
        + "\n"
    )
    sys.stdout.flush()
    started = time.perf_counter()
    detail = actions.snapshot_compare_detail(label)
    elapsed = time.perf_counter() - started
    text = str(detail.get("text") or "").strip()
    if not detail.get("report"):
        return _c(text or "比对没有产生报告", PALETTE["warn"])
    sides = "+".join(detail.get("sides") or ()) or "两侧"
    # the viewer opens only now: a half-measured report is worse than a wait
    viewer(text, f"比对 {detail.get('label') or label}（{sides}）")
    return _c(f"报告已保存：{detail['report']}（用时 {_duration(elapsed)}）", PALETTE["value_ok"])


def handle(action: str, label: str, screen: str) -> tuple[bool, str, str]:
    """Apply one menu action: (quit now?, screen to show, status line)."""
    if action == menu.QUIT_ACTION:
        return True, screen, ""
    if action == menu.BACK_ACTION:
        return False, menu.parent_of(screen), ""
    target = menu.opens_screen(action)
    if target:
        return False, target, ""
    if action.startswith("@set:"):
        return False, screen, edit_setting(action[len("@set:") :])
    if action.startswith("@move:"):
        return False, screen, edit_provider(action[len("@move:") :])
    if action == menu.NEW_BOOK_ACTION:
        return False, screen, new_book()
    if action.startswith(menu.BOOK_ACTION_PREFIX):
        return False, screen, switch_book(action[len(menu.BOOK_ACTION_PREFIX) :])
    if action.startswith(menu.SNAPSHOT_CREATE_PREFIX):
        return False, screen, create_snapshot(action[len(menu.SNAPSHOT_CREATE_PREFIX) :])
    if action.startswith(menu.SNAPSHOT_DELETE_PREFIX):
        return False, screen, delete_snapshot(action[len(menu.SNAPSHOT_DELETE_PREFIX) :])
    if action.startswith(menu.SNAPSHOT_COMPARE_PREFIX):
        return False, screen, compare_snapshot(action[len(menu.SNAPSHOT_COMPARE_PREFIX) :])
    if action.startswith(menu.SNAPSHOT_RESTORE_PREFIX):
        return False, screen, restore_snapshot(action[len(menu.SNAPSHOT_RESTORE_PREFIX) :])
    if action == menu.SNAPSHOT_EMPTY_TRASH_ACTION:
        return False, screen, empty_trash()
    if action == "analyze-llm":
        # Overwriting written prose is the only way this action reaches the
        # provider on a finished book, so ask first and default to "no".
        force = confirm(
            "整篇重写已有正文并用 LLM 润色导读/小结？（回答 n 则只刷新事实块，正文不动）"
        )
        return False, screen, run_entry(action, label, force=force)
    return False, screen, run_entry(action, label)


def new_book(reader=input) -> str:
    """Create a book from the menu: a name, then a directory or a git URL."""
    name = reader("书名：").strip()
    if not name:
        return _c("已取消：书名不能为空", PALETTE["warn"])
    source = reader("源码目录或 git 地址（可留空）：").strip()
    from core import fetch_source, scaffold  # local: the menu is not the common path

    try:
        target, created = scaffold.create_book(name, source)
    except OSError as exc:
        return _c(f"新建失败：{exc}", PALETTE["warn"])
    message = f"已新建 {target}（{len(created)} 个文件）"
    if scaffold.is_repository(source):
        clone = _config.Config(target).clone_target(source)
        code = fetch_source.main(["--repo", source, "--dir", clone])
        message += "；源码已克隆" if code == 0 else "；源码克隆失败，见上方输出"
    return _c(message, PALETTE["value_ok"])


def switch_book(root: str) -> str:
    """Make ``root`` the active book for the rest of the session."""
    if not _config.config_file_of(root):
        return _c(f"没有找到 book.toml：{root}", PALETTE["warn"])
    os.environ["BOOK_ROOT"] = root
    _config.reset(_config.Config(root))
    return _c(f"已切换到 {_config.TITLE or root}", PALETTE["value_ok"])


def clear_screen() -> None:
    """Home the cursor and wipe the frame.

    Without this every keypress appends a whole screen below the previous one and
    the menu scrolls out of view. Only a terminal gets the escape sequence: piped
    or captured output stays plain text, which is what the tests and the logs want.
    The clear is not styling: a terminal that asked for no colour still has to lose
    the previous frame, or every keystroke stacks another banner and another menu.
    """
    if sys.stdout.isatty():
        sys.stdout.write("\033[H\033[2J")
        sys.stdout.flush()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--once", metavar="ACTION", help="run one action and exit")
    parser.add_argument("--book", default="", help="book root to work on")
    parser.add_argument("--edition", default="", help="manuscript edition to work on")
    return parser


def _once(args) -> int:
    """`--once ACTION`: one action, its output on stdout, exit with its code."""
    if args.once == "settings":
        sys.stdout.write(configure())
        return 0
    code, text = actions.run(
        args.once, book=_config.resolve_book_root(args.book or None), edition=args.edition
    )
    sys.stdout.write(text)
    return code


def _draw(screen: str, cursors: dict[str, int], status: str) -> bool:
    """Draw one frame; returns whether a finished result was on screen."""
    rows = screen_rows(screen)
    cursor = cursors.get(screen, 0) % len(rows) if rows else 0
    lines = ["\n" + header(), "", screen_title(screen), "", menu_text(screen, cursor)]
    if status:
        lines += ["", status, _c(" 按任意键回到菜单", PALETTE["hint"])]
    clear_screen()
    sys.stdout.write("\n".join(lines))
    sys.stdout.flush()
    return bool(status)


def _row_for(screen: str, pressed: str, rows: list, cursor: int):
    """The (action, label) a keypress selects, or None when it selects nothing."""
    if pressed == keys.KEY_ENTER and rows:
        return rows[cursor][1], rows[cursor][2]
    wanted = menu.resolve(screen, pressed)
    match = next((row for row in rows if row[0] == wanted), None)
    return (match[1], match[2]) if match else None


def _guard_book(args) -> int:
    """Apply the selection; 0 when it is fine, else the exit status.

    Same contract as the CLI and make.py: a bad book root is one message and
    status 2, never a traceback from deep inside the config.
    """
    if args.book:
        os.environ["BOOK_ROOT"] = os.path.abspath(args.book)
        if not _config.config_file_of(os.environ["BOOK_ROOT"]):
            print(f"error: 没找到 book.toml，试过 {os.environ['BOOK_ROOT']}", file=sys.stderr)
            return 2
    if args.edition:
        os.environ["BOOK_EDITION"] = args.edition
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    invalid = _guard_book(args)
    if invalid:
        return invalid
    if args.once:
        return _once(args)

    try:
        return _menu(args)
    except KeyboardInterrupt:
        # Whatever the launcher was, Ctrl+C ends the session quietly: one newline and
        # the status a shell reports for an interrupted run.
        sys.stdout.write("\n")
        return 130


def _paint(code: int, text: str) -> str:
    """The channel's colours for one archive outcome: green when it went, amber otherwise."""
    return _c(text, PALETTE["value_ok"] if code == 0 else PALETTE["warn"])


# The one extra key each screen adds beyond digits and Enter: `x` acts on the row under
# the cursor, and what "delete" means is the screen's business (a snapshot label, a date).
DELETE_KEYS = {
    menu.SNAPSHOTS_SCREEN: lambda r, c: tui_snapshots.delete(r, c, confirm, _paint, actions.run),
    menu.ARCHIVES_SCREEN: lambda r, c: tui_archives.delete(r, c, confirm, _paint, actions.run),
    menu.ARCHIVE_TRASH_SCREEN: lambda r, c: tui_archives.empty_trash(confirm, _paint, actions.run),
}


def _screen_key(screen: str, rows: list, cursor: int, pressed: str) -> str | None:
    """Keys a screen adds beyond digits and Enter; None when this one is not ours.

    `x` acts on the row under the cursor (what "delete" means is the screen's business),
    Enter restores a trashed archive, and `?`/`r` mean the same everywhere.
    """
    if screen == menu.ARCHIVE_TRASH_SCREEN and pressed == keys.KEY_ENTER:
        return tui_archives.restore(rows, cursor, _paint, actions.run)
    delete = DELETE_KEYS.get(screen)
    if delete and pressed == menu.SNAPSHOT_DELETE_KEY:
        return delete(rows, cursor)
    if pressed in ("?", "h"):
        print(help_text())
        return ""
    if pressed == "r":
        settings._reload()
        return _c("配置已重新读取", PALETTE["value_ok"])
    return None


def _menu(args) -> int:
    screen = "main"
    cursors = {name: menu.default_cursor(name) for name in menu.TITLES}
    status = ""
    while True:
        shown_result = _draw(screen, cursors, status)
        status = ""
        try:
            pressed = keys.normalize(keys.read_key())
        except KeyboardInterrupt:  # Ctrl+C leaves the menu cleanly
            sys.stdout.write("\n")
            return 0

        if pressed in ("q", keys.KEY_CTRL_C):
            return 0
        if shown_result:
            # A finished run leaves its result on screen, and any key puts the menu
            # back: the result is the last thing a run says, so the next intent is
            # always the menu it came from. Nothing else fires while it is up —
            # pressing `3` again must not start a second build under the old output.
            continue
        if pressed in (menu.BACK_KEY, keys.KEY_ESC):
            if screen == "main":
                return 0
            screen = menu.parent_of(screen)
            continue

        rows = screen_rows(screen)
        cursor = cursors.get(screen, 0) % len(rows) if rows else 0
        if pressed in (keys.KEY_UP, keys.KEY_DOWN):
            step = -1 if pressed == keys.KEY_UP else 1
            cursors[screen] = (cursor + step) % len(rows)
            continue
        status = _screen_key(screen, rows, cursor, pressed)
        if status is not None:
            continue

        chosen = _row_for(screen, pressed, rows, cursor)
        if chosen is None:
            status = _c(f"无效按键 {pressed!r}，按 ? 查看帮助", PALETTE["warn"])
            continue
        try:
            quit_now, screen, status = handle(*chosen, screen)
        except KeyboardInterrupt:
            # Ctrl+C during an action stops the session the way it stops a shell run:
            # one newline and the status for an interrupted run, never a traceback.
            sys.stdout.write("\n")
            return 130
        if quit_now:
            sys.stdout.write("\n")
            return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
