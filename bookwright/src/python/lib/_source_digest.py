#!/usr/bin/env python3
"""The content identity of a digested source tree: the bytes read, not the label.

A declared version is the tree's own label and stays put while its files change, so
two readings taken against the same version can describe different code. This module
names the bytes instead: ``<path relative to the root>:<size>:<sha256 of the bytes>``
for every file the digest read, sorted, hashed again and cut to eight hex characters.

Neither git nor file timestamps take part: the analyzed tree need not be a repository,
a commit id knows nothing about an uncommitted working tree, and an mtime moves when
nothing was edited.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Iterable

DIGEST_CHARS = 8
"""How much of the hash is kept: enough to tell two trees apart, short enough to print."""


def file_row(root: str, path: str) -> str:
    """`<rel>:<size>:<sha256>` for one file; '' when it could not be read.

    A file the walk listed but the read failed on was not read, so it stays out of the
    identity instead of entering it with a made-up hash.
    """
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        return ""
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    return f"{rel}:{len(data)}:{hashlib.sha256(data).hexdigest()}"


def tree_digest(root: str, paths: Iterable[str]) -> str:
    """sha256 over the sorted rows, first ``DIGEST_CHARS`` hex characters.

    Sorted rows, not the order a walk happened to produce: the same directory read
    twice, on any filesystem, has to answer the same string. '' when nothing was read,
    so a book with no tree is not given an identity it does not have.
    """
    rows = sorted(row for row in (file_row(root, path) for path in paths) if row)
    if not rows:
        return ""
    return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()[:DIGEST_CHARS]
