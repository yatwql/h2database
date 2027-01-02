#!/usr/bin/env python3
"""Reference-calibrated mechanism brief for one chapter.

The generator used to assemble tables first and narrate later. This module derives,
from the same inventory facts the renderer already holds, the reference target a
reader-facing chapter is written against: a prioritized mechanism/domain outline
(what the components do, how data and control flow, which data structures carry
state, which classic design choices and risks the source shows) plus the expected
chapter structure, with narrative sections first and tables/diagrams kept as
supporting appendices.

Nothing here names a repository, a book or a language: every field, order and
sentence derives from package/unit/path/fact rows. A real reference book is only
used as an external calibration example in `docs/plan/reference-method/`; it is
never read at runtime.
"""

from __future__ import annotations

from collections.abc import Mapping

from ingest import chapter_facts, design_rationale, mechanism_dossier, source_model
from lib import _mdutil, _prose_format

# One language-neutral chapter skeleton: the roles, labels and purposes a
# mechanism-first chapter is assembled from. `chapter_body` walks this order and
# numbers the headings sequentially; `reference_brief.expected_sections` exposes
# the same table to the chapter-planning prompt and tests.
SECTION_SPECS: tuple[dict, ...] = (
    {
        "role": "mechanism_overview",
        "label": "机制总览",
        "kind": "narrative",
        "purpose": "组件职责、数据与控制流、关键不变量与经典设计取舍（配分层、结构、流程图）",
        "diagrams": ["architecture-map", "data-model", "call-flow"],
    },
    {
        "role": "design",
        "label": "经典设计与风险要点",
        "kind": "narrative",
        "purpose": "证据约束下的架构综述、经典设计与风险要点",
        "diagrams": [],
    },
    {
        "role": "flows",
        "label": "关键流程与协作机制",
        "kind": "narrative",
        "purpose": "机制调用链、状态变化、协作与失败点",
        "diagrams": [],
    },
    {
        "role": "tradeoffs",
        "label": "经典设计与权衡",
        "kind": "narrative",
        "purpose": "结构选择、依赖方向、代价与适用边界",
        "diagrams": [],
    },
    {
        "role": "deep_dive",
        "label": "深读要点",
        "kind": "narrative",
        "purpose": "逐单元源码精读与完整摘录",
        "diagrams": [],
    },
    {
        "role": "module_map",
        "label": "模块版图",
        "kind": "appendix",
        "purpose": "包规模、职责与依赖方向",
        "diagrams": [],
    },
    {
        "role": "core_types",
        "label": "核心类型",
        "kind": "appendix",
        "purpose": "类型/函数/常量清单与协作关系",
        "diagrams": [],
    },
    {
        "role": "api_coords",
        "label": "关键 API 与源码坐标",
        "kind": "appendix",
        "purpose": "公开入口、源码坐标、失败路径、调用路径与不变量证据表",
        "diagrams": [],
    },
    {
        "role": "reading_path",
        "label": "阅读路径",
        "kind": "appendix",
        "purpose": "阅读顺序与代表性调用路径说明",
        "diagrams": [],
    },
    {
        "role": "dependencies",
        "label": "依赖方向",
        "kind": "appendix",
        "purpose": "项目内依赖与外部导入拆分表",
        "diagrams": [],
    },
    {
        "role": "book_overview",
        "label": "全书架构总览",
        "kind": "appendix",
        "purpose": "全书包职责、分层与全局调用路径（仅首章）",
        "diagrams": ["overview-architecture-map", "overview-data-model", "overview-call-flow"],
        "first_chapter_only": True,
    },
    {
        "role": "pitfalls",
        "label": "常见误区",
        "kind": "support",
        "purpose": "常见误读与更正",
        "diagrams": [],
    },
    {
        "role": "terms",
        "label": "术语对照",
        "kind": "support",
        "purpose": "术语与书末术语表对应（按命中出现）",
        "diagrams": [],
    },
    {
        "role": "summary",
        "label": "本章小结",
        "kind": "support",
        "purpose": "本章结论",
        "diagrams": [],
    },
    {
        "role": "exercises",
        "label": "延伸思考",
        "kind": "support",
        "purpose": "章节练习",
        "diagrams": [],
    },
    {
        "role": "checklist",
        "label": "阅读检查清单",
        "kind": "support",
        "purpose": "自查项",
        "diagrams": [],
    },
    {
        "role": "cross_index",
        "label": "跨章索引",
        "kind": "support",
        "purpose": "跨章导航",
        "diagrams": [],
    },
    {
        "role": "further",
        "label": "延展阅读",
        "kind": "support",
        "purpose": "相邻章节延伸",
        "diagrams": [],
    },
)

NARRATIVE_ROLES = tuple(spec["role"] for spec in SECTION_SPECS if spec["kind"] == "narrative")
APPENDIX_ROLES = tuple(spec["role"] for spec in SECTION_SPECS if spec["kind"] == "appendix")
SUPPORT_ROLES = tuple(spec["role"] for spec in SECTION_SPECS if spec["kind"] == "support")

DIAGRAM_TYPES: tuple[dict, ...] = (
    {
        "type": "architecture-map",
        "role": "mechanism_overview",
        "purpose": "模块分层与依赖方向，紧跟机制总览叙事",
    },
    {
        "type": "data-model",
        "role": "mechanism_overview",
        "purpose": "核心类型与调用协作，紧跟机制总览叙事",
    },
    {
        "type": "call-flow",
        "role": "mechanism_overview",
        "purpose": "入口主干/条件分支与落点，紧跟机制总览叙事",
    },
    {
        "type": "overview-architecture-map",
        "role": "book_overview",
        "purpose": "全书分层与依赖方向（仅首章）",
    },
    {
        "type": "overview-data-model",
        "role": "book_overview",
        "purpose": "全书核心类型协作（仅首章）",
    },
    {
        "type": "overview-call-flow",
        "role": "book_overview",
        "purpose": "全书代表性调用路径（仅首章）",
    },
)

STATIC_ROLES = tuple(
    spec["role"]
    for spec in SECTION_SPECS
    if spec["kind"] in ("narrative", "appendix") and spec["role"] != "book_overview"
)
STATIC_SECTION_NUMBERS = {role: index + 1 for index, role in enumerate(STATIC_ROLES)}

DEFAULT_MAX_MECHANISMS = 3
DEFAULT_MAX_DATA_STRUCTURES = 8
DEFAULT_MAX_FLOWS = 6
DEFAULT_MAX_DESIGNS = 4


def section_order(include_book_overview: bool = True) -> list[dict]:
    """The chapter skeleton in reading order; the first chapter adds the book overview."""
    return [
        dict(spec)
        for spec in SECTION_SPECS
        if include_book_overview or spec["role"] != "book_overview"
    ]


def section_numbers(include_book_overview: bool = True) -> dict[str, int]:
    """Role -> top-level heading number for the given skeleton shape."""
    return {
        spec["role"]: index + 1 for index, spec in enumerate(section_order(include_book_overview))
    }


def section_number(role: str) -> int:
    """Static heading number for roles before the conditional overview/support tail."""
    try:
        return STATIC_SECTION_NUMBERS[role]
    except KeyError as exc:  # a caller asked for a conditional section without context
        raise KeyError(f"no static section number for role {role!r}") from exc


def section_ref(role: str, chapter_number: int) -> str:
    """`§N.M` reference pointing at one static section role in a chapter."""
    return f"§{chapter_number}.{section_number(role)}"


def expected_sections(include_book_overview: bool = True) -> list[dict]:
    """Role, label, kind, purpose and supported diagram types of the chapter skeleton."""
    return [
        {
            "number": index + 1,
            "role": spec["role"],
            "label": spec["label"],
            "kind": spec["kind"],
            "purpose": spec["purpose"],
            "diagrams": list(spec["diagrams"]),
        }
        for index, spec in enumerate(section_order(include_book_overview))
    ]


def diagram_types(include_book_overview: bool = True) -> list[dict]:
    """Diagram types the skeleton may carry, with the role they support."""
    return [
        dict(row)
        for row in DIAGRAM_TYPES
        if include_book_overview or not str(row["type"]).startswith("overview-")
    ]


def _int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _clip(value: object, limit: int = 120) -> str:
    return _mdutil.clip_complete(value, limit)


def _norm_rel(value: object) -> str:
    return str(value or "").replace("\\", "/")


def _anchor(rel: object, line: object) -> str:
    path = _norm_rel(rel)
    lineno = _int(line)
    if not path:
        return ""
    return f"{path}:{lineno}" if lineno > 0 else path


def _is_test_rel(rel: object) -> bool:
    path = _norm_rel(rel)
    if not path:
        return False
    return source_model.is_test_unit({"file": path.rsplit("/", 1)[-1], "rel": path})


def _production_paths(pkgs_sorted: list) -> list[dict]:
    rows: list[dict] = []
    seen: set[tuple] = set()
    for pkg, info in pkgs_sorted:
        for raw in info.get("paths") or []:
            if not isinstance(raw, Mapping):
                continue
            if _is_test_rel(raw.get("entry_rel")) or _is_test_rel(raw.get("sink_rel")):
                continue
            if str(raw.get("broken_at") or "").strip():
                continue
            entry = str(raw.get("entry") or "").strip()
            sink = str(raw.get("sink") or "").strip()
            if not entry or not sink:
                continue
            entry_anchor = _anchor(raw.get("entry_rel"), raw.get("entry_line")) or "无源码坐标"
            sink_anchor = _anchor(raw.get("sink_rel"), raw.get("sink_line")) or "无源码坐标"
            key = (pkg, entry, entry_anchor, sink, sink_anchor)
            if key in seen:
                continue
            seen.add(key)
            steps = []
            for item in raw.get("steps") or []:
                if not isinstance(item, Mapping):
                    continue
                call = str(item.get("call") or "").strip()
                if not call:
                    continue
                call_anchor = str(
                    item.get("call_anchor")
                    or item.get("anchor")
                    or _anchor(item.get("rel"), item.get("line"))
                    or ""
                )
                declaration = str(
                    item.get("declaration_anchor")
                    or _anchor(item.get("decl_rel"), item.get("decl_line"))
                    or call_anchor
                )
                step = {"call": call, "anchor": declaration}
                if call_anchor and call_anchor != declaration:
                    step["call_anchor"] = call_anchor
                steps.append(step)
            rows.append(
                {
                    "package": pkg,
                    "entry": entry,
                    "entry_anchor": entry_anchor,
                    "sink": sink,
                    "sink_anchor": sink_anchor,
                    "hops": max(0, _int(raw.get("hops"))),
                    "steps": steps,
                }
            )
    rows.sort(
        key=lambda row: (
            -row["hops"],
            -len(row["steps"]),
            row["entry"],
            row["sink"],
            row["entry_anchor"],
        )
    )
    return rows


def _fact_rows(pkgs_sorted: list, key: str) -> list[dict]:
    rows: list[dict] = []
    for pkg, info in pkgs_sorted:
        for raw in info.get(key) or []:
            if not isinstance(raw, Mapping):
                continue
            rel = _norm_rel(raw.get("rel"))
            if rel and _is_test_rel(rel):
                continue
            rows.append({**dict(raw), "package": pkg, "anchor": _anchor(rel, raw.get("line"))})
    return rows


def _domains(packages: Mapping, pkgs_sorted: list, evidence: Mapping | None) -> list[dict]:
    rows = []
    if evidence is not None and isinstance(evidence.get("packages"), list):
        for raw in evidence["packages"]:
            if not isinstance(raw, Mapping):
                continue
            rows.append(
                {
                    "name": str(raw.get("name") or ""),
                    "role": str(raw.get("role") or "module"),
                    "role_label": str(raw.get("role_label") or "模块层"),
                    "lines": _int(raw.get("lines")),
                    "files": _int(raw.get("files")),
                    "fan_in": _int(raw.get("fan_in")),
                    "internal_dependencies": _int(raw.get("internal_dependencies")),
                    "external_dependencies": _int(raw.get("external_dependencies")),
                    "summary": _clip(raw.get("summary") or "", 120),
                }
            )
    if rows:
        return rows
    clean = {
        str(name): info for name, info in (packages or {}).items() if isinstance(info, Mapping)
    }
    profiles = source_model.dependency_profiles(clean) if clean else {}
    for pkg, info in pkgs_sorted:
        profile = profiles.get(str(pkg)) or {}
        rows.append(
            {
                "name": str(pkg),
                "role": str(profile.get("role") or info.get("role") or "module"),
                "role_label": str(
                    profile.get("role_label")
                    or info.get("role_label")
                    or source_model.role_label(info.get("role"))
                ),
                "lines": _int(info.get("lines")),
                "files": _int(info.get("files")),
                "fan_in": _int(profile.get("fan_in", info.get("fan_in"))),
                "internal_dependencies": len(profile.get("internal_dependencies") or []),
                "external_dependencies": len(profile.get("external_dependencies") or []),
                "summary": _clip(info.get("summary") or "", 120),
            }
        )
    return rows


def _data_structures(pkgs_sorted: list, evidence: Mapping | None) -> list[dict]:
    rows: list[dict] = []
    if evidence is not None and isinstance(evidence.get("units"), list):
        for raw in evidence["units"]:
            if not isinstance(raw, Mapping):
                continue
            kind = str(raw.get("kind") or "unknown")
            if kind in ("const", "constant", "variable"):
                continue
            rows.append(
                {
                    "name": str(raw.get("name") or ""),
                    "package": str(raw.get("package") or ""),
                    "kind": kind,
                    "lines": _int(raw.get("lines")),
                    "public_api": _int(raw.get("public_api")),
                    "call_degree": _int(raw.get("call_degree")),
                    "symbol": str(raw.get("symbol") or raw.get("name") or ""),
                    "anchor": str(raw.get("declaration_anchor") or raw.get("anchor") or ""),
                    "summary": _clip(raw.get("summary") or "", 120),
                    "api": [str(item) for item in (raw.get("api") or [])[:4]],
                    "fields": [
                        dict(item)
                        for item in (raw.get("fields") or [])
                        if isinstance(item, Mapping)
                    ],
                }
            )
    if rows:
        return [row for row in rows if row["name"]]
    for pkg, info in pkgs_sorted:
        for unit in chapter_facts.substantive_rows(info):
            kind = source_model.unit_kind(unit)
            if kind == "const":
                continue
            evidence_row = source_model.evidence_for_unit(unit, package=str(pkg))
            rows.append(
                {
                    "name": str(evidence_row.get("name") or ""),
                    "package": str(pkg),
                    "kind": kind,
                    "lines": _int(evidence_row.get("lines")),
                    "public_api": _int(evidence_row.get("public_api")),
                    "call_degree": _int(unit.get("call_degree")),
                    "symbol": str(evidence_row.get("symbol") or evidence_row.get("name") or ""),
                    "anchor": str(
                        evidence_row.get("declaration_anchor") or evidence_row.get("anchor") or ""
                    ),
                    "summary": _clip(evidence_row.get("summary") or "", 120),
                    "api": [str(item) for item in (evidence_row.get("api") or [])[:4]],
                    "fields": [
                        dict(item)
                        for item in (evidence_row.get("fields") or [])
                        if isinstance(item, Mapping)
                    ],
                }
            )
    return [row for row in rows if row["name"]]


def _risk_rows(
    invariants: list[dict], failures: list[dict], priority_files: set[str]
) -> list[dict]:
    rows: list[dict] = []
    for raw in invariants:
        anchor = str(raw.get("anchor") or "")
        rel = anchor.rsplit(":", 1)[0] if ":" in anchor else anchor
        rows.append(
            {
                "kind": "invariant",
                "label": str(raw.get("kind") or "invariant"),
                "anchor": anchor,
                "text": _clip(raw.get("text") or "", 120),
                "priority": 0 if rel and rel in priority_files else 1,
            }
        )
    for raw in failures:
        anchor = str(raw.get("anchor") or "")
        rel = anchor.rsplit(":", 1)[0] if ":" in anchor else anchor
        rows.append(
            {
                "kind": "failure",
                "label": str(raw.get("mode") or raw.get("type") or "failure"),
                "anchor": anchor,
                "text": _clip(raw.get("reason") or raw.get("type") or "", 120),
                "priority": 0 if rel and rel in priority_files else 1,
            }
        )
    order = {"invariant": 0, "failure": 1}
    rows.sort(
        key=lambda row: (
            row["priority"],
            order.get(row["kind"], 2),
            -len(row["text"]),
            row["anchor"],
            row["text"],
        )
    )
    return rows


def _priority_files(mechanisms: list[dict], units: list[dict]) -> set[str]:
    files: set[str] = set()
    for item in mechanisms[:2]:
        for step in item.get("flow") or []:
            anchor = str(step.get("anchor") or "")
            if anchor:
                files.add(anchor.rsplit(":", 1)[0])
        for sink in item.get("sinks") or []:
            anchor = str(sink.get("anchor") or "")
            if anchor:
                files.add(anchor.rsplit(":", 1)[0])
    for unit in units[:3]:
        anchor = str(unit.get("anchor") or "")
        if anchor:
            files.add(anchor.rsplit(":", 1)[0])
    return files


def _domain_design(domains: list[dict]) -> dict | None:
    if not domains:
        return None
    rows = domains[:3]
    if len(rows) == 1:
        row = rows[0]
        detail = (
            f"本章包 `{row['name']}` 属{row['role_label']}，项目内出边 "
            f"{row['internal_dependencies']} 条、外部导入 {row['external_dependencies']} 条，"
            f"被项目内包依赖 {row['fan_in']} 处。"
        )
    else:
        parts = [
            f"`{row['name']}`（{row['role_label']}，项目内出边 "
            f"{row['internal_dependencies']} 条、外部导入 {row['external_dependencies']} 条）"
            for row in rows
        ]
        detail = "；".join(parts) + "。"
    return {"title": "依赖分层与边界", "detail": detail, "evidence": [row["name"] for row in rows]}


def _mechanism_design(mechanisms: list[dict]) -> dict | None:
    if not mechanisms:
        return None
    item = mechanisms[0]
    flow = item.get("flow") or []
    chains = mechanism_dossier.chains_of(item)
    steps = max((len(chain) - 1 for chain in chains), default=max(0, len(flow) - 1))
    groups = mechanism_dossier.sink_groups(item.get("sinks") or [])
    owners = "、".join(f"`{row['owner'] or '独立入口'}`" for row in groups[:3])
    detail = (
        f"机制 `{item['entry']}`（`{item['entry_anchor']}`）覆盖 "
        f"{int(item.get('path_count') or 0)} 条路径与 "
        f"{mechanism_dossier.entry_count(item)} 个同簇入口"
    )
    if steps:
        detail += f"，调用链最长 {steps} 跳"
    if owners:
        detail += f"，落点由 {len(groups)} 个实现单元承接（{owners}）"
    detail += "。"
    return {
        "title": "多跳协作与状态收束",
        "detail": detail,
        "evidence": [item["entry"], *[step.get("call") for step in flow]],
    }


def _unit_design(units: list[dict]) -> dict | None:
    if not units:
        return None
    top = units[0]
    detail = (
        f"`{top['name']}`（{top.get('kind') or 'unit'}）对外提供 {top['public_api']} 个公开入口"
    )
    api = [str(name) for name in (top.get("api") or [])[:3] if str(name)]
    if api:
        detail += "（如 " + "、".join(f"`{name}`" for name in api) + "）"
    if len(units) > 1:
        second = units[1]
        detail += (
            f"，与 `{second['name']}`（{second.get('kind') or 'unit'}，"
            f"{second['public_api']} 个公开入口）共同承载本章的数据模型"
        )
    if len(units) > 1:
        detail += f" 与 {units[1].get('call_degree', 0)}"
    detail += " 条。"
    return {
        "title": "数据结构承担状态",
        "detail": detail,
        "evidence": [top["name"], *([units[1]["name"]] if len(units) > 1 else [])],
    }


def _risk_design(risks: list[dict]) -> dict | None:
    if not risks:
        return None
    examples = [f"`{row['anchor']}`（{row['label']}）：「{row['text']}」" for row in risks[:2]]
    return {
        "title": "约束与失败边界",
        "detail": "约束与失败示例见 " + "；".join(examples),
        "evidence": [row["anchor"] for row in risks[:2]],
    }


def _designs(brief: Mapping, limit: int) -> list[dict]:
    rows = [
        _domain_design(brief.get("domains") or []),
        _mechanism_design(brief.get("mechanisms") or []),
        _unit_design(brief.get("data_structures") or []),
        _risk_design(brief.get("risks") or []),
    ]
    return [row for row in rows if row][: max(0, int(limit))]


def _priorities(brief: Mapping) -> list[dict]:
    priorities: list[dict] = []
    for row in brief.get("mechanisms") or []:
        priorities.append(
            {
                "rank": len(priorities) + 1,
                "focus": "mechanism",
                "name": row.get("entry") or "",
                "anchor": row.get("entry_anchor") or "",
                "reason": (
                    f"{row.get('path_count', 0)} 条可解析路径、"
                    f"{max(0, len(row.get('flow') or []) - 1)} 跳最长链、"
                    f"{len(row.get('sinks') or [])} 个落点"
                ),
            }
        )
    for row in brief.get("data_structures") or []:
        priorities.append(
            {
                "rank": len(priorities) + 1,
                "focus": "data_structure",
                "name": row.get("name") or "",
                "anchor": row.get("anchor") or "",
                "reason": (
                    f"{row.get('kind', 'unit')}，{row.get('lines', 0)} 行、"
                    f"{row.get('public_api', 0)} 个公开入口"
                ),
            }
        )
    for row in brief.get("domains") or []:
        priorities.append(
            {
                "rank": len(priorities) + 1,
                "focus": "domain",
                "name": row.get("name") or "",
                "anchor": "",
                "reason": f"{row.get('role_label', '')}，{row.get('lines', 0)} 行",
            }
        )
    return priorities


def _brief_paths(ordered: list, evidence: Mapping | None) -> list[dict]:
    if evidence is not None and isinstance(evidence.get("paths"), list):
        return [dict(row) for row in evidence["paths"] if isinstance(row, Mapping)]
    return _production_paths(ordered)


def _brief_mechanisms(
    ordered: list, evidence: Mapping | None, paths: list[dict], limit: int
) -> list[dict]:
    if evidence is not None and isinstance(evidence.get("mechanisms"), list):
        return [dict(row) for row in evidence["mechanisms"] if isinstance(row, Mapping)]
    return mechanism_dossier.build_mechanisms(
        paths,
        _fact_rows(ordered, "invariants"),
        _fact_rows(ordered, "failures"),
        limit=max(1, limit),
    )


def _brief_facts(ordered: list, evidence: Mapping | None, key: str) -> list[dict]:
    if evidence is not None and isinstance(evidence.get(key), list):
        return [dict(row) for row in evidence[key] if isinstance(row, Mapping)]
    return _fact_rows(ordered, key)


def build_brief(
    packages: Mapping | None,
    pkgs_sorted: list | None = None,
    *,
    evidence: Mapping | None = None,
    generation: Mapping | None = None,
) -> dict:
    """Prioritized mechanism/domain brief for one chapter, all evidence-derived."""
    clean = {
        str(name): info for name, info in (packages or {}).items() if isinstance(info, Mapping)
    }
    ordered = list(pkgs_sorted or [])
    if not ordered and clean:
        ordered = sorted(clean.items(), key=lambda kv: (-_int(kv[1].get("lines")), str(kv[0])))
    generation = generation or {}
    max_mechanisms = _int(
        generation.get("max_mechanism_overviews", DEFAULT_MAX_MECHANISMS), DEFAULT_MAX_MECHANISMS
    )
    max_units = _int(
        generation.get("max_data_structures", DEFAULT_MAX_DATA_STRUCTURES),
        DEFAULT_MAX_DATA_STRUCTURES,
    )
    max_flows = _int(generation.get("max_flow_paths", DEFAULT_MAX_FLOWS), DEFAULT_MAX_FLOWS)
    paths = _brief_paths(ordered, evidence)
    mechanisms = _brief_mechanisms(ordered, evidence, paths, max_mechanisms)
    domains = _domains(clean, ordered, evidence)
    data_structures = _data_structures(ordered, evidence)[: max(1, max_units)]
    invariants = _brief_facts(ordered, evidence, "invariants")
    failures = _brief_facts(ordered, evidence, "failures")
    risks = _risk_rows(invariants, failures, _priority_files(mechanisms, data_structures))
    brief: dict = {
        "domains": domains,
        "mechanisms": mechanisms,
        "data_structures": data_structures,
        "key_flows": paths[: max(1, max_flows)],
        "path_count": int((evidence or {}).get("path_count") or len(paths)),
        "scope": source_model.chapter_scope(clean),
        "risks": risks,
        "risk_counts": {"invariants": len(invariants), "failures": len(failures)},
        "expected_sections": expected_sections(include_book_overview=True),
        "diagram_types": diagram_types(include_book_overview=True),
    }
    brief["designs"] = _designs(brief, DEFAULT_MAX_DESIGNS)
    brief["priorities"] = _priorities(brief)
    return brief


def _overview_mechanism_brief(item: Mapping, chapter: int = 0) -> str:
    """One-sentence mechanism lead: counts and landings only; steps live in the flow section."""
    entry = str(item.get("entry") or "")
    anchor = str(item.get("entry_anchor") or entry)
    bits = [f"机制 `{entry}`（`{anchor}`）覆盖 {mechanism_dossier.entry_count(item)} 个同簇入口"]
    summary = mechanism_dossier.summarize_sinks(item.get("sinks") or [], max_owners=3, sample=1)
    if summary:
        bits.append(f"落点分布在 {summary}")
    path_ref = f"{section_ref('api_coords', chapter)}.5" if chapter else "调用路径表"
    flow_ref = f"{section_ref('deep_dive', chapter)}.2" if chapter else "核心机制事实表"
    bits.append(f"入口→落点路径统计见 {path_ref}，主干步骤与失败分支见 {flow_ref}")
    return "；".join(bits) + "。"


def _mechanism_paragraph(item: Mapping) -> str:
    entry = str(item.get("entry") or "")
    anchor = str(item.get("entry_anchor") or entry)
    text = (
        f"机制 `{entry}`（`{anchor}`）聚合 {_int(item.get('path_count'))} 条可解析路径与 "
        f"{mechanism_dossier.entry_count(item)} 个同簇入口。"
    )
    lifecycle = design_rationale.lifecycle_motivation(item, include_head=False)
    if lifecycle:
        text += lifecycle
    else:
        steps = [step for step in (item.get("flow") or []) if step.get("call")]
        chain = mechanism_dossier.chain_text(steps, anchors="endpoints")
        if chain:
            text += f"解析路径样本为 {chain}。"
    motivation = design_rationale.failure_motivation(item)
    if motivation:
        text += motivation + "。"
    names = [
        str(row.get("name") if isinstance(row, Mapping) else row or "")
        for row in (item.get("entry_names") or item.get("entries") or [])
    ]
    others = [name for name in dict.fromkeys(names) if name and name != entry]
    if others:
        text += "同簇入口还包括 " + "、".join(f"`{name}`" for name in others[:3]) + " 等。"
    return text


def _overview_lead(
    cn: int, title: str, domains: list[dict], units: list[dict], scope: Mapping | None = None
) -> str:
    total_lines = sum(_int(row.get("lines")) for row in domains)
    if isinstance(scope, Mapping) and scope.get("scoped"):
        lead = (
            f"第{cn}章《{title}》围绕 {len(domains)} 个包中的 "
            f"{_int(scope.get('units'))} 个核心单元（{_int(scope.get('files'))} 个文件、"
            f"{_int(scope.get('lines')):,} 行）展开。"
        )
    else:
        lead = f"第{cn}章《{title}》覆盖 {len(domains)} 个包、{total_lines:,} 行实现。"
    scoped = isinstance(scope, Mapping) and bool(scope.get("scoped"))
    domain_bits = [
        (
            f"`{row['name']}` 属{row['role_label']}（被项目内包依赖 {row['fan_in']} 处）"
            if scoped
            else (
                f"`{row['name']}` 属{row['role_label']}（{row['lines']:,} 行、"
                f"{row['files']} 个生产文件，被项目内包依赖 {row['fan_in']} 处）"
            )
        )
        for row in domains[:3]
    ]
    if domain_bits:
        lead += "从组件职责看，" + "；".join(domain_bits) + "。"
    unit_bits = []
    for row in units[:3]:
        lines = _int(row.get("lines"))
        public = _int(row.get("public_api"))
        kind = str(row.get("kind") or "type")
        note = ""
        if public == 0:
            label = "类型" if kind == "type" else "单元"
            name = str(row.get("name") or "")
            note = (
                f"，是 {lines:,} 行的包内{label}声明（0 个公开方法）；"
                f"{name} 作为字段与参数引用的内部{label}，不构成对外 API 入口"
            )
        fields = [item for item in (row.get("fields") or []) if isinstance(item, Mapping)]
        field_text = ""
        if fields:
            field_text = f"；共 {len(fields)} 个字段，如 " + _prose_format.sentence_join(
                (f"`{field['name']}`: {field.get('type') or 'unknown'}" for field in fields[:6]),
                limit=60,
                end="；",
            )
        unit_bits.append(
            f"`{row['name']}`（`{row['anchor']}`，{lines:,} 行、"
            f"{public} 个公开入口）{note}{field_text}"
        )
    if unit_bits:
        lead += "承载状态的核心类型包括 " + "；".join(unit_bits) + "。"
    return lead


def _overview_flows(
    brief: Mapping, mechanisms: list[dict], max_mechanisms: int, chapter: int = 0
) -> str:
    flow_bits = [
        _overview_mechanism_brief(item, chapter)
        for item in mechanisms[: max(1, int(max_mechanisms))]
    ]
    if flow_bits:
        return "数据与控制流沿机制档案展开：" + "".join(flow_bits)
    flows = brief.get("key_flows") or []
    if not flows:
        return "本章源码清单未记录可解析的生产调用路径；数据与控制流按类型声明与依赖方向说明。"
    bits = []
    for row in flows[: max(1, int(max_mechanisms))]:
        steps = " → ".join(
            f"`{step['call']}`（`{step.get('declaration_anchor') or step.get('anchor') or ''}`）"
            for step in (row.get("steps") or [])
            if step.get("call")
        )
        chain = f"{steps} → " if steps else ""
        bits.append(
            f"`{row['entry']}`（`{row['entry_anchor']}`）{chain}"
            f"`{row['sink']}`（`{row['sink_anchor']}`），{row['hops']} 跳"
        )
    return "源码清单记录的关键调用路径包括 " + "；".join(bits) + "。"


def _overview_risk_table(
    appendix_refs: Mapping | None, key: str, chapter: int, fallback: str
) -> str:
    if isinstance(appendix_refs, Mapping):
        value = str(appendix_refs.get(key) or "")
        if value:
            return value
    return f"{section_ref('api_coords', chapter)} {fallback}" if chapter else fallback


def _overview_risks(
    risks: list[dict], chapter: int = 0, appendix_refs: Mapping | None = None
) -> str:
    inv_rows = [row for row in risks if row.get("kind") == "invariant"]
    fail_rows = [row for row in risks if row.get("kind") == "failure"]
    inv_table = _overview_risk_table(appendix_refs, "invariant_table", chapter, "不变量表")
    fail_table = _overview_risk_table(appendix_refs, "failure_table", chapter, "失败路径表")
    risk_bits: list[str] = []
    if inv_rows:
        risk_bits.append(
            f"不变量示例见 `{inv_rows[0]['anchor']}`：「{inv_rows[0]['text']}」"
            f"（原文列于 {inv_table}）"
        )
    if fail_rows:
        risk_bits.append(
            f"失败入口示例 `{fail_rows[0]['anchor']}`：「{fail_rows[0]['text']}」"
            f"（原文列于 {fail_table}）"
        )
    if inv_rows or fail_rows:
        return "风险侧" + "；".join(risk_bits) + "。"
    return "源码清单未记录不变量或失败入口，风险判断只覆盖已声明的类型与调用路径。"


def format_overview(
    cn: int,
    title: str,
    brief: Mapping,
    *,
    max_mechanisms: int = DEFAULT_MAX_MECHANISMS,
    appendix_refs: Mapping | None = None,
) -> list[str]:
    """Mechanism-first lead-in paragraphs for one chapter, with symbols and coordinates."""
    domains = brief.get("domains") or []
    units = brief.get("data_structures") or []
    mechanisms = brief.get("mechanisms") or []
    if not domains and not units and not mechanisms:
        return [
            "本章暂无源码包可汇总；包、类型、入口坐标与依赖表在支撑附录中按空清单列出。",
            "数据与控制流没有可解析的调用路径可供引用，风险侧也没有记录不变量或失败入口。",
        ]
    paragraphs = [
        _overview_lead(cn, title, domains, units, brief.get("scope")),
        f"为了避免后文表格中的数字产生歧义，先把几个计数说清楚。第{cn}章所说的路径记录，是所选源码文件里记录的入口到落点行（静态解析中断也计入）；"
        "其中可解析路径要求解析没有中断，保留路径还会按入口与落点去重，并剔除异常工厂或纯工具终点，最终成为表中可读的行；"
        "同一机制聚合起来的入口称为同簇入口，其中可以包含内部入口，公开入口则另见关键 API 与源码坐标。"
        "此外，跳数指跨函数调用边数，主干指入口顶层语句的调用步骤，"
        "实参求值并入所属主干步骤行、不计入步序，分支指条件头与失败分支，落点指路径终点。",
        _overview_flows(brief, mechanisms, max_mechanisms, cn),
    ]
    paragraphs.append(_overview_risks(brief.get("risks") or [], cn, appendix_refs=appendix_refs))
    return paragraphs


def _plan_ordered(packages: Mapping, model: source_model.SourceModel | None) -> tuple[dict, list]:
    clean = {
        str(name): info for name, info in (packages or {}).items() if isinstance(info, Mapping)
    }
    if model is not None:
        nodes = {node["name"]: node for node in model.chapter_candidates()}
        ordered = sorted(
            clean.items(),
            key=lambda kv: (
                -float((nodes.get(kv[0]) or {}).get("importance") or 0.0),
                -_int(kv[1].get("lines")),
                str(kv[0]),
            ),
        )
    else:
        ordered = sorted(clean.items(), key=lambda kv: (-_int(kv[1].get("lines")), str(kv[0])))
    return clean, ordered


def plan_brief(packages: Mapping, model: source_model.SourceModel | None = None) -> dict:
    """Compact mechanism/domain brief for the chapter-planning prompt."""
    clean, ordered = _plan_ordered(packages, model)
    brief = build_brief(clean, ordered)
    return {
        "priorities": brief["priorities"][:10],
        "domains": [
            {
                key: row.get(key)
                for key in ("name", "role_label", "lines", "files", "fan_in", "summary")
            }
            for row in brief["domains"]
        ],
        "mechanisms": [
            {
                "entry": row.get("entry"),
                "entry_anchor": row.get("entry_anchor"),
                "path_count": row.get("path_count"),
                "flow": [step.get("call") for step in (row.get("flow") or [])],
                "sinks": [sink.get("name") for sink in (row.get("sinks") or [])[:6]],
            }
            for row in brief["mechanisms"]
        ],
        "data_structures": [
            {
                key: row.get(key)
                for key in ("name", "package", "kind", "lines", "public_api", "anchor")
            }
            for row in brief["data_structures"][:6]
        ],
        "key_flows": [
            {key: row.get(key) for key in ("entry", "entry_anchor", "sink", "sink_anchor", "hops")}
            for row in brief["key_flows"][:4]
        ],
        "risk_counts": brief["risk_counts"],
        "expected_sections": brief["expected_sections"],
        "diagram_types": brief["diagram_types"],
    }
