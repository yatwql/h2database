#!/usr/bin/env python3
"""Rust call-edge extraction: path calls, instance methods and bare functions.

Path-qualified calls (`Engine::boot`, `crate::core::run`) keep the shared call
label shape: an associated function is `Type.method`, a module-qualified free
function is its own name. Instance calls resolve the receiver through a typed
parameter, a `let` binding, a struct field or `self` inside an `impl` block;
bare calls are recorded for lowercase function names. Receivers whose type is
not statically visible stay out instead of guessing.
"""

from __future__ import annotations

import re

IMPL_RE = re.compile(r"^[ \t]*impl\b")
FN_DECL_RE = re.compile(
    r"^[ \t]*(?:pub(?:\s*\([^)]*\))?\s+)?"
    r"(?:(?:unsafe|async|default|extern)\b\s*)*"
    r"(?:const\s+)?fn\s+(?P<name>\w+)"
)
FIELD_RE = re.compile(
    r"(?:(?:pub(?:\s*\([^)]*\))?)\s+)?(?P<name>[a-z_]\w*)\s*:\s*(?P<type>[^,{}\n]+)"
)
LET_RE = re.compile(r"\blet\s+(?:mut\s+)?(?P<name>[A-Za-z_]\w*)\s*(?::\s*(?P<type>[^=;]+?))?\s*=")
RUST_KEYWORDS = frozenset(
    {
        "abstract",
        "as",
        "async",
        "await",
        "become",
        "box",
        "break",
        "const",
        "continue",
        "crate",
        "do",
        "dyn",
        "else",
        "enum",
        "extern",
        "false",
        "final",
        "fn",
        "for",
        "if",
        "impl",
        "in",
        "let",
        "loop",
        "macro",
        "match",
        "mod",
        "move",
        "mut",
        "override",
        "priv",
        "pub",
        "raw",
        "ref",
        "return",
        "self",
        "static",
        "struct",
        "super",
        "trait",
        "true",
        "try",
        "type",
        "typeof",
        "union",
        "unsafe",
        "unsized",
        "use",
        "virtual",
        "where",
        "while",
        "yield",
    }
)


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
BARE_CALL_RE = re.compile(rf"(?<![\w.:!])(?P<name>[a-z_][A-Za-z_]\w*)(?:\s*::\s*{_GENERIC})?\s*\(")
METHOD_CALL_RE = re.compile(
    r"(?<![\w.:])(?P<base>[A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*)*)\s*\.\s*"
    rf"(?P<name>[A-Za-z_]\w*)(?:\s*::\s*{_GENERIC})?\s*\("
)


def _line_starts(code: str) -> list[int]:
    starts = [0]
    for index, char in enumerate(code):
        if char == "\n":
            starts.append(index + 1)
    return starts


def _line_of(starts: list[int], offset: int) -> int:
    lo, hi = 0, len(starts)
    while lo < hi:
        mid = (lo + hi) // 2
        if starts[mid] <= offset:
            lo = mid + 1
        else:
            hi = mid
    return max(1, lo)


def _depth_by_line(code: str) -> list[int]:
    depths: list[int] = []
    depth = 0
    for line in code.split("\n"):
        depths.append(depth)
        depth = max(0, depth + line.count("{") - line.count("}"))
    return depths


def _matching_brace(code: str, start: int) -> int:
    depth = 0
    for index in range(start, len(code)):
        if code[index] == "{":
            depth += 1
        elif code[index] == "}":
            depth -= 1
            if depth == 0:
                return index
    return len(code) - 1


def _strip_generic_args(path: str) -> str:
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
    segments = []
    for part in _strip_generic_args(path).split("::"):
        part = part.strip()
        if part:
            segments.append(part)
    owner = segments[-1] if segments else ""
    if not owner or owner == "Self":
        return ""
    if owner[0].isupper():
        return f"{owner}.{name}"
    return name


def _type_name(text: str) -> str:
    raw = " ".join(str(text or "").split()).rstrip(",")
    if not raw or raw.startswith(("impl ", "dyn ", "fn(", "fn (")):
        return ""
    if " where " in raw:
        raw = raw.split(" where ", 1)[0].strip()
    raw = re.sub(r"'[A-Za-z_]\w*\s*", "", raw)
    while raw.startswith("&"):
        raw = raw[1:].lstrip()
        if raw.startswith("mut "):
            raw = raw[4:].strip()
    raw = _strip_generic_args(raw).strip()
    if not raw:
        return ""
    head = raw.split()[0]
    name = head.split("::")[-1].strip()
    if name == "Self" or re.match(r"^[A-Za-z_]\w*$", name):
        return name
    return ""


def _split_top(text: str, separator: str = ",") -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    paren = bracket = angle = 0
    index = 0
    while index < len(text):
        if angle and text.startswith("->", index):
            current.append("->")
            index += 2
            continue
        char = text[index]
        if char == "(":
            paren += 1
        elif char == ")":
            paren = max(0, paren - 1)
        elif char == "[":
            bracket += 1
        elif char == "]":
            bracket = max(0, bracket - 1)
        elif char == "<":
            angle += 1
        elif char == ">" and angle:
            angle -= 1
        if char == separator and paren == 0 and bracket == 0 and angle == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
        index += 1
    parts.append("".join(current))
    return parts


def _impl_owner(header: str) -> str:
    text = " ".join(header.split())
    if text.startswith("impl"):
        text = text[4:].strip()
    if text.startswith("<"):
        depth = 0
        for index, char in enumerate(text):
            if char == "<":
                depth += 1
            elif char == ">" and (index == 0 or text[index - 1] != "-"):
                depth -= 1
                if depth == 0:
                    text = text[index + 1 :].strip()
                    break
    if " where " in f" {text} ":
        text = text.split(" where ", 1)[0].strip()
    if " for " in f" {text} ":
        text = text.split(" for ")[-1].strip()
    cleaned = _strip_generic_args(text).strip()
    match = re.search(r"([A-Za-z_]\w*)\s*$", cleaned.split("::")[-1].strip())
    return match.group(1) if match else ""


def _impl_blocks(code: str, depths: list[int], starts: list[int]) -> list[tuple[str, int, int]]:
    blocks: list[tuple[str, int, int]] = []
    for index, line in enumerate(code.split("\n")):
        if depths[index] != 0 or not IMPL_RE.match(line):
            continue
        open_brace = code.find("{", starts[index])
        if open_brace < 0:
            continue
        owner = _impl_owner(code[starts[index] : open_brace])
        if owner:
            blocks.append((owner, open_brace, _matching_brace(code, open_brace)))
    return blocks


def _owner_at(
    impl_blocks: list[tuple[str, int, int]],
    trait_spans: list[tuple[int, int, str]],
    offset: int,
) -> str:
    for owner, open_brace, close_brace in impl_blocks:
        if open_brace <= offset <= close_brace:
            return owner
    for start, end, name in trait_spans:
        if start <= offset <= end:
            return name
    return ""


def _fn_lines(code: str, starts: list[int]) -> list[dict]:
    found: list[dict] = []
    for index, line in enumerate(code.split("\n")):
        match = FN_DECL_RE.match(line)
        if not match:
            continue
        name = match.group("name")
        name_offset = starts[index] + match.start("name")
        found.append(
            {
                "name": name,
                "line": index + 1,
                "line_offset": starts[index],
                "name_offset": name_offset,
                "match_end": starts[index] + match.end(),
            }
        )
    return found


def _signature_body(code: str, start: int) -> tuple[int, int]:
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
            return index, _matching_brace(code, index)
        elif char == ";" and paren == 0 and bracket == 0:
            return -1, -1
    return -1, -1


def _params(header: str) -> dict[str, str]:
    open_paren = header.find("(")
    if open_paren < 0:
        return {}
    depth = 0
    close = -1
    for index in range(open_paren, len(header)):
        if header[index] == "(":
            depth += 1
        elif header[index] == ")":
            depth -= 1
            if depth == 0:
                close = index
                break
    if close < 0:
        return {}
    out: dict[str, str] = {}
    for part in _split_top(header[open_paren + 1 : close]):
        if ":" not in part:
            continue
        left, right = part.split(":", 1)
        name_match = re.search(r"([A-Za-z_]\w*)\s*$", left.strip())
        if not name_match or name_match.group(1) == "self":
            continue
        type_name = _type_name(right)
        if type_name:
            out[name_match.group(1)] = type_name
    return out


def _return_type(header: str) -> str:
    close = header.rfind(")")
    if close < 0:
        return ""
    tail = header[close + 1 :]
    if "->" not in tail:
        return ""
    raw = tail.split("->", 1)[1]
    if " where " in f" {raw} ":
        raw = raw.split(" where ", 1)[0]
    return _type_name(raw)


def _struct_fields(code: str, items: list[dict]) -> dict[str, dict[str, str]]:
    fields: dict[str, dict[str, str]] = {}
    for item in items:
        if item["kind"] not in ("struct", "union"):
            continue
        body = code[item["offset"] : item["end"]]
        open_brace = body.find("{")
        if open_brace < 0:
            continue
        close_brace = _matching_brace(body, open_brace)
        table = fields.setdefault(item["name"], {})
        for line in body[open_brace + 1 : close_brace].split("\n"):
            for match in FIELD_RE.finditer(line):
                type_name = _type_name(match.group("type"))
                if type_name:
                    table.setdefault(match.group("name"), type_name)
    return fields


def _call_result(returns: dict[tuple[str, str], str], head: str) -> str:
    cleaned = _strip_generic_args(head).strip()
    segments = [part.strip() for part in cleaned.split("::") if part.strip()]
    if not segments:
        return ""
    for index, segment in enumerate(segments[:-1]):
        if segment[:1].isupper():
            method = segments[index + 1]
            found = returns.get((segment, method), "")
            if found:
                return found
            if method in ("new", "default", "from"):
                return segment
            return ""
    last = segments[-1]
    return returns.get(("", last), "")


def _binding_type(
    annotation: str,
    rhs: str,
    fields: dict[str, dict[str, str]],
    returns: dict[tuple[str, str], str],
) -> str:
    if annotation.strip():
        return _type_name(annotation)
    text = rhs.strip().lstrip("&").strip()
    if not text:
        return ""
    literal = re.match(r"^([A-Za-z_]\w*)\s*(?:::\s*<[^>]*>)?\s*\{", text)
    if literal and literal.group(1)[:1].isupper():
        return literal.group(1)
    if "(" in text:
        return _call_result(returns, text.split("(", 1)[0])
    return ""


def _bindings(
    code: str,
    body_open: int,
    body_end: int,
    fields: dict[str, dict[str, str]],
    returns: dict[tuple[str, str], str],
) -> list[tuple[int, str, str]]:
    found: list[tuple[int, str, str]] = []
    for match in LET_RE.finditer(code, body_open, body_end):
        type_name = _binding_type(match.group("type") or "", "", fields, returns)
        if not type_name:
            rhs = code[match.end() : body_end]
            rhs = rhs.split(";", 1)[0]
            type_name = _binding_type("", rhs, fields, returns)
        found.append((match.start(), match.group("name"), type_name))
    return found


def _build_scopes(
    code: str,
    items: list[dict],
    depths: list[int],
    starts: list[int],
) -> tuple[list[dict], dict[tuple[str, str], str], list[tuple[int, str, str, int]]]:
    impl_blocks = _impl_blocks(code, depths, starts)
    trait_spans = [
        (item["offset"], item["end"], item["name"]) for item in items if item["kind"] == "trait"
    ]
    scopes: list[dict] = []
    returns: dict[tuple[str, str], str] = {}
    declarations: list[tuple[int, str, str, int]] = []
    for entry in _fn_lines(code, starts):
        offset = entry["name_offset"]
        owner = _owner_at(impl_blocks, trait_spans, offset)
        declarations.append((offset, owner, entry["name"], entry["line"]))
        body_open, body_end = _signature_body(code, entry["match_end"])
        if body_open < 0:
            continue
        header = code[entry["line_offset"] : body_open]
        return_name = _return_type(header)
        if return_name == "Self":
            return_name = owner
        if return_name:
            returns[(owner, entry["name"])] = return_name
            if not owner:
                returns[("", entry["name"])] = return_name
        scopes.append(
            {
                "name": entry["name"],
                "line": entry["line"],
                "owner": owner,
                "body_open": body_open,
                "body_end": body_end,
                "params": _params(header),
            }
        )
    return scopes, returns, declarations


def context(code: str, items: list[dict]) -> dict:
    """Struct fields and method return types one file contributes to the tree."""
    starts = _line_starts(code)
    depths = _depth_by_line(code)
    _scopes, returns, _decls = _build_scopes(code, items, depths, starts)
    return {"fields": _struct_fields(code, items), "returns": returns}


def _scope_at(scopes: list[dict], offset: int) -> dict | None:
    inside = [scope for scope in scopes if scope["body_open"] <= offset <= scope["body_end"]]
    if not inside:
        return None
    return max(inside, key=lambda scope: scope["body_open"])


def _env_at(
    code: str,
    scope: dict,
    offset: int,
    fields: dict[str, dict[str, str]],
    returns: dict[tuple[str, str], str],
) -> dict[str, str]:
    env = dict(scope["params"])
    for start, name, type_name in _bindings(
        code, scope["body_open"], scope["body_end"], fields, returns
    ):
        if start > offset:
            break
        env[name] = type_name
    return env


def _resolve_base(
    base: str, env: dict[str, str], scope: dict, fields: dict[str, dict[str, str]]
) -> str:
    segments = [part.strip() for part in re.split(r"\s*\.\s*", base) if part.strip()]
    if not segments:
        return ""
    if segments[0] == "self":
        current = str(scope.get("owner") or "")
    else:
        current = env.get(segments[0], "")
    for segment in segments[1:]:
        current = fields.get(current, {}).get(segment, "") if current else ""
    return current


def _attribute_prefix(code: str, offset: int) -> bool:
    index = offset - 1
    while index >= 0 and code[index].isspace():
        index -= 1
    if index >= 0 and code[index] == "[":
        index -= 1
        return index >= 0 and code[index] == "#"
    return False


def _bare_events(
    code: str, declaration_offsets: set[int]
) -> list[tuple[int, str, str, tuple | None]]:
    events: list[tuple[int, str, str, tuple | None]] = []
    for match in BARE_CALL_RE.finditer(code):
        name = match.group("name")
        offset = match.start("name")
        if name in RUST_KEYWORDS or offset in declaration_offsets:
            continue
        if _attribute_prefix(code, offset):
            continue
        events.append((offset, "bare", name, None))
    return events


def _collect_events(code: str, declaration_offsets: set[int]) -> list[tuple]:
    events: list[tuple] = []
    for match in CALL_RE.finditer(code):
        label = _call_label(match.group(1), match.group("name"))
        if label:
            events.append((match.start("name"), "path", label, None))
    events.extend(_bare_events(code, declaration_offsets))
    for match in METHOD_CALL_RE.finditer(code):
        base = re.sub(r"\s+", "", match.group("base"))
        events.append((match.start("name"), "method", match.group("name"), base))
    events.sort(key=lambda item: item[0])
    return events


def call_rows(
    code: str,
    items: list[dict],
    depths: list[int],
    rel: str,
    extra_fields: dict[str, dict[str, str]] | None = None,
    extra_returns: dict[tuple[str, str], str] | None = None,
) -> list[dict]:
    """Call rows from path-qualified, instance-method and bare-function calls."""
    starts = _line_starts(code)
    scopes, local_returns, declaration_lines = _build_scopes(code, items, depths, starts)
    fields = {name: dict(table) for name, table in (extra_fields or {}).items()}
    for name, table in _struct_fields(code, items).items():
        fields.setdefault(name, {}).update(table)
    returns = dict(extra_returns or {})
    returns.update(local_returns)
    declaration_offsets = {entry[0] for entry in declaration_lines}
    rows: list[dict] = []
    seen: set[tuple[str, int, str]] = set()
    for offset, kind, value, base in _collect_events(code, declaration_offsets):
        scope = _scope_at(scopes, offset)
        if scope is None:
            continue
        if kind == "path":
            label = value
        elif kind == "bare":
            if value == scope["name"]:
                continue
            label = value
        else:
            env = _env_at(code, scope, offset, fields, returns)
            receiver = _resolve_base(str(base), env, scope, fields)
            if not receiver:
                continue
            if value == scope["name"] and receiver == scope["owner"]:
                continue
            label = f"{receiver}.{value}"
        if not label or label == scope["name"]:
            continue
        if "." in label:
            owner, method = label.split(".", 1)
            if method == scope["name"] and owner in (scope["owner"], scope["name"]):
                continue
        lineno = _line_of(starts, offset)
        key = (scope["name"], lineno, label)
        if key in seen:
            continue
        seen.add(key)
        rows.append(
            {
                "entry": scope["name"],
                "entry_line": scope["line"],
                "call": label,
                "line": lineno,
                "rel": rel,
            }
        )
    return rows


def declarations(code: str, items: list[dict], rel: str) -> list[dict]:
    """Every function/method coordinate, including private helpers."""
    starts = _line_starts(code)
    depths = _depth_by_line(code)
    _scopes, _returns, entries = _build_scopes(code, items, depths, starts)
    rows: list[dict] = []
    seen: set[tuple[str, str, int]] = set()
    for _offset, owner, name, line in entries:
        key = (owner, name, line)
        if key in seen:
            continue
        seen.add(key)
        rows.append({"owner": owner, "name": name, "rel": rel, "line": line})
    return rows
