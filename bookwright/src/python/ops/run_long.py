#!/usr/bin/env python3
"""Start a long step detached, then look at it later.

`scripts/run-long.sh` / `.ps1` are thin wrappers over this module; the log, pid file,
status line and stop action live here once. Process creation and group termination go
through `lib._proc`, the same home the bounded steps use.

Usage:
  python core/run_long.py start [<label>] -- <command...>
  python core/run_long.py status [<label>]
  python core/run_long.py stop <label>

Exit codes: 0 success; 2 usage error or environment error.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _proc

PY = sys.executable
VERDICT_RE = re.compile(r"^(exit=|✅|❌|FAILED:)")
TAIL_BYTES = 8192


def toolchain_root() -> str:
    return os.path.abspath(_config.TOOLCHAIN_ROOT)


def runs_dir() -> str:
    return os.path.join(toolchain_root(), "logs", "run")


def _read_text(path: str) -> str:
    try:
        return _fsutil.read_text(path)
    except (OSError, _errors.ToolError):
        return ""


def _pid(label: str) -> int:
    try:
        return int(_read_text(os.path.join(runs_dir(), f"{label}.pid")).strip())
    except (TypeError, ValueError):
        return 0


def _alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _verdict(log_path: str) -> str:
    text = _read_text(log_path)
    if len(text) > TAIL_BYTES:
        text = text[-TAIL_BYTES:]
    lines = [line.strip() for line in text.splitlines() if VERDICT_RE.match(line.strip())]
    return lines[-1] if lines else "no verdict yet"


def run_child(argv: list[str]) -> int:
    """Run the detached command once and append its exit status to the log."""
    code = subprocess.call(argv)
    print(f"exit={code}", flush=True)
    return code


def start(label: str, command: list[str]) -> int:
    if not command:
        print("usage: run-long start <label> -- <command...>", file=sys.stderr)
        return 2
    folder = runs_dir()
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as exc:
        print(f"error: cannot create {folder}: {exc}", file=sys.stderr)
        return 2
    log_path = os.path.join(folder, f"{label}.log")
    pid_path = os.path.join(folder, f"{label}.pid")
    root = toolchain_root()
    child = [PY, os.path.abspath(__file__), "__run", *command]
    try:
        with open(log_path, "w", encoding="utf-8") as log:
            proc = _proc.detached(child, os.path.dirname(root), log)
    except OSError as exc:
        print(f"error: cannot start {label}: {exc}", file=sys.stderr)
        return 2
    try:
        with open(pid_path, "w", encoding="utf-8") as handle:
            handle.write(str(proc.pid))
    except OSError as exc:
        print(f"error: cannot write {pid_path}: {exc}", file=sys.stderr)
        return 2
    print(f"started {label} (pid {proc.pid}) -> logs/run/{label}.log")
    return 0


def status(label: str = "") -> int:
    folder = runs_dir()
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return 0
    for name in names:
        if not name.endswith(".log"):
            continue
        stem = name[:-4]
        if label and stem != label:
            continue
        state = "running" if _alive(_pid(stem)) else "finished"
        print(f"{stem}  {state}  {_verdict(os.path.join(folder, name))}")
    return 0


def stop(label: str) -> int:
    if _proc.terminate_group(_pid(label)):
        print(f"stopped {label}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "__run":
        return run_child(args[1:])
    if args and args[0] in ("-h", "--help"):
        print((__doc__ or "").splitlines()[0])
        return 0
    action = args[0] if args else "status"
    rest = args[1:]
    if rest and rest[0] == "--":
        rest = rest[1:]
    if action == "start":
        if args[1:2] == ["--"]:
            return start("run", rest)
        label = rest[0] if rest else "run"
        command = rest[1:] if len(rest) > 1 else []
        if command and command[0] == "--":
            command = command[1:]
        return start(label, command)
    if action == "stop":
        if not rest:
            print("usage: run-long stop <label>", file=sys.stderr)
            return 2
        return stop(rest[0])
    if action == "status":
        return status(rest[0] if rest else "")
    print("usage: run-long start <label> -- <command...> | status [<label>] | stop <label>", file=sys.stderr)
    return 2


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
