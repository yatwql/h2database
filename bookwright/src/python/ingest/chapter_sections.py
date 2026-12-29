#!/usr/bin/env python3
"""Chapter prose sections that only assemble evidence into reader-facing text.

Split out of `chapter_body.py` so both modules stay reviewable: dependency split
helpers, trade-off/misreading prose, the per-chapter angle, reading checklist,
exercise block and the cross-chapter navigation table. Every sentence derives from
the chapter's own units, coordinates, file sizes and global dependency profile.
"""

from __future__ import annotations

import os
from typing import NamedTuple, cast

from ingest import chapter_facts, reference_brief, source_model
from ingest.chapter_index import cross_index_block
from ingest.chapter_path_refs import (
    _clip,
    _failure_sample,
    _file_owner,
    _file_siblings,
    _invariant_sample,
    _largest_file,
    _path_sample,
    _public_count,
    _sibling_phrase,
    _top_unit_anchor,
    _unit_file,
    _unit_path_refs,
    _unit_rows,
    _zero_entry_units,
)
from ingest.chapter_path_refs import (
    _coord as _coord,
)
from ingest.chapter_path_refs import (
    _file_units as _file_units,
)
from lib import _mdutil
from lib._lazy import config as _config

ASPECTS = ("性能与规模", "并发与一致性", "扩展与兼容", "演化与版本")

EVIDENCE_KEY = tuple[str, tuple[str, ...]]


class _Exercise(NamedTuple):
    stem: str
    hint: str
    review: str
    key: EVIDENCE_KEY


class _ChecklistItem(NamedTuple):
    text: str
    exercise_key: EVIDENCE_KEY
    dedupe_keys: tuple[EVIDENCE_KEY, ...]


def _evidence_key(topic: str, coords: str | list[str] | tuple[str, ...] | set[str]) -> EVIDENCE_KEY:
    """Topic and coordinate set that identify one exercise or checklist claim."""
    values = [coords] if isinstance(coords, str) else [str(item) for item in coords]
    return topic, tuple(sorted({value.strip() for value in values if value.strip()}))


def _same_evidence(left: EVIDENCE_KEY, right: EVIDENCE_KEY) -> bool:
    if left[0] != right[0]:
        return False
    left_coords, right_coords = set(left[1]), set(right[1])
    return left_coords <= right_coords or right_coords <= left_coords


def _is_duplicate(key: EVIDENCE_KEY, keys: list[EVIDENCE_KEY]) -> bool:
    return any(_same_evidence(key, other) for other in keys)


def _check_item(text: str, key: EVIDENCE_KEY, *more: EVIDENCE_KEY) -> _ChecklistItem:
    return _ChecklistItem(text, key, more or (key,))


def _generation() -> dict:
    """Generation limits from the policy, read when asked."""
    return _config.POLICY.get("generation", {})


def _fact_coord(row: dict) -> str:
    """Plain `file:line` coordinate of one fact row, or its file when line is absent."""
    anchor = str(row.get("anchor") or "").strip()
    if anchor:
        return anchor
    return _coord(row.get("rel") or row.get("file"), row.get("line")).strip("`")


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


def _scale_misreading(cn: int, ctx: dict, verb: str) -> tuple[str, str]:
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    big = ctx["big"]
    big_name = str(big.get("name") or "")
    if not big_name or not _unit_rows(top_info):
        return "", ""
    file_name, file_lines = _largest_file(top_info)
    big_lines = int(big.get("lines") or 0)
    pkg_lines = max(1, int(top_info.get("lines") or 0))
    share = round(100 * big_lines / pkg_lines)
    claim = f"{verb} `{top_pkg}` 的 {pkg_lines:,} 行当成 `{big_name}` 一个单元的实现量"
    why = (
        f"`{big_name}` 只占包行数的 {share}%（{big_lines:,} 行）；"
        f"第{cn}章另有 {max(0, len(_unit_rows(top_info)) - 1)} 个候选单元，"
        f"全包共 {top_info.get('files', 0)} 个生产文件。"
    )
    if file_name:
        why += f"最大文件 `{os.path.basename(file_name)}` 为 {file_lines:,} 行。"
    return claim, why


def _coupling_misreading(cn: int, ctx: dict, verb: str) -> tuple[str, str]:
    top_pkg = ctx["top_pkg"]
    big_name = str(ctx["big"].get("name") or top_pkg)
    internal = internal_dependencies(ctx["top_info"])
    external = external_dependencies(ctx["top_info"])
    if internal:
        first = next(iter(internal))
        claim = f"{verb} `{top_pkg}` 的 {len(external)} 个外部导入都当作 `{big_name}` 的项目内耦合"
        why = (
            f"项目内依赖只有 {len(internal)} 个（首项 `{first}`），外部/标准库导入不计入"
            f"反向依赖与改动传播统计。"
        )
        return claim, why
    first = next(iter(external), "")
    claim = f"{verb} `{top_pkg}` 的 0 个项目内依赖理解成 `{big_name}` 没有外部边界"
    why = f"第{cn}章清单仍记录 {len(external)} 个标准库/第三方导入"
    why += f"（首项 `{first}`）；入口仍通过 import 与运行库耦合。" if first else "。"
    return claim, why


def _evidence_misreading(cn: int, ctx: dict, verb: str) -> tuple[str, str]:
    top_pkg = ctx["top_pkg"]
    big_name = str(ctx["big"].get("name") or top_pkg)
    api_ref = reference_brief.section_ref("api_coords", cn)
    failure = _failure_sample(ctx["top_info"])
    if failure:
        claim = f"{verb}第{cn}章记录的 {failure['count']} 个失败入口当成 `{top_pkg}` 的全部失败面"
        why = (
            f"{failure['coord']} 的 {failure['kind']} 触发条件是「{failure['reason']}」；"
            f"其余入口是否失败要沿 {api_ref} 的调用表核对。"
        )
        return claim, why
    claim = f"{verb} `{top_pkg}` 的失败入口记录为空当成 `{big_name}` 没有失败路径"
    why = (
        f"第{cn}章失败路径表为空只说明清单没有记录到 panic/throw；"
        f"对照 {api_ref} 的入口表与源码分支，才能判断是否存在未被抽取的失败返回。"
    )
    return claim, why


def _invariant_misreading(cn: int, ctx: dict, verb: str) -> tuple[str, str]:
    top_pkg = ctx["top_pkg"]
    big_name = str(ctx["big"].get("name") or top_pkg)
    types_ref = reference_brief.section_ref("core_types", cn)
    invariant = _invariant_sample(ctx["top_info"])
    if invariant:
        kinds = sorted(
            {
                str(row.get("kind") or "不变量")
                for row in (ctx["top_info"].get("invariants") or [])
                if isinstance(row, dict)
            }
        )
        kind_label = (
            "注释" if kinds == ["comment"] else ("断言" if kinds == ["assert"] else "注释/断言")
        )
        claim = (
            f"{verb}第{cn}章 {invariant['count']} 条{kind_label}型不变量当成 `{top_pkg}` 的全部约束"
        )
        why = (
            f"清单只收录源码中可直接定位的线索，例如 {invariant['coord']} 的"
            f"「{invariant['text']}」；`{big_name}` 的参数前置条件不会全部出现在表里。"
        )
        return claim, why
    claim = f"{verb} `{top_pkg}` 的不变量记录为空当成 `{big_name}` 的入口没有前置条件"
    why = (
        f"第{cn}章不变量表为空只说明清单没有记录到这类约束；先核对 {types_ref} 的声明与调用入口，"
        "再判断哪些前置条件尚未被记录。"
    )
    return claim, why


def _coverage_misreading(cn: int, ctx: dict, verb: str) -> tuple[str, str] | None:
    info = ctx["top_info"]
    gaps = _zero_entry_units(info)
    if not gaps:
        return None
    unit = gaps[0]
    name = str(unit.get("name") or "")
    anchor = _top_unit_anchor(unit)
    lines = int(unit.get("lines") or 0)
    claim = f"{verb} 0 个公开入口的 `{name}` 当成没有实现的占位单元"
    where = anchor or "源码清单"
    refs = _unit_path_refs(info, name)
    tail = (
        f"第{cn}章的类型表与调用路径表共 {len(refs)} 处引用它，它承担的是包内协作而非对外 API。"
        if refs
        else f"第{cn}章的类型表列出它，调用路径表未把它列为入口或调用终点；它承担包内类型/辅助角色而非对外 API。"
    )
    return claim, f"`{name}` 仍有 {lines:,} 行、声明于 {where}；{tail}"


def _file_owner_misreading(cn: int, ctx: dict, verb: str) -> tuple[str, str] | None:
    info = ctx["top_info"]
    file_name, file_lines = _largest_file(info)
    if not file_name:
        return None
    big_name = str(ctx["big"].get("name") or ctx["top_pkg"])
    owner = _file_owner(info, file_name)
    if not owner or owner == big_name:
        return None
    base = os.path.basename(file_name)
    claim = f"{verb}最大文件 `{base}`（{file_lines:,} 行）直接当作 `{big_name}` 的实现"
    where = _top_unit_anchor(ctx["big"]) or "源码清单"
    why = (
        f"`{base}` 属于 `{owner}`；`{big_name}` 的声明锚点是 {where}，两者在第{cn}章分属不同单元。"
    )
    return claim, why


def _misreading_items(ctx: dict) -> list[str]:
    """Two chapter-specific misconceptions drawn from this chapter's own facts."""
    cn = int(ctx.get("cn") or 0)
    verbs = ("把", "将", "误把", "容易把")
    verb = verbs[cn % len(verbs)]
    candidates = [
        _scale_misreading(cn, ctx, verb),
        _coupling_misreading(cn, ctx, verb),
        _evidence_misreading(cn, ctx, verb),
        _invariant_misreading(cn, ctx, verb),
        _coverage_misreading(cn, ctx, verb),
        _file_owner_misreading(cn, ctx, verb),
    ]
    rows = [row for row in candidates if row and row[0] and row[1]]
    if not rows:
        return []
    offset = cn % len(rows)
    chosen = (rows[offset:] + rows[:offset])[:2]
    items: list[str] = []
    for claim, why in chosen:
        items += [
            f"- **误区**（第{cn}章）：{claim}。\n  **为什么**：{why}",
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
    big_name = str(big.get("name") or "")
    if big_name:
        big_share = round(
            100 * int(big.get("lines") or 0) / max(1, int(top_info.get("lines") or 0))
        )
        L += [
            (
                f"核心单元 `{big_name}` 位于 `{big_anchor}`，实现行 {big['lines']:,} 行（不含注释与空行）、"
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
    units = chapter_facts.unit_rows(top_info)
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
            f"与 `{big.get('name') or top_pkg}` 的 {_public_count(big)} 个公开入口一起决定改动边界。"
        )
    else:
        L.append(
            f"- `{big.get('name') or top_pkg}`（{_top_unit_anchor(big)}）有 "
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


def _evidence_checklist(cn: int, ctx: dict) -> str:
    top_pkg = ctx["top_pkg"]
    big_name = str(ctx["big"].get("name") or top_pkg)
    api_ref = reference_brief.section_ref("api_coords", cn)
    failure = _failure_sample(ctx["top_info"])
    invariant = _invariant_sample(ctx["top_info"])
    if failure and invariant:
        return f"对照 {api_ref} 的失败路径与不变量附录，各举一例：写出失败入口与不变量的坐标，说明二者是否来自 `{big_name}` 的同一个公开入口。"
    if failure:
        return f"对照 {api_ref} 的失败路径附录：写出一个失败入口的坐标与触发条件，并说明不变量记录为空意味着什么。"
    if invariant:
        return f"对照 {api_ref} 的不变量附录：写出一条不变量的坐标与原文，并说明失败入口记录为空是否代表没有失败路径。"
    return f"`{top_pkg}` 的失败入口与不变量记录都为 0：从 {api_ref} 的入口坐标表选一个入口，指出一处应被记录却缺失的失败分支或前置条件并说明清单可能漏记的原因。"


def _checklist_tail(
    cn: int,
    ctx: dict,
    top_pkg: str,
    top_info: dict,
    big: dict,
    big_name: str,
    units: list,
    numbered: str,
    entry_phrase: str,
    file_name: str,
    file_lines: int,
    path: dict | None,
    gaps: list,
    silent: list,
    api_ref: str,
    types_ref: str,
    *,
    keyed: bool = False,
) -> list[str] | list[_ChecklistItem]:
    items: list[_ChecklistItem] = []
    anchor = _top_unit_anchor(big)
    where = f"（类型与职责列在 {types_ref} 类型表）"
    if anchor:
        where = f"（声明坐标 {anchor}；类型与职责列在 {types_ref} 类型表）"
    if file_name:
        base = os.path.basename(file_name)
        siblings = _file_siblings(top_info, file_name, big_name)
        if siblings:
            others = _sibling_phrase(siblings, include_lines=False)
            coords = [anchor or big_name] + [
                _top_unit_anchor(unit) or str(unit.get("name") or "") for unit in siblings
            ]
            text = (
                f"在 `{top_pkg}` 中定位 `{big_name}` 的声明处{where}，"
                f"并说明它与同文件 `{base}` 中 {others} 的职责分工。"
            )
            items.append(_check_item(text, _evidence_key("unit-relation", coords)))
        else:
            text = (
                f"在 `{top_pkg}` 中定位 `{big_name}` 的声明处{where}，"
                f"并说明本章类型表在该文件 `{base}` 中只列出它这一个抽取单元的原因。"
            )
            items.append(_check_item(text, _evidence_key("unit-relation", anchor or big_name)))
    if gaps:
        gap = gaps[0]
        gap_name = str(gap.get("name") or "")
        gap_anchor = _top_unit_anchor(gap) or gap_name
        if _unit_path_refs(top_info, gap_name):
            text = (
                f"`{gap_name}` 的公开方法列为 0（见 {types_ref} 类型表）；"
                f"它为什么仍出现在第{cn}章的调用路径里，承担了哪些内部协作？"
            )
        else:
            text = (
                f"`{gap_name}` 的公开方法列为 0（见 {types_ref} 类型表）；"
                f"结合声明坐标与类型表说明它作为包内类型/标识符的角色，"
                f"并说明第{cn}章调用路径表未收录它的原因。"
            )
        items.append(_check_item(text, _evidence_key("gap", (gap_anchor, gap_name))))
    if path:
        text = (
            f"对照 {api_ref} 的调用路径表：沿 `{path['entry']}`（{path['entry_coord']}）"
            f"到 `{path['sink']}`（{path['sink_coord']}）的 {path['hops']} 跳调用，"
            "写出每一跳的调用点坐标，并指出哪一跳是调用终点。"
        )
        key = _evidence_key("path", (path["entry_coord"], path["sink_coord"]))
        items.append(_check_item(text, key))
    if silent:
        name = str(silent[0].get("name") or "")
        text = (
            f"`{name}` 没有源码注释：{types_ref} 类型表的职责列标为 —；"
            "请从声明与入口清单中读出它的职责。"
        )
        items.append(_check_item(text, _evidence_key("silent", (name,))))
    if len(ctx["pkgs_sorted"]) > 1:
        second_pkg = ctx["second_pkg"]
        text = (
            f"`{top_pkg}` 与 `{second_pkg}` 同在第{cn}章：把 `{big_name}` 的{entry_phrase}放进"
            "跨包调用时，哪一条依赖方向决定了改动传播范围？"
        )
        key = _evidence_key("cross", (top_pkg, second_pkg))
        items.append(_check_item(text, key))
    return items if keyed else [item.text for item in items]


def _checklist_entries(cn: int, ctx: dict, internal: dict, external: dict) -> list[_ChecklistItem]:
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    big = ctx["big"]
    big_name = str(big.get("name") or top_pkg)
    api_ref = reference_brief.section_ref("api_coords", cn)
    types_ref = reference_brief.section_ref("core_types", cn)
    deps_ref = reference_brief.section_ref("dependencies", cn)
    units = _unit_rows(top_info)
    dep_names = "、".join(f"`{name}`" for name in list(internal)[:3]) or "无"
    file_name, file_lines = _unit_file(top_info, big)
    path = _path_sample(top_info)
    gaps = _zero_entry_units(top_info)
    silent = [u for u in units if not _clip(u.get("summary"), 10)]
    items: list[_ChecklistItem] = []
    public_count = _public_count(big) if units else 0
    entry_phrase = "公开入口" if public_count else "内部调用入口"
    anchor = _top_unit_anchor(big) or "声明位置"
    if units and public_count:
        api_names = [str(name) for name in (big.get("api") or []) if str(name)]
        sample = f"（如 `{api_names[0]}`）" if api_names else ""
        text = (
            f"对照 {types_ref} 类型表的公开方法列与 {api_ref} 的入口坐标表：从 "
            f"`{big_name}`（{anchor}）的公开入口{sample}中选一个，写出它在 {api_ref} "
            "入口坐标表中的源码坐标，并说明它是否改变状态；"
            f"其余入口的源码坐标同见 {api_ref}。"
        )
        items.append(_check_item(text, _evidence_key("api", (anchor,))))
    elif units:
        text = (
            f"`{big_name}`（{anchor}）的公开方法列为 0；沿 `{top_pkg}` 的调用路径"
            "说明它承担的内部协作，并给出一个调用点坐标。"
        )
        items.append(_check_item(text, _evidence_key("api", (anchor,))))
    else:
        text = f"对照 {types_ref} 的包清单，指出 `{top_pkg}` 的入口实现文件与内部实现文件各一个。"
        items.append(_check_item(text, _evidence_key("pkg-files", (top_pkg,))))
    if internal:
        text = (
            f"围绕 `{big_name}` 核对 `{top_pkg}` 的导入边界：项目内依赖（{dep_names}）与"
            f"外部/标准库导入分别在 {deps_ref} 依赖方向一节列出。"
            f"改动 `{big_name}` 的{entry_phrase}时哪一侧会传播改动？"
            f"请给出 {deps_ref} 依赖方向一节中的一项依据。"
        )
        items.append(_check_item(text, _evidence_key("deps", (top_pkg,))))
    else:
        first_ext = next(iter(external), "")
        extra = f"（如 `{first_ext}`）" if first_ext else ""
        text = (
            f"`{top_pkg}` 没有项目内依赖，外部/标准库导入{extra}在 {deps_ref} "
            f"依赖方向一节单列。改动 `{big_name}` 的{entry_phrase}时，为什么外部导入仍要核对？"
            f"请指出 {deps_ref} 依赖方向一节中的一个外部包，并说明它不参与反向依赖统计。"
        )
        items.append(_check_item(text, _evidence_key("deps", (top_pkg,))))
    failure = _failure_sample(top_info)
    invariant = _invariant_sample(top_info)
    coords = [row["coord"] for row in (failure, invariant) if row]
    dedupe_keys = tuple(
        _evidence_key(topic, (row["coord"],))
        for topic, row in (("failure", failure), ("invariant", invariant))
        if row
    )
    if not dedupe_keys:
        dedupe_keys = (_evidence_key("evidence-summary", (top_pkg,)),)
    items.append(
        _ChecklistItem(
            _evidence_checklist(cn, ctx),
            _evidence_key("evidence-summary", coords or [top_pkg]),
            dedupe_keys,
        )
    )
    items.extend(
        cast(
            list[_ChecklistItem],
            _checklist_tail(
                cn,
                ctx,
                top_pkg,
                top_info,
                big,
                big_name,
                units,
                "",
                entry_phrase,
                file_name,
                file_lines,
                path,
                gaps,
                silent,
                api_ref,
                types_ref,
                keyed=True,
            ),
        )
    )
    return items


def _append_checklist_entries(
    entries: list[_ChecklistItem],
    ctx: dict,
    failures: list,
    invariants: list,
    api_ref: str,
    types_ref: str,
) -> list[_ChecklistItem]:
    for unit in _unit_rows(ctx["top_info"]):
        name = str(unit.get("name") or "")
        if not name:
            continue
        anchor = _top_unit_anchor(unit) or "声明位置"
        apis = [str(item) for item in (unit.get("api") or []) if str(item)]
        if apis:
            text = (
                f"在 `{name}`（{anchor}）的入口 `{apis[0]}` 处，对照 {api_ref} 的入口"
                "坐标表写出它的源码坐标，并指出它是否改变状态。"
            )
            entries.append(_check_item(text, _evidence_key("api", (anchor,))))
        else:
            text = (
                f"在 `{name}`（{anchor}）的声明处，对照 {types_ref} 类型表"
                "说明它公开方法列为 0 的职责边界。"
            )
            entries.append(_check_item(text, _evidence_key("unit", (anchor,))))
    for failure in failures:
        coord = _fact_coord(failure) if isinstance(failure, dict) else ""
        if coord:
            text = (
                f"在 `{coord}` 处对照 {api_ref} 的失败路径表核对失败入口的触发条件，"
                "并指出它由哪个入口传播、返回什么错误。"
            )
            entries.append(_check_item(text, _evidence_key("failure", (coord,))))
    for invariant in invariants:
        coord = _fact_coord(invariant) if isinstance(invariant, dict) else ""
        if coord:
            text = (
                f"在 `{coord}` 处对照 {api_ref} 的不变量表核对原文与维持它的入口，"
                "并说明破坏后会走哪条分支。"
            )
            entries.append(_check_item(text, _evidence_key("invariant", (coord,))))
    return entries


def _checklist_items(
    cn: int,
    ctx: dict,
    internal: dict,
    external: dict,
    failures: list,
    invariants: list,
    *,
    exercise_keys: list[EVIDENCE_KEY] | None = None,
) -> list[str]:
    requested = max(1, int(_generation().get("checklist_items", 5)))
    entries = _checklist_entries(cn, ctx, internal, external)
    if not entries:
        return []
    excluded = list(exercise_keys or [])
    api_ref = reference_brief.section_ref("api_coords", cn)
    types_ref = reference_brief.section_ref("core_types", cn)
    offset = cn % len(entries)
    ordered = entries[offset:] + entries[:offset]
    selected: list[str] = []
    known_text: set[str] = set()
    known_keys: list[EVIDENCE_KEY] = []

    def add(item: _ChecklistItem) -> None:
        if len(selected) >= requested:
            return
        if item.text in known_text:
            return
        if _is_duplicate(item.exercise_key, excluded):
            return
        if any(_is_duplicate(key, known_keys) for key in item.dedupe_keys):
            return
        selected.append(item.text)
        known_text.add(item.text)
        known_keys.extend(item.dedupe_keys)

    entries = _append_checklist_entries(
        list(ordered), ctx, failures, invariants, api_ref, types_ref
    )
    for item in entries:
        if len(selected) >= requested:
            break
        add(item)
    return selected


def _checklist_sections(
    cn: int, packages: dict, ctx: dict, cn_summary: int, *, checklist_no: int | None = None
) -> list[str]:
    """The reading checklist, the cross-index and the further-reading line."""
    top_info = ctx["top_info"]
    internal = internal_dependencies(top_info)
    external = external_dependencies(top_info)
    failures = top_info.get("failures") or []
    invariants = top_info.get("invariants") or []
    cross_num, cross_name = ctx["cross"]
    pkgs_sorted = ctx.get("pkgs_sorted") or list(packages.items())
    exercise_keys = [row.key for row in _selected_exercises(cn, pkgs_sorted)]
    selected = _checklist_items(
        cn, ctx, internal, external, failures, invariants, exercise_keys=exercise_keys
    )
    number = cn_summary + 3 if checklist_no is None else int(checklist_no)
    L: list[str] = [
        f"## {cn}.{number} 阅读检查清单",
        "",
        f"第{cn}章给出 {len(selected)} 条自查项，逐条确认后再进入下一章。",
        "",
    ]
    for index, item in enumerate(selected, start=1):
        L += [f"{index}. {item}", ""]

    referenced = list(packages)
    for info in packages.values():
        if not isinstance(info, dict):
            continue
        for name in info.get("reverse_dependencies") or []:
            if str(name) not in referenced:
                referenced.append(str(name))
        for name in info.get("internal_depends_on") or {}:
            if str(name) not in referenced:
                referenced.append(str(name))
    cross_block = cross_index_block(cn, referenced, number + 1)
    L += cross_block
    further = number + (2 if cross_block else 1)
    if cross_num and cross_name:
        reading_line = (
            f"- 读完第{cn}章后，详见第{cross_num}章《{cross_name}》，"
            "对照本章的调用终点查看下一层的实现与边界。"
        )
    else:
        reading_line = f"- 第{cn}章是本书唯一章节，暂无相邻章节可延伸。"
    L += [
        f"## {cn}.{further} 延展阅读",
        "",
        reading_line,
        "",
    ]
    return L


def _empty_pkg_exercises(
    cn: int, pkg: str, info: dict, api_ref: str, types_ref: str
) -> list[_Exercise]:
    return [
        _Exercise(
            f"以包 `{pkg}` 为入口，说明它在相邻包之间承担的职责边界与项目内依赖方向。",
            f"> 提示：第{cn}章 {types_ref} 的类型表列出 `{pkg}` 的类型与职责，先定位包入口再进源码。",
            f"> 回顾：{types_ref} 的 `{pkg}` 行",
            _evidence_key("pkg-role", (pkg, types_ref)),
        ),
        _Exercise(
            f"包 `{pkg}` 没有独立类型或函数：对照 {types_ref} 的类型表，说明它的入口文件与实现文件各承担什么。",
            f"> 提示：{types_ref} 的候选单元为空时，改从包文件与 {api_ref} 的调用路径核对 `{pkg}`。",
            f"> 回顾：{types_ref} 的 `{pkg}` 行",
            _evidence_key("pkg-files", (pkg, types_ref)),
        ),
        _Exercise(
            f"从包 `{pkg}` 出发，区分它记录的项目内依赖与外部/标准库导入，并指出哪一侧决定运行前提。",
            f"> 提示：核对 `{pkg}` 的项目内依赖与外部导入分别在依赖方向一节如何列出，再对照 {api_ref} 的入口。",
            f"> 回顾：{api_ref} 的 {pkg} 入口",
            _evidence_key("pkg-deps", (pkg, api_ref)),
        ),
        _Exercise(
            f"若把包 `{pkg}` 合并进相邻包，会带来什么边界与耦合代价？",
            f"> 提示：把 `{pkg}` 的实现行数与相邻包对照，再判断合并边界代价。",
            f"> 回顾：{types_ref} 的 `{pkg}` 行",
            _evidence_key("pkg-merge", (pkg,)),
        ),
    ]


def _fi_exercises(
    pkg: str, info: dict, first_name: str, methods: int, api_ref: str
) -> list[_Exercise]:
    rows: list[_Exercise] = []
    failure = _failure_sample(info)
    if failure:
        rows.append(
            _Exercise(
                f"在 `{pkg}` 的失败入口 {failure['coord']}（{failure['kind']}：{failure['reason']}）上："
                "说明触发条件与调用方如何得到失败结果。",
                f"> 提示：失败路径表在 {api_ref}；对照 {failure['coord']} 所在方法的分支，确认失败前哪些状态已经改变。",
                f"> 回顾：{api_ref} 的失败路径表",
                _evidence_key("failure", (failure["coord"],)),
            )
        )
    else:
        entry_word = "公开入口" if methods else "内部方法"
        rows.append(
            _Exercise(
                f"`{pkg}` 的失败入口表为空：挑 `{first_name}` 的一个{entry_word}，从源码确认它是否真的没有"
                " panic/throw，并说明清单可能漏掉的失败返回。",
                f"> 提示：先看 {api_ref} 的入口表，再在 `{first_name}` 的方法体里核对条件返回与错误传递。",
                f"> 回顾：{api_ref} 的失败路径表",
                _evidence_key("failure-gap", (pkg, first_name)),
            )
        )
    invariant = _invariant_sample(info)
    if invariant:
        rows.append(
            _Exercise(
                f"围绕 {invariant['coord']} 记录的{invariant['kind']}「{invariant['text']}」："
                f"`{first_name}` 的哪个入口维持该约束、破坏时会怎样。",
                f"> 提示：不变量表在 {api_ref}；对照该坐标附近的判断与清理分支，确认前置条件是否总成立。",
                f"> 回顾：{api_ref} 的不变量表",
                _evidence_key("invariant", (invariant["coord"],)),
            )
        )
    else:
        entry_word = "公开入口" if methods else "内部方法"
        rows.append(
            _Exercise(
                f"`{pkg}` 的不变量表为空：选 `{first_name}` 的一个{entry_word}，从源码找出至少一条调用前置条件并说明为什么没有被记录。",
                f"> 提示：先读 {api_ref} 的入口坐标，再检查 `{first_name}` 入口首部的分支与断言。",
                f"> 回顾：{api_ref} 的不变量表",
                _evidence_key("invariant-gap", (pkg, first_name)),
            )
        )
    return rows


def _pg_exercises(
    pkg: str, info: dict, first_name: str, lines1: int, api_ref: str, types_ref: str
) -> list[_Exercise]:
    rows: list[_Exercise] = []
    path = _path_sample(info)
    if path:
        rows.append(
            _Exercise(
                f"沿 `{path['entry']}`（{path['entry_coord']}）到 `{path['sink']}`（{path['sink_coord']}）的"
                "调用：写出每一跳的调用点与调用终点坐标，并指出哪一跳改变了状态或进入了条件分支。",
                f"> 提示：先打开 {path['entry_coord']}，逐步核对每跳调用点是否伴随赋值或条件判断。",
                f"> 回顾：{api_ref} 的调用路径表",
                _evidence_key("path", (path["entry_coord"], path["sink_coord"])),
            )
        )
    gaps = [u for u in _zero_entry_units(info) if str(u.get("name") or "") != first_name]
    if gaps:
        gap = gaps[0]
        gap_name = str(gap.get("name") or "")
        gap_anchor = _top_unit_anchor(gap) or "声明位置"
        refs = _unit_path_refs(info, gap_name)
        question = (
            f"它从 `{first_name}` 的哪些路径被调用，又为什么不算公开 API？"
            if refs
            else "结合声明坐标与类型表说明：它是包内类型/标识符声明，为何只被字段与参数引用、不作为对外 API 入口？"
        )
        rows.append(
            _Exercise(
                f"`{gap_name}` 的公开方法列为 0（{gap_anchor}）：{question}",
                f"> 提示：在 {types_ref} 类型表找到 `{gap_name}` 的职责列（公开方法列为 0），"
                f"打开声明坐标 {gap_anchor}，再对照 {api_ref} 的入口表确认它作为包内类型/标识符的边界。",
                f"> 回顾：{types_ref} 的 `{gap_name}` 行",
                _evidence_key("gap", (gap_anchor, gap_name)),
            )
        )
    first_unit = next(
        (unit for unit in _unit_rows(info) if str(unit.get("name") or "") == first_name),
        {},
    )
    file_name, file_lines = _unit_file(info, first_unit)
    if file_name and file_lines >= lines1:
        siblings = _file_siblings(info, file_name, first_name)
        if siblings:
            others = _sibling_phrase(siblings, include_lines=False)
            first_anchor = _top_unit_anchor(first_unit) or first_name
            coords = [first_anchor] + [
                _top_unit_anchor(unit) or str(unit.get("name") or "") for unit in siblings
            ]
            rows.append(
                _Exercise(
                    f"同文件 `{file_name}` 中 `{first_name}` 与 {others} 的行数与公开方法列在 "
                    f"{types_ref} 类型表：说明它们各自承担的职责，并举一个入口说明两者的调用关系（给出坐标）。",
                    f"> 提示：对照 {types_ref} 类型表的行数、公开方法与职责列，再打开 `{file_name}`"
                    f" 核对 `{first_name}` 与 {others} 的入口坐标。",
                    f"> 回顾：{types_ref} 类型表的行数、公开方法与职责列",
                    _evidence_key("unit-relation", coords),
                )
            )
    return rows


def _unit_exercises(cn: int, pkg: str, info: dict, api_ref: str, types_ref: str) -> list[_Exercise]:
    classes = _unit_rows(info)
    if not classes:
        return _empty_pkg_exercises(cn, pkg, info, api_ref, types_ref)
    first = classes[0]
    first_name = str(first.get("name") or "")
    anchor = _top_unit_anchor(first) or "声明位置"
    lines1 = int(first.get("lines") or 0)
    methods = _public_count(first)
    rows: list[_Exercise] = []
    if len(classes) > 1:
        second = classes[1]
        second_name = str(second.get("name") or first_name)
        second_anchor = _top_unit_anchor(second) or "声明位置"
        rows.append(
            _Exercise(
                f"以 `{first_name}`（{anchor}）与 `{second_name}`（{second_anchor}）为对照："
                f"对照 {types_ref} 类型表的行数、公开方法与职责列，说明它们在 `{pkg}` 中各自负责什么，"
                "并用一个调用点给出调用方向。",
                f"> 提示：先看 {types_ref} 类型表这两行的公开方法与职责列，再打开 {anchor} 核对谁调用谁。",
                f"> 回顾：{types_ref} 的 `{first_name}` 行",
                _evidence_key("unit-relation", (anchor, second_anchor)),
            )
        )
    else:
        entry_body_text = (
            f"对照 {types_ref} 类型表的公开方法与职责列，并对照 {api_ref} 的入口坐标表，"
            f"说明它的公开入口分别覆盖 `{pkg}` 的哪些职责、缺口落在哪里。"
            if methods
            else f"公开方法列为 0，结合 {types_ref} 类型表的职责列与 {api_ref} 的入口表，"
            f"说明它在 `{pkg}` 中承担的内部职责与调用边界。"
        )
        rows.append(
            _Exercise(
                f"以 `{first_name}`（{anchor}）为入口：{entry_body_text}",
                f"> 提示：{types_ref} 类型表只列出 `{first_name}` 一个候选单元；打开 {anchor} 核对它的入口是否齐全。",
                f"> 回顾：{types_ref} 的 `{first_name}` 行",
                _evidence_key("unit", (anchor,)),
            )
        )
    apis = [str(item) for item in (first.get("api") or []) if str(item)][:4]
    if apis:
        listed = "、".join(f"`{item}`" for item in apis)
        rows.append(
            _Exercise(
                f"`{first_name}` 的入口包括 {listed}：挑一个入口，对照 {api_ref} 的入口坐标表"
                "写出它的源码坐标，并沿调用路径说明它读取和写回哪些状态。",
                f"> 提示：入口坐标列在 {api_ref}；先确认 `{first_name}` 的声明行，再沿调用路径核对状态变化。",
                f"> 回顾：{api_ref} 的 `{first_name}` 入口",
                _evidence_key("api", (anchor,)),
            )
        )
    rows.extend(_fi_exercises(pkg, info, first_name, methods, api_ref))
    rows.extend(_pg_exercises(pkg, info, first_name, lines1, api_ref, types_ref))
    return rows


def _selected_exercises(cn: int, pkgs_sorted: list[tuple[str, dict]]) -> list[_Exercise]:
    api_ref = reference_brief.section_ref("api_coords", cn)
    types_ref = reference_brief.section_ref("core_types", cn)
    picks = pkgs_sorted[:4] or [("—", {"key_classes": []})]
    candidates: list[_Exercise] = []
    for pkg, info in picks:
        candidates.extend(_unit_exercises(cn, pkg, info, api_ref, types_ref))
    deduped: list[_Exercise] = []
    seen_stems: set[str] = set()
    seen_keys: list[EVIDENCE_KEY] = []
    for row in candidates:
        if row.stem in seen_stems or _is_duplicate(row.key, seen_keys):
            continue
        deduped.append(row)
        seen_stems.add(row.stem)
        seen_keys.append(row.key)
    if not deduped:
        return []
    requested = max(1, int(_generation().get("exercises_per_chapter", 4)))
    offset = cn % len(deduped)
    ordered = deduped[offset:] + deduped[:offset]
    selected = ordered[:requested]
    selected_keys = [row.key for row in selected]
    selected_stems = {row.stem for row in selected}
    for _pkg, info in picks:
        if len(selected) >= requested:
            break
        for unit in _unit_rows(info):
            if len(selected) >= requested:
                break
            name = str(unit.get("name") or "")
            if not name:
                continue
            anchor = _top_unit_anchor(unit) or "声明位置"
            apis = [str(item) for item in (unit.get("api") or []) if str(item)]
            api_note = f"入口 `{apis[0]}`" if apis else "入口"
            stem = (
                f"以 `{name}`（{anchor}）的{api_note}为起点，对照 {api_ref} 的入口坐标表"
                "写出它可证的一个调用终点，并说明它在调用终点处读取或写回了哪项状态。"
            )
            key = _evidence_key("api", (anchor,))
            if stem in selected_stems or _is_duplicate(key, selected_keys):
                continue
            selected.append(
                _Exercise(
                    stem,
                    f"> 提示：先在 {api_ref} 定位 `{name}` 的入口坐标，再沿调用点核对状态写入。",
                    f"> 回顾：{api_ref} 的 `{name}` 入口",
                    key,
                )
            )
            selected_stems.add(stem)
            selected_keys.append(key)
    return selected


def exercise_block(cn: int, pkgs_sorted: list[tuple[str, dict]]) -> list[str]:
    """Exercises rotated over this chapter's units, failures, invariants and gaps."""
    selected = _selected_exercises(cn, pkgs_sorted)
    items: list[str] = []
    difficulty_emoji = ("🟢", "🟢", "🔵", "🟠", "🔴")
    for position, row in enumerate(selected):
        emoji = difficulty_emoji[min(position, len(difficulty_emoji) - 1)]
        stars = "★" * min(4, position + 1)
        items += [
            f"**{position + 1}. {emoji}{stars} {row.stem}**",
            "",
            row.hint,
            row.review,
            "",
        ]
    return items
