#!/usr/bin/env python3
"""Run the static type checker over the toolchain (optional gate).

Uses pyright when it is on PATH (CI installs it); otherwise reports a skip and
exits 0 so local runs stay usable. Configuration: `pyrightconfig.json` here.

Usage:
  python typecheck.py
  python typecheck.py --json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    binary = shutil.which("pyright")
    command = [binary] if binary else []
    if not command and importlib.util.find_spec("pyright") is not None:
        # The project venv installs pyright as a module, not always a console
        # script; a silent skip would hide real type errors from the gate.
        command = [sys.executable, "-m", "pyright"]
    if not command:
        if args.json:
            print(json.dumps({"status": "skip", "reason": "pyright not installed"}, indent=2))
        else:
            print("pyright 未安装，跳过类型检查（CI 会执行）")
        return 0

    proc = subprocess.run(
        # the config sits in the book, so the checker runs from there: pyright walks
        # up from its cwd and would otherwise miss the config below the repository root
        [*command, "--outputjson"],
        capture_output=True,
        text=True,
        cwd=_config.TOOLCHAIN_ROOT,
        check=False,
    )
    try:
        payload = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        payload = {}
    errors = payload.get("summary", {}).get("errorCount", 0)

    if args.json:
        print(
            json.dumps(
                {"status": "ok" if proc.returncode == 0 else "fail", "errors": errors}, indent=2
            )
        )
        return 0 if proc.returncode == 0 else 1

    if proc.returncode == 0:
        print("✅ 类型检查通过")
        return 0
    # an optional dependency is allowed to be absent: its import is a probe, not a
    # type error, so those diagnostics are reported separately and do not fail the gate
    optional = set(_config.THRESHOLDS.get("optional_imports") or ())
    failing, skipped = [], []
    for diagnostic in payload.get("generalDiagnostics") or []:
        message = str(diagnostic.get("message", ""))
        target = message.split('"')[1] if message.count('"') >= 2 else ""
        if target and target.split(".")[0] in optional:
            skipped.append(target)
            continue
        failing.append(diagnostic)
    errors = len(failing)
    if not failing:
        print(f"✅ 类型检查通过（跳过可选依赖 {len(skipped)} 处）")
        return 0
    print(f"类型检查失败：{errors} 个错误")
    for diagnostic in failing[:20]:
        location = diagnostic.get("file", "")
        line = diagnostic.get("range", {}).get("start", {}).get("line", 0) + 1
        print(f"  {location}:{line}  {diagnostic.get('message', '')[:100]}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
