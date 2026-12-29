# 参照标定的机制优先成书方法（plan-128）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> **状态：进行中**
>
> 定位：以参照书结构为外部标定，建立「机制优先成书 + 快层断言 + 评审节点盲评」的方法与验收。

## 方法与生成链路

- 参照书只作外部校准样例，不写入工具链、配置或运行时；可迁移的是表达结构：小节先讲系统位置/问题，再讲主路径、状态变化、边界与取舍，坐标作证据。
- `ingest/reference_brief.py` 从 inventory/outline 派生机制/领域优先级、数据结构、关键流程、设计与风险、`expected_sections` 与 `diagram_types`，不写书名、仓库名或语言名。
- `ingest/narrative_plan.py`/`narrative_figures.py` 生成分层、核心类型与主路径/条件分支图；`chapter_body.py` 在机制总览后紧跟三类机制图，表/坐标/依赖/阅读路径作支撑附录。
- `templates.toml` 提供标题/图题/图首说明模板，`style.json` 提供标题长度、图数、坐标密度与空壳图门禁，`baselines/narrative.json` 为叙事基线种子。

## 当前状态

单章方法已按 `plan-153` M1/M2 收口：第 3 章三评均值 84.2、中位 86.3，12/12 门禁、`book_score` 100、覆盖 100%；成本已按 `plan-149` 达标；整书盲评 62.1/67.4 由 `plan-154` 系统整改后按 `plan-153` M3/M4 重跑。

## 两层验证

1. **快层（无 LLM）**：`test_ingest_reference_method.py`、`test_ingest_narrative_plan.py`、`test_ingest_chapters_sections.py`、`test_audit_book_quality.py` 断言机制骨架、图类型/图题/锚点、短标题、坐标密度、空壳图、重复摘录与机制关键词覆盖；`p0` 与 docs 门禁须绿。
2. **评审节点**：按 `benchmark-rubric.md` 执行两次完整 LLM 构建与两名独立盲评；门槛：`book_score` 100、门禁 12/12、覆盖 100%，盲评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3。

## 验收

快层测试、配置、文档与计划门禁绿；两次 LLM 复跑 `book_score` 100、门禁 12/12、覆盖 100%，生成契约无误拒；两名独立盲评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3。

## 依赖与新计划关系

硬前置为 `plan-149` 成本达标；整书与陌生库验收按 `plan-153` M3/M4；付费调用需用户逐轮预算内确认。

## 事实位

`docs/plan/reference-method/`；实现 `src/python/ingest/{reference_brief,mechanism_dossier,narrative_plan,narrative_figures,chapter_body}.py`；读数 `audit/book_quality.py`、`core/book_benchmark.py`；测试 `src/test/test_ingest_{reference_method,narrative_plan,mechanism_integrity}.py`、`test_audit_book_quality.py`、`test_core_book_benchmark.py`。
