#!/usr/bin/env python3
"""Draw one repeated Form XObject once, and have every page reference that copy.

Why this exists: the print profile dresses each chapter with the same banner, and the
renderer emits that decoration inside each chapter's own stream, so the merged file
carries one copy of the form per chapter — plus the shading pattern behind it. The PDF way
to draw one thing in many places is one object referenced many times, so the merged file
is rewritten here to do exactly that: identical Form XObjects collapse to one object and
every reference is repointed at it; the copies nothing references any more are dropped by
the save (qpdf writes reachable objects only, `render/pdf_size.py`).

What "identical" means, and why the comparison is not a byte compare: two forms that draw
the same thing routinely spell their resources differently — the renderer numbers the
pattern behind each banner from a per-page counter, so the same gradient arrives as `/P9`
on one page and `/P11` on another. The key therefore renames every resource a form uses to
the digest of what it points at, then compares (dictionary without the loose ends, renamed
stream, resource digests). Forms whose size, position, matrix or resources differ are left
alone: merging those would change what a page draws, and this pass may change where an
object lives, never what it paints.

Rules the pass keeps:

  * a rewrite is adopted only when it is smaller *and* keeps the page count — a document
    that lost a page is a different document, whatever it saved;
  * with no duplicates found nothing is written and the report says so, because a silent
    no-op reads exactly like a pass that bought nothing;
  * the module it needs is the one the structure pass already needs (`pdf_size.available`):
    one dependency, one answer.

Steps (each callable, so a test needs no PDF):

  share(pdf_path)   collapse the duplicates in place, report what changed
  main(argv)        CLI: share a PDF by path
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from typing import Any

_sys = sys
_sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _errors, _log  # noqa: E402
from render import pdf_size  # noqa: E402

# the form-dictionary entries that describe where the bytes live, not what is drawn;
# /Resources is compared structurally through the resource digests instead
_STORAGE_KEYS = frozenset({"/Length", "/Filter", "/DecodeParms"})
_SKIP_KEYS = _STORAGE_KEYS | {"/Resources"}

# a PDF name runs until a delimiter or whitespace; the lookahead keeps `/P1` from
# matching inside `/P11`
_NAME_END = rb"(?![^\s\[\]<>(){}%/])"


def _backend():
    """The PDF library, imported where it is used so a host without it still imports us."""
    import pikepdf  # noqa: PLC0415 - the dependency is optional until a pass runs

    return pikepdf


def _stream_bytes(pdf, obj) -> bytes:
    """A stream's data, raw when the filter is one the library cannot decode."""
    try:
        return bytes(obj.read_bytes())
    except Exception:  # noqa: DCT and friends are not decodable, and need not be
        return bytes(obj.read_raw_bytes())


def _digest(obj, stack: tuple = ()) -> str:
    """A digest of everything `obj` draws, with a cycle hashed by where it closes."""
    pdf = _backend()
    generation = obj.objgen if isinstance(obj, pdf.Object) else (0, 0)
    if generation != (0, 0):
        if generation in stack:
            return f"cycle:{stack.index(generation)}"
        stack = (*stack, generation)
    digest = hashlib.sha256()
    if isinstance(obj, pdf.Stream):
        data = _stream_bytes(pdf, obj)
        digest.update(b"stream" + str(len(data)).encode() + data)
        entries = sorted(
            (str(key), _digest(value, stack))
            for key, value in obj.items()
            if str(key) not in _STORAGE_KEYS
        )
        digest.update(repr(entries).encode())
    elif isinstance(obj, pdf.Dictionary):
        entries = sorted((str(key), _digest(value, stack)) for key, value in obj.items())
        digest.update(b"dict" + repr(entries).encode())
    elif isinstance(obj, pdf.Array):
        digest.update(b"array" + repr([_digest(value, stack) for value in obj]).encode())
    else:
        digest.update(repr(obj).encode())
    return digest.hexdigest()[:16]


def _categories(resources) -> list[tuple[str, Any]]:
    """The `/Resources` categories that name objects (not `/ProcSet`, a list of names)."""
    pdf = _backend()
    if resources is None:
        return []
    return [
        (str(category), entries)
        for category, entries in resources.items()
        if isinstance(entries, pdf.Dictionary)
    ]


def _resource_labels(resources) -> dict[str, str]:
    """One canonical name per resource a form's `/Resources` names.

    The label is the digest of the object, not its name: two forms that draw the same
    thing differ only in how the renderer happened to number the pattern. A name that
    points at two different objects in two categories (not valid in practice) is left
    unrenamed, which can only cost a merge, never break one.
    """
    labels: dict[str, str] = {}
    ambiguous: set[str] = set()
    for _category, entries in _categories(resources):
        for name, value in entries.items():
            label = f"/R{_digest(value)}"
            if str(name) in ambiguous:
                continue
            if labels.setdefault(str(name), label) != label:
                del labels[str(name)]  # one name, two pictures: leave it alone
                ambiguous.add(str(name))
    return labels


def _renamed(stream: bytes, labels: dict[str, str]) -> bytes:
    """The stream with every resource name replaced by its canonical label."""
    if not labels:
        return stream
    ordered = sorted(labels, key=len, reverse=True)
    pattern = re.compile(
        b"|".join(re.escape(name.encode("latin-1")) for name in ordered) + _NAME_END
    )
    return pattern.sub(lambda match: labels[match.group(0).decode("latin-1")].encode(), stream)


def form_key(form) -> tuple:
    """What a Form XObject draws, in a form two equal pictures agree on."""
    resources = form.get("/Resources")
    labels = _resource_labels(resources) if resources is not None else {}
    entries = tuple(
        sorted(
            (str(key), _digest(value)) for key, value in form.items() if str(key) not in _SKIP_KEYS
        )
    )
    used = tuple(
        sorted(
            (category, _digest(value))
            for category, entries in _categories(resources)
            for value in entries.values()
        )
    )
    return (entries, used, _renamed(_stream_bytes(_backend(), form), labels))


def _forms(document) -> list:
    """Every indirect Form XObject in the file."""
    pdf = _backend()
    return [
        obj
        for obj in document.objects
        if isinstance(obj, pdf.Stream) and obj.get("/Subtype") == "/Form"
    ]


def _repoint(container, replacements: dict, seen: set) -> int:
    """Point every reference to a duplicate at the copy kept for it; returns the count.

    The reference to a soft-mask form sits inside a *direct* dictionary
    (`/SMask {/G …}`) held by an indirect ExtGState, so the walk has to descend into
    direct values; an indirect object is its own container and is walked once, which is
    what keeps this linear over the file rather than quadratic through the page tree.
    """
    pdf = _backend()
    generation = container.objgen if isinstance(container, pdf.Object) else (0, 0)
    if generation != (0, 0):
        if generation in seen:
            return 0
        seen.add(generation)
    changed = 0
    if isinstance(container, pdf.Dictionary):
        for key, value in list(container.items()):
            if isinstance(value, pdf.Object) and value.objgen in replacements:
                container[key] = replacements[value.objgen]
                changed += 1
            else:
                changed += _repoint(value, replacements, seen)
    elif isinstance(container, pdf.Array):
        for index in range(len(container)):
            value = container[index]
            if isinstance(value, pdf.Object) and value.objgen in replacements:
                container[index] = replacements[value.objgen]
                changed += 1
            else:
                changed += _repoint(value, replacements, seen)
    return changed


def _pages(path: str) -> int:
    from pypdf import PdfReader

    try:
        return len(PdfReader(path).pages)
    except Exception:  # an unreadable rewrite is a rejected rewrite
        return 0


def share(pdf_path: str) -> dict:
    """Collapse identical Form XObjects; keep the rewrite only when it is sound.

    Returns what happened whether or not it applied: the caller prints it, and a book
    with no duplicates gets a line saying so instead of silence.
    """
    result = {
        "tool": pdf_size.available(),
        "before": 0,
        "after": 0,
        "forms_before": 0,
        "forms_after": 0,
        "objects_before": 0,
        "objects_after": 0,
        "shared": 0,
        "references": 0,
        "applied": False,
    }
    log = _log.get_logger("render.pdf_shared_forms")
    if not result["tool"]:
        log.info("未安装 pikepdf，跳过装饰共享：%s", os.path.basename(pdf_path))
        return result
    pdf = _backend()
    tmp = pdf_path + ".shared.tmp"
    before_pages = 0
    try:
        result["before"] = os.path.getsize(pdf_path)
        before_pages = _pages(pdf_path)
        with pdf.open(pdf_path) as document:
            result["objects_before"] = sum(1 for obj in document.objects if obj.objgen != (0, 0))
            forms = _forms(document)
            result["forms_before"] = len(forms)
            groups: dict[tuple, list] = {}
            for form in forms:
                groups.setdefault(form_key(form), []).append(form)
            replacements = {}
            for members in groups.values():
                kept = members[0]
                for duplicate in members[1:]:
                    replacements[duplicate.objgen] = kept
            result["shared"] = len(replacements)
            if not replacements:
                log.info(
                    "没有可共享的 Form：%s 的 %d 个各不相同",
                    os.path.basename(pdf_path),
                    len(forms),
                )
                result["forms_after"] = len(forms)
                result["objects_after"] = result["objects_before"]
                return result
            seen: set = set()
            for obj in document.objects:
                if obj.objgen != (0, 0):
                    result["references"] += _repoint(obj, replacements, seen)
            document.save(
                tmp,
                object_stream_mode=pdf.ObjectStreamMode.generate,
                compress_streams=True,
                recompress_flate=True,
                stream_decode_level=pdf.StreamDecodeLevel.generalized,
            )
        result["after"] = os.path.getsize(tmp)
        after_pages = _pages(tmp)
        sound = result["after"] < result["before"] and after_pages == before_pages
        if sound:
            os.replace(tmp, pdf_path)
            result["applied"] = True
            with pdf.open(pdf_path) as rewritten:
                result["objects_after"] = sum(
                    1 for obj in rewritten.objects if obj.objgen != (0, 0)
                )
                result["forms_after"] = len(_forms(rewritten))
            log.info(
                "装饰共享 %s：Form %d → %d（%d 处引用改指向），对象 %d → %d，%d → %d B",
                os.path.basename(pdf_path),
                result["forms_before"],
                result["forms_after"],
                result["references"],
                result["objects_before"],
                result["objects_after"],
                result["before"],
                result["after"],
            )
        else:
            log.info(
                "装饰共享未采用：%s %d → %d B，页数 %d → %d",
                os.path.basename(pdf_path),
                result["before"],
                result["after"],
                before_pages,
                after_pages,
            )
    except Exception as error:  # reported, not raised: sharing never fails a build
        log.warning("装饰共享失败：%s（%s）", os.path.basename(pdf_path), error)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Share identical Form XObjects in a PDF.")
    parser.add_argument("pdf", help="PDF to rewrite in place")
    args = parser.parse_args(argv)
    if not os.path.exists(args.pdf):
        raise _errors.ToolError(f"找不到 PDF：{args.pdf}")
    outcome = share(args.pdf)
    if not outcome["tool"]:
        print("pikepdf 未安装，未做任何改写")
    elif outcome["applied"]:
        print(
            f"Form {outcome['forms_before']} → 共享 {outcome['shared']} 份，"
            f"{outcome['before']} → {outcome['after']} B"
        )
    else:
        print("未采用改写（无可共享对象、更大或页数变了），文件保持原样")
    return 0


if __name__ == "__main__":
    raise SystemExit(_errors.run(main))
