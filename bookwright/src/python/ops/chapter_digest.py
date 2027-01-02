#!/usr/bin/env python3
"""Plateau progress tracking and structured defect digest for chapter batches."""

from __future__ import annotations

import json
import os
import re
import shlex
from datetime import UTC, datetime

IMPROVE_EPSILON = 0.05
MEAN_TOLERANCE = 0.5
DIMENSION_TARGET = 3.0
PIPELINE_DIMENSIONS = {"diagrams"}
LLM_DIMENSIONS = {"coverage", "depth", "readability", "boilerplate"}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            value = json.load(handle)
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _write_text(path: str, text: str) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
    except OSError as exc:
        raise RuntimeError(f"cannot write digest {path}: {exc}") from exc


def _write_json(path: str, payload: object) -> None:
    _write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def _numbered_iterations(out_dir: str) -> list[tuple[int, str]]:
    entries: list[tuple[int, str]] = []
    if not os.path.isdir(out_dir):
        return entries
    try:
        names = os.listdir(out_dir)
    except OSError:
        return entries
    for name in names:
        match = re.fullmatch(r"iter-(\d+)", name)
        if match and os.path.isdir(os.path.join(out_dir, name)):
            entries.append((int(match.group(1)), name))
    return sorted(entries)


def load_progress(out_dir: str) -> dict:
    """Scan finished summaries and return best score plus no-improvement streak."""
    progress = {
        "best_score": 0.0,
        "best_iteration": 0,
        "stall_streak": 0,
        "last_iteration": 0,
        "last_scores": {},
        "best_dimension_sum": 0.0,
        "best_dimensions": {},
    }
    for number, name in _numbered_iterations(out_dir):
        summary = _read_json(os.path.join(out_dir, name, "summary.json"))
        if not summary:
            continue
        progress = update_progress(progress, number, summary.get("scores") or {})
    return progress


def _dimension_min(scores: dict) -> dict[str, float]:
    dims = scores.get("dimension_min") or {}
    return {
        str(key): float(value) for key, value in dims.items() if isinstance(value, (int, float))
    }


def weak_dimensions(scores: dict) -> list[str]:
    """Three weakest dimensions, with below-target dimensions ranked first."""
    dims = _dimension_min(scores)
    ordered = sorted(dims.items(), key=lambda item: (item[1] >= DIMENSION_TARGET, item[1], item[0]))
    return [name for name, _ in ordered[:3]]


def update_progress(progress: dict, iteration: int, scores: dict) -> dict:
    updated = dict(progress)
    mean = float(scores.get("mean") or 0.0)
    best_mean = float(updated.get("best_score") or 0.0)
    dims = _dimension_min(scores)
    dim_sum = sum(dims.values())
    best_dim_sum = float(updated.get("best_dimension_sum") or 0.0)
    updated["last_iteration"] = iteration
    updated["last_scores"] = dict(scores)
    mean_improved = mean > best_mean + IMPROVE_EPSILON
    dim_improved = dim_sum > best_dim_sum + IMPROVE_EPSILON and mean >= best_mean - MEAN_TOLERANCE
    if mean_improved:
        updated["best_score"] = mean
        updated["best_iteration"] = iteration
    if dim_sum > best_dim_sum + IMPROVE_EPSILON:
        updated["best_dimension_sum"] = dim_sum
        updated["best_dimensions"] = dims
    if mean_improved or dim_improved:
        updated["stall_streak"] = 0
    else:
        updated["stall_streak"] = int(updated.get("stall_streak") or 0) + 1
    return updated


def surface_for(dimension: str) -> str:
    if dimension in PIPELINE_DIMENSIONS:
        return "pipeline"
    if dimension in LLM_DIMENSIONS:
        return "llm"
    return "mixed"


def _defects_from_summary(iteration: int, summary: dict) -> tuple[list[dict], list[dict]]:
    defects: list[dict] = []
    factual: list[dict] = []
    for review in summary.get("reviews") or []:
        if not isinstance(review, dict):
            continue
        reviewer = review.get("reviewer")
        for row in review.get("defects") or []:
            if not isinstance(row, dict):
                continue
            dimension = str(row.get("dimension") or "")
            defects.append(
                {
                    "iteration": iteration,
                    "reviewer": reviewer,
                    "severity": str(row.get("severity") or ""),
                    "dimension": dimension,
                    "surface": surface_for(dimension),
                    "evidence": str(row.get("evidence") or "")[:300],
                    "issue": str(row.get("issue") or "")[:300],
                    "fix": str(row.get("fix") or "")[:300],
                }
            )
        for row in review.get("factual_errors") or []:
            if isinstance(row, dict):
                factual.append(
                    {
                        "iteration": iteration,
                        "reviewer": reviewer,
                        "claim": str(row.get("claim") or "")[:240],
                        "evidence": str(row.get("evidence") or "")[:240],
                        "problem": str(row.get("problem") or "")[:240],
                    }
                )
    return defects, factual


def _source_summaries(out_dir: str, progress: dict, latest: int) -> list[tuple[int, dict]]:
    numbers: list[int] = []
    for value in (progress.get("best_iteration"), latest):
        if isinstance(value, int) and value > 0 and value not in numbers:
            numbers.append(value)
    rows: list[tuple[int, dict]] = []
    for number in sorted(numbers):
        summary = _read_json(os.path.join(out_dir, f"iter-{number:02d}", "summary.json"))
        if summary:
            rows.append((number, summary))
    return rows


def _sample_paths(out_dir: str, iteration: int, chapter_file: str) -> dict:
    if iteration <= 0:
        return {}
    base = os.path.join(out_dir, f"iter-{iteration:02d}")
    stem = os.path.splitext(chapter_file)[0]
    names = {
        "chapter": f"{stem}.chapter.md",
        "draft": f"{stem}.draft.json",
        "report": f"{stem}.report.json",
        "summary": "summary.json",
        "packet": "packet.md",
        "scores": os.path.join("reviews", "scores.json"),
    }
    return {key: os.path.join(base, name) for key, name in names.items()}


def _resume_command(ctx: dict) -> str:
    args = ctx.get("args")
    if args is None:
        return ""
    parts = [
        "scripts/run-chapter-loop.sh",
        "--book",
        str(args.book),
        "--chapter",
        str(args.chapter),
        "--out",
        str(ctx.get("out_dir")),
    ]
    patience = int(getattr(args, "stall_patience", 0) or 0)
    if patience > 0:
        parts += ["--stall-patience", str(patience)]
    return " ".join(shlex.quote(part) for part in parts)


def _digest_payload(
    ctx: dict, iteration: int, scores: dict, progress: dict
) -> tuple[dict, list[dict]]:
    out_dir = ctx["out_dir"]
    chapter_file = ctx["chapter_file"]
    best_iteration = int(progress.get("best_iteration") or 0)
    summaries = _source_summaries(out_dir, progress, iteration)
    defects: list[dict] = []
    factual: list[dict] = []
    for number, summary in summaries:
        found, errors = _defects_from_summary(number, summary)
        defects.extend(found)
        factual.extend(errors)
    latest_summary = next(
        (summary for number, summary in reversed(summaries) if number == iteration),
        {},
    )
    focus_scores = scores
    latest_dims = _dimension_min(scores)
    if not any(value > 0 for value in latest_dims.values()):
        best_dims = progress.get("best_dimensions") or {}
        if best_dims:
            focus_scores = {"dimension_min": best_dims}
    payload = {
        "schema": 1,
        "generated_at": _now(),
        "phase": "stalled-score",
        "book": str(ctx["args"].book) if ctx.get("args") else "",
        "chapter": chapter_file,
        "best": {
            "iteration": best_iteration,
            "mean": float(progress.get("best_score") or 0.0),
            "samples": _sample_paths(out_dir, best_iteration, chapter_file),
        },
        "latest": {
            "iteration": iteration,
            "mean": float(scores.get("mean") or 0.0),
            "scores": scores,
            "validation": latest_summary.get("validation") or {},
            "gates": latest_summary.get("gates") or {},
            "samples": _sample_paths(out_dir, iteration, chapter_file),
        },
        "stall_streak": int(progress.get("stall_streak") or 0),
        "patience": int(getattr(ctx.get("args"), "stall_patience", 0) or 0),
        "focus_dimensions": weak_dimensions(focus_scores),
        "best_dimensions": progress.get("best_dimensions") or {},
        "defects": defects[:40],
        "factual_errors": factual[:20],
        "agent_entry": {
            "instruction": (
                "按维度优先修补：先修最弱维度（focus_dimensions，尤其 diagrams/boilerplate/readability/depth），"
                "再看均值；按 surface 将缺陷分为 llm/pipeline/mixed：先修 pipeline 缺陷与契约，"
                "再修 llm 提示/校验，跑定向测试后用 resume_command 从最佳样稿批次继续。"
            ),
            "resume_command": _resume_command(ctx),
            "best_sample": _sample_paths(out_dir, best_iteration, chapter_file),
        },
    }
    return payload, defects


def _digest_markdown(payload: dict, defects: list[dict]) -> str:
    lines = [
        "# 章节循环停滞缺陷摘要",
        "",
        f"- 章节：{payload['chapter']}",
        f"- 阶段：{payload['phase']}",
        f"- 最佳轮次：{payload['best']['iteration']}，均值 {payload['best']['mean']}",
        f"- 最新轮次：{payload['latest']['iteration']}，均值 {payload['latest']['mean']}",
        f"- 连续无提升：{payload['stall_streak']} / {payload['patience']}",
        f"- 焦点维度：{', '.join(payload.get('focus_dimensions') or []) or '（无）'}",
        f"- 恢复命令：`{payload['agent_entry']['resume_command']}`",
        "",
        "## 缺陷",
    ]
    for row in defects[:40]:
        lines.append(
            f"- [{row['surface']}] {row['dimension']} ({row['severity']}) "
            f"iter-{row['iteration']}: {row['evidence']} | 现象: {row['issue']} | 建议: {row['fix']}"
        )
    if not defects:
        lines.append("- （无结构化缺陷记录）")
    lines += ["", "## 事实错误"]
    for row in payload.get("factual_errors") or []:
        lines.append(f"- iter-{row['iteration']}: {row['claim']} — {row['problem']}")
    if not payload.get("factual_errors"):
        lines.append("- （无）")
    lines += ["", "## Agent 介入", payload["agent_entry"]["instruction"], ""]
    return "\n".join(lines)


def write_digest(ctx: dict, iteration: int, scores: dict, progress: dict) -> dict:
    """Write defect_digest.json/md under batch output and return their paths."""
    payload, defects = _digest_payload(ctx, iteration, scores, progress)
    out_dir = ctx["out_dir"]
    json_path = os.path.join(out_dir, "defect_digest.json")
    md_path = os.path.join(out_dir, "defect_digest.md")
    _write_json(json_path, payload)
    _write_text(md_path, _digest_markdown(payload, defects))
    return {"json": json_path, "markdown": md_path}
