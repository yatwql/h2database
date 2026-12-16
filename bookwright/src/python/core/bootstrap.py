#!/usr/bin/env python3
"""Create bookwright/.venv and install the toolchain dependencies.

`scripts/bootstrap.sh` / `.ps1` are thin wrappers over this module; it runs on the
system interpreter (`python3` / `python`) before `.venv` exists, so it uses only the
standard library. Optional epubcheck fetching is part of the same plan.

Usage:
  python core/bootstrap.py                     # runtime extras only
  python core/bootstrap.py --dev               # + lint/coverage/typecheck
  python core/bootstrap.py --check             # report state, install nothing
  python core/bootstrap.py --with-epubcheck    # + the EPUB reading-side checker
  python core/bootstrap.py --with-epubcheck --dry-run

`--with-epubcheck` (or `BOOK_EPUBCHECK=1`) fetches the epubcheck jar into
`books/<书标识>/tmp/epubcheck/` and prints the `EPUBCHECK_JAR` export the delivery needs. It is
not the default and never fails the bootstrap: a host without a JVM still builds.

Exit codes: 0 success (or check/plan printed); 2 usage error.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile

SRC_PYTHON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK_DIR = os.path.dirname(os.path.dirname(SRC_PYTHON))
sys.path.insert(0, SRC_PYTHON)

from lib import _config  # noqa: E402

VENV = os.path.join(BOOK_DIR, ".venv")
EPUBCHECK_VERSION = os.environ.get("BOOK_EPUBCHECK_VERSION", "5.1.0")
EPUBCHECK_URL = (
    f"https://github.com/w3c/epubcheck/releases/download/v{EPUBCHECK_VERSION}/"
    f"epubcheck-{EPUBCHECK_VERSION}.zip"
)


def epubcheck_paths() -> tuple[str, str]:
    """The jar lives in the active book's tmp directory: it belongs to that book."""
    folder = os.path.join(_config.tmp_dir(), "epubcheck")
    return folder, os.path.join(folder, "epubcheck.jar")


def venv_python() -> str:
    if os.name == "nt":
        return os.path.join(VENV, "Scripts", "python.exe")
    return os.path.join(VENV, "bin", "python")


def plan(req: str, with_epubcheck: bool) -> list[str]:
    lines = [f"venv   : {VENV}", f"reqs   : {req}"]
    if with_epubcheck:
        _folder, jar = epubcheck_paths()
        lines += [
            f"epubcheck: download {EPUBCHECK_URL}",
            f"epubcheck: unpack epubcheck.jar → {jar}",
            f"epubcheck: export EPUBCHECK_JAR={jar}",
        ]
    else:
        lines.append("epubcheck: not requested (pass --with-epubcheck or BOOK_EPUBCHECK=1)")
    return lines


def report(req: str) -> list[str]:
    python = venv_python()
    if os.path.isfile(python):
        try:
            version = subprocess.check_output([python, "-V"], text=True).strip()
        except (OSError, subprocess.CalledProcessError):
            version = ""
        venv_line = f"venv   : {VENV} ({version})" if version else f"venv   : {VENV}"
    else:
        venv_line = "venv   : missing (run bootstrap.sh)"
    _folder, jar = epubcheck_paths()
    jar_line = (
        f"epubcheck: {jar} (export EPUBCHECK_JAR={jar})"
        if os.path.isfile(jar)
        else "epubcheck: not installed (reading-side gate will skip)"
    )
    return [venv_line, f"reqs   : {req}", jar_line]


def _install_python(req: str) -> int:
    python = os.environ.get("PYTHON") or ("python" if os.name == "nt" else "python3")
    venv_python_path = venv_python()
    if shutil.which("uv"):
        commands = [
            ["uv", "venv", "--allow-existing", VENV],
            ["uv", "pip", "install", "--python", venv_python_path, "-q", "-r", req],
        ]
    else:
        commands = []
        if not os.path.isfile(venv_python_path):
            commands.append([python, "-m", "venv", VENV])
        commands += [
            [venv_python_path, "-m", "pip", "install", "-q", "--upgrade", "pip"],
            [venv_python_path, "-m", "pip", "install", "-q", "-r", req],
        ]
    for command in commands:
        try:
            code = subprocess.call(command)
        except OSError as exc:
            print(f"error: cannot run {command[0]}: {exc}", file=sys.stderr)
            return 2
        if code:
            return code
    print(f"bootstrap: {VENV} ready ({req})")
    return 0


def install_epubcheck() -> None:
    folder, jar = epubcheck_paths()
    marker = os.path.join(folder, ".version")
    if os.path.isfile(jar) and os.path.isfile(marker):
        try:
            with open(marker, encoding="utf-8") as handle:
                if handle.read().strip() == EPUBCHECK_VERSION:
                    print(f"epubcheck: {jar} ({EPUBCHECK_VERSION}) already installed")
                    print(f"epubcheck: next steps — export EPUBCHECK_JAR={jar}")
                    print("epubcheck:             then `make.py deliver` writes dist/epubcheck.json")
                    return
        except OSError:
            pass
    print(f"epubcheck: fetching {EPUBCHECK_URL}")
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as exc:
        print(f"epubcheck: cannot create {folder}: {exc}", file=sys.stderr)
        return
    archive = os.path.join(folder, "epubcheck.zip")
    try:
        urllib.request.urlretrieve(EPUBCHECK_URL, archive)
    except Exception as exc:  # network errors of many shapes; bootstrap never fails
        print(f"epubcheck: download failed ({exc}); the delivery will skip the reading-side gate")
        return
    member = f"epubcheck-{EPUBCHECK_VERSION}/epubcheck.jar"
    try:
        with zipfile.ZipFile(archive) as bundle:
            with bundle.open(member) as source, open(jar, "wb") as target:
                shutil.copyfileobj(source, target)
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        print(f"epubcheck: unpack failed ({exc}); the archive is at {archive}")
        return
    for cleanup in (archive, os.path.join(folder, f"epubcheck-{EPUBCHECK_VERSION}")):
        try:
            if os.path.isdir(cleanup):
                shutil.rmtree(cleanup)
            elif os.path.exists(cleanup):
                os.remove(cleanup)
        except OSError:
            pass
    try:
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write(EPUBCHECK_VERSION + "\n")
    except OSError:
        pass
    print(f"epubcheck: next steps — export EPUBCHECK_JAR={jar}")
    print("epubcheck:             then `make.py deliver` writes dist/epubcheck.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--dev", action="store_true", help="install lint/coverage/typecheck extras")
    parser.add_argument("--check", action="store_true", help="report state, install nothing")
    parser.add_argument("--with-epubcheck", action="store_true", help="also fetch epubcheck")
    parser.add_argument("--dry-run", action="store_true", help="print the plan, do nothing")
    args = parser.parse_args(argv)
    req = os.path.join(BOOK_DIR, "requirements-dev.txt" if args.dev else "requirements.txt")
    with_epubcheck = args.with_epubcheck or os.environ.get("BOOK_EPUBCHECK") == "1"
    if args.dry_run:
        print("\n".join(plan(req, with_epubcheck)))
        return 0
    if args.check:
        print("\n".join(report(req)))
        return 0
    code = _install_python(req)
    if code:
        return code
    if with_epubcheck:
        install_epubcheck()
    return 0


if __name__ == "__main__":  # pragma: no cover - the process entry, not a call path
    sys.exit(main())
