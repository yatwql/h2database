#!/usr/bin/env python3
"""Entry points that are not `make.py` steps, and which of them measure rather than gate.

Two readers need the same list and used to disagree: the architecture check asks "is this
entry point reachable" (a step, or declared here), and the traceability check asks "may
testplan name a script that make.py does not run". One list, two consumers — the
repository's own rule for a fact that must not drift.

`REPORT_TOOLS` is the measurement half: documents may name those without a gate behind
them, because they answer a question instead of judging the book.
"""

from __future__ import annotations

STANDALONE = frozenset(
    {
        # authoring aids
        "manuscript/excerpt.py",  # print/check/repair source excerpts
        "manuscript/terms.py",  # annotate chapter lead-ins
        "manuscript/case_studies.py",  # build the appendix outline from case-studies.toml
        "manuscript/snapshot.py",  # import and verify read-only snapshots
        "manuscript/diagram_assets.py",
        "manuscript/figure_provenance.py",  # count/derive/write a figure's `源：` row
        "manuscript/figures.py",  # derive a figure's three sentences; writes nothing, on demand
        "manuscript/renumber_figures.py",  # write/verify picture assets from their ASCII fences
        "manuscript/renumber.py",  # per-edition chapter renumbering
        "manuscript/repair_boxes.py",  # push a ragged box edge back onto its own wall
        "manuscript/wrap_lines.py",  # break a long prose line at a clause mark
        "manuscript/split_long.py",  # cut a long sentence at a clause boundary
        # four rewrites of the manuscript, one per shape; `--check` reports, `--write`
        # writes, and the split/caption pass writes only what `--take` names
        "manuscript/rewrite.py",
        "manuscript/compare_prose.py",  # prove a prose rewrite lost nothing it had
        # rendering on demand
        "render/print_pdf.py",  # render the print edition alone
        "render/pdf_from_html.py",  # HTML -> PDF without rebuilding the HTML
        "render/pdf_metrics.py",  # typography measurement and calibration
        # maintenance: writes a management document on request, never inside a gate
        "core/ledger.py",  # write the file-length ledger back from the measurement
        "core/commit_domain.py",  # one commit, one domain: judged from staged paths
        # drafting and review
        "core/apply_proposal.py",  # the valve for a drafted paragraph
        "core/draft_paragraph.py",  # asks the model for one paragraph, as a proposal
        "core/review_paragraph.py",  # asks the model what a reader cannot follow
        "core/review_rounds.py",  # runs technical/structure/reader lenses into one report
        "core/longform_rounds.py",  # drafts/reviews/repairs longform sections into a report
        "core/book_benchmark.py",  # repeatable unfamiliar-repository book-quality benchmark report
        "core/controlled_run.py",  # controlled single-chapter batch with paid gate and ledger
        "core/review_merge.py",  # puts that review beside the gates' findings
        "core/template_sync.py",  # sync versioned default templates into an existing book
        # generating manuscript blocks
        "ingest/figureblocks.py",  # draws a dependency figure into a chapter
        "ingest/type_index.py",  # maintain compact public-type coordinate index per chapter
        "ingest/chapter_plan.py",  # plans chapters from a fresh book's inventory
        "ingest/longform_evidence.py",  # builds evidence context for core.longform_rounds
        "ingest/realtree.py",  # snapshot / diff a real tree's normalized digest
        # measurement and diagnosis
        "audit/compare.py",  # two states of the book; `make.py compare` writes
        "audit/stability.py",  # did an artifact move without the content explaining it
        "audit/pdf_invariants.py",  # PDF invariants against no reference build
        "audit/epub_diff.py",  # EPUB comparison and self-check
        "audit/font_coverage.py",  # does a candidate font cover this book?
        "audit/book_quality.py",  # metric consumed by the scorecard
        "audit/chapter_kpi.py",  # one row per chapter, from the readings that already exist
        "audit/prose_quality.py",  # metric consumed by the scorecard
        "audit/scorecard.py",  # dispatched by `make.py report`
        "audit/health.py",  # dispatched by `make.py report health`
        "audit/failure_taxonomy.py",  # offline classification of controlled-run rejections
        "audit/cost_audit.py",  # offline cost audit and same-config cost comparison
        "audit/review_packet.py",  # collects failures, decides nothing
        "audit/source_coverage.py",  # public package/unit/API coverage matrix
        "audit/content_gaps.py",  # content coverage gap and duplicate-excerpt report
        "audit/book_score.py",  # deterministic book quality score from reports
        "audit/failure_extract.py",  # pull failures out of a CI log
        "audit/llm_corpus.py",  # export recorded LLM responses as replay fixture
        "audit/llm_replay_sim.py",  # offline full-chain replay simulation on a temp book copy
        "audit/order_dependence.py",  # slow tier, driven by check_runner --mode p2
        "test_report.py",  # run the suite with a saved report
    }
)

# The measurement half: documents may name these without a gate behind them.
REPORT_MARKERS = (
    "compare.py",
    "scorecard.py",
    "health.py",
    "book_quality.py",
    "chapter_kpi.py",
    "prose_quality.py",
    "pdf_metrics.py",
    "epub_diff.py",
    "pdf_invariants.py",
    "font_coverage.py",
    "review_packet.py",
    "controlled_run.py",
    "review_rounds.py",
    "source_coverage.py",
    "content_gaps.py",
    "book_score.py",
    "book_benchmark.py",
    "failure_extract.py",
)
REPORT_TOOLS = frozenset(
    path for path in STANDALONE if any(marker in path for marker in REPORT_MARKERS)
)
