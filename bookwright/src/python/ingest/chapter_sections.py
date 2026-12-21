#!/usr/bin/env python3
"""Chapter prose sections that only assemble evidence into reader-facing text.

Split out of `chapter_body.py` so both modules stay reviewable: dependency split
helpers, trade-off/misreading prose, the per-chapter angle, reading checklist,
exercise block and the cross-chapter navigation table. Every sentence derives from
the chapter's own units, coordinates, file sizes and global dependency profile.
"""

from __future__ import annotations

import os

from appendix import TYPE_EMOJI
from factblocks import mark_block as _gen
from ingest import lead_sections, reference_brief, source_model
from lib import _mdutil
from lib._lazy import config as _config

ASPECTS = ("性能与规模", "并发与一致性", "扩展与兼容", "演化与版本")


def _generation() -> dict:
    """Generation limits from the policy, read when asked."""
    return _config.POLICY.get("generation", {})


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    """Markdown table lines, capped for readability."""
    try:
        cap = int(_generation().get("max_api_rows", 20))
    except (TypeError, ValueError):
        cap = 20
    return _mdutil.table(headers, rows, cap)


def internal_dependencies(info: dict, packages: dict | None = None) -> dict[str, int]:
    """Project-internal package imports of one package (external/stdlib excluded)."""
    internal, _external = source_model.dependency_split("", info, packages)
    return internal


def external_dependencies(info: dict, packages: dict | None = None) -> dict[str, int]:
    """Standard-library/third-party imports of one package."""
    _internal, external = source_model.dependency_split("", info, packages)
    return external


def _public_count(unit: dict) -> int:
    """Public entry count for one unit, excluding unexported helpers."""
    return source_model.public_api_count(unit)


def _largest_file(info: dict) -> tuple[str, int]:
    """Largest production file from the real per-file line map, or ('', 0)."""
    raw = info.get("file_lines")
    if not isinstance(raw, dict) or not raw:
        return "", 0
    name, lines = max(raw.items(), key=lambda item: (int(item[1] or 0), str(item[0])))
    return str(name), int(lines or 0)


def _top_unit_anchor(unit: dict) -> str:
    evidence = source_model.evidence_for_unit(unit)
    return str(evidence.get("declaration_anchor") or evidence.get("anchor") or "")


def _misreading_items(ctx: dict) -> list[str]:
    cn = int(ctx.get("cn") or 0)
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    second_pkg = ctx["second_pkg"]
    second_info = ctx["second_info"]
    big = ctx["big"]
    internal = internal_dependencies(top_info)
    external = external_dependencies(top_info)
    file_name, file_lines = _largest_file(top_info)
    big_lines = int(big.get("lines") or 0)
    pkg_lines = max(1, int(top_info.get("lines") or 0))
    share = round(100 * big_lines / pkg_lines)
    items = []
    if file_name:
        items += [
            (
                f"- **误区**（第{cn}章）：把 `{top_pkg}` 的 {pkg_lines:,} 行当成单个类型的复杂度。\n"
                f"  **为什么**：`{big['name']}` 只占包行数的 {share}%（{big_lines:,} 行）；"
                f"第{cn}章最大文件 `{os.path.basename(file_name)}` 实为 {file_lines:,} 行，"
                f"包共 {top_info.get('files', 0)} 个生产文件。"
            ),
            "",
        ]
    else:
        items += [
            (
                f"- **误区**（第{cn}章）：把 `{top_pkg}` 的 {pkg_lines:,} 行都算到 `{big['name']}` 头上。\n"
                f"  **为什么**：`{big['name']}` 只占包行数的 {share}%（{big_lines:,} 行），"
                f"包共 {top_info.get('files', 0)} 个生产文件。"
            ),
            "",
        ]
    dep_bits = []
    if internal:
        dep_bits.append(f"项目内依赖 {len(internal)} 个（首项 `{next(iter(internal))}`）")
    if external:
        dep_bits.append(f"标准库/第三方导入 {len(external)} 个（首项 `{next(iter(external))}`）")
    if dep_bits:
        items += [
            (
                f"- **误区**（第{cn}章）：把 `{top_pkg}` 的全部 import 都当作项目内耦合。\n"
                f"  **为什么**：第{cn}章源码清单把它们分成{'、'.join(dep_bits)}；"
                f"第{cn}章只把项目内包边计入反向依赖与改动传播统计。"
            ),
            "",
        ]
    if len(ctx["pkgs_sorted"]) > 1:
        items += [
            (
                f"- **误区**（第{cn}章）：`{top_pkg}` 与 `{second_pkg}` 可以互换。\n"
                f"  **为什么**：`{top_pkg}` 为 {top_info.get('files', 0)} 个文件、"
                f"{top_info.get('lines', 0):,} 行，`{second_pkg}` 为 "
                f"{second_info.get('files', 0)} 个文件、{second_info.get('lines', 0):,} 行；"
                f"项目内出边分别为 {len(internal)} 与 "
                f"{len(internal_dependencies(second_info))} 条。"
            ),
            "",
        ]
    return items


def _tradeoff_sections(cn: int, ctx: dict, cn_tradeoff: int) -> list[str]:
    """Design trade-offs and the misreading they invite, grounded in chapter facts."""
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    second_pkg = ctx["second_pkg"]
    second_info = ctx["second_info"]
    big = ctx["big"]
    pkgs_sorted = ctx["pkgs_sorted"]
    internal = internal_dependencies(top_info)
    external = external_dependencies(top_info)
    file_name, file_lines = _largest_file(top_info)
    L: list[str] = []
    size_lines = (
        f"`{top_pkg}` 有 {top_info['files']} 个生产文件、{top_info['lines']:,} 行。"
        f"平均每文件 {top_info['lines'] // max(1, top_info['files']):,} 行。"
    )
    if file_name and file_lines:
        size_lines += f"最大文件 `{os.path.basename(file_name)}` 为 {file_lines:,} 行。"
    L += [f"## {cn}.{cn_tradeoff} 设计权衡", "", size_lines, ""]
    big_anchor = _top_unit_anchor(big)
    big_share = round(100 * int(big.get("lines") or 0) / max(1, int(top_info.get("lines") or 0)))
    L += [
        (
            f"核心单元 `{big['name']}` 位于 `{big_anchor}`，源码跨度 {big['lines']:,} 行、"
            f"{_public_count(big)} 个公开入口，占包行数 {big_share}%。"
        ),
        "",
    ]
    dep_text = (
        f"项目内依赖 {len(internal)} 个"
        + (f"（按 import 次数以 `{next(iter(internal))}` 居首）" if internal else "")
        + f"，标准库/第三方导入 {len(external)} 个"
        + (f"（`{next(iter(external))}`）" if external else "")
        + "。"
    )
    L += [dep_text, ""]
    if len(pkgs_sorted) > 1:
        role_a = source_model.role_label(top_info.get("role") or "module")
        role_b = source_model.role_label(second_info.get("role") or "module")
        L += [
            (
                f"与 `{second_pkg}`（{role_b}，{second_info['files']} 个文件、"
                f"{second_info['lines']:,} 行、项目内依赖 "
                f"{len(internal_dependencies(second_info))} 个）对照，"
                f"`{top_pkg}` 为{role_a}，{top_info['files']} 个文件、"
                f"{top_info['lines']:,} 行，两者的规模与依赖方向不同，阅读时按各自职责定位。"
            ),
            "",
        ]
    L += _pitfalls_sections(cn, ctx, cn_tradeoff + 1)
    return L


def _pitfalls_sections(cn: int, ctx: dict, number: int) -> list[str]:
    """The chapter's misconceptions, split out so it can sit in the support tail."""
    return [f"## {cn}.{number} 常见误区", "", *_misreading_items(ctx)]


def _aspect_sections(cn: int, ctx: dict, cn_summary: int) -> list[str]:
    """§N the per-chapter angle, grounded in the chapter's own facts."""
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    second_pkg = ctx["second_pkg"]
    second_info = ctx["second_info"]
    big = ctx["big"]
    pkgs_sorted = ctx["pkgs_sorted"]
    internal = internal_dependencies(top_info)
    external = external_dependencies(top_info)
    units = top_info.get("key_classes") or []
    paths = [row for row in (top_info.get("paths") or []) if isinstance(row, dict)]
    failures = top_info.get("failures") or []
    invariants = top_info.get("invariants") or []
    aspect = ASPECTS[cn % len(ASPECTS)]
    role = source_model.role_label(top_info.get("role") or "module")
    L: list[str] = [
        f"## {cn}.{cn_summary + 2} 本章视角：{aspect}",
        "",
        (
            f"- 从「{aspect}」核对 `{top_pkg}`（{role}）：{top_info.get('files', 0)} 个生产文件、"
            f"{top_info.get('lines', 0):,} 行，源码清单记录 {len(units)} 个候选单元、"
            f"{len(paths)} 条调用路径、{len(failures)} 个失败入口与 {len(invariants)} 条不变量。"
        ),
    ]
    if len(pkgs_sorted) > 1:
        L.append(
            f"- 对照 `{second_pkg}`（{second_info.get('files', 0)} 个文件、"
            f"{second_info.get('lines', 0):,} 行、项目内依赖 "
            f"{len(internal_dependencies(second_info))} 个）：`{top_pkg}` 的项目内依赖为 "
            f"{len(internal)} 个，外部/标准库导入为 {len(external)} 个，"
            f"与 `{big['name']}` 的 {_public_count(big)} 个公开入口一起决定改动边界。"
        )
    else:
        L.append(
            f"- `{big['name']}`（{_top_unit_anchor(big)}）有 "
            f"{_public_count(big)} 个公开入口；项目内依赖 {len(internal)} 个、"
            f"外部/标准库导入 {len(external)} 个，前者参与反向依赖统计。"
        )
    risk = "源码清单未记录失败入口或不变量。"
    if failures or invariants:
        api_ref = reference_brief.section_ref("api_coords", cn)
        risk = (
            f"源码清单记录失败入口 {len(failures)} 个、不变量 {len(invariants)} 条；"
            f"从{aspect}检查改动时先核对这些坐标，再沿 {api_ref} 的入口表定位调用方。"
        )
    L += [f"- {risk}", ""]
    return L


def _checklist_items(
    cn: int,
    ctx: dict,
    internal: dict,
    external: dict,
    failures: list,
    invariants: list,
) -> list[str]:
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    big = ctx["big"]
    requested = max(1, int(_generation().get("checklist_items", 5)))
    dep_names = "、".join(f"`{name}`" for name in list(internal)[:3]) or "无"
    file_name, file_lines = _largest_file(top_info)
    api_ref = reference_brief.section_ref("api_coords", cn)
    items = [
        f"能否说清 `{big['name']}`（{_top_unit_anchor(big)}）的 {_public_count(big)} 个公开入口各自落在哪条源码路径上？",
        f"围绕 `{big['name']}`，`{top_pkg}` 的项目内依赖有 {len(internal)} 个（{dep_names}），外部/标准库导入有 {len(external)} 个；改动公开入口时哪一侧先受影响，依据是什么？",
        f"围绕 `{big['name']}` 核对：源码记录失败入口 {len(failures)} 个、不变量 {len(invariants)} 条；能否各举一例并给出 `{api_ref}` 中的坐标？",
        f"联系 `{big['name']}`，从 `{top_pkg}` 的 {top_info.get('files', 0)} 个生产文件中挑一个，说明包行数 {top_info.get('lines', 0):,} 与单文件长度的差别。",
        (
            (
                f"最大文件 `{os.path.basename(file_name)}` 有 {file_lines:,} 行，"
                if file_name
                else ""
            )
            + f"`{big['name']}` 与其余 {max(0, len(top_info.get('key_classes') or []) - 1)} 个候选单元如何分工，哪些入口属于公开 API、哪些只是内部实现？"
        ),
    ]
    selected = items[:requested] if requested <= len(items) else list(items)
    while len(selected) < requested:
        selected.append(f"复查 `{top_pkg}` 的源码坐标表，确认每个入口的行号与声明类型一致。")
    return selected


def _checklist_sections(
    cn: int,
    packages: dict,
    ctx: dict,
    cn_summary: int,
    *,
    checklist_no: int | None = None,
) -> list[str]:
    """The reading checklist, the cross-index and the further-reading line."""
    top_info = ctx["top_info"]
    internal = internal_dependencies(top_info)
    external = external_dependencies(top_info)
    failures = top_info.get("failures") or []
    invariants = top_info.get("invariants") or []
    cross_num, cross_name = ctx["cross"]
    selected = _checklist_items(cn, ctx, internal, external, failures, invariants)
    number = cn_summary + 3 if checklist_no is None else int(checklist_no)
    L: list[str] = [
        f"## {cn}.{number} 阅读检查清单",
        "",
        f"第{cn}章给出 {len(selected)} 条自查项，逐条确认后再进入下一章。",
        "",
    ]
    for index, item in enumerate(selected, start=1):
        L += [f"{index}. {item}", ""]

    cross_block = cross_index_block(cn, list(packages), number + 1)
    L += cross_block
    further = number + (2 if cross_block else 1)
    if cross_num and cross_name:
        reading_line = f"- 详见第{cross_num}章《{cross_name}》。"
    else:
        reading_line = "- 本书只有本章，暂无相邻章节可延伸。"
    L += [
        f"## {cn}.{further} 延展阅读",
        "",
        reading_line,
        "",
    ]
    return L


def exercise_block(cn: int, pkgs_sorted: list[tuple[str, dict]]) -> list[str]:
    """Four chapter-specific exercises derived from this chapter's own units and facts."""
    items: list[str] = []
    picks = pkgs_sorted[:4] or [("—", {"key_classes": []})]
    types_ref = reference_brief.section_ref("core_types", cn)
    stems = (
        "以 {cls}（{anchor}）为入口，说明它在 `{pkg}` 中与 {cls2} 的分工差异，并给出调用方向。",
        "{cls} 有 {methods} 个公开入口；对照 {cls2}（{anchor2}）说明为什么单独成单元。",
        "从 {cls} 出发画出一次调用经过的包；结合 `{pkg}` 的 {deps} 个项目内依赖说明边界。",
        "若只保留 {cls}（{lines1} 行）或 {cls2}（{lines2} 行）之一，说明会失去哪条入口与代价。",
    )
    package_stems = (
        "以包 `{pkg}` 为入口，说明它的 {files} 个生产文件、{lines:,} 行实现的职责边界与项目内依赖方向。",
        "包 `{pkg}` 没有独立类型或函数，结合其 {files} 个文件与 {lines:,} 行说明这对全书结构意味着什么？",
        "从包 `{pkg}` 出发，列出它记录的项目内依赖 {deps} 个与外部/标准库导入 {external} 个。",
        "若把包 `{pkg}`（{lines:,} 行）合并进相邻包，会带来什么边界与耦合代价？",
    )
    for index in range(int(_generation().get("exercises_per_chapter", 4))):
        pkg, info = picks[index % len(picks)]
        classes = [c for c in (info.get("key_classes") or []) if isinstance(c, dict)]
        if classes:
            first = classes[0]
            second = classes[1] if len(classes) > 1 else first
            first_name = str(first.get("name") or "")
            second_name = str(second.get("name") or first_name)
            first_anchor = _top_unit_anchor(first)
            second_anchor = _top_unit_anchor(second)
            stem = stems[index % len(stems)].format(
                pkg=pkg,
                cls=f"`{first_name}`",
                cls2=f"`{second_name}`",
                anchor=f"`{first_anchor}`",
                anchor2=f"`{second_anchor}`",
                methods=_public_count(first),
                lines1=f"{int(first.get('lines') or 0):,}",
                lines2=f"{int(second.get('lines') or 0):,}",
                deps=len(internal_dependencies(info)),
            )
            hint = (
                f"> 提示：第{cn}章 {types_ref} 的表格给出 `{first_name}` 的规模与公开方法数，"
                "先按那一行定位再进源码。"
            )
        else:
            stem = package_stems[index % len(package_stems)].format(
                pkg=pkg,
                files=info.get("files", 0),
                lines=int(info.get("lines") or 0),
                deps=len(internal_dependencies(info)),
                external=len(external_dependencies(info)),
            )
            hint = f"> 提示：第{cn}章 {types_ref} 的表格给出 `{pkg}` 的规模与职责，先按那一行定位再进源码。"
        emoji, stars = TYPE_EMOJI[index % 3], "★" * (index + 1)
        items += [
            f"**{index + 1}. {emoji}{stars} {stem}**",
            "",
            hint,
            f"> 回顾：{types_ref} 核心类型",
            "",
        ]
    return items


def cross_index_block(cn: int, packages: list[str], nxt: int) -> list[str]:
    """Navigation table: each referenced package -> every chapter that owns a unit of it."""
    owners = _config.chapter_packages()
    chapter_titles = _config.chapter_titles()
    numbering = _config.chapter_numbering()
    owner_of: dict[str, list[tuple[int, str]]] = {}
    for chapter, pkgs in owners.items():
        nums = numbering.get(chapter) or [0]
        names = chapter_titles.get(chapter) or [chapter]
        for package in pkgs:
            base = package.split("@", 1)[0]
            entry = (int(nums[0]), lead_sections.space_text(str(names[0])))
            bucket = owner_of.setdefault(base, [])
            if entry not in bucket:
                bucket.append(entry)
    rows = []
    for package in packages:
        candidates = owner_of.get(package.split("@", 1)[0]) or []
        if not candidates:
            continue
        refs = "、".join(f"第{number}章《{title}》" for number, title in candidates)
        rows.append([f"`{package}`", refs])
    if not rows:
        return []
    out = [f"## {cn}.{nxt} 跨章索引", ""]
    out += _gen(
        "cross-index",
        [
            (
                f"第{cn}章引用或共享的包如下；同一包拆成多章时列出全部主责章节（含本章），"
                "按章号顺序阅读。"
            ),
            "",
            *_table(["包", "主责章节"], rows),
        ],
    )
    return out
