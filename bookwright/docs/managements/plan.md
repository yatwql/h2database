# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 110`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-109，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 19 项：P1 7 项（**plan-96**、**plan-97**、**plan-98**、**plan-99**、**plan-100**、**plan-101**、**plan-102** 进行中）、P2 2 项（**plan-91** 待办、**plan-94** 进行中）、P3 2 项（**plan-92**、**plan-93**）、P4 8 项（**plan-4**、**plan-6**、**plan-12**、**plan-88**、**plan-89**、**plan-90** 先决门槛不在本仓；**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，已决定保持 `ascii`：当前生图丢细节、ascii 保留的信息更全，故两项不排期）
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
**状态**：进行中（已落地：书籍发现/选择已集中到 `core/book_choice.py`，`.active` 记录默认选择；CLI 无选择列书并提示 `--book`，TUI 交互启动自绘选书屏（`app/book_picker.py`），Web 启动绑定书并保留页面书单（Web 执行动作时也写入 `.active`）；`launch.sh`/`bookctl` 回归薄转发；仍开：补齐 Web/CLI/TUI 三渠道切书与多书默认选择的端到端回归；确认 `.active` 失效/损坏时各渠道退化为列表错误而不崩；复核文档与手册与实现一致。）

**现状**：书籍发现/选择已集中到 `core/book_choice.py`，`.active` 记录默认选择；CLI 无选择列书并提示 `--book`，TUI 交互启动自绘选书屏（`app/book_picker.py`），Web 启动绑定书并保留页面书单；`launch.sh`/`bookctl` 回归薄转发。

**动作**：补齐 Web/CLI/TUI 三渠道切书与多书默认选择的端到端回归；确认 `.active` 失效/损坏时各渠道退化为列表错误而不崩；复核文档与手册与实现一致。

**验收**：两书容器下：无参数 TUI 可选书进入并写入 `.active`；CLI `--book` 目录名/路径均可；Web 页面可切换两本书且操作互不串书；相关测试与门禁绿。

**前置**：无

**事实位**：`docs/plan/multi-book-core/`。


#### `plan-97` 新建书籍标准结构与源路径
**状态**：进行中（已落地：容器新书落在书库同级 `books/<目录名>/`，标准目录 `meta/manuscript/baselines/state/tmp/cache/dist/srcref` 与完整 `[paths]` 模板已落地；TUI 询问书名/目录名/必填编程语言/源码；克隆来源回填 `src_main`；失败清理半成品；无源树书 UI 摘要降级；仍开：补全新书创建后的端到端验证（创建→克隆→切换→打开 TUI/CLI→analyze/check 初态）；复核不同语言选择写入与模板一致性；梳理旧书迁移与清理规则。）

**现状**：容器新书落在书库同级 `books/<目录名>/`，标准目录 `meta/manuscript/baselines/state/tmp/cache/dist/srcref` 与完整 `[paths]` 模板已落地；TUI 询问书名/目录名/必填编程语言/源码；克隆来源回填 `src_main` 并用 `git describe` 回退源版本；Git 克隆源显示真实 tag/短哈希与更新日期；失败清理半成品；无源树书 UI 摘要降级。

**动作**：补全新书创建后的端到端验证（创建→克隆→切换→打开 TUI/CLI→analyze/check 初态）；复核不同语言选择写入与模板一致性；梳理旧书迁移与清理规则。

**验收**：新建书目录结构与 `paths` 符合 folder.md 容器标准；克隆/失败路径均有回归；新书可直接被三渠道识别并打开，不产生残留目录。

**前置**：无

**事实位**：`docs/plan/new-book-layout/`。


#### `plan-98` 多书隔离与回归加固
**状态**：进行中（已落地：已有两书配置隔离、`.active` 选择、夹具按 `.active` 解析与选书屏测试；p0/p1 在本地两书容器通过；仍开：补齐快照/归档/设置/删除等按书隔离回归；验证切书不污染另一书配置与缓存；补 Web/CLI/TUI 切书交互测试与错误提示；跑全量门禁。）

**现状**：已有两书配置隔离、`.active` 选择、夹具按 `.active` 解析与选书屏测试；`file_length` 跳过邻书、架构规则规避 `srcref`/占位章节误判；p0/p1 在本地两书容器通过。

**动作**：补齐快照/归档/设置/删除等按书隔离回归；验证切书不污染另一书配置与缓存；补 Web/CLI/TUI 切书交互测试与错误提示；跑全量门禁。

**验收**：任意两本书的配置、快照、归档、状态互不读写；切书后当前书变更且旧书数据不变；全量测试与三渠道冒烟通过。

**前置**：无

**事实位**：`docs/plan/multi-book-isolation/`。


#### `plan-99` 工具链基础门禁与 CI 稳定性修复
**状态**：进行中（已落地：已修 `doc_drift` 忽略与 `data/tmp` 路径判定、慢档 `test_timeout_s` 与 Python 3.11 覆盖率基线、`--book` 导入前解析、无源树摘要降级、新建书校验/回滚与模板；仍开：持续跑两书容器下完整 p0/p1/p2 与 GitHub CI，清残余乱序/flaky 用例；清除工具链代码/配置中违反架构约束与依赖具体书/源码仓的定义；补测试覆盖新增分支。）

**现状**：已修 `doc_drift` 忽略与 `data/tmp` 路径判定、慢档 `test_timeout_s` 与 Python 3.11 覆盖率基线、`--book` 导入前解析、无源树摘要降级、新建书校验/回滚与模板、纯工具链变更 `gates` 走 toolchain 类别、`check_runner` 行数治理、`requirement_trace` 判据行。

**动作**：持续跑两书容器下完整 p0/p1/p2 与 GitHub CI，清残余乱序/flaky 用例；清除工具链代码/配置中违反架构约束与依赖具体书/源码仓的定义；补测试覆盖新增分支。

**验收**：本地两书与 CI 单书环境全部门禁稳定通过；架构/文档/覆盖率/文件长度无红；无新增技术债与硬编码书籍/源码仓库。

**前置**：无

**事实位**：`docs/plan/toolchain-baseline/`。

#### `plan-100` Java 解析保障与共享词法基座
**状态**：进行中（已落地：Java 黄金锁（`java-rules`/`java-edge`）、真实 H2 树 digest 对账、共享 `_syntax.py` 词法扫描/规则注释/不变量行，Java 已接入共享不变量词表与规则判定；仍开：继续把 Java 的文档块与失败原因抽取沉淀为可配置底座并补真实树/边界回归。）

**现状**：Java 黄金锁（`java-rules`/`java-edge`）、真实 H2 树 digest 对账、共享 `_syntax.py` 词法扫描/规则注释/不变量行已落地；Java 已接入共享不变量词表与规则判定；Go/Kotlin/Python/Rust/C 复用底座。

**动作**：继续把 Java 的文档块/失败原因抽取能力沉淀为可配置底座，补 Java 真实树与边界回归；调用模型/能力矩阵在 `plan-91`～`plan-93` 收口。

**验收**：Java 输出对真实树与黄金锁稳定，共享底座单测通过，其他语言可切换适配器且无语言硬编码。

**前置**：无

**事实位**：`docs/plan/java-foundation/`。

#### `plan-101` 启动器与渠道使用习惯兼容
**状态**：进行中（已落地：Windows/Linux 缺 `.venv` 时首次自动 bootstrap 并回退系统 Python、PowerShell 包装 ASCII 测试；多书选择核心接入 TUI/CLI/Web；仍开：核对其余包装回退规则、补 Windows 启动冒烟与脚本契约测试，确保单书命令零变化。）

**现状**：`scripts/_python.ps1` 在 `.venv` 不可用时改回退 PATH 的 `python`；核心 `core/book_choice.py` 支撑多书渠道呈现，单书保持直启。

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
**状态**：进行中（已落地：Java 文本块 `"""`、Kotlin 嵌套块注释、C 续行扫描及单测与黄金夹具；仍开：Rust 属性/原始字符串细分边界与 Python 注释/字符串边界覆盖）。

**现状**：Java 文本块 `"""`、Kotlin 嵌套块注释、C 反斜杠续行、Rust 原始字符串与属性、Python 注释/字符串边界尚未系统覆盖。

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

**现状**：各适配器能力参差（包/可见性/依赖/失败/不变量/调用/文档），目前没有按语言的可见能力矩阵。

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

**现状**：判据已齐（`diagrams.py` 计图片型图源、PDF 侧认矢量、EPUB 侧 `IMAGES` 判据＝图片资源数 == 合并稿图片引用数）；`ch7` 四张试点图（7-5、7-8、7-11、7-75）以资产形态入书，`--check` 逐字节一致，三个出口与 `diagrams.py`、`figures.py` 全绿（HTML／EPUB／PDF 的体积与页数读数见 `design.md` §6.5）。未决两条：载体（SVG／位图／布局引擎自绘）与随之而来的验证方式（`verify_pdf` 只认文字层与字体）没定，按画法的铺开规模上限也没定；确定性生成（依赖图、调用链）仍走 ASCII，受 `ascii_max_cols` 与 `diagrams.py` 约束。**试点教训**：图示重画/生图会丢字段、方法、旁注，信息量不如 ASCII——这是 `diagram_form` 保持 `ascii` 的直接原因（读数见 `design.md` §6.5）。

**动作**：按 `docs/plan/diagram-upgrade/` 分阶段推进（门禁判据先行 → HTML → PDF → EPUB → 试点），先定载体与画法两条，再定下一批范围；「四项读数不过就停在试点」的判据见 `design.md` §6.5。

**验收**：换图后 `diagrams.py`、`figures.py`、`verify_pdf.py`、`verify_epub.py` 均绿且每条新判据都有能红的用例；图号引用不变；`make.py check` 与 `deliver` 全绿。

**前置**：重返条件：结构化渲染在抽检章上 `text_coverage ≥ 0.98` 且不丢字段／方法／旁注

**事实位**：`docs/plan/diagram-upgrade/`；图注体例与图号规则在 `../manuals/how-to-write.md` §14，图号唯一与连续由 `audit/structure.py` 判定、图注词表与长度由 `audit/captions.py` 判定。

#### `plan-12` C 语言源码解析（源码树 → 书）
**状态**：待办。

**现状**：分析器与登记已具备（`ingest/languages/c.py` 按目录切包、头文件声明即 public、引号 `#include` 解析、清单与大纲可用，并已由适配器提取 failures/invariants，calls 留空）；阶段 5 未做，门槛不在代码：本仓库只带被分析的那棵 Java 树，没有真实 C 树可跑，`digest.py` 换树要先有 `[sources].src_main` 指向的 C 工程。

**动作**：按 `docs/plan/c-language/` 跑阶段 5：用一棵真实 C 树跑 `digest.py → outline.py → chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验。

**前置**：C 源码树接入与语言包

**事实位**：`docs/plan/c-language/`；分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

#### `plan-88` Kotlin 语言真实源码树验收
**状态**：待办。

**现状**：分析器与登记已具备（`ingest/languages/kotlin.py`，后缀 `.kt`，已提取 throw failures、assert/注释 invariants 与跨类 calls），但只有 `src/test/fixtures/mini-kotlin` 夹具与黄金锁，未在真实 Kotlin 项目树上跑过 `digest.py → outline.py → chapters.py`；本仓库只带被分析的 Java 树。

**动作**：取一棵结构清晰的 Kotlin 工程，把 `base.json [sources]` 指向它，跑 `digest.py → outline.py → chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每包有章归属；手稿里至少 20 处 `.kt:` 坐标通过核验。

**前置**：Kotlin 源码树接入

**事实位**：`docs/plan/kotlin-language/`；分析器 `ingest/languages/kotlin.py`，夹具 `src/test/fixtures/mini-kotlin`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

#### `plan-89` Python 语言真实源码树验收
**状态**：待办。

**现状**：分析器与登记已具备（`ingest/languages/python.py`，后缀 `.py`，AST 提取 raise failures、assert/注释 invariants 与跨类 calls），但只有 `src/test/fixtures/mini-python` 夹具与黄金锁，未在真实 Python 项目树上跑过 `digest.py → outline.py → chapters.py`；本仓库只带被分析的 Java 树。

**动作**：取一棵结构清晰的 Python 工程，把 `base.json [sources]` 指向它，跑 `digest.py → outline.py → chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每包有章归属；手稿里至少 20 处 `.py:` 坐标通过核验。

**前置**：Python 源码树接入

**事实位**：`docs/plan/python-language/`；分析器 `ingest/languages/python.py`，夹具 `src/test/fixtures/mini-python`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

#### `plan-90` Rust 语言真实源码树验收
**状态**：待办。

**现状**：分析器与登记已具备（`ingest/languages/rust.py`，后缀 `.rs`，已提取 panic failures、assert/注释 invariants 与跨类型 calls），但只有 `src/test/fixtures/mini-rust` 夹具与黄金锁，未在真实 Rust 项目树上跑过 `digest.py → outline.py → chapters.py`；本仓库只带被分析的 Java 树。

**动作**：取一棵结构清晰的 Rust 工程，把 `base.json [sources]` 指向它，跑 `digest.py → outline.py → chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每包有章归属；手稿里至少 20 处 `.rs:` 坐标通过核验。

**前置**：Rust 源码树接入

**事实位**：`docs/plan/rust-language/`；分析器 `ingest/languages/rust.py`，夹具 `src/test/fixtures/mini-rust`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

#### `plan-43` 图的版式、线条与字体：按印刷技术书重做
**算力**：中——只改 `lib/svgfigures.py` 的排版（字体栈、按字数换行、框宽自适应、字重），不动手稿；代价是逐张位图目视核对。
**状态**：待办。

**现状**：可读性底线已达标（近黑文字、灰色 1.2px 框线、单一强调色、`--contrast` 门禁）；与已出版技术书的插图规范仍差在标签：等宽字体、长标签截断到 46 字符、框宽固定、无换行与字重区分。**本书 `diagram_form = ascii`，交付链路不读 SVG**：交付 HTML 里 `<img>` 与内联 `<svg>` 都是 0、合并稿图片行 0、`text` 围栏 900，359 个 SVG 资产不参与渲染——本项改完读者看不到变化。

**动作**：标签改无衬线字体栈（`DejaVu Sans` + `Droid Sans Fallback`／`Noto Sans CJK SC`，生成时 `fc-match` 探测并回落报告）；按字数换行、框宽自适应、留白 8px、行距 1.4；父节点加粗、仅主路径用强调色；等宽字体只留给 ASCII 派生图。

**验收**：结构图标签为无衬线字体栈、不截断（46 字符上限取消，按字数换行）、字号 ≥11pt——三条都能从生成的 SVG 直接读（字体族、标签全文、`font-size`）；`--contrast` 绿；逐页位图比对显示层级可辨；矢量逐字图列对齐不变。

**前置**：**`diagram_form` 是否切到 `image`**——已决定不切，保持 `ascii`（生图丢细节，ascii 保留的信息更全）；本项不排期。若将来重议，切形态的顺序：`plan-50` 引用外移 → 整批 `--regenerate` → 本项（版式）→ 重记 `figure-assets` 基线。

**事实位**：`docs/plan/figure-design/`。

#### `plan-50` 把 360 行隐藏图片引用与资产移出手稿
**算力**：中——改的是图的装配链路（引用行与 ASCII 备选分离、构建期注入）＋ manifest 一致性；359 行引用要一次性搬动，牵动 `diagram_assets`／`_mdfigures` 与切换验证。
**状态**：待办。

**现状**：手稿里有 **359 行** `![…](assets/diagrams/…)`（占 42,347 行的 0.8%、字节的 1.1%，约 28 KB）与 3.2 MB 资产，是为「一行切换」留的。ascii 形态下合并稿里的图片行是 0，读者看不到它们；代价在维护面：每次图号重排或图注改名都要连带改这些行，密度类读数还带 0.8% 的噪声。

**动作**：把图片引用与 ascii 备选体分文件存放（或构建期由 manifest 注入），手稿只留 ascii 围栏；切换形态仍是一行配置。

**验收**：手稿中没有渲染期不可见的图片引用行；`diagram_form` 切换仍只需改一行；图号重排不再需要改动手稿里的图片行。

**前置**：**与 `plan-43` 同一个 `diagram_form` 决定**——已决定不切 `image`，保持 `ascii`，本项不排期；若重议则顺序是 `plan-50`（引用外移）→ 整批 `--regenerate` → `plan-43`（版式）。

**事实位**：`docs/plan/hidden-image-refs/design.md`、`manuscript/diagram_assets.py`、`lib/_mdfigures.py`、`books/<书标识>/meta/figure-manifest.json`。

## 已完成

| # | 项 | 验收 |
| --- | --- | --- |
| plan-87 | Go 语言真实源码树验收 | 已完成 · Boltdb 34 文件/12,460 行与 `find+wc` 同档，3 包均归属首章，`source_refs` 74/74、`structure.py` 30/30 通过；Go 解析补齐包/声明文档、具名类型/别名、rune 字面量、panic 消息、分组声明与导出 `const`/`var`（`bolt` 包 73 个单元）、可证跨类型调用行；非 Java 适配器同步 Kotlin/C/Python 声明面与共享底座；真实树快照复跑脚本 `scripts/check-realtree.sh`（`ingest/realtree.py`）可记录与比对字段级差异。主题文档：`docs/plan/go-language/` |
| plan-95 | 真实树 digest 快照复跑脚本 | 已完成 · `scripts/check-realtree.sh`/`ingest/realtree.py` 首次记录归一化哈希到书内临时目录，重跑输出哈希与字段级差异，归一化去掉根路径/版本/时间字段，不把快照入库；Boltdb 真实树首次 `c8421561d76cfa2a`、重跑一致。主题文档：`docs/plan/real-tree-replay/` |
| plan-103 | 新建书质量提升：模板/风格/配置隔离、章节编号与启动清理 | 已完成 · 脚手架补齐 H2 验证的 `[sections]/[editing]/[llm_tasks]/[quality]/[figures]` 结构并默认启用 LLM；容器新书写入书内 `meta/config` 与 `meta/templates`，默认模板/风格文件补齐且无项目专有包名；修正章节小节编号重复；CLI/TUI/Web 启动自清理遗留书级 CI 与失效 `.active`（rf-405、rf-406） |
| plan-104 | 小节级 LLM 源码精读与跨进程用量审计 | 已完成 · 章节正文在深读要点下增加每类源码精读段（取源码节选 + 符号/坐标，`[llm_tasks.tasks.section]` 约束长度与引用）；`actions` 通过 `llm-usage.jsonl` 增量统计子进程调用，不再误报“未生成章节”；菜单保留 LLM 增强/确定性两档 |
| plan-105 | 多章规划与单包拆分（LLM 计划 + 确定性回退 + 重规划入口） | 已完成 · `ingest/chapter_plan.py` 在首次 ingest 的 digest 与 outline 间运行：多包按包分章，单包按 `class` 单元拆成最多 4 章（`包@单元` 选择器），`--llm` 用语言包 `plan` 提示词产出标题/简介/归属并校验唯一归属，失败回退确定性分组；重写 `book.toml [chapters*]`（保留 ladder）并清理旧占位章。`outline` 支持 `包@单元` 过滤类型、行数与冲突判定，`content_depth`/`figureblocks`/`chapter_body` 同步识别选择器。CLI `analyze`/`analyze-llm`、TUI 源屏行 1/3、Web 同名按钮均可触发，`replan-chapters` 带备份重写与确认。主题文档：`docs/plan/chapter-plan/` |
| plan-106 | 重规划章节映射备份 | 已完成 · `chapter_plan` 写回前将旧 `book.toml` 备份到 `tmp/generated-backup/<时间>/book.toml`，备份失败告警但不阻断。主题文档：`docs/plan/chapter-replan-backup/` |
| plan-107 | 章节规划预览与确认 | 已完成 · `chapter_plan --dry-run` 只打印方案；新增 `plan-chapters` 动作（CLI/Web/TUI 预览）；TUI/Web 重规划前确认。主题文档：`docs/plan/chapter-plan-preview/` |
| plan-108 | 章节规划语义聚类 | 已完成 · 单元按调用路径与同文件聚类、包按 `depends_on` 聚类后再均衡打包。主题文档：`docs/plan/chapter-plan-clustering/` |
| plan-109 | 章单元模型与文件/函数/常量均衡 | 已完成 · 单包拆分将同文件/关联单元聚类，常量等小单元不单独成章；支持全部单元 selectors。主题文档：`docs/plan/chapter-unit-model/` |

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
- [`archived_plan.0.9.md`](../archive/v0.9/archived_plan.0.9.md) — 0.9