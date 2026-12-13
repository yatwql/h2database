#!/usr/bin/env python3
"""Take the heading markers back out of the delivered text layer.

`render/pdf_markers.py` writes `__hdr_N__`/`__CONTENT__` into each heading so the build
can read back which page the heading landed on. The marker is 3px white — invisible on
paper, and still real text: copy, search, speak and every accessibility tool read it, so
a reader pasting a passage gets `__hdr_9__路径 E：…` in front of the title.

The markers are needed until the outline and the printed TOC's links are written, and
after that they are litter. Removing them means editing the content streams, which is
only sound if the codes are decoded first: a marker is not a byte sequence to search for
— it is whatever the font's subset happens to number those glyphs — so each run is
decoded through its font's `/ToUnicode` (`render/pdf_font_map.cmap_text`, the one CMap
reader), and the codes that spell a marker are rewritten:

  * to the font's own code for U+0020 when it has one, which keeps the advance and so
    leaves every glyph after it where it was;
  * to nothing when it has none, which shifts the rest of that 3px run by 3px at worst.

A run drawn with a face that states no `/ToUnicode` cannot be decoded, so it is left
alone and counted: a silent no-op would read exactly like a file that had nothing to
strip. `strip` is idempotent (a second pass finds no marker) and writes nothing when no
page carries one.

What this module does not do: it does not judge the result. `render/verify_pdf.py` reads
the delivered file and fails the build when any page's text still contains a marker.
"""

from __future__ import annotations

import importlib.util
from typing import Any

from lib import _log, pdf_pages
from render import pdf_font_map
from render.pdf_markers import MARKER_TEXT_RE

MODULE = "pikepdf"

# The operators that draw a string, and where the string sits among their operands
# (`'` and `"` move to the next line first, `TJ` draws an array of strings and kerning)
SHOW_ONE = ("Tj", "'", '"')
SHOW_MANY = ("TJ",)
# What a code with no `/ToUnicode` entry decodes to: no marker can match across it, so a
# run whose marker depends on that code keeps the code instead of guessing
UNKNOWN = "\ufffd"


def available() -> str | None:
    """The reader's version, or None when this host does not have it."""
    try:
        spec = importlib.util.find_spec(MODULE)
    except (ImportError, ValueError):
        spec = None
    if spec is None:
        return None
    import pikepdf  # noqa: PLC0415 - only needed once a file is actually stripped

    return str(pikepdf.__version__)


def marker_pages(pdf_path: str) -> list[int]:
    """The 0-based indexes of the pages whose text layer still shows a marker."""
    return [
        index
        for index, text in enumerate(pdf_pages.cached_page_texts(pdf_path))
        if MARKER_TEXT_RE.search(text)
    ]


def strip(pdf_path: str) -> dict:
    """Remove every marker from every page's text layer, in place.

    The result is what the caller reports: `pages` and `runs` rewritten, `markers` taken
    out, `undecodable` runs left as they were because their face states no `/ToUnicode`,
    and `skipped` naming the reason nothing could be done at all (an empty string means
    the pass ran).
    """
    result: dict[str, Any] = {
        "pages": 0,
        "runs": 0,
        "markers": 0,
        "undecodable": 0,
        "fonts": 0,
        "skipped": "",
    }
    if available() is None:
        result["skipped"] = f"未安装 {MODULE}"
        return result
    import pikepdf  # noqa: PLC0415 - only needed once a file is actually stripped

    with pikepdf.open(pdf_path, allow_overwriting_input=True) as pdf:
        faces: dict[tuple, dict] = {}
        for page in pdf.pages:
            counts = _strip_page(pdf, page, faces)
            # an undecodable run is reported even on a page that had nothing to strip:
            # that is the reading that says the pass could not see the whole file
            result["undecodable"] += counts["undecodable"]
            if not counts["markers"]:
                continue
            result["pages"] += 1
            result["runs"] += counts["runs"]
            result["markers"] += counts["markers"]
        result["fonts"] = len(faces)
        # a file with no marker is left exactly as the renderer wrote it
        if result["pages"]:
            pdf.save(pdf_path)
    return result


def _strip_page(pdf: Any, page: Any, faces: dict[tuple, dict]) -> dict:
    """Rewrite one page's content stream; returns what it changed on that page."""
    import pikepdf  # noqa: PLC0415 - the caller has already imported it

    instructions = pikepdf.parse_content_stream(page)
    counts = {"runs": 0, "markers": 0, "undecodable": 0}
    face: dict | None = None
    rewritten: list = []
    changed = False
    for instruction in instructions:
        operator = str(instruction.operator)
        if operator == "Tf":
            face = _face(page, str(instruction.operands[0]), faces)
            rewritten.append(instruction)
            continue
        if operator not in SHOW_ONE + SHOW_MANY:
            rewritten.append(instruction)
            continue
        if face is None or not face["codes"]:
            # text drawn before any `Tf`, or with a face that states no `/ToUnicode`:
            # there is nothing to decode the run with, so it is left as the renderer
            # wrote it and counted
            counts["undecodable"] += 1
            rewritten.append(instruction)
            continue
        updated, markers = _strip_run(instruction, face, operator)
        if not markers:
            rewritten.append(instruction)
            continue
        counts["markers"] += markers
        counts["runs"] += 1
        changed = True
        rewritten.append(updated)
    if changed:
        page.Contents = pdf.make_stream(pikepdf.unparse_content_stream(rewritten))
    return counts


def _face(page: Any, name: str, faces: dict[tuple, dict]) -> dict | None:
    """The `code → text` table (and code width) of the face a `Tf` selected.

    Empty when the face states no `/ToUnicode` — the caller counts that run as
    undecodable — and None when the name is not in the page's resources at all. Faces
    repeat across a chapter's pages, so the table is read once per object.
    """
    resources = page.Resources.get("/Font") if "/Font" in page.Resources else None
    if resources is None or name not in resources:
        return None
    font = resources[name]
    try:
        key = font.objgen
    except Exception:  # a direct font dictionary has no object number to key by
        key = (0, id(font))
    if key in faces:
        entry = faces[key]
    else:
        stream = font.get("/ToUnicode")
        table = pdf_font_map.cmap_text(stream.read_bytes()) if stream is not None else {}
        # a Type0 face draws two bytes per code (Identity-H, which is what the renderer
        # writes); every other subtype draws one. The width is the face's, not the run's
        width = 2 if str(font.get("/Subtype")) == "/Type0" else 1
        entry = {"codes": table, "width": width, "space": _space_code(table, width)}
        faces[key] = entry
    return entry


def _space_code(table: dict[int, str], width: int) -> bytes | None:
    """The face's own code for U+0020, or None when it states none."""
    for code, text in table.items():
        if text == " " and code.bit_length() <= width * 8:
            return code.to_bytes(width, "big")
    return None


def _is_text(item: Any) -> bool:
    """Whether an item of a `TJ` array is text this pass can rewrite.

    Only pikepdf's own objects are: the array's other items are the numbers between its
    strings (pikepdf hands a PDF real back as a `Decimal`), and pikepdf decodes a PDF
    `null` to `None`. `bytes()` on any of those raises and would take the delivery down
    with it, so the predicate states what text is rather than what it is not.
    """
    import pikepdf  # noqa: PLC0415 - the caller has already imported it

    return isinstance(item, pikepdf.Object)


def _strip_run(instruction: Any, face: dict, operator: str) -> tuple[Any, int]:
    """(the instruction with its markers rewritten, how many markers it carried)."""
    if operator in SHOW_MANY:
        sequence = instruction.operands[0]
        markers = 0
        items = []
        for item in sequence:
            if not _is_text(item):
                items.append(item)  # the operand of `TJ` either way
                continue
            updated, found = _strip_bytes(bytes(item), face)
            markers += found
            items.append(_string(updated) if found else item)
        if not markers:
            return instruction, 0
        return _instruction([_array(items)] + list(instruction.operands[1:]), operator), markers
    updated, found = _strip_bytes(bytes(instruction.operands[-1]), face)
    if not found:
        return instruction, 0
    operands = list(instruction.operands[:-1]) + [_string(updated)]
    return _instruction(operands, operator), found


def _strip_bytes(raw: bytes, face: dict) -> tuple[bytes, int]:
    """(the run's bytes with its markers rewritten, how many markers it carried)."""
    width = face["width"]
    complete = len(raw) // width * width
    chunks = [raw[index : index + width] for index in range(0, complete, width)]
    texts = [face["codes"].get(int.from_bytes(chunk, "big")) for chunk in chunks]
    texts = [UNKNOWN if text is None else text for text in texts]
    spans = [match.span() for match in MARKER_TEXT_RE.finditer("".join(texts))]
    if not spans:
        return raw, 0
    starts: list[int] = []
    offset = 0
    for text in texts:
        starts.append(offset)
        offset += len(text)
    hit = [False] * len(chunks)
    for begin, end in spans:
        for index, start in enumerate(starts):
            if start < end and begin < start + len(texts[index]):
                hit[index] = True
    kept: list[bytes] = []
    for index, chunk in enumerate(chunks):
        if not hit[index]:
            kept.append(chunk)
        elif face["space"] is not None:
            kept.append(face["space"])
    # an incomplete trailing code is not decodable text: it is carried through as it is
    return b"".join(kept) + raw[complete:], len(spans)


def _string(raw: bytes) -> Any:
    import pikepdf  # noqa: PLC0415 - the caller has already imported it

    return pikepdf.String(raw)


def _array(items: list) -> Any:
    import pikepdf  # noqa: PLC0415 - the caller has already imported it

    return pikepdf.Array(items)


def _instruction(operands: list, operator: str) -> Any:
    import pikepdf  # noqa: PLC0415 - the caller has already imported it

    return pikepdf.ContentStreamInstruction(operands, pikepdf.Operator(operator))


def log_result(pdf_path: str, result: dict, logger: Any = None) -> None:
    """One line per file, whether the pass removed markers or could not run."""
    log = logger or _log.get_logger("render.pdf_marker_text")
    if result["skipped"]:
        log.warning("%s：标记未剥离（%s）", pdf_path, result["skipped"])
        return
    log.info(
        "%s：%s 页文字层中的 %s 个标记已剥离（%s 条文字串），%s 条文字串字体不可解码、保持原样",
        pdf_path,
        result["pages"],
        result["markers"],
        result["runs"],
        result["undecodable"],
    )
