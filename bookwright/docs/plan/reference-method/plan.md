# 参照标定的机制优先成书方法（plan-128）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> **状态：进行中**（已落地：`reference_brief` 机制优先目标与章节骨架、叙事在前/表图在后排版、机制图与短标题/模板/配置/基线、`book_quality`/`book_benchmark` 快层读数与门禁、模板包版本 9；`plan-141` 离线全链路 replay 两次通过；终轮付费复跑 12/12/100/质量问题 0；最新双盲 63.2/100、65.3/100 未达 80，缺陷归入 `plan-135` WP-7；仍开：整改后重新盲评 ≥80。）
>
> 定位：以参照书结构为外部标定，建立「机制优先成书 + 快层断言 + 评审节点盲评」的方法与验收。

## 方法与生成链路

- 参照书只作外部校准样例，不写入工具链、配置或运行时；可迁移的是表达结构：小节先讲系统位置/问题，再讲主路径、状态变化、边界与取舍，坐标作证据。
- `ingest/reference_brief.py` 从 inventory/outline 派生机制/领域优先级、数据结构、关键流程、设计与风险、`expected_sections` 与 `diagram_types`，不写书名、仓库名或语言名。
- `ingest/narrative_plan.py`/`narrative_figures.py` 生成分层、核心类型与主路径/条件分支图；`chapter_body.py` 在机制总览后紧跟三类机制图，表/坐标/依赖/阅读路径作支撑附录。
- `templates.toml` 提供标题/图题/图首说明模板，`style.json` 提供标题长度、图数、坐标密度与空壳图门禁，`baselines/narrative.json` 为叙事基线种子。

## 两层验证

1. **快层（无 LLM）**：`test_ingest_reference_method.py`、`test_ingest_narrative_plan.py`、`test_ingest_chapters_sections.py`、`test_audit_book_quality.py` 断言机制骨架、图类型/图题/锚点、短标题、坐标密度、空壳图、重复摘录与机制关键词覆盖；`p0` 与 docs 门禁须绿。
2. **评审节点**：通过 `plan-141` 离线回放后，按 `benchmark-rubric.md` 执行两次完整 LLM 构建与两名独立盲评；门槛：`book_score` 100、门禁 12/12、覆盖 100%，盲评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3。

## 验收

快层单元测试与全部文档/配置/架构/计划门禁绿；两次 LLM 复跑 `book_score` 100、门禁 12/12、覆盖 100%、契约无误拒；两名独立盲评 ≥80 且无维度 <2、架构/覆盖/样板 ≥3。

## 依赖与新计划关系

本项是方法与最终验收（整书双盲 ≥80）；根因修复已拆为 `plan-142`（机制段模型重写与单章生成）、`plan-143`（单章验证协议/自包含评审包）、`plan-144`（受控单章运行与预算治理）。三者完成并离线验证通过后，才回到本项执行付费复跑与盲评；`plan-141` 保持已完成但需承接新 prompt 的回放/契约扩展。

## 事实位

`docs/plan/reference-method/`；实现 `src/python/ingest/{reference_brief,mechanism_dossier,narrative_plan,narrative_figures,chapter_body}.py`；读数 `audit/book_quality.py`、`core/book_benchmark.py`；测试 `src/test/test_ingest_{reference_method,narrative_plan,mechanism_integrity}.py`、`test_audit_book_quality.py`、`test_core_book_benchmark.py`。
