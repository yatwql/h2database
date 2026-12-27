#!/usr/bin/env python3
"""Validate data/config/style.json before it can silently misconfigure the book.

Checks
  KEYS      only known top-level sections (a typo would otherwise be ignored)
  SHAPE     required keys present with the right types
  RANGE     thresholds are sane (min < max, ratios 0-100, positive budgets)
  COPIES    a reader's fallback number equals the number the configuration declares

Exit 1 on any finding.

Usage:
  python style_schema.py
  python style_schema.py --json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil

KNOWN_TEMPLATES = {
    "map_intro",
    "types_intro",
    "types_intro_single",
    "api_intro",
    "path_intro",
    "architecture_intro",
    "flow_intro",
    "data_model_intro",
    "overview_intro",
    "overview_architecture_intro",
    "overview_data_model_intro",
    "overview_flow_intro",
    "flows_intro",
    "tradeoffs_intro",
    "mechanism_overview_intro",
    "deep_dive",
    # the shapes a generated chapter's lead carries: goals, the listing lead-in, terms
    "goals_package",
    "goals_type",
    "fence_lead",
    "terms_intro",
    # whole paragraphs the book keeps as tokens: the tool credit, the disclaimer
    "tokens",
    "term_line",
    # numbered subheadings and excerpt lead inside mechanism narrative sections
    "narrative_overview_subhead",
    "narrative_flow_subhead",
    "narrative_flow_evidence_subhead",
    "narrative_tradeoff_subhead",
    "narrative_design_evidence_subhead",
    "narrative_tradeoff_points_subhead",
    "narrative_design_subhead",
    "narrative_types_subhead",
    "narrative_paths_subhead",
    "narrative_constraints_subhead",
    "narrative_excerpt_subhead",
    "narrative_excerpt_lead",
    "chapter_title_unit",
    "chapter_title_unit_pair",
    "chapter_title_unit_plain",
    "chapter_title_package",
    "chapter_title_package_plain",
    "diagram_bridge_lead",
    "diagram_layers_title",
    "diagram_layers_caption",
    "diagram_structure_title",
    "diagram_structure_caption",
    "diagram_flow_title",
    "diagram_flow_caption",
    "support_group",
}
KNOWN_TOP = {
    "_note",
    "captions",
    "claims",
    "diagrams",
    "evidence",
    "clusters",
    "quality",
    "prose",
    "style_rules",
    "content_depth",
    "comprehension",
    "generation",
    "limits",
    "thresholds",
    "repetition",
    "figures",
    "proxy",
}
REQUIRED = {
    "repetition": ("max_same_shape",),
    "figures": ("source_max_gap",),
    "captions": ("leading_verbs", "vague_trailing", "presets"),
    "clusters": ("min_figures", "window_lines"),
    "quality": (
        "min_coords_per_chapter",
        "min_chapter_lines",
        "max_chapter_lines",
        "max_table_rows",
        "min_figures_per_section",
    ),
    "claims": ("markers",),
    "evidence": (
        "min_coords_per_1000_chars",
        "min_symbols_per_1000_chars",
        "min_paragraph_coverage_pct",
    ),
    "prose": ("avg_sentence_good", "avg_sentence_bad", "min_composite"),
    "generation": ("exercises_per_chapter", "checklist_items"),
    "limits": ("sources", "tests", "docs"),
}


def load() -> dict:
    path = _config.config_path("style.json")
    try:
        return json.loads(_fsutil.read_text(path))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"error: cannot read {path}: {exc}") from exc


def validate(style: dict) -> list[str]:
    """Everything wrong with one style.json, one group of checks at a time."""
    problems: list[str] = []
    problems += _check_top_level(style)
    problems += _check_captions(style)
    problems += _check_quality(style)
    problems += _check_prose(style)
    problems += _check_rules_and_depth(style)
    problems += _check_templates(style)
    problems += _check_limits(style)
    problems += _check_threshold_fallbacks(style)
    return problems


def _check_top_level(style: dict) -> list[str]:
    """Unknown keys and missing required sections."""
    problems: list[str] = []
    unknown = set(style) - KNOWN_TOP
    if unknown:
        problems.append(f"unknown top-level keys: {sorted(unknown)}")
    for section, keys in REQUIRED.items():
        payload = style.get(section)
        if not isinstance(payload, dict):
            problems.append(f"[{section}] missing or not an object")
            continue
        for key in keys:
            if key not in payload:
                problems.append(f"[{section}].{key} missing")

    return problems


def _check_captions(style: dict) -> list[str]:
    """The three caption presets and their ranges."""
    problems: list[str] = []
    presets = (style.get("captions") or {}).get("presets") or {}
    for name in ("strict", "normal", "loose"):
        preset = presets.get(name)
        if not isinstance(preset, dict):
            problems.append(f"[captions.presets].{name} missing")
            continue
        low, high = preset.get("min_chars"), preset.get("max_chars")
        if not isinstance(low, int) or not isinstance(high, int) or low >= high:
            problems.append(f"[captions.presets].{name}: min_chars must be < max_chars")
        if not isinstance(preset.get("fail_at"), int) or preset["fail_at"] < 0:
            problems.append(f"[captions.presets].{name}: fail_at must be >= 0")

    return problems


def _check_quality(style: dict) -> list[str]:
    """Chapter length and duplicate-ratio bounds."""
    problems: list[str] = []
    quality = style.get("quality") or {}
    if (
        isinstance(quality.get("min_chapter_lines"), int)
        and isinstance(quality.get("max_chapter_lines"), int)
        and quality["min_chapter_lines"] >= quality["max_chapter_lines"]
    ):
        problems.append("[quality]: min_chapter_lines must be < max_chapter_lines")
    # `max_duplicate_ratio` used to live here; the duplicate-sentence ceiling is
    # `prose.dup_bad` alone, so there is no second number left to validate.
    # One floor for exercises: the skeleton generator must not promise fewer than the
    # gates judge, and the gates must not each carry their own copy of the number.
    made = (style.get("generation") or {}).get("exercises_per_chapter")
    floor = (style.get("thresholds") or {}).get("exercises_min_per_chapter")
    if isinstance(made, int) and isinstance(floor, int) and made < floor:
        problems.append(
            f"[generation].exercises_per_chapter ({made}) is below "
            f"[thresholds].exercises_min_per_chapter ({floor})"
        )

    return problems


def _check_prose(style: dict) -> list[str]:
    """Prose targets and the per-section overrides."""
    problems: list[str] = []
    prose = style.get("prose") or {}
    for good, bad in (
        ("avg_sentence_good", "avg_sentence_bad"),
        ("dup_good", "dup_bad"),
        ("bullet_good", "bullet_bad"),
    ):
        if good in prose and bad in prose and prose[good] > prose[bad]:
            problems.append(f"[prose].{good} must be <= {bad}")
    sections_cfg = prose.get("sections")
    # `caption` used to sit here with a `max_chars` nobody read: the caption budget is
    # `captions.presets`, so a second number under `sections` only looked authoritative.
    if not isinstance(sections_cfg, dict) or set(sections_cfg) != {"body", "exercise"}:
        problems.append("[prose].sections must define body/exercise")
    else:
        body = sections_cfg.get("body") or {}
        if body.get("avg_sentence_good", 0) > body.get("avg_sentence_bad", 0):
            problems.append("[prose.sections.body] good must be <= bad")
        exercise = sections_cfg.get("exercise") or {}
        if not isinstance(exercise.get("min_items"), int) or exercise["min_items"] < 1:
            problems.append("[prose.sections.exercise].min_items must be >= 1")
    composite = prose.get("min_composite")
    if not isinstance(composite, (int, float)) or not 0 < composite <= 100:
        problems.append("[prose].min_composite must be within (0, 100]")

    return problems


def _check_rules_and_depth(style: dict) -> list[str]:
    """Style rules and the content-depth floors."""
    problems: list[str] = []
    rules = style.get("style_rules")
    if not isinstance(rules, dict):
        problems.append("[style_rules] missing or not an object")
    else:
        terminology = rules.get("terminology")
        if terminology and not all(isinstance(g, list) and len(g) > 1 for g in terminology):
            problems.append("[style_rules].terminology must be a list of synonym groups")
        if not isinstance(rules.get("banned_link_text", []), list):
            problems.append("[style_rules].banned_link_text must be a list")
        if not isinstance((rules.get("heading") or {}), dict):
            problems.append("[style_rules].heading must be an object")

    depth = style.get("content_depth")
    if not isinstance(depth, dict):
        problems.append("[content_depth] missing or not an object")
    else:
        if not isinstance(depth.get("glossary_min_uses"), int) or depth["glossary_min_uses"] < 1:
            problems.append("[content_depth].glossary_min_uses must be >= 1")
        if not isinstance(depth.get("glossary_ignore", []), list):
            problems.append("[content_depth].glossary_ignore must be a list")
        if not isinstance(depth.get("excerpt_lines", 1), int):
            problems.append("[content_depth].excerpt_lines must be an int")

    return problems


def _check_templates(style: dict) -> list[str]:
    """The prose templates, which live outside style.json."""
    problems: list[str] = []
    templates = _config.templates()
    unknown_templates = set(templates) - KNOWN_TEMPLATES
    if unknown_templates:
        problems.append(f"templates: unknown keys {sorted(unknown_templates)}")
    tokens = templates.get("tokens")
    if tokens is not None and not isinstance(tokens, dict):
        problems.append("templates.tokens must be a table of name -> paragraph")
    problems += _template_problems(
        templates,
        ("map_intro", "types_intro", "api_intro", "path_intro"),
        required=True,
    )
    problems += _template_problems(
        templates,
        ("architecture_intro", "flow_intro", "data_model_intro"),
        required=False,
    )
    problems += _template_problems(
        templates,
        (
            "overview_intro",
            "overview_architecture_intro",
            "overview_data_model_intro",
            "overview_flow_intro",
            "flows_intro",
            "tradeoffs_intro",
        ),
        required=False,
    )
    if templates and not isinstance(templates.get("deep_dive"), list):
        problems.append("templates.deep_dive must be a list of strings")
    if (style.get("generation") or {}).get("templates"):
        problems.append(
            "style.json must not carry prose templates (move to data/templates/templates.toml)"
        )
    if "project" in style:
        problems.append("style.json must not carry display copy (belongs to book.toml [project])")

    return problems


def _template_problems(templates: dict, keys: tuple[str, ...], *, required: bool) -> list[str]:
    """Template keys that are not strings with placeholders."""
    problems: list[str] = []
    for key in keys:
        value = templates.get(key)
        if value is None and not required:
            continue
        if not isinstance(value, str) or "{" not in value:
            problems.append(f"templates.{key} must be a template string with placeholders")
    return problems


def _check_limits(style: dict) -> list[str]:
    """Per-kind file budgets. A `_note` explains the table, it is not a budget."""
    problems: list[str] = []
    for kind, values in (style.get("limits") or {}).items():
        if kind.startswith("_"):
            continue
        if not isinstance(values, dict) or "limit" not in values:
            problems.append(f"[limits].{kind} needs limit/warn")
    return problems


def _number(value: object) -> float | None:
    """A configured number, or None when the value is not one (reported elsewhere)."""
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _packaged_thresholds() -> dict:
    """The defaults a book that declares nothing gets: `lib/_defaults/` alone."""
    payload: dict = {}
    for parts in (("base.json",), ("style.json",)):
        path = _config.default_path(*parts)
        try:
            with open(path, encoding="utf-8") as fh:
                payload.update(json.load(fh))
        except (OSError, json.JSONDecodeError):
            continue
    return {**(payload.get("toolchain") or {}), **(payload.get("thresholds") or {})}


def _check_threshold_fallbacks(style: dict) -> list[str]:
    """A reader's fallback number must be the number a book that declares none gets.

    `_config.THRESHOLDS.get(key, n)` carries a second copy of a threshold: the one used
    when neither the checkout nor the book declares the key. The packaged default in
    `lib/_defaults/` is that value's only home, so a fallback that disagrees is a quieter
    gate waiting to switch on — the run says nothing, and the verdict moves to a number
    nobody declared. Keys the packaged defaults do not carry are the code's own scale
    (a measurement, not a policy) and are left alone; `lib/_config.py` is where the table
    is merged and never reads one.
    """
    problems: list[str] = []
    declared = _packaged_thresholds()
    pattern = re.compile(r"THRESHOLDS\.get\(\s*[\"']([a-z_0-9]+)[\"']\s*,\s*([0-9.]+)\s*\)")
    src_root = os.path.join(_config.TOOLCHAIN_ROOT, "src", "python")
    for path in _fsutil.python_files(src_root):
        name = os.path.relpath(path, _config.TOOLCHAIN_ROOT).replace(os.sep, "/")
        if name == "src/python/lib/_config.py":
            continue
        for lineno, line in enumerate(_fsutil.read_lines(path), start=1):
            for key, fallback in pattern.findall(line):
                if key not in declared or isinstance(declared[key], dict):
                    continue
                if _number(fallback) != _number(declared[key]):
                    problems.append(
                        f"{name}:{lineno}: THRESHOLDS.get('{key}', {fallback}) "
                        f"disagrees with the packaged default ({declared[key]})"
                    )
    return problems


def fallback_problems() -> list[str]:
    """Threshold fallback mismatches only; safe before any book-specific style shape."""
    return _check_threshold_fallbacks({})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    problems = validate(load())
    if args.json:
        print(
            json.dumps({"count": len(problems), "problems": problems}, ensure_ascii=False, indent=2)
        )
        return 0 if not problems else 1

    if not problems:
        print("✅ style.json 结构合规")
        return 0
    print(f"style.json 结构问题 {len(problems)} 处：")
    for problem in problems:
        print(f"  - {problem}")
    return 1


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
