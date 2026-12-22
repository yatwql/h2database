#!/usr/bin/env python3
"""Post-ingest source-sync stage for refresh and LLM analyze runs.

Refreshes every source-derived artifact outside the `<!-- generated:* -->` blocks
without rewriting human-authored prose:

  1. Retarget drifted source excerpts to their matching source span (never widening
     a declared span; unmatchable excerpts stay untouched and are reported).
  2. Apply unique unambiguous `源：` / `省略：` figure provenance tags (manual `示意：`
     rows and ambiguous figures stay untouched and are reported).
  3. Refresh the auto-generated glossary region (`<!-- auto-glossary:start/end -->`).
  4. Summarize source-dependent checks (`figure_facts`, `content_depth`, `source_refs`)
     with a single actionable list of unresolved items.

Following the toolchain layer boundary, `core` only imports `lib` and invokes
`manuscript/`, `ingest/`, and `audit/` scripts as subprocesses. No book or
repository names are hardcoded here; when a book has no readable source tree,
every write step is skipped cleanly and reported.
"""

from __future__ import annotations

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _fsutil

PY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP_TIMEOUT_S = 120


def _source_root() -> str:
    raw = str((_config.SOURCES or {}).get("src_main") or "").strip()
    if not raw:
        return ""
    try:
        candidate = _config.source_tree("src_main")
    except Exception:
        return ""
    return candidate if os.path.isdir(candidate) else ""


def _chapter_paths() -> list[str]:
    selected: list[str] = []
    seen: set[str] = set()
    for name in _config.chapter_files():
        if name in ("cover.md",):
            continue
        path = _config.manuscript(name)
        if os.path.isfile(path) and path not in seen:
            seen.add(path)
            selected.append(path)
    return selected


def _run_script(script: str, *args: str) -> tuple[int, str]:
    """Run one toolchain script as a subprocess and return (exit_code, combined_output)."""
    script_path = os.path.join(PY_ROOT, script)
    env = os.environ.copy()
    env["BOOK_ROOT"] = _config.current().root
    try:
        proc = subprocess.run(
            [sys.executable, script_path, *args],
            cwd=os.path.dirname(_config.current().root),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=STEP_TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 2, str(exc)
    output = "\n".join(part.strip() for part in (proc.stdout, proc.stderr) if part and part.strip())
    return proc.returncode, output


def _sync_excerpts(paths: list[str], unresolved: list[dict]) -> dict[str, int]:
    retargeted = 0
    stuck = 0
    for path in paths:
        name = _config.manuscript_rel(path)
        rc, output = _run_script("manuscript/excerpt.py", "--repair", path)
        if rc == 0:
            retargeted += output.count("retargeted")
            continue
        stuck += 1
        lines = [row.strip() for row in output.splitlines() if row.strip()]
        detail = lines[0] if lines else f"excerpt repair exited {rc}"
        unresolved.append({"stage": "excerpt", "file": name, "detail": detail})
    return {"retargeted": retargeted, "unresolved": stuck}


def _sync_figures(paths: list[str], unresolved: list[dict]) -> dict[str, object]:
    if not paths:
        return {"ok": True, "files": 0, "summary": "no chapters"}
    rc, output = _run_script("manuscript/figure_provenance.py", "--apply")
    last = output.splitlines()[-1].strip() if output else ""
    if rc != 0:
        unresolved.append(
            {
                "stage": "figure_provenance",
                "file": "(all)",
                "detail": last or f"figure_provenance exited {rc}",
            }
        )
    return {"ok": rc == 0, "files": len(paths), "summary": last}


def _sync_glossary(unresolved: list[dict]) -> dict[str, object]:
    outline_path = _config.state_path("outline.json")
    if not os.path.isfile(outline_path):
        return {"status": "skipped", "reason": "outline.json missing"}
    rc, output = _run_script("ingest/back_glossary.py")
    if rc != 0:
        last = output.splitlines()[-1].strip() if output else f"back_glossary exited {rc}"
        unresolved.append({"stage": "glossary", "file": "back/glossary.md", "detail": last})
        return {"status": "error", "exit_code": rc}
    return {"status": "ok"}


def _run_audit_summary(unresolved: list[dict]) -> dict[str, dict[str, object]]:
    results: dict[str, dict[str, object]] = {}
    for label, script in (
        ("figure_facts", "audit/figure_facts.py"),
        ("content_depth", "audit/content_depth.py"),
        ("source_refs", "audit/source_refs.py"),
    ):
        rc, output = _run_script(script)
        ok = rc == 0
        results[label] = {"ok": ok, "exit_code": rc}
        if not ok:
            lines = [row.strip() for row in output.splitlines() if row.strip()]
            detail = lines[0] if lines else f"{label} exited {rc}; inspect remaining findings"
            unresolved.append({"stage": label, "file": "(audit)", "detail": detail})
    return results


def sync_manuscript() -> dict[str, object]:
    """Run the full source-sync stage on the active book."""
    src_root = _source_root()
    if not src_root:
        return {
            "status": "skipped",
            "reason": "source tree not configured or unavailable",
            "excerpts": {"retargeted": 0, "unresolved": 0},
            "figures": {"ok": True, "files": 0},
            "glossary": {"status": "skipped"},
            "audits": {},
            "unresolved": [],
        }
    paths = _chapter_paths()
    unresolved: list[dict] = []
    excerpts_info = _sync_excerpts(paths, unresolved)
    figures_info = _sync_figures(paths, unresolved)
    glossary_info = _sync_glossary(unresolved)
    audits_info = _run_audit_summary(unresolved)
    return {
        "status": "ok" if not unresolved else "partial",
        "source_root": src_root,
        "chapters": len(paths),
        "excerpts": excerpts_info,
        "figures": figures_info,
        "glossary": glossary_info,
        "audits": audits_info,
        "unresolved": unresolved,
    }


def format_summary(report: dict[str, object]) -> str:
    """Format a concise Chinese summary for CLI/TUI output."""
    status = str(report.get("status") or "skipped")
    if status == "skipped":
        reason = str(report.get("reason") or "无可用源码树")
        return f"源同步：已跳过（{reason}）。"
    excerpts_raw = report.get("excerpts")
    excerpts_info = excerpts_raw if isinstance(excerpts_raw, dict) else {}
    figures_raw = report.get("figures")
    figures_info = figures_raw if isinstance(figures_raw, dict) else {}
    glossary_raw = report.get("glossary")
    glossary_info = glossary_raw if isinstance(glossary_raw, dict) else {}
    audits_raw = report.get("audits")
    audits_info = audits_raw if isinstance(audits_raw, dict) else {}
    unresolved_raw = report.get("unresolved")
    unresolved = unresolved_raw if isinstance(unresolved_raw, list) else []

    audit_parts = []
    for name, info in audits_info.items():
        ok = isinstance(info, dict) and bool(info.get("ok"))
        audit_parts.append(f"{name}={'ok' if ok else 'fail'}")
    lines = [
        (
            f"源同步：{status} · 章节 {report.get('chapters', 0)} · "
            f"摘录重定位 {excerpts_info.get('retargeted', 0)} / 未决 {excerpts_info.get('unresolved', 0)} · "
            f"图源应用 {'ok' if figures_info.get('ok') else 'fail'} · "
            f"术语表 {glossary_info.get('status', 'unknown')}"
        )
    ]
    if audit_parts:
        lines.append("  源依赖核对：" + "、".join(audit_parts))
    if unresolved:
        lines.append(f"  待人工核对项（{len(unresolved)}）：")
        for item in unresolved[:10]:
            stage = item.get("stage", "")
            file_name = item.get("file", "")
            detail = item.get("detail", "")
            lines.append(f"  - [{stage}] {file_name}: {detail}")
        if len(unresolved) > 10:
            lines.append(f"  - 其余 {len(unresolved) - 10} 项请运行 content-check 查看详情")
    return "\n".join(lines)


def main() -> int:
    report = sync_manuscript()
    print(format_summary(report))
    return 0 if report.get("status") in {"ok", "skipped"} else 1


if __name__ == "__main__":
    _fsutil.pin_stdout_utf8()
    raise SystemExit(main())
