"""The prompt a drafting task uses: the book's, else its language's, else built in.

A prompt is language and voice, so it is not the toolchain's to decide. Resolution has one
order — `book.toml [llm.prompts]`, then the language pack's `prompts`, then an English
default — and this module exists so the ingest code stays about chapters rather than about
where configuration comes from.
"""

# Last resort when neither the book nor its language pack states a prompt. It is English on
# purpose: a book that wants another language says so, instead of inheriting one silently.
FALLBACKS = {
    "lead": (
        "Write two sentences as the chapter lead: the chapter covers {pkgs} packages and "
        '{lines} lines of implementation, its title is "{title}". Do not restate the title '
        "or open with a generic template sentence. Output prose only — no lists, headings "
        "or code."
    ),
    "summary": (
        'Write two sentences as the chapter summary for "{chapter}": the chapter covers '
        "{pkgs} packages and {lines} lines; the largest package is {top}; its core units "
        "are {units}. Name no type or unit from another chapter. Do not repeat sentences "
        "from the lead or adjacent sections. Output prose only — no lists, headings or code."
    ),
    "section": (
        "Write one Chinese paragraph as the source walkthrough for `{cls}` in chapter "
        '"{chapter}" (package {pkg}, {lines} lines, {methods} public methods). '
        "Use only the given complete excerpt and facts: every mechanism, type or method "
        "you name must appear in the excerpt or facts, and never describe the excerpt itself "
        "or what it does or does not show — state only the reader-facing intent and facts. "
        "Cite at least one of {symbols} / {anchors} "
        "verbatim; invent no numbers, headings, lists or code fences. Do not repeat facts or "
        "sentences already given in adjacent sections, and avoid generic template lines.\n\n"
        "Excerpt:\n<<<\n{excerpt}\n>>>\n"
    ),
    "mechanism": (
        'Write one Chinese, self-contained mechanism narrative for chapter "{chapter}" '
        "({pkgs} packages, {lines} lines) as continuous prose. Rewrite the mechanism, process "
        "and trade-offs from the facts below instead of listing template steps. Cover the "
        "state assignments with their complete right-hand sides, the complete conditions and "
        "branches, failure paths and recovery/cleanup calls, the persistence/verification/"
        "cleanup order, and declaration coordinates. Counts: {counts}. Declarations: "
        "{declarations}. State changes: {state_changes}. Conditions and branches: {branches}. "
        "Failure/recovery: {failure_recovery}. Persistence order: {persistence_order}. "
        "Directed cross-unit evidence: {inbound}. Paths: {paths}. Invariants: {invariants}; "
        "failures: {failures}; source excerpts: {excerpts}. Cite at least one of {symbols} / "
        "{anchors} verbatim; every mechanism, type or method must appear in the facts or "
        "excerpts, and behaviours not shown by the evidence must not be inferred. Make no "
        "cleanup, close or failure-rollback claim unless the evidence proves it; invent no "
        "numbers, headings, lists or code fences and never truncate a quote. Do not use "
        "placeholders such as '详见第X章' or '详见术语表', and do not repeat sentences or "
        "facts already stated in adjacent sections; prefer concrete symbols over boilerplate. "
        "Every required fact token below must appear verbatim (or as the same qualified "
        "symbol): {required_facts}."
    ),
    "architecture": (
        'Write one Chinese architecture-and-design synthesis for chapter "{chapter}" '
        "({pkgs} packages, {lines} lines). Explain the roles and collaboration of the "
        "components, the classic design choices and trade-offs, and the main risks. "
        "Facts: roles={roles}; units={units}; paths={paths} (including mechanism dossiers); "
        "invariants={invariants}; failures={failures}; counts={counts}; "
        "state_changes={state_changes}; branches={branches}; "
        "failure_recovery={failure_recovery}; persistence_order={persistence_order}; "
        "declarations={declarations}; inbound={inbound}; source excerpts={excerpts}. "
        "Walk through every mechanism dossier's call chain, sinks and state changes shown by "
        "the excerpts instead of only naming it; when failures is empty, make no cleanup, "
        "close or failure-rollback claim; otherwise claim every branch cleans up or closes "
        "only when the evidence proves every branch, and name only the step the evidence "
        "actually shows. "
        "Cite at least one of {symbols} / {anchors} verbatim; every mechanism, type or "
        "method must appear in the facts or source excerpts, and behaviours not shown in the "
        "excerpts must not be inferred. Standard-library imports are external, not project "
        "coupling. Invent no numbers, headings, lists or code fences. Do not repeat sentences "
        "or facts already stated in the chapter lead, summary or adjacent sections; never "
        "truncate a quote and never use '详见第X章' or '详见术语表' placeholders; prefer "
        "concrete symbols over boilerplate. Every required fact token below must appear "
        "verbatim (or as the same qualified symbol): {required_facts}."
    ),
    "flows": (
        'Write one Chinese section on key flows and collaboration for chapter "{chapter}" '
        "({pkgs} packages, {lines} lines). Follow the representative call paths and show "
        "how components collaborate, where invariants and failures sit, and how dependencies "
        "shape the flow. Dependencies: {dependencies}. Facts: roles={roles}; units={units}; "
        "paths={paths} (including mechanism dossiers); invariants={invariants}; failures={failures}; "
        "counts={counts}; state_changes={state_changes}; branches={branches}; "
        "failure_recovery={failure_recovery}; persistence_order={persistence_order}; "
        "declarations={declarations}; inbound={inbound}; source excerpts={excerpts}. Explain "
        "each mechanism dossier's call chain, sinks and "
        "state changes shown by the excerpts instead of only naming it; when failures is "
        "empty, make no cleanup, close or failure-rollback claim; otherwise claim every "
        "branch cleans up or closes only when the evidence proves every branch, and name "
        "only the step the evidence actually shows. "
        "Cite at least one of {symbols} / {anchors} verbatim and "
        "invent no numbers, headings, lists or code fences. Do not repeat sentences or facts "
        "already stated in adjacent sections; never truncate a quote and never use "
        "'详见第X章' or '详见术语表' placeholders; prefer concrete symbols over boilerplate. "
        "Every required fact token below must appear verbatim (or as the same qualified "
        "symbol): {required_facts}."
    ),
    "tradeoffs": (
        "Write one Chinese section on classic design choices and trade-offs for chapter "
        '"{chapter}" ({pkgs} packages, {lines} lines). Explain the structural choices of the '
        "central units, the dependency direction, the constraints recorded as invariants and "
        "failure modes, and what each choice costs. Dependencies: {dependencies}. Facts: "
        "roles={roles}; units={units}; paths={paths} (including mechanism dossiers); "
        "invariants={invariants}; failures={failures}; counts={counts}; "
        "state_changes={state_changes}; branches={branches}; "
        "failure_recovery={failure_recovery}; persistence_order={persistence_order}; "
        "declarations={declarations}; inbound={inbound}; source excerpts={excerpts}. Ground the "
        "trade-offs in each mechanism dossier's chain, sinks, state changes and constraints "
        "shown by the excerpts; when failures is empty, make no cleanup, close or "
        "failure-rollback claim; otherwise claim every branch cleans up or closes only "
        "when the evidence proves every branch, and name only the step the evidence "
        "actually shows. "
        "Cite at least one of {symbols} / "
        "{anchors} verbatim and invent no numbers, headings, lists or code fences. Do not "
        "repeat sentences or facts already stated in adjacent sections; never truncate a "
        "quote and never use '详见第X章' or '详见术语表' placeholders; prefer concrete "
        "symbols over boilerplate. Every required fact token below must appear verbatim "
        "(or as the same qualified symbol): {required_facts}."
    ),
    "plan": (
        "Plan the chapters of a source-analysis book from the bounded source evidence "
        "below (package/unit summaries, public API counts, representative call paths, "
        "dependency roles, invariant/failure counts). Group by architectural narrative, "
        "not by generic file chunks: give the book an overview/architecture opening where "
        "appropriate, core component chapters, data-model chapters, key flow/algorithm "
        "chapters, and trade-off/risk chapters. Titles must be narrative Chinese names and "
        "blurbs must state the leading components and their responsibilities from the "
        "evidence; cite the evidence's names and never invent numbers or coordinates. "
        "Choose the number of chapters from the evidence size (about 4-12 for larger "
        "repositories) instead of a fixed small cap. "
        'Output a JSON array only, each item {"slug","title","blurb","packages"}; '
        "every selector (package name, or package@unit for a single-package split) must "
        "be assigned to exactly one chapter and no other selector may appear.\n\n{packages}"
    ),
    "review": (
        "You cross-review one section of a book as its reader: the scripts judge whether "
        "something is there and how big it is, you judge whether it holds together. Read "
        "only — do not rewrite, do not offer replacement text.\n\n"
        'The section is "{section}" of chapter "{chapter}".\n\n'
        "Reader-side rates (measured by the scripts; lower is worse):\n{measured}\n"
        "Below their floors: {below}\n\n"
        "Text:\n<<<\n{text}\n>>>\n\n"
        "Report only what a script cannot measure: an argument that jumps to its conclusion, "
        "a claim that never says how it is known, an example that does not land, a term used "
        "before it is defined, a paragraph with nothing tying it to the one before it, or a "
        "sentence or fact repeated from an adjacent paragraph or section. "
        "Script-checked properties are not your business; reporting them does not count.\n\n"
        "One JSON object per finding, these fields exactly:\n"
        '[{{"section": "section title", "quote": "text copied verbatim from the '
        'manuscript", "reason": "where a reader gets stuck", "evidence": "the clue in '
        'the text you judged from, with a coordinate when you have one"}}]\n\n'
        "Output the JSON array only, with no prose before or after; output [] when nothing is "
        "wrong. {cut}\n"
    ),
    "review_technical": (
        "You cross-review one section of a technical book for technical correctness: does "
        "every claim and citation agree with the source evidence it points at? Read only — "
        "do not rewrite, do not offer replacement text.\n\n"
        'The section is "{section}" of chapter "{chapter}".\n\n'
        "Text:\n<<<\n{text}\n>>>\n\n"
        "Report only contradictions with source evidence: a symbol or coordinate that names "
        "something the quoted code does not show, a behaviour description that disagrees "
        "with the cited excerpt, a confidently stated fact carrying no checkable evidence, "
        "or a citation whose range does not contain the claim. Style, structure and reader "
        "flow belong to other lenses; reporting them does not count.\n\n"
        "One JSON object per finding, these fields exactly:\n"
        '[{{"section": "section title", "quote": "text copied verbatim from the '
        'manuscript", "reason": "which claim contradicts which evidence", "evidence": '
        '"the source excerpt, symbol or coordinate that proves it"}}]\n\n'
        "Output the JSON array only, with no prose before or after; output [] when nothing is "
        "wrong. {cut}\n"
    ),
    "review_structure": (
        "You cross-review one section of a technical book for architecture and narrative "
        "coherence: does the chapter build a sequence a reader can follow, with each part "
        "in its place? Read only — do not rewrite, do not offer replacement text.\n\n"
        'The section is "{section}" of chapter "{chapter}".\n\n'
        "Text:\n<<<\n{text}\n>>>\n\n"
        "Report only structural problems: a section that arrives before the concept it "
        "depends on, an ordering that hides the main line, a missing bridge between two "
        "parts, a detour with no link to the chapter's purpose, a repeated topic or sentence "
        "across adjacent sections, or a summary that does not answer the question the "
        "section opened. Line-level wording and unverifiable claims "
        "belong to other lenses; reporting them does not count.\n\n"
        "One JSON object per finding, these fields exactly:\n"
        '[{{"section": "section title", "quote": "text copied verbatim from the '
        'manuscript", "reason": "where the architecture or narrative breaks", "evidence": '
        '"the surrounding headings or sentences that show the break"}}]\n\n'
        "Output the JSON array only, with no prose before or after; output [] when nothing is "
        "wrong. {cut}\n"
    ),
}


def template(kind: str) -> str:
    """The template for one drafting task, before the facts are filled in.

    `_config` is imported here rather than at module level: a long-lived process (tests, the
    TUI) switches books by rebinding `lib._config`, and a module-level name would keep
    answering for the book that was active when this module first loaded.
    """
    from lib import _config  # noqa: PLC0415 - follows the active book

    prompts = _config.current().book_section("llm").get("prompts") or {}
    if isinstance(prompts.get(kind), str) and prompts[kind].strip():
        return str(prompts[kind])
    language = _config.current().language().get("prompts") or {}
    if isinstance(language.get(kind), str) and language[kind].strip():
        return str(language[kind])
    return FALLBACKS.get(kind, "")


class _KeepUnknown(dict):
    """Fill the placeholders we have; leave the rest visible instead of raising."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def render(kind: str, facts: dict) -> str:
    """The prompt with the caller's facts filled in.

    A placeholder without a fact stays as written: the template is configuration, and a typo
    there should be visible in the text rather than fatal to the ingest.
    """
    try:
        prompt = template(kind).format_map(_KeepUnknown(facts))
    except (IndexError, ValueError):
        prompt = template(kind)
    required = str(facts.get("required_facts") or "").strip()
    if kind in ("mechanism", "architecture", "flows", "tradeoffs") and required:
        return f"必含事实（逐字，缺少即拒收）：{required}\n\n{prompt}"
    return prompt
