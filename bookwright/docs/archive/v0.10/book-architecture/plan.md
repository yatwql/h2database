# 架构叙事与图示自动生成（plan-114）

> **状态：已完成**——首章已生成全书架构总览（模块责任表与全书依赖/类型/调用图、架构要点），章节新增证据上下文与 `经典设计与风险要点` 小节（LLM `architecture` 综述 + 确定性证据表/风险要点/源码摘录），默认深度与模板包版本同步提升；活动 boltdb 书已确定性重生成并通过图源/图示/空壳/引用/基线门禁。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**架构叙事与图示生成的设计与判据**——全书总览、章内图示、证据上下文与默认深度。

## 现状

新建书（如 boltdb）的确定性章节与手写型长书相比偏薄：只有表格与短段落，缺少全书层面的架构总览、模块责任表、核心类型协作图、关键调用路径图与架构要点；章内也没有把核心类型、调用路径、不变量/失败与依赖角色组织成证据上下文，更没有独立的架构/设计综述与「经典设计与风险要点」小节。默认类型表上限与每章源码精读段上限偏小，语言包精读提示词预算偏紧，模板包也没有携带新版模板/提示词配置。

## 动作

- 章内图示（`src/python/ingest/architecture.py`）：从章内包、单元与调用路径生成多包分层图（或单包内部单元分组 + 外部依赖框）、关键调用路径图与核心类型协作图；按显示列宽裁剪 CJK，含读图说明、图注与 `<!-- 示意：… -->` 来源行；空/极小输入安全返回。
- 全书总览（`ingest/outline.py` + `ingest/overview_sections.py` + `architecture.py`）：`outline.json` 新增 `overview`——非测试包的摘要/依赖/总行数/总文件数/分层角色、全局排序的实质单元、跨包代表性生产调用路径（过滤测试与断链）、不变量/失败计数与主题示例，并标注单元/路径的归属章；首章生成 `全书架构总览` 小节，包含 `overview-packages` 模块责任表、`overview-architecture-map`/`overview-data-model`/`overview-call-flow` 三张全书级图示与 `overview-highlights` 架构要点；跨章类型/路径按归属章写明「第 N 章」，单包、单章与空清单分别退化为内部单元分组 + 外部依赖、首章单节与安全说明。
- 章节证据与经典设计（`ingest/design_sections.py` + `ingest/chapter_body.py`）：构建章节证据上下文（前若干实质单元的摘要/API/坐标与源码摘录、代表性生产调用路径、不变量/失败行、包依赖角色），新增 `经典设计与风险要点` 小节：`architecture` 提示词（`lib/_llm_prompts.py`、`data/language/zh.json` 与打包默认语言包）要求至少引用给定符号或 `file:line`，经 `_llm_contract` 校验；无 LLM 或失败时输出确定性综述、核心类型/路径表、设计约束与风险要点及源码摘录，结构化证据始终保留；`design-risks` 进入生成块与 marker 规划。
- 深度预算与默认包：`lib/_defaults/templates.toml` 与 `data/templates/templates.toml` 增补 `overview_intro`/`overview_architecture_intro`/`overview_data_model_intro`/`overview_flow_intro`，并保留三条章内图示导语；`lib/_defaults/style.json` 与 `data/config/style.json` 默认 `max_classes_per_package=6`、`max_walkthrough_units=6`；`_llm_contract.py` 将 `section` 默认上限调到 1200 字、新增 `architecture` 默认契约（120–1200 字）；`book.toml.tmpl` 新增 `[llm_tasks.tasks.architecture]`；语言包 `section` 提示词扩到 300–1200 字并新增 `architecture` 提示词；打包模板包版本升至 3；`audit/style_schema.py` 接受新模板键且对旧书缺键兼容。
- 测试与文档：新增/更新 `test_ingest_outline.py`（全书 overview 投影）、`test_ingest_architecture.py`（全书图示与架构要点）、`test_ingest_chapters_sections.py`（首章总览、块/图号/刷新、证据上下文、经典设计小节、摘录解释、序号连续）、`test_ingest_chapters_prose.py`（`architecture` 场景、默认精读 6 个单元）、`test_lib_llm_prompts.py`/`test_lib_llm_contract.py`（新提示词与预算）、`test_audit_style_schema.py`（新模板键）、`test_core_scaffold_branches.py`/`test_core_template_sync.py`（新书与旧书同步继承新模板/提示词/深度默认值）；同步 `folder.md`、`technical.md`、`how-to-config.md`、`changelog.md`、`plan.md` 与活动 boltdb 书。
- 活动 boltdb 书：同步打包模板包（模板/语言/配置缺失键）后以临时关闭 `[llm].ingest_prose` 的确定性模式重生成 5 章，恢复 `ingest_prose = true`；首章包含全书总览与经典设计小节，图源/图示/空壳/跨章引用/基线门禁通过。完整 LLM 叙述可由用户在 TUI 按 `1-1` 重刷（本切片不跑慢调用）。

## 验收

- 多包章节画出分层框与依赖箭头、单包画出单元分组与外部依赖框，全书总览画出模块责任表、全书依赖/核心类型/关键调用流图与架构要点；图注、导语与 `示意：` 来源行有效，行宽不超过显示列预算（40/60/100 列均通过），同一输入与重排输入输出字节一致。
- 首章生成 `overview-packages`/`overview-architecture-map`/`overview-data-model`/`overview-call-flow`/`overview-highlights` 生成块，后续章不渲染；单包/单章/空清单安全；`--refresh-facts` 刷新总览块而保留手写正文。
- 章节 `经典设计与风险要点` 小节在无 LLM 时仍给出由证据推导的综述、核心类型/协作路径表、不变量/失败风险要点与源码摘录（带解释）；LLM 打开时走 `architecture` 提示词并要求符号/`file:line` 引用；证据上下文含实质单元、路径、失败/不变量与依赖角色；默认精读 5→6。
- 新书脚手架与旧书 `sync-templates` 继承新模板键、`architecture` 提示词、`max_walkthrough_units=6` 与模板版本 3；`config_schema`/`style_schema`/`baselines --check` 通过。
- 工具链代码不含书/仓/语言专名；`ruff`、`check_architecture`、`plan_coverage`、`doc_drift`、`doc_registry`、`gate_trace`、`traces`、`script_contract`、`file_length` 均绿；活动 boltdb 书 figure_facts/diagrams/placeholders/crossrefs/baselines 通过。

已满足：上述动作与测试均已落地；活动 boltdb 书当前确定性重生成后首章 6 图/20 生成块、图源/图示/空壳/跨章引用/基线门禁通过，新增源码摘录由 `_excerpt` 生成并通过内容深度/坐标核对；仍可选：由用户以 TUI `1-1` 在真实 provider 上补刷 LLM 架构综述与源码精读（本切片按要求未跑慢调用，契约与提示词已由模拟 provider 测试覆盖）。

## 事实位

`docs/archive/v0.10/book-architecture/`；实现见 `src/python/ingest/architecture.py`、`src/python/ingest/overview_sections.py`、`src/python/ingest/design_sections.py`、`src/python/ingest/outline.py`、`src/python/ingest/chapter_body.py`、`src/python/ingest/chapters.py`、`src/python/ingest/lead_sections.py`、`src/python/lib/_llm_prompts.py`、`src/python/lib/_llm_contract.py`、`src/python/audit/style_schema.py`、`src/python/lib/_defaults/` 与 `data/templates/templates.toml`、`data/config/style.json`、`data/language/zh.json`；测试见 `src/test/test_ingest_architecture.py`、`src/test/test_ingest_outline.py`、`src/test/test_ingest_chapters_sections.py`、`src/test/test_ingest_chapters_prose.py`、`src/test/test_lib_llm_prompts.py`、`src/test/test_lib_llm_contract.py`、`src/test/test_audit_style_schema.py`、`src/test/test_core_scaffold_branches.py`、`src/test/test_core_template_sync.py`；活动书读数见 `books/boltdb-source-code-analysis/manuscript/ch-1-bolt-db.md` 与 `state/outline.json`。
