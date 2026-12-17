#!/usr/bin/env python3
"""Customer-facing progress formatting shared by CLI, Web and TUI.

All channels feed the same raw child lines through `format_output`/`ProgressLines`:
the wording, step numbering and filtering live here; channels only decide how to
render the resulting lines.

One vocabulary for both build and delivery: every product being produced is
「构建产物」. A step line names the artifact, how many steps that artifact takes and
what the current step is doing; internal make.py phase headers (`make deliver: 8
step(s)`) are not shown.
"""

from __future__ import annotations

import re

LOG_LINE = re.compile(r"^\S+ \S+ \w+\s+[\w.]+\s+(.*)$")
STEP_START = re.compile(r"^\s*\.\.\s+(\w+)\s*$")
STEP_OK = re.compile(r"^\s*ok\s+(\w+)\s+\(([\d.]+)s\)\s*$")
STEP_FAIL = re.compile(r"^\s*FAIL\s+(\w+)\s+\(([^)]*)\)\s*$")
PHASE_LINE = re.compile(r"^=== make (\w+): (\d+) step")
DETAIL_LINE = re.compile(r"^\s*(?:Rendered|EPUB|Size|TOC links|WARN|\[WARN\]|\S+：)")

STEP_ARTIFACT = {
    "cover_stats": "Markdown",
    "rebuild_merged": "Markdown",
    "to_html": "HTML",
    "to_epub": "EPUB",
    "verify_epub": "EPUB",
    "epub_check": "EPUB",
    "to_pdf": "标准版 PDF",
    "verify_pdf": "标准版 PDF",
    "print_pdf": "印刷版 PDF",
    "verify_print": "印刷版 PDF",
    "unittest": "测试",
    "coverage": "覆盖率",
}
STEP_LABEL = {
    "verify_pdf": "标准版 PDF · 校验",
    "verify_epub": "EPUB · 校验",
    "epub_check": "EPUB · 兼容性检查",
    "verify_print": "印刷版 PDF · 校验",
}
STEP_ACTION = {
    "cover_stats": "统计封面信息",
    "rebuild_merged": "合并 Markdown 正文",
    "to_html": "生成 HTML",
    "to_epub": "生成 EPUB",
    "verify_epub": "校验 EPUB",
    "epub_check": "检查 EPUB 兼容性",
    "to_pdf": "生成标准版 PDF",
    "verify_pdf": "校验标准版 PDF",
    "print_pdf": "生成印刷版 PDF",
    "verify_print": "校验印刷版 PDF",
    "unittest": "运行单元测试",
    "coverage": "测量覆盖率",
}
ARTIFACT_STEPS: dict[str, tuple[str, ...]] = {}
for _step, _artifact in STEP_ARTIFACT.items():
    ARTIFACT_STEPS.setdefault(_artifact, ())
    ARTIFACT_STEPS[_artifact] += (_step,)
ARTIFACT_ORDER = ("Markdown", "HTML", "EPUB", "标准版 PDF", "印刷版 PDF")


def _prefix(artifact: str, order: tuple[str, ...], step: str) -> str:
    if artifact in order:
        index = order.index(artifact) + 1
        head = f"构建产物 {index}/{len(order)} · {artifact}"
    else:
        head = f"构建 {artifact}"
    steps = ARTIFACT_STEPS.get(artifact, (step,))
    position = steps.index(step) + 1 if step in steps else 1
    action = STEP_ACTION.get(step, artifact)
    return f"{head}（第 {position}/{len(steps)} 步：{action}）"


class _Completion:
    """Collapse per-step timings into one completion line per artifact."""

    def __init__(self, order: tuple[str, ...] | None = None) -> None:
        self.order = tuple(order or ARTIFACT_ORDER)
        self.remaining = {name: set(steps) for name, steps in ARTIFACT_STEPS.items()}
        self.total = dict.fromkeys(ARTIFACT_STEPS, 0.0)

    def start(self, line: str) -> str:
        """The line for a step starting, or '' for an unshown/internal step."""
        started = STEP_START.match(line)
        if not started or started.group(1) not in STEP_ARTIFACT:
            return ""
        step = started.group(1)
        return f"{_prefix(STEP_ARTIFACT[step], self.order, step)}：开始"

    def feed(self, line: str) -> str | None:
        """The line to show for this step result, or None while the artifact is unfinished."""
        done = STEP_OK.match(line)
        if done and done.group(1) in STEP_ARTIFACT:
            seconds = float(done.group(2))
            step = done.group(1)
            artifact = STEP_ARTIFACT[step]
            self.total[artifact] += seconds
            self.remaining[artifact].discard(step)
            if self.remaining[artifact]:
                return None
            steps = len(ARTIFACT_STEPS[artifact])
            return (
                f"{_prefix(artifact, self.order, step).split('（第 ')[0]}："
                f"完成（共 {steps} 步，{self.total[artifact]:.2f}s）"
            )
        failed = STEP_FAIL.match(line)
        if failed and failed.group(1) in STEP_ARTIFACT:
            step = failed.group(1)
            return f"{_prefix(STEP_ARTIFACT[step], self.order, step)}：失败（{failed.group(2)}）"
        return None


def _stage_text(line: str) -> str:
    """A user-readable stage line: which artifact, which step of what."""
    started = STEP_START.match(line)
    if started and started.group(1) in STEP_ARTIFACT:
        step = started.group(1)
        return f"{_prefix(STEP_ARTIFACT[step], ARTIFACT_ORDER, step)}：开始"
    done = STEP_OK.match(line)
    if done and done.group(1) in STEP_ARTIFACT:
        step = done.group(1)
        return f"{_prefix(STEP_ARTIFACT[step], ARTIFACT_ORDER, step)}：完成（{done.group(2)}s）"
    failed = STEP_FAIL.match(line)
    if failed and failed.group(1) in STEP_ARTIFACT:
        step = failed.group(1)
        return f"{_prefix(STEP_ARTIFACT[step], ARTIFACT_ORDER, step)}：失败（{failed.group(2)}）"
    if PHASE_LINE.match(line):
        return ""
    match = LOG_LINE.match(line)
    text = (match.group(1) if match else line).strip()
    return text if DETAIL_LINE.match(text) else ""


def _alive_text(where: str) -> str:
    """The heartbeat's subject: the artifact and step still running."""
    return (where or "准备中").replace("：开始", "")


class ProgressLines:
    """Live progress for one action: streams canonical lines as raw lines arrive."""

    def __init__(self, action: str = "", on_line=None) -> None:
        from core import menu  # local: core.menu imports lib only, this keeps startup cheap

        self.completion = _Completion(menu.ORDERED_ARTIFACTS.get(action))
        self.on_line = on_line
        self.seen: set[str] = set()
        self.last = ""

    def feed(self, line: str) -> str:
        """Canonical text for one raw line, or '' when it should not be shown."""
        if STEP_START.match(line):
            text = self.completion.start(line)
        elif STEP_OK.match(line) or STEP_FAIL.match(line):
            text = self.completion.feed(line) or ""
        else:
            text = _stage_text(line)
        if not text or text == self.last or text in self.seen:
            return ""
        self.seen.add(text)
        self.last = text
        if self.on_line is not None:
            self.on_line(text)
        return text

    def lines(self, text: str) -> list[str]:
        """Canonical lines for a whole block of raw output."""
        out: list[str] = []
        for raw in (text or "").splitlines():
            shown = self.feed(raw)
            if shown:
                out.append(shown)
        return out


def format_output(action: str, text: str) -> str:
    """Canonical text for a finished action (CLI output, Web answer, TUI tail).

    Only raw make output carries the internal progress lines; short mock/status text
    without any of those markers is returned unchanged so callers do not lose it.
    """
    raw = (text or "").splitlines()
    looks_structured = any(
        STEP_START.match(line)
        or STEP_OK.match(line)
        or STEP_FAIL.match(line)
        or PHASE_LINE.match(line)
        for line in raw
    )
    if not looks_structured:
        return text
    lines = ProgressLines(action).lines(text)
    return "\n".join(lines) + ("\n" if lines else "")
