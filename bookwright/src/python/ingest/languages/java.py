#!/usr/bin/env python3
"""Java analyzer: package structure, Javadoc summaries, public API surface."""

from __future__ import annotations

import os
import re

from ingest.languages._base import Analyzer, Module, Unit, first_sentence
from ingest.languages._syntax import INVARIANT_LIMIT, INVARIANT_WORDS, states_rule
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
# A Javadoc block. Which one speaks for the file depends on the file: `package-info.java`
# carries the package's own doc (the first block), while an ordinary type file carries the
# doc of its declared type — which is the last block *before* that declaration, not the
# first in the file (a constant or field often comes first and would otherwise stand in).
DOC_RE = re.compile(r"/\*\*([\s\S]*?)\*/")
TAG_RE = _mdutil.TAG_RE
# What a package raises: a `throw` statement names its type (`throw new X(…)`,
# `throw X.get(…)`), and a declaration adds a `throws` clause. A bare `throw e;` re-throws a
# variable whose type this scan does not know, so it records nothing rather than guessing.
THROW_RE = re.compile(r"\bthrow\s+(?:new\s+)?([A-Z][\w]*(?:\.[A-Z][\w]*)*)")
THROWS_RE = re.compile(
    r"(?<![@\w])throws\s+((?:[a-z_\w]*\.)*[A-Z][\w]*"
    r"(?:\s*,\s*(?:[a-z_\w]*\.)*[A-Z][\w]*)*)"
)
ERROR_CODE_RE = re.compile(r"ErrorCode\.([A-Z][A-Z0-9_]*)")
FACTORY_RE = re.compile(r"\s*\.\s*(\w+)\s*\(")
MESSAGE_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')
# An invariant is a rule the code states: an `assert`, or a comment carrying one of these
# words. The words live in the adapter and not in the book's language pack because they are
# the *analysed* language's comment idioms — the book's own vocabulary (style.json
# `claims.markers`) answers a different question about the manuscript. A keyword filter is
# all a scan can do, so the word list travels with the rows: the block that prints them says
# which words matched.
REASON_LIMIT = 48
ASSERT_RE = re.compile(r"^assert\b\s*(.*)$")
# `{@code NULL}` reads as `NULL` in a table cell; the markup is javadoc's, not the rule's.
JAVADOC_TAG_RE = re.compile(r"\{@[\w-]+\s+([^}]*)\}")
# What a cut cell ends with. A cap that stops mid-token reads as a typo or as a different
# identifier (`…getClass` for `…getClass()`); the ellipsis is what says the text goes on.
ELISION = "…"
# Block tags that name the member they document; the rest (`@return`, `@since`) do not.
NAMED_TAGS = ("@param", "@throws", "@exception", "@see", "@serialField")
# A letter, so a message made only of references (`: lazy`, `: this`) is not a reason.
LETTER_RE = re.compile(r"[^\W\d_]")
QUOTES = ('"', "'")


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
        for path in self.discover(root):
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if _sourceclass.is_nonproduction_path(rel) or _sourceclass.is_test_filename(rel):
                continue
            text = _fsutil.read_text_raw(path)
            code = _code_only(text)
            types.update(DECLARED_TYPE_RE.findall(code))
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
        return {"interface_impls": out, "types": types}

    def adapt(self, root: str, path: str, fragment: Module, context: object) -> Module:
        if isinstance(context, dict):
            package = self.package_of(root, path)
            fragment.interface_impls = (context.get("interface_impls") or {}).get(package, [])
            project_types = {str(name) for name in (context.get("types") or ())}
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
            first = DOC_RE.search(text)
            return first.group(1) if first else ""
        code = _code_only(text)
        declaration = _first_top_level_type(code)
        limit = declaration[2] if declaration else len(text)
        found = ""
        for match in DOC_RE.finditer(text, 0, limit):
            found = match.group(1)
        return found

    def parse(self, path: str) -> Module:
        text = _fsutil.read_text_raw(path)
        code = _code_only(text)
        package = self.package_of("", path)
        lines = text.count("\n") + 1
        doc = self.own_doc(text, path)
        summary = first_sentence(TAG_RE.sub(" ", doc.replace("*", " "))) if doc else ""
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
            calls=self.calls_in(text, rel),
            declarations=_method_declarations(code, rel),
        )

    def calls_in(self, text: str, rel: str) -> list[dict]:
        """`entry -> call` rows: a method body calling another class's method.

        A receiver whose class this scan can see is mapped to its declaration:
        class-named receivers (`Builder.append()`), typed locals, parameters, fields —
        including annotated and package-qualified declarations — and `this.field.method()`
        on a typed field. A call whose receiver type is not visible stops at its own name
        instead of guessing.
        """
        code = _code_only(text)
        fields = _field_types(code)
        external = _external_imports(code)
        rows: list[dict] = []
        seen: set[tuple[str, int, str]] = set()
        for line, method, start, end, header in _bodies_from_code(code):
            body = code[start:end]
            variables = dict(fields)
            variables.update(_parameter_types(header))
            variables.update(_variable_types(body))
            for receiver, called, offset in _class_calls(body):
                called_at = code.count("\n", 0, start + offset) + 1
                key = (method, called_at, f"{receiver}.{called}")
                if key in seen:
                    continue
                seen.add(key)
                rows.append(
                    {
                        "entry": method,
                        "entry_line": line,
                        "call": key[2],
                        "line": called_at,
                        "rel": rel,
                    }
                )
            for receiver, called, offset in _variable_calls(body, variables):
                called_at = code.count("\n", 0, start + offset) + 1
                owner = variables[receiver]
                label = f"{owner}.{called}"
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
                if owner in external:
                    row["_external_receiver"] = receiver
                rows.append(row)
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
        rows: list[dict] = []
        # Detection reads code shape (no comments, no literals); the reason is read from the
        # same statement with its literals intact, because a message *is* the cause the
        # source states. Blanking preserves offsets and lines, so both walks align.
        spoken = dict(_logical_lines(_blank_comments(text, spans)))
        for lineno, statement in _logical_lines(_code_only(text)):
            thrown = THROW_RE.search(statement)
            if thrown:
                said = spoken.get(lineno, statement)
                reason = self._reason(said, THROW_RE.search(said) or thrown)
                rows.append(
                    {
                        "type": self._simple(thrown.group(1)),
                        "mode": "throw",
                        "reason": reason,
                        "rel": rel,
                        "line": lineno,
                    }
                )
            declared = THROWS_RE.search(statement)
            if declared:
                for name in declared.group(1).split(","):
                    rows.append(
                        {
                            "type": self._simple(name.strip()),
                            "mode": "throws",
                            "reason": "",
                            "rel": rel,
                            "line": lineno,
                        }
                    )
        return rows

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
                rows.append(
                    {
                        "kind": "assert",
                        "text": _clip(text_of_row, INVARIANT_LIMIT),
                        "rel": rel,
                        "line": lineno,
                    }
                )
        for lineno, body in _comment_blocks(text, spans):
            if states_rule(body, INVARIANT_WORDS):
                rows.append(
                    {
                        "kind": "comment",
                        "text": _clip(body, INVARIANT_LIMIT),
                        "rel": rel,
                        "line": lineno,
                    }
                )
        return sorted(rows, key=lambda row: row["line"])

    @staticmethod
    def _simple(name: str) -> str:
        """`a.b.Type` -> its last segment: the type as the reader names it."""
        return name.rsplit(".", 1)[-1]

    @staticmethod
    def _reason(statement: str, thrown: re.Match) -> str:
        """What the statement states about the trigger, or '' when it states nothing.

        An `ErrorCode` constant names the failure exactly; a factory call names the check
        that failed (`Store.getInvalidExpressionTypeException`); a message literal is what
        the reader ends up seeing. In that order, because the first two survive string
        concatenation and the message may not.
        """
        code = ERROR_CODE_RE.search(statement)
        if code:
            return code.group(1)
        factory = FACTORY_RE.match(statement, thrown.end())
        if factory:
            return factory.group(1)
        message = MESSAGE_RE.search(statement)
        return _clip(" ".join(message.group(1).split()), REASON_LIMIT) if message else ""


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


def _skip_text_block(text: str, start: int) -> int:
    """Offset just past a Java text block opened at `start`."""
    j = start + 3
    while j < len(text):
        if text[j] == "\\":
            j += 2
            continue
        if text.startswith('"""', j):
            return j + 3
        j += 1
    return len(text)


def _skip_quoted(text: str, start: int) -> int:
    """Offset just past the string or char literal opening at `start`.

    A Java file also carries text blocks, whose delimiters are three quotes: the loop stops
    at the first quote of the closing run, and the caller meets the other two on its next
    step, so a block ends where it ends.
    """
    quote = text[start]
    i = start + 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
        elif text[i] == quote:
            return i + 1
        elif text[i] == "\n":
            return i + 1
        else:
            i += 1
    return len(text)


def _comment_spans(text: str) -> list[tuple[int, int]]:
    """`(start, end)` of every comment in the file, in source order.

    One state machine answers two questions: where the comments are (so the scans can read
    code only) and what a comment block says (so a rule spanning several lines is one row).
    A `//` inside a string literal is not a comment, and a quote inside a comment does not
    open a string, so the two readers never disagree about what is text and what is code.
    """
    spans: list[tuple[int, int]] = []
    i = 0
    length = len(text)
    while i < length:
        char = text[i]
        if char == '"':
            i = _skip_text_block(text, i) if text.startswith('"""', i) else _skip_quoted(text, i)
            continue
        if char == "'":
            i = _skip_quoted(text, i)
            continue
        if char == "/":
            if text.startswith("//", i):
                end = text.find("\n", i)
                end = length if end < 0 else end
                spans.append((i, end))
                i = end
                continue
            if text.startswith("/*", i):
                end = text.find("*/", i + 2)
                end = length if end < 0 else end + 2
                spans.append((i, end))
                i = end
                continue
        i += 1
    return spans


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


def _variable_types(body: str) -> dict[str, str]:
    """Locals visible in one method body, including `var x = new Type(...)`."""
    out: dict[str, str] = {}
    for match in DECL_RE.finditer(body):
        out.setdefault(match.group(2), match.group(1))
    for match in VAR_NEW_RE.finditer(body):
        out.setdefault(match.group(1), match.group(2))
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


def _string_spans(
    text: str, comments: list[tuple[int, int]] | None = None
) -> list[tuple[int, int]]:
    """`(start, end)` of every string and char literal, in source order.

    A `throw` or `throws` inside a literal is text a program prints, not something the code
    does: `println("… throws Exception {")` in a code generator was recorded as a real
    declaration. Comments are skipped here for the same reason in reverse — a quote inside a
    comment opens nothing.
    """
    if comments is None:
        comments = _comment_spans(text)
    spans: list[tuple[int, int]] = []
    i = 0
    cursor = 0
    length = len(text)
    while i < length:
        if cursor < len(comments) and i >= comments[cursor][0]:
            i = comments[cursor][1]
            cursor += 1
            continue
        char = text[i]
        if char == '"':
            end = _skip_text_block(text, i) if text.startswith('"""', i) else _skip_quoted(text, i)
        elif char == "'":
            end = _skip_quoted(text, i)
        else:
            i += 1
            continue
        spans.append((i, end))
        i = end
    return spans


def _text_block_spans(text: str, comments: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """`(start, end)` of every text-block literal, skipping comments."""
    return [span for span in _string_spans(text, comments) if text.startswith('"""', span[0])]


def _blank(text: str, spans: list[tuple[int, int]]) -> str:
    """The source with every span replaced by spaces, lines and offsets kept.

    Blanking rather than deleting is what keeps the row's line number the source's: a
    `throw` on line 40 is on line 40 of the code the scan reads.
    """
    out = list(text)
    for start, end in spans:
        for pos in range(start, end):
            if out[pos] != "\n":
                out[pos] = " "
    return "".join(out)


def _code_only(text: str) -> str:
    """The file with every comment and every literal blanked: code shape only.

    The scans ask "does the code throw here", so both the prose around it and the text it
    produces have to go. Blanking keeps the offsets, so a row still points at its own line.
    """
    comments = _comment_spans(text)
    blanked = _blank(text, comments)
    return _blank(blanked, _string_spans(text, comments))


def _paren_delta(line: str) -> int:
    """Open minus closed parentheses in a line, ignoring the ones inside literals.

    `throw new DbException("(unclosed")` carries an unbalanced parenthesis as text; counted,
    it would swallow the lines after it into one statement and move their rows to its line
    number.
    """
    delta = 0
    i = 0
    while i < len(line):
        char = line[i]
        if char in QUOTES:
            i = _skip_quoted(line, i)
            continue
        if char == "(":
            delta += 1
        elif char == ")":
            delta -= 1
        i += 1
    return delta


def _logical_lines(code: str) -> list[tuple[int, str]]:
    """`(first line, statement)` pairs, with a call's wrapped arguments joined.

    `throw DbException.get(\n    ErrorCode.FEATURE_NOT_SUPPORTED_1, …)` states its
    `ErrorCode` on the second line; matched line by line the statement stops at the open
    parenthesis and the reason comes out as the factory name `get`. A line joins the next
    while its parentheses are still open, and the pair keeps the first line's number.
    """
    out: list[tuple[int, str]] = []
    parts: list[str] = []
    depth = 0
    start = 1
    for lineno, line in enumerate(code.split("\n"), start=1):
        if not parts:
            start = lineno
        parts.append(line.strip())
        depth += _paren_delta(line)
        if depth <= 0:
            out.append((start, " ".join(part for part in parts if part)))
            parts, depth = [], 0
    if parts:
        out.append((start, " ".join(part for part in parts if part)))
    return out


def _comment_blocks(text: str, spans: list[tuple[int, int]]) -> list[tuple[int, str]]:
    """`(first line, text)` of every comment block that begins a line, in source order.

    A block is every comment touching the previous one with nothing but whitespace in
    between, so a blank line stays the paragraph break it is. `{@code …}` is reduced to its
    body: the markup is javadoc's, not the rule's.
    """
    blocks: list[tuple[int, str]] = []
    current: list[tuple[int, int]] = []
    for span in spans:
        line_start = text.rfind("\n", 0, span[0]) + 1
        begins_line = not text[line_start : span[0]].strip()
        gap = text[current[-1][1] : span[0]] if current else "\n\n"
        if not begins_line or gap.strip() or gap.count("\n") > 1:
            if current:
                blocks.append(_block_text(text, current))
            current = []
        if begins_line:
            current.append(span)
    if current:
        blocks.append(_block_text(text, current))
    return blocks


def _block_text(text: str, spans: list[tuple[int, int]]) -> tuple[int, str]:
    """One comment block as `(first line, its words with the comment markers removed)`."""
    raw = text[spans[0][0] : spans[-1][1]]
    if raw.startswith("//"):
        parts = [line.strip().lstrip("/").strip() for line in raw.split("\n")]
    else:
        body = raw[2:-2] if raw.endswith("*/") else raw[2:]
        parts = [_tag_line(line.strip().lstrip("*").strip()) for line in body.split("\n")]
    words = " ".join(part for part in parts if part)
    return text.count("\n", 0, spans[0][0]) + 1, JAVADOC_TAG_RE.sub(r"\1", words)


def _tag_line(line: str) -> str:
    """A Javadoc block tag as `@param data: what it says`, so it reads inside a sentence.

    Verbatim, a tag breaks the cell in the middle (`… the row directly. @param data the data
    in UTF-8 encoding`); dropped, a precondition written under `@param` — which is a rule
    the code states — leaves the table without it. Naming the tag and the member it
    documents keeps both, and leaves the description where the reader can follow it.
    """
    if not line.startswith("@"):
        return line
    tag, _, rest = line.partition(" ")
    body = rest.strip()
    if tag not in NAMED_TAGS:
        return f"{tag}: {body}" if body else tag
    name, _, description = body.partition(" ")
    return f"{tag} {name}: {description}".strip()


def _assert_parts(body: str) -> tuple[str, str]:
    """`(condition, message)` of an `assert`, from the text after the keyword.

    Java's assert carries two things: the condition, and — after a colon — the expression
    the runtime prints when it fails. Reading to the end of the statement put both in one
    cell, so the condition arrived with a reason glued on and nothing said which was which.
    """
    text = body.rstrip(";").strip()
    colon = _message_colon(text)
    if colon < 0:
        return text, ""
    return text[:colon].strip(), text[colon + 1 :].strip()


def _message_colon(text: str) -> int:
    """Index of the `:` that starts an assert's message, or -1 when there is none.

    A `:` inside a string literal, inside brackets or belonging to a `?:` is part of the
    condition; only a `:` at the top level, with no ternary waiting for it, separates the
    condition from the message.
    """
    depth = 0
    ternaries = 0
    i = 0
    while i < len(text):
        char = text[i]
        if char in QUOTES:
            i = _skip_quoted(text, i)
            continue
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif depth == 0 and char == "?":
            ternaries += 1
        elif depth == 0 and char == ":":
            if not ternaries:
                return i
            ternaries -= 1
        i += 1
    return -1


def _assert_reason(message: str) -> str:
    """The message expression when it states a reason, else ''.

    `assert key == row.getKey() : key` prints the value the author was looking at — it adds
    nothing the condition does not say. `assert map != null : "map with id " + id + " is
    missing"` says why the check exists. What separates them is that a reason has prose in
    it, which a string literal carrying letters is.
    """
    if any(LETTER_RE.search(literal) for literal in MESSAGE_RE.findall(message)):
        return message
    return ""


def _clip(text: str, limit: int) -> str:
    """`text` cut to `limit` characters at a word boundary, ending in `ELISION`.

    A cell that stops mid-token (`…getClass` for `…getClass()`, `…must be`) reads as a
    different identifier or a typo; the ellipsis says the text goes on, and the block's
    lead-in says long cells are elided. Text without a space before the limit (CJK, or one
    long token) is cut at the limit, since there is no boundary to find.
    """
    body = " ".join(text.split())
    if len(body) <= limit:
        return body
    head = body[: limit - 1]
    cut = head.rsplit(" ", 1)[0] if " " in head else head
    return cut.rstrip(" ,;:") + ELISION
