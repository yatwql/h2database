# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 132`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-131，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 28 项：P1 19 项（**plan-96**、**plan-97**、**plan-98**、**plan-99**、**plan-100**、**plan-101**、**plan-102**、**plan-118**、**plan-12**、**plan-119**、**plan-120**、**plan-121**、**plan-122**、**plan-124**、**plan-125**、**plan-126**、**plan-127**、**plan-128**、**plan-131**）、P2 2 项（**plan-91**、**plan-94**）、P3 2 项（**plan-92**、**plan-93**）、P4 5 项（**plan-4**、**plan-6**、**plan-88** Kotlin、**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，已决定保持 `ascii`：当前生图丢细节、ascii 保留的信息更全，故两项不排期）
单项的范围、验收与事实位只在本文维护；系统怎么搭见 `technical.md`，怎么验证见
`testplan.md`。

---

**状态词只有四个**：`待办`（P1–P4，按时机分档）、`进行中`（已有一部分落地，余下仍开放）、
`已完成`（当前版本，已完成内容可随时迁入当前版本目录）、`归档`（`docs/archive/` 下的历史计划）。一项完成后从待办表删除、
进「已完成」；已完成的行**随时**可迁入当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时再把剩下的整段
快照一并迁出——不写「已解决」「已处理」「待归档」等同义词。`已完成` 表按完成先后**追加到表尾**，不重排、不在表中间插行——
行序就是完成时间的记录，归档按原序搬移。`进行中` 有义务：
状态行各用一句说清**已落地的是什么**与**仍开的是什么**，两句缺一句就等于没标状态。

## 当前迭代待办

### P1 — 当前待办（立即执行）

入选标准：不做就让门禁或文档事实失去意义。

#### `plan-96` 多书核心选择与渠道接入
**状态**：进行中（已落地：书籍发现/选择集中在 `core/book_choice.py`，`.active` 记录默认选择；CLI 无选择列书并提示 `--book`；TUI 选书屏 `app/book_picker.py`；Web 启动绑定书并保留页面书单；`launch.sh`/`bookctl` 回归薄转发；仍开：补齐 Web/CLI/TUI 三渠道切书与多书默认选择的端到端回归；确认 `.active` 失效/损坏时各渠道错误可见而不崩；复核文档与手册一致。）

**现状**：书籍发现/选择集中在 `core/book_choice.py`，`.active` 记录默认选择；CLI 无选择列书并提示 `--book`，TUI 交互启动自绘选书屏，Web 启动绑定书并保留页面书单并写入 `.active`；`launch.sh`/`bookctl` 回归薄转发。

**动作**：补齐 Web/CLI/TUI 三渠道切书与多书默认选择的端到端回归；确认 `.active` 失效/损坏时各渠道退化为列表错误而不崩；复核文档与手册与实现一致。

**验收**：两书容器下：无参数 TUI 可选书进入并写入 `.active`；CLI `--book` 目录名/路径均可；Web 页面可切换两本书且操作互不串书；相关测试与门禁绿。

**前置**：无

**事实位**：`docs/plan/multi-book-core/`。


#### `plan-97` 新建书籍标准结构与源路径
**状态**：进行中（已落地：容器新书落在书库同级 `books/<目录名>/`，标准目录 `meta/manuscript/baselines/state/tmp/cache/dist/srcref` 与完整 `[paths]` 模板；TUI 询问书名/目录名/必填编程语言/源码；克隆来源回填 `src_main` 并以 `git describe` 回退源版本；失败清理半成品；无源树书 UI 摘要降级；仍开：补全新书创建后的端到端验证；复核不同语言选择写入与模板一致性；梳理旧书迁移与清理规则。）

**现状**：容器新书落在书库同级 `books/<目录名>/`，标准目录与完整 `[paths]` 模板已落地；TUI 询问书名/目录名/必填编程语言/源码；克隆来源回填 `src_main` 并显示真实 tag/短哈希与更新日期；失败清理半成品；无源树书 UI 摘要降级。

**动作**：补全新书创建后的端到端验证（创建→克隆→切换→打开 TUI/CLI→analyze/check 初态）；复核不同语言选择写入与模板一致性；梳理旧书迁移与清理规则。

**验收**：新建书目录结构与 `paths` 符合 folder.md 容器标准；克隆/失败路径均有回归；新书可直接被三渠道识别并打开，不产生残留目录。

**前置**：无

**事实位**：`docs/plan/new-book-layout/`。


#### `plan-98` 多书隔离与回归加固
**状态**：进行中（已落地：两书配置隔离、`.active` 选择、夹具按 `.active` 解析与选书屏测试；`file_length` 跳过邻书；架构规则规避 `srcref`/占位章节误判；p0/p1 在本地两书容器通过；仍开：补齐快照/归档/设置/删除等按书隔离回归；验证切书不污染另一书配置与缓存；补 Web/CLI/TUI 切书交互测试与错误提示；跑全量门禁。）

**现状**：两书配置隔离、`.active` 选择、夹具按 `.active` 解析与选书屏测试已落地；`file_length` 跳过邻书、架构规则规避 `srcref`/占位章节误判；p0/p1 在本地两书容器通过。

**动作**：补齐快照/归档/设置/删除等按书隔离回归；验证切书不污染另一书配置与缓存；补 Web/CLI/TUI 切书交互测试与错误提示；跑全量门禁。

**验收**：任意两本书的配置、快照、归档、状态互不读写；切书后当前书变更且旧书数据不变；全量测试与三渠道冒烟通过。

**前置**：无

**事实位**：`docs/plan/multi-book-isolation/`。


#### `plan-99` 工具链基础门禁与 CI 稳定性修复
**状态**：进行中（已落地：`doc_drift` 忽略与 `data/tmp` 路径判定、慢档 `test_timeout_s` 与 Python 3.11 覆盖率基线、`--book` 导入前解析、无源树摘要降级、新建书校验/回滚与模板、纯工具链变更 `gates` 走 toolchain 类别、`check_runner` 行数治理、`requirement_trace` 判据行；仍开：持续跑两书容器下完整 p0/p1/p2 与 GitHub CI，清残余乱序/flaky 用例；清除工具链代码/配置中违反架构约束与依赖具体书/源码仓的定义；补测试覆盖新增分支。）

**现状**：上述门禁修复与测试基线已落地；两书容器下 p0/p1 通过。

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
**状态**：进行中（已落地：通用基准 `core/book_benchmark.py`、语料放置口径与人工评分表 `docs/managements/benchmark-rubric.md`、Go/Java/Python/C/Python retype/Rust/SkyWalking/工具链自身语料确定性基准与多语言适配器修复、真实 provider LLM 受控复跑与 `book_quality`/`book_score`/`source_coverage` 读数进入基准报告；仍开：双盲人工评分与 LLM 两次完整复跑稳定性、超大仓章数/体积人工复核、Python 真实树 2 章/测试污染误报、C/Rust 调用边与单文件分章等缺口。）

**现状**：`core/book_benchmark.py` 对给定书根或源码树执行可选脚手架/重建/模板同步/确定性或 LLM `analyze`，串联现有门禁与阈值读数，采集结构/篇幅/图表计数、覆盖矩阵、评分分项、LLM 用量与长文审稿报告，写出结构化 JSON（退出码 0/1/2）；确定性模式显式 `--no-llm`。语料只落在 `data/tmp/`（不入库），评分维度、0–5 分锚点、权重、阈值与双盲流程见 `benchmark-rubric.md`。当前确定性覆盖：boltdb、C（`data/tmp/c`）、Python retype（`data/tmp/python`）、Rust toydb（`data/tmp/rust`）、gson/commons-lang/caddy/fastapi/django/prometheus 与 H2 脚手架语料、SkyWalking 压力语料、工具链自身 `src/python` 语料。

**动作**：继续按基准协议对缺口语料补齐确定性复核与缺口记录；用独立双盲与两次 LLM 复跑验证生成稳定性；按缺口推进各语言适配器与版面修复。

**验收**：评测协议与评分表可复跑，快照语料只落 `data/tmp/`；多语言中/大型仓各轮实验自动产出 `book_score`/覆盖/门禁/成本报告并可对比；boltdb 与 H2 对照实验有最新读数与缺口清单；重复实验质量读数稳定且回归测试绿。

**前置**：无

**事实位**：`docs/plan/quality-benchmark/`。


#### `plan-12` C 语言源码解析（源码树 → 书）
**状态**：进行中（已落地：`ingest/languages/c.py` 按目录切包、引号 `#include` 依赖、头文件声明与非 `static` `.c` 顶层函数导出面、声明跨度单元行数、首部注释摘要、`static` 私有函数与黄金锁/夹具；真实 C 树 `data/tmp/c` 确定性基准覆盖 100%/`book_score` 100/门禁 10/10；仍开：C `calls` 抽取（归 plan-91）、单文件内单元跨章分章、私有类型正文展示、空包 `—` 占位行与预处理/宏边界。）

**现状**：分析器与登记已具备（按目录切包、头文件声明与非 `static` `.c` 顶层函数定义即 public、`static` 函数私有、引号 `#include` 解析、单元行数为声明跨度、文件摘要只取首部注释；清单/大纲与 failures/invariants 可用，calls 留空）；真实 C 树基准与回归测试通过。

**动作**：在真实 C 树上继续补齐剩余缺口：扩展头文件原型与 `.c` 定义覆盖边界；推进调用边模型（plan-91）；评估单文件内单元分章与空文件包过滤对通用章节规划的影响；补齐预处理/宏边界夹具后更新黄金锁。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每个包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验。

**前置**：本地 C 验证树 `data/tmp/c`（不入库）；C 语言包已具备。

**事实位**：`docs/plan/c-language/`；分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。


#### `plan-119` 人工双盲评分与 LLM 稳定性验收
**状态**：进行中（已落地：评测协议与 `benchmark-rubric.md`；两次同代码完整 `--generate llm` 受控构建读数、质量/可读性读数与匿名盲评包；plan-125～127 整改后的确定性回归与 LLM 复跑及盲评包 `data/tmp/plan127-blind/` 已备；仍开：两名独立盲评者对当前书稿复评 ≥80、双盲总分/维度阈值判定与 LLM 两次复跑稳定性最终验收。）

**现状**：缺少独立双盲人工评分（内部自评 78/100 低于 80 阈值）与第二次同代码完整 LLM 复跑稳定性对照；同名盲评已做三轮，均未达到 80 门槛，缺陷转入 plan-125/126/127；plan-128 之后按机制优先产物重走评审节点。

**动作**：按 `benchmark-rubric.md` 组织两名独立盲评者对当前机制优先书稿评分并记录；用当前工具链再跑一次完整 `--generate llm` 复跑对比分数/费用/时长/门禁与长文接受率；补记读数与失败项。

**验收**：两次同代码 LLM 复跑总分波动 ≤5、无新硬门禁失败、自动长文无需兜底、两位盲评者总分 ≥80 且无维度 <2、架构/覆盖 ≥3、样板 ≥3；记录报告路径与证据。

**前置**：无

**事实位**：`docs/plan/quality-validation/`。


#### `plan-120` SkyWalking 大型 Java 语料复验
**状态**：待办。

**现状**：`data/tmp/skywalking` 已登记 plan-118 压力语料与探测读数（64 章、35,400 非空行、覆盖 100%、`book_score` 100），但探测报告早于 source_refs 成员声明修复，仍缺修复后完整复跑与质量复核。

**动作**：按确定性协议对 SkyWalking 跑两次独立基准，确认 source_refs/其他门禁、覆盖率、得分、耗时/内存、64 章内容体积与质量读数；记录报告与缺口。

**验收**：两次 metrics 一致、门禁全过、无超时/崩溃、覆盖 100%、source_refs 引用零缺失/偏移/歧义（或说明合法基线）、报告与缺口写入 quality-benchmark plan。

**前置**：无

**事实位**：`docs/plan/skywalking-validation/`。


#### `plan-121` 工具链自身语料自审缺陷整改
**状态**：待办。

**现状**：以 bookwright `src/python` 为语料时暴露：全包经 lib/root 连通塌缩为单章导致 crossrefs 失败；`check_architecture` 源名取 `src` 误报 `src_*`；`test_report.py`/`audit/test_redundancy.py` 被文件名误判测试；Unit api 24 条截断；`__future__`/root 外部依赖；Python 符号引用未校验。

**动作**：修复连通分量按章节预算/子聚类拆分并补多包 ≥2 章保障；修正 `source_names` 自引用豁免；单元测试过滤以路径段为准；解除/提高 API 截断并校验数量；过滤 `__future__`、修正 root 包依赖与标签；补 Python 类/成员引用索引；补测试与基准复跑。

**验收**：工具链自身语料两次确定性基准 metrics 一致、≥2 章且 crossrefs/structure 通过、覆盖/得分/质量缺口记录；`check_architecture` 在自书下不误报；相关单测与门禁绿。

**前置**：无

**事实位**：`docs/plan/self-corpus-fixes/`。


#### `plan-122` source_refs 严格判据兼容重实现
**状态**：待办。

**现状**：为保 H2 存量书 p1 通过，source_refs 的根相对路径精确匹配、歧义/成员声明严格判据及新测试被回退；当前提交仍是旧语义，无法稳定报告/阻止新缺陷。

**动作**：在兼容存量书的方案下重实现根相对路径精确解析、`mod.rs`/重复基名处理、`MemberClaim`/`SymbolClaim` 校验、`--json` `ambiguous`/`missing` 字段与可配置失败级别；为 H2 建合法基线或修复过期引用，补新旧测试与基准。

**验收**：新判据单测通过；caddy 重复基名/H2 存量书 gate 行为明确且 p1 绿；SkyWalking/所有语料 source_refs 有效引用无未解释歧义或偏移；报告字段稳定。

**前置**：无

**事实位**：`docs/plan/source-refs-compat/`。


#### `plan-124` 多语言适配器边界补齐
**状态**：待办。

**现状**：Rust 调用提取仅覆盖 `Type::function(`、空包/再导出包边界、Java 嵌套/抽象方法/Builder 与预处理、C 调用边与单文件分章/空文件包私有类型展示、Python 嵌套/条件导入与包前缀等仍有缺口。

**动作**：按语言适配器逐项补调用边、声明解析、包/模块归属、可见性与边界测试，更新黄金夹具与真实语料基准；保持语言无关公共模型。

**验收**：各语言真实语料基准覆盖率/门禁/质量稳定，适配器边界测试与 golden 更新；已知缺口清单逐项关闭或记录为明确产品限制。

**前置**：无

**事实位**：`docs/plan/adapter-boundaries/`。


#### `plan-125` 盲评暴露的生成事实一致性与版面质量整改
**状态**：进行中（已落地：测试/辅助文件与真实行数口径、依赖拆分、摘录与契约边界、章节证据文案、索引/术语表与类型分表；仍开：最终独立盲评复评 ≥80，由 plan-128 统一验收。）

**现状**：`source_model`/`outline`/章节使用同一公开 API、真实文件行数与测试边界；章节文案由证据生成，索引与术语表按真实摘要生成。

**动作**：复核生成契约残余与摘录边界；在 plan-128 评审节点完成独立盲评。

**验收**：相关回归测试与确定性基准通过；最终盲评 ≥80、无维度 <2、架构/覆盖/样板 ≥3。

**前置**：无

**事实位**：`docs/plan/blind-review-fixes/`。


#### `plan-126` 盲评暴露的数据口径、正文模板与流程覆盖整改
**状态**：进行中（已落地：统一依赖/公开入口/规模口径、`book_consistency`、机制社区拆章、Go 多跳调用与 mechanism 覆盖、长文契约/截断与 fallback、图例/索引/术语表整改；仍开：最终独立盲评复评 ≥80，由 plan-128 统一验收。）

**现状**：跨节数字、引用、索引与模板文案由统一事实源生成并受一致性门禁约束；机制社区章节与多跳调用可解析。

**动作**：复核长文契约残余与模板空项；在 plan-128 评审节点完成独立盲评。

**验收**：跨节一致性、机制覆盖与确定性基准通过；最终盲评 ≥80、无维度 <2、架构/覆盖/样板 ≥3。

**前置**：无

**事实位**：`docs/plan/blind-review-fixes-2/`。


#### `plan-127` 盲评暴露的算法深度、模板与契约残余整改
**状态**：进行中（已落地：`mechanism_dossier` 机制档案与主干/分支分列、路径中间跳与 Go 字面量绑定、提示词/确定性机制展开、`_llm_contract` 命名空间与断言边界、`book_consistency` 检查与词边界/占位清理；仍开：最终 LLM 复跑与独立盲评 ≥80，由 plan-128 统一验收。）

**现状**：机制档案与关键调用链进入确定性证据/提示词；生成契约接受事实命名空间并拒绝未证实断言/占位/半截句。

**动作**：复核长文锚点与契约残余；在 plan-128 评审节点完成 LLM 复跑与独立盲评。

**验收**：确定性基准与相关测试通过；最终 LLM 复跑 `book_score` 100、门禁 12/12、盲评 ≥80。

**前置**：无

**事实位**：`docs/plan/blind-review-fixes-3/`。


#### `plan-128` 参照标定的机制优先成书方法重置
**状态**：进行中（已落地：`reference_brief` 机制优先目标与章节骨架、叙事在前/表图在后排版、模板与配置登记、确定性五语料基线与 `book_quality` 快层读数；已吸收 plan-129 剩余验收：LLM 两次复跑与独立盲评由本项统一执行，deterministic 阶段先过内部样张与门禁再启动。）

**现状**：机制优先目标由 `reference_brief` 派生，章内叙事小节先于支撑附录，图与表作为证据跟随解释；`book_quality`/`book_benchmark` 采集叙述、结构、图、重复与机制覆盖读数。

**动作**：按 `docs/plan/reference-method/plan.md` 完成参考目标与快层收敛；复核旧书模板迁移与生成契约误拒；完成两次 LLM 复跑并执行两名独立盲评，吸收 plan-129 的机制主干/重复摘要验收。

**验收**：快层测试、配置、文档与计划门禁绿；确定性五语料读数可复跑；评审节点两次 LLM 复跑 `book_score` 100、门禁 12/12、覆盖 100%，两名独立盲评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3。

**前置**：无。

**事实位**：`docs/plan/reference-method/`。


#### `plan-131` 陌生仓库机制事实抽取与评估基线
**状态**：待办。

**现状**：`NarrativePlan`/三类机制图/短标题与配置、模板、基线模板已落地，但陌生仓库输入仍以包/类型/路径清单为主；语言适配器对控制流分支、字段状态读写、接口实现与跨文件调用的事实不足，评估集与读者失败读数未固定。

**动作**：建立未参与开发的多语言评估集与确定性基线；扩展语言适配器与 `source_model` 补控制流主干/分支、字段/状态读写、接口/跨文件调用事实；接入 `narrative_plan`/`narrative_figures` 与章节规划并升级图/模板；同步配置、模板、基线模板与模板版本；按评估集回归内部样张，通过后再评估 LLM 复跑与盲评。

**验收**：评估集固定可重复且覆盖多语言；控制流/状态/接口/跨文件事实有单测与黄金夹具；确定性样张可由标题、图和正文说明系统骨架、主路径、状态变化、分支与取舍，读者失败读数达门槛；配置/模板/基线模板可被新书继承；`p0` 与文档门禁绿。内部样张未通过前不启动 LLM 复跑/盲评。

**前置**：无（复用 plan-128/129/130 已落地成果）。

**事实位**：`docs/plan/unfamiliar-repo-mechanism/`。


### P2 — 下一阶段就绪（条件满足即开工）

入选标准：价值明确、成本可控，前置条件可判定。

#### `plan-91` 语言无关调用边与符号解析模型
**状态**：待办。

**现状**：`_base.resolve_paths` 与 `_method_index` 目前把调用写成 `Type.method` 并只索引类方法，Go/C 的调用因此留空。

**动作**：在 `_base` 定义语言无关的符号表与调用边契约（适配器声明符号与边）；`resolve_paths` 按符号解析，支持自由函数、接收者方法、模块函数；Go/C 适配器补 calls 提取并接入路径块。

**验收**：六语言适配器均能产出非空或明确留空的 calls；Java 现有输出与真实树 digest 逐字节不变（除版本字段）；路径块按统一模型解析且有正反例测试。

**前置**：无

**事实位**：`docs/plan/call-model/`。


#### `plan-94` 语言适配器词法边界补齐
**状态**：进行中（已落地：Java 文本块 `"""`、Kotlin 嵌套块注释、C 续行扫描及单测与黄金夹具；仍开：Rust 属性/原始字符串细分边界与 Python 注释/字符串边界覆盖。）

**现状**：Java 文本块 `"""`、Kotlin 嵌套块注释、C 反斜杠续行已覆盖；Rust 原始字符串与属性、Python 注释/字符串边界尚未系统覆盖。

**动作**：逐语言补词法边界并加夹具/单测；能共享的扫描能力进 `_syntax.LexicalSpec`，语言语法差异留适配器。

**验收**：每类边界均有正反例单测或黄金夹具；Java 真实树 digest 保持逐字节一致；词法底座单测通过。

**前置**：无

**事实位**：`docs/plan/lexical-edges/`。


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

入选标准：先决条件不在本仓或尚未具备。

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
| plan-87 | Go 语言真实源码树验收 | 已完成 · 主题：`docs/plan/go-language/` |
| plan-95 | 真实树 digest 快照复跑脚本 | 已完成 · 主题：`docs/plan/real-tree-replay/` |
| plan-103 | 新建书质量提升：模板/风格/配置隔离、章节编号与启动清理 | 已完成 · 功能已落地并纳入当前基线 |
| plan-104 | 小节级 LLM 源码精读与跨进程用量审计 | 已完成 · 功能已落地并纳入当前基线 |
| plan-105 | 多章规划与单包拆分（LLM 计划 + 确定性回退 + 重规划入口） | 已完成 · 主题：`docs/plan/chapter-plan/` |
| plan-106 | 重规划章节映射备份 | 已完成 · 主题：`docs/plan/chapter-replan-backup/` |
| plan-107 | 章节规划预览与确认 | 已完成 · 主题：`docs/plan/chapter-plan-preview/` |
| plan-108 | 章节规划语义聚类 | 已完成 · 主题：`docs/plan/chapter-plan-clustering/` |
| plan-109 | 章单元模型与文件/函数/常量均衡 | 已完成 · 主题：`docs/plan/chapter-unit-model/` |
| plan-110 | LLM 用量与费用：调用汇总、会话累计与退出日志 | 已完成 · 主题：`docs/plan/llm-usage-reporting/` |
| plan-111 | 通用成书流水线与默认模板包 | 已完成 · 主题：`docs/plan/generic-book-pipeline/` |
| plan-112 | 既有书的版本化模板同步 | 已完成 · 主题：`docs/plan/template-sync/` |
| plan-113 | 当前书籍按打包默认重建 | 已完成 · 主题：`docs/plan/rebuild-book/` |
| plan-114 | 架构叙事与图示自动生成、默认深度提升 | 已完成 · 主题：`docs/plan/book-architecture/` |
| plan-116 | 规模感知章节规划与长文审稿修复编排 | 已完成 · 主题：`docs/plan/longform-orchestration/` |
| plan-115 | 语义章节规划与长文证据叙事 | 已完成 · 主题：`docs/plan/semantic-longform/` |
| plan-117 | 长文审稿修复接入 LLM 生成后置流程与三渠道入口 | 已完成 · 主题：`docs/plan/longform-integration/` |
| plan-89 | Python 语言真实源码树验收 | 已完成 · 主题：`docs/plan/python-language/` |
| plan-90 | Rust 语言真实源码树验收 | 已完成 · 主题：`docs/plan/rust-language/` |
| plan-123 | 生成书可读性与超大章质量打磨 | 已完成 · 主题：`docs/plan/book-readability/` |
| plan-130 | 参照表达与机制图示的成书方法重置 | 已完成 · 主题：`docs/plan/narrative-diagram-method/` |
| plan-129 | 机制主干叙事与重复摘要整改 | 已完成 · 主题：`docs/plan/mechanism-narrative-depth/` |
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
