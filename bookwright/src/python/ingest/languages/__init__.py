"""Language analyzers: one module per supported source language.

Registry contract: every analyzer exposes ``name``, ``suffixes``,
``capabilities`` and ``analyze(root) -> inventory``. Adding a language means
adding one module and one registry entry; nothing else in the pipeline changes.
"""

from __future__ import annotations

import os

from ingest.languages._base import Analyzer, Capabilities, Module, Unit  # noqa: F401
from ingest.languages.c import CAnalyzer
from ingest.languages.go import GoAnalyzer
from ingest.languages.java import JavaAnalyzer
from ingest.languages.kotlin import KotlinAnalyzer
from ingest.languages.python import PythonAnalyzer
from ingest.languages.rust import RustAnalyzer
from lib import _sourceclass

ANALYZERS: dict[str, type[Analyzer]] = {
    "java": JavaAnalyzer,
    "python": PythonAnalyzer,
    "rust": RustAnalyzer,
    "kotlin": KotlinAnalyzer,
    "go": GoAnalyzer,
    "c": CAnalyzer,
}


def get(name: str) -> Analyzer:
    """Instantiate an analyzer by language name."""
    try:
        return ANALYZERS[name]()
    except KeyError as exc:
        raise SystemExit(
            f"error: unsupported language {name!r}; known: {', '.join(sorted(ANALYZERS))}"
        ) from exc


def capability_matrix() -> dict[str, dict]:
    """Declared capability row per registered language, derived from the registry."""
    matrix: dict[str, dict] = {}
    for language, analyzer in sorted(ANALYZERS.items()):
        capabilities = analyzer.capabilities
        if capabilities is None:
            raise SystemExit(f"error: language {language!r} declares no capability matrix")
        matrix[language] = capabilities.as_dict()
    return matrix


def detect(root: str) -> str:
    """Guess the language of ``root`` from the file suffixes it contains."""
    # derived from the registry, so a new analyzer is detectable the moment it
    # is registered instead of needing a second list kept in step by hand
    suffixes = {
        suffix: name for name, analyzer in ANALYZERS.items() for suffix in analyzer.suffixes
    }
    counts: dict[str, int] = {}
    for _dirpath, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not _sourceclass.is_artifact_dir(d))
        for name in files:
            language = suffixes.get(os.path.splitext(name)[1])
            if language:
                counts[language] = counts.get(language, 0) + 1
    if not counts:
        raise SystemExit(f"error: no known source files under {root}")
    return max(counts, key=lambda key: counts[key])
