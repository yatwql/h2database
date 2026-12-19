# 语义章节规划与长文证据叙事（plan-115）

> **状态：已完成**——章节规划改用包/单元摘要、公开 API、调用路径、依赖角色与不变量/失败计数作有界证据，语言包 `plan` 提示词按架构叙事分组并要求有信息量的中文标题/简介，确定性回退也生成解释性标题与简介；章节正文在既有架构总览与「经典设计与风险要点」之外新增「关键流程与协作机制」「经典设计与权衡」两节（各带独立证据上下文、符号/`file:line` 引用契约、800–1600 字提示预算与确定性表格/要点回退）；模板包版本升至 4，活动 boltdb 书已确定性重生成并通过图源/图示/空壳/引用/基线/坐标门禁。真实 provider 的长文复跑读数已由 plan-118 补记（6 任务/24 调用/94 findings/0 errors，见 `docs/plan/quality-benchmark/plan.md`）；人工抽检仍待补。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**语义章节规划与长文证据叙事的设计与判据**——规划证据、流程/权衡小节与默认包同步。

## 现状

plan-114 已补齐全书架构总览、章内图示与「经典设计与风险要点」综述，但对照优秀架构书仍有三处缺口：

1. 章节规划（`ingest/chapter_plan.py`）给 LLM 的证据只有包名、文件数、行数、类名与一段摘要，规划提示词也只要求「按包清单规划章节」，容易退化为按文件块切章；无 LLM 时的确定性回退标题是 `包：首单元 等`，简介直接取首单元原始注释。
2. 章内长文仅有 `architecture` 综述与逐类源码精读，没有专门讲关键流程/组件协作与经典设计权衡的实质章节；语言包与契约中的长文预算偏小（`section`/`architecture` 上限 1200 字）。
3. 证据上下文没有把依赖边的目标角色、单元调用关联与章节单元范围整理进同一份可引用上下文；模板与配置默认也未携带新章节的导语、生成块与预算。

## 动作

- **语义章节规划**（`ingest/chapter_plan.py`、`ingest/source_model.py`、`lib/_llm_prompts.py`、`data/language/zh.json` 与打包默认语言包）：`_brief` 与单包拆分证据补齐包/单元摘要、公开 API 数量、API 名、调用关联、代表性生产调用路径（含入口/终点坐标）、依赖目标角色、不变量/失败计数与示例（均有界截断）；规划提示词改为按架构叙事分组（全书总览/架构开篇、核心组件、数据模型、关键流程与算法、经典设计与权衡），要求标题为叙事中文名、简介引用证据中的组件名且不编造数字/坐标，输出仍保持 `slug/title/blurb/packages` 四字段与选择器唯一覆盖校验；确定性回退用前两个实质单元、职责摘要、角色与规模生成解释性标题/简介，slug、选择器与归属不变。
- **长文证据叙事**（`ingest/design_sections.py`、`ingest/chapter_body.py`、`lib/_llm_contract.py`、语言包/模板）：证据上下文新增依赖边（来源/目标/目标角色/权重）、单元 `call_degree`，并在单元拆分章按所选单元文件收窄调用路径；新增「关键流程与协作机制」与「经典设计与权衡」两节及独立 LLM 任务 `flows`/`tradeoffs`（提示词要求至少引用给定符号或 `file:line`，契约默认 400–1600 字，可由书 `[llm_tasks.tasks.flows/tradeoffs]` 覆盖）；无 LLM 或失败时输出确定性流程/权衡叙述、调用路径表、依赖协作表、核心设计证据表、流程约束与权衡要点，并写入 `flows-evidence`/`tradeoffs-evidence` 生成块；章节小节编号、跨章引用与刷新路径保持连续。
- **默认包与配置**：`lib/_defaults/` 与 `data/` 的语言包新增 `flows`/`tradeoffs` 提示词并更新 `plan`；模板新增 `flows_intro`/`tradeoffs_intro`；`style.json` 新增 `generation.max_flow_paths`（默认 8）并登记到 `config-schema`；`book.toml.tmpl` 新增 `[llm_tasks.tasks.flows]`/`[llm_tasks.tasks.tradeoffs]`；`style_schema.py` 接受新模板键；打包模板包版本升至 4。
- **测试与活动书**：新增/更新章节规划、章节小节、章节散文、LLM 提示词与契约、style_schema、脚手架与模板同步测试；活动 boltdb 书同步模板包并以临时关闭 `ingest_prose` 的确定性模式重规划章节标题、刷新 outline 与 5 章正文，恢复 `ingest_prose = true`；图源/图示/空壳/跨章引用/基线/坐标与断言依据门禁通过；同步 `folder.md`、`technical.md`、`how-to-config.md`、`changelog.md`、`plan.md`。

## 验收

- 章节规划提示词携带包/单元摘要、公开 API 数量、调用路径坐标、依赖角色与不变量/失败计数；语言包与内置回退 `plan` 提示词要求架构叙事分组与证据引用；合法 LLM 回复通过唯一覆盖校验，缺覆盖或非法选择器仍回退确定性分组；确定性标题/简介使用前两个实质单元、摘要与角色，不把常量当标题且 slug/选择器不变。
- 每章（含单包、空章）确定性地出现「关键流程与协作机制」「经典设计与权衡」两节及各自生成块，含依据证据的表格、路径/依赖/不变量/失败要点与 `file:line` 坐标；LLM 打开时分别走 `flows`/`tradeoffs` 任务并传递 symbols/anchors/dependencies/units/paths/invariants/failures/excerpts，缺少符号/坐标或编造数字的草稿被契约拒绝并回退确定性文本。
- 默认契约 `flows`/`tradeoffs` 为 400–1600 字且可由书覆盖；新书脚手架与旧书 `sync-templates` 继承新提示词、模板键、`max_flow_paths=8` 与模板版本 4；`config_schema`/`style_schema`/`baselines --check` 通过。
- 工具链门禁（ruff、`check_architecture`、`plan_coverage`、`doc_drift`、`doc_registry`、`gate_trace`、`traces`、`script_contract`、`web_routes`、`file_length`）与活动 boltdb 书的图源/图示/空壳/引用/基线/坐标/断言依据门禁通过。

已满足：上述动作与测试均已落地；活动 boltdb 书 5 章确定性重生成后各章含新增两节与生成块（图 18 张、坐标核验 686/686、图源/图示/空壳/跨章引用/基线通过），`content_depth` 仅余改造前已存在的 2 条旧调用路径 `node` 前向引用与 2 条术语表缺口。仍开：真实 provider 的长文质量基准（新任务提示词与预算下的实际成稿对比、多轮审稿人工抽检）留待有真实调用窗口时执行；本切片未跑慢调用。

## 事实位

`docs/plan/semantic-longform/`；实现见 `src/python/ingest/chapter_plan.py`、`src/python/ingest/design_sections.py`、`src/python/ingest/chapter_body.py`、`src/python/ingest/source_model.py`、`src/python/lib/_llm_prompts.py`、`src/python/lib/_llm_contract.py`、`src/python/audit/style_schema.py`、`src/python/lib/_defaults/` 与 `data/language/zh.json`、`data/templates/templates.toml`、`data/config/style.json`；测试见 `src/test/test_ingest_chapter_plan.py`、`src/test/test_ingest_chapters_sections.py`、`src/test/test_ingest_chapters_prose.py`、`src/test/test_lib_llm_prompts.py`、`src/test/test_lib_llm_contract.py`、`src/test/test_audit_style_schema.py`、`src/test/test_core_scaffold_branches.py`、`src/test/test_core_template_sync.py`；活动书读数见 `books/boltdb-source-code-analysis/meta/book.toml` 与 `books/boltdb-source-code-analysis/manuscript/ch-1-bolt-db.md`。
