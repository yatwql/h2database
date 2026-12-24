#!/usr/bin/env python3
"""Reading-path and dependency-direction appendices for a chapter body.

Separated from `chapter_body.py` so the section assembly stays reviewable: the reading
steps, cross-chapter pointer, shared-dependency note and the internal-versus-external
dependency table are all rendered from the chapter's own facts.
"""

from __future__ import annotations

from ingest import chapter_sections, design_sections, reference_brief, source_model


def reading_sections(
    cn: int,
    cross_num: str,
    cross_name: str,
    ctx: dict,
    *,
    reading_no: int = 4,
    deps_no: int = 5,
    tpl,
    table,
    mark,
) -> tuple[list[str], int]:
    """Reading path and dependency-direction appendices; returns the next free number.

    The dependency table separates project-internal package edges from standard-library
    or third-party imports, so readers do not mistake an external import for coupling
    inside the repository. The trade-off heading number depends on whether the table was
    printed, so it leaves here as the second return value.
    """
    facts = ctx["facts"]
    top_pkg = ctx["top_pkg"]
    top_info = ctx["top_info"]
    big = ctx["big"]
    pkgs_sorted = ctx["pkgs_sorted"]
    internal = chapter_sections.internal_dependencies(top_info)
    external = chapter_sections.external_dependencies(top_info)
    L: list[str] = []
    first_pkg = pkgs_sorted[0][0] if pkgs_sorted else top_pkg
    if len(pkgs_sorted) > 1:
        last_pkg, last_info = min(
            pkgs_sorted,
            key=lambda item: (int(item[1].get("lines") or 0), item[0]),
        )
        last_lines = int(last_info.get("lines") or 0)
    else:
        last_pkg = pkgs_sorted[-1][0] if pkgs_sorted else top_pkg
        last_lines = pkgs_sorted[-1][1].get("lines", 0) if pkgs_sorted else 0
    if internal:
        internal_head = next(iter(internal))
        step2 = (
            f"2. 再读 `{big['name']}` 的 {source_model.public_api_count(big)} 个公开入口，"
            f"确认它调用项目内包 `{internal_head}` 的入口与返回边界。"
        )
    else:
        external_head = next(iter(external), "")
        if external_head:
            step2 = (
                f"2. 再读 `{big['name']}` 的 {source_model.public_api_count(big)} 个公开入口，"
                f"确认它对标准库/外部包 `{external_head}` 的调用与失败返回边界。"
            )
        else:
            step2 = (
                f"2. 再读 `{big['name']}` 的 {source_model.public_api_count(big)} 个公开入口，"
                "确认它的参数约束、返回值与失败边界。"
            )
    steps = [
        f"1. 先读 `{first_pkg}` 的包入口说明与 `{big['name']}`，建立第{cn}章的职责边界。",
        step2,
    ]
    if len(pkgs_sorted) > 1:
        steps.append(
            f"3. 最后读 `{last_pkg}`（本章最小包，{last_lines:,} 行）的实现，关注容量与失败路径。"
        )
    else:
        steps.append(
            f"3. 最后按 {reference_brief.section_ref('api_coords', cn)} 的坐标表补读 "
            f"`{last_pkg}` 的其余实现，关注容量与失败路径。"
        )
    L += [
        f"## {cn}.{reading_no} 阅读路径",
        "",
        tpl(
            "path_intro",
            "本章先读 `{top}` 的 {chapter_files} 个源码文件（所在包共 {files} 个生产文件），"
            "再看机制叙事里的主调用链，最后按项目内依赖与调用坐标下钻。",
            **facts,
        ),
        "",
        *steps,
        "",
    ]
    if cross_num and cross_name:
        L += [f"第{cn}章跨章衔接详见第{cross_num}章《{cross_name}》。", ""]

    if note := design_sections.shared_dependency_note(cn, ctx):
        lines = [f"## {cn}.{deps_no} 依赖方向", "", note, ""]
        for pkg, info in pkgs_sorted:
            internal_deps = chapter_sections.internal_dependencies(info)
            external_deps = chapter_sections.external_dependencies(info)
            if not internal_deps and not external_deps:
                continue
            internal_text = "、".join(f"`{d}`" for d in list(internal_deps)[:4]) or "无"
            external_text = "、".join(f"`{d}`" for d in list(external_deps)[:6]) or "无"
            lines.append(
                f"- `{pkg}`：项目内出边 {len(internal_deps)} 条（{internal_text}）；"
                f"外部导入 {len(external_deps)} 条（{external_text}…）。"
            )
        lines.append("")
        return [*L, *lines], deps_no + 1
    dep_rows = []
    for pkg, info in pkgs_sorted:
        internal_deps = chapter_sections.internal_dependencies(info)
        external_deps = chapter_sections.external_dependencies(info)
        if not internal_deps and not external_deps:
            continue
        top_internal = ", ".join(f"`{d}`" for d, _n in list(internal_deps.items())[:4]) or "—"
        top_external = ", ".join(f"`{d}`" for d, _n in list(external_deps.items())[:4]) or "—"
        dep_rows.append([f"`{pkg}`", top_internal, top_external])
    if dep_rows:
        L += [f"## {cn}.{deps_no} 依赖方向", ""]
        L += mark(
            "deps",
            [
                (
                    f"下表把第{cn}章所在包的项目内包依赖与标准库/第三方导入分开列出："
                    "项目内依赖参与反向依赖与改动传播判断，外部导入只说明运行依赖；"
                    "括号内数字为 import 出现次数。"
                ),
                "",
                *table(["包", "项目内依赖（前 4）", "外部依赖（前 4，标准库/第三方）"], dep_rows),
            ],
        )
        cn_tradeoff = deps_no + 1
    else:
        cn_tradeoff = deps_no
    return L, cn_tradeoff
