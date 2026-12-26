#!/usr/bin/env python3
"""Chapter prose sections that only assemble evidence into reader-facing text.

Split out of `chapter_body.py` so both modules stay reviewable: dependency split
helpers, trade-off/misreading prose, the per-chapter angle, reading checklist,
exercise block and the cross-chapter navigation table. Every sentence derives from
the chapter's own units, coordinates, file sizes and global dependency profile.
"""

from __future__ import annotations

import os

from factblocks import mark_block as _gen
from ingest import lead_sections, mechanism_dossier, reference_brief, source_model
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


def _unit_file(info: dict, unit: dict) -> tuple[str, int]:
    """The source file that declares one unit and its full line count."""
    rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
    raw = info.get("file_lines")
    if not rel or not isinstance(raw, dict):
        return os.path.basename(rel), 0
    lines = int(raw.get(rel) or raw.get(os.path.basename(rel)) or 0)
    return os.path.basename(rel), lines


def _top_unit_anchor(unit: dict) -> str:
    evidence = source_model.evidence_for_unit(unit)
    return str(evidence.get("declaration_anchor") or evidence.get("anchor") or "")


def _clip(value: object, limit: int = 46) -> str:
    """A phrase clipped at a complete boundary, without a trailing full stop."""
    text = " ".join(str(value or "").split())
    if not text:
        return ""
    return _mdutil.clip_complete(text, limit).rstrip("。.;；，,：:")


def _coord(rel: object, line: object) -> str:
    name = str(rel or "").replace("\\", "/")
    try:
        number = int(str(line or 0))
    except (TypeError, ValueError):
        number = 0
    if name and number > 0:
        return f"`{name}:{number}`"
    return f"`{name}`" if name else ""


def _unit_rows(info: dict) -> list[dict]:
    return [
        unit
        for unit in (info.get("key_classes") or [])
        if isinstance(unit, dict) and unit.get("name")
    ]


def _unit_path_refs(info: dict, name: str) -> list[dict]:
    """Path rows whose entry or sink names this unit (head or short symbol match)."""
    if not name:
        return []
    rows: list[dict] = []
    for row in info.get("paths") or []:
        if not isinstance(row, dict):
            continue
        for key in ("entry", "sink"):
            symbol = str(row.get(key) or "")
            if (
                symbol == name
                or symbol.split(".", 1)[0] == name
                or symbol.rsplit(".", 1)[-1] == name
            ):
                rows.append(row)
                break
    return rows


def _zero_entry_units(info: dict) -> list[dict]:
    """Substantive zero-entry units: one-line declarations are not worth an exercise."""
    return [
        unit
        for unit in _unit_rows(info)
        if source_model.public_api_count(unit) == 0
        and source_model.unit_kind(unit) not in ("const",)
        and int(unit.get("lines") or 0) > 1
    ]


def _failure_sample(info: dict) -> dict | None:
    rows = [row for row in (info.get("failures") or []) if isinstance(row, dict)]
    if not rows:
        return None
    first = rows[0]
    return {
        "count": len(rows),
        "kind": str(first.get("type") or first.get("mode") or "失败入口"),
        "reason": _clip(first.get("reason"), 80) or "未记录触发条件",
        "coord": _coord(first.get("rel"), first.get("line")) or "源码坐标未记录",
    }


def _invariant_sample(info: dict) -> dict | None:
    rows = [row for row in (info.get("invariants") or []) if isinstance(row, dict)]
    if not rows:
        return None
    first = rows[0]
    kind = str(first.get("kind") or "不变量")
    label = {"comment": "注释", "assert": "断言"}.get(kind, kind)
    return {
        "count": len(rows),
        "kind": label,
        "text": _clip(first.get("text"), 120) or "未记录约束文本",
        "coord": _coord(first.get("rel"), first.get("line")) or "源码坐标未记录",
    }


def _path_sample(info: dict) -> dict | None:
    candidates = [row for row in (info.get("paths") or []) if isinstance(row, dict)]
    for row in mechanism_dossier.distinct_path_rows(candidates, 10**6):
        entry = str(row.get("entry") or "")
        sink = str(row.get("sink") or "")
        if not entry or not sink:
            continue
        return {
            "entry": entry,
            "entry_coord": _coord(row.get("entry_rel"), row.get("entry_line")),
            "sink": sink,
            "sink_coord": _coord(row.get("sink_rel"), row.get("sink_line")),
            "hops": int(row.get("hops") or 0),
        }
    return None


def _file_owner(info: dict, file_name: str) -> str:
    base = os.path.basename(file_name)
    for unit in _unit_rows(info):
        rel = str(unit.get("rel") or unit.get("file") or "").replace("\\", "/")
        if rel and os.path.basename(rel) == base:
            return str(unit.get("name") or "")
    return ""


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
        kinds = sorted({str(row.get("kind") or "不变量") for row in (ctx["top_info"].get("invariants") or []) if isinstance(row, dict)})
        kind_label = "注释" if kinds == ["comment"] else ("断言" if kinds == ["assert"] else "注释/断言")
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
        else f"第{cn}章的类型表列出它，调用路径表未把它列为入口或落点；它承担包内类型/辅助角色而非对外 API。"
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
                f"核心单元 `{big_name}` 位于 `{big_anchor}`，源码跨度 {big['lines']:,} 行、"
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
        return (
            f"围绕 `{big_name}` 核对 {api_ref} 的坐标：清单记录失败入口 {failure['count']} 个"
            f"（如 {failure['coord']}）与不变量 {invariant['count']} 条（如 {invariant['coord']}）。"
            "能否各举一例，并分别指出它们在源码中的位置？"
        )
    if failure:
        return (
            f"围绕 `{big_name}` 核对 {api_ref} 的坐标：清单记录失败入口 {failure['count']} 个"
            f"（如 {failure['coord']}）。能否举一例，并说明不变量记录为空意味着什么？"
        )
    if invariant:
        return (
            f"围绕 `{big_name}` 核对 {api_ref} 的坐标：清单记录不变量 {invariant['count']} 条"
            f"（如 {invariant['coord']}）。能否举一例，并说明失败入口记录为空是否代表没有失败路径？"
        )
    return (
        f"`{top_pkg}` 的失败入口与不变量记录都为 0：这是扫描范围未覆盖，还是 `{big_name}` 确实没有触发点？"
        f"请从 {api_ref} 的坐标表给出判断依据。"
    )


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
) -> list[str]:
    items: list[str] = []
    if file_name:
        base = os.path.basename(file_name)
        items.append(
            f"在 `{top_pkg}` 的 {top_info.get('files', 0)} 个生产文件中定位 `{big_name}`"
            f"（{int(big.get('lines') or 0):,} 行）的声明处，并说明它和所在文件 `{base}`"
            f"（{file_lines:,} 行）其余实现的分工。"
        )
    if units:
        items.append(
            f"对照 {numbered}：结合 {types_ref} 的类型表说明 `{big_name}` 的{entry_phrase}"
            "与这些单元之间的职责边界。"
        )
    if gaps:
        gap = gaps[0]
        gap_name = str(gap.get("name") or "")
        refs = _unit_path_refs(top_info, gap_name)
        if refs:
            items.append(
                f"`{gap_name}` 有 {int(gap.get('lines') or 0):,} 行、0 个公开入口；"
                f"它为什么仍出现在第{cn}章的调用路径里，承担了哪些内部协作？"
            )
        else:
            items.append(
                f"`{gap_name}` 有 {int(gap.get('lines') or 0):,} 行、0 个公开入口；"
                f"结合 {types_ref} 的声明行与类型表说明它作为包内类型/标识符的角色，"
                f"并说明第{cn}章调用路径表未收录它的原因。"
            )
    if path:
        items.append(
            f"沿 `{path['entry']}`（{path['entry_coord']}）到 `{path['sink']}`"
            f"（{path['sink_coord']}）的 {path['hops']} 跳调用：写出每一跳的调用点坐标，"
            f"并指出终点落在 {api_ref} 的哪一行。"
        )
    if silent:
        name = str(silent[0].get("name") or "")
        items.append(
            f"`{name}` 没有源码注释：{types_ref} 的职责列标为 —；请从声明与入口清单中读出它的职责。"
        )
    if len(ctx["pkgs_sorted"]) > 1:
        second_pkg = ctx["second_pkg"]
        items.append(
            f"`{top_pkg}` 与 `{second_pkg}` 同在第{cn}章：把 `{big_name}` 的{entry_phrase}放进"
            "跨包调用时，哪一条依赖方向决定了改动传播范围？"
        )
    return items


def _checklist_candidates(
    cn: int,
    ctx: dict,
    internal: dict,
    external: dict,
) -> list[str]:
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    big = ctx["big"]
    big_name = str(big.get("name") or top_pkg)
    api_ref = reference_brief.section_ref("api_coords", cn)
    types_ref = reference_brief.section_ref("core_types", cn)
    units = _unit_rows(top_info)
    others = [str(u.get("name") or "") for u in units if u.get("name") != big_name]
    numbered = "、".join(f"`{name}`" for name in others[:3]) or "同章其余单元"
    dep_names = "、".join(f"`{name}`" for name in list(internal)[:3]) or "无"
    file_name, file_lines = _unit_file(top_info, big)
    path = _path_sample(top_info)
    gaps = _zero_entry_units(top_info)
    silent = [u for u in units if not _clip(u.get("summary"), 10)]
    items: list[str] = []
    public_count = _public_count(big) if units else 0
    entry_phrase = "公开入口" if public_count else "内部调用入口"
    if units and public_count:
        anchor = _top_unit_anchor(big) or "声明位置"
        items.append(
            f"能否说清 `{big_name}`（{anchor}）的 {public_count} 个公开入口"
            f"各自落在 `{top_pkg}` 的哪条源码路径上？"
        )
    elif units:
        anchor = _top_unit_anchor(big) or "声明位置"
        items.append(
            f"`{big_name}`（{anchor}）记录 0 个公开入口；能否沿 `{top_pkg}` 的调用路径"
            "说明它承担的内部协作与调用入口？"
        )
    else:
        items.append(
            f"能否说清 `{top_pkg}` 的 {top_info.get('files', 0)} 个生产文件如何划分入口与内部实现？"
        )
    if internal:
        items.append(
            f"围绕 `{big_name}` 核对 `{top_pkg}` 的导入边界：项目内依赖 {len(internal)} 个（{dep_names}）、"
            f"外部/标准库导入 {len(external)} 个。改动 `{big_name}` 的{entry_phrase}时哪一侧先受影响，依据是什么？"
        )
    else:
        first_ext = next(iter(external), "")
        extra = f"（首项 `{first_ext}`）" if first_ext else ""
        items.append(
            f"`{top_pkg}` 有 0 个项目内依赖、{len(external)} 个外部/标准库导入{extra}；"
            f"改动 `{big_name}` 的{entry_phrase}时，为什么外部导入仍要单列核对？"
        )
    items.append(_evidence_checklist(cn, ctx))
    items.extend(
        _checklist_tail(
            cn,
            ctx,
            top_pkg,
            top_info,
            big,
            big_name,
            units,
            numbered,
            entry_phrase,
            file_name,
            file_lines,
            path,
            gaps,
            silent,
            api_ref,
            types_ref,
        )
    )
    return items


def _checklist_items(
    cn: int,
    ctx: dict,
    internal: dict,
    external: dict,
    failures: list,
    invariants: list,
) -> list[str]:
    requested = max(1, int(_generation().get("checklist_items", 5)))
    candidates = _checklist_candidates(cn, ctx, internal, external)
    if not candidates:
        return []
    offset = cn % len(candidates)
    items = candidates[offset:] + candidates[:offset]
    selected = items[:requested]
    top_pkg = ctx["top_pkg"]
    big_name = str(ctx["big"].get("name") or top_pkg)
    index = 1
    while len(selected) < requested:
        selected.append(
            f"复查第{cn}章 `{top_pkg}` 的源码坐标表，确认 `{big_name}` 的入口行号与声明类型一致"
            f"（第{index}轮）。"
        )
        index += 1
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
            f"对照本章的调用落点查看下一层的实现与边界。"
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
) -> list[tuple[str, str, str]]:
    files, lines = info.get("files", 0), int(info.get("lines") or 0)
    deps, external = len(internal_dependencies(info)), len(external_dependencies(info))
    return [
        (
            f"以包 `{pkg}` 为入口，说明它的 {files} 个生产文件、{lines:,} 行实现的职责边界与项目内依赖方向。",
            f"> 提示：第{cn}章 {types_ref} 列出 `{pkg}` 的 {files} 个文件与职责，先定位包入口再进源码。",
            f"> 回顾：{types_ref} 的 `{pkg}` 行",
        ),
        (
            f"包 `{pkg}` 没有独立类型或函数：结合其 {files} 个文件与 {lines:,} 行说明它在相邻包之间承担的边界。",
            f"> 提示：{types_ref} 的候选单元为空时，改从包文件与 {api_ref} 的调用路径核对 `{pkg}`。",
            f"> 回顾：{types_ref} 的 `{pkg}` 行",
        ),
        (
            f"从包 `{pkg}` 出发，列出它记录的项目内依赖 {deps} 个与外部/标准库导入 {external} 个，并指出哪一侧决定运行前提。",
            f"> 提示：核对 `{pkg}` 的项目内依赖与外部导入分别列在依赖表哪一侧，再对照 {api_ref} 的入口。",
            f"> 回顾：{api_ref} 的 {pkg} 入口",
        ),
        (
            f"若把包 `{pkg}`（{lines:,} 行）合并进相邻包，会带来什么边界与耦合代价？",
            f"> 提示：把 `{pkg}` 的 {lines:,} 行与相邻包规模对照，再判断合并边界代价。",
            f"> 回顾：{types_ref} 的 `{pkg}` 行",
        ),
    ]


def _fi_exercises(
    pkg: str, info: dict, first_name: str, methods: int, api_ref: str
) -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []
    failure = _failure_sample(info)
    if failure:
        rows.append(
            (
                f"在 `{pkg}` 的失败入口 {failure['coord']}（{failure['kind']}：{failure['reason']}）上："
                "说明触发条件与调用方如何得到失败结果。",
                f"> 提示：失败路径表在 {api_ref}；对照 {failure['coord']} 所在方法的分支，确认失败前哪些状态已经改变。",
                f"> 回顾：{api_ref} 的失败路径表",
            )
        )
    else:
        entry_word = "公开入口" if methods else "内部方法"
        rows.append(
            (
                f"`{pkg}` 的失败入口表为空：挑 `{first_name}` 的一个{entry_word}，从源码确认它是否真的没有"
                " panic/throw，并说明清单可能漏掉的失败返回。",
                f"> 提示：先看 {api_ref} 的入口表，再在 `{first_name}` 的方法体里核对条件返回与错误传递。",
                f"> 回顾：{api_ref} 的失败路径表",
            )
        )
    invariant = _invariant_sample(info)
    if invariant:
        rows.append(
            (
                f"围绕 {invariant['coord']} 记录的{invariant['kind']}「{invariant['text']}」："
                f"`{first_name}` 的哪个入口维持该约束、破坏时会怎样。",
                f"> 提示：不变量表在 {api_ref}；对照该坐标附近的判断与清理分支，确认前置条件是否总成立。",
                f"> 回顾：{api_ref} 的不变量表",
            )
        )
    else:
        entry_word = "公开入口" if methods else "内部方法"
        rows.append(
            (
                f"`{pkg}` 的不变量表为空：选 `{first_name}` 的一个{entry_word}，从源码找出至少一条调用前置条件并说明为什么没有被记录。",
                f"> 提示：先读 {api_ref} 的入口坐标，再检查 `{first_name}` 入口首部的分支与断言。",
                f"> 回顾：{api_ref} 的不变量表",
            )
        )
    return rows


def _pg_exercises(
    pkg: str, info: dict, first_name: str, lines1: int, api_ref: str, types_ref: str
) -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []
    path = _path_sample(info)
    if path:
        rows.append(
            (
                f"沿 `{path['entry']}`（{path['entry_coord']}）到 `{path['sink']}`（{path['sink_coord']}）的"
                f" {path['hops']} 跳调用：逐跳写出调用点坐标与目标单元，并对照 {api_ref} 的调用路径表核对。",
                f"> 提示：调用路径表在 {api_ref}；从 `{path['entry_coord']}` 出发逐步核对调用点与落点坐标。",
                f"> 回顾：{api_ref} 的调用路径表",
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
            else "结合声明行与类型表说明：它是包内类型/标识符声明，为何只被字段与参数引用、不作为对外 API 入口？"
        )
        rows.append(
            (
                f"`{gap_name}` 有 {int(gap.get('lines') or 0):,} 行、0 个公开入口（{gap_anchor}）："
                f"{question}",
                f"> 提示：在 {types_ref} 找到 `{gap_name}` 的声明行与职责列，再对照 {api_ref} 的入口表，确认它作为包内类型/标识符的边界。",
                f"> 回顾：{types_ref} 的 `{gap_name}` 行",
            )
        )
    first_unit = next(
        (unit for unit in _unit_rows(info) if str(unit.get("name") or "") == first_name),
        {},
    )
    file_name, file_lines = _unit_file(info, first_unit)
    if file_name and file_lines >= lines1:
        share = round(100 * lines1 / max(1, file_lines))
        rows.append(
            (
                f"`{first_name}` 有 {lines1:,} 行实现（不含注释与空行），占它所在文件 `{file_name}`"
                f"（{file_lines:,} 行）的 {share}%：同文件其余实现承担什么职责？",
                f"> 提示：对照 {types_ref} 的单元规模，再打开 `{file_name}` 核对同文件其余代码与 `{first_name}` 的分工。",
                f"> 回顾：{types_ref} 的规模列",
            )
        )
    return rows


def _unit_exercises(
    cn: int, pkg: str, info: dict, api_ref: str, types_ref: str
) -> list[tuple[str, str, str]]:
    """(stem, hint, review) triples for one package, each quoting its own facts."""
    classes = _unit_rows(info)
    if not classes:
        return _empty_pkg_exercises(cn, pkg, info, api_ref, types_ref)
    first = classes[0]
    first_name = str(first.get("name") or "")
    anchor = _top_unit_anchor(first) or "声明位置"
    lines1 = int(first.get("lines") or 0)
    methods = _public_count(first)
    rows: list[tuple[str, str, str]] = []
    if len(classes) > 1:
        second = classes[1]
        second_name = str(second.get("name") or first_name)
        second_anchor = _top_unit_anchor(second) or "声明位置"
        lines2 = int(second.get("lines") or 0)
        entry_note = f"{methods} 个公开入口" if methods else "0 个公开入口（承担包内协作）"
        rows.append(
            (
                f"以 `{first_name}`（{anchor}，{lines1:,} 行、{entry_note}）为入口：说明它与 `{second_name}`"
                f"（{second_anchor}，{lines2:,} 行）在 `{pkg}` 中各自负责什么，并给出调用方向。",
                f"> 提示：先对照第{cn}章 {types_ref} 中这两行的公开入口数差，再打开 {anchor} 核对谁调用谁。",
                f"> 回顾：{types_ref} 的 `{first_name}` 行",
            )
        )
    else:
        entry_body_text = (
            f"它的 {methods} 个公开入口在 `{pkg}` 中覆盖哪些职责、缺口落在哪里。"
            if methods
            else f"它记录 0 个公开入口，说明它在 `{pkg}` 中承担的内部职责与调用边界。"
        )
        rows.append(
            (
                f"以 `{first_name}`（{anchor}，{lines1:,} 行）为入口：{entry_body_text}",
                f"> 提示：{types_ref} 只列出 `{first_name}` 一个候选单元；打开 {anchor} 核对它的入口是否齐全。",
                f"> 回顾：{types_ref} 的 `{first_name}` 行",
            )
        )
    apis = [str(item) for item in (first.get("api") or []) if str(item)][:4]
    if apis:
        listed = "、".join(f"`{item}`" for item in apis)
        rows.append(
            (
                f"`{first_name}` 的入口包括 {listed}：挑一个入口沿 `{pkg}` 的调用路径说明它读取和写回哪些状态。",
                f"> 提示：入口坐标列在 {api_ref}；先确认 `{first_name}` 的声明行，再沿调用路径核对状态变化。",
                f"> 回顾：{api_ref} 的 `{first_name}` 入口",
            )
        )
    rows.extend(_fi_exercises(pkg, info, first_name, methods, api_ref))
    rows.extend(_pg_exercises(pkg, info, first_name, lines1, api_ref, types_ref))
    return rows


def exercise_block(cn: int, pkgs_sorted: list[tuple[str, dict]]) -> list[str]:
    """Exercises rotated over this chapter's units, failures, invariants and gaps."""
    api_ref = reference_brief.section_ref("api_coords", cn)
    types_ref = reference_brief.section_ref("core_types", cn)
    picks = pkgs_sorted[:4] or [("—", {"key_classes": []})]
    candidates: list[tuple[str, str, str]] = []
    for pkg, info in picks:
        candidates.extend(_unit_exercises(cn, pkg, info, api_ref, types_ref))
    if not candidates:
        return []
    requested = max(1, int(_generation().get("exercises_per_chapter", 4)))
    offset = cn % len(candidates)
    ordered = candidates[offset:] + candidates[:offset]
    selected = ordered[:requested]
    pkg = picks[0][0]
    index = 1
    while len(selected) < requested:
        selected.append(
            (
                f"复查第{cn}章 `{pkg}` 的入口与坐标：说明第{index}个入口的调用方向与失败边界。",
                f"> 提示：入口坐标列在 {api_ref}，声明规模列在 {types_ref}，逐项对照后再回答。",
                f"> 回顾：{api_ref} 的入口表",
            )
        )
        index += 1
    items: list[str] = []
    difficulty_emoji = ("🟢", "🟢", "🔵", "🟠", "🔴")
    for position, (stem, hint, review) in enumerate(selected):
        emoji = difficulty_emoji[min(position, len(difficulty_emoji) - 1)]
        stars = "★" * min(4, position + 1)
        items += [
            f"**{position + 1}. {emoji}{stars} {stem}**",
            "",
            hint,
            review,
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
