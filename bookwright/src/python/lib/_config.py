#!/usr/bin/env python3
"""Single source of truth for one book's layout and toolchain policy.

Everything a script needs about a book is resolved by :class:`Config`, which
takes the book root and reads that book's own files. No script hard-codes a
path or a threshold:

* ``data/book/book.toml`` — content organisation: book identity, paths,
  chapter order, per-file titles/numbering/coverage, package mapping.
* ``data/config/base.json`` — infrastructure: source tree location,
  file suffix / package prefix, state and baseline paths, toolchain budgets.
* ``data/config/style.json`` — book style: display copy, section skeleton,
  caption vocabulary and presets, diagram markers, writing thresholds,
  generation caps and templates.

Callers keep using module attributes (``_config.TOOLCHAIN_ROOT``,
``_config.state_path('outline.json')``): those resolve against the active
book, so one process can read several books by wrapping the work in
``with use(Config('/path/to/book')):``.
"""

from __future__ import annotations

import contextlib
import glob
import json
import os
import tomllib
from collections.abc import Iterator

from lib._book_versions import BookVersions
from lib._paths import PathError, PathPlan

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))

# A book is a directory that carries its configuration. Two layouts are accepted:
# the standard one (data/book/book.toml) and a flat one (book.toml at the root), so a
# config directory can hold several books, one per subdirectory.
DEFAULT_SENTENCE_ENDINGS = "。！？；"

# Book roots, containers and the tree a book belongs to live in `lib/_books.py`.
# Re-exported here so the existing `_config.config_file_of(...)` callers keep one
# implementation, and so a book's identity stays a `lib` concern in one file.
from lib._books import (  # noqa: E402 - re-export, and the module is import-safe
    BOOK_MARKER,
    config_file_of,
    container_books,
    container_dir,
    tree_root_of,
)


def unique_book(tree: str) -> str:
    """The one book of a container tree, or an error naming the choice to make."""
    from lib._books import unique_book as _unique

    try:
        return _unique(tree)
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc


def checkout_root() -> str:
    """The checkout that holds this toolchain (last-resort book root)."""
    return os.path.dirname(os.path.dirname(os.path.dirname(TOOLS_DIR)))


def toolchain_dir() -> str:
    """The name of the directory this toolchain sits in, inside its checkout."""
    return os.path.basename(checkout_root())


def books_in(library: str) -> list[str]:
    """Book roots directly under ``library`` (itself included when it is a book)."""
    roots: list[str] = []
    base = os.path.abspath(library)
    if config_file_of(base):
        roots.append(base)
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return roots
    for name in names:
        candidate = os.path.join(base, name)
        if config_file_of(candidate) and candidate not in roots:
            roots.append(candidate)
    return roots


def find_book_root(start: str | None = None) -> str:
    """Nearest ancestor of ``start`` that is a book or a container of books.

    Returning the container (not a book inside it) is deliberate: which book the
    process runs on is a selection, and the caller is the one that can ask for it.
    """
    current = os.path.abspath(start or os.getcwd())
    while True:
        if config_file_of(current) or container_books(current):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return ""
        current = parent


def discover_root(start: str | None = None) -> str:
    """First look: BOOK_ROOT, then the nearest ancestor, then this checkout.

    The ancestor may be a container (`data/books/<name>/`): when it holds exactly
    one book that book is the answer, and when it holds several the process refuses
    to guess — the choice belongs to the caller (``--book`` / ``BOOK_ROOT``).
    """
    override = os.environ.get("BOOK_ROOT")
    if override:
        return os.path.abspath(override)
    found = find_book_root(start) or checkout_root()
    # `checkout_root()` is the toolchain's own directory: since a book may sit in a
    # container under it, the last resort is that tree's book, not the tree itself.
    if not config_file_of(found) and container_books(found):
        return unique_book(found)
    return found


def _named_root(name: str, start: str | None = None) -> str:
    """A book named by path, or by its container name (`--book <name>`).

    A name is tried as a path first; if that is not a book, it is looked up under
    the container the process is standing in (or under this checkout). Nothing is
    guessed in between: an unknown name is an error naming what is available.
    """
    direct = os.path.abspath(name)
    if config_file_of(direct):
        return direct
    # A path is taken at its word: it either is a book (checked above) or the config
    # load will say what is missing, naming the file. Only a bare name is looked up
    # in a container, because only then is "which book" a question.
    if os.sep in name or (os.altsep and os.altsep in name):
        return direct
    for tree in (find_book_root(start) or "", checkout_root()):
        if not tree:
            continue
        candidate = os.path.join(container_dir(tree), name)
        if config_file_of(candidate):
            return os.path.abspath(candidate)
    books = sorted(os.path.basename(path) for path in container_books(find_book_root(start) or ""))
    known = f"（已有：{', '.join(books)}）" if books else ""
    raise ConfigError(f"找不到书 {name!r}{known}")


def resolve_book_root(explicit: str | None = None, start: str | None = None) -> str:
    """Pick the book root: an explicit ``--book``, else what this process bound to.

    The fallback is the root discovered at import, not a fresh search: a process
    that started on one book must not silently switch because the working directory
    changed or an environment variable was cleared.
    """
    if explicit:
        return _named_root(explicit, start)
    override = os.environ.get("BOOK_ROOT")
    # a value that names no book is not a selection: it is what a case that bound a
    # temporary book leaves behind, and honouring it points the next caller at a tree
    # that may already be gone
    if override and config_file_of(os.path.abspath(override)):
        return os.path.abspath(override)
    if _IMPORT_ROOT:
        return _IMPORT_ROOT
    found = find_book_root(start) or checkout_root()
    if not config_file_of(found) and container_books(found):
        return unique_book(found)
    return found


# One exception class for the whole configuration surface: `[paths]` problems are
# raised by `lib/_paths.py` and re-exported here, so `except ConfigError` catches
# them no matter which module object a caller happens to hold.
ConfigError = PathError


DEFAULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_defaults")


def default_path(*parts: str) -> str:
    """A file shipped inside the package: the defaults a book may opt into."""
    return os.path.join(DEFAULTS_DIR, *parts)


def _deep_merge(base: dict, over: dict) -> dict:
    """Keys in ``over`` win; nested dicts merge instead of replacing."""
    merged = dict(base)
    for key, value in (over or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _with_defaults(path: str, default_file: str) -> dict:
    """The book's file layered over the packaged default (book wins per key)."""
    return _deep_merge(_read_policy(default_file), _read_policy(path))


def _read_policy(path: str) -> dict:
    """Load one policy file; an absent file yields an empty mapping."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid JSON in {path}: {exc}") from exc
    return data if isinstance(data, dict) else {}


def _merge_policy(base: dict, style: dict, legacy_path: str) -> dict:
    """Merged view of base.json + style.json (or a single combined file)."""
    if not base and not style:
        return _read_policy(legacy_path)
    merged: dict = {}
    for layer in (base, style):
        for key, value in layer.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = {**merged[key], **value}
            else:
                merged[key] = value
    # toolchain budgets are exposed under [thresholds] for the callers
    merged.setdefault("thresholds", {})
    merged["thresholds"] = {**merged.get("toolchain", {}), **merged["thresholds"]}
    return merged


def candidate_books(
    active: str | None = None, start: str | None = None, library: str | None = None
) -> list[str]:
    """Book roots the tool can offer, active one first.

    The library directory is where a book's neighbours live; it comes from
    ``library``, else the active book's ``[paths].library``, else the active book's
    parent (the layout the repository itself uses). Only directories holding
    ``data/book/book.toml`` are offered, so a stray folder never appears as a book —
    and the answer no longer depends on a directory convention nobody declared.
    """
    roots: list[str] = []

    def offer(path: str) -> None:
        path = os.path.abspath(path)
        if path not in roots and config_file_of(path):
            roots.append(path)

    current_root = os.path.abspath(active or _IMPORT_ROOT)
    offer(current_root)
    if library is None:
        try:
            library = Config(current_root).library_dir() if config_file_of(current_root) else None
        except ConfigError:
            library = None
    parent = library or os.path.dirname(current_root)
    try:
        for name in sorted(os.listdir(parent)):
            offer(os.path.join(parent, name))
    except OSError:
        pass
    found = find_book_root(start)
    if found:
        offer(found)
    # A container's books are not siblings of anything: they live under
    # `data/books/`, so every picker (TUI, Web, CLI) has to be told where to look.
    # Reading a tree's shape must not require a book that loads: the whole point of
    # this list is that a broken book still appears in it.
    for tree in (tree_root_of(current_root), found or ""):
        if not tree:
            continue
        for path in container_books(tree):
            offer(path)
    return roots


class Config(BookVersions, PathPlan):
    """One book: its root, its configuration files and the values read from them."""

    def __init__(self, root: str | None = None, edition: str | None = None) -> None:
        self.root = os.path.abspath(root or resolve_book_root())
        # A container book has no `data/config` of its own: the policy and the
        # language packs belong to the tree, `[paths]` belongs to the book.
        self.tree_root = tree_root_of(self.root)
        self.config_dir = os.path.join(self.tree_root, "data", "config")
        # book.toml sits at a fixed spot: it is what declares the [paths] overrides.
        # both layouts a book may use are accepted here, not only the standard one
        self.book_toml = config_file_of(self.root) or os.path.join(self.root, BOOK_MARKER)
        self.base_policy_path = os.path.join(self.config_dir, "base.json")
        self.style_policy_path = os.path.join(self.config_dir, "style.json")
        # Legacy single-file policy, still honoured when the split files are absent.
        self.policy_path = os.environ.get("BOOK_POLICY") or os.path.join(
            self.config_dir, "config.json"
        )
        self._edition_arg = edition
        self._derive()

    def _derive(self) -> None:
        """Read the files this book declares and derive the values from them."""
        self.cfg = self._load_book()
        # Opt-in, because "file missing" is itself meaningful: a minimal book gets an
        # empty policy and a skeleton-only language pack. A book that asks for the
        # packaged defaults gets them per key, with its own values winning.
        self.use_defaults = bool((self.cfg.get("book") or {}).get("defaults", False))
        if self.use_defaults:
            self.base_policy = _with_defaults(self.base_policy_path, default_path("base.json"))
            self.style_policy = _with_defaults(self.style_policy_path, default_path("style.json"))
        else:
            self.base_policy = _read_policy(self.base_policy_path)
            self.style_policy = _read_policy(self.style_policy_path)
        self.policy = _merge_policy(self.base_policy, self.style_policy, self.policy_path)
        self._change_stamps: dict[str, str] = {}
        # book.toml values (fixtures) are only a fallback when no policy exists.
        # One home: `base.json [toolchain]` merged with `style.json [thresholds]`
        # (see `_merge_policy`). `book.toml` is the book's identity, not its policy,
        # so a `[thresholds]` table there is never read — the gate rejects it instead
        # of letting it look like a switch.
        self.thresholds = dict(self.policy.get("thresholds") or {})
        self.sections = dict(self.cfg.get("sections", {}))
        # shared analysis defaults from base.json, with this book's own trees on top:
        # which source a book digests is part of the book, not of the toolchain
        self.sources = {**(self.policy.get("sources") or {}), **(self.cfg.get("sources") or {})}
        self.captions = dict(self.policy.get("captions", {}))
        self.diagrams = dict(self.policy.get("diagrams", {}))
        self.baselines = dict(self.policy.get("baselines", {}))
        self.project_map = dict(self.cfg.get("project", {}))
        self.manuscript_dir = self._path("manuscript")
        self.dist_dir = self._path("dist")
        self.docs_dir = self._tree_rel("docs")
        self.language_dir = os.path.join(self.tree_root, "data", "language")
        self.templates_path = self.template_path("templates.toml")
        self.edition_tables: dict[str, dict] = {}
        self.editions: dict[str, str] = {}
        for key, value in (self.cfg.get("editions") or {}).items():
            name = str(key)
            if isinstance(value, dict):
                self.edition_tables[name] = value
                self.editions[name] = str(value.get("display") or name)
            else:
                self.editions[name] = str(value)
        self.edition = self._pick_edition(self._edition_arg)
        if self.edition:
            self.manuscript_dir = os.path.join(self.manuscript_dir, self.edition)
        self.merged_name = self.cfg.get("book", {}).get("merged_name", "book")
        if self.edition:
            named = (self.edition_tables.get(self.edition) or {}).get("merged_name")
            self.merged_name = str(named) if named else f"{self.merged_name}-{self.edition}"
        self.title = self.cfg.get("book", {}).get("title", "")
        self.version = self.cfg.get("book", {}).get("version", "")

    def refresh(self) -> Config:
        """Re-read this book's files in place: same object, same root, new values.

        A settings change must reach a running session without re-importing the
        module, so the identity of the book survives and only what was read from
        disk moves.
        """
        self._derive()
        return self

    def _pick_edition(self, explicit: str | None) -> str:
        """The edition this Config reads: explicit, then BOOK_EDITION, then default.

        An undeclared edition is an error rather than a silent fallback: quietly
        reading the base manuscript while the caller asked for the abridged one is
        how a release ships the wrong text.
        """
        requested = str(explicit or os.environ.get("BOOK_EDITION") or "").strip()
        if not self.editions:
            if requested:
                raise ConfigError(f"book.toml: [editions] 未声明，不接受版本 {requested!r}")
            return ""
        if requested:
            if requested not in self.editions:
                raise ConfigError(
                    f"book.toml: 未声明版本 {requested!r}；已声明 {sorted(self.editions)}"
                )
            return requested
        default = str(self.cfg.get("default_edition") or "").strip()
        if default:
            if default not in self.editions:
                raise ConfigError(f"book.toml: default_edition {default!r} 不在 [editions] 中")
            return default
        if len(self.editions) == 1:
            return next(iter(self.editions))
        raise ConfigError(
            "book.toml: 声明了多个版本时必须给出 default_edition，或显式传入 --edition"
        )

    # ---- loading -----------------------------------------------------------

    def _load_book(self) -> dict:
        try:
            with open(self.book_toml, "rb") as fh:
                return tomllib.load(fh)
        except FileNotFoundError as exc:  # pragma: no cover - broken checkout
            raise ConfigError(f"missing config: {self.book_toml}") from exc
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"invalid TOML in {self.book_toml}: {exc}") from exc

    # ---- directories -------------------------------------------------------

    def library_dir(self) -> str:
        """Where the other books live, in precedence order.

        ``BOOKS_DIR`` (a flag or environment override) beats ``book.toml
        [paths].library``, which beats the book's parent directory. The override
        exists so a session can point at a different library without editing any
        book's configuration.
        """
        override = os.environ.get("BOOKS_DIR")
        # Inside a container the neighbours are `data/books/*`, not the parent of
        # the book root: a book is one level deeper than the picker used to look.
        if not override and self.root != self.tree_root:
            override = container_dir(self.tree_root)  # a container's books are siblings
        if override:
            return os.path.abspath(override)
        rel = (self.cfg.get("paths") or {}).get("library")
        if not rel:
            return os.path.dirname(self.root)
        return os.path.abspath(os.path.join(self.root, str(rel)))

    def book_dir(self) -> str:
        """Directory holding the files that belong to this book alone."""
        return self._rel("book", "data/book")

    def book_subdir(self, rel: str) -> str:
        """A book-relative directory (policy value), as an absolute path."""
        return os.path.join(self.root, rel)

    def tmp_dir(self) -> str:
        """Scratch directory under the book root (gitignored, regenerated)."""
        return self._rel("tmp", "data/tmp")

    def cache_dir(self) -> str:
        """Derived data that outlives a build; scratch when it cannot be written."""
        try:
            os.makedirs(path := self._rel("cache", "data/cache"), exist_ok=True)
        except OSError:
            return self.tmp_dir()
        return path

    def state_dir(self) -> str:
        """Directory for the derived state ingest rebuilds on every run."""
        base = self._rel("state", "data/state")
        return os.path.join(base, self.edition) if self.edition else base

    def _tree_rel(self, key: str, default: str = "") -> str:
        """A path that belongs to the tree (shared by every book in it).

        No default means the key is required, exactly like `_path`: a book that
        names no documentation tree is unconfigured, not defaulted.
        """
        rel = (self.cfg.get("paths") or {}).get(key) or default
        if not rel:
            raise ConfigError(f"book.toml: missing [paths].{key}")
        path = rel if os.path.isabs(rel) else os.path.join(self.root, rel)
        return self._contained(path, key)

    def template_dir(self) -> str:
        """Directory holding the book's prose templates.

        A container book may keep its own; when it keeps none, the tree's templates
        are the answer, because templates are prose shared across books and copying
        them per book is how they drift.
        """
        return self._tree_rel("templates", "data/templates")

    def baseline_dir(self) -> str:
        """Directory holding the reviewed-issue baselines."""
        base = self._tree_rel("baselines", "data/baselines")
        return os.path.join(base, self.edition) if self.edition else base

    def state_path(self, name: str) -> str:
        """One file inside the derived-state directory."""
        return os.path.join(self.state_dir(), name)

    def config_path(self, name: str) -> str:
        """One policy file inside the configuration directory."""
        return os.path.join(self.config_dir, name)

    def fingerprint(self) -> str:
        """Short digest of the policy files in force, for reproducing a run.

        The three files that decide what the toolchain does are hashed together: the
        thresholds, the style and content policy, and this book's own wiring. Two runs
        with the same fingerprint saw the same configuration; a different one explains
        why a draft or a metric moved.
        """
        import hashlib

        parts = []
        for path in (self.config_path("base.json"), self.config_path("style.json"), self.book_toml):
            try:
                with open(path, "rb") as fh:
                    parts.append(hashlib.sha256(fh.read()).hexdigest())
            except OSError:
                parts.append("missing")
        return hashlib.sha256("".join(parts).encode("utf-8")).hexdigest()[:12]

    def book_section(self, name: str) -> dict:
        """One optional table from this book's `book.toml`; absent reads as empty.

        Policy that belongs to one book but is not structure lives there as a table:
        `[editing]` for the editorial profile, `[llm_tasks]` for the drafting contract.
        A book without the table gets the toolchain defaults, so absence is not an error.
        """
        table = self.cfg.get(name)
        return dict(table) if isinstance(table, dict) else {}

    def book_path(self, name: str) -> str:
        """One book-specific file (book.toml, case-studies.toml, ...)."""
        return os.path.join(self.book_dir(), name)

    def template_path(self, name: str) -> str:
        """One file inside the template directory."""
        return os.path.join(self.template_dir(), name)

    def manuscript(self, *parts: str) -> str:
        """Absolute path inside manuscript/."""
        return os.path.join(self.manuscript_dir, *parts)

    def manuscript_rel(self, path: str) -> str:
        """``path`` relative to manuscript/, with forward slashes."""
        return os.path.relpath(path, self.manuscript_dir).replace(os.sep, "/")

    def dist(self, name: str) -> str:
        """Absolute path to a delivery artifact.

        `BOOK_DIST_SUBDIR` moves the whole delivery tree one level down for one run
        (`make.py deliver --preview` → `dist/preview/`): a preview is not a delivery,
        and the artifact gates judge `dist/` itself, so a preview has to live beside
        it rather than in it.
        """
        subdir = os.environ.get("BOOK_DIST_SUBDIR", "").strip()
        base = os.path.join(self.dist_dir, subdir) if subdir else self.dist_dir
        return os.path.join(base, name)

    def snapshots_dir(self) -> str:
        """Where the frozen snapshots live (`base.json [paths].snapshots`).

        The tree-level policy decides it, and three readers used to spell the same
        default themselves: one place here means a book that moves its snapshots
        moves them for the archive writer, the volume ledger and the gates at once.
        """
        rel = str((self.base_policy.get("paths") or {}).get("snapshots") or "data/snapshots")
        return os.path.join(self.tree_root, rel)

    def archive_dir(self) -> str:
        """Where archived reports and releases go (`base.json [archive].dir`)."""
        rel = str((self.base_policy.get("archive") or {}).get("dir") or "data/archive")
        return os.path.join(self.tree_root, rel)

    def reports_dir(self) -> str:
        """Where test reports go (`base.json [reports].dir`)."""
        rel = str((self.base_policy.get("reports") or {}).get("dir") or "test-reports")
        return os.path.join(self.tree_root, rel)

    def excluded_dirs(self) -> tuple[str, ...]:
        """Artifacts, read-only history and archives: gates judge the live book."""
        # Absolute and asked of the accessors: those three belong to the tree.
        return (
            os.path.join(self.root, "dist"),
            self.snapshots_dir(),
            self.archive_dir(),
            os.path.join(self.docs_dir, "archive"),
            self.reports_dir(),
            self.cache_dir(),
            self.tmp_dir(),
        )

    # ---- policy values (read once, shared like the dicts callers patch) -----

    @property
    def language_code(self) -> str:
        return os.environ.get("BOOK_LANGUAGE") or "zh"

    def project(self, key: str, default: str = "") -> str:
        """Display copy for the renderers (title, author, running head, ...)."""
        return str(self.project_map.get(key) or default)

    def required_sections(self) -> list[str]:
        """Display names of the chapter-tail sections this book owes.

        `book.toml [sections].per_chapter` names **keys** of the language pack's
        `sections` table: the book decides which stages it owes, the pack decides what
        they are called in this language. An unknown key is a configuration error with
        the usable keys in the message — a check that silently finds nothing to verify
        is worse than a failing one.
        """
        keys = [str(key) for key in self.sections.get("per_chapter", [])]
        if not keys:
            return []
        pack = self.language().get("sections") or {}
        names: list[str] = []
        unknown: list[str] = []
        for key in keys:
            value = pack.get(key)
            if value:
                names.append(str(value))
            elif key not in unknown:
                unknown.append(key)
        if unknown:
            raise ConfigError(
                f"book.toml [sections].per_chapter 里的键在语言包里没有名字：{unknown}；"
                f"可用键：{sorted(pack)}"
            )
        return names

    def term(self, key: str, fallback: str = "") -> str:
        """One display word from the language pack's `terms` table.

        Surface wording (an index's cross-reference label, a glossary heading) belongs to
        the book's language, not to the script that prints it: a script that compiles the
        word in cannot be translated by editing the pack.
        """
        terms = (self.language() or {}).get("terms") or {}
        return str(terms.get(key) or fallback)

    def language(self) -> dict:
        """Language pack for the current manuscript language."""
        path = os.path.join(self.language_dir, f"{self.language_code}.json")
        if self.use_defaults:
            data = _with_defaults(path, default_path("language", f"{self.language_code}.json"))
        else:
            data = _read_policy(path)
        if not data:
            data = {
                "code": self.language_code,
                "sections": {k: v for k, v in self.sections.items() if isinstance(v, str)},
            }
        return data

    def sentence_endings(self) -> str:
        """Characters that end a sentence, from the language pack.

        Four gates split sentences; a second language must not be judged with the
        Chinese set, so the set belongs to the pack and the gates read it here.
        """
        value = (self.language().get("style") or {}).get("sentence_endings")
        return str(value) if value else DEFAULT_SENTENCE_ENDINGS

    def templates(self) -> dict:
        """Prose templates (document side). Falls back to style.json for old books."""
        path = self.templates_path
        if self.use_defaults:
            merged = _with_defaults(path, default_path("templates.toml"))
            if merged:
                return merged
        try:
            with open(path, "rb") as fh:
                return tomllib.load(fh)
        except FileNotFoundError:
            return dict((self.policy.get("generation") or {}).get("templates") or {})
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"invalid TOML in {path}: {exc}") from exc

    # ---- delivery artifacts ------------------------------------------------

    def merged_md(self) -> str:
        return self.dist(f"{self.merged_name}.md")

    def merged_html(self) -> str:
        return self.dist(f"{self.merged_name}.html")

    def merged_pdf(self) -> str:
        return self.dist(f"{self.merged_name}.pdf")

    def merged_print_pdf(self) -> str:
        return self.dist(f"{self.merged_name}-print.pdf")

    def merged_epub(self) -> str:
        return self.dist(f"{self.merged_name}.epub")

    # ---- manuscript organisation -------------------------------------------

    def chapters_spec(self) -> dict:
        """The chapter table this edition reads: book-level, edition override merged in."""
        base = dict(self.cfg.get("chapters") or {})
        if self.edition:
            override = (self.edition_tables.get(self.edition) or {}).get("chapters") or {}
            base.update(override)
        return base

    def chapter_files(self, include_cover: bool = True) -> list[str]:
        """Chapter files in reading order (absolute paths)."""
        names = list(self.chapters_spec().get("files", []))
        if not include_cover:
            names = [n for n in names if n != "cover.md"]
        return [self.manuscript(n) for n in names]

    def chapter_names(self, include_cover: bool = True) -> list[str]:
        """Chapter file names in reading order."""
        return [os.path.basename(p) for p in self.chapter_files(include_cover)]

    def chapter_table(self, name: str) -> dict:
        """One `[chapters.<name>]` table of book.toml (empty when absent)."""
        chapters = self.chapters_spec()
        table = chapters.get(name) or {}
        return table if isinstance(table, dict) else {}

    def _glob_matter(self, key: str) -> list[str]:
        pattern = self.chapters_spec().get(key, "")
        if not pattern:
            return []
        return sorted(glob.glob(self.manuscript(pattern)))

    def front_matter(self) -> list[str]:
        return self._glob_matter("front_glob")

    def back_matter(self) -> list[str]:
        return self._glob_matter("back_glob")

    def all_manuscript_files(self) -> list[str]:
        """Front matter + chapters + back matter, in reading order."""
        return self.front_matter() + self.chapter_files() + self.back_matter()

    def glossary_path(self) -> str:
        return self.manuscript("back", "glossary.md")

    def index_path(self) -> str:
        return self.manuscript("back", "index.md")

    def chapter_packages(self) -> dict[str, list[str]]:
        """Chapter file -> source packages it must digest (stage-1 mapping)."""
        return dict(self.chapters_spec().get("packages", {}))

    def chapter_titles(self) -> dict[str, list[str]]:
        """Chapter file -> ordered section titles contributed by that file."""
        return {k: list(v) for k, v in self.chapters_spec().get("titles", {}).items()}

    def chapter_numbering(self) -> dict[str, list[int]]:
        """Chapter file -> H1 chapter numbers it owns (unique across files)."""
        return {k: list(v) for k, v in self.chapters_spec().get("numbering", {}).items()}

    def chapter_numbering_for(self, edition: str | None) -> dict[str, list[int]]:
        """Numbering table for one edition; ``None`` means the book's own table."""
        base = dict(self.cfg.get("chapters") or {})
        if edition:
            override = (self.edition_tables.get(edition) or {}).get("chapters") or {}
            base = {**base, **override}
        return {k: list(v) for k, v in (base.get("numbering") or {}).items()}

    def chapter_coverage(self) -> dict[str, list[int]]:
        """Chapter file -> book chapters it covers (may repeat across files)."""
        return {k: list(v) for k, v in self.chapters_spec().get("coverage", {}).items()}

    def missing_files(self) -> list[str]:
        """Configured chapter files that do not exist on disk."""
        names = list(self.chapters_spec().get("files", []))
        return [n for n in names if not os.path.exists(self.manuscript(n))]

    # ---- source tree -------------------------------------------------------

    def baseline_path(self, name: str) -> str:
        """A configured baseline file, scoped to this edition: two floors, two texts."""
        rel = self.baselines.get(name)
        if not rel:
            raise ConfigError(f"config.json: missing [baselines].{name}")
        # The map names the file, not the directory: the floors live in the book's own
        # `baselines/` (one book, one set of floors), and a value that names a directory
        # of its own is taken relative to the book root.
        leaf = os.path.basename(rel)
        rel = os.path.join(os.path.dirname(rel), leaf) if os.path.dirname(rel) else leaf
        # This book's current floors: the map names the file, `baseline_dir()` places it.
        folder = self.baseline_dir()
        leaf = os.path.basename(rel)
        return (
            os.path.join(folder, self.edition, leaf) if self.edition else os.path.join(folder, leaf)
        )

    def source_roots(self) -> list[dict[str, str]]:
        """Every source tree this book digests, in declaration order.

        A single ``src_main`` is one root labelled ``main``; ``roots[]`` carries one
        entry per tree. Labels must be unique — the inventory, the coordinate report
        and the logs key on them, and two trees sharing a label is indistinguishable
        from one tree digested twice.
        """
        declared = self.sources.get("roots")
        if declared:
            roots: list[dict[str, str]] = []
            seen: set[str] = set()
            for entry in declared:
                if not isinstance(entry, dict):
                    raise ConfigError("config.json: [sources].roots 的每一项都应是对象")
                label = str(entry.get("label") or "").strip()
                path = str(entry.get("path") or "").strip()
                if not label or not path:
                    raise ConfigError("config.json: [sources].roots 需要 label 与 path")
                if label in seen:
                    raise ConfigError(f"config.json: [sources].roots 的 label 重复：{label}")
                seen.add(label)
                roots.append(
                    {
                        "label": label,
                        "path": path,
                        "language": str(entry.get("language") or ""),
                        "version": str(entry.get("version") or ""),
                    }
                )
            return roots
        rel = self.sources.get("src_main")
        if not rel:
            raise ConfigError("config.json: missing [sources].src_main")
        return [
            {
                "label": "main",
                "path": str(rel),
                "language": "",
                "version": str(self.sources.get("version") or ""),
            }
        ]

    def srcref_dir(self) -> str:
        """Where cloned repositories live (``[paths].srcref``, default data/srcref)."""
        return self._rel("srcref", os.path.join("data", "srcref"))

    def source_repo(self) -> str:
        """The git URL this book reads from, when it reads one."""
        return str(self.sources.get("repo") or "")

    def source_ref(self) -> str:
        """Branch, tag or commit to check out (default: the clone's HEAD)."""
        return str(self.sources.get("ref") or "")

    def clone_target(self, repo: str | None = None) -> str:
        """Directory a repository is cloned into: ``<srcref>/<owner>__<name>``."""
        url = (repo if repo is not None else self.source_repo()).strip()
        if not url:
            return ""
        slug = url.rstrip("/").removesuffix(".git")
        parts = [part for part in slug.replace(":", "/").split("/") if part]
        name = "__".join(parts[-2:]) if len(parts) >= 2 else parts[-1]
        return os.path.join(self.srcref_dir(), name)

    def source_tree(self, key: str) -> str:
        """Absolute path of a configured source location.

        ``src_main`` means the first root, so every caller written for a single tree
        keeps working; any other key is a root label.
        """
        if self.source_repo() and key in ("src_main", "main"):
            target = self.clone_target()
            if not os.path.isdir(target):
                raise ConfigError(
                    f"[sources].repo 已声明但还没有克隆：{target}；"
                    "先运行 python bookwright/src/python/core/fetch_source.py"
                )
            return os.path.normpath(target)
        if key in ("src_main", "main"):
            # Source trees belong to the tree (they sit beside the toolchain), not to
            # the book directory: a book inside a container must not read them as
            # relative to itself.
            root = self.source_roots()[0]
            return os.path.normpath(os.path.join(self.tree_root, root["path"]))
        for root in self.source_roots():
            if root["label"] == key:
                return os.path.normpath(os.path.join(self.tree_root, root["path"]))
        rel = self.sources.get(key)
        if not rel:
            raise ConfigError(f"config.json: missing [sources].{key}")
        return os.path.normpath(os.path.join(self.tree_root, rel))

    def source_languages(self) -> list[str]:
        """Source languages to digest (base.json [sources].languages).

        No default language: a book that names none has not said what to analyse, and
        guessing one would make every unconfigured book claim that ecosystem — the
        coupling this configuration exists to avoid.
        """
        raw = self.sources.get("languages") or []
        return [str(item) for item in raw]

    def source_suffixes(self) -> list[str]:
        """File suffixes for every configured source language (empty when none is)."""
        mapping = self.sources.get("suffixes") or {}
        found = [mapping[lang] for lang in self.source_languages() if lang in mapping]
        return sorted(set(found))

    def key_file(self) -> str:
        """Local secret file (gitignored); env vars still win over it."""
        return self.config_path("llm_key.json")

    def llm_ingest_prose(self) -> bool:
        """Whether source -> manuscript may use the LLM for prose sections."""
        return bool((self.cfg.get("llm") or {}).get("ingest_prose", False))


# ---- the active book -------------------------------------------------------

# Resolved once at import (that is what the old constants did), but the Config
# itself is built on first use: a missing book then raises where a caller can
# catch it instead of aborting the import.
_IMPORT_ROOT = discover_root()
_ACTIVE: Config | None = None


def current() -> Config:
    """The book the module-level helpers resolve against."""
    global _ACTIVE
    if _ACTIVE is None:
        _ACTIVE = Config(_IMPORT_ROOT)
    return _ACTIVE


def reset(cfg: Config | None = None) -> None:
    """Rebind the active book for the rest of the process (None → rediscover)."""
    global _ACTIVE
    _ACTIVE = cfg


@contextlib.contextmanager
def use(cfg: Config) -> Iterator[Config]:
    """Read a different book for the duration of the block."""
    global _ACTIVE
    previous, _ACTIVE = _ACTIVE, cfg
    try:
        yield cfg
    finally:
        _ACTIVE = previous


def app_name() -> str:
    """Product name of the toolchain (logs, CLI, TUI, Web)."""
    from lib._version import APP_NAME

    return APP_NAME


def app_name_zh() -> str:
    """Chinese product name (shown next to the English one)."""
    from lib._version import APP_NAME_ZH

    return APP_NAME_ZH


def app_title() -> str:
    """One-line product title including the tool version."""
    from lib._version import APP_TITLE, TOOL_VERSION

    return f"{APP_TITLE} v{TOOL_VERSION}"


# ---- module attributes that follow the active book -------------------------

# Every public Config method is reachable as ``_config.<method>``: the module
# attribute is the active book's bound method, so tools keep the call they had
# before the book became an object.
_CALLABLES = frozenset(name for name in dir(Config) if not name.startswith("_"))

_ALIASES = {
    "BOOK_ROOT": lambda c: c.root,
    # The tree that holds this toolchain: `src/python`, `scripts`, `docs`, `.venv`,
    # `logs`, `README.md`. In a single-book tree it is the book root; in a container
    # it is the checkout, and the two are not interchangeable.
    "TOOLCHAIN_ROOT": lambda c: c.tree_root,
    "BOOK_DIR": lambda c: c.book_dir,
    "CONFIG_PATH": lambda c: c.book_toml,
    "CONFIG_DIR": lambda c: c.config_dir,
    "BASE_POLICY_PATH": lambda c: c.base_policy_path,
    "STYLE_POLICY_PATH": lambda c: c.style_policy_path,
    "POLICY_PATH": lambda c: c.policy_path,
    "MANUSCRIPT_DIR": lambda c: c.manuscript_dir,
    "DIST_DIR": lambda c: c.dist_dir,
    "DOCS_DIR": lambda c: c.docs_dir,
    "LANGUAGE_DIR": lambda c: c.language_dir,
    "LANGUAGE_CODE": lambda c: c.language_code,
    "TEMPLATES_PATH": lambda c: c.templates_path,
    "MERGED_NAME": lambda c: c.merged_name,
    "TITLE": lambda c: c.title,
    "VERSION": lambda c: c.version,
    "POLICY": lambda c: c.policy,
    "BASE_POLICY": lambda c: c.base_policy,
    "STYLE_POLICY": lambda c: c.style_policy,
    "THRESHOLDS": lambda c: c.thresholds,
    "SECTIONS": lambda c: c.sections,
    "SOURCES": lambda c: c.sources,
    "CAPTIONS": lambda c: c.captions,
    "DIAGRAMS": lambda c: c.diagrams,
    "BASELINES": lambda c: c.baselines,
    "REQUIRED_SECTIONS": lambda c: c.required_sections(),
    "PROJECT": lambda c: c.project_map,
    "_CFG": lambda c: c.cfg,
}


def __getattr__(name: str):
    """Resolve the historical constants and helpers against the active book."""
    resolver = _ALIASES.get(name)
    if resolver is not None:
        return resolver(current())
    if name in _CALLABLES:
        return getattr(current(), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_ALIASES) | set(_CALLABLES))
