#!/usr/bin/env python3
"""Post-ingest report lines and the bounded longform review pass.

`core/actions.py` keeps the ingest pipeline; this module owns what is reported
after generation: the volume verdict, and a bounded `core.longform_rounds.py`
pass over the chapters just written. The pass is read-only (its deterministic
report lands under `state/longform-report.json`), runs only in LLM modes when
`book.toml [llm].longform_review` is enabled, and never changes the action's
exit code: generation has already succeeded.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _errors, _llm

from core import longform_rounds

VOLUME_SCRIPT = "audit/content_volume.py"
SUMMARY_PREFIX = "LLM 长文审稿："


def _config_module():
    """The active book config, resolved per call so a fixture switch stays isolated."""
    from lib import _config  # noqa: PLC0415 - active book config

    return _config


def volume_line(payload: str) -> tuple[int, str]:
    """One-line verdict on the volume baseline, for the same report."""
    import json  # noqa: PLC0415 - one report line

    try:
        report = json.loads(payload)
    except (TypeError, ValueError):
        return 0, "内容体积：无基线可比（首版定稿后执行 --update-baseline 建立）"
    count = int(report.get("count") or 0)
    if not count:
        return 0, "内容体积：与基线一致（0 项低于下限）"
    return 1, (
        f"内容体积：{count} 项低于基线——先复核是否有章被覆盖或删减；"
        f"确认是有意收缩后执行 {VOLUME_SCRIPT} --update-baseline"
    )


def chapters_written(output: str) -> bool:
    """Whether `ingest/chapters.py` reported at least one chapter written or rewritten."""
    for line in (output or "").splitlines():
        stripped = line.strip()
        if stripped.startswith("chapters written:"):
            try:
                return int(stripped.split(":", 1)[1].strip()) > 0
            except ValueError:
                return False
    return False


def _rounds() -> int:
    requested = _config_module().current().llm_longform_rounds()
    return max(1, min(longform_rounds.MAX_ROUNDS, requested))


def _shown_report(path: str) -> str:
    try:
        return os.path.relpath(path, _config_module().current().root)
    except (AttributeError, ValueError):
        return path


def review_lines(report: dict, path: str) -> list[str]:
    """Concise summary and report path for one bounded review report."""
    counts = report.get("counts") or {}
    repaired = sum(1 for task in report.get("tasks") or [] if task.get("status") == "repaired")
    chapters = len(report.get("chapters") or [])
    lines = [
        f"{SUMMARY_PREFIX}{chapters} 章，{counts.get('findings', 0)} 发现，修复 {repaired}，"
        f"{counts.get('calls', 0)} 次调用（只读报告，不改手稿）",
        f"  报告：{_shown_report(path)}",
    ]
    if counts.get("errors"):
        lines.append(f"  问题 {counts.get('errors')} 项（见报告）")
    return lines


def after_ingest(out: list[str], use_llm: bool, written: bool, chapter: str = "") -> None:
    """Run the bounded post-generation review in LLM modes; never raises or fails an action."""
    if not use_llm or not written:
        return
    try:
        # `chapter_plan` rewrites book.toml in a child process; re-read the in-process
        # config before asking for the chapter list, or a fresh book still looks like
        # its single placeholder chapter and the review skips itself.
        try:
            _config_module().current().refresh()
        except Exception:  # a config-less fixture still goes through the report path
            pass
        if not _config_module().current().llm_longform_review():
            out.append("LLM 长文审稿：已关闭（book.toml [llm].longform_review = false）")
            return
        files = (
            longform_rounds.chapter_files(chapter)
            if chapter
            else longform_rounds.post_generation_files()
        )
        if not files:
            out.append("LLM 长文审稿：跳过（没有可审的章节文件）")
            return
        report, path = longform_rounds.bounded_review(files, _rounds())
    except _errors.ToolError as exc:
        out.append(f"LLM 长文审稿：未完成（{exc.message}）；正文已生成，报告未更新")
        return
    except _llm.LLMError as exc:
        out.append(f"LLM 长文审稿：未完成（模型调用失败：{exc}）；正文已生成，报告未更新")
        return
    except Exception as exc:  # non-fatal: the manuscript was already generated
        out.append(f"LLM 长文审稿：未完成（{type(exc).__name__}: {exc}）；正文已生成，报告未更新")
        return
    out.extend(review_lines(report, path))


def review_action() -> tuple[int, str]:
    """Standalone `longform-review` action: bounded, read-only report over current chapters."""
    files = longform_rounds.post_generation_files()
    if not files:
        return 2, "error: 没有可审的章节文件；先运行 analyze\n"
    try:
        report, path = longform_rounds.bounded_review(files, _rounds())
    except _llm.LLMError as exc:
        return 1, f"LLM 长文审稿：未完成（模型调用失败：{exc}）\n"
    except _errors.ToolError as exc:
        return int(exc.exit_code), f"{exc.message}\n"
    except OSError as exc:
        return 1, f"LLM 长文审稿：未完成（{exc}）\n"
    lines = review_lines(report, path)
    code = 1 if (report.get("counts") or {}).get("errors") else 0
    return code, "\n".join(lines) + "\n"
