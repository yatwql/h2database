#!/usr/bin/env python3
"""Offline seven-dimension proxy score: a deterministic gate before any paid run.

The blind-review rubric scores seven dimensions (cost excluded) on 0-5, converts the
weighted total of 95 to 100 and requires at least 80 plus dimension floors. This module
computes a reproducible offline proxy for the same seven dimensions from readings that
already have owners in the audit layer (consistency violations, source coverage,
quality metrics, placeholders and score components). It is deterministic, calls no
model, and names each reading, weight and threshold in the report.

The paid-rerun gate (`audit/paid_gate.py`) refuses the first LLM run unless all offline
gates and this proxy pass; the report path is explicit so every decision can be
replayed.

Usage:
  python audit/book_proxy.py
  python audit/book_proxy.py --json [--out PATH]

Exit codes: 0 proxy passed, 1 proxy or an offline gate failed, 2 invalid input data.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from audit import book_consistency, book_quality, book_score, placeholders, source_coverage
from lib import _config, _errors
from lib._version import TOOL_VERSION

DIMENSION_LABELS = (
    ("architecture", "架构准确性与系统地图"),
    ("coverage", "组件、数据模型、流程与经典设计覆盖"),
    ("diagrams", "图示与表格解释力"),
    ("traceability", "引用可追溯性"),
    ("depth", "深度与篇幅均衡"),
    ("readability", "可读性与叙事"),
    ("boilerplate", "样板与占位率"),
)

PROXY_KEYS = (
    "overall_min",
    "dimension_min",
    "architecture_min",
    "coverage_min",
    "boilerplate_min",
    "consistency_violations_max",
    "quality_problems_max",
    "placeholders_max",
    "reader_markers_max",
    "coverage_percent_min",
    "book_score_min",
    "weight_architecture",
    "weight_coverage",
    "weight_diagrams",
    "weight_traceability",
    "weight_depth",
    "weight_readability",
    "weight_boilerplate",
)

ARCH_CODES = frozenset(
    {
        "overview-total",
        "dependency-count",
        "package-stat",
        "overview-table",
        "package-table",
        "global-total",
        "chapter-cover",
        "ownership-mismatch",
        "cross-index-owner",
        "fact-claim",
        "unit-public-count",
        "table-order",
    }
)
TRACE_CODES = frozenset(
    {
        "diagram-coordinate-missing",
        "diagram-coordinate-symbol",
        "diagram-anchor-declaration",
        "diagram-edge-unanchored",
        "section-ref",
    }
)
READ_CODES = frozenset(
    {
        "truncated-sentence",
        "half-explanation",
        "boilerplate-prose",
        "self-reference",
        "broken-token-space",
        "unbalanced-delimiter",
        "impossible-exercise",
        "placeholder-dash",
    }
)


def default_report_path() -> str:
    slug = os.path.basename(_config.current().root.rstrip(os.sep)) or "book"
    folder = os.path.join(_config.checkout_root(), "data", "tmp", "proxy")
    return os.path.join(folder, f"{slug}-proxy-report.json")


def _proxy_thresholds() -> dict:
    raw = _config.POLICY.get("proxy")
    if not isinstance(raw, dict):
        raise _errors.ToolError("error: style.json lacks [proxy] thresholds", 2)
    missing = [key for key in PROXY_KEYS if key not in raw]
    if missing:
        raise _errors.ToolError(f"error: style.json [proxy] misses keys: {', '.join(missing)}", 2)
    return {key: float(raw[key]) for key in PROXY_KEYS}


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _ratio_between(value: float, good: float, bad: float) -> float:
    if bad <= good:
        return 1.0 if value <= good else 0.0
    return _clamp((bad - value) / (bad - good))


def _violation_counts(violations: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in violations:
        code = str(item.get("code") or "")
        if code:
            counts[code] = counts.get(code, 0) + 1
    return counts


def _coverage_percent(coverage_report: dict) -> float:
    summary = coverage_report.get("summary") or {}
    total = sum(int(summary.get(key) or 0) for key in ("packages", "units", "apis"))
    missing = sum(
        int(summary.get(key) or 0) for key in ("missing_packages", "missing_units", "missing_apis")
    )
    return round(100.0 * (total - missing) / total, 1) if total else 0.0


def _depth_values(per_file: dict) -> tuple[list[float], list[float]]:
    depth_values: list[float] = []
    keyword_values: list[float] = []
    for row in per_file.values():
        if not isinstance(row, dict):
            continue
        if row.get("mechanism_depth_pct") is not None:
            depth_values.append(float(row["mechanism_depth_pct"]))
        if row.get("mechanism_keyword_coverage") is not None:
            keyword_values.append(float(row["mechanism_keyword_coverage"]))
    return depth_values, keyword_values


def _collect_inputs(cfg, report_path: str) -> dict:
    consistency, consistency_code = book_consistency.build_report()
    quality = book_quality.measure()
    quality_problems = book_quality.failures(quality)
    score_report = book_score.score()
    coverage, coverage_code = source_coverage.build_report()
    placeholder_count = len(placeholders.scan())
    violations = consistency.get("violations") or []
    code_counts = _violation_counts(violations)
    per_file = quality.get("per_file") or {}
    reader_view = quality.get("reader_view")
    reader_markers = int(reader_view.get("count") or 0) if isinstance(reader_view, dict) else 0
    depth_values, keyword_values = _depth_values(per_file)
    return {
        "cfg": cfg,
        "report_path": report_path,
        "consistency": consistency,
        "consistency_code": consistency_code,
        "quality": quality,
        "quality_problems": quality_problems,
        "score_report": score_report,
        "coverage": coverage,
        "coverage_code": coverage_code,
        "placeholder_count": placeholder_count,
        "violations": violations,
        "code_counts": code_counts,
        "per_file": per_file,
        "reader_view": reader_view,
        "reader_markers": reader_markers,
        "coverage_pct": _coverage_percent(coverage),
        "depth_values": depth_values,
        "keyword_values": keyword_values,
        "totals": quality.get("totals") or {},
        "q": _config.POLICY.get("quality") or {},
    }


def _dimension_score(key: str, speed: float, reading: dict, thresholds: dict) -> dict:
    label = dict(DIMENSION_LABELS)[key]
    weight = float(thresholds.get(f"weight_{key}", 0.0))
    threshold = float(thresholds.get(f"{key}_min", thresholds["dimension_min"]))
    score = round(max(0.0, min(5.0, speed)), 2)
    return {
        "key": key,
        "label": label,
        "weight": weight,
        "score": score,
        "max": 5.0,
        "threshold": threshold,
        "passed": score >= threshold,
        "reading": reading,
    }


def _arch_score(code_counts: dict, score_report: dict) -> tuple[float, dict]:
    arch_violations = sum(count for code, count in code_counts.items() if code in ARCH_CODES)
    crossref_errors = len(
        ((score_report.get("components") or {}).get("crossrefs") or {}).get("errors") or []
    )
    score = 5.0 * _clamp(1.0 - (arch_violations + crossref_errors) / 4.0)
    return score, {"arch_violations": arch_violations, "crossref_errors": crossref_errors}


def _coverage_score(inputs: dict) -> tuple[float, dict]:
    depth_values = inputs["depth_values"]
    keyword_values = inputs["keyword_values"]
    metrics = [inputs["coverage_pct"]]
    if depth_values:
        metrics.append(min(depth_values))
    if keyword_values:
        metrics.append(min(keyword_values))
    score = 5.0 * min(metrics) / 100.0
    reading = {
        "coverage_percent": inputs["coverage_pct"],
        "mechanism_depth_percent": min(depth_values) if depth_values else None,
        "mechanism_keyword_percent": min(keyword_values) if keyword_values else None,
    }
    return score, reading


def _diagram_score(inputs: dict) -> tuple[float, dict]:
    totals = inputs["totals"]
    code_counts = inputs["code_counts"]
    diagrams_total = int(totals.get("diagrams") or 0)
    violations = sum(count for code, count in code_counts.items() if code.startswith("diagram-"))
    bare = int(totals.get("bare_diagrams") or 0)
    placeholders_count = inputs["placeholder_count"]
    if diagrams_total == 0:
        score = 0.0
    else:
        penalty = violations + 0.5 * bare + 0.5 * placeholders_count
        score = 5.0 * _clamp(1.0 - penalty / max(1, diagrams_total))
    reading = {
        "diagrams": diagrams_total,
        "diagram_violations": violations,
        "bare_diagrams": bare,
        "placeholders": placeholders_count,
    }
    return score, reading


def _trace_score(inputs: dict) -> tuple[float, dict]:
    code_counts = inputs["code_counts"]
    violations = sum(count for code, count in code_counts.items() if code in TRACE_CODES)
    coord_counts = [int(row.get("coords") or 0) for row in inputs["per_file"].values()]
    min_coords = min(coord_counts) if coord_counts else 0
    raw_target = inputs["q"].get("min_coords_per_chapter")
    coord_target = max(1, int(raw_target)) if raw_target is not None else None
    if not coord_counts:
        score = 0.0
    else:
        coord_ratio = _clamp(min_coords / coord_target) if coord_target else 1.0
        score = 5.0 * (0.5 * coord_ratio + 0.5 * _clamp(1.0 - violations / 3.0))
    reading = {
        "min_coords_per_chapter": min_coords,
        "coord_target": coord_target,
        "reference_violations": violations,
    }
    return score, reading


def _depth_score(inputs: dict) -> tuple[float, dict]:
    quality = inputs["quality"]
    quality_problems = inputs["quality_problems"]
    depth_values = inputs["depth_values"]
    readiness = quality.get("reviewer_readiness") or {}
    readiness_ratio = _clamp(float(readiness.get("score") or 0.0) / 100.0)
    mechanism_ratio = (min(depth_values) / 100.0) if depth_values else 1.0
    balance_ratio = 1.0
    if any(problem.startswith("chapter_length") for problem in quality_problems):
        balance_ratio *= 0.5
    if any(problem.startswith("chapter_growth") for problem in quality_problems):
        balance_ratio *= 0.5
    score = 5.0 * (0.4 * readiness_ratio + 0.4 * mechanism_ratio + 0.2 * balance_ratio)
    reading = {
        "reviewer_readiness": int(readiness.get("score") or 0),
        "mechanism_depth_percent": min(depth_values) if depth_values else None,
        "balance_ratio": balance_ratio,
    }
    return score, reading


def _read_score(inputs: dict) -> tuple[float, dict]:
    totals = inputs["totals"]
    code_counts = inputs["code_counts"]
    prose = _config.STYLE_POLICY.get("prose") or {}
    avg_sentence = float(totals.get("avg_sentence_chars") or 0.0)
    sentence_ratio = _ratio_between(
        avg_sentence,
        float(prose.get("avg_sentence_good", 28)),
        float(prose.get("avg_sentence_bad", 45)),
    )
    duplicate_ratio = float(totals.get("duplicate_ratio") or 0.0)
    duplicate_quality = _ratio_between(
        duplicate_ratio,
        float(prose.get("dup_good", 5)),
        float(prose.get("dup_bad", 20)),
    )
    violations = sum(count for code, count in code_counts.items() if code in READ_CODES)
    score = 5.0 * (
        0.4 * sentence_ratio + 0.3 * duplicate_quality + 0.3 * _clamp(1.0 - violations / 5.0)
    )
    reading = {
        "avg_sentence_chars": avg_sentence,
        "duplicate_ratio": duplicate_ratio,
        "read_violations": violations,
    }
    return score, reading


def _boiler_score(inputs: dict) -> tuple[float, dict]:
    totals = inputs["totals"]
    code_counts = inputs["code_counts"]
    placeholders_count = inputs["placeholder_count"]
    reader_markers = inputs["reader_markers"]
    duplicate_excerpts = int(totals.get("duplicate_excerpts") or 0)
    template_ratio = float(totals.get("template_line_ratio") or 0.0)
    raw_template_limit = inputs["q"].get("max_template_line_ratio")
    template_factor = 1.0
    if raw_template_limit is not None:
        template_factor = _clamp(1.0 - template_ratio / max(0.1, float(raw_template_limit)))
    violations = sum(
        count
        for code, count in code_counts.items()
        if code in ("boilerplate-prose", "self-reference", "empty-item", "half-explanation")
    )
    factors = [
        1.0 if placeholders_count == 0 else _clamp(1.0 - placeholders_count / 3.0),
        1.0 if duplicate_excerpts == 0 else _clamp(1.0 - duplicate_excerpts / 2.0),
        template_factor,
        1.0 if reader_markers == 0 else 0.0,
        _clamp(1.0 - violations / 3.0),
    ]
    score = 5.0 * sum(factors) / len(factors)
    reading = {
        "placeholders": placeholders_count,
        "duplicate_excerpts": duplicate_excerpts,
        "template_line_ratio": template_ratio,
        "reader_markers": reader_markers,
        "boilerplate_violations": violations,
    }
    return score, reading


def _offline_gates(inputs: dict, thresholds: dict) -> dict:
    violations = len(inputs["violations"])
    quality_problems = inputs["quality_problems"]
    coverage = inputs["coverage"]
    score_report = inputs["score_report"]
    score_value = float(score_report.get("score") or 0.0)
    return {
        "book_consistency": {
            "ok": inputs["consistency"].get("status") == "ok"
            and inputs["consistency_code"] == 0
            and violations <= int(thresholds["consistency_violations_max"]),
            "status": inputs["consistency"].get("status"),
            "violations": violations,
            "codes": inputs["code_counts"],
        },
        "book_quality": {
            "ok": len(quality_problems) <= int(thresholds["quality_problems_max"]),
            "problems": quality_problems[:12],
        },
        "source_coverage": {
            "ok": coverage.get("status") == "ok"
            and inputs["coverage_code"] == 0
            and inputs["coverage_pct"] >= float(thresholds["coverage_percent_min"]),
            "status": coverage.get("status"),
            "percent": inputs["coverage_pct"],
            "code": inputs["coverage_code"],
        },
        "book_score": {
            "ok": score_report.get("status") == "ok"
            and score_value >= float(thresholds["book_score_min"]),
            "status": score_report.get("status"),
            "score": score_value,
        },
        "placeholders": {
            "ok": inputs["placeholder_count"] <= int(thresholds["placeholders_max"]),
            "count": inputs["placeholder_count"],
        },
        "reader_view": {
            "ok": isinstance(inputs["reader_view"], dict)
            and inputs["reader_markers"] <= int(thresholds["reader_markers_max"]),
            "available": isinstance(inputs["reader_view"], dict),
            "status": "ok" if isinstance(inputs["reader_view"], dict) else "missing",
            "markers": inputs["reader_markers"],
        },
    }


def _missing_items(
    dimensions: list[dict],
    overall: float,
    offline_gates: dict,
    inputs: dict,
    thresholds: dict,
) -> list[str]:
    missing: list[str] = []
    for item in dimensions:
        if not item["passed"]:
            missing.append(f"dimension {item['key']}: {item['score']} < {item['threshold']}")
    if overall < float(thresholds["overall_min"]):
        missing.append(f"overall proxy score {overall} < {thresholds['overall_min']}")
    for name, gate in offline_gates.items():
        if not gate["ok"]:
            detail = gate.get("problems") or gate.get("codes") or gate.get("status")
            missing.append(f"offline gate {name} failed: {detail}")
    if inputs["coverage_pct"] < float(thresholds["coverage_percent_min"]):
        missing.append(
            f"coverage {inputs['coverage_pct']}% < {thresholds['coverage_percent_min']}%"
        )
    if inputs["placeholder_count"] > int(thresholds["placeholders_max"]):
        missing.append(
            f"placeholders {inputs['placeholder_count']} > {thresholds['placeholders_max']}"
        )
    if not isinstance(inputs["reader_view"], dict):
        missing.append("reader view unavailable: merged document missing")
    elif inputs["reader_markers"] > int(thresholds["reader_markers_max"]):
        missing.append(
            f"reader markers {inputs['reader_markers']} > {thresholds['reader_markers_max']}"
        )
    score_value = float(inputs["score_report"].get("score") or 0.0)
    if score_value < float(thresholds["book_score_min"]):
        missing.append(f"book_score {score_value} < {thresholds['book_score_min']}")
    return missing


def build_report(out_path: str | None = None) -> dict:
    """Compute one deterministic offline proxy report (no LLM, no file writes)."""
    try:
        cfg = _config.current()
    except _config.ConfigError as exc:
        raise _errors.ToolError(f"error: cannot load book config: {exc}", 2) from exc
    report_path = out_path or default_report_path()
    thresholds = _proxy_thresholds()
    inputs = _collect_inputs(cfg, report_path)
    scores_readings = {
        "architecture": _arch_score(inputs["code_counts"], inputs["score_report"]),
        "coverage": _coverage_score(inputs),
        "diagrams": _diagram_score(inputs),
        "traceability": _trace_score(inputs),
        "depth": _depth_score(inputs),
        "readability": _read_score(inputs),
        "boilerplate": _boiler_score(inputs),
    }
    scores = {key: pair[0] for key, pair in scores_readings.items()}
    readings = {key: pair[1] for key, pair in scores_readings.items()}
    dimensions = [
        _dimension_score(key, scores[key], readings[key], thresholds)
        for key, _label in DIMENSION_LABELS
    ]
    weighted = sum(item["weight"] * item["score"] / 5.0 for item in dimensions)
    overall = round(weighted / 95.0 * 100.0, 1)
    offline_gates = _offline_gates(inputs, thresholds)
    missing = _missing_items(dimensions, overall, offline_gates, inputs, thresholds)
    return {
        "status": "ok",
        "generated_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "tool_version": TOOL_VERSION,
        "book": {
            "slug": os.path.basename(cfg.root.rstrip(os.sep)) or "book",
            "root": cfg.root,
        },
        "report_path": report_path,
        "thresholds": thresholds,
        "dimensions": dimensions,
        "overall": {
            "score": overall,
            "max": 100.0,
            "weighted": round(weighted, 2),
            "weighted_max": 95.0,
            "threshold": thresholds["overall_min"],
            "passed": overall >= float(thresholds["overall_min"]),
        },
        "offline_gates": offline_gates,
        "passed": not missing,
        "missing": missing,
        "violation_codes": inputs["code_counts"],
    }


def _print_text(report: dict) -> None:
    print(f"离线七维代理分：{report['overall']['score']:.1f} / 100")
    print(f"报告路径：{report['report_path']}")
    thresholds = report["thresholds"]
    print(
        f"阈值：总分 ≥ {thresholds['overall_min']}，各维 ≥ {thresholds['dimension_min']}，"
        f"架构/覆盖/样板 ≥ {thresholds['architecture_min']}/{thresholds['coverage_min']}/"
        f"{thresholds['boilerplate_min']}，一致性冲突 = 0，质量 problems = 0"
    )
    for item in report["dimensions"]:
        mark = "✓" if item["passed"] else "✗"
        print(
            f"  {mark} {item['label']:<18} {item['score']:.2f}/5 "
            f"(权重 {item['weight']:.0f}, 阈值 {item['threshold']:g})"
        )
    if report["missing"]:
        print("未达标项：")
        for line in report["missing"]:
            print(f"  - {line}")
    else:
        print("✅ 离线代理分与离线门禁全部达标")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        epilog="Exit codes: 0 passed, 1 failed, 2 invalid input data",
    )
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--out", default="", help="report path recorded in the report")
    args = parser.parse_args(argv)
    report = build_report(args.out or None)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        _print_text(report)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
