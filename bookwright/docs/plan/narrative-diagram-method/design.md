# 参照表达与机制图示的成书方法设计

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：设计理由与数据契约；动作、顺序与验收见同目录 `plan.md`。

## 1. 要解决的问题

当前成书路径把「包/类型/路径事实」直接铺成模板句与坐标表，读起来是：

- 标题是长串职责拼接，读者一眼看不出这一章讲什么；
- 正文每段都在报符号和行号，却很少说明「这个组件在系统里做什么、状态如何变化、为什么这样设计」；
- 图只有包名/类型名方框与依赖计数，没有分层、状态迁移和端到端流程，读者无法靠图建立系统地图；
- 未知源码仓库只能套固定章节骨架，生成器没有把调用图、分支、字段读写变成可讲的故事。

门禁读数达标不等于读者能读懂；方法必须从「凑结构读数」改为「先得到可讲的机制图景，再写文字与图」。

## 2. 参照模式（只作外部参照，不进入运行时）

参照书可作为外部样例，只抽取可迁移的表达结构，不写书名、仓库名或章节名进工具链：

1. **标题**：章标题是主题名词（如「总体架构」「分层模块划分」「存储引擎的数据结构」），小节标题是「机制名 + 职责短语」；不把多个组件和机制拼成一句话。
2. **叙事顺序**：先给系统位置与问题，再给核心机制/流程与状态变化，再给边界、失败与取舍，最后给源码坐标与摘录证据。
3. **图例**：图是解释主体，图题写结论或主题而非「展示…」；图内有分层/分组、真实类型/字段、方向箭头、条件标注与图例；同一机制先图后文，正文不重复复述图内清单。
4. **坐标位置**：源码坐标与行号只作证据，出现在句末、图节点或章末证据表，不代替机制解释。
5. **收尾**：小结、误区、延伸思考按本章机制真实生成，不复用同一套模板句。

## 3. 核心数据契约

新增生成中间层 `NarrativePlan`（从 `source-inventory.json`/`outline.json` 与源码事实派生，零模型调用）：

- **ChapterPlan**：`title`（主题短语，建议 ≤16 字）、`blurb`（一句话系统位置）、`packages`、`mechanisms`、`diagrams`、`evidence`。
- **MechanismPlan**：`name`、`title`（机制短语）、`role`（在系统中的位置）、`entry`/`anchor`、`main_calls`（`call_plan` 可证主干）、`conditional_calls`、`state_effects`（字段/状态读写）、`invariants`、`failures`、`evidence`（源码坐标与摘录）。
- **DiagramSpec**：`kind`（`layers` / `structure` / `flow` / `state` / `tradeoff`）、`title`（结论式）、`caption`、`groups`/`nodes`/`edges`、`legend`、`evidence`。
  - `layers`：按角色分层的包/模块与职责，箭头表示依赖方向；
  - `structure`：核心类型/字段布局与归属关系；
  - `flow`：入口→可证主干→条件/失败分支→落点，边上带条件与坐标；
  - `state`：状态/生命周期的状态迁移与触发条件；
  - `tradeoff`：设计取舍与约束的对比图。
- 所有节点、边与断言必须能回溯到 inventory/outline 中的真实符号或源码坐标；无法证明的关系不进入图与正文。

## 3.1 已有积累的复用清单

不推翻这两天落地的能力，按职责并入新方法：

- **语言适配器与事实底座**：`ingest/languages/` 的声明/调用/路径解析、`source_model` 的包角色/单元/依赖画像继续作为唯一事实源；不重新写解析器。
- **机制抽取与分支感知**：`mechanism_dossier` 的路径聚类、最长链、落点、不变量/失败与完整摘录保留，新增的只是把它们整理成 `NarrativePlan`/`DiagramSpec`；`call_plan` 已能把可证主干与条件/失败分支分开，直接作为流程图的分支依据。
- **优先级与确定性文案**：`reference_brief` 的机制/数据/路径优先级、`design_fallbacks` 的确定性回退、`chapter_body` 的章节装配与 `_prose_dedupe` 去重继续使用，改造点从「拼事实清单」转为「按叙事顺序消费计划模型」。
- **图与版式基础**：`architecture.py` 的框/箭头/换行/宽度预算与 `diagram_assets`/`figureblocks` 围栏身份、`figure_facts`/`captions`/`diagrams` 校验、`diagram-upgrade` 的 SVG 出口保留；`architecture.py` 新增按 `DiagramSpec` 渲染，不另起一套绘图管线。
- **配置、模板、基线基础设施**：`_config` 默认/书级覆盖、`template_sync`、`scaffold`、`_defaults/{style,templates,config-schema}`、`baselines/` 与 `audit/*` 门禁沿用；新键与基线模板用现有登记/同步/校验机制落地。
- **质量与证据门禁**：`book_quality` 的叙述/结构/重复/形态读数、`source_refs`/`book_consistency`/`content_contract`/`book_score` 与基准报告保留并扩展表达类判据，不替换现有门禁。

## 4. 与工具链的融合

| 层 | 落点 | 职责 |
| --- | --- | --- |
| 抽取 | `src/python/ingest/mechanism_dossier.py` 及新 `ingest/narrative_plan.py` | 从路径、分支感知调用、类型/字段、不变量/失败构造 `MechanismPlan` 与 `DiagramSpec` |
| 规划 | `src/python/ingest/chapter_plan.py`、`reference_brief.py` | 用机制/领域生成简短章标题与小节标题；按「位置→机制→状态/流程→边界/取舍→证据」排节 |
| 渲染 | `src/python/ingest/narrative_figures.py`、`architecture.py` 与章节组装 | `narrative_figures.py` 按 `DiagramSpec` 渲染分层/结构/流程图（ASCII 先行，保留 SVG 渲染接口），`architecture.py` 提供图元与 `Figure` 契约；`chapter_body` 按叙事顺序组装并使坐标降为证据 |
| 门禁 | `src/python/audit/book_quality.py`、`audit/content_contract.py` 等 | 增加图类型覆盖、图题结论化、标题长度/句式、坐标清单占比与图/叙事比例读数；缺图或只有名字框的章判红 |
| 生成 | `lib/_llm_contract.py`、提示词/长文任务 | 给模型喂 `NarrativePlan` 与图证据，约束「解释机制、不得背坐标表、不得复述图内清单」 |

## 5. 配置、模板与基线模板

- **`meta/book.toml`**：章节标题允许来自规划生成或人工覆写（主题短语），不再自动拼长串；新增的书级表达选项只声明主题/覆盖，不写代码特判。
- **`meta/config/style.json`**（树级 `data/config/style.json` 与打包默认同步）：新增表达门禁键——`min_diagrams_per_chapter`、`max_coordinates_per_prose_section`、`max_title_chars`、`require_diagram_kinds`（如 `layers,flow`），以及坐标表格比例/模板句禁用清单；默认值为初始门槛，书可在 `book.toml [quality]` 覆写。
- **`meta/templates/templates.toml`**（树级与打包默认同步）：标题模板按角色给出短主题句；图题模板按 `DiagramSpec.kind` 给出结论式句式；章节过渡句按「位置/机制/边界/证据」分工，删掉「展示…」与长拼接标题模板。
- **`baselines/` 模板**：在 `src/python/lib/_defaults/baselines/` 增加叙事基线模板（章标题/小节骨架/图类型清单/证据密度），`core/scaffold.py` 新建书时复制；`baselines.json` 记录本书允许的图类型与最小覆盖，换书只改配置/基线，不改工具链。
- **`config-schema.json`、`docs/manuals/how-to-config.md`、`folder.md`**：随新键同批登记。

## 6. 验收思路

1. **内部先过关**：先只做 Commit 单章样张，必须包含分层图、状态/结构图、端到端流程图三张真实图；图题与正文都能脱离源码坐标读懂机制；标题短而明确。
2. **门禁先量表达**：快层增加「图类型是否齐全、图题是否结论式、标题是否超长/拼接、正文是否坐标堆砌、图内节点是否只含名字」等可枚举判据，确保不是再用结构读数充当质量。
3. **没有内部通过不花模型钱**：单章样张按参照表达自查（换读者视角：只看图与标题能否说出系统骨架与 Commit 路径）通过后，才铺整本；LLM 复跑与盲评节点继续暂停，直到样张达标。
