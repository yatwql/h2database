# 参照标定的机制优先成书方法（plan-128）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：以参照书结构为外部标定，建立「机制优先成书 + 快层断言 + 评审节点盲评」的方法与验收；本项同时承接 plan-129 剩余的 LLM 复跑与盲评验收。
> **状态：进行中**（已落地：`reference_brief` 机制优先目标与章节骨架、叙事在前/表图在后排版、机制图与短标题/模板/配置/基线接入、`book_quality`/`book_benchmark` 快层读数与门禁、确定性五语料基线；打包 `template-version.json` 升至 9，库内已跟踪书 `books/h2-source-code-analysis` 已通过 `template_sync` 迁至模板版本 9 并补齐 `proxy.*`/`quality.*` 与 `baselines/source_coverage.json`；仍开：先通过 `plan-141` 的离线回放/真实语料闸门（当前 r2 暴露长文拒收与模板行问题已交 `rf-446/447` 修复），再完成两次完整 LLM 复跑与两名独立盲评 ≥80。）

## 方法与参照目标

参照书只作外部校准样例，不写入工具链、配置或运行时；可迁移的是表达结构：

- 章标题给主题，小节标题给机制/职责，先讲系统位置与问题，再讲主路径、状态变化、边界与取舍，源码坐标作为证据。
- 图紧跟解释步骤：分层架构图、核心类型/结构图、端到端流程与分支图；图题写主题/结论，图内为真实符号、方向、条件与坐标。
- 章节骨架：叙事在前、支撑表与坐标附录在后；固定收尾保持小结/误区/思考/延展阅读，但内容由本章事实生成。

`ingest/reference_brief.py` 从 inventory/outline 派生机制/领域优先级、数据结构、关键流程、设计与风险、`expected_sections` 与 `diagram_types`，不写书名、仓库名或语言名。

## 生成链路

- `ingest/narrative_plan.py` 将 `mechanism_dossier`/`source_model`/`call_plan` 事实整理为 `NarrativePlan`/`DiagramSpec`；`ingest/narrative_figures.py` 渲染分层、核心类型与主路径/条件分支图。
- `ingest/chapter_body.py` 按 `reference_brief.section_order` 编号，机制总览后紧跟三类机制图；`chapter_plan.py` 使用短标题模板与 `max_title_chars`；表、坐标、依赖、阅读路径作为支撑附录。
- `templates.toml` 提供 `chapter_title_*`/`diagram_*`/图首说明模板；`style.json` 提供标题长度、图数量、坐标密度与空壳图门禁；`baselines/narrative.json` 作为新书叙事基线种子；模板包版本通过 `template_sync` 管理。
- 提示词与 `design_fallbacks` 围绕系统位置、机制图、主路径/状态/分支/取舍组织；源码坐标与清单只作证据。

## 两层验证

1. **快层（无 LLM）**：`test_ingest_reference_method.py`、`test_ingest_narrative_plan.py`、`test_ingest_chapters_sections.py`、`test_audit_book_quality.py` 等断言机制骨架、图类型/图题/锚点、短标题、坐标密度、空壳图、重复摘录与机制关键词覆盖；`book_quality`/`book_benchmark` 输出并判定读数；`p0` 与 docs 门禁须绿。
2. **评审节点（独立盲评）**：按 `benchmark-rubric.md` 匿名校准与双盲协议，两次同代码完整 LLM 构建 + 两名独立评审；门槛：`book_score` 100、门禁 12/12、覆盖 100%，盲评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3。plan-129 的机制主干/重复摘要验收在此统一执行。

## 当前基线

- 确定性五语料（boltdb/C/Rust/retype/H2 脚手架，本地工作区语料；干净检出需自备对应语料后才可复跑）`book_score` 100、覆盖 100%、判定门禁 11/11；boltdb 当前确定性书稿 `book_quality` problems 0、三张机制图位于 §1.1 之后、标题长度 19–28 字、重复摘录 0、机制关键词覆盖 100%。
- 模板包版本 9，新书与已有书通过 `template_sync` 继承标题/图题/表达提示/风格门禁/叙事基线种子。
- 待执行：两次完整 `--generate llm` 复跑与两名独立盲评，并在 LLM 复跑中复核生成契约误拒；完成后按结果更新读数与缺口。

## 验收

快层：确定性基准可复跑且读数满足声明区间，相关单测与全部文档/配置/架构/计划门禁绿；评审节点：两次 LLM 复跑 `book_score` 100、门禁 12/12、覆盖 100%，两名独立盲评 ≥80 且无维度 <2、架构/覆盖/样板 ≥3。

## 事实位

`docs/plan/reference-method/`；参照读数 `data/tmp/benchmarks/plan128-h2-reference.json` 与形态报告；确定性报告 `data/tmp/benchmarks/plan128-*.json`、`plan129-*.json`；实现 `src/python/ingest/{reference_brief,mechanism_dossier,narrative_plan,narrative_figures,chapter_body}.py`；读数 `audit/book_quality.py`、`core/book_benchmark.py`；测试 `src/test/test_ingest_{reference_method,narrative_plan,mechanism_integrity}.py`、`test_audit_book_quality.py`、`test_core_book_benchmark.py`。
