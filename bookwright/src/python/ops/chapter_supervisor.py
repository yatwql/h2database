#!/usr/bin/env python3
"""Agent-in-the-loop supervisor for the chapter batch loop.

Runs the deterministic chapter loop until it passes or stops for no score
improvement, then hands the defect digest to a pi agent for investigation and
repair, and restarts the loop for the next cycle.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
from datetime import UTC, datetime

DEFAULT_MAX_CYCLES = 5
DEFAULT_AGENT_TIMEOUT_S = 3600


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _book_root() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(os.path.dirname(os.path.dirname(here)))


def _write_json(path: str, payload: object) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except OSError as exc:
        raise RuntimeError(f"cannot write supervisor state {path}: {exc}") from exc


def _read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            value = json.load(handle)
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--book", required=True)
    parser.add_argument("--chapter", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--max-cycles", type=int, default=DEFAULT_MAX_CYCLES)
    parser.add_argument("--stall-patience", type=int, default=5)
    parser.add_argument("--agent-command", default="pi")
    parser.add_argument("--agent-timeout", type=int, default=DEFAULT_AGENT_TIMEOUT_S)
    return parser.parse_args(argv)


def agent_prompt(out_dir: str) -> str:
    """Prompt used when the loop behaves as a supervisor-managed worker."""
    digest_json = os.path.join(out_dir, "defect_digest.json")
    digest_md = os.path.join(out_dir, "defect_digest.md")
    digest = _read_json(digest_json)
    best = (digest.get("best") or {}).get("samples") or {}
    return (
        "你是负责改进本源码分析工具链的 pi agent。章节循环因连续无最佳盲评提升停止，"
        f"请先读取缺陷摘要 {digest_json} 与 {digest_md}，以及最佳样稿 {best.get('chapter', '')}。\n"
        "任务：按 focus_dimensions 先修最弱维度，再追均值；调查并定位本质缺陷，"
        "按 surface 把缺陷分为 llm/pipeline/mixed：先修管线和契约缺陷，"
        "再改提示/校验；最多可开 5 个互不重叠的并行代码修复子任务；不要修改 books/ 正式手稿，"
        "不要启动章节循环；修改后运行定向 pytest，说明改动文件、验证命令与结果。"
    )


def _run_loop(book_root: str, args: argparse.Namespace) -> int:
    script = os.path.join(book_root, "scripts", "run-chapter-loop.sh")
    cmd = [
        "bash",
        script,
        "--book",
        args.book,
        "--chapter",
        args.chapter,
        "--out",
        args.out,
        "--stall-patience",
        str(args.stall_patience),
    ]
    return subprocess.run(cmd, cwd=book_root, check=False).returncode


def _run_agent(book_root: str, args: argparse.Namespace, cycle: int) -> int:
    prompt = agent_prompt(args.out)
    cmd = [*shlex.split(args.agent_command), "-p", prompt]
    log_path = os.path.join(args.out, f"agent-cycle-{cycle}.log")
    try:
        with open(log_path, "w", encoding="utf-8") as log:
            result = subprocess.run(
                cmd,
                cwd=book_root,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=args.agent_timeout,
                check=False,
            )
    except (OSError, subprocess.SubprocessError) as exc:
        with open(log_path, "a", encoding="utf-8") as log:
            log.write(f"agent failed: {exc}\n")
        return 1
    return result.returncode


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    args.out = os.path.abspath(args.out)
    book_root = _book_root()
    status_path = os.path.join(args.out, "supervisor_status.json")
    for cycle in range(args.max_cycles + 1):
        _write_json(status_path, {"phase": "loop", "cycle": cycle, "updated_at": _now()})
        loop_rc = _run_loop(book_root, args)
        if loop_rc != 5:
            _write_json(
                status_path,
                {"phase": "done", "cycle": cycle, "loop_rc": loop_rc, "updated_at": _now()},
            )
            return loop_rc
        if cycle >= args.max_cycles:
            _write_json(
                status_path,
                {"phase": "cycles-exhausted", "cycle": cycle, "updated_at": _now()},
            )
            return loop_rc
        _write_json(status_path, {"phase": "agent", "cycle": cycle, "updated_at": _now()})
        agent_rc = _run_agent(book_root, args, cycle)
        if agent_rc != 0:
            _write_json(
                status_path,
                {
                    "phase": "agent-failed",
                    "cycle": cycle,
                    "agent_rc": agent_rc,
                    "updated_at": _now(),
                },
            )
            return agent_rc
    return 1


if __name__ == "__main__":
    sys.exit(main())
