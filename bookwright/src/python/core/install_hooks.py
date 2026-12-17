#!/usr/bin/env python3
"""Point git at the tracked hooks in `.githooks/`.

`scripts/install-hooks.sh` / `.ps1` are thin wrappers over this module. Both hooks run
the tier the change set needs (`--mode auto`): docs, manuscript, config, tests, p0/p1.

Usage:
  python core/install_hooks.py          # install
  python core/install_hooks.py --print  # show what would be configured

Exit codes: 0 configured (or printed); 2 not a git checkout.
"""

from __future__ import annotations

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in ("-h", "--help"):
        print((__doc__ or "").splitlines()[0])
        return 0
    repo = os.path.dirname(os.path.abspath(_config.TOOLCHAIN_ROOT))
    if subprocess.run(
        ["git", "rev-parse", "--git-dir"], cwd=repo, capture_output=True, check=False
    ).returncode != 0:
        print("error: not a git checkout", file=sys.stderr)
        return 2
    if args and args[0] == "--print":
        print("core.hooksPath = .githooks")
        hook = os.path.join(repo, ".githooks", "pre-commit")
        try:
            sys.stdout.write("".join(_fsutil.read_text(hook).splitlines(True)[1:8]))
        except (OSError, _errors.ToolError):
            pass
        return 0
    subprocess.call(["git", "config", "core.hooksPath", ".githooks"], cwd=repo)
    for name in ("pre-commit", "pre-push"):
        path = os.path.join(repo, ".githooks", name)
        if os.path.exists(path):
            try:
                os.chmod(path, os.stat(path).st_mode | 0o111)
            except OSError:
                pass
    print("installed: core.hooksPath=.githooks")
    print("  pre-commit -> check_runner.py --mode auto (docs seconds, code p0 ~50s)")
    print("  pre-push   -> check_runner.py --mode auto (tier chosen from the pushed paths)")
    print("bypass: git commit --no-verify / git push --no-verify")
    return 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(_errors.run(main, sys.argv[1:]))
