#!/usr/bin/env python3
"""Rust analyzer: modules from files, top-level items, module-path dependencies.

Rust items are recognized at brace depth 0 only: an associated `type` or a
`static` inside a function body is not a module item. A `#[cfg(test)]` item is
masked before parsing so test helpers, imports, panics and asserts never leak
into the production inventory. Each unit carries its own declaration span and
its own API surface; type APIs come from inherent `impl` methods, trait APIs
from the trait's declarations, and free functions are units themselves.
"""

from __future__ import annotations

import os
import re

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
from ingest.languages._syntax import (
    INVARIANT_LIMIT,
    INVARIANT_WORDS,
    LexicalSpec,
    clip_text,
    comment_invariants,
    doc_before,
    first_quoted,
    scan,
)
from lib import _fsutil, _sourceclass

ITEM_RE = re.compile(
    r"^[ \t]*(?:pub(?:\s*\([^)]*\))?\s+)?"
    r"(?:(?:unsafe|async|default|extern)\b\s*)*"
    r"(?:const\s+(?=fn\b))?"
    r"(?P<kw>fn|struct|enum|trait|union|type|const|static)\b"
    r"(?:\s+(?P<name>[A-Za-z_]\w*))?"
)
IMPL_RE = re.compile(r"^[ \t]*impl\b")
METHOD_RE = re.compile(
    r"^[ \t]*(?P<vis>pub(?:\s*\([^)]*\))?\s+)?"
    r"(?:(?:unsafe|async|default|extern)\b\s*)*"
    r"(?:const\s+)?fn\s+(?P<name>[A-Za-z_]\w*)"
)
TRAIT_METHOD_RE = re.compile(
    r"^[ \t]*(?:(?:unsafe|async|default|extern)\b\s*)*(?:const\s+)?fn\s+(?P<name>[A-Za-z_]\w*)"
)
FN_DECL_RE = re.compile(
    r"^[ \t]*(?:pub(?:\s*\([^)]*\))?\s+)?"
    r"(?:(?:unsafe|async|default|extern)\b\s*)*"
    r"(?:const\s+)?fn\s+(\w+)"
)
USE_RE = re.compile(
    r"^[ \t]*(?:pub(?:\s*\([^)]*\))?\s+)?use\s+(?P<body>[^;]+);",
    re.MULTILINE,
)
CFG_TEST_RE = re.compile(r"#\s*\[\s*cfg\s*\([^]]*\btest\b[^]]*\)\s*\]")
CFG_ITEM_RE = re.compile(
    r"\s*(?:#\s*\[[^]]*\]\s*)*(?:pub(?:\s*\([^)]*\))?\s+)?"
    r"(?:(?:unsafe|async|default|extern)\b\s*)*(?:const\s+)?"
    r"(?P<kw>mod|fn|struct|enum|trait|union|type|const|static|use|impl|macro_rules)\b"
)
PANIC_RE = re.compile(r"\bpanic!\s*\(")
ASSERT_RE = re.compile(r"\bassert(?:_eq|_ne)?!\s*\((.*)\)")


# A path-qualified call: `Type::method(`, `crate::module::function(`, a
# turbofish `Type::<T>::method(` and a trailing `method::<T>(`. The adapter
# keeps the label the shared call model resolves: an associated call keeps its
# owner (`Type.method`), a module-qualified free function keeps its own name.
# Generic arguments may nest bracketed const generics (`<[u8; 4]>`) and
# parenthesised `fn(…) -> …` types, so the inner pattern allows two nested
# angle levels and treats `->` as content rather than a closer.
def _generic_body(depth: int) -> str:
    atom = r"(?:->|=>|\[[^\[\]]*\]|\([^()]*\)|[^<>{};()\[\]])"
    if depth <= 0:
        return f"{atom}*"
    return f"(?:{atom}|<{_generic_body(depth - 1)}>)*"


_GENERIC = rf"<{_generic_body(2)}>"
CALL_RE = re.compile(
    rf"(?<![\w.])((?:[A-Za-z_]\w*\s*::\s*(?:{_GENERIC}\s*::\s*)?)+)"
    rf"(?P<name>[A-Za-z_]\w*)(?:\s*::\s*{_GENERIC})?\s*\("
)
DOC_ATTR_RE = re.compile(r'#!\[doc\s*=\s*"((?:[^"\\]|\\.)*)"\s*\]')
BRACE_KINDS = frozenset({"fn", "struct", "enum", "trait", "union"})
SEMICOLON_KINDS = frozenset({"const", "static", "type"})


def _rust_literal_end(text: str, i: int) -> int | None:
    """End of a Rust raw string or character literal starting at ``i``.

    Lifetimes (`'a`) are left as code: only a closing quote right after a
    single character or an escape sequence is a character literal.
    """
    ch = text[i]
    if ch == "r":
        j, hashes = i + 1, 0
        while j < len(text) and text[j] == "#":
            hashes += 1
            j += 1
        if j >= len(text) or text[j] != '"':
            return None
        closing = '"' + "#" * hashes
        end = text.find(closing, j + 1)
        return len(text) if end < 0 else end + len(closing)
    if ch != "'" or i + 1 >= len(text):
        return None
    if text[i + 1] == "\\":
        j = i + 2
        while j < len(text) and text[j] != "\n" and j < i + 16:
            if text[j] == "'":
                return j + 1
            j += 1
        return None
    if i + 2 < len(text) and text[i + 2] == "'":
        return i + 3
    return None


_SPEC = LexicalSpec(
    strings=('"',),
    literal_end=_rust_literal_end,
    nested_block_comments=True,
)


def _line_starts(text: str) -> list[int]:
    starts = [0]
    for index, char in enumerate(text):
        if char == "\n":
            starts.append(index + 1)
    return starts


def _line_of(starts: list[int], offset: int) -> int:
    """1-based line number of a character offset."""
    lo, hi = 0, len(starts)
    while lo < hi:
        mid = (lo + hi) // 2
        if starts[mid] <= offset:
            lo = mid + 1
        else:
            hi = mid
    return max(1, lo)


def _matching_brace(code: str, start: int) -> int:
    depth = 0
    for index in range(start, len(code)):
        char = code[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
    return len(code) - 1


def _semicolon_end(code: str, start: int) -> int:
    """Offset just past the top-level `;` ending a declaration or use item."""
    paren = bracket = brace = 0
    for index in range(start, len(code)):
        char = code[index]
        if char == "(":
            paren += 1
        elif char == ")":
            paren = max(0, paren - 1)
        elif char == "[":
            bracket += 1
        elif char == "]":
            bracket = max(0, bracket - 1)
        elif char == "{":
            brace += 1
        elif char == "}":
            brace = max(0, brace - 1)
        elif char == ";" and paren == 0 and bracket == 0 and brace == 0:
            return index + 1
    return len(code)


def _brace_end(code: str, start: int) -> int:
    """Offset just past a body declaration's matching `}`, or its terminating `;`."""
    paren = bracket = 0
    for index in range(start, len(code)):
        char = code[index]
        if char == "(":
            paren += 1
        elif char == ")":
            paren = max(0, paren - 1)
        elif char == "[":
            bracket += 1
        elif char == "]":
            bracket = max(0, bracket - 1)
        elif char == "{" and paren == 0 and bracket == 0:
            return _matching_brace(code, index) + 1
        elif char == ";" and paren == 0 and bracket == 0:
            return index + 1
    return len(code)


def _item_end(code: str, start: int, kind: str) -> int:
    if kind in SEMICOLON_KINDS:
        return _semicolon_end(code, start)
    return _brace_end(code, start)


def _merge_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _cfg_test_spans(code: str) -> list[tuple[int, int]]:
    """Character ranges of every `#[cfg(test)]` item, attributes included."""
    spans: list[tuple[int, int]] = []
    for match in CFG_TEST_RE.finditer(code):
        rest = code[match.end() :]
        item = CFG_ITEM_RE.match(rest)
        if not item:
            continue
        keyword = item.group("kw")
        keyword_pos = match.end() + item.start("kw")
        kind = "fn" if keyword == "macro_rules" else keyword
        if keyword == "use" or keyword == "mod" or keyword == "impl":
            end = (
                _semicolon_end(code, keyword_pos)
                if keyword == "use"
                else _brace_end(code, keyword_pos)
            )
        elif kind in BRACE_KINDS or kind in SEMICOLON_KINDS:
            end = _item_end(code, keyword_pos, kind)
        else:
            end = _brace_end(code, keyword_pos)
        spans.append((match.start(), end))
    return _merge_spans(spans)


def _mask_ranges(text: str, ranges: list[tuple[int, int]]) -> str:
    if not ranges:
        return text
    chars = list(text)
    for start, end in ranges:
        for index in range(max(0, start), min(len(chars), end)):
            if chars[index] != "\n":
                chars[index] = " "
    return "".join(chars)


def _production_text(
    text: str,
) -> tuple[str, tuple[str, list[tuple[int, str, bool]]]]:
    """Blank `#[cfg(test)]` items, then blank comments/literals and collect comments."""
    code0, _comments0 = scan(text, _SPEC)
    masked = _mask_ranges(text, _cfg_test_spans(code0))
    return masked, scan(masked, _SPEC)


def _module_doc(text: str) -> str:
    """Module doc from leading ``//!`` comments or ``#![doc = "..."]``."""
    parts: list[str] = []
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("//!"):
            parts.append(stripped[3:].strip())
            continue
        if stripped.startswith("#!["):
            match = DOC_ATTR_RE.match(stripped)
            if match:
                parts.append(match.group(1).replace('\\"', '"').replace("\\\\", "\\"))
            continue
        break
    return first_sentence(" ".join(parts))


def _item_doc(text: str, comments: list, line: int, fallback: str) -> str:
    """Declaration doc, looking past attributes between doc and declaration."""
    raw_lines = text.split("\n")
    probe = line
    while probe > 1:
        above = raw_lines[probe - 2].strip()
        if above.startswith("#["):
            probe -= 1
            continue
        break
    return first_sentence(doc_before(text, comments, probe, doc_markers="/!")) or fallback


def _impl_target(header: str) -> str:
    """Local type name of an inherent `impl Type { ... }` header, else ''."""
    rest = " ".join(header.split())[len("impl") :].strip()
    if rest.startswith("<"):
        depth = 0
        cut = -1
        for index, char in enumerate(rest):
            if char == "<":
                depth += 1
            elif char == ">" and (index == 0 or rest[index - 1] != "-"):
                depth -= 1
                if depth == 0:
                    cut = index + 1
                    break
        if cut > 0:
            rest = rest[cut:].strip()
    if " for " in f" {rest} ":
        return ""
    if " where " in f" {rest} ":
        rest = rest.split(" where ", 1)[0].strip()
    match = re.match(r"(?:[A-Za-z_]\w*::)*([A-Za-z_]\w*)", rest)
    return match.group(1) if match else ""


def _scan_items(code: str) -> list[dict]:
    """Top-level items at brace depth 0, with declaration spans."""
    starts = _line_starts(code)
    items: list[dict] = []
    depth = 0
    for index, line in enumerate(code.split("\n")):
        if depth == 0:
            match = ITEM_RE.match(line)
            if match and match.group("name"):
                kind = match.group("kw")
                offset = starts[index]
                end = _item_end(code, offset, kind)
                items.append(
                    {
                        "kind": kind,
                        "name": match.group("name"),
                        "line": index + 1,
                        "offset": offset,
                        "end": end,
                        "span": max(1, _line_of(starts, max(offset, end - 1)) - index),
                        "public": bool(re.match(r"^[ \t]*pub(?:\s*\([^)]*\))?\b", line)),
                    }
                )
        depth += line.count("{") - line.count("}")
        depth = max(0, depth)
    return items


def _depth_by_line(code: str) -> list[int]:
    depths: list[int] = []
    depth = 0
    for line in code.split("\n"):
        depths.append(depth)
        depth = max(0, depth + line.count("{") - line.count("}"))
    return depths


def _impl_methods(code: str, depths: list[int]) -> dict[str, dict[str, int]]:
    """Public inherent `impl` methods by target type name."""
    starts = _line_starts(code)
    methods: dict[str, dict[str, int]] = {}
    for index, line in enumerate(code.split("\n")):
        if depths[index] != 0 or not IMPL_RE.match(line):
            continue
        open_brace = code.find("{", starts[index])
        if open_brace < 0:
            continue
        header = code[starts[index] : open_brace]
        target = _impl_target(header)
        if not target:
            continue
        close_brace = _matching_brace(code, open_brace)
        first_line = _line_of(starts, open_brace) + 1
        last_line = _line_of(starts, close_brace)
        for lineno in range(first_line, last_line):
            if depths[lineno - 1] != 1:
                continue
            match = METHOD_RE.match(code.split("\n")[lineno - 1])
            if match and match.group("vis"):
                methods.setdefault(target, {}).setdefault(match.group("name"), lineno)
    return methods


def _trait_methods(code: str, depths: list[int], item: dict) -> dict[str, int]:
    """Method declarations directly inside a trait body."""
    starts = _line_starts(code)
    open_brace = code.find("{", item["offset"])
    if open_brace < 0 or open_brace >= item["end"]:
        return {}
    close_brace = _matching_brace(code, open_brace)
    first_line = _line_of(starts, open_brace) + 1
    last_line = _line_of(starts, close_brace)
    methods: dict[str, int] = {}
    for lineno in range(first_line, last_line):
        if depths[lineno - 1] != 1:
            continue
        match = TRAIT_METHOD_RE.match(code.split("\n")[lineno - 1])
        if match:
            methods.setdefault(match.group("name"), lineno)
    return methods


def _use_paths(body: str) -> list[list[str]]:
    """Expand a `use` body into full path segment lists."""
    return _expand_use([], " ".join(body.split()))


def _split_commas(text: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    for char in text:
        if char == "{":
            depth += 1
        elif char == "}":
            depth = max(0, depth - 1)
        if char == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    return parts


def _expand_use(prefix: list[str], expr: str) -> list[list[str]]:
    expr = expr.strip()
    if not expr:
        return []
    brace = expr.find("{")
    if brace >= 0:
        depth = 0
        end = len(expr) - 1
        for index in range(brace, len(expr)):
            if expr[index] == "{":
                depth += 1
            elif expr[index] == "}":
                depth -= 1
                if depth == 0:
                    end = index
                    break
        before = expr[:brace].strip()
        base = [part for part in before.replace(" ", "").split("::") if part]
        new_prefix = prefix + base
        paths: list[list[str]] = []
        for entry in _split_commas(expr[brace + 1 : end]):
            entry = entry.strip()
            if not entry:
                continue
            if entry in ("self", "*"):
                if new_prefix:
                    paths.append(new_prefix)
                continue
            paths.extend(_expand_use(new_prefix, entry))
        return paths
    path = re.split(r"\s+as\s+", expr.strip())[0].strip()
    if path == "self":
        return [prefix] if prefix else []
    if path == "*":
        return [prefix] if prefix else []
    parts = [part for part in path.replace(" ", "").split("::") if part]
    if parts and parts[-1] == "*":
        parts = parts[:-1]
    if not parts:
        return []
    return [prefix + parts]


def _use_statements(code: str) -> list[dict]:
    statements: list[dict] = []
    for match in USE_RE.finditer(code):
        paths = _use_paths(match.group("body"))
        if paths:
            statements.append(
                {
                    "module": "::".join(paths[0]),
                    "paths": ["::".join(path) for path in paths],
                }
            )
    return statements


def _strip_generic_args(path: str) -> str:
    """Remove generic argument lists from a path, leaving its `::` segments."""
    out: list[str] = []
    depth = 0
    i = 0
    while i < len(path):
        if depth and path.startswith("->", i):
            i += 2
            continue
        char = path[i]
        if char == "<":
            depth += 1
        elif char == ">" and depth:
            depth -= 1
        elif depth == 0:
            out.append(char)
        i += 1
    return "".join(out)


def _call_label(path: str, name: str) -> str:
    """Call label for a path-qualified call in the tree's `Type.method` shape.

    `crate::core::Engine::build` names an associated function of `Engine`; a
    lowercase module segment before the function (`crate::core::run`) is not a
    class, so the free function is named on its own. Generic arguments before
    the final segment or on a trailing turbofish are stripped before the owner
    is read; `Self` calls stay inside the entry method and are dropped.
    """
    segments = []
    for part in _strip_generic_args(path).split("::"):
        part = part.strip()
        if not part:
            continue
        segments.append(part)
    owner = segments[-1] if segments else ""
    if not owner or owner == "Self":
        return ""
    if owner[0].isupper():
        return f"{owner}.{name}"
    return name


def _facts(
    text: str, code: str, comments: list, rel: str
) -> tuple[list[dict], list[dict], list[dict]]:
    raw_lines = text.split("\n")
    code_lines = code.split("\n")
    failures: list[dict] = []
    invariants: list[dict] = []
    calls: list[dict] = []
    declarations: list[tuple[int, str]] = []
    for lineno, line in enumerate(code_lines, start=1):
        raw = raw_lines[lineno - 1] if lineno - 1 < len(raw_lines) else line
        declared = FN_DECL_RE.match(line)
        if declared:
            declarations.append((lineno, declared.group(1)))
        if PANIC_RE.search(line):
            failures.append(
                {
                    "type": "panic",
                    "mode": "panic",
                    "reason": first_quoted(raw),
                    "rel": rel,
                    "line": lineno,
                }
            )
        assertion = ASSERT_RE.search(line)
        if assertion:
            invariants.append(
                {
                    "kind": "assert",
                    "text": clip_text(assertion.group(1).strip(), INVARIANT_LIMIT),
                    "rel": rel,
                    "line": lineno,
                }
            )
    starts = _line_starts(code)
    seen_calls: set[tuple[str, int, str]] = set()
    for call in CALL_RE.finditer(code):
        path = call.group(1)
        name = call.group("name")
        label = _call_label(path, name)
        if not label:
            continue
        lineno = _line_of(starts, call.start("name"))
        entry, entry_line = "", 0
        for declared_line, declared_name in declarations:
            if declared_line > lineno:
                break
            entry, entry_line = declared_name, declared_line
        if not entry or label == entry:
            continue
        if "." in label and label.split(".", 1)[0] == entry:
            continue
        key = (entry, lineno, label)
        if key in seen_calls:
            continue
        seen_calls.add(key)
        calls.append(
            {
                "entry": entry,
                "entry_line": entry_line,
                "call": label,
                "line": lineno,
                "rel": rel,
            }
        )
    invariants.extend(comment_invariants(comments, rel, INVARIANT_WORDS))
    invariants.sort(key=lambda row: row["line"])
    return failures, invariants, calls


def _crate_root_rel(root: str, paths: list[str]) -> str:
    candidates: list[tuple[int, int, str]] = []
    for path in paths:
        if os.path.basename(path) not in ("lib.rs", "main.rs"):
            continue
        rel = os.path.relpath(os.path.dirname(path), root).replace(os.sep, "/")
        if rel == ".":
            rel = ""
        candidates.append((rel.count("/") if rel else 0, len(rel), rel))
    if not candidates:
        return ""
    candidates.sort()
    return candidates[0][2]


def _crate_names(root: str) -> set[str]:
    path = os.path.join(root, "Cargo.toml")
    if not os.path.isfile(path):
        return set()
    names: set[str] = set()
    section = ""
    try:
        text = _fsutil.read_text_raw(path)
    except OSError:
        return names
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1].strip()
            continue
        if section not in ("package", "lib"):
            continue
        match = re.match(r'name\s*=\s*"([^"]+)"', stripped)
        if match:
            names.add(match.group(1))
    return names


def _module_tuple(rel: str, src_root_rel: str) -> tuple[str, ...]:
    if src_root_rel and (rel == src_root_rel or rel.startswith(src_root_rel + "/")):
        sub = rel[len(src_root_rel) :].lstrip("/")
        in_crate = True
    else:
        sub = rel
        in_crate = False
    parts = [part for part in sub.split("/") if part]
    if not parts:
        return ()
    stem = parts[-1][:-3] if parts[-1].endswith(".rs") else parts[-1]
    parts = parts[:-1] + [stem]
    if in_crate and len(parts) == 1 and stem in ("lib", "main"):
        return ()
    if parts[-1] == "mod":
        parts = parts[:-1]
    if stem in ("lib", "main") and not in_crate and len(parts) == 1:
        return ()
    return tuple(parts)


def _resolve_base(
    base: tuple[str, ...], rest: list[str], modules: dict[tuple[str, ...], str], *, allow_base: bool
) -> str | None:
    acc = base
    best: tuple[str, ...] | None = None
    for segment in rest:
        if segment in ("", "*"):
            continue
        candidate = acc + (segment,)
        if candidate in modules:
            acc = candidate
            best = candidate
        else:
            break
    if best is not None:
        return modules[best]
    if allow_base and base and base in modules:
        return modules[base]
    return None


def _resolve_import(
    raw: str,
    current: tuple[str, ...],
    modules: dict[tuple[str, ...], str],
    crate_names: set[str],
) -> str | None:
    segments = [part for part in raw.split("::") if part]
    if not segments:
        return None
    first = segments[0]
    if first == "crate" or first in crate_names:
        return _resolve_base((), segments[1:], modules, allow_base=True)
    if first == "self":
        return _resolve_base(current, segments[1:], modules, allow_base=True)
    if first == "super":
        base = current
        index = 0
        while index < len(segments) and segments[index] == "super":
            base = base[:-1] if base else ()
            index += 1
        return _resolve_base(base, segments[index:], modules, allow_base=True)
    for base in (current, ()):
        resolved = _resolve_base(base, segments, modules, allow_base=False)
        if resolved is not None:
            return resolved
    return None


def _unit_api(
    kind: str, name: str, public: bool, impl_methods: dict, trait_methods: dict
) -> tuple[list[str], dict[str, int], str]:
    if kind == "fn":
        return ([name] if public else [], {}, "function")
    if kind == "trait":
        methods = trait_methods.get(name, {})
        return sorted(methods), dict(sorted(methods.items())), "trait"
    if kind in ("struct", "enum", "union"):
        methods = impl_methods.get(name, {})
        return sorted(methods), dict(sorted(methods.items())), kind
    if kind == "type":
        return [], {}, "type"
    return [], {}, kind


def _build_units(
    items: list[dict],
    code: str,
    depths: list[int],
    masked: str,
    comments: list,
    summary: str,
    base: str,
    rel: str,
) -> list[Unit]:
    impl_methods = _impl_methods(code, depths)
    trait_methods = {
        item["name"]: _trait_methods(code, depths, item)
        for item in items
        if item["kind"] == "trait"
    }
    units: list[Unit] = []
    for item in items:
        kind, name = item["kind"], item["name"]
        api, api_lines, unit_kind = _unit_api(
            kind, name, item["public"], impl_methods, trait_methods
        )
        if kind == "fn" and item["public"]:
            api_lines = {name: item["line"]}
        units.append(
            Unit(
                name=name,
                file=base,
                lines=item["span"],
                public=item["public"],
                kind=unit_kind,
                summary=_item_doc(masked, comments, item["line"], summary),
                api=api,
                api_lines=api_lines,
                rel=rel,
                line=item["line"],
            )
        )
    return units


IMPL_FOR_RE = re.compile(
    r"\bimpl(?:\s*<[^>{}]*>)?\s+([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\s+for\s+"
    r"([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)"
)


def _interface_impls(root: str, paths: list[str], analyzer: RustAnalyzer) -> dict[str, list[dict]]:
    traits: dict[str, dict[str, set[str]]] = {}
    impls: dict[str, dict[str, set[str]]] = {}
    for path in paths:
        text = _fsutil.read_text_raw(path)
        _masked, (code, _comments) = _production_text(text)
        package = analyzer.package_of(root, path)
        items = _scan_items(code)
        depths = _depth_by_line(code)
        bucket = traits.setdefault(package, {})
        for item in items:
            if item["kind"] == "trait":
                bucket[item["name"]] = set(_trait_methods(code, depths, item))
        for match in IMPL_FOR_RE.finditer(code):
            trait = match.group(1).split("::")[-1]
            owner = match.group(2).split("::")[-1]
            impls.setdefault(package, {}).setdefault(trait, set()).add(owner)
    out: dict[str, list[dict]] = {}
    for package, table in traits.items():
        rows: list[dict] = []
        for trait, methods in sorted(table.items()):
            owners = sorted(impls.get(package, {}).get(trait, set()))
            if owners and methods:
                rows.append(
                    {
                        "interface": trait,
                        "methods": sorted(methods),
                        "implementers": owners,
                    }
                )
        if rows:
            out[package] = rows
    return out


class RustAnalyzer(Analyzer):
    """Digest a Rust tree (modules from directories, top-level items)."""

    name = "rust"
    suffixes = (".rs",)
    invariant_words = INVARIANT_WORDS

    def package_of(self, root: str, path: str) -> str:
        rel = os.path.dirname(os.path.relpath(path, root))
        return rel.replace(os.sep, "::") or "root"

    def tree_context(self, root: str) -> object:
        paths = self.discover(root)
        src_root_rel = _crate_root_rel(root, paths)
        modules: dict[tuple[str, ...], str] = {}
        module_of: dict[str, tuple[str, ...]] = {}
        by_package: dict[str, list[str]] = {}
        for path in paths:
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            package = self.package_of(root, path)
            module_of[rel] = _module_tuple(rel, src_root_rel)
            modules.setdefault(module_of[rel], package)
            by_package.setdefault(package, []).append(os.path.basename(path))
        summary_file: dict[str, str] = {}
        for package, names in by_package.items():
            for candidate in ("mod.rs", "lib.rs", "main.rs"):
                if candidate in names:
                    summary_file[package] = candidate
                    break
            else:
                summary_file[package] = names[0] if len(names) == 1 else ""
        production_paths = [
            path
            for path in paths
            if not _sourceclass.is_nonproduction_path(
                os.path.relpath(path, root).replace(os.sep, "/")
            )
            and not _sourceclass.is_test_filename(os.path.relpath(path, root).replace(os.sep, "/"))
        ]
        return {
            "modules": modules,
            "module_of": module_of,
            "crate_names": _crate_names(root),
            "summary_file": summary_file,
            "interface_impls": _interface_impls(root, production_paths, self),
        }

    def parse(self, path: str) -> Module:
        text = _fsutil.read_text_raw(path)
        lines = text.count("\n") + 1
        masked, (code, comments) = _production_text(text)
        summary = _module_doc(text)
        rel = os.path.relpath(path)
        items = _scan_items(code)
        depths = _depth_by_line(code)
        units = _build_units(
            items, code, depths, masked, comments, summary, os.path.basename(path), rel
        )
        failures, invariants, calls = _facts(masked, code, comments, rel)
        return Module(
            package=self.package_of("", path),
            path=os.path.dirname(os.path.relpath(path)).replace(os.sep, "/"),
            summary=summary,
            lines=lines,
            units=units,
            failures=failures,
            invariants=invariants,
            calls=calls,
            imports=_use_statements(code),
        )

    def adapt(self, root: str, path: str, fragment: Module, context: object) -> Module:
        data = context if isinstance(context, dict) else {}
        modules: dict[tuple[str, ...], str] = data.get("modules") or {}
        module_of: dict[str, tuple[str, ...]] = data.get("module_of") or {}
        crate_names: set[str] = data.get("crate_names") or set()
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        current = module_of.get(rel, ())
        package = self.package_of(root, path)
        deps: dict[str, int] = {}
        for statement in fragment.imports:
            targets: set[str] = set()
            for raw in statement.get("paths") or []:
                target = _resolve_import(str(raw), current, modules, crate_names)
                if target and target != package:
                    targets.add(target)
            for target in sorted(targets):
                deps[target] = deps.get(target, 0) + 1
        fragment.depends_on = deps
        fragment.interface_impls = (data.get("interface_impls") or {}).get(package, [])
        preferred = (data.get("summary_file") or {}).get(package)
        if preferred is None:
            preferred = ""
        if os.path.basename(path) != preferred:
            fragment.summary = ""
        return fragment
