#!/usr/bin/env python3
"""Java analyzer: package structure, Javadoc summaries, public API surface."""

from __future__ import annotations

import os
import re

from ingest.languages._base import Analyzer, Capabilities, Module, Unit
from ingest.languages._syntax import (
    INVARIANT_WORDS,
    DocSummarySpec,
    LexicalSpec,
    comment_block_spans,
    doc_block_lines,
    doc_block_text,
    doc_summary,
    failure_rows,
    file_doc,
    invariant_row,
    states_rule,
)
from lib import _config, _fsutil, _mdutil, _sourceclass

PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
TYPE_RE = re.compile(
    r"^\s*public\s+(?:final\s+|abstract\s+|sealed\s+|non-sealed\s+)*"
    r"(?:class|interface|enum|record)\s+(\w+)",
    re.MULTILINE,
)
ANY_TYPE_RE = re.compile(
    r"^\s*(?:public\s+)?(?:final\s+|abstract\s+|sealed\s+|non-sealed\s+)*"
    r"(?:class|interface|enum|record)\s+(\w+)",
    re.MULTILINE,
)
METHOD_RE = re.compile(
    r"^\s*public\s+(?:static\s+|final\s+|synchronized\s+|native\s+|"
    r"default\s+|abstract\s+)*[\w<>\[\],.?\s]+\s+(\w+)\s*\(",
    re.MULTILINE,
)
# Interface methods are implicitly public when the declaration omits `public`; the
# adapter reads them at the interface body's top level so a package-private class
# method is still never mistaken for a public entry point.
INTERFACE_DECL_RE = re.compile(r"\binterface\s+([A-Za-z_]\w*)")
IMPLEMENTS_RE = re.compile(
    r"\b(?:class|enum|record)\s+([A-Za-z_]\w*)[^{;]*?\bimplements\s+([^{]+)\{", re.S
)
INTERFACE_EXTENDS_RE = re.compile(r"\binterface\s+([A-Za-z_]\w*)[^{;]*?\bextends\s+([^{]+)\{", re.S)
INTERFACE_BLOCK_RE = re.compile(r"\binterface\s+([A-Za-z_]\w*)[^{]*\{", re.S)
INTERFACE_METHOD_RE = re.compile(
    r"^\s*(?:(?:public|default|static|abstract|synchronized|strictfp)\s+)*"
    r"(?:<[^>]+>\s*)?"
    r"[\w$<>\[\],.?]+(?:\s*<[^>]+>)?(?:\s*\[\s*\])*\s+(\w+)\s*\("
)
TAG_RE = _mdutil.TAG_RE
JAVA_DOC_SUMMARY = DocSummarySpec(block_markup="*", inline_tag_re=TAG_RE)
# An invariant is a rule the code states: an `assert`, or a comment carrying one of these
# words. The words live in the adapter and not in the book's language pack because they are
# the *analysed* language's comment idioms — the book's own vocabulary (style.json
# `claims.markers`) answers a different question about the manuscript. A keyword filter is
# all a scan can do, so the word list travels with the rows: the block that prints them says
# which words matched.
ASSERT_RE = re.compile(r"^assert\b\s*(.*)$")


def import_re() -> re.Pattern[str]:
    """The imports this tree makes inside its own package.

    The prefix comes from `[sources].package_prefix`: an adapter that spells the analysed
    tree out knows one book, and this toolchain analyses whatever `[sources]` points at.
    With no prefix configured every import counts, which is the only answer a single-tree
    scan can give.
    """
    prefix = str(_config.SOURCES.get("package_prefix") or "").strip()
    scope = re.escape(prefix) + r"\." if prefix else ""
    return re.compile(rf"^\s*import\s+(?:static\s+)?({scope}[\w.]+?)(?:\.\w+)?\s*;", re.MULTILINE)


ALL_IMPORT_RE = re.compile(r"^\s*import\s+(?!static\b)([\w.]+)\s*;", re.MULTILINE)
DECLARED_TYPE_RE = re.compile(r"\b(?:class|interface|enum|record)\s+(\w+)")


def _external_imports(code: str) -> set[str]:
    """Simple names imported from outside the project's configured prefix."""
    prefix = str(_config.SOURCES.get("package_prefix") or "").strip()
    if not prefix:
        return set()
    return {
        fqn.rsplit(".", 1)[-1]
        for fqn in ALL_IMPORT_RE.findall(code)
        if fqn not in {prefix} and not fqn.startswith(prefix + ".")
    }


def _type_list(raw: str) -> list[str]:
    names: list[str] = []
    depth = 0
    current = ""
    for char in raw:
        if char == "<":
            depth += 1
        elif char == ">":
            depth = max(0, depth - 1)
        elif char == "," and depth == 0:
            names.append(current)
            current = ""
            continue
        if depth == 0:
            current += char
    if current:
        names.append(current)
    out = []
    for item in names:
        name = item.strip().split(".")[-1].strip()
        if name and name[0].isalpha() and "_" not in name:
            out.append(name)
    return out


def _interface_method_sets(code: str) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for match in INTERFACE_DECL_RE.finditer(code):
        name = match.group(1)
        start = code.find("{", match.end())
        if start < 0:
            continue
        end = _matching_brace(code, start)
        if end < 0:
            continue
        methods = out.setdefault(name, set())
        block = code[start + 1 : end]
        for method in re.finditer(r"([A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:throws\s+[^{;]+)?;", block):
            methods.add(method.group(1))
    return out


class JavaAnalyzer(Analyzer):
    """Digest a Java tree (packages from the package declaration)."""

    name = "java"
    suffixes = (".java",)
    module_doc_file = "package-info.java"
    invariant_words = INVARIANT_WORDS
    lexical_spec = LexicalSpec(strings=('"', "'"))
    capabilities = Capabilities(
        package="declared",
        visibility="modifier",
        dependencies="imports",
        failures=("throw", "throws"),
        invariants=("assert", "comment"),
        calls=True,
        docs=("module", "unit"),
    )

    def package_of(self, root: str, path: str) -> str:
        text = _fsutil.read_text_raw(path)
        match = PACKAGE_RE.search(text)
        name = match.group(1) if match else "default"
        if root:
            rel = os.path.relpath(path, root)
            if _sourceclass.is_nonproduction_path(rel):
                # Java test sources declare the production package name; keeping them
                # under it would add their files/lines/imports to the production package.
                return f"{name}.__test__"
        return name

    def tree_context(self, root: str) -> object:
        """Package -> interface implementation facts and declared project type names."""
        interfaces: dict[str, set[str]] = {}
        methods: dict[str, dict[str, set[str]]] = {}
        implementers: dict[str, dict[str, set[str]]] = {}
        types: set[str] = set()
        return_types: dict[tuple[str, str], str] = {}
        for path in self.discover(root):
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if _sourceclass.is_nonproduction_path(rel) or _sourceclass.is_test_filename(rel):
                continue
            text = _fsutil.read_text_raw(path)
            code = _code_only(text)
            types.update(DECLARED_TYPE_RE.findall(code))
            return_types.update(_declared_return_types(code))
            package = self.package_of(root, path)
            ifaces = interfaces.setdefault(package, set())
            for match in INTERFACE_DECL_RE.finditer(code):
                ifaces.add(match.group(1))
            methods.setdefault(package, {}).update(_interface_method_sets(code))
            bucket = implementers.setdefault(package, {})
            for match in IMPLEMENTS_RE.finditer(code):
                for iface in _type_list(match.group(2)):
                    bucket.setdefault(iface, set()).add(match.group(1))
            for match in INTERFACE_EXTENDS_RE.finditer(code):
                for parent in _type_list(match.group(2)):
                    bucket.setdefault(parent, set()).add(match.group(1))
        out: dict[str, list[dict]] = {}
        for package, ifaces in interfaces.items():
            rows: list[dict] = []
            for iface in sorted(ifaces):
                impls = sorted(implementers.get(package, {}).get(iface, set()))
                if impls:
                    rows.append(
                        {
                            "interface": iface,
                            "methods": sorted(methods.get(package, {}).get(iface, set())),
                            "implementers": impls,
                        }
                    )
            if rows:
                out[package] = rows
        return {"interface_impls": out, "types": types, "return_types": return_types}

    def adapt(self, root: str, path: str, fragment: Module, context: object) -> Module:
        if isinstance(context, dict):
            package = self.package_of(root, path)
            fragment.interface_impls = (context.get("interface_impls") or {}).get(package, [])
            project_types = {str(name) for name in (context.get("types") or ())}
            text = _fsutil.read_text_raw(path)
            returns = {
                (str(owner), str(method)): str(rtype)
                for (owner, method), rtype in (context.get("return_types") or {}).items()
            }
            returns.update(_declared_return_types(_code_only(text)))
            fragment.calls = self.calls_in(text, os.path.relpath(path), returns)
            for row in fragment.calls:
                receiver = row.pop("_external_receiver", "")
                call = str(row.get("call") or "")
                owner, sep, method = call.partition(".")
                if receiver and sep and method and owner in project_types:
                    row["call"] = f"{receiver}.{method}"
        return fragment

    def own_doc(self, text: str, path: str) -> str:
        """The Javadoc that speaks for this file, or '' when it has none.

        `package-info.java` documents its package, so the first block is the answer. Any
        other file documents its declared type, and that doc is the last block *before*
        the declaration: taking the first block would attribute a constant's comment
        ("A keyword.") to a class that has no doc of its own — a claim about the source
        that the extraction never made.

        The declaration searched for is the top-level type of *any* visibility: a file
        whose top-level type is package-private must not let a public nested type or a
        commented-out declaration stand for it.
        """
        if os.path.basename(path) == self.module_doc_file:
            return file_doc(text, JAVA_DOC_SPEC, module_doc=True)
        code = _code_only(text)
        declaration = _first_top_level_type(code)
        return file_doc(text, JAVA_DOC_SPEC, declaration[2] if declaration else None)

    def parse(self, path: str) -> Module:
        text = _fsutil.read_text_raw(path)
        code = _code_only(text)
        package = self.package_of("", path)
        lines = max(1, len(text.splitlines()))
        doc = self.own_doc(text, path)
        summary = doc_summary(doc, JAVA_DOC_SUMMARY) if doc else ""
        declaration = _first_top_level_type(code)
        decl_line = text.count("\n", 0, declaration[2]) + 1 if declaration else 1
        implicit = _interface_methods(code)
        methods = _public_methods(code)
        api = list(
            dict.fromkeys([*[name for _line, name in methods], *[name for _line, name in implicit]])
        )
        api_lines: dict[str, int] = {}
        for lineno, name in methods:
            api_lines.setdefault(name, lineno)
        for lineno, name in implicit:
            api_lines.setdefault(name, lineno)
        rel = os.path.relpath(path)
        spans = _comment_spans(text)
        units: list[Unit] = []
        if declaration is not None:
            units.append(
                Unit(
                    name=declaration[1],
                    file=os.path.basename(path),
                    lines=lines,
                    public=declaration[0],
                    kind="type",
                    summary=summary,
                    api=api,
                    api_lines=api_lines,
                    rel=rel,
                    line=decl_line,
                )
            )
        deps: dict[str, int] = {}
        for target in import_re().findall(code):
            parent = target.rsplit(".", 1)[0]
            deps[parent] = deps.get(parent, 0) + 1
        return Module(
            package=package,
            path=os.path.dirname(os.path.relpath(path)).replace(os.sep, "/"),
            summary=summary,
            lines=lines,
            depends_on=deps,
            units=units,
            failures=self.failures_in(text, spans, rel),
            invariants=self.invariants_in(text, spans, rel),
            calls=self.calls_in(text, rel, _declared_return_types(code)),
            declarations=_method_declarations(code, rel),
        )

    def calls_in(
        self, text: str, rel: str, return_types: dict[tuple[str, str], str] | None = None
    ) -> list[dict]:
        """`entry -> call` rows: a method body calling another class's method.

        A receiver whose class this scan can see is mapped to its declaration:
        class-named receivers (`Builder.append()`), typed locals, parameters, fields —
        including annotated and package-qualified declarations — and `this.field.method()`
        on a typed field. Constructor receivers (`new Type().run()`) and chained factory
        calls (`Type.builder().append()`) follow declared return types. A call whose
        receiver type is not visible stops at its own name instead of guessing.
        """
        code = _code_only(text)
        fields = _field_types(code)
        external = _external_imports(code)
        returns = return_types or {}
        rows: list[dict] = []
        seen: set[tuple[str, int, str]] = set()
        for line, method, start, end, header in _bodies_from_code(code):
            rows.extend(
                _body_call_rows(
                    code, line, method, start, end, header, fields, external, returns, rel, seen
                )
            )
        return rows

    def failures_in(self, text: str, spans: list[tuple[int, int]], rel: str) -> list[dict]:
        """Every throw site and every declared `throws`, in source order.

        `reason` is what the source states about the trigger: the `ErrorCode` constant when
        the throw names one, else a message literal, else nothing — the block prints a dash
        rather than inventing a cause.

        The scan reads the file with its comments and literals blanked out: a commented-out
        `throw` is not a failure site, and neither is the word `throws` inside a generated
        string. Both throws and declarations are matched on the logical statement, so a call
        whose arguments continue on the next line still carries the `ErrorCode` those
        arguments name.
        """
        # Detection reads code shape (no comments, no literals); the reason is read from the
        # same statement with its literals intact, because a message *is* the cause the
        # source states. Blanking preserves offsets and lines, so both walks align.
        spoken = _logical_lines(_blank_comments(text, spans))
        code_lines = _logical_lines(_code_only(text))
        return failure_rows(code_lines, spoken, rel, JAVA_FAILURE_SPEC, simple=self._simple)

    def invariants_in(self, text: str, spans: list[tuple[int, int]], rel: str) -> list[dict]:
        """Every `assert` statement and every rule-stating comment block, in source order.

        Only a comment that *begins* a line counts: a trailing `// …` after code would need
        the scan to know whether the `//` sits inside a string literal, and guessing there
        trades a few rows for comments read out of string bodies.

        A comment is one row per block, not per line: a rule is a sentence, and a sentence
        wrapped over six `//` lines arrived as six rows of half a rule.

        Comments and text-block bodies are blanked before matching so an `assert` line
        inside a text block is text, not a statement; ordinary string literals stay so
        an assert's message is still read.
        """
        rows: list[dict] = []
        matching = _blank(_blank_comments(text, spans), _text_block_spans(text, spans))
        for lineno, statement in _logical_lines(matching):
            assertion = ASSERT_RE.match(statement)
            if assertion:
                condition, message = _assert_parts(assertion.group(1))
                reason = _assert_reason(message)
                text_of_row = condition if not reason else f"{condition} — {reason}"
                rows.append(invariant_row("assert", text_of_row, rel, lineno))
        for block in comment_block_spans(text, spans):
            first, body = doc_block_text(text, block, JAVA_DOC_SPEC)
            if not states_rule(body, INVARIANT_WORDS):
                continue
            lineno = first
            for line, words in doc_block_lines(text, block, JAVA_DOC_SPEC):
                if states_rule(words, INVARIANT_WORDS):
                    lineno = line
                    break
            rows.append(invariant_row("comment", body, rel, lineno))
        return sorted(rows, key=lambda row: row["line"])

    @staticmethod
    def _simple(name: str) -> str:
        """`a.b.Type` -> its last segment: the type as the reader names it."""
        return name.rsplit(".", 1)[-1]


def _matching_brace(code: str, start: int) -> int:
    """Index of the `}` closing the `{` at ``start``, or -1 when unbalanced."""
    depth = 0
    for index in range(start, len(code)):
        if code[index] == "{":
            depth += 1
        elif code[index] == "}":
            depth -= 1
            if depth == 0:
                return index
    return -1


def _line_starts(code: str) -> list[int]:
    starts = [0]
    for index, char in enumerate(code):
        if char == "\n":
            starts.append(index + 1)
    return starts


def _line_depths(code: str) -> list[int]:
    """Brace depth *before* each line of already-blanked code."""
    depths: list[int] = []
    depth = 0
    for line in code.split("\n"):
        depths.append(depth)
        depth = max(0, depth + line.count("{") - line.count("}"))
    return depths


def _first_top_level_type(code: str) -> tuple[bool, str, int] | None:
    """`(public, name, offset)` of the file's main type, never a nested one.

    A nested public type must not become the file's unit when its enclosing type is
    package-private, and a commented-out declaration is already blanked out of `code`.
    """
    depths = _line_depths(code)
    public: tuple[bool, str, int] | None = None
    any_type: tuple[bool, str, int] | None = None
    offset = 0
    for index, line in enumerate(code.split("\n")):
        if depths[index] == 0:
            declared = TYPE_RE.match(line)
            if declared and public is None:
                public = (True, declared.group(1), offset + declared.start())
            declared = ANY_TYPE_RE.match(line)
            if declared and any_type is None:
                any_type = (False, declared.group(1), offset + declared.start())
        offset += len(line) + 1
    return public or any_type


def _public_methods(code: str) -> list[tuple[int, str]]:
    """`(line, name)` of public methods directly inside the top-level type."""
    depths = _line_depths(code)
    found: list[tuple[int, str]] = []
    for lineno, line in enumerate(code.split("\n"), start=1):
        if depths[lineno - 1] > 1:
            continue
        method = METHOD_RE.match(line)
        if method:
            found.append((lineno, method.group(1)))
    return found


def _interface_methods(code: str) -> list[tuple[int, str]]:
    """`(line, name)` of top-level interface methods, including implicit-public ones."""
    depths = _line_depths(code)
    found: list[tuple[int, str]] = []
    for match in INTERFACE_DECL_RE.finditer(code):
        if depths[code.count("\n", 0, match.start())] != 0:
            continue
        start = code.find("{", match.end())
        if start < 0:
            continue
        end = _matching_brace(code, start)
        if end < 0:
            continue
        base_line = code.count("\n", 0, start) + 1
        depth = 0
        for offset, line in enumerate(code[start + 1 : end].split("\n")):
            if depth == 0:
                method = INTERFACE_METHOD_RE.match(line)
                if method:
                    found.append((base_line + offset, method.group(1)))
            depth += line.count("{") - line.count("}")
    return found


from ingest.languages._java_lex import (  # noqa: E402,F401
    DOC_RE,
    ELISION,
    ERROR_CODE_RE,
    FACTORY_RE,
    JAVA_DOC_SPEC,
    JAVA_FAILURE_SPEC,
    JAVADOC_TAG_RE,
    LETTER_RE,
    MESSAGE_RE,
    NAMED_TAGS,
    QUOTES,
    THROW_RE,
    THROWS_RE,
    _assert_parts,
    _assert_reason,
    _blank,
    _block_lines,
    _block_text,
    _clip,
    _code_only,
    _comment_block_spans,
    _comment_blocks,
    _comment_spans,
    _logical_lines,
    _message_colon,
    _paren_delta,
    _skip_quoted,
    _skip_text_block,
    _string_spans,
    _tag_line,
    _text_block_spans,
)


def _blank_comments(text: str, spans: list[tuple[int, int]]) -> str:
    """The source with every comment replaced by spaces, lines and offsets kept."""
    return _blank(text, spans)


CALL_RE = re.compile(r"\b([A-Z]\w*)\.(\w+)\s*\(")
# A method's body is brace-matched from its declaration; `}` inside a literal or a comment
# would end it early, so the scan counts braces on the code-only text.


def _body_start(code: str, after_paren: int) -> int:
    """Offset of a method's body `{`, or -1 when the declaration has no body.

    An abstract, native or interface declaration keeps its `;`: looking for the next
    `{` without checking for `;` first would let it borrow the following method's
    body and attribute that method's calls to the declaration.
    """
    depth = 1
    i = after_paren
    while i < len(code):
        if code[i] == "(":
            depth += 1
        elif code[i] == ")":
            depth -= 1
            if depth == 0:
                i += 1
                break
        i += 1
    else:
        return -1
    if depth != 0:
        return -1
    while i < len(code):
        if code[i] == "{":
            return i
        if code[i] == ";":
            return -1
        i += 1
    return -1


def _bodies_from_code(code: str) -> list[tuple[int, str, int, int, str]]:
    """`(line, method, start, end, header)` for top-level method bodies in blanked code."""
    depths = _line_depths(code)
    starts = _line_starts(code)
    out: list[tuple[int, str, int, int, str]] = []
    for lineno, line in enumerate(code.split("\n"), start=1):
        if depths[lineno - 1] > 1:
            continue
        match = METHOD_RE.match(line)
        if not match:
            continue
        start = _body_start(code, starts[lineno - 1] + match.end())
        if start < 0:
            continue
        depth, i = 0, start
        while i < len(code):
            if code[i] == "{":
                depth += 1
            elif code[i] == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        out.append((lineno, match.group(1), start, i, code[starts[lineno - 1] : start]))
    return out


def _bodies(text: str) -> list[tuple[int, str, int, int]]:
    """`(line, method, start, end)` for every top-level method body, in source order."""
    return [
        (line, name, start, end)
        for line, name, start, end, _header in _bodies_from_code(_code_only(text))
    ]


DECL_RE = re.compile(r"\b([A-Z]\w*)\s*(?:<[^;(){}]*>)?\s+([a-z_]\w*)\s*(?:=|;|,|\))")
FIELD_DECL_RE = re.compile(
    r"^\s*(?:(?:public|private|protected|static|final|volatile|transient)\s+"
    r"|@[A-Za-z_][\w.]*(?:\([^)]*\))?\s+)*"
    r"(?:[a-z_]\w*\.)*([A-Z]\w*)\s*(?:<[^;(){}]*>)?\s+([a-z_]\w*)\s*(?:=|;)"
)
PARAM_DECL_RE = re.compile(r"\b([A-Z]\w*)\s*(?:<[^;(){}]*>)?\s+([a-z_]\w*)\b")
VAR_NEW_RE = re.compile(r"\bvar\s+([a-z_]\w*)\s*=\s*new\s+([A-Z]\w*)\s*\(")


def _type_spans(code: str) -> list[tuple[int, int, str]]:
    """`(open_brace, close_brace, name)` of every declared type, nested included."""
    spans: list[tuple[int, int, str]] = []
    for match in re.finditer(r"\b(?:class|interface|enum|record)\s+(\w+)", code):
        brace = code.find("{", match.end())
        if brace < 0:
            continue
        end = _matching_brace(code, brace)
        if end < 0:
            continue
        spans.append((brace, end, match.group(1)))
    return spans


def _owner_at(spans: list[tuple[int, int, str]], offset: int) -> str:
    """Innermost declared type whose body contains ``offset``, or ''."""
    inside = [span for span in spans if span[0] <= offset <= span[1]]
    if not inside:
        return ""
    return min(inside, key=lambda span: span[1] - span[0])[2]


def _method_declarations(code: str, rel: str) -> list[dict]:
    """Every public method coordinate, including methods of nested types."""
    spans = _type_spans(code)
    starts = _line_starts(code)
    rows: list[dict] = []
    seen: set[tuple[str, str, int]] = set()
    for lineno, line in enumerate(code.split("\n"), start=1):
        match = METHOD_RE.match(line)
        if not match:
            continue
        owner = _owner_at(spans, starts[lineno - 1])
        if not owner:
            continue
        key = (owner, match.group(1), lineno)
        if key not in seen:
            seen.add(key)
            rows.append({"owner": owner, "name": match.group(1), "rel": rel, "line": lineno})
    for lineno, name in _interface_methods(code):
        owner = _owner_at(spans, starts[lineno - 1])
        if not owner:
            continue
        key = (owner, name, lineno)
        if key not in seen:
            seen.add(key)
            rows.append({"owner": owner, "name": name, "rel": rel, "line": lineno})
    return rows


def _field_types(code: str) -> dict[str, str]:
    """Class fields declared at the top-level type's member depth.

    Modifiers, annotations (`@Inject private Builder field;`) and package-qualified
    types (`private com.acme.Builder field;`) all contribute the class's simple name
    used by call labels.
    """
    depths = _line_depths(code)
    out: dict[str, str] = {}
    for index, line in enumerate(code.split("\n")):
        if depths[index] != 1:
            continue
        for match in FIELD_DECL_RE.finditer(line):
            out.setdefault(match.group(2), match.group(1))
    return out


def _parameter_types(header: str) -> dict[str, str]:
    """Typed method parameters from a declaration header, before its body."""
    open_paren = header.find("(")
    close_paren = header.rfind(")")
    if open_paren < 0 or close_paren <= open_paren:
        return {}
    out: dict[str, str] = {}
    for match in PARAM_DECL_RE.finditer(header[open_paren + 1 : close_paren]):
        out[match.group(2)] = match.group(1)
    return out


def _variable_types(
    body: str, return_types: dict[tuple[str, str], str] | None = None
) -> dict[str, str]:
    """Locals visible in one method body, including `var` from `new` or a factory."""
    out: dict[str, str] = {}
    for match in DECL_RE.finditer(body):
        out.setdefault(match.group(2), match.group(1))
    for match in VAR_NEW_RE.finditer(body):
        out.setdefault(match.group(1), match.group(2))
    returns = return_types or {}
    for match in VAR_FACTORY_RE.finditer(body):
        owner, method = match.group(2), match.group(3)
        rtype = returns.get((owner, method), "")
        if rtype:
            out.setdefault(match.group(1), rtype)
    return out


def _class_calls(body: str):
    for match in CALL_RE.finditer(body):
        yield match.group(1), match.group(2), match.start()


def _variable_calls(body: str, variables: dict[str, str]):
    """Calls on a typed variable: `builder.append(...)` names `Builder.append`.

    A field receiver may be written with the explicit `this.field.method()` form; the
    optional `this.` prefix maps it to the field's declared class too.
    """
    for name in sorted(variables):
        pattern = re.compile(rf"(?<![.\w])(?:this\s*\.\s*)?{re.escape(name)}\s*\.\s*(\w+)\s*\(")
        for match in pattern.finditer(body):
            yield name, match.group(1), match.start()


METHOD_RETURN_RE = re.compile(
    r"^\s*(?:@[A-Za-z_][\w.]*(?:\([^)]*\))?\s+)*"
    r"(?:(?:public|protected|private|static|final|abstract|synchronized|native|default|strictfp)\s+)*"
    r"(?:<[^>]+>\s*)?"
    r"(?!return\b|new\b|throw\b|if\b|for\b|while\b|switch\b|catch\b|else\b|case\b|super\b|this\b)"
    r"(?P<rtype>[A-Za-z_][\w$.]*(?:\s*<[^;(){}]*>)?(?:\s*\[\s*\])*)\s+"
    r"(?P<name>[A-Za-z_]\w*)\s*\("
)
VAR_FACTORY_RE = re.compile(r"\bvar\s+([a-z_]\w*)\s*=\s*([A-Z]\w*)\s*\.\s*(\w+)\s*\(")
BASE_CALL_RE = re.compile(
    r"(?<![\w.])(?:"
    r"new\s+(?P<new>[A-Z]\w*)\s*\(|"
    r"(?P<cls>[A-Z]\w*)\s*\.\s*(?P<cm>\w+)\s*\(|"
    r"(?:this\s*\.\s*)?(?P<var>[a-z_]\w*)\s*\.\s*(?P<vm>\w+)\s*\("
    r")"
)
CONTINUE_CALL_RE = re.compile(r"\s*\.\s*(?P<name>[A-Za-z_]\w*)\s*\(")


def _simple_type(raw: str) -> str:
    text = raw.strip().split("<", 1)[0].strip()
    text = text.split(".")[-1].strip().rstrip("[]").strip()
    if not text or (len(text) == 1 and text.isupper()):
        return ""
    return text if re.match(r"^[A-Za-z_]\w*$", text) else ""


def _declared_return_types(code: str) -> dict[tuple[str, str], str]:
    """`(owner, method) -> return type` for methods declared in this file."""
    spans = _type_spans(code)
    if not spans:
        return {}
    starts = _line_starts(code)
    out: dict[tuple[str, str], str] = {}
    for lineno, line in enumerate(code.split("\n"), start=1):
        match = METHOD_RETURN_RE.match(line)
        if not match:
            continue
        owner = _owner_at(spans, starts[lineno - 1])
        if not owner:
            continue
        rtype = _simple_type(match.group("rtype"))
        if rtype:
            out.setdefault((owner, match.group("name")), rtype)
    return out


def _skip_parens(body: str, open_index: int) -> int:
    depth = 0
    index = open_index
    while index < len(body):
        if body[index] == "(":
            depth += 1
        elif body[index] == ")":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return len(body)


def _chain_calls(body: str, variables: dict[str, str], return_types: dict[tuple[str, str], str]):
    """Yield `(offset, label)` for constructor receivers and chained factory calls."""
    for match in BASE_CALL_RE.finditer(body):
        if match.group("new"):
            current = match.group("new")
        elif match.group("cls"):
            owner, method = match.group("cls"), match.group("cm")
            yield match.start("cm"), f"{owner}.{method}"
            current = return_types.get((owner, method), "")
        else:
            owner = variables.get(match.group("var"), "")
            if not owner:
                continue
            method = match.group("vm")
            yield match.start("vm"), f"{owner}.{method}"
            current = return_types.get((owner, method), "")
        position = _skip_parens(body, match.end() - 1)
        while current:
            tail = CONTINUE_CALL_RE.match(body, position)
            if not tail:
                break
            method = tail.group("name")
            yield tail.start("name"), f"{current}.{method}"
            current = return_types.get((current, method), "")
            position = _skip_parens(body, tail.end() - 1)


def _body_call_rows(
    code: str,
    line: int,
    method: str,
    start: int,
    end: int,
    header: str,
    fields: dict[str, str],
    external: set[str],
    return_types: dict[tuple[str, str], str],
    rel: str,
    seen: set[tuple[str, int, str]],
) -> list[dict]:
    body = code[start:end]
    variables = dict(fields)
    variables.update(_parameter_types(header))
    variables.update(_variable_types(body, return_types))
    labelled: list[tuple[str, int, str]] = []
    for receiver, called, offset in _class_calls(body):
        labelled.append((f"{receiver}.{called}", offset, ""))
    for receiver, called, offset in _variable_calls(body, variables):
        owner = variables[receiver]
        labelled.append((f"{owner}.{called}", offset, receiver if owner in external else ""))
    for offset, label in _chain_calls(body, variables, return_types):
        labelled.append((label, offset, ""))
    rows: list[dict] = []
    for label, offset, receiver in labelled:
        called_at = code.count("\n", 0, start + offset) + 1
        key = (method, called_at, label)
        if key in seen:
            continue
        seen.add(key)
        row = {
            "entry": method,
            "entry_line": line,
            "call": label,
            "line": called_at,
            "rel": rel,
        }
        if receiver:
            row["_external_receiver"] = receiver
        rows.append(row)
    return rows
