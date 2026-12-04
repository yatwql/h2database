#!/usr/bin/env python3
"""The shapes a management document and its archive share.

`audit/doc_archive.py` judges the archive, `core/docs_archive.py` writes it, and the
layer matrix keeps `core` from importing `audit` — so a shape both of them read lives
here, once, instead of being spelled in each.
"""

from __future__ import annotations

import re

# `v0.3` — a version directory under docs/archive/
VERSION_DIR_RE = re.compile(r"^v(\d+)\.(\d+)$")
# `## [0.3] - 2026-11-30` — one released section of the changelog
LIVE_SECTION_RE = re.compile(r"^## \[([^\]]+)\][^\n]*$", re.M)
# `### 本版本已修复（0.3）` — the ledger block a release files away
LIVE_RF_RE = re.compile(r"^### 本版本已修复[（(]([^)）]+)[)）][^\n]*$", re.M)
# `### 本版本已完成（0.4-dev）` — the plan block a release files away
LIVE_PLAN_RE = re.compile(r"^### 本版本已完成[（(]([^)）]+)[)）][^\n]*$", re.M)
# `## 已修复` / `## 已完成` — the same two blocks before a version is named in the
# heading. The live documents carry the unversioned heading while a version is in
# flight, so the archive has to recognise both shapes or it cannot cut anything.
LIVE_RF_SECTION_RE = re.compile(r"^## 已修复[^\n]*$", re.M)
LIVE_PLAN_SECTION_RE = re.compile(r"^## 已完成[^\n]*$", re.M)
