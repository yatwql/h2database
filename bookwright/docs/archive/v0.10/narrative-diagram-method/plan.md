# 参照表达与机制图示的成书方法重置（plan-130）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：把参照书的表达方式、图例模式与简洁标题迁移为通用生成方法，并从配置、模板、基线三层接入工具链；设计和数据契约见同目录 `design.md`。
>
> **状态：已完成**（已落地：`NarrativePlan`/`DiagramSpec` 抽取与 `narrative_figures.py` 三类图渲染，三图前移到机制总览并同步 `reference_brief` 图归属；短标题/图题/图首模板与 `chapter_title_*`/`diagram_*` 键；`max_title_chars`/`min_diagrams_per_chapter`/`max_coordinates_per_prose_section`/`max_bare_diagrams` 门禁；`baselines/narrative.json` 种子、语言包表达提示与模板版本 8；Commit 单章样张内部检查通过，未启动 LLM 复跑/盲评。）

**现状**：现有生成把包/类型/路径事实直接铺成模板句与坐标表，标题是长串职责拼接，图是名字方框与依赖计数；`reference_brief`/`mechanism_dossier` 能给出机制档案但未形成可读的图与叙事顺序，门禁只量结构与重复读数。

**动作**：复用现有语言适配器、`mechanism_dossier`/`call_plan`、`reference_brief`、`architecture` 图元、配置/模板/基线设施与证据门禁，按 `design.md` 分阶段推进——① 定稿 `NarrativePlan`/`DiagramSpec` 数据契约与配置/模板/基线键；② 新增抽取层，从调用图/分支/字段/约束构造机制计划并派生分层、结构/状态、流程图；③ 改造渲染与章节组装，标题改短主题，图题改结论式，坐标降为证据；④ 同步 `style.json`、`templates.toml`、`config-schema.json`、新书基线模板与文档；⑤ 先出 Commit 单章样张（三张真实图 + 逐跳解释）按内部表达标准过审，再决定铺整本。

**验收**：新建/现有书的确定性单章样张含分层图、结构/状态图、端到端流程图且图题与正文能说明机制；标题为短主题（不拼长串职责）；快层门禁能判出缺图、只有名字的图与坐标堆砌；配置/模板/基线模板可被新建书继承，换书不改工具链代码；相关测试与文档门禁绿。内部样张未通过前不启动 LLM 复跑与盲评。

**前置**：无（参照表达与图例模式只作外部参照，不写进运行时；`plan-129` 的确定性修复已落地，其复跑/盲评节点暂停并被本计划的样张门槛接管）。

**事实位**：`docs/archive/v0.10/narrative-diagram-method/`。
