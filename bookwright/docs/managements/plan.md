# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 129`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-128，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 27 项：P1 18 项（**plan-96**、**plan-97**、**plan-98**、**plan-99**、**plan-100**、**plan-101**、**plan-102** 进行中、**plan-12** 进行中、**plan-118** 进行中、**plan-119** 进行中、**plan-120** 待办、**plan-121** 待办、**plan-122** 待办、**plan-124** 待办、**plan-125** 进行中、**plan-126** 进行中、**plan-127** 进行中、**plan-128** 进行中）、P2 2 项（**plan-91** 待办、**plan-94** 进行中）、P3 2 项（**plan-92**、**plan-93**）、P4 5 项（**plan-4**、**plan-6**、**plan-88** Kotlin、**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，已决定保持 `ascii`：当前生图丢细节、ascii 保留的信息更全，故两项不排期）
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

#### `plan-118` 陌生仓库成书质量基准与迭代打磨
**状态**：进行中（基准协议/工具、六语料确定性基线、C 真实验证树基准与适配器修复、P0/P1 修复复跑已完成：路径感知生产包剔除、规模受限章预算、`unit_surface` 单元索引、Java 接口/Python 函数自 API 对齐、证据索引性能、LLM 契约截断/引用与 thinking/失败记账/Config 刷新、`llm_policy` 与 `versions` 门禁修复、C 单元声明跨度与导出函数/首部注释/索引过滤；2026-12-19 完成 boltdb 真实 provider LLM 受控复跑：草稿接受 54/54（architecture 6/6、flows 5/5、tradeoffs 5/5，修复前 0/5）、Config 刷新后自动长文已触发、门禁 10/10、覆盖 100%、`book_score` 100，请求级禁用 thinking 兜底长文 6 任务/24 调用/86 findings，rubric 内部自评 78/100；近期打磨已修复 provider 会话头与默认路由、thinking 高预算降级/thinking-only 重试、错误包零费用记账、类型声明行锚点、Go `testing`/`cmd/bolt → bolt` 依赖图与生成散文去重，boltdb/fastapi/django 确定性复跑仍覆盖 100%/`book_score` 100/9-9 门禁，真实 `review` 场景小调用已无需手动请求补丁返回正文；最新补充：`data/config/llm_provider.json` 默认与各场景路由改为 `deepseek-main`（`opencode-go` 保留备用并以 headers 注入会话头），真实 provider boltdb LLM 受控复跑 `boltdb-llm-r4` 自动长文无需兜底完成（82 行 / 113,270 token / ¥1.926663 / 240.081s，门禁 10/10，长文 6 任务/24 调用/94 findings/0 errors，生成草稿 architecture 8/8、flows 8/8、tradeoffs 5/5、section 27/32、lead 5/5、summary 5/5）；确定性回归 `boltdb/c/fastapi/django/caddy/python-retype` 全部覆盖 100%/门禁 9/9、前五个 `book_score` 100、Python 新真实树 96.2；共享源码发现修剪 `.venv/build/vendor/node_modules/egg-info` 等产物目录、Python 相对/绝对导入与调用接收者修复、练习去重与占位符号清理、依赖自匹配修正、`book_quality` 读数入基准报告；最新 r7 全语料确定性成对复跑（boltdb/C/Python retype/Rust/gson/commons-lang/caddy/fastapi/prometheus/django，报告在 `data/tmp/benchmarks/*-r7-{a,b}.json`）均 `metrics` 逐项一致、门禁 10/10、覆盖 100%；`metrics.quality` 已输出 readability/terms/exercises/chapter_length/coords 与 problems 并写入 `gaps`；空包并入相关章、`source_refs` 根相对路径精确匹配、Java 测试包拆分、`testing` 分类、`package_prefix` 与可配置门禁超时、`resolve_paths` 索引/断点上限已落地并带测试；新增 SkyWalking 压力语料探测（64 章/35,400 非空行/覆盖 100%/`book_score` 100/49.79s，`source_refs` 成员声明崩溃bug 已修待重跑）与工具链自身 `src/python` 语料（1 章/4,334 行/92.0/门禁 9/10 暴露单连通分量单章缺口）；最后一批通用修复后的全量确定性复跑尚未重跑（r7 报告生成于部分最后修复之前）。仍开双盲人工评分、LLM 两次完整复跑稳定性、超大章数/体积与工具链自身单章复核、Python 2 章/污染误报/C 调用边等缺口）。

**现状**：已落地通用基准工具 `core/book_benchmark.py`（脚手架/重建/模板同步/确定性或 LLM 分析、现有门禁与 `book_score`/`source_coverage`/LLM 用量/长文报告采集、退出码与优雅降级）、语料放置口径与人工评分表 `docs/managements/benchmark-rubric.md`，并完成首次 boltdb 受控实验与打磨修复（干净性：`analyze` 确定性入口显式 `--no-llm`、零模型调用；Go `api`/`public_methods` 只计导出方法；`outline` 与 `api_sections` 输出完整公开入口索引，覆盖 100%；确定性标题/简介改为架构主题且无模板式套话；章节改为要点/段落为主，叙述占比 53.8%、表格 82→37、小节 163→124；`placeholders --json` 基线为空也输出合法 JSON；复跑两次指标一致，`book_score` 100.0、门禁 9/9）。在 `data/tmp/bench-corpora/` 下已准备 Go（caddy/prometheus）、Java（gson/commons-lang）、Python（fastapi/django）中/大型只读快照并完成确定性基准（5 个完成、Django 因 `book_score`/`source_coverage` 120s 门禁超时失败）；完成 boltdb `--generate llm` 受控实验（55 行 / 122,460 token / ¥2.5877；长文审稿独立复跑 6 任务 / 24 调用 / 120 findings / 0 errors，合并报告 10/10 门禁）并修复 Python 摘录注释头 `//`→`#`（`lib/_excerpt.py` + `test_manuscript_excerpt.py`）；跨仓库失败项/缺口与优先级见 `docs/plan/quality-benchmark/plan.md`。P0/P1 修复复跑（报告均落 `data/tmp/benchmarks/`）：新增 `lib/_sourceclass.py` 路径感知辅助包判定并接入 source_model/chapter_plan/outline/source_coverage，FastAPI/Gson/Django/commons-lang 生产包包数收敛为 7/13/198/18；`chapter_plan` 多包预算上限升至 64 并按包数/实质单元数缩放、主导包取标题/简介单元，修复章名与标题错配；`outline` 增 `unit_surface`、`api_sections` 增 §3.3.1 实质单元索引，Java 接口隐式公开方法与 Python 函数自 API 纳入矩阵；`source_coverage` 坐标/Token 索引与 `book_score` 复用使 Django 254.30s→21.99s、Prometheus 125.88s→33.11s，六个确定性快照全部覆盖 100%、`book_score` 100.0、门禁 9/9；`_llm_contract` 拆分并保留引用、`ingest_report` 在 chapter_plan 后刷新配置、`_complete_anthropic` 透传 thinking 并把失败响应计入 `llm-usage.jsonl`；`core/llm_session.py` 收口渠道对 `lib._llm` 的导入，`benchmark-rubric.md` 补齐软件/版本头，活动 boltdb 书无 `test_root` 封面事实按零测量并重建合并稿。C 真实验证树（`data/tmp/c`，git `b128c0faaf1a657d09238b7cda1c2a80ad599909` 脏工作区，3 个 `.c`、0 `.h`，`wc -l` 3,148 行，未入库）完成确定性基准：修复前 `c-det-20261219-053827.json` 仅 18 坐标、覆盖 0 单元/0 API；修复 `ingest/languages/c.py`（声明跨度行数、`.c` 顶层函数按 `static`/外部链接区分、头文件原型独占、首部注释摘要）与 `ingest/api_sections.py`（私有单元不回退进公开索引）并重记 `c-inventory.json` 后，`c-det2/det3-20261219-054130.json` 两次复跑指标一致（3/3 章、878 非空行、273 坐标、`source_refs` 269/269、覆盖 3 包/98 单元/98 API、`book_score` 100、门禁 9/9、`structure.py --gate-level p0` 32/32）；FastAPI 回归 `fastapi-cfix.json` 与 `fastapi-r2` 逐项一致。2026-12-19 真实 provider boltdb LLM 受控复跑（`data/tmp/benchmarks/boltdb-llm-r2-20261219-055439.json`、合并 `boltdb-llm-r2-combined.json`、长文 `boltdb-llm-r2-longform-report.json`、确定性 `boltdb-det-r2.json`）确认草稿拒收（architecture/flows/tradeoffs 0/5→6/6、5/5、5/5）与 Config 刷新已修复，生成 5/5 章/1,868 非空行/617 坐标/门禁 10/10/覆盖 100%/`book_score` 100；review/high thinking 仍耗尽 8,000 `max_tokens` 无 text，默认 `opencode-go` 缺 session header 必失败且错误包按估算 token 记账虚高用量，内部 rubric 自评 78/100（低于 80，可读性与依赖图/类型锚点待打磨）。近期打磨已补齐 provider 会话头/默认路由（`deepseek-main` 默认，`opencode-go` 用 `headers` 填 `x-opencode-session`）、`supports_thinking: false` 与 thinking-only 自动重试、错误包零费用 `billed:false` 记账、全部适配器声明行 `line` 锚点、Go 测试文件导入过滤与内部依赖解析（`cmd/bolt → bolt`）、`lib/_prose_dedupe` 生成散文去重与提示词/模板反重复约束，确定性复跑 `boltdb-r3`/`fastapi-r3`/`django-r3` 全部门禁 9/9、覆盖 100%、`book_score` 100，boltdb 确定性重复句比 11.9%→1.9%；后续复跑与真实树验证：`boltdb-llm-r4-20261219-084756.json`（生成 5 章/1,846 非空行/701 坐标，LLM 82 行/113,270 token/¥1.926663，长文 6 任务/24 调用/94 findings/0 errors，门禁 10/10，`book_score` 100，覆盖 100%；重复句比 0.7%）、`boltdb-r6`/`c-r6`/`fastapi-r6`/`django-r6`/`caddy-r6`/`python-retype-r6`（全部覆盖 100%、门禁 9/9；前五个 `book_score` 100、Python 96.2；重复句比 1.9%/2.6%/0.9%/1.0%/1.0%/0.5%；基准报告新增 `metrics.quality`）、provider 真实 probe（`deepseek-main` 返回正文；`opencode-go` 为外部月额度 429 错误包且零 token/零费用）；Python 真实树 `data/tmp/python` digest 自 329 包/3,311 文件/1,268,556 行收敛到 20 包/139 文件/20,009 行、无 `unparsed` 包。仍开放：双盲人工评分与 LLM 两次完整复跑稳定性、超大仓章数/体积人工复核、C/Rust 调用边（plan-91）与单文件分章/空文件包/私有类型展示；Python 真实树仍有 2 章（连通分量整包成章、无单元 `src` 单章）、`src.test` 摘要提及误报测试污染（`book_score` 96.2）与 `tools` 生产面边界待人工复核；Rust 真实树 `data/tmp/rust`（toydb，49 `.rs`/15,501 `wc -l`）两次确定性基准一致（7 章/2,928 非空行/1,089 坐标/覆盖 100%/`book_score` 100/门禁 10/10，`source_refs` 1,033/1,033）。

**动作**：建立陌生仓库成书质量评测协议（`rebuild` → `analyze-llm` 1-1 / `replan-chapters` 1-3 → 长文审稿 → 质量门禁 → `book_score`/`source_coverage` 自动读数 → 人工评分表），支持重复实验与问题回填；在 `data/tmp/` 下准备 Go/Java/Python 中型与大型仓库快照语料（不入库），自动采集各阶段指标、调用成本与耗时并汇总报告；以 boltdb 为受控实验对象、H2 为参照做对照与回归，按结果迭代修正工具链生成/规划/证据/审稿/门禁缺陷直至质量稳定。

**验收**：评测协议与评分表可复跑，快照语料只落 `data/tmp/`；多语言中/大型仓各轮实验自动产出 `book_score`/覆盖/门禁/成本报告并可对比；boltdb 与 H2 对照实验有前后读数、失败项清单与工具链修复记录；重复实验质量读数稳定且回归测试绿。

**前置**：无。

**事实位**：`docs/plan/quality-benchmark/`。

#### `plan-12` C 语言源码解析（源码树 → 书）
**状态**：进行中（已落地：`ingest/languages/c.py` 按目录切包、引号 `#include` 依赖、头文件声明与非 `static` `.c` 顶层函数导出面、声明跨度单元行数、首部注释摘要、`static` 私有函数与黄金锁/夹具；已在真实 C 验证树 `data/tmp/c`（`b128c0f`，3 个 `.c`、0 `.h`、`wc -l` 3,148 行）跑通确定性成书基准两次复跑，最新复跑 `c-r7-a.json`/`c-r7-b.json` 两次独立脚手架 `metrics` 逐项一致：2/2 章（0 字节文件产生的 0 单元空包并入相关 `source` 章，不再单独占章）、745 非空行、277 坐标（`source_refs` 273/273）、平均句长 107.2、练习 4/章、术语 0（生成书 `glossary.md` 为空骨架）、`book_quality` problems 写入 `gaps`、覆盖 3 包/98 单元/98 API、`book_score` 100、门禁 10/10（含 `source_refs`）；`structure.py --gate-level p0` 32/32；仍开：C `calls` 抽取（归 plan-91）、单文件内单元跨章分章、私有类型正文展示、空包 `—` 占位行与预处理/宏边界）。

**现状**：分析器与登记已具备（`ingest/languages/c.py` 按目录切包、头文件声明与非 `static` `.c` 顶层函数定义即 public、`static` 函数私有、引号 `#include` 解析、单元行数为声明跨度、文件摘要只取首部注释；清单/大纲与 failures/invariants 可用，calls 留空）；阶段 5 已在 `data/tmp/c` 真实 C 树完成验证，修复单元行数重复整文件、函数定义不进清单、体内注释误作包摘要、私有单元回退进公开索引四项缺陷并重记黄金锁。

**动作**：在真实 C 树上继续补齐剩余缺口：扩展头文件原型与 `.c` 定义覆盖边界；推进调用边模型（plan-91）；评估单文件内单元分章与空文件包过滤对通用章节规划的影响；补齐预处理/宏边界夹具后更新黄金锁。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每个包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验。

**前置**：本地 C 验证树 `data/tmp/c`（不入库）；C 语言包已具备。

**事实位**：`docs/plan/c-language/`；分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

#### `plan-119` 人工双盲评分与 LLM 稳定性验收
**状态**：进行中（已落地：两次同代码独立完整 `--generate llm` 受控构建与读数对比（`data/tmp/benchmarks/plan119-llm-a|b.json`，`book_score` 100.0/100.0、门禁 11/11、覆盖 100%、自动长文 6/6 接受 0 errors/0 rejected/0 repairs）、质量/可读性读数与匿名盲评包/空白评分表；两名独立盲评者完成 A/B 逐维评分，结果 41.0/95 与 47/95 未达 §2.1 门槛，缺陷转入 plan-125；plan-125 整改后已完成两次完整 LLM 复跑（`plan125-llm-{a,b}.json`，B 11/11、A 10/11）与新盲评包 `data/tmp/plan125-blind/`；仍开：两名独立盲评者对 plan-125 书稿复评与汇总，双盲总分/维度阈值与最终验收待补。）

**现状**：缺少独立双盲人工评分（内部自评 78/100 低于 80 阈值）与第二次同代码完整 LLM 复跑稳定性对照；已完成 plan-119 两次独立完整 LLM 复跑与两名独立评审者双盲评分（均未通过，总分 41.0/95 与 47/95），手稿副本 `data/tmp/plan119-book-a|b/`、盲评包 `data/tmp/plan119-blind/`；plan-125 整改后两次完整 LLM 复跑与缺陷复核已完成（报告 `plan125-llm-{a,b}.json`，A 10/11、B 11/11，残留误拒/截断与复评见 `docs/plan/quality-validation/plan.md`）；仍缺两名独立评审者对 plan-125 匿名书稿复评打分与汇总。

**动作**：按 benchmark-rubric 组织两名独立盲评者对当前 boltdb LLM 生成书评分并记录；用当前工具链再跑一次完整 --generate llm 复跑对比分数/费用/时长/门禁与长文接受率；补记读数与失败项。

已完成 plan-119 两次完整 LLM 复跑、读数对比、盲评包与两名独立评审者双盲评分（未通过）；plan-125 整改后已完成两次完整 LLM 复跑与缺陷复核（`plan125-llm-{a,b}.json`、`data/tmp/plan125-blind/`），待两名独立盲评者对 plan-125 书稿复评、汇总与双盲门槛判定。

**验收**：两次同代码 LLM 复跑总分波动 ≤5、无新硬门禁失败、自动长文无需兜底、两位盲评者总分 ≥80 且无维度 <2、架构/覆盖 ≥3；记录报告路径与证据。

**前置**：无

**事实位**：`docs/plan/quality-validation/`。

#### `plan-120` SkyWalking 大型 Java 语料复验
**状态**：待办。

**现状**：data/tmp/skywalking 已登记 plan-118 压力语料与探测读数，但探测报告来自 source_refs 成员声明修复前版本，9/10 门禁且有崩溃记录；未完成修复后完整复跑与质量复核。

**动作**：修复后按确定性协议对 SkyWalking 跑两次独立基准，确认 source_refs/其他门禁、覆盖率、得分、耗时/内存、64 章内容体积与质量读数；记录报告与缺口。

**验收**：两次 metrics 一致、门禁全过、无超时/崩溃、覆盖 100%、source_refs 引用零缺失/偏移/歧义（或说明合法基线）、报告与缺口写入 quality-benchmark plan。

**前置**：无

**事实位**：`docs/plan/skywalking-validation/`。

#### `plan-121` 工具链自身语料自审缺陷整改
**状态**：待办。

**现状**：以 bookwright src/python 为语料时暴露：全包经 lib/root 连通塌缩为单章导致 crossrefs 失败；check_architecture 源名取 src 误报 src_*；test_report.py/audit/test_redundancy.py 被文件名误判测试；Unit api 24 条截断；__future__/root 外部依赖；Python 符号引用未校验。

**动作**：修复连通分量按章节预算/子聚类拆分并补多包>=2章保障；修正 source_names/自引用豁免；单元测试过滤以路径段为准；解除/提高 API 截断并校验数量；过滤 __future__、修正 root 包依赖与标签；补 Python 类/成员引用索引；补测试与基准复跑。

**验收**：工具链自身语料两次确定性基准 metrics 一致、≥2 章且 crossrefs/structure 通过、覆盖/得分/质量缺口记录；check_architecture 在自书下不误报；相关单测与门禁绿。

**前置**：无

**事实位**：`docs/plan/self-corpus-fixes/`。

#### `plan-122` source_refs 严格判据兼容重实现
**状态**：待办。

**现状**：为保 H2 存量书 p1 通过，source_refs 的根相对路径精确匹配、歧义/成员声明严格判据及新测试被回退；当前提交仍是旧语义，无法稳定报告/阻止新缺陷。

**动作**：在兼容存量书的方案下重实现根相对路径精确解析、mod.rs/重复基名处理、MemberClaim/SymbolClaim 校验、--json ambiguous/missing 字段与可配置失败级别；为 H2 建合法基线或修复过期引用，补新旧测试与基准。

**验收**：新判据单测通过；caddy 重复基名/H2 存量书 gate 行为明确且 p1 绿；SkyWalking/所有语料 source_refs 有效引用无未解释歧义或偏移；报告字段稳定。

**前置**：无

**事实位**：`docs/plan/source-refs-compat/`。

#### `plan-124` 多语言适配器边界补齐
**状态**：待办。

**现状**：Rust 调用提取仅覆盖 Type::function(、空包/再导出包边界、Java 嵌套/抽象方法/Builder 与预处理、C 调用边与单文件分章/空文件包私有类型展示、Python 嵌套/条件导入与包前缀等仍在各语言审计中留有缺口。

**动作**：按语言适配器逐项补调用边、声明解析、包/模块归属、可见性与边界测试，更新黄金夹具与真实语料基准；保持语言无关公共模型。

**验收**：各语言真实语料基准覆盖率/门禁/质量稳定，适配器边界测试与 golden 更新；已知缺口清单逐项关闭或记录为明确产品限制。

**前置**：无

**事实位**：`docs/plan/adapter-boundaries/`。

#### `plan-125` 盲评暴露的生成事实一致性与版面质量整改
**状态**：进行中（已落地：`Analyzer.analyze` 按 `_sourceclass` 排除测试/辅助文件并单列 `test_totals`、`file_lines` 真实文件行数；outline/章节/图示/总览统一实际包行数与文件数，修复图示以单元跨度和代替文件行数；全局 `dependency_profiles` 计算项目内依赖/反向依赖/角色，章节与图示区分项目内包与标准库/第三方；`evidence_for_unit` 方法符号绑定方法定义行、类型声明行单列，完整方法/声明摘录避免截断与未闭合括号，LLM 契约新增未知标识符/未闭合括号/句末边界/缺少源码节选校验；章节逐类导读、设计权衡、误区、检查清单、练习改为章节证据文案并移除 `职责一句话` 占位与逐章模板句；新增 `back_index.py` 生成完整层级索引与中文释义术语表；类型/函数/常量分表与公开入口计数对齐；新增回归测试、boltdb 确定性重生成与 boltdb/C/Rust/retype r9 基准。两次完整 LLM 受控复跑已完成（`data/tmp/benchmarks/plan125-llm-{a,b}.json`：A 5 章/2,037 非空行/678 坐标/门禁 10/11（`longform_rounds` 误拒 `freelist.pending`）、B 5 章/2,054 非空行/700 坐标/门禁 11/11，`book_score` 均 100、覆盖均 100%，盲评包 `data/tmp/plan125-blind/`）。仍开：两名独立盲评复评 ≥80、A 长文草稿真实标识符误拒与残留摘要词中截断修复。）

**现状**：plan-119 双盲人工评分未通过（两名评审 A/B 加权 41.0/95 与 47/95，远低于 80 阈值；架构准确性/覆盖/图示/样板维度低于门槛）：包与文件行数在章间矛盾且把单元跨度当文件行数、测试文件（`main_test.go`）计入源码规模与测试污染、依赖方向/被依赖断言与架构图相反、LLM 精读虚构 `Info`/`panicked`/`CompactCommand`/`BenchResults`/`batch` 机制、正文方法坐标错配到类型/另一方法行、长文句中截断与模板段逐章重复、`职责一句话`占位、`back/index.md` 空壳、`glossary.md` 条目少且缺中文释义/核心术语、图表类型/API 计数自相矛盾。

**动作**：统一源码规模统计口径（真实文件/包行数与文件数，排除测试文件或单列测试）；修正依赖方向/角色文案（内部 vs 标准库，项目包依赖图自洽）；让 LLM 精读使用完整方法体/证据并强制事实引用与不完整句检测，禁止把方法坐标指向类型声明行；去掉逐章复制的模板段或改为章节专属内容，补全索引与中文术语表定义；修正类型/函数/常量分类与公开入口计数一致性；新增回归测试与盲评复跑脚本。

**验收**：盲评缺陷逐项关闭并有证据/测试；重新运行两次完整 LLM 构建与两名独立盲评者评分，总分 ≥80 且无维度 <2、架构/覆盖 ≥3、样板 ≥3，自动门禁/稳定性通过。

**前置**：无

**事实位**：`docs/plan/blind-review-fixes/`。

#### `plan-126` 二次盲评暴露的数据口径、正文模板与流程覆盖整改
**状态**：进行中（已落地：统一依赖/公开入口/规模统计来源、`book_consistency` 一致性门禁、机制社区拆章与多章归属索引、Go 多跳/私有调用解析与 mechanism 覆盖指标、长文模板/事实/截断检测与确定性 fallback、图表/索引/术语表/检查清单整改及回归测试；两次完整 LLM 复跑已完成（`data/tmp/benchmarks/plan126-llm-{a,b}.json`，均 11/12 门禁、`book_score` 100、覆盖 100%、机制 268/268），盲评包 `data/tmp/plan126-blind/` 已备好；仍开：两名独立盲评复评 ≥80（待 blind re-score）、A 长文契约误拒 `DB.Begin`、B 一致性模板句与残留模板/截断/空项）。

**现状**：plan-125 修复后二次独立盲评仍未通过（两名评审 A/B 加权 63/70 与 51/56 折算 66.3/73.7 与 53.7/58.9，均低于 80）：外部依赖数 8 与源码 15/17 矛盾、`未记录生产调用路径/类型边` 与同章路径表冲突、单包按体量拆 4 章而非职责域、核心算法/流程（node split/spill/rebalance、Tx.Commit、meta.write、freelist/Cursor）缺长文、图例/表格截断与空信息图、类型表排名/排序不符、未导出方法计公开入口、跨章引用硬编码、检查清单空项/常见误区半句、index 重复/glossary 计数矛盾、15 块 longform 中 2–4 块退化为模板/截断及 Stats.Sub/Open/PageCommand 等事实错误。

**动作**：统一内外部依赖统计与截断说明；让路径表与“未记录”文案互斥且覆盖多跳流程；按职责域而非体量拆同包章节；补齐算法/提交流程长文与完整 evidence；清理图表/表格截断、排序/排名、未导出方法公开入口口径、跨章引用参数化、检查清单/误区空项；index 去重与 glossary 计数一致；增加 longform 模板退化/事实错误/截断检测与重写兜底。

**验收**：两次完整 LLM 构建与两名独立盲评复评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3，且上述事实/模板/统计缺陷有回归测试与证据。

**前置**：无

**事实位**：`docs/plan/blind-review-fixes-2/`。

#### `plan-127` 三次盲评暴露的算法深度、模板与契约残余整改
**状态**：进行中（已落地：通用 `ingest/mechanism_dossier.py` 机制/状态机档案、路径中间 `steps` 与 Go 字面量绑定、提示词/确定性 flows-tradeoffs 机制展开、`_llm_contract` 限定名与绝对断言/清理断言校正、`book_consistency` 模板窄化与占位/空标签/排序/事实/归属检查、词边界截断与 `：—` 清理及回归测试；确定性 r13 四语料 100 分/100% 覆盖/11/11 门禁（boltdb 2,740 非空行、机制 279/279、多跳 127）；两次完整 LLM 复跑已完成（`data/tmp/benchmarks/plan127-llm-{a,b}.json`，均 6 章/100% 覆盖/机制 279/279/`book_score` 100/判定门禁 11/11，但 `longform_rounds` 因机制坐标未入 `anchors` 白名单致 6/6 长文草稿拒收，两次 11/12），盲评包 `data/tmp/plan127-blind/` 已备好。仍开：修复长文机制坐标白名单回归与 ch2–5 空依赖列表、两名独立盲评复评 ≥80（待 blind re-score），未标完成。）

**现状**：plan-126 整改后三次独立盲评 A/B 均为 64/95（≈67.4/100，仍低于 80）：单维下限已满足，但算法/状态机深度不足（freelist pending/release/rollback、node split/rebalance/spill、DB.mmap 增长、inline bucket 仅有名词）、模板句/重复块仍偏高、Open 失败分支全部 close 等残留事实错误、ch-5 错误/断引用、表格/引文中词截断与空标题；自动侧 A 长文契约误拒 `DB.Begin`（1 error）、B `book_consistency` 把“共同构成”判模板 boilerplate（各 11/12），生成草稿拒收 18/78 与 9/81。

**动作**：从调用图/私有函数/多跳路径生成机制级流程与状态机段落（freelist/node/mmap/inline 等），扩展证据与提示词避免只点名；精简/参数化模板段并检测模板句与重复；事实核对修复 Open/ch-5 残留错误与引用；修长文契约对真实符号的误拒与一致性门禁模板误判；清理词截断/空标题/占位；补测试与确定性/LLM 复跑。

**验收**：两次完整 LLM 构建与两名独立盲评复评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3，自动门禁/稳定性全过且缺陷有回归测试。

**前置**：无

**事实位**：`docs/plan/blind-review-fixes-3/`。

**整改结果**：新增 `ingest/mechanism_dossier.py` 从多跳/私有调用链、不变量/失败与完整方法摘录生成机制档案并接入确定性证据/提示词（含 `freelist.pending/release/rollback`、`node.split/rebalance/spill`、`DB.mmap/grow`、inline bucket、`Tx.Commit` 写路径、`Cursor.seek/search` 证据）；`_base.resolve_paths` 记录中间 `steps`，Go 适配器补 `var x = &T{}`/`x = &T{}` 绑定使私有/helper 链可解析；提示词与确定性文案不再断言“各步失败都 close”。契约侧接受事实命名空间限定名（`DB.Begin`、`freelist.pending`）与事实/摘录引用，收窄“只有”等连接词误报并拒绝 `仅为…入口`/未证实清理断言；一致性门禁改用共享模板句模式（正常“共同构成”不误判），新增空标签/`：—`/未证实清理/单位表降序/最大类型与文件断言/跨章归属检查。表格按规模降序、导读排名单调、最小包按行数、跨章索引列全主责章；截断改边界裁剪（`50% bu` 等消除）并修正英文句号后空格；新增/扩展契约、机制、一致性与黄金锁测试；四语料确定性 r13 报告 `data/tmp/benchmarks/plan127-r13-{boltdb,c,rust,retype}.json` 均 100 分/100% 覆盖/11/11 门禁（boltdb 6 章/2,740 非空行/1,318 坐标/机制 279/279 多跳 127/句长 40.9/重复 2.4%；Rust 3,469 非空行、retype 2,818、C 1,123）。真实 LLM 两次复跑已完成（2026-12-19 北京时间）：A/B 均 6 章/2,921/2,926 非空行/157 节/21 图/50 表/1,421/1,409 坐标/63 行/90,767 与 115,434 token/¥1.525563 与 ¥1.678227/194.466s 与 191.791s，覆盖 100%、机制 279/279（多跳 127）、`book_score` 100、`book_consistency` 0 矛盾、`source_refs` 1,355/1,343 全有效；章节生成契约仅各拒 2 项（A `sort.Interface`/`CLI`，B `之首`+`MVCC`/未证实清理+`meta.pageSize`），较 plan-126 的 18/9 大幅下降，`：—`/`50% bu`/`sizes.The`/旧错值/占位/空标题均 0；但 `longform_evidence` 新增 `mechanisms` 证据后任务 `anchors` 未收录机制坐标，`longform_apply._citation_problems` 将 6/6 长文草稿全部判为 `citations absent from the evidence`（0 findings、评审未运行、`longform_rounds` 失败，两次 11/12），另残留 ch2–5「依赖协作关系」列 12 条却无条目；手稿副本 `data/tmp/plan127-book-{a,b}/`、盲评包 `data/tmp/plan127-blind/`（映射包外 `data/tmp/plan127-blind-mapping.json`）已备好，盲评复评仍待执行（待 blind re-score）。

#### `plan-128` 参照标定的机制优先成书方法重置
**状态**：进行中（已落地：通用参照目标模块 `ingest/reference_brief.py`（机制档案/数据结构/关键流程/经典设计/风险优先级 + `expected_sections`/`diagram_types`）；章节骨架改为机制叙事在前、表图作为支撑附录（首节 `机制总览` 由参照 brief 生成，`chapter_plan` 规划证据附带 `reference_brief`）；`design_fallbacks` 流程叙事改为机制档案先行；语言包/模板/配置 schema/用户手册同步（模板版本 6→7，新增 `generation.max_mechanism_overviews`、`quality.narrative_ratio_min`、`quality.mechanism_sections_min`）；`book_quality`/基准报告新增叙述/结构比与 `reviewer_readiness` 读数及窄测试；四语料确定性前后基准均 `book_score` 100、判定门禁 11/11（boltdb 2,828 行/叙述比 0.557/就绪 100，C 1,134/0.518/100，Rust 3,567/0.595/100，H2 脚手架 24,432/0.710/94）；方法文档 `docs/plan/reference-method/` 与 plan-127/quality-validation 取代说明已写。仍开：两次完整 LLM 复跑与节点盲评 ≥80、长文与生成契约残余误拒、旧书 `deep_dive` 模板迁移、H2 大仓长句问题评估。）

**现状**：plan-119～plan-127 的补丁式迭代把表格、索引与事实块堆在章节前半段，机制叙事被压到后半段，盲评长期停在 67–73 分；本次改为参照标定（外部参照书只作标定样例，不进入运行时）的机制优先成书，并以「快层断言 + 节点盲评」两层验证替代逐条补丁循环。第一评审节点已落地：参照 brief 派生机制/数据/流程/设计/风险优先级与章节结构期望，章首输出机制总览且包表/类型表/API 坐标/图示/依赖表移为支撑附录，确定性叙事以真实符号与 `文件:行号` 展开；`book_quality` 输出 `narrative_ratio`、`mechanism_sections`、`reviewer_readiness`；四语料确定性基准前后对比与残余风险记在主题文档。

**动作**：按 `docs/plan/reference-method/` 执行剩余评审节点：两次完整 `--generate llm` 复跑（记录草稿接受率、长文审稿、成本与耗时）与两名独立盲评（按 `benchmark-rubric.md` 门槛）；同步旧书模板版本并处理 `deep_dive` 旧占位引用；复核生成契约对真实符号/断言的少量误拒；评估长章句长与机制总览/长文内容重叠。后续补丁不再回到 plan-119～127 的旧式逐条整改循环，新缺陷按机制缺口立到对应主题或本项下。

**验收**：快层测试/ruff/架构/文档/配置/文件长度/plan 门禁绿且确定性四语料前后读数可复跑；评审节点层两次 LLM 复跑总分波动 ≤5、无新硬门禁失败，两名独立盲评总分 ≥80、无维度 <2、架构/覆盖 ≥3、样板 ≥3。

**前置**：无（与 plan-127 为并行轨道，共享树合入前先跑快层门禁）。

**事实位**：`docs/plan/reference-method/`；确定性报告 `data/tmp/benchmarks/plan128-{before,after}-{boltdb,c,rust,h2}.json`。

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

#### `plan-88` Kotlin 语言真实源码树验收
**状态**：待办。

**现状**：分析器与登记已具备（`ingest/languages/kotlin.py`，后缀 `.kt`，已提取 throw failures、assert/注释 invariants 与跨类 calls），但只有 `src/test/fixtures/mini-kotlin` 夹具与黄金锁，未在真实 Kotlin 项目树上跑过 `digest.py → outline.py → chapters.py`；本仓库只带被分析的 Java 树。

**动作**：取一棵结构清晰的 Kotlin 工程，把 `base.json [sources]` 指向它，跑 `digest.py → outline.py → chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每包有章归属；手稿里至少 20 处 `.kt:` 坐标通过核验。

**前置**：Kotlin 源码树接入

**事实位**：`docs/plan/kotlin-language/`；分析器 `ingest/languages/kotlin.py`，夹具 `src/test/fixtures/mini-kotlin`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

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
| plan-110 | LLM 用量与费用：调用汇总、会话累计与退出日志 | 已完成 · LLM 动作统一在 `actions.run` 末尾汇报本次 token（入/出）与估算费用（`plan-chapters` 等不再漏报，已有汇总行不重复）；`lib/_llm.py` 基于每本触达书的用量日志游标提供本次启动累计（切书/按请求选书自动登记新账本，含子进程调用）的紧凑/完整文本与安全降级；TUI 头部、Web 页与 `GET /api/usage` 展示启动以来累计；TUI/Web/CLI 启动取游标、退出时 `log_session_usage()` 追加 `LLM 本次应用启动到结束：…` 日志行（含 0 次调用）。主题文档：`docs/plan/llm-usage-reporting/` |
| plan-111 | 通用成书流水线与默认模板包 | 已完成 · 语言无关 `ingest/source_model.py`（包/单元/调用/依赖/失败/不变量/测试分类与重要性排序）+ 可选 Git 活跃度信号；`chapter_plan`/`outline`/`chapter_body` 接入实质单元排序与证据坐标，测试文件行与测试单元过滤，跨章引用按全书章节表解析、小节编号连续；`lib/_defaults/` 统一默认包（`book.toml.tmpl` 与完整基线种子，脚手架生成并通过 `config_schema`/`style_schema`/`baselines.py --check` 测试）；新增 `audit/source_coverage.py` 覆盖矩阵与 `core/review_rounds.py` 三视角审稿去重流水线；新增 `audit/book_score.py` 0–100 评分（合成高/低分与小/大形态回归；真实三仓基线 boltdb 92.5、bookwright src/python 87.1、h2 Java 主源码树 73.6）；活动 boltdb 书重生成并通过跨章引用/基线检查。主题文档：`docs/plan/generic-book-pipeline/` |
| plan-112 | 既有书的版本化模板同步 | 已完成 · `lib/_defaults/template-version.json` 声明模板包版本，`_config.template_version()` 读取，脚手架把当前版本写入新书 `book.toml [toolchain] template_version`；新增 `core/template_sync.py`（`--check`/`--dry-run`/`--force`/`--json` 与 importable `sync_book`/`render_summary`），`base.json`/`style.json` 仅补缺失键并保留书的 sources/paths/logging/budgets/阈值/术语/limits/自定义值，`templates.toml` 文本插入补缺失键并报告覆盖值，`language/<code>.json` 补缺失键，`baselines/` 只补缺失种子且不覆盖已有，`book.toml` 仅改 `template_version` 保留注释与章节；接入 `sync-templates` 动作（CLI `--force`、TUI 配置屏第 6 项、Web 按钮与 force 转发），登记 `config_schema` 与独立入口；`test_core_template_sync` 覆盖保守合并/幂等/dry-run/force/缺失与损坏配置/新书四门禁与动作分发，新书 `config_schema`/`style_schema`/`baselines`/`crossrefs` 全绿。主题文档：`docs/plan/template-sync/` |
| plan-113 | 当前书籍按打包默认重建 | 已完成 · 新增 `core/rebuild_book.py`（`rebuild_book`/`rebuild_current_book`/`render_summary`/`action` 与独立 CLI），拒绝未带 `force` 或非当前活动书；只保留书名、目录名、`[sources]` 的 `repo`/`src_main`/`languages` 与 `srcref/` 克隆，删除其余配置/模板/语言包/基线/手稿/state/tmp/cache/dist 后经 `core/scaffold.py` 重新生成占位书（版本 0.1、当前 `template_version`、无状态清单），失败时回滚原书与克隆，不写 `.github` 工作流也不改 `books/.active`；接入 `rebuild-book` 动作（CLI `--book … --force`、TUI 书籍管理屏第 5 项 `5/B` 带破坏性确认默认否并强制 `force`、Web 确认后转发 `force`），`test_core_rebuild_book` 覆盖保留字段/克隆/本地源路径/刷新/占位识别/拒绝/失败回滚/重复重建与容器布局，渠道与动作分发测试同步补齐；文档见 `technical.md`、`testplan.md`、`DESIGN-TUI.md`、`DESIGN-WEB.md` 与 CLI/TUI/Web/新书/配置手册。主题文档：`docs/plan/rebuild-book/` |
| plan-114 | 架构叙事与图示自动生成、默认深度提升 | 已完成 · 章内图示：新增 `ingest/architecture.py`，从章内包/单元/调用路径生成确定性的模块分层（或单包单元分组与外部依赖）图、关键调用路径图与核心类型协作图，显示列宽裁剪 CJK，输出含标题、ASCII 体、图注与 `示意：` 来源行；`chapter_body` 在模块版图/核心类型/阅读路径小节写入 `architecture-map`/`data-model`/`call-flow` 生成块，随 `--refresh-facts` 刷新并进入 marker 规划/白名单。全书总览：`outline.py` 新增 `overview`（非测试包摘要/依赖/行数/文件数与分层角色、全局排序实质单元、跨包代表性生产调用路径、不变量/失败计数与主题示例、单元/路径归属章），`ingest/overview_sections.py` 在首章生成 `全书架构总览` 小节与 `overview-packages`/`overview-architecture-map`/`overview-data-model`/`overview-call-flow`/`overview-highlights` 生成块，单包/单章/空清单安全，跨章类型按归属章指路。章节证据与经典设计：`ingest/design_sections.py` 构建证据上下文（实质单元摘要/API/坐标/源码摘录、代表性路径、不变量/失败、依赖角色），新增 `经典设计与风险要点` 小节与 `design-risks` 块，`architecture` 提示词（语言包+打包默认）要求符号/`file:line` 引用并走契约，关闭或失败时输出确定性综述、类型/路径表、风险要点与源码摘录。默认与模板：新模板 `overview_intro`/`overview_architecture_intro`/`overview_data_model_intro`/`overview_flow_intro`，`max_classes_per_package=6`、`max_walkthrough_units=6`，`section` 契约上限 1200、新增 `architecture` 契约（120–1200）与 `book.toml.tmpl [llm_tasks.tasks.architecture]`，语言包 `section` 扩到 300–1200 字并新增 `architecture` 提示词，模板包版本升至 3；`style_schema` 接受新键且兼容旧书缺键。活动 boltdb 书已同步模板包并以临时关闭 `ingest_prose` 的确定性模式重生成 5 章（首章 6 图/20 生成块，恢复 `ingest_prose=true`），图源/图示/空壳/跨章引用/基线门禁通过；完整 LLM 叙述可由用户 TUI `1-1` 重刷。测试覆盖全书 overview/图示/章节总览/经典设计/证据摘录/默认深度/提示词契约/脚手架与模板同步；更新 folder/technical/how-to-config/changelog；主题文档：`docs/plan/book-architecture/` |
| plan-116 | 规模感知章节规划与长文审稿修复编排 | 已完成 · 章节规划按规模缩放：`ingest/chapter_plan.py` 取消单包 4 章/多包 6 章硬上限，改为 `package_chapter_budget`（`max(4, min(12, ceil(substantive_units/6)))`，无单元以包数为底）与 `unit_chapter_budget`（`max(4, min(8, ceil(substantive_units/8)))`，均受 `MIN_CHAPTER_LINES=40` 行下限约束避免空壳章），其余包按同预算打包；多包章标题/简介汇总组内前两个实质单元摘要与角色并保证截断后唯一；`plan` 提示词与语言包按源码规模决定章数而非写死 2–6 章；64 单元单包→8 章、58 包×6 单元→12 章合成回归通过。长文编排：新增 `ingest/longform_evidence.py`（基于 outline/`design_sections`/`source_model` 输出 `architecture`/`flows`/`tradeoffs`/`section` 任务提示词事实、确定性回退与符号/坐标）与 `core/longform_rounds.py`（`--chapter`/`--section`/`--rounds`/`--dry-run`/`--json`，起草过 `_llm_contract` 与证据坐标白名单、证据外坐标拒收并回退、三视角逐字引用审校、带 findings 有界修复重试、跨视角/各轮去重、确定性只读报告写 `state/longform-report.json`，模型调用入账，不写手稿/基线/门禁结论），新增 `test_core_longform_rounds.py` 8 项与章节规划 3 项规模/下限/标题测试；活动 boltdb 书保持 5 章现状未重生成。主题文档：`docs/plan/longform-orchestration/` |
| plan-115 | 语义章节规划与长文证据叙事 | 已完成 · 章节规划证据与提示词：`ingest/chapter_plan.py` 的包/拆分单元证据新增角色、公开 API 数量与 API 名、单元摘要/坐标/调用关联、代表性调用路径（含坐标）、依赖目标角色、不变量/失败计数与示例（有界截断）；`plan` 提示词（语言包与打包默认）改为按架构叙事分组（全书总览/架构开篇、核心组件、数据模型、关键流程与算法、经典设计与权衡），要求叙事中文标题与引用证据的简介，仍输出四字段 JSON 并保持选择器唯一覆盖校验与确定性回退；确定性标题/简介使用前两个实质单元、摘要与角色，slug 与选择器不变。长文证据叙事：`ingest/design_sections.py` 证据上下文新增依赖边与单元 `call_degree`，单元拆分章按所选单元文件收窄路径；新增「关键流程与协作机制」与「经典设计与权衡」小节及独立 `flows`/`tradeoffs` LLM 任务（契约默认 400–1600 字，可由 `[llm_tasks.tasks.*]` 覆盖；提示词要求符号/`file:line` 引用），无 LLM 或失败时输出确定性流程/权衡叙述、调用路径表、依赖协作表、核心设计证据表与约束/权衡要点；`chapter_body` 写入 `flows-evidence`/`tradeoffs-evidence` 生成块并保持小节编号连续。默认与模板：语言包新增 `flows`/`tradeoffs` 提示词并更新 `plan`；模板新增 `flows_intro`/`tradeoffs_intro`；`style.json` 新增 `generation.max_flow_paths=8` 并登记 `config-schema`；`book.toml.tmpl` 新增 `flows`/`tradeoffs` 任务；打包模板包版本升至 4；活动 boltdb 书同步模板并确定性重生成 5 章（标题/简介更新、新增两节与生成块，恢复 `ingest_prose=true`），图源/图示/空壳/跨章引用/基线/坐标/断言依据门禁通过；新增/更新章节规划、章节小节/散文、提示词、契约、风格模板、脚手架与模板同步测试。主题文档：`docs/plan/semantic-longform/` |
| plan-117 | 长文审稿修复接入 LLM 生成后置流程与三渠道入口 | 已完成 · `core/actions.py` 在 `analyze(use_llm=True)`（占位首建与旧书确认重写）与 `replan_chapters()` 成功写章后，经新增 `core/ingest_report.py` 与 `core/longform_rounds.py` 有界审稿 API 自动跑长文起草—三视角审稿—有界修复（前 3 章、每章最多 3 个 longform 任务、总计 6 个任务，默认 1 轮，最多 3 轮），追加 `LLM 长文审稿：N 章，X 发现，修复 Y，Z 次调用（只读报告，不改手稿）` 与报告路径，异常非致命不改生成动作退出码；`book.toml [llm]` 新增 `longform_review`（默认 true）与 `longform_rounds`（默认 1）并登记配置表/写入新书模板，缺键旧书走默认，模板包版本升至 5；确定性 `analyze`/`analyze-refresh`/`analyze-markers` 不触发；新增独立 `longform-review` 动作贯穿 CLI/TUI 源屏第 5 行/Web 按钮（`LLM_ACTIONS`，计入用量）并写只读报告；扩展 actions/longform/config-schema/scaffold/template-sync/CLI/TUI/Web/menu 测试，同步技术说明、测试计划、文件夹地图、变更日志与配置/CLI/TUI/Web/脚本手册；活动 boltdb 书未重生成。主题文档：`docs/plan/longform-integration/` |
| plan-89 | Python 语言真实源码树验收 | 已完成 · 真实树 `data/tmp/python`（retype，`1dee748b`，MIT，本地只读快照未入库）完成 `digest → outline → chapters → check` 与 `book_benchmark --scaffold --generate deterministic`：共享发现先修剪 `.venv`/`build`/`vendor`/`node_modules`/egg-info 等产物目录，清单由 329 包/3,311 文件/1,268,556 行收敛为 20 包/139 文件/20,009 行（对应 `src/` 139 文件 `wc -l` 19,870 + 换行计数，无 `unparsed` 包）；Python 适配器补齐相对/绝对导入到项目包映射（含 `src.python.*` 包级依赖、去自依赖）、PascalCase 调用接收者（忽略全大写常量）、声明行锚点与黄金锁重记；基准 `python-retype-r6` 为 7 生产包/231 单元/249 API 覆盖 100%、`book_score` 96.2（唯一扣分为 `src` 包摘要提到 `src.test` 的测试污染误报）、门禁 9/9、`source_refs` 561/561、563 坐标，2 章/1,155 非空行/重复句比 0.5%。最新 `python-retype-r7-{a,b}.json` 两次独立脚手架一致（2 章/1,155 非空行/563 坐标/覆盖 100%/`book_score` 96.2/门禁 10/10）；并新增工具链自身 `src/python` 语料 `toolchain-r7-{a,b}.json`（258 `.py`/85,452 行，9 包/1,781 单元/1,862 API 覆盖 100%，1 章/4,334 非空行/3,776 坐标，`book_score` 92.0、门禁 9/10 `crossrefs` 单章失败），缺口与待修项记 `quality-benchmark/plan.md`。Kotlin 真实源码树验收项不在本项内、未提升其状态；Python 真实源码树验收对应本项。主题文档：`docs/plan/python-language/` |
| plan-90 | Rust 语言真实源码树验收 | 已完成 · 真实树 `data/tmp/rust`（toydb，提交 `386153f5c00cb1a88b1ac8489ae132674d96f68a`，Apache-2.0，工作区脏，本地只读不入库；排除 `target/` 后 49 个 `.rs` 文件、`wc -l` 15,501 行，分析器按换行+1 计 49 文件 / 15,550 行，12 个目录包/170 单元）完成 `digest → outline → chapters` 与 `book_benchmark --scaffold --generate deterministic` 两次独立复跑（`data/tmp/benchmarks/rust-toydb-det1.json`、`rust-toydb-det2.json`，`metrics` 逐项一致）：7/7 章（11 个生产包全部有章归属，`tests` 测试包不占章）、2,928 非空行（叙述 1,617/代码 653）、179 小节、22 图、51 表（476 表行）、1,089 坐标（散文 1,033 处 `.rs:` 引用、去重 464 处）、`source_refs` 1,033/1,033 有效（0 ambiguous/missing/offset）、覆盖 100.0%（11 包/122 公开单元/191 API）、`book_score` 100.0、门禁 10/10（含新增 `source_refs`）、重复句比 0.4%、耗时约 2.0s、LLM 0；Rust 适配器修复顶层 `fn` 单元与逐项声明跨度/API 归属、深度 0 项锚点与种类分类、`#[cfg(test)]` 屏蔽、`use`/`pub use` 完整模块路径依赖解析（去自依赖、忽略宏/类型/外部/测试导入）、包摘要 `mod.rs`/`lib.rs`/`#![doc]` 优先级与嵌套块注释/字符字面量边界，重记 `rust-inventory.json`；`audit/source_refs.py` 按路径后缀消歧重复基名并把 `ambiguous` 与 `missing`/`offset`/符号漂移纳入 JSON 与退出码，`core/book_benchmark.py` 纳入 `source_refs` 门禁；`data/tmp/rust` 来源/读数登记入 `benchmark-rubric.md`、`quality-benchmark/plan.md`（质量基准语料）、`testplan.md` 与 `rust-language/plan.md`；最新 `rust-toydb-r7-{a,b}.json` 两次独立脚手架一致（7 章/2,927 非空行/1,089 坐标/覆盖 100%/`book_score` 100/门禁 10/10，平均句长 86.8、练习 4/章、章长 341–503、术语 0）。主题文档：`docs/plan/rust-language/` |
| plan-123 | 生成书可读性与超大章质量打磨 | 已完成 · 术语表：新增 `ingest/back_glossary.py` 从 outline 包/单元摘要与章节实际文本生成有界条目（每章 6 条、总上限 480/上限 1200），无证据不造词，合并保留人工条目；`ingest/chapters.py` 章节生成后自动补全，脚手架骨架加自动补全说明。可读性：新增 `lib/_prose_format.py` 对生成散文与 `clean_reply` 做分句/折行（保护表格/围栏/标题/图注/内联 span/坐标/跨章引用标题），`lib/_prose_dedupe.py` 接归一化，确定性模板改短句并截断摘要与包清单；`lib/_sentences.py` 按列表项独立切句并让 `_mdutil.reference_only`/`long_line_prose` 跳过参考索引行与不可折源码路径行。章规划：`ingest/chapter_groups.py` 拆分过重依赖分量、平衡打包并合并薄桶，`chapter_plan` 调用后 64 章大书分布由 r7 Prometheus 272–1548（均 379）收敛为 291–855（均 412），Django 314–1010（均 509），SkyWalking 384–892（均 605），retype 由 2 章 127–1028 变为 6 章 321–529。长文审稿：`core/longform_rounds.py --apply`（默认只读）经 `core/longform_apply.py` 仅写入通过契约/引用复验的接受/修复文本，按内容摘要备份、运行 `source_refs`/`crossrefs` 门禁并在失败时回滚，报告保持确定性。复跑读数（复跑读数（`data/tmp/benchmarks/` 下前缀 `plan123-r8-` 的临时报告））：boltdb 平均句长 69.4→32.9、超长行 17→0、术语最少 0→6；C 107.2→29.5、6→0、0→6；Rust 86.8→32.4、66→0、0→6；retype 157.7→29.9、10→0、0→6；Prometheus 106.2→33.6、730→0、0→6；Django 144.1→33.8、845→0、0→6；SkyWalking 235.4→41.3、8846→6、0→6；四处最小语料与 Django/Prometheus 质量 `problems` 清零，SkyWalking 仅剩 6 条含超长源码路径的单行引用（阈值已可解释）；SkyWalking `source_refs` 仍因既有 `MemberClaim.method` 报错 9/10（r7 已知缺口，不属本项改动）。新增 `test_lib_prose_format.py`、`test_ingest_back_glossary.py`、`test_ingest_chapter_plan_scale.py` 与长文 `--apply` 四组回归。主题文档：`docs/plan/book-readability/` |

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
