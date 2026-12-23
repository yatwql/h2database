"""Internal dispatch helpers extracted from `core.actions` to stay under file_length."""

from __future__ import annotations

import os
import time


def chapter_args(
    script: str,
    use_llm: bool,
    force: bool,
    refresh: bool,
    markers: bool,
    placeholder: bool,
    chapter: str = "",
) -> list[str]:
    if not script.endswith("chapters.py"):
        return []
    extra = ["--llm"] if use_llm else ["--no-llm"]
    extra += ["--insert-markers"] if markers else []
    if chapter:
        extra += ["--only", chapter]
        if not refresh:
            return [*extra, "--force"]
    if placeholder:
        return [*extra, "--force"]
    return [*extra, *(["--refresh-facts"] if refresh else (["--force"] if force else []))]


def dispatch_build(
    action: str,
    on_line,
    *,
    log,
    duration_fn,
    run_fn,
) -> tuple[int, str]:
    """Run one report-producing action wrapped in start/done log lines."""
    started = time.perf_counter()
    log.info("action %s start (pid=%d, parent=%d)", action, os.getpid(), os.getppid())
    code, text = run_fn(action, on_line)
    log.info(
        "action %s done rc=%s (in %s)", action, code, duration_fn(time.perf_counter() - started)
    )
    return code, text


def dispatch_snapshot(
    action: str,
    kwargs: dict,
    *,
    snapshot_delete,
    snapshot_list,
    snapshot_trash_list,
    snapshot_empty_trash,
    snapshot_restore,
    snapshot_compare,
    snapshot_create,
) -> tuple[int, str]:
    """Route a snapshot action's `label`/`force`/`suffix` to the service."""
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
