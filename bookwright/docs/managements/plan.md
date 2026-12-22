# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 142`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-141，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 19 项：P1 11 项（**plan-128**、**plan-135**、**plan-141**、**plan-99**、**plan-100**、**plan-101**、**plan-102**、**plan-118**、**plan-12**、**plan-121**、**plan-124**）、P2 1 项（**plan-120**）、P3 2 项（**plan-92**、**plan-93**）、P4 5 项（**plan-4**、**plan-6**、**plan-88** Kotlin、**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，已决定保持 `ascii`：当前生图丢细节、ascii 保留的信息更全，故两项不排期）
单项的范围、验收与事实位只在本文维护；系统怎么搭见 `technical.md`，怎么验证见
`testplan.md`。

**陌生源码成书链路**：`plan-118` 提供统一基准协议、固定语料与确定性/代理读数（尺子）；`plan-128` 以参照标定定义机制优先成书方法并承接最终两次付费 LLM 复跑与双盲验收；`plan-135` 修盲评暴露的机制/图示/可读性/一致性缺陷并维护质量门禁；`plan-141` 是付费复跑前的离线闸门（契约/回放/真实语料/长文/模板），只把用户确认后的候选放行给 `plan-128`/`plan-135` 付费与盲评。四者不重复验收：118 定标尺，128 定方法与终验，135 修缺陷，141 把付费前离线关。

---

**状态词只有四个**：`待办`（P1–P4，按时机分档）、`进行中`（已有一部分落地，余下仍开放）、
`已完成`（当前版本，已完成内容可随时迁入当前版本目录）、`归档`（`docs/archive/` 下的历史计划）。一项完成后从待办表删除、
进「已完成」；已完成的行**随时**可迁入当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时再把剩下的整段
快照一并迁出——不写「已解决」「已处理」「待归档」等同义词。`已完成` 表按完成先后**追加到表尾**，不重排、不在表中间插行——
行序就是完成时间的记录，归档按原序搬移。`进行中` 有义务：
状态行各用一句说清**已落地的是什么**与**仍开的是什么**，两句缺一句就等于没标状态。

## 当前迭代待办

### P1 — 当前待办（立即执行）

#### `plan-128` 参照标定的机制优先成书方法重置
**状态**：进行中（已落地：`reference_brief` 机制优先目标与章节骨架、叙事在前/表图在后排版、模板与配置登记、确定性五语料基线与 `book_quality` 快层读数；打包模板版本升至 9（补齐 `proxy.*`、4 项 `quality.*` 与 `baselines/source_coverage.json` 版本号契约），库内已跟踪书 `books/h2-source-code-analysis` 经 `template_sync` 迁至模板版本 9（`--check` 为 `up_to_date: true`、`book_proxy` 不再缺 `[proxy]`）；复用 `plan-135` BoltDB 确定性验证结果（`book_score` 100.0/100、覆盖 100.0%、11/11 门禁、质量 `problems` 0；`narrative_ratio` 0.526，6 章均 ≥0.45）；首轮 BoltDB 付费复跑已执行但未通过（`exit=1`、11/12、`book_consistency` 2 处无主语残句、`rejected=8`；`rf-439/440/441` 已修契约/共享规则与提示词护栏）；后续 BoltDB 受控付费复跑 `paid-corpus-r1` 已达 `outcome ok`/12/12/代分 98.7/`book_score` 100/质量 `problems=[]`/长文 0 errors，但 `llm.rejected=2` 使 `paid_gate --round 2` 仍拒绝；已导出真实语料 78 接受/2 拒绝；仍开：先处理 2 条契约拒收并完成全链路离线回放与 `plan-118` 基准复核，再完成第二次付费复跑与两名独立盲评 ≥80。）

**现状**：机制优先目标由 `reference_brief` 派生，章内叙事小节先于支撑附录，图与表作为证据跟随解释；`book_quality`/`book_benchmark` 采集叙述、结构、图、重复与机制覆盖读数。

**动作**：按 `docs/plan/reference-method/plan.md` 完成参照目标与快层收敛（plan-131 已完成；plan-132 已完成并归档至 `docs/archive/v0.10/rerun-prereq/`）；执行两次 LLM 复跑与两名独立盲评，吸收 plan-119/125/126/127/129 的剩余验收，并在 LLM 复跑中复核生成契约误拒。

**验收**：快层测试、配置、文档与计划门禁绿；确定性主要读数可复跑（需本地工作区语料，干净检出需自备对应语料）；评审节点两次 LLM 复跑 `book_score` 100、门禁 12/12、覆盖 100%，生成契约误拒已在 LLM 复跑中复核，两名独立盲评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3。

**前置**：无（`plan-132` 已完成、plan-131 已完成），进入最终 LLM 复跑/盲评。

**事实位**：`docs/plan/reference-method/`。


#### `plan-135` 盲评缺口整改：机制深度、图示与自洽性
**状态**：进行中（已落地：`plan-136/137/138/139`、离线 QA 阻塞修复、`test_audit_book_consistency` 5 个失败修复、WP-6 核心收口与通用可读性短句重构（`rf-437`/`rf-438` 均已关闭）——BoltDB（Go）`paid_gate --round 1` 为 `allowed: true` / **99.9/100**（`readability` `4.94`、`avg_sentence_chars` `28.5`、`read_violations` `0`、整体 `narrative_ratio` `0.495`、`mechanism_depth_percent` `100.0%`、`boilerplate` `5.00`、`exercises` 默认 floor `18`）；跨仓 SDS（C）`book_score` `100.0`、覆盖 `100.0%`、`readability` `4.22 → 4.67`、`avg_sentence_chars` `34.6 → 30.8`、整体 `narrative_ratio` `0.449 → 0.456`（`ready: true`）；已再落地：`ingest/design_excerpts.py`（16 行摘录起始区间封顶，BoltDB 全 6 章 `narrative_ratio ≥0.45`：`ch-1` 0.477、`ch-6` 0.469、整体 0.526；SDS 整体 0.463、`ch-1` 0.421）与 `core/actions_dispatch.py`（`design_sections.py` `1020→941`、`core/actions.py` `1005→986`）；仍开：SDS `ch-1` 等极少单章叙事比、`file_length` 已清零（0 个超限源码/测试文件、0 个超长函数棘轮告警），`test_audit_check_architecture` 86/86 OK，首轮 BoltDB 付费复跑已执行但未通过（`exit=1`、11/12、`book_consistency` 2 处无主语残句，LLM 80 次/249,006 token/¥3.1903、`rejected=8`），已按 `rf-439/440/441` 落地共享句级规则、付费失败回放与 `lead/summary` 提示词护栏；后续 BoltDB 受控付费复跑 `paid-corpus-r1` 已 12/12 通过（`book_score` 100、质量 `problems=[]`、长文 0 errors、代分 98.7），但 `llm.rejected=2` 仍令 `paid_gate --round 2` 拒绝；已导出真实语料 78 接受/2 拒绝（`rf-448` 有语料）；仍开：校准 2 条拒收、SDS `ch-1` 单章叙事比与最终双盲评验收。）

**现状**：既有 QA 修复（`api_sections` 索引 id、`book_claims` 真实单元名、`_prose_format` 题干行、`content_depth` 限定名、一致性夹具 `generated` 标记）已落地；BoltDB 重建样张在代理基线上 6/6 门禁、总分 94.7/100，architecture/diagrams/traceability/boilerplate 满分，但 readability 3.81/5（约 4 条 `READ_CODES` 违规）、逐章 `narrative_ratio` 0.397<0.45（ch-6 0.307、ch-1 0.341、ch-2 0.422、ch-3 0.443）、`mechanism_depth_percent` 90.0%，且 6 章 24 题与默认 `exercises_min_total=50` 冲突、工具链 `file_length` 仍红（8 文件/12 函数）。

**动作**：按 `docs/plan/blind-review-remediation/plan.md` 的 WP-1～WP-6 执行：完成既有图示/机制叙事/呈现/门禁整改后，在 WP-6 以 BoltDB 重建样张（TUI `5-5`/`1-1`/`1-2` 重建）收口盲审前离线质量——枚举并清零 `READ_CODES`（rf-437）、重排支撑表/源码围栏与机制叙事使逐章 `narrative_ratio` ≥0.45、机制深度补到 100%、修正小书习题 floor（rf-438）、拆分 `file_length` 超限并两次重建复核；所有整改只落 `src/python/` 工具链代码或 `src/python/lib/_defaults/` 配置/风格/模板/基线种子（不得手改 BoltDB 书配置）；先过离线门禁与代理分，再按付费闸门执行两次 LLM 复跑与两名双盲评。

**验收**：整改均在工具链或打包模板文件、BoltDB 书无专属配置补丁；重建后的 BoltDB 样张 `READ_CODES` 违规 0、逐章与整体 `narrative_ratio` ≥0.45、`mechanism_depth_percent` 100%（或 ≥95% 且有缺口清单）、离线代理与可读性高于所依据的基线、`audit_exercises` 默认通过、`file_length` 清零、两次重建读数一致；随后两次 LLM 复跑保持 `book_score` 100、覆盖 100%、门禁 12/12、长文 0 errors，两名独立盲评均 ≥80 且无维度 <2、架构/覆盖/样板 ≥3；新增判据与回归测试全绿。

**前置**：无（`plan-128` 已完成两次 LLM 复跑与盲评）；与 `rf-435` 同批关闭。

**事实位**：`docs/plan/blind-review-remediation/`、`rf-437`、`rf-438`。


#### `plan-141` 付费复跑前离线仿真与契约闭环
**状态**：进行中（已落地：`llm_replay_sim` 空语料拒绝/回放调用校验回归、r2 拒收样本扩充回放夹具；`lib/_llm_replay.py` 与 `_defaults/llm_replay.json` 纳入 `paid_gate.py` 硬门槛，`_llm_contract.record` 保存接受/拒绝原文，`_llm.py` 支持 replay provider 与 `audit/llm_corpus.py` 语料导出；`rf-444/445/446/447` 已修复；已落地：`paid-corpus-r1` 成功导出真实语料 78 接受/2 拒绝（`rf-448` 语料已取得）；已校准 2 条 LLM 契约拒收（`Cursor.seek` 未在摘录、`s.X, other.X` 占位符：语言包补护栏并加入回放夹具）；`paid-calib-r1b` 仍 11/12（唯一失败为 `，是` 切句产生的无主语残句，已修 `rf-449`；`rejected_drafts=0`、review 丢弃 3 已从 draft 拒收口径分离）；仍开：下一次真实运行复核 `rejected_drafts=0` 与全链路 replay 两次离线仿真（本项为 `plan-128/135` 付费前硬前置，不替代盲评终验）。）

**现状**：离线确定性代理不经过 LLM 草稿/长文路径，付费复跑曾暴露契约漏拦与长文拒收 error；现已有离线回放硬闸门、原始响应留存与语料导出，但 mock/replay 不能模拟真实模型质量与随机拒收。

**动作**：按 `docs/plan/offline-paid-replay/plan.md` 执行：继续积累真实响应语料（`rf-448`），用 `audit/llm_corpus.py` 导出并以 replay provider 跑 BoltDB `analyze-llm → longform_rounds → 全门禁` 两次离线仿真；离线一致通过并经用户确认后才允许付费复跑。

**验收**：`rf-444/445/446/447` 闭合、`rf-448` 有真实语料与缺口清单；全链路仿真两次一致通过 `12/12`、`rejected=0`、`longform errors=0`、`book_consistency=0`、`quality problems=0`；未经确认不启动付费。

**前置**：无。

**事实位**：`docs/plan/offline-paid-replay/`、`rf-444`、`rf-445`、`rf-446`、`rf-447`、`rf-448`。

#### `plan-99` 工具链基础门禁与 CI 稳定性修复
**状态**：进行中（已落地：`doc_drift` 忽略与 `data/tmp` 路径判定、慢档 `test_timeout_s` 与 Python 3.11 覆盖率基线、`--book` 导入前解析、无源树摘要降级、新建书校验/回滚与模板、纯工具链变更 `gates` 走 toolchain 类别、`check_runner` 行数治理、`requirement_trace` 判据行、`file_length` 清零与架构单测修复；最近 CI 版本门禁失败因 `llm_replay_sim` 硬编码软件名已修并补 `arch_wiring`/`script_contract` 回归；仍开：本地两书完整 p0/p1/p2 与新 GitHub CI 最终确认。）

**现状**：门禁修复与测试基线已落地；p0 与两书内容门禁通过，`file_length`、架构/文档/脚本契约/版本门禁在当前工作树清零；最新 CI 的 `versions` 失败（`llm_replay_sim.py` 拼写软件名）已修，待新 CI 复核。

**动作**：持续跑两书容器下完整 p0/p1/p2 与 GitHub CI，清残余乱序/flaky 用例；清除工具链代码/配置中违反架构约束与依赖具体书/源码仓的定义；补测试覆盖新增分支。

**验收**：本地两书与 CI 单书环境全部门禁稳定通过；架构/文档/覆盖率/文件长度无红；无新增技术债与硬编码书籍/源码仓库。

**前置**：无

**事实位**：`docs/plan/toolchain-baseline/`。


#### `plan-100` Java 解析保障与共享词法基座
**状态**：进行中（已落地：Java 黄金锁 `java-rules`/`java-edge`、真实 H2 树 digest 对账、共享 `_syntax.py` 词法扫描/规则注释/不变量行，Java 接入共享不变量词表与规则判定；Go/Kotlin/Python/Rust/C 复用底座；仍开：继续把 Java 的文档块与失败原因抽取沉淀为可配置底座并补真实树/边界回归。）

**现状**：共享 `_syntax.py` 词法扫描/规则注释/不变量行已落地，Java 已接入共享不变量词表与规则判定，其余语言复用同一底座。

**动作**：把 Java 的文档块/失败原因抽取能力沉淀为可配置底座，补 Java 真实树与边界回归；调用模型/能力矩阵在 `plan-91`～`plan-93` 收口。

**验收**：Java 输出对真实树与黄金锁稳定，共享底座单测通过，其他语言可切换适配器且无语言硬编码。

**前置**：无

**事实位**：`docs/plan/java-foundation/`。


#### `plan-101` 启动器与渠道使用习惯兼容
**状态**：进行中（已落地：Windows/Linux 缺 `.venv` 时首次自动 bootstrap 并回退系统 Python、PowerShell 包装 ASCII 测试；多书选择核心接入 TUI/CLI/Web；仍开：核对其余包装回退规则、补 Windows 启动冒烟与脚本契约测试，确保单书命令零变化。）

**现状**：`scripts/_python.ps1` 在 `.venv` 不可用时回退 PATH 的 `python`；核心 `core/book_choice.py` 支撑多书渠道呈现，单书保持直启。

**动作**：核对 `launch`/`bookctl`/`check` 的 `.sh`/`.ps1` 回退与转发规则；补 Windows 启动冒烟与脚本契约测试；复核文档说明。

**验收**：单书 checkout 原命令无需改参数可直接启动；缺 venv 有解释器即可运行并提示；多书只在需要选择时提示，无 traceback。

**前置**：无

**事实位**：`docs/plan/launcher-compat/`。


#### `plan-102` 工具链文档：松耦合约束与架构说明
**状态**：进行中（已落地：`requirements.md` 增补 `IR-15`～`IR-18` 与 `NFR-13`，`technical.md` 补充工具链边界/松耦合/多书选择/渠道流转四幅 ASCII 图与设计描述，`testplan.md` 补齐判据行；仍开：全量管理/用户文档逐页复核与遗留旧术语清点。）

**现状**：松耦合需求与技术设计已入 `requirements.md`、`technical.md`、`testplan.md`；ASCII 架构/流程图作为辅助说明加入技术文档。

**动作**：继续逐页核对管理文档与用户手册同当前实现一致，发现漂移即更新并跑 `doc_drift`/`requirement_trace`/`doc_registry`。

**验收**：所有管理文档与用户手册无过期路径/命令/行为描述；每条需求都有判据行；文档门禁绿。

**前置**：无

**事实位**：`docs/plan/doc-architecture/`。


#### `plan-118` 陌生仓库成书质量基准与迭代打磨
**状态**：进行中（已落地：通用基准 `core/book_benchmark.py`、语料口径、人工评分表、多语言确定性基准报告与 `book_quality`/`book_score`/`source_coverage` 读数；`plan-131` 的机制事实/读者失败读数并入本协议。仍开：按最新固定语料维护基线报告与对比；本项只产出尺子与读数，最终 LLM/盲评验收归 plan-128，付费前离线回放闸门归 plan-141。）

**现状**：评估协议、固定语料、确定性/LLM 报告采集与评分量表已建立；报告采集结构、质量、覆盖、机制事实与耗时数据，供生成改造前后对比。

**动作**：维护 `docs/plan/quality-benchmark/plan.md` 的协议与语料基线；接收 `plan-131` 的机制事实/读者失败读数；按同一快照与门禁集重跑确定性基准并更新报告。

**验收**：评估协议与评分表可复跑、语料只落 `data/tmp/`；多语言报告可对比且重复实验读数稳定；机制事实/读者失败读数进入基准报告。

**前置**：无。

**事实位**：`docs/plan/quality-benchmark/`。


#### `plan-12` C 语言源码解析（源码树 → 书）
**状态**：进行中（已落地：`ingest/languages/c.py` 按目录切包、引号 `#include` 依赖、头文件声明与非 `static` `.c` 顶层函数导出面、声明跨度单元行数、首部注释摘要、`static` 私有函数与黄金锁/夹具；真实 C 树 `data/tmp/c` 确定性基准覆盖 100%/`book_score` 100/门禁 10/10；仍开：C `calls` 抽取（归 plan-91）、单文件内单元跨章分章、私有类型正文展示、空包 `—` 占位行与预处理/宏边界。）

**现状**：分析器与登记已具备（按目录切包、头文件声明与非 `static` `.c` 顶层函数定义即 public、`static` 函数私有、引号 `#include` 解析、单元行数为声明跨度、文件摘要只取首部注释；清单/大纲与 failures/invariants 可用，calls 留空）；真实 C 树基准与回归测试通过。

**动作**：在真实 C 树上继续补齐剩余缺口：扩展头文件原型与 `.c` 定义覆盖边界；推进调用边模型（plan-91）；评估单文件内单元分章与空文件包过滤对通用章节规划的影响；补齐预处理/宏边界夹具后更新黄金锁。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每个包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验。

**前置**：本地 C 验证树 `data/tmp/c`（不入库）；C 语言包已具备。

**事实位**：`docs/plan/c-language/`；分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。


#### `plan-121` 工具链自身语料自审缺陷整改
**状态**：进行中（已落地：连通分量预算拆分与多包 ≥2 章保障、`source_names` 自引用/`src` 前缀豁免与绝对/克隆根解析、测试过滤按路径段、Unit API 截断解除并校验计数、`__future__` 与根/同包模块依赖解析、Python 类/成员引用索引、`excerpt` 换行修复、自书 `book_consistency` 三个工具链缺陷修复、`content_depth.owner_map` 与 `_prereq.owners_from` 同源、`rf-436` 摘要括号截断修复；自书确定性基准复跑 `book_consistency` violations=0；仍开：双次自书基准复核与全量离线门禁收口。）

**现状**：以 bookwright `src/python` 为语料时暴露：全包经 lib/root 连通塌缩为单章导致 crossrefs 失败；`check_architecture` 源名取 `src` 误报 `src_*`；`test_report.py`/`audit/test_redundancy.py` 被文件名误判测试；Unit api 24 条截断；`__future__`/root 外部依赖；Python 符号引用未校验。

**动作**：修复连通分量按章节预算/子聚类拆分并补多包 ≥2 章保障；修正 `source_names` 自引用豁免；单元测试过滤以路径段为准；解除/提高 API 截断并校验数量；过滤 `__future__`、修正 root 包依赖与标签；补 Python 类/成员引用索引；补测试与基准复跑。

**验收**：工具链自身语料两次确定性基准 metrics 一致、≥2 章且 crossrefs 通过；`book_consistency` 检查通过；覆盖/得分/质量缺口完整记录；`check_architecture` 在自书下不误报；相关单测与门禁绿。

**前置**：无

**事实位**：`docs/plan/self-corpus-fixes/`。


#### `plan-124` 多语言适配器边界补齐
**状态**：进行中（已落地：Rust 路径/关联/模块调用与后置 turbofish/嵌套泛型参数及再导出/空包边界、Java 嵌套/抽象方法/Builder/文本块 assert 掩码/注解与限定字段及 `this.field.method()` 接收者、C 跨行调用与宏/测试与非生产头文件隔离/私有类型/空文件包边界、Python 条件/嵌套导入与包前缀解析；聚焦单测通过；仍开：真实语料基准尚未重跑，Rust 实例方法/裸函数调用、Java 静态工厂链式推断、C 单文件分章/空包占位/私有类型正文等产品限制已记入事实位）。

**现状**：Rust 提取路径限定关联调用、模块限定函数与 turbofish（含后置 turbofish 与嵌套泛型参数），不提取实例方法与裸函数调用；Java 覆盖嵌套/抽象方法、Builder 接收者、文本块 assert 排除与字段接收者（含注解/限定字段、`this.field.method()`），不做构造器/静态工厂链式推断；C 覆盖调用边、测试/非生产头文件隔离与私有类型可见性，单文件分章与占位等属呈现层限制；Python 覆盖条件/嵌套导入与包前缀解析；真实语料基准在适配器边界修复后尚未重跑。

**动作**：按语言适配器逐项补调用边、声明解析、包/模块归属、可见性与边界测试，更新黄金夹具与真实语料基准；保持语言无关公共模型。

**验收**：各语言真实语料基准覆盖率/门禁/质量稳定，适配器边界测试与 golden 更新；已知缺口清单逐项关闭或记录为明确产品限制。

**前置**：无

**事实位**：`docs/plan/adapter-boundaries/`。


### P2 — 下一阶段就绪（条件满足即开工）

#### `plan-120` SkyWalking 大型 Java 语料复验
**状态**：待办。

**现状**：`data/tmp/skywalking` 已登记 plan-118 压力语料与探测读数（64 章、35,400 非空行、覆盖 100%、`book_score` 100），但探测报告早于 source_refs 成员声明修复，仍缺修复后完整复跑与质量复核。

**动作**：按确定性协议对 SkyWalking 跑两次独立基准，确认 source_refs/其他门禁、覆盖率、得分、耗时/内存、64 章内容体积与质量读数；记录报告与缺口。

**验收**：两次 metrics 一致、门禁全过、无超时/崩溃、覆盖 100%、source_refs 引用零缺失/偏移/歧义（或说明合法基线）、报告与缺口写入 quality-benchmark plan。

**前置**：无

**事实位**：`docs/plan/skywalking-validation/`。


### P3 — 预期实施，有空时安排

#### `plan-92` 通用文档块与事实语义契约
**状态**：待办。

**现状**：文档摘要、failures 的 mode/reason、invariants 的 kind 在各适配器各自实现，语义与截断规则不统一。

**动作**：把文档块提取形状、failure/invariant 行字段与截断规则抽象进共享底座；各语言只提供本语言语法规则。

**验收**：所有语言事实行满足统一 schema；文档摘要缺失/存在各有黄金夹具；共享底座有独立单测。

**前置**：无

**事实位**：`docs/plan/fact-contract/`。


#### `plan-93` 多语言适配器能力矩阵与注册表治理
**状态**：待办。

**现状**：各适配器能力参差（包/可见性/依赖/失败/不变量/调用/文档），没有按语言的可见能力矩阵。

**动作**：登记每语言能力矩阵并在测试按矩阵断言；注册表继续作为唯一语言入口，digest/文档/测试不出现语言特判。

**验收**：能力矩阵与实测一致，新增语言只改配置与适配器即可被测试发现并纳入断言；架构门禁不出现语言硬编码。

**前置**：无

**事实位**：`docs/plan/adapter-matrix/`。


### P4 — 先决门槛未过，暂缓

#### `plan-4` 语言包扩展（第二语种）
**状态**：待办。

**现状**：先决门槛未过：第二语种的手稿尚不存在，换掉语言包后没有真实语种的正文可验证「双语等价性」；`data/language/` 目前只有 `zh.json`。图号标签与分隔符已由语言包 `figures` 段提供，其余取词仍在脚本里。

**动作**：按 `docs/plan/language-pack/` 分阶段推进（判据取值改造 → schema 冻结 → 第二语种包与骨架 → 双语等价性判据 → 产物与交付）：先把取词从脚本挪进语言包且中文版行为零变化，再上第二语种。

**验收**：第二语种可构建；章节数与图号与中文版逐一对应；`structure.py` 绿；判据脚本里不出现语种字面量，缺字段回退可见且有断言。

**前置**：第二语种的源码树与读者需求

**事实位**：`docs/plan/language-pack/`；语言资源在 `data/language/`；读取入口见 `technical.md` §3.3。

#### `plan-6` 图示升级（ASCII → 结构化图）
**状态**：待办。

**现状**：判据已齐（`diagrams.py` 计图片型图源、PDF 侧认矢量、EPUB 侧 `IMAGES` 判据＝图片资源数 == 合并稿图片引用数）；`ch7` 四张试点图已以资产形态入书，三个出口与 `diagrams.py`、`figures.py` 全绿。未决两条：载体（SVG／位图／布局引擎自绘）与随之而来的验证方式（`verify_pdf` 只认文字层与字体）没定。确定性生成仍走 ASCII，受 `ascii_max_cols` 与 `diagrams.py` 约束。**决策**：`diagram_form` 保持 `ascii`，因为重画/生图会丢失字段、方法与旁注信息。

**动作**：按 `docs/plan/diagram-upgrade/` 分阶段推进（门禁判据先行 → HTML → PDF → EPUB → 试点），先定载体与画法两条，再定下一批范围。

**验收**：换图后 `diagrams.py`、`figures.py`、`verify_pdf.py`、`verify_epub.py` 均绿且每条新判据都有能红的用例；图号引用不变；`make.py check` 与 `deliver` 全绿。

**前置**：重返条件：结构化渲染在抽检章上 `text_coverage ≥ 0.98` 且不丢字段／方法／旁注

**事实位**：`docs/plan/diagram-upgrade/`；图注体例与图号规则在 `../manuals/how-to-write.md` §14，图号唯一与连续由 `audit/structure.py` 判定、图注词表与长度由 `audit/captions.py` 判定。

#### `plan-88` Kotlin 语言真实源码树验收
**状态**：待办。

**现状**：分析器与登记已具备（`ingest/languages/kotlin.py`，后缀 `.kt`，已提取 throw failures、assert/注释 invariants 与跨类 calls），但只有 `src/test/fixtures/mini-kotlin` 夹具与黄金锁，未在真实 Kotlin 项目树上跑过 `digest.py → outline.py → chapters.py`。

**动作**：取一棵结构清晰的 Kotlin 工程，把 `base.json [sources]` 指向它，跑 `digest.py → outline.py → chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每包有章归属；手稿里至少 20 处 `.kt:` 坐标通过核验。

**前置**：Kotlin 源码树接入

**事实位**：`docs/plan/kotlin-language/`；分析器 `ingest/languages/kotlin.py`，夹具 `src/test/fixtures/mini-kotlin`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

#### `plan-43` 图的版式、线条与字体：按印刷技术书重做
**算力**：中——只改 `lib/svgfigures.py` 的排版（字体栈、按字数换行、框宽自适应、字重），不动手稿；代价是逐张位图目视核对。
**状态**：待办。

**现状**：可读性底线已达标（近黑文字、灰色 1.2px 框线、单一强调色、`--contrast` 门禁）；与已出版技术书的插图规范仍差在标签：等宽字体、长标签截断到 46 字符、框宽固定、无换行与字重区分。**本书 `diagram_form = ascii`，交付链路不读 SVG**：本项改完读者看不到变化。

**动作**：标签改无衬线字体栈（`DejaVu Sans` + `Droid Sans Fallback`／`Noto Sans CJK SC`，生成时 `fc-match` 探测并回落报告）；按字数换行、框宽自适应、留白 8px、行距 1.4；父节点加粗、仅主路径用强调色；等宽字体只留给 ASCII 派生图。

**验收**：结构图标签为无衬线字体栈、不截断（46 字符上限取消，按字数换行）、字号 ≥11pt——三条都能从生成的 SVG 直接读（字体族、标签全文、`font-size`）；`--contrast` 绿；逐页位图比对显示层级可辨；矢量逐字图列对齐不变。

**前置**：**`diagram_form` 是否切到 `image`**——已决定不切，保持 `ascii`（生图丢细节，ascii 保留的信息更全）；本项不排期。若将来重议，切形态的顺序：`plan-50` 引用外移 → 整批 `--regenerate` → 本项（版式）→ 重记 `figure-assets` 基线。

**事实位**：`docs/plan/figure-design/`。

#### `plan-50` 把 360 行隐藏图片引用与资产移出手稿
**算力**：中——改的是图的装配链路（引用行与 ASCII 备选分离、构建期注入）＋ manifest 一致性；359 行引用要一次性搬动，牵动 `diagram_assets`／`_mdfigures` 与切换验证。
**状态**：待办。

**现状**：手稿里有 **359 行** `![…](assets/diagrams/…)`（约 28 KB）与 3.2 MB 资产，是为「一行切换」留的。ascii 形态下合并稿里的图片行是 0，读者看不到它们；代价在维护面：每次图号重排或图注改名都要连带改这些行，密度类读数还带 0.8% 的噪声。

**动作**：把图片引用与 ascii 备选体分文件存放（或构建期由 manifest 注入），手稿只留 ascii 围栏；切换形态仍是一行配置。

**验收**：手稿中没有渲染期不可见的图片引用行；`diagram_form` 切换仍只需改一行；图号重排不再需要改动手稿里的图片行。

**前置**：**与 `plan-43` 同一个 `diagram_form` 决定**——已决定不切 `image`，保持 `ascii`，本项不排期；若重议则顺序是 `plan-50`（引用外移）→ 整批 `--regenerate` → `plan-43`（版式）。

**事实位**：`docs/plan/hidden-image-refs/design.md`、`manuscript/diagram_assets.py`、`lib/_mdfigures.py`、`books/<书标识>/meta/figure-manifest.json`。

## 已完成

| # | 项 | 验收 |
| --- | --- | --- |
| plan-136 | 图示生成真实性与语义重做 | 已完成（`docs/plan/diagram-truth/`）：分层/类型/方法分图、调用点坐标与分支保真、去假边/自指边/方法混入、标签完整与图注去重；聚焦测试与确定性门禁通过。 |
| plan-137 | 核心机制步骤叙事与覆盖 | 已完成（`docs/plan/mechanism-narrative/`）：机制证据层方法体分析、核心类型入口覆盖与 per-method 链过滤、步骤级机制/深读正文与机制深度门禁；聚焦测试与确定性门禁通过。 |
| plan-138 | 读者视图与模板/呈现清理 | 已完成（`docs/plan/reader-surface/`）：读者视图去内部标记、小结重复/占位符/断句/去重修复、练习与检查项按章差异化；聚焦测试通过。 |
| plan-139 | 一致性门禁与离线代理分闸门 | 已完成（`docs/plan/consistency-gates/`）：计数/图/机制/呈现门禁与回归、离线七维代理分与付费闸门、配置阈值与文件夹登记、长函数拆分；聚焦测试通过。 |
| plan-140 | 源码更新后的手稿同步刷新（1-2/1-1） | 已完成（`docs/plan/source-sync-refresh/`）：`core/source_sync.py` 接入 `analyze-refresh`/`analyze-llm`（跳过 markers 预览），`_source_root` 用 `_config.source_tree("src_main")` 并修 TUI `1-1` 崩溃（`rf-442`）；`folder.md`/`testplan.md` 已登记，BoltDB 样张 `source_sync` 幂等 ok、`figure_facts/content_depth/source_refs` 全通过。 |

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — 0.1
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — 0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — 0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — 0.4
- [`archived_plan.0.5.md`](../archive/v0.5/archived_plan.0.5.md) — 0.5
- [`archived_plan.0.6.md`](../archive/v0.6/archived_plan.0.6.md) — 0.6
- [`archived_plan.0.7.md`](../archive/v0.7/archived_plan.0.7.md) — 0.7
- [`archived_plan.0.8.md`](../archive/v0.8/archived_plan.0.8.md) — 0.8
- [`archived_plan.0.9.md`](../archive/v0.9/archived_plan.0.9.md) — 0.9
- [`archived_plan.0.10.md`](../archive/v0.10/archived_plan.0.10.md) — 0.10
