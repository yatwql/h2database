#!/usr/bin/env python3
"""Plan a fresh book's chapters from its source inventory.

A newly scaffolded book starts with one placeholder chapter; this step proposes the
chapter plan (titles, blurbs, package ownership) from the digest, using the book's
LLM prompt when available and a deterministic package grouping otherwise, then writes
the `[chapters]` tables in `book.toml`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil

TEST_PACKAGE_RE = re.compile(r"(^|[/.])(tests?|test_[^/]*|[^/]*_test)$")
CHAPTER_SECTION_RE = re.compile(r"^\[(?!chapters).*", re.MULTILINE)


def _inventory_path() -> str:
    return _config.state_path("source-inventory.json")


def _is_test_package(name: str) -> bool:
    return bool(TEST_PACKAGE_RE.search(name))


def _brief(packages: dict) -> list[dict]:
    rows = []
    for name, info in sorted(packages.items(), key=lambda kv: -int(kv[1].get("lines") or 0)):
        classes = [str(c.get("name") or "") for c in (info.get("key_classes") or [])[:4]]
        rows.append(
            {
                "package": name,
                "files": info.get("files", 0),
                "lines": info.get("lines", 0),
                "classes": classes,
                "summary": str(info.get("summary") or "")[:120],
            }
        )
    return rows


def _slug(value: str) -> str:
    text = re.sub(r"[^0-9A-Za-z]+", "-", value.strip().lower()).strip("-")
    return text or "chapter"


def _union_groups(names: list[str], edges: list[tuple[str, str]]) -> list[list[str]]:
    """Connected components over the names, preserving the input order inside each."""
    parent = {name: name for name in names}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in edges:
        if a in parent and b in parent:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra
    buckets: dict[str, list[str]] = {}
    for name in names:
        buckets.setdefault(find(name), []).append(name)
    return list(buckets.values())


def _pack_groups(
    groups: list[list[str]], weights: dict[str, int], limit: int
) -> list[list[str]]:
    """Keep related groups together while balancing chapter sizes into `limit` buckets."""
    ordered = sorted(groups, key=lambda g: -sum(weights.get(n, 0) for n in g))
    count = max(1, min(limit, len(ordered)))
    buckets: list[list[str]] = [[] for _ in range(count)]
    totals = [0] * count
    for group in ordered:
        target = min(range(count), key=lambda i: totals[i])
        buckets[target].extend(group)
        totals[target] += sum(weights.get(n, 0) for n in group)
    return [bucket for bucket in buckets if bucket]


def _unit_chapters(package: str, info: dict) -> list[dict] | None:
    """Split a package into chapters by code-related units (`package@unit` selectors).

    Units are clustered by the package's call paths and by the files they share, then
    the clusters are packed into at most four balanced chapters. Constants or tiny
    units therefore travel with the file/type they belong to instead of getting their
    own chapter just because they sort high.
    """
    classes = [c for c in (info.get("classes") or []) if c.get("name")]
    classes.sort(key=lambda c: -int(c.get("lines") or 0))
    if len(classes) < 2:
        return None
    by_name = {c["name"]: c for c in classes}
    edges: list[tuple[str, str]] = []
    for row in info.get("paths") or []:
        entry = str(row.get("entry") or "").split(".")[0]
        sink = str(row.get("sink") or "").split(".")[0]
        if entry in by_name and sink in by_name:
            edges.append((entry, sink))
    for c in classes:
        file_key = "file:" + str(c.get("file") or c.get("rel") or c["name"])
        if file_key not in by_name:
            by_name[file_key] = c
        edges.append((c["name"], file_key))
    names = [*by_name]
    groups = _union_groups(names, edges)
    top = {c["name"]: int(c.get("lines") or 0) for c in classes}
    for group in groups:
        if any(name.startswith("file:") for name in group):
            for name in group:
                if name in top:
                    continue
                top[name] = 0
    buckets = _pack_groups(groups, top, min(4, len(classes)))
    plan: list[dict] = []
    for bucket in buckets:
        chunk = [by_name[name] for name in bucket if name in by_name and not name.startswith("file:")]
        if not chunk:
            continue
        chunk.sort(key=lambda c: -int(c.get("lines") or 0))
        selectors = [f"{package}@{c['name']}" for c in chunk]
        names_in = [c["name"] for c in chunk]
        first = names_in[0]
        title = f"{package}：{first}" if len(names_in) == 1 else f"{package}：{first} 等"
        summary = str(chunk[0].get("summary") or "")
        plan.append(
            {
                "slug": f"{len(plan) + 1}-{_slug(package.replace('/', '-'))}-{_slug(first)}",
                "title": title,
                "blurb": (summary or f"{package} 的 {first} 等单元")[:80],
                "packages": selectors,
            }
        )
    return plan or None


def _split_candidates(kept: dict) -> list[str]:
    """Packages worth splitting into unit chapters: a lone package, or a dominant one."""
    if len(kept) == 1:
        return list(kept)
    total = sum(int(i.get("lines") or 0) for i in kept.values()) or 1
    ranked = sorted(kept.items(), key=lambda kv: -int(kv[1].get("lines") or 0))
    top_name, top_info = ranked[0]
    top_share = int(top_info.get("lines") or 0) / total
    if top_share >= 0.5 and len(top_info.get("classes") or []) >= 4:
        return [top_name]
    return []


def _scope(packages: dict, kept: dict) -> set[str]:
    """What a plan must cover: unit selectors for splittable packages, else packages."""
    allowed: set[str] = set(kept)
    for package in _split_candidates(kept):
        info = kept[package]
        classes = [c for c in (info.get("classes") or []) if c.get("name")]
        if len(classes) < 2:
            continue
        allowed.discard(package)
        allowed.update(f"{package}@{c['name']}" for c in classes)
    return allowed


def _package_groups(kept: dict) -> list[list[str]]:
    """Cluster packages by declared dependencies, keeping related packages together."""
    names = [name for name, _info in sorted(kept.items(), key=lambda kv: -int(kv[1].get("lines") or 0))]
    edges: list[tuple[str, str]] = []
    for name, info in kept.items():
        for dep in (info.get("depends_on") or {}):
            dep_name = str(dep)
            if dep_name in kept:
                edges.append((name, dep_name))
            else:
                for other in kept:
                    if other.endswith("/" + dep_name) or other.endswith("." + dep_name):
                        edges.append((name, other))
    groups = _union_groups(names, edges)
    weights = {name: int(info.get("lines") or 0) for name, info in kept.items()}
    return _pack_groups(groups, weights, 6)


def _deterministic_plan(packages: dict) -> list[dict]:
    kept = {name: info for name, info in packages.items() if not _is_test_package(name)}
    if not kept:
        kept = dict(packages)
    split_names = _split_candidates(kept)
    if split_names:
        plan: list[dict] = []
        for package in split_names:
            split = _unit_chapters(package, kept[package]) or []
            plan.extend(split)
        others = {name: info for name, info in kept.items() if name not in split_names}
        if others:
            ordered = sorted(others.items(), key=lambda kv: -int(kv[1].get("lines") or 0))
            for name, info in ordered:
                summary = str(info.get("summary") or rendered_name(name))
                plan.append(
                    {
                        "slug": f"{len(plan) + 1}-{_slug(name.replace('/', '-'))}",
                        "title": name,
                        "blurb": summary[:80],
                        "packages": [name],
                    }
                )
        if plan:
            return plan
    ordered = sorted(kept.items(), key=lambda kv: -int(kv[1].get("lines") or 0))
    groups = [[name] for name, _info in ordered]
    if len(groups) > 6:
        groups = _package_groups(kept)
    plan: list[dict] = []
    for index, names in enumerate(groups, start=1):
        first = names[0]
        title = first if len(names) == 1 else f"{first} 及相关包"
        summary = str(kept[first].get("summary") or rendered_name(first))
        plan.append(
            {
                "slug": f"{index}-{_slug(first.replace('/', '-'))}",
                "title": title,
                "blurb": summary[:80],
                "packages": names,
            }
        )
    return plan


def rendered_name(package: str) -> str:
    return package.replace("/", " / ")


def _validate_plan(raw: object, allowed: set[str]) -> list[dict] | None:
    if not isinstance(raw, list) or not raw:
        return None
    seen: set[str] = set()
    used_slugs: set[str] = set()
    out: list[dict] = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            return None
        packages = [p for p in (item.get("packages") or []) if p in allowed and p not in seen]
        if not packages:
            continue
        seen.update(packages)
        slug = _slug(str(item.get("slug") or f"{index}-{packages[0].replace('/', '-')}"))
        if not slug[:1].isalnum() or slug in used_slugs:
            slug = f"{index}-{slug}"
        used_slugs.add(slug)
        title = str(item.get("title") or packages[0]).strip()[:80]
        blurb = str(item.get("blurb") or title).strip()[:160]
        out.append({"slug": slug, "title": title, "blurb": blurb, "packages": packages})
    if not out or seen != allowed:
        return None
    return out


def _llm_plan(packages: dict) -> list[dict] | None:
    kept = {name: info for name, info in packages.items() if not _is_test_package(name)}
    if not kept:
        kept = dict(packages)
    split_names = set(_split_candidates(kept))
    if split_names:
        brief_rows = []
        for name, info in kept.items():
            if name in split_names:
                for c in sorted(
                    (info.get("classes") or []), key=lambda c: -int(c.get("lines") or 0)
                ):
                    brief_rows.append(
                        {
                            "selector": f"{name}@{c.get('name')}",
                            "lines": c.get("lines", 0),
                            "summary": str(c.get("summary") or "")[:120],
                        }
                    )
            else:
                brief_rows.append(
                    {
                        "selector": name,
                        "lines": info.get("lines", 0),
                        "classes": [
                            str(c.get("name") or "") for c in (info.get("key_classes") or [])[:4]
                        ],
                        "summary": str(info.get("summary") or "")[:120],
                    }
                )
        prompt_payload = json.dumps(brief_rows, ensure_ascii=False, indent=1)
    else:
        prompt_payload = json.dumps(_brief(kept), ensure_ascii=False, indent=1)
    try:
        from lib import _llm, _llm_prompts

        prompt = _llm_prompts.render("plan", {"packages": prompt_payload})
        text = _llm.complete(prompt, scenario="chapter-draft")
    except Exception as exc:
        print(
            f"  [warn] LLM chapter plan unavailable ({exc}); using deterministic grouping",
            file=sys.stderr,
        )
        return None
    match = re.search(r"\[.*\]", text or "", re.DOTALL)
    if not match:
        return None
    try:
        raw = json.loads(match.group(0))
    except ValueError:
        return None
    return _validate_plan(raw, _scope(packages, kept))


def _chapters_block(plan: list[dict]) -> str:
    lines = ["[chapters]", "ladder = []", ""]
    files = [f"ch-{item['slug']}.md" for item in plan]
    lines.append("files = " + json.dumps(["cover.md", *files], ensure_ascii=False))
    lines += ['front_glob = "front/*.md"', 'back_glob = "back/*.md"', ""]
    lines += ["[chapters.titles]"]
    for item, name in zip(plan, files, strict=True):
        lines.append(f"{json.dumps(name)} = {json.dumps([item['title']], ensure_ascii=False)}")
    lines += ["", "[chapters.numbering]"]
    for number, name in enumerate(files, start=1):
        lines.append(f"{json.dumps(name)} = [{number}]")
    lines += ["", "[chapters.coverage]"]
    for number, name in enumerate(files, start=1):
        lines.append(f"{json.dumps(name)} = [{number}]")
    lines += ["", "[chapters.packages]"]
    for item, name in zip(plan, files, strict=True):
        lines.append(f"{json.dumps(name)} = {json.dumps(item['packages'], ensure_ascii=False)}")
    lines += ["", "[chapters.blurbs]"]
    for number, item in enumerate(plan, start=1):
        lines.append(f'"{number}" = {json.dumps(item["blurb"], ensure_ascii=False)}')
    return "\n".join(lines) + "\n"


def write_plan(plan: list[dict], book_toml: str) -> list[str]:
    """Replace the `[chapters...]` block in book.toml; returns the new chapter files."""
    text = _fsutil.read_text(book_toml)
    start = text.find("[chapters]")
    if start < 0:
        raise ValueError(f"{book_toml} has no [chapters] block")
    match = CHAPTER_SECTION_RE.search(text, start + 1)
    end = match.start() if match else len(text)
    old_block = text[start:end]
    ladder = re.search(r"^ladder\s*=.*$", old_block, re.MULTILINE)
    block = _chapters_block(plan)
    if ladder:
        lines = block.splitlines()
        lines[1] = ladder.group(0)
        block = "\n".join(lines) + "\n"
    _fsutil.write_text(book_toml, text[:start] + block + text[end:])
    return [f"ch-{item['slug']}.md" for item in plan]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--llm", action="store_true", help="ask the configured LLM for the plan")
    parser.add_argument("--dry-run", action="store_true", help="print the plan without writing")
    args = parser.parse_args(argv)
    path = _inventory_path()
    if not os.path.isfile(path):
        print(f"error: run digest.py first ({path} missing)", file=sys.stderr)
        return 2
    try:
        inventory = json.loads(_fsutil.read_text(path))
    except json.JSONDecodeError as exc:
        print(f"error: invalid inventory {path}: {exc}", file=sys.stderr)
        return 2
    packages = inventory.get("packages") or {}
    if not packages:
        print("章节规划：源码清单里没有包，跳过")
        return 0
    plan = (_llm_plan(packages) if args.llm else None) or _deterministic_plan(packages)
    source = "LLM" if args.llm and plan != _deterministic_plan(packages) else "确定性分组"
    if args.dry_run:
        print(f"章节规划预览（{source}，未写入）：{len(plan)} 章")
        for item in plan:
            print(f"  {item['title']}：{', '.join(item['packages'])}")
        return 0
    book_toml = _config.current().book_toml
    stamp = time.strftime("%Y-%m-%d_%H%M%S")
    backup = os.path.join(_config.current().tmp_dir(), "generated-backup", stamp, "book.toml")
    try:
        _fsutil.ensure_dir(backup)
        shutil.copy2(book_toml, backup)
        print(f"book.toml 已备份 → {os.path.relpath(backup, _config.TOOLCHAIN_ROOT)}")
    except OSError as exc:
        print(f"  [warn] book.toml 备份失败（{exc}），继续写入", file=sys.stderr)
    old_names = _config.current().chapter_names(include_cover=False)
    files = write_plan(plan, book_toml)
    for name in old_names:
        if name in files:
            continue
        old = _config.current().manuscript(name)
        if os.path.isfile(old) and "scaffold:placeholder" in _fsutil.read_text(old):
            try:
                os.remove(old)
            except OSError:
                pass
    print(f"章节规划（{source}）：{len(plan)} 章")
    for item in plan:
        print(f"  {item['title']}：{', '.join(item['packages'])}")
    return 0


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
