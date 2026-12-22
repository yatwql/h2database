#!/usr/bin/env python3
"""Source freshness check — detect stale source coordinates (`ClassName:lineno`) in documentation.

Scans all bookwright/ch*.md files for source file references, resolves them against
the configured source root, and reports:
  - MISSING: referenced file does not exist in the source tree
  - OFFSET:  class file exists but referenced line number exceeds current file length
  - OK:      reference is valid
  - AMBIGUOUS: class name appears in multiple source packages
  - SYMBOL:   `Class.method(` or `Class.member` whose name the class does not carry
"""

import os as _os
import sys as _sys

# make the shared package importable when the script runs standalone
_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

import argparse
import ast
import difflib
import functools
import json
import os
import re
import sys
from collections import defaultdict
from datetime import date
from typing import NamedTuple

from lib import _baseline, _config, _errors, _fsutil, _mdutil, _sourceclass

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "..", "..", ".."))


def suffixes() -> list[str]:
    """Source suffixes this book declares, read when asked."""
    return _config.source_suffixes()


def package_prefix() -> str:
    """The package prefix the coordinates are written in."""
    return _config.SOURCES.get("package_prefix") or "unknown"


def source_root() -> str:
    """The source tree the references point into."""
    return _config.source_tree("src_main")


def baseline_file() -> str:
    """Known (accepted) symbol drift; refresh with `--update-baseline`."""
    return _baseline.path_for("source_symbol")


def drift_version_notice() -> str:
    """A note when the accepted drift was recorded against another source version.

    Accepted drift is a statement about a specific source tree: after an upstream bump the
    same symbols may exist, may be renamed, or may have moved. The gate still passes — the
    baseline is a review record, not a threshold — but it says out loud that the record
    predates the tree being judged.
    """
    recorded = str(_baseline.load_raw("source_symbol").get("source_version") or "")
    current = str(_config.current().versions().get("source", ""))
    if recorded and current and recorded != current:
        return f"  [note] accepted symbol drift was recorded against {recorded}, tree is {current}"
    return ""


# Scanned files come from book.toml, so a renamed or merged chapter can never
# leave the gate checking a file that does not exist. Appendices are
# prose too: their coordinates and `Class.method(` claims follow the same rules
# instead of waiting for a proofreading pass.
def scanned_chapter_files() -> list[str]:
    """Files the gate reads: every chapter and appendix, from book.toml."""
    return _config.chapter_names(include_cover=False)


# Pattern: ClassName:lineno (also captures start of range ClassName:start-end)
@functools.lru_cache(maxsize=4)
def ref_re(source_suffixes: tuple[str, ...]) -> re.Pattern:
    """`path/Class:12` or `Class:12` references for declared suffixes."""
    suffix = _mdutil.source_suffixes_re(source_suffixes)
    return re.compile(
        r"(?<![A-Za-z0-9_./\\-])"
        r"(?P<path>(?:[A-Za-z0-9_./\\-]*[/\\])?[A-Za-z_]\w*" + suffix + r"):(?P<line>\d+)"
    )


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------
class Reference(NamedTuple):
    """A single source coordinate (`ClassName:lineno`) found in documentation."""

    doc_file: str  # e.g. 'ch1-topic.md'
    doc_line: int  # 1-based line number in the doc file
    class_name: str  # e.g. 'Widget'
    lineno: int  # referenced line number
    source_path: str = ""  # optional root-relative/file path as written in prose


class Resolution(NamedTuple):
    """Resolution status for a single Reference."""

    ref: Reference
    status: str  # 'MISSING' | 'FOUND' | 'AMBIGUOUS'
    paths: list  # list of absolute file paths


class Verification(NamedTuple):
    """Line-number verification result for a resolved Reference."""

    ref: Reference
    status: str  # 'OK' | 'OFFSET' | 'MISSING' | 'ERROR'
    file_path: str | None
    detail: str  # extra description for OFFSET/ERROR


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def get_project_version() -> str:
    """Source version via the book's resolver (manifest or git; empty when absent)."""
    try:
        return str(_config.current().source_version())
    except _config.ConfigError:
        return "unknown"


def _preferred_paths() -> dict:
    """Class name -> source-relative path recorded by the inventory.

    Duplicate stems (e.g. DataType in two packages) resolve to the file the
    manuscript actually cites, instead of the first match on disk.
    """
    path = _config.state_path("source-inventory.json")
    if not os.path.isfile(path):
        return {}
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (OSError, ValueError):
        return {}
    preferred: dict = {}
    for package in (payload.get("packages") or {}).values():
        for unit in package.get("classes") or []:
            rel = unit.get("rel")
            if rel:
                preferred.setdefault(unit["name"], rel)
    return preferred


def _python_class_members(path: str) -> dict[str, set[str]] | None:
    """Class name -> declared members in one Python file, or None when unreadable."""
    try:
        tree = ast.parse(_fsutil.read_text_raw(path))
    except (OSError, SyntaxError, ValueError):
        return None
    classes: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        members: set[str] = set()
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                members.add(item.name)
            elif isinstance(item, (ast.Assign, ast.AnnAssign)):
                targets = item.targets if isinstance(item, ast.Assign) else [item.target]
                for target in targets:
                    for child in ast.walk(target):
                        if isinstance(child, ast.Name):
                            members.add(child.id)
        for item in node.body:
            if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for child in ast.walk(item):
                if not isinstance(child, (ast.Assign, ast.AnnAssign)):
                    continue
                targets = child.targets if isinstance(child, ast.Assign) else [child.target]
                for target in targets:
                    if (
                        isinstance(target, ast.Attribute)
                        and isinstance(target.value, ast.Name)
                        and target.value.id == "self"
                    ):
                        members.add(target.attr)
        classes.setdefault(node.name, set()).update(members)
    return classes


def _python_member_index(
    path: str, cache: dict[str, dict[str, set[str]] | None]
) -> dict[str, set[str]] | None:
    if not path.endswith(".py"):
        return None
    if path not in cache:
        cache[path] = _python_class_members(path)
    return cache[path]


JAVA_COMMENT_RE = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)
JAVA_RECORD_RE = r"\brecord\s+%s\s*(?:<[^>{}]*>)?\s*\(([^)]*)\)"


def _java_implicit_members(path: str, class_name: str, cache: dict[str, set[str]]) -> set[str]:
    """Members a Java source file does not declare because the language implies them.

    An enum carries the static `values()` and `valueOf(String)` methods automatically,
    and a record carries one accessor per component. They are valid source members even
    though no line in the file declares them; absent anything else in the class, a claim
    to one must not be reported as stale.
    """
    key = f"{path}::{class_name}"
    if key in cache:
        return cache[key]
    implicit: set[str] = set()
    if path.endswith(".java"):
        try:
            with open(path, encoding="utf-8") as fh:
                code = JAVA_COMMENT_RE.sub("", fh.read())
        except OSError:
            code = ""
        if re.search(rf"\benum\s+{re.escape(class_name)}\b", code):
            implicit.update({"values", "valueOf"})
        record = re.search(JAVA_RECORD_RE % re.escape(class_name), code, re.S)
        if record:
            for component in record.group(1).split(","):
                words = re.findall(r"[A-Za-z_]\w*", component)
                if words:
                    implicit.add(words[-1])
    cache[key] = implicit
    return implicit


def build_class_index(source_dir: str | None = None) -> dict:
    """Map file stem and Python class name -> absolute paths, preferred file first."""
    index: dict = defaultdict(list)
    root_dir = source_dir or source_root()
    if not os.path.isdir(root_dir):
        return index
    preferred = _preferred_paths()
    for root, dirs, files in os.walk(root_dir):
        dirs[:] = sorted(d for d in dirs if not _sourceclass.is_artifact_dir(d))
        for f in files:
            if f.endswith(tuple(suffixes())):
                path = os.path.join(root, f)
                index[os.path.splitext(f)[0]].append(path)
                if f.endswith(".py"):
                    for class_name in _python_class_members(path) or {}:
                        if path not in index[class_name]:
                            index[class_name].append(path)
    for name, paths in index.items():
        paths.sort()
        rel = preferred.get(name)
        if rel:
            paths.sort(key=lambda item: (0 if item.endswith(rel) else 1, item))
    return index


def extract_references(chapter_files: list[str] | None = None, docs_dir: str | None = None) -> list:
    """Parse all chapter files for source coordinates outside code fences."""
    refs: list = []
    for ch_name in chapter_files or scanned_chapter_files():
        ch_path = os.path.join(docs_dir or _config.MANUSCRIPT_DIR, ch_name)
        if not os.path.exists(ch_path):
            print(f"  [WARN] Chapter file not found: {ch_name}", file=sys.stderr)
            continue
        lines = _fsutil.read_lines(ch_path)

        in_fence = _mdutil.fence_mask(lines)
        for i, line in enumerate(lines, 1):
            # Content inside a fence is code, not a reference the reader can follow
            if in_fence[i - 1]:
                continue

            # Extract all references on this line
            for m in ref_re(tuple(suffixes())).finditer(line):
                written = m.group("path").replace("\\", "/")
                stem = os.path.splitext(os.path.basename(written))[0]
                refs.append(
                    Reference(
                        doc_file=ch_name,
                        doc_line=i,
                        class_name=stem,
                        lineno=int(m.group("line")),
                        source_path=written,
                    )
                )
    return refs


# Pattern: ClassName.method( — a symbol-level claim about the source tree.


class SymbolClaim(NamedTuple):
    """A ``Class.method(`` reference found in documentation."""

    doc_file: str
    doc_line: int
    class_name: str
    method: str


# ---------------------------------------------------------------------------
# Symbol-level claims
# ---------------------------------------------------------------------------
def extract_symbol_claims(
    chapter_files: list[str] | None = None, docs_dir: str | None = None
) -> list:
    """Collect ClassName.method( claims from chapter prose (outside fences)."""
    claims: list = []
    for ch_name in chapter_files or scanned_chapter_files():
        ch_path = os.path.join(docs_dir or _config.MANUSCRIPT_DIR, ch_name)
        if not os.path.exists(ch_path):
            continue
        lines = _fsutil.read_lines(ch_path)
        in_fence = _mdutil.fence_mask(lines)
        for i, line in enumerate(lines, 1):
            if in_fence[i - 1]:
                continue
            for m in _mdutil.SYMBOL_RE.finditer(line):
                claims.append(SymbolClaim(ch_name, i, m.group(1), m.group(2)))
    return claims


MEMBER_RE = re.compile(r"`([A-Z]\w{2,})\.((?!java\b)[A-Za-z_]\w{1,})`")


class MemberClaim(NamedTuple):
    """`Class.member` written without parentheses: a field or a constant."""

    doc_file: str
    line: int
    class_name: str
    member: str


def extract_member_claims(
    chapter_files: list[str] | None = None, docs_dir: str | None = None
) -> list:
    """Collect `Class.member` references that are not calls (fields, constants)."""
    claims: list = []
    for ch_name in chapter_files or scanned_chapter_files():
        ch_path = os.path.join(docs_dir or _config.MANUSCRIPT_DIR, ch_name)
        if not os.path.exists(ch_path):
            continue
        lines = _fsutil.read_lines(ch_path)
        in_fence = _mdutil.fence_mask(lines)
        for i, line in enumerate(lines, 1):
            if in_fence[i - 1]:
                continue
            skip_extensions = {
                "." + str(suffix).lstrip(".") for suffix in suffixes() if str(suffix).strip()
            }
            for m in MEMBER_RE.finditer(line):
                if "." + m.group(2) in skip_extensions:
                    continue  # `Class.py` is a file name, not a member
                claims.append(MemberClaim(ch_name, i, m.group(1), m.group(2)))
    return claims


def verify_member_claims(claims: list, class_index: dict) -> list:
    """Return member claims absent from the resolved class.

    Python files are judged against the class's declared members from the AST, so a
    same-named member of another class in the same file cannot satisfy the claim.
    Other languages keep the file-level symbol check, plus the members the language
    implies (Java enum constants' `values`/`valueOf`, record accessors).
    """
    broken: list = []
    py_cache: dict[str, dict[str, set[str]] | None] = {}
    bodies: dict[str, str] = {}
    implicit_cache: dict[str, set[str]] = {}
    for claim in claims:
        paths = class_index.get(claim.class_name)
        if not paths or len(paths) != 1:
            continue  # JDK or ambiguous class: not this book's claim to make
        path = paths[0]
        classes = _python_member_index(path, py_cache)
        if classes is not None and claim.class_name in classes:
            if claim.member not in classes[claim.class_name]:
                broken.append((claim, format_rel_path(path)))
            continue
        if claim.member in _java_implicit_members(path, claim.class_name, implicit_cache):
            continue
        if path not in bodies:
            try:
                with open(path, encoding="utf-8") as fh:
                    bodies[path] = fh.read()
            except OSError:
                bodies[path] = ""
        body = bodies[path]
        if body and not re.search(rf"\b{re.escape(claim.member)}\b", body):
            broken.append((claim, format_rel_path(path)))
    return broken


def verify_symbol_claims(claims: list, class_index: dict) -> list:
    """Return claims whose method does not exist in the resolved class."""
    broken: list = []
    cache: dict = {}
    py_cache: dict[str, dict[str, set[str]] | None] = {}
    implicit_cache: dict[str, set[str]] = {}
    for claim in claims:
        paths = class_index.get(claim.class_name)
        if not paths or len(paths) != 1:
            continue  # unknown or ambiguous class: skipped, not an error
        path = paths[0]
        classes = _python_member_index(path, py_cache)
        if classes is not None and claim.class_name in classes:
            if claim.method not in classes[claim.class_name]:
                broken.append((claim, format_rel_path(path)))
            continue
        if claim.method in _java_implicit_members(path, claim.class_name, implicit_cache):
            continue
        if path not in cache:
            try:
                with open(path, encoding="utf-8") as fh:
                    cache[path] = fh.read()
            except OSError:
                cache[path] = ""
        body = cache[path]
        # Declaration, call or javadoc mention of the method all count; require a
        # complete identifier so `optimize` is not satisfied by `optimizeInList`.
        if body and not re.search(rf"\b{re.escape(claim.method)}\b", body):
            broken.append((claim, format_rel_path(path)))
    return broken


# ---------------------------------------------------------------------------
# Resolution
# ---------------------------------------------------------------------------
def _root_relative(path: str) -> str:
    try:
        return os.path.relpath(path, source_root()).replace("\\", "/")
    except ValueError:
        return path.replace("\\", "/")


def resolve_references(refs: list, class_index: dict) -> list:
    """Resolve exact root-relative paths first, then unique path-suffix/class names."""
    resolved: list = []
    root = source_root()
    for r in refs:
        candidates = class_index.get(r.class_name, [])
        written = (r.source_path or "").strip().lstrip("./").replace("\\", "/")
        if written:
            exact = written if os.path.isabs(written) else os.path.join(root, written)
            if os.path.isfile(exact):
                resolved.append(Resolution(r, "FOUND", [exact]))
                continue
            matches = [
                path
                for path in candidates
                if _root_relative(path) == written or _root_relative(path).endswith("/" + written)
            ]
            if len(matches) == 1:
                resolved.append(Resolution(r, "FOUND", matches))
            elif len(matches) > 1:
                resolved.append(Resolution(r, "AMBIGUOUS", matches))
            else:
                resolved.append(Resolution(r, "MISSING", []))
            continue
        if not candidates:
            resolved.append(Resolution(r, "MISSING", []))
        elif len(candidates) == 1:
            resolved.append(Resolution(r, "FOUND", candidates))
        else:
            resolved.append(Resolution(r, "AMBIGUOUS", candidates))
    return resolved


# ---------------------------------------------------------------------------
# Line-number verification
# ---------------------------------------------------------------------------
def _count_file_lines(path: str) -> int:
    """Line count of a source file (OSError propagates to the caller)."""
    try:
        with open(path, encoding="utf-8") as fh:
            return sum(1 for _ in fh)
    except OSError as exc:
        exc.add_note(f"while reading {path}")
        raise


def verify_line_numbers(resolved: list) -> list:
    """Check each resolved reference's line number against the source file."""
    results: list = []
    for res in resolved:
        r = res.ref
        if res.status == "MISSING":
            results.append(Verification(r, "MISSING", None, ""))
            continue

        file_path = res.paths[0]  # inventory-preferred / first path
        if len(res.paths) > 1:
            for candidate in res.paths:
                try:
                    if _count_file_lines(candidate) >= r.lineno:
                        file_path = candidate
                        break
                except OSError:
                    continue
        try:
            with open(file_path, encoding="utf-8") as fh:
                file_lines = fh.readlines()
            total = len(file_lines)
            if r.lineno > total:
                offset = total - r.lineno
                detail = f"file has {total} lines, offset {offset}"
                results.append(Verification(r, "OFFSET", file_path, detail))
            else:
                results.append(Verification(r, "OK", file_path, ""))
        except OSError as e:
            results.append(Verification(r, "ERROR", file_path, str(e)))
    return results


# ---------------------------------------------------------------------------
# Drift baseline (keeps upstream renames from breaking the gate every run)
# ---------------------------------------------------------------------------
def _claim_member(claim) -> str:
    """The symbol a symbol or member claim names (`method` vs `member`)."""
    return str(getattr(claim, "method", getattr(claim, "member", "")))


def _claim_line(claim) -> int:
    """The manuscript line a claim sits on (`doc_line` vs `line`)."""
    return int(getattr(claim, "doc_line", getattr(claim, "line", 0)))


def _claim_key(doc_file: str, class_name: str, method: str) -> str:
    return f"{doc_file}::{class_name}::{method}"


def load_baseline(path: str | None = None) -> dict:
    """Return the accepted-drift baseline (empty skeleton when absent)."""
    data = dict(_baseline.load_at(path or baseline_file()))
    data.setdefault("accepted", [])
    data.setdefault("ambiguous", [])
    data.setdefault("source_version", "")
    return data


def save_baseline(broken: list, source_version: str, path: str | None = None) -> None:
    """Record the current drift as accepted, preserving accepted ambiguity entries."""
    target = path or baseline_file()
    previous = _baseline.load_at(target)
    payload = {
        "source_version": source_version,
        "accepted": sorted(
            {_claim_key(c.doc_file, c.class_name, _claim_member(c)) for c, _rel in broken}
        ),
    }
    if previous.get("ambiguous"):
        payload["ambiguous"] = sorted(set(previous.get("ambiguous") or []))
    _baseline.save_at(
        target,
        payload,
        note="Accepted symbol drift. Refresh after an upstream update.",
        gate="source_symbol",
        keyed_by="manuscript-path::class::method",
    )


def split_drift(broken: list, baseline: dict) -> tuple[list, list]:
    """Split broken claims into (new_drift, known_drift)."""
    accepted = set(baseline.get("accepted", []))
    new, known = [], []
    for claim, rel in broken:
        key = _claim_key(claim.doc_file, claim.class_name, _claim_member(claim))
        (known if key in accepted else new).append((claim, rel))
    return new, known


def suggest_renames(claim, class_index: dict) -> list[str]:
    """Nearest method names in the class file — a rename hint after a bump."""
    paths = class_index.get(claim.class_name) or []
    if len(paths) != 1:
        return []
    try:
        body = _fsutil.read_text_raw(paths[0])
    except OSError:
        return []
    names = set(re.findall(r"\b(\w+)\s*\(", body))
    return difflib.get_close_matches(_claim_member(claim), sorted(names), n=3, cutoff=0.5)


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------
def format_rel_path(path: str) -> str:
    """Convert an absolute file path to its source-root relative form."""
    return os.path.relpath(path, source_root()).replace("\\", "/")


def _ref_label(v) -> str:
    """A reference's short label with this book's suffix, never a fixed `.java`."""
    own = tuple(suffixes())
    suffix = own[0] if len(own) == 1 else ""
    return f"{v.ref.class_name}{suffix}:{v.ref.lineno}"


def _print_missing(missing: list) -> None:
    if not missing:
        return
    print("MISSING references (file not found):")
    for v in missing:
        print(f"  {v.ref.doc_file}:{v.ref.doc_line} -- {_ref_label(v)}")
    print()


def _print_offset(offset: list) -> None:
    if not offset:
        return
    print("OFFSET references (line beyond file end):")
    for v in offset:
        print(f"  {v.ref.doc_file}:{v.ref.doc_line} -- {_ref_label(v)} ({v.detail})")
    print()


def _print_ambiguous(results: list, class_index: dict) -> None:
    ambiguous_names = {
        r.ref.class_name
        for r in results
        if r.ref.class_name in class_index and len(class_index[r.ref.class_name]) > 1
    }
    if not ambiguous_names:
        return
    print("AMBIGUOUS class names (advisory -- first file used for check):")
    for name in sorted(ambiguous_names):
        paths = class_index[name]
        own = tuple(suffixes())
        label = f"{name}{own[0] if len(own) == 1 else ''}"
        print(f"  {label} -> {len(paths)} locations:")
        for path in paths:
            print(f"    {format_rel_path(path)}")
    print()


def _print_errors(errors: list) -> None:
    if not errors:
        return
    print("ERROR references (file read error):")
    for v in errors:
        print(f"  {v.ref.doc_file}:{v.ref.doc_line} -- {_ref_label(v)} ({v.detail})")
    print()


def _print_summary(results: list, counts: dict[str, int]) -> None:
    total = counts["total"]
    valid = counts["valid"]
    issues = total - valid
    print("====== Summary ======")
    print(f"Total references: {total}")
    if total > 0:
        print(f"Valid: {valid} ({(valid / total) * 100:.1f}%)")
        print(f"Issues: {issues} ({(issues / total) * 100:.1f}%)")


def print_report(results: list, class_index: dict, source_version: str | None = None) -> None:
    """Print the formatted freshness report."""
    source_version = source_version or get_project_version()
    today = date.today().isoformat()

    ok = [r for r in results if r.status == "OK"]
    offset = [r for r in results if r.status == "OFFSET"]
    missing = [r for r in results if r.status == "MISSING"]
    errors = [r for r in results if r.status == "ERROR"]

    print("====== Source Freshness Report ======")
    print(f"Generated: {today}")
    print(f"Source base: {source_version}")
    print()

    _print_missing(missing)
    _print_offset(offset)
    _print_ambiguous(results, class_index)
    _print_errors(errors)

    print(f"OK references: {len(ok)}")
    print(f"OFFSET references: {len(offset)}")
    print(f"MISSING references: {len(missing)}")
    if errors:
        print(f"ERROR references: {len(errors)}")
    print()

    _print_summary(results, {"total": len(results), "valid": len(ok)})


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--update-baseline", action="store_true", help="record current symbol drift as accepted"
    )
    parser.add_argument(
        "--prune", action="store_true", help="drop accepted entries that now resolve"
    )
    parser.add_argument("--json", action="store_true", help="machine-readable summary")
    parser.add_argument(
        "--suggest",
        action="store_true",
        help="print nearest-method rename hints for drifted claims",
    )
    parser.add_argument(
        "--strict-symbols",
        action="store_true",
        help="treat known (baselined) drift as a failure too",
    )
    parser.add_argument(
        "--failure-level",
        choices=("advisory", "normal", "strict"),
        default=None,
        help="advisory never fails; normal fails missing/offset/new drift; strict also ambiguous/known",
    )
    parser.add_argument("--baseline", metavar="PATH", help="alternate drift baseline file")
    return parser.parse_args(argv)


def _index_or_skip():
    """The class index, or None when the book has no source tree to read."""
    print(f"Building class index from the configured source tree: {source_root()}")
    class_index = build_class_index()
    if not class_index:
        print(
            f"  [skip] source tree not found at {source_root()}; "
            f"set [sources].src_main in data/config/base.json",
            file=sys.stderr,
        )
        return None
    print(f"Indexed {len(class_index)} unique class names")
    print()
    return class_index


def _scan(class_index):
    """Reference checks that do not depend on the drift baseline."""
    print("Extracting references from chapter files...")
    refs = extract_references()
    print(f"Found {len(refs)} references (outside code fences)")
    print()

    print("Resolving references to source files...")
    resolved = resolve_references(refs, class_index)
    print(
        f"Resolved: {sum(1 for r in resolved if r.status == 'FOUND')} found, "
        f"{sum(1 for r in resolved if r.status == 'AMBIGUOUS')} ambiguous, "
        f"{sum(1 for r in resolved if r.status == 'MISSING')} missing"
    )
    print()

    print("Verifying line numbers...")
    results = verify_line_numbers(resolved)

    print("Verifying Class.method claims against the source tree...")
    claims = verify_symbol_claims(extract_symbol_claims(), class_index)
    claims += verify_member_claims(extract_member_claims(), class_index)
    return results, claims, resolved


def _prune(baseline_path: str, claims, version: str) -> int:
    """Drop accepted entries that resolve again; the rest stay."""
    accepted = set(load_baseline(baseline_path).get("accepted", []))
    kept = [
        (claim, rel)
        for claim, rel in claims
        if _claim_key(claim.doc_file, claim.class_name, _claim_member(claim)) in accepted
    ]
    dropped = len(accepted) - len(kept)
    save_baseline(kept, version, baseline_path)
    print(f"  baseline pruned: {dropped} resolved entr(ies) removed, {len(kept)} kept")
    return 0


def _record_baseline(baseline_path: str, claims, version: str) -> int:
    save_baseline(claims, version, baseline_path)
    print(
        f"  baseline updated: {len(claims)} accepted claim(s) "
        f"-> {os.path.relpath(baseline_file(), REPO_ROOT)}"
    )
    return 0


def _print_drift(claims, new_drift, known_drift, args, class_index) -> None:
    if not claims:
        return
    print(
        f"  {len(claims)} symbol claim(s) not found in source: "
        f"{len(new_drift)} new, {len(known_drift)} known"
    )
    for claim, rel in new_drift[:20]:
        print(
            f"    NEW  {claim.doc_file}:{_claim_line(claim)}  "
            f"{claim.class_name}.{_claim_member(claim)}(  -> {rel}"
        )
        if args.suggest:
            hints = suggest_renames(claim, class_index)
            print(f"         maybe: {', '.join(hints) or '(no close match)'}")
    for claim, _rel in known_drift[:5]:
        print(
            f"    known {claim.doc_file}:{_claim_line(claim)}  "
            f"{claim.class_name}.{_claim_member(claim)}("
        )
    if known_drift:
        print("    (refresh baseline: --update-baseline)")


def _json_summary(
    results,
    new_drift,
    known_drift,
    ambiguous_total: int,
    ambiguous_new: list,
    failures: int,
    level: str,
) -> int:
    print(
        json.dumps(
            {
                "references": len(results),
                "ok": sum(1 for r in results if r.status == "OK"),
                "offset": sum(1 for r in results if r.status == "OFFSET"),
                "missing": sum(1 for r in results if r.status == "MISSING"),
                "ambiguous": ambiguous_total,
                "ambiguous_new": len(ambiguous_new),
                "ambiguous_names": ambiguous_new,
                "symbol_new": len(new_drift),
                "symbol_known": len(known_drift),
                "symbol_version_notice": drift_version_notice(),
                "failure_level": level,
                "failures": failures,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 1 if failures else 0


def report_notice(as_json: bool) -> None:
    """Say the drift-version notice in human mode; the JSON summary carries it too."""
    notice = "" if as_json else drift_version_notice()
    if notice:
        print(notice)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    baseline_path = args.baseline or baseline_file()
    version = get_project_version()
    try:
        class_index = _index_or_skip()
        if class_index is None:
            return 0
        results, claims, resolved = _scan(class_index)
        baseline = load_baseline(baseline_path)
        new_drift, known_drift = split_drift(claims, baseline)

        if args.prune:
            return _prune(baseline_path, claims, version)
        if args.update_baseline:
            return _record_baseline(baseline_path, claims, version)
        level = args.failure_level
        if level is None:
            level = "strict" if args.strict_symbols else "normal"
        accepted_ambiguous = set(baseline.get("ambiguous") or [])
        ambiguous_refs = [
            resolution.ref.class_name for resolution in resolved if resolution.status == "AMBIGUOUS"
        ]
        ambiguous_new = sorted({name for name in ambiguous_refs if name not in accepted_ambiguous})
        _print_drift(claims, new_drift, known_drift, args, class_index)
        report_notice(args.json)

        missing = sum(1 for r in results if r.status == "MISSING")
        offset = sum(1 for r in results if r.status == "OFFSET")
        if level == "advisory":
            failures = 0
        else:
            failures = missing + offset + len(new_drift)
            if level == "strict":
                failures += len(known_drift) + len(ambiguous_new)
        if args.json:
            return _json_summary(
                results, new_drift, known_drift, len(ambiguous_refs), ambiguous_new, failures, level
            )
        print()
        print()
        print_report(results, class_index)
        if failures:
            print(
                f"Source references: {failures} failing item(s) "
                f"(failure level: {level}; run with --suggest for rename hints)"
            )
            return 1
        return 0
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main))
