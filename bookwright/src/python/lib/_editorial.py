"""Editorial profile: which elements a book must carry, and how densely.

Every well-made technical book carries the same handful of elements — learning goals,
a bulleted recap, common pitfalls, numbered listings, term pairs, tables, admonitions —
but publishers trade them off differently: a manual is sparse, a tutorial leans on
learning goals, a hands-on book on pitfalls and worked paths. The trade-off therefore
belongs to the book, not to the toolchain:

    book.toml [editing]        the book's own profile and any per-element override
    PRESETS (below)            the three shapes a book can start from

An element that a profile leaves out is *not* a defect — the audit reports the measured
count and says the element is not enabled, rather than inventing a floor nobody agreed
to. Nothing here reads config at import time: one book's profile must never leak into
another book's run.
"""

from lib._lazy import config as _config

# The words that open a callout in this manuscript language. A book that says 须知 instead
# of 注意 overrides the element's `markers`; the list is a shape, not a rule of its own.
CALLOUT_MARKERS: tuple[str, ...] = ("注意", "提示", "警告")

# The three shapes. A book picks one by name and overrides only what it disagrees with.
# A preset carries the section *key* (`goals` / `summary` / `pitfalls`), never the wording:
# the manuscript language names its own sections (`data/language/*.json [sections]`) and a
# book that keeps an element somewhere else overrides `heading`. The same goes for
# `markers`: the preset carries the default list, the book may replace it.
PRESETS: dict[str, dict[str, dict]] = {
    "manual": {
        "learning_goals": {"enabled": False, "section": "goals", "min_items": 3},
        "key_points": {"enabled": True, "section": "summary", "min_items": 3},
        "pitfalls": {"enabled": False, "section": "pitfalls", "min_items": 1},
        "code_listings": {"enabled": False, "min_items": 3},
        "term_pairs": {"enabled": False, "min_items": 8},
        "callouts": {"enabled": False, "min_items": 1, "markers": list(CALLOUT_MARKERS)},
        "table_density": {"enabled": False, "min_per_1000_lines": 1.0},
    },
    "tutorial": {
        "learning_goals": {"enabled": True, "section": "goals", "min_items": 3},
        "key_points": {"enabled": True, "section": "summary", "min_items": 4},
        "pitfalls": {"enabled": True, "section": "pitfalls", "min_items": 1},
        "code_listings": {"enabled": True, "min_items": 5},
        "term_pairs": {"enabled": True, "min_items": 10},
        "callouts": {"enabled": True, "min_items": 2, "markers": list(CALLOUT_MARKERS)},
        "table_density": {"enabled": True, "min_per_1000_lines": 1.5},
    },
    "hands-on": {
        "learning_goals": {"enabled": True, "section": "goals", "min_items": 2},
        "key_points": {"enabled": False, "section": "summary", "min_items": 3},
        "pitfalls": {"enabled": True, "section": "pitfalls", "min_items": 2},
        "code_listings": {"enabled": True, "min_items": 8},
        "term_pairs": {"enabled": True, "min_items": 8},
        "callouts": {"enabled": True, "min_items": 3, "markers": list(CALLOUT_MARKERS)},
        "table_density": {"enabled": True, "min_per_1000_lines": 2.0},
    },
}

DEFAULT_PROFILE = "manual"


def label(rule: dict) -> str:
    """The section label for one element: the book's own wording, else the language pack.

    Presets carry a section *key*, never a label: the wording of a recap heading is the
    manuscript language's business, and a book that keeps its goals in a different block
    says so through its own `heading` override.
    """
    if rule.get("heading"):
        return str(rule["heading"])
    key = str(rule.get("section") or "")
    sections = _config.language().get("sections") or {}
    return str(sections.get(key) or key)


def _read() -> dict:
    """The `[editing]` table of this book; empty when the book declares none."""
    return _config.current().book_section("editing")


def load_profile() -> dict[str, object]:
    """The element rules in force for this book: preset first, overrides on top.

    A book with no `[editing]` table gets the default preset, so the toolchain works out of
    the box; a book that names an unknown profile gets the default plus a problem,
    because silently substituting a different shape would be worse than a loud fallback.
    """
    data = _read()
    chosen = str((data.get("profile") or {}).get("name") or DEFAULT_PROFILE)
    problems: list[str] = []
    if chosen not in PRESETS:
        problems.append(f'unknown editorial profile "{chosen}"; using {DEFAULT_PROFILE}')
        chosen = DEFAULT_PROFILE
    rules = {name: dict(rule) for name, rule in PRESETS[chosen].items()}
    for name, override in (data.get("elements") or {}).items():
        if name not in rules:
            problems.append(f'unknown element "{name}" in [editing]')
            continue
        rules[name].update(override)
    return {"profile": chosen, "rules": rules, "problems": problems}
