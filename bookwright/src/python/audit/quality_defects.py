#!/usr/bin/env python3
"""Generated-chapter defect detectors consumed by `book_quality`.

The detectors live in `lib.chapter_defects` so the chapter write path can run the same
checks before writing; this module keeps the audit-layer import path stable.
"""

from __future__ import annotations

from lib.chapter_defects import (  # noqa: F401
    DEFECT_KEYS,
    GATE_DEFECT_LABELS,
    branch_count_mismatches,
    chapter_defects,
    chapter_expectations,
    diagram_count_mismatches,
    edgeless_architecture_figures,
    fact_classification_errors,
    failure_entry_mismatches,
    field_count_mismatches,
    internal_jargon_lines,
    mangled_condition_expressions,
    missing_glossary_references,
    missing_index_references,
    missing_subsection_numbers,
    missing_tradeoff_narratives,
    phase_flow_conflicts,
    placeholder_glossary_lines,
    pointer_table_count_mismatches,
    reference_packages,
    repeated_comment_clauses,
    repeated_evidence_paths,
    repeated_pointer_clauses,
    table_count_mismatches,
    template_scope_conflicts,
    totals,
    truncated_facts_without_omission,
    unclosed_quote_lines,
    validate_generated_chapter,
)
