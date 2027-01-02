# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.10-dev]

- **plan-160 图示与文风定向修复**：结构图把经本类型直接字段转调的调用归并到字段边并补口径图例；系统地图方框协作行补路径条数、跨文件示例路径改用带接收者的调用表达式；短平台文件与调用点对应的声明坐标纳入评审包源码快照；渲染后接入句长规范化与跨节去重；机制深度校验对齐 `min_mechanism_depth_pct` 门禁；延展阅读改为带本章主机制与坐标的章节衔接句。
- **plan-160 监督第八轮管线与契约修复**：系统地图图例补文件总行数/单元实现行数区分、路径条数为调用路径聚合而非依赖边数及双向互调非循环依赖说明；主路径图条件步骤区分原地累加并注入分支体状态写入与“不改变主干顺序”，实参求值补不单独计步与副作用说明；契约拦截多条取舍共用固定“若…”反事实句式，提示词同步条件累加与系统地图口径约束。
- **plan-160 监督第七轮管线与契约修复**：系统地图精简为文件级协作方向图，移除框内单元/入口计数、外部依赖计数与无协作文件说明；主路径图实参求值并入所属步骤行并删除生成器口径句；图注契约拦截系统地图声称单元/入口计数与 fdatasync 条件未写全 NoSync/IgnoreNoSync；提示词补系统地图口径、方法内部调用坐标、次级公开入口与设计取舍源码依据约束。
- **plan-160 监督第六轮管线与契约修复**：章节作者校验补 `summary` 全文事实/全称断言检查与分支时序断言（与主路径图“位于第 a/b 步之间”矛盾即拒），并拦截 data-model 图注声称字段总数；系统地图方框只标文件与方向、路径计数与示例坐标集中到框下明细，其余文件改为说明无跨文件协作路径，外部依赖列全不再截断；渲染练习自动补类型 emoji 与难度星标以恢复延伸思考门禁计数；提示词同步补图注计数、分支时序、总结全称断言与练习回顾交叉引用约束。
- **plan-160 监督第五轮管线与契约修复**：图示区分主干条件步骤/失败分支/panic 出口并明确“离开主干”口径，系统地图补公开单元与公开入口计数口径及调用方向说明；实参注记去掉重复前缀；契约校验拦截“每一步返回错误都回滚”的全称清理断言，并把跨节/练习回顾的重复句阈值收紧到两处；提示词同步条件步骤归属与协作方向约束；同文件辅助方法摘录标记 helper 并在正文缺解释时判红，延伸思考/问题/取舍间重复坐标清单也判红，最新评分为零时焦点维度回退到最佳批次维度避免按字母序误指；提示词补映射键值与复用意图约束。
- **plan-160 监督循环按维度优先修补**：章节进度判定在均值之外纳入各维最小分之和，均值不降而维度改善同样计为提升并重置停滞计数；`defect_digest.json/md` 输出 `focus_dimensions`（最弱三个维度）与 `best_dimensions`，监督 agent 提示改为先修最弱维度再追均值。
- **plan-160 监督第四轮管线与契约修复**：实参注记改为“非独立主干步骤、副作用计入所属步骤”并标包内类型；子系统地图列完整协作明细与省略边；章节计划区分失败/panic/条件分支并关联主干条件；单元摘要改为“公开单元 + 包内类型 + 文件行数”口径；章节作者上下文补同文件辅助方法摘录与坐标归属校验，提示契约增加辅助方法交互、统计口径、字段名与 nil 断言约束。
- **监督首轮管线修复**：主路径分支细分为入口拦截/主干失败/主干条件三类，协作行截断时列出剩余边名称与计数，图注只描述图中实际出现的边并补坐标防重复，章节作者增加坐标归属校验与提示约束。
- **长跑编排迁入 `ops/` 层**：`run_long.py`、`chapter_loop.py`、`chapter_digest.py`、`chapter_supervisor.py` 从 `core/` 迁到 `src/python/ops/`，`core/` 只保留书领域动作；`scripts/*` 薄封装指向新路径，架构层矩阵新增 `ops → {lib,core}`。
- **章节监督 agent-in-the-loop**：新增 `core/chapter_supervisor.py` 与 `scripts/run-chapter-supervisor.sh`：循环 `stalled-score` 后读 `defect_digest`，调用 `pi -p` 按 pipeline/llm/mixed 调查修代码或提示，跑定向测试后再重启下一轮，`--max-cycles` 限制自动修复次数。
- **章节作者可读性提升**：提示契约从“短句为主/逐方法交代”改为自然讲解：每段先问题与铺垫再解释原因与后果，句式长短错落、禁止“读图时先看/先看…再打开坐标/本章主责/本章口径”等指令式模板句与目录式列举，字段/入口清单交给表格，练习要求读者视角问题；编辑风格提示放入语言包 `zh.json prompts.chapter-author`，入口导语/图示导语放入 `templates.toml`（含书级副本），源码入口默认句与路径计数说明改为自然叙述，并在 `how-to-write.md` 固定“叙事与编辑风格”约定；章节作者校验改为检查机制入口/核心方法是否在正文被解释，不再用僵硬的关键词正则把自然叙事稿强退为回退稿。
- **章节循环停滞闸门与缺陷摘要**：`chapter_loop` 新增 `--stall-patience`（默认 5），连续无最佳盲评分提升时写入 `defect_digest.json/md`（最佳样稿、最新读数、按 pipeline/llm/mixed 分类缺陷与恢复命令）并以 `stalled-score` 停机，供 agent 分流修复后从最佳样稿续跑；重启时保留历史最佳分但重新计连续无提升次数，避免修复后仍被旧计数立即拦停。
- **章节生成/审视并行修复**：入口计数统一由 `api_surface` 按单元派生并同步文件汇总；主路径步骤与实参注记按正文行偏移归位，失败分支标注对应主干步骤；单包系统地图为文件方框补充协作关系摘要与选文件依据；提示契约禁止总结/误区/练习重复调用序列，要求每段聚焦单一机制阶段。
- **rf-532 生成器补漏**：主路径图把前导 `_assert/assert` 识别为入口拦截节点；跨文件协作返回总数并在图内标出未列出的边数；结构图跳过显式类型字段接收者（如 `*.TxStats.add`）的自调用边，避免误标类型协作。
- **章节作者校验放宽过严拒收**：句长均值与重复句阈值收紧（仅标出极端与跨三节以上重复）、机制覆盖下限降至 0.5，并排除反事实/代价语境下的“清理断言”误报，避免符合事实契约的模型稿被强退为确定性回退。
- **rf-532 混合渲染缺陷与 LLM 可写槽**：主路径图把入口拦截与主干条件/失败分支分组展示；跨文件路径箭头明确标注示例路径与示例坐标；结构化稿新增 `figure_notes`（图标题/图注/引导句）与 `exercises`（提示/回顾）可写槽并纳入事实校验，去掉「取舍上，」固定前缀，提示词同步要求模型填写。
- **plan-160 缺陷分流与迭代方案收紧**：混合渲染把图标题/条件说明/取舍/误区/练习留给 LLM 写、管线只注入事实与硬约束；缺陷按 LLM 可修/管线必修分流，管线缺陷不再进盲循环；新增人工抽检与有限轮对照要求，并登记 rf-532/rf-533。
- **LLM 路由默认切到 opencode-go 订阅栈**：`llm_provider.json` 的 `default_provider` 与四个场景路由由 `deepseek-main` 改为 `opencode-go / deepseek-v4.1-flash`，与 provider `priority` 保持一致。
- **plan-160 混合作者原型与无人值守章节循环**：新增结构化章节作者契约与上下文（`ingest/chapter_author.py`、`ingest/chapter_author_context.py`）、核心作者工作流（`core/author_chapter.py`）与无人值守批次循环（`core/chapter_loop.py`、`scripts/run-chapter-loop.sh`）；循环在隔离书副本中自动完成写作、门禁、评审包、双盲评与反馈修订，状态/预算落 `--out/status.json`，不改正式手稿；章节渲染拆分为模型叙事与程序生成的图/表/坐标/练习，并扩展 `llm_settings` 章节起草/评审的 token 与超时预算；同步修正模型公开入口计数措辞、条件入口调用归属去重与归档索引去重。
- **plan-154 A2 路径记录/解析/保留三数同源**：新增 `lib/_path_counts.py`，`outline.chapter_path_total`、`book_claims` 路径门禁与 `risk_sections` 调用路径块共用同一统计；H2 章节重新生成后明确区分记录数、可解析数、保留数与未列数，修正 ch9 记录 93 < 保留 161 一类倒挂。
- **plan-154 B1/B2 分支与清理语义**：入口条件句改报真实成立分支动作（含 return/调用/未记录）；错误清理句仅在分支确有 `return <值>` 且记录清理调用时输出，排除无返回值/help 分支。
- **书籍更新时间取手稿/产物本地文件时间**：`book_updated` 取手稿目录与产物目录最新 mtime，不再依赖 git 是否提交；`_last_change` 对工具链等路径在 dirty 时取本地最新 mtime。H2 手稿本地更新或产物重建后封面日期同步为当天。
- **plan-154 D1 整书一致性门禁补齐**：`book_consistency` 新增未替换 `{{...}}` 占位符、空壳二级小节（子标题不算空）、章节内重复渲染表格三类判据与回归。
- **plan-154 盲评缺陷离线修复**：章节/图示统一按完整单元名册计数，文件公开入口改取 api_surface 去重数；受管标记仅匹配 flag/managed 类字段，脏页缓存仅匹配 pages/dirty page 字段，清理句仅保留真实 error-return 且有 cleanup 调用分支；共享依赖节无明细时给出明确说明而非空壳。
- **plan-154 B3 字段职责与注释对比收敛**：类型模型只在字段名/类型/注释确有页缓存语义时输出“脏页缓存”，并让职责文本由声明类型与注释驱动；移除 `design_causal` 中基于猜写的“注释与实际不一致”对比句，只保留有源码依据的注释引用。
- **TUI 源码变化预览改为实时内容身份**：`ingest/digest.py --identity` 用与 digest 相同的文件发现与 hash 计算当前源码树身份，`source_preview` 与已存 `source_digest` 比较，`git pull` 后未重跑 digest 也能在按 1/2 时提示“源码已变化”。
- **plan-154 A1 章节单元事实同源**：新增 `ingest/chapter_facts.py` 作为每章单元/类型/函数/常量名册唯一来源；outline 保留完整 `chapter_units`，序言、类型表、分类计数、导读、数据模型、索引与术语表统一从名册取数与取序；类型表在显示上限外列出剩余单元，消除“某节列 6 个、另一节数 8 个”的静默截断。
- **源码更新日期按源码根路径取 git 记录**：`source_updated()` 的 `git log` 限定到配置的源码目录 `.`，避免把包含工具链的父仓库 HEAD 日期误显示为源码树更新日期。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — 0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — 0.2
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — 0.3
- [`archived_changelog.0.4.md`](../archive/v0.4/archived_changelog.0.4.md) — 0.4
- [`archived_changelog.0.5.md`](../archive/v0.5/archived_changelog.0.5.md) — 0.5
- [`archived_changelog.0.6.md`](../archive/v0.6/archived_changelog.0.6.md) — 0.6
- [`archived_changelog.0.7.md`](../archive/v0.7/archived_changelog.0.7.md) — 0.7
- [`archived_changelog.0.8.md`](../archive/v0.8/archived_changelog.0.8.md) — 0.8
- [`archived_changelog.0.9.md`](../archive/v0.9/archived_changelog.0.9.md) — 0.9
- [`archived_changelog.0.10.md`](../archive/v0.10/archived_changelog.0.10.md) — 0.10
