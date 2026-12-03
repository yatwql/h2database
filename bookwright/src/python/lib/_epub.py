#!/usr/bin/env python3
"""The one shape an EPUB reader needs: which document inside the archive is a chapter."""

from __future__ import annotations

import re

CHAPTER_FILE_RE = re.compile(r".*/ch\d+\.xhtml$")
