# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 154`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-153，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 20 项：P1 12 项（**plan-153**、**plan-152**、**plan-128**、**plan-135**、**plan-148**、**plan-149**、**plan-100**、**plan-101**、**plan-118**、**plan-12**、**plan-121**、**plan-124**）、P2 1 项（**plan-120**）、P3 2 项（**plan-92**、**plan-93**）、P4 5 项（**plan-4**、**plan-6**、**plan-88** Kotlin、**plan-43**、**plan-50** 先决门槛为 `diagram_form` 保持 `ascii`，两项不排期）
单项的范围、验收与事实位只在本文维护；系统怎么搭见 `technical.md`，怎么验证见
`testplan.md`。

**陌生源码成书链路**：`plan-153` 是总目标，负责通用多语言/多书流水线与可复现评估矩阵（M1 评估底座→M2 单章→M3 整书→M4 陌生库→M5 多语言稳定性）；`plan-118` 提供统一基准协议、固定语料与确定性/代理读数；`plan-128` 以参照标定定义机制优先成书方法并承接最终两次付费 LLM 复跑与双盲验收；`plan-135` 修盲评暴露的机制/图示/可读性/一致性缺陷并维护质量门禁。

当前阶段与任务：M1 统一离线评估入口与固定语料矩阵已落地，M2 单章达标（BoltDB 第 3 章 recheck83 三评均值 84.2、中位 86.3，12/12 门禁）；继续由 `plan-152`/`plan-135`/`plan-148` 收口残余结构/可读性缺陷，`plan-149` 单章成本已按同口径复算达标（≤整书 1/4）；最终 `plan-128` 整书双盲 ≥80 与 `plan-153` M3/M4/M5 复验按预算闸门执行。

---

**状态词只有四个**：`待办`（P1–P4，按时机分档）、`进行中`（已有一部分落地，余下仍开放）、
`已完成`（当前版本，已完成内容可随时迁入当前版本目录）、`归档`（`docs/archive/` 下的历史计划）。一项完成后从待办表删除、
进「已完成」；已完成的行**随时**可迁入当前版本的归档目录，发布时再把剩下的整段
快照一并迁出——不写「已解决」「已处理」「待归档」等同义词。`已完成` 表按完成先后**追加到表尾**，不重排、不在表中间插行——
行序就是完成时间的记录，归档按原序搬移。状态行只写状态词本身（`**状态**：进行中` / `**状态**：待办`），
不附过程叙述；当前状态与阻塞点写入 `现状` 块。

## 当前迭代待办

### P1 — 当前待办（立即执行）

#### `plan-153` 通用多语言多书流水线与可复现评估体系
**状态**：进行中

**现状**：M1 评估底座已落地：`core/book_eval.py` 按固定语料 manifest 两次确定性运行并输出 `data/tmp/eval/` 报告，BoltDB 书 + Caddy 源码树两次一致（`outcome=ok`）；M2 单章已达成：BoltDB 第 3 章 recheck83 三评 77.9/88.4/86.3，均值 84.2、中位 86.3，无维度 <2、12/12 门禁、零拒收。当前缺口：M3 BoltDB 整书达标、M4 陌生源码库端到端验证、M5 多语言与多书稳定性待收口。

**动作**：按 `docs/plan/general-pipeline/plan.md` 继续 M3 整书达标 → M4 陌生源码库验证 → M5 多语言与多书稳定性；每阶段先离线验证、每轮唯一根因、付费预算硬闸门。

**验收**：固定语料两次确定性指标一致；BoltDB 单章与整书均 ≥80 且门禁/质量/一致性全绿；陌生源码库无需改工具链可跑通并产出可复评结果；多语言夹具与真实树稳定；无书专名硬编码与孤立手改手稿。

**前置**：无（复用现有语言适配器、夹具与 `plan-118`/`plan-128`/`plan-135`/`plan-148`/`plan-149` 产物）。

**事实位**：`docs/plan/general-pipeline/`、`data/tmp/eval/`、`data/tmp/plan148-recheck83/`、`src/python/ingest/languages/`、`src/python/audit/`、`books/`。


#### `plan-128` 参照标定的机制优先成书方法重置
**状态**：进行中

**现状**：机制优先目标由 `reference_brief` 派生，章内叙事小节先于支撑附录，图与表作为证据跟随解释；`book_quality`/`book_benchmark` 采集叙述、结构、图、重复与机制覆盖读数。单章已按 `plan-153` M2 达标（recheck83 三评均值 84.2、中位 86.3）；整书双盲验收待 `plan-149` 成本达标并按 `plan-153` M3/M4 执行。

**动作**：按 `docs/plan/reference-method/plan.md` 完成方法收敛；在 `plan-149` 成本达标后执行整书付费复跑与两名独立盲评；整书验收后按 `plan-153` M4 在陌生源码库复验，不写书专名、不手改稿件；最终验收仍以整书盲评为准。

**验收**：快层测试、配置、文档与计划门禁绿；两次 LLM 复跑 `book_score` 100、门禁 12/12、覆盖 100%，生成契约无误拒；两名独立盲评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3；陌生源码库按 `plan-153` M4 复验并产出可复评报告。

**前置**：`plan-153` M1/M2 评估底座已完成；`plan-149` 成本达标；付费调用需用户逐轮预算内确认。

**事实位**：`docs/plan/reference-method/`。

#### `plan-135` 盲评缺口整改：机制深度、图示与自洽性
**状态**：进行中

**现状**：图示入向/分层、表行数与编号、术语定义/锚点、去重与因果叙述的门禁及负面测试已覆盖；第 3 章 recheck83 复评达标（三评均值 84.2、中位 86.3，12/12 门禁、`book_score` 100、覆盖 100%、质量 `problems=[]`），`rf-476` 已修复；剩余：整体 `narrative_ratio` 0.422、逐章最低 0.368（未达 ≥0.45），以及 §3.5.2 事实表可读性、图 3-1/3-2 信息重叠与路径条数口径、注释摘录截断与符号命名口径仍待收口。

**动作**：按 `docs/plan/blind-review-remediation/plan.md` 收口上述剩余缺陷并固化门禁/负面测试；每类在 `plan-153` M1 离线评估下按单一根因类别验证，再由 `plan-148` 复评。

**验收**：整改落在工具链或打包模板文件；重建 BoltDB 的 `READ_CODES` 0、逐章与整体 `narrative_ratio` ≥0.45、`mechanism_depth_percent` 100%、`audit_exercises` 默认通过、`file_length` 清零；受控单章复评保留三评原始记录，均分/中位 ≥80 且无维度 <2、架构/覆盖/样板 ≥3；评估口径与回滚纪律按 `plan-153` M2。

**前置**：`plan-153` M1 评估底座；依赖 `plan-152` 的结构整改与 `plan-148` 复评；最终双盲验收在 `plan-149` 完成后执行。

**事实位**：`docs/plan/blind-review-remediation/`、`rf-476`。

#### `plan-152` 生成器结构整改：跨节去重、图示协作者与计数单一来源
**状态**：进行中

**现状**：第 3 章 recheck83 三评均值 84.2、中位 86.3，12/12 门禁、零拒收；剩余结构问题集中在 §3.5.2 事实表 `<br>` 大单元格可读性、图 3-1/3-2 信息重叠与路径条数口径、注释摘录截断与符号命名口径。

**动作**：在工具链层按单一根因类别继续结构整改：§3.5.2 事实表拆分为可扫读摘要、系统地图与类型协作图去重并补信息增量、非核心公开入口行为均衡、复用跨节事实单源与内容层门禁回归；每类先离线对比当前候选快照 `data/tmp/plan148-recheck83/`，无回退才提交；完成后交 `plan-148` 复评。

**验收**：`book_quality` / `book_consistency` 零问题；确定性重建 12/12 门禁；上述缺陷在复评中不再出现且对照第 3 章当前基线无回退；新增判据与回归全绿；不消耗书级配置改动；三评复评目标按 `plan-148`。

**前置**：`plan-153` M1 评估与离线对照；评审协议见 `docs/managements/benchmark-rubric.md`；与 `plan-148` 复评衔接。

**事实位**：`docs/plan/generator-structure/`、`data/tmp/plan148-recheck83/`。

#### `plan-148` 单章评审与质量闭环
**状态**：进行中

**现状**：第 3 章 recheck83 三评 77.9/88.4/86.3，均值 84.2、中位 86.3，无维度 <2、架构/覆盖/样板 ≥3；受控运行 `acceptance` 五项全真、12/12 门禁、零拒收；剩余：缺陷分流与回归归因按 `plan-135`/`plan-152` 收口后结项。

**动作**：对完整评审包按同一 sha256 做三评独立评审（三评记录含原始分数与方差）；缺陷按「测量偏差 / 生成缺陷 / 门禁缺陷」分流回夹具与 `plan-135` 门禁；修复后复评并保留原始评分与差异归因；复评按 `plan-153` M2：先离线验证，单次付费仅在三评记录与回滚条件写死后执行。

**验收**：三评独立评审输入 sha256 一致、原始评分与方差落盘可复现；缺陷全部有名有归因并有对应测试/门禁；复评平均/中位 ≥80/100、无维度 <2 且架构/覆盖/样板 ≥3（仅高于基线不足以放行），否则缺陷回 `plan-135` 修复后复评；付费前写死预算与停止条件，均分不升或回退立即回滚；不消耗额外付费额度（评审材料来自已生成包）。

**前置**：`plan-153` M1/M2 评估底座；依赖 `plan-135`/`plan-152` 缺陷修复；评审协议见 `docs/managements/benchmark-rubric.md`。

**事实位**：`docs/plan/review-quality-loop/`、`docs/managements/benchmark-rubric.md`、`data/tmp/plan148-recheck83/`。

#### `plan-149` 单章成本与规模达标
**状态**：进行中

**现状**：`audit/cost_audit.py` 已提供同架构/同配置/同计价口径的账目比对（provider/model/display_currency/未定价与账目 sha256；支持无 `kind` 的整书 usage 账目）与 `--report`/`--budget`/`--out` 证据复算，`controlled_run` 付费前强制预算上限。已用 `plan148-recheck83` 第3章账目复算 ≤整书 1/4：单章 0.734857 CNY（20 次、33,367 token）对整书单次运行账目 3.529318 CNY 比值 0.2082（`quarter_bound=0.882329`），对同书全量账目 50.219997 CNY 比值 0.0146，两侧同 provider/model/CNY 且零未定价；预算 1 元/40 次内、零拒收零拒绝、12/12 门禁。证据与命令见 `docs/plan/cost-scale/plan.md`；剩余前置为 `plan-148` 结项与 `plan-153` 评估报告写入预算/回滚条件。

**动作**：在 `plan-148` 达标后把同口径成本账目交回 `plan-128/135`；任何付费动作前先写死预算与停止条件。

**验收**：单章成本与整书成本按同一配置/计价口径可复算，≤整书 1/4 有账目或逐章模型支撑；调用数/拒收数/预算停止条件有记录；无未授权付费调用；每轮预算上限/调用数/回滚条件写入 `plan-153` 评估报告，超限即停；达标后才允许整书盲评。

**前置**：`plan-153` M1 统一成本账目；`plan-148` 达标；复用受控运行账目。

**事实位**：`docs/plan/cost-scale/`、`data/tmp/benchmarks/`、`data/tmp/plan148-recheck83/`。

#### `plan-100` Java 解析保障与共享词法基座
**状态**：进行中

**现状**：共享 `_syntax.py` 词法扫描/规则注释/不变量行与 Java 黄金锁 `java-rules`/`java-edge`、真实 H2 树 digest 对账已具备，Java 接入共享不变量词表与规则判定，其余语言复用同一底座。当前缺口：文档块与失败原因抽取尚未沉淀为可配置底座，真实树与边界回归待补。

**动作**：把 Java 的文档块/失败原因抽取能力沉淀为可配置底座，补 Java 真实树与边界回归；文档契约与能力矩阵在 `plan-92`/`plan-93` 收口。

**验收**：Java 输出对真实树与黄金锁稳定，共享底座单测通过，其他语言可切换适配器且无语言硬编码；Java 真实树/黄金锁读数纳入 `plan-153` M5 多语言矩阵。

**前置**：无

**事实位**：`docs/plan/java-foundation/`。


#### `plan-101` 启动器与渠道使用习惯兼容
**状态**：进行中

**现状**：`scripts/_python.sh`/`_python.ps1` 统一解释器解析（`PYTHON` 覆盖 → `.venv` 优先 → 自动 bootstrap → 带提示回落 PATH 解释器）；`launch`/`bookctl`/`check` 等 `.sh`/`.ps1` 包装共用该规则并转发参数与退出码；`core/book_choice.py` 支撑 TUI/CLI/Web 多书呈现，单书免参数直启，多书无选择时交互终端出选书屏、非交互列书目并以 2 退出且无 traceback；启动与契约测试覆盖缺 venv 提示、多书选择与 `.ps1` 静态/模拟契约。当前缺口：`plan-153` M4 新书脚手架与启动入口复验。

**动作**：核对 `launch`/`bookctl`/`check` 的 `.sh`/`.ps1` 回退与转发规则；补 Windows 启动冒烟与脚本契约测试；复核文档说明。

**验收**：单书 checkout 原命令无需改参数可直接启动；缺 venv 有解释器即可运行并提示；多书只在需要选择时提示，无 traceback；`plan-153` M4 新书脚手架与启动入口复验通过。

**前置**：无

**事实位**：`docs/plan/launcher-compat/`。


#### `plan-118` 陌生仓库成书质量基准与迭代打磨
**状态**：进行中

**现状**：评估协议、固定语料、确定性/LLM 报告采集与评分量表已建立，机制事实/读者失败读数进入 `metrics.quality`；单章两级口径与 64.2/100 可比基线可用；M1 固定语料 BoltDB+Caddy 两次一致（`outcome=ok`），BoltDB 第 3 章 recheck83 三评均值 84.2、中位 86.3。当前缺口：按固定语料维护基线，SkyWalking 完整复验见 `plan-120`，整书基准尺子口径与最终整书验收归 `plan-128`/`plan-153`。

**动作**：维护 `docs/plan/quality-benchmark/plan.md` 的协议与语料基线；按同一快照与门禁集重跑确定性基准并更新报告；单章复评口径由 `plan-148` 输入，最终整书验收归 `plan-128`。

**验收**：评估协议与评分表可复跑、语料只落 `data/tmp/`；多语言报告可对比且重复实验读数稳定；机制事实/读者失败读数进入报告；产物可直接被 `plan-153` M1 复跑并纳入固定语料清单。

**前置**：无。

**事实位**：`docs/plan/quality-benchmark/`。

#### `plan-12` C 语言源码解析（源码树 → 书）
**状态**：进行中

**现状**：分析器与登记已具备（按目录切包、头文件声明与非 `static` `.c` 顶层函数定义即 public、`static` 函数私有、引号 `#include` 解析、单元行数为声明跨度、文件摘要只取首部注释；清单/大纲、failures/invariants 与 calls 可用）；真实 C 树 `data/tmp/c` 确定性基准覆盖 100%/`book_score` 100/门禁 10/10，C 回归测试通过。当前缺口：单文件内单元跨章分章、私有类型正文展示、空包 `—` 占位行与预处理/宏边界。

**动作**：在真实 C 树上继续补齐剩余缺口：扩展头文件原型与 `.c` 定义覆盖边界；评估单文件内单元分章与空文件包过滤对通用章节规划的影响；补齐预处理/宏边界夹具后更新黄金锁。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每个包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验；C 真实树读数与夹具纳入 `plan-153` M5 多语言矩阵。

**前置**：本地 C 验证树 `data/tmp/c`（不入库）；C 语言包已具备。

**事实位**：`docs/plan/c-language/`；分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。


#### `plan-121` 工具链自身语料自审缺陷整改
**状态**：进行中

**现状**：自书语料（bookwright `src/python`）的连通拆分、`source_names` 自引用/`src` 前缀豁免、测试过滤、Unit API 截断、`__future__`/root 依赖、Python 类/成员引用索引、`excerpt` 换行、`content_depth.owner_map` 与 `_prereq.owners_from` 同源、摘要括号截断均已具备，`book_consistency` violations=0。当前缺口：两次自书确定性基准复核与全量离线门禁收口。

**动作**：补两次自书确定性基准复核并记录覆盖/得分/质量缺口，收口全量离线门禁；相关单测与门禁保持绿。

**验收**：工具链自身语料两次确定性基准 metrics 一致、≥2 章且 crossrefs 通过；`book_consistency` 检查通过；覆盖/得分/质量缺口完整记录；`check_architecture` 在自书下不误报；相关单测与门禁绿。

**前置**：无

**事实位**：`docs/plan/self-corpus-fixes/`。


#### `plan-124` 多语言适配器边界补齐
**状态**：进行中

**现状**：Rust 提取路径限定关联调用、模块限定函数与 turbofish（含后置 turbofish 与嵌套泛型参数），不提取实例方法与裸函数调用；Java 覆盖嵌套/抽象方法、Builder 接收者、文本块 assert 排除与字段接收者（含注解/限定字段、`this.field.method()`），不做构造器/静态工厂链式推断；C 覆盖调用边、测试/非生产头文件隔离与私有类型可见性，单文件分章与占位等属呈现层限制；Python 覆盖条件/嵌套导入与包前缀解析；真实语料基准尚未重跑。

**动作**：按语言适配器逐项补调用边、声明解析、包/模块归属、可见性与边界测试，更新黄金夹具与真实语料基准；保持语言无关公共模型。

**验收**：各语言真实语料基准覆盖率/门禁/质量稳定，适配器边界测试与 golden 更新；已知缺口清单逐项关闭或记录为明确产品限制；各语言真实语料双次确定性读数纳入 `plan-153` M1/M5 评估矩阵。

**前置**：无

**事实位**：`docs/plan/adapter-boundaries/`。


### P2 — 下一阶段就绪（条件满足即开工）

#### `plan-120` SkyWalking 大型 Java 语料复验
**状态**：待办

**现状**：`data/tmp/skywalking` 已登记 plan-118 压力语料与探测读数（64 章、35,400 非空行、覆盖 100%、`book_score` 100），尚未完成完整复跑与质量复核。

**动作**：按确定性协议对 SkyWalking 跑两次独立基准，确认 source_refs/其他门禁、覆盖率、得分、耗时/内存、64 章内容体积与质量读数；记录报告与缺口。

**验收**：两次 metrics 一致、门禁全过、无超时/崩溃、覆盖 100%、source_refs 引用零缺失/偏移/歧义（或说明合法基线）、报告与缺口写入 quality-benchmark plan；SkyWalking 报告纳入 `plan-153` M1/M5 语料矩阵。

**前置**：无

**事实位**：`docs/plan/skywalking-validation/`。


### P3 — 预期实施，有空时安排

#### `plan-92` 通用文档块与事实语义契约
**状态**：待办

**现状**：文档摘要、failures 的 mode/reason、invariants 的 kind 在各适配器各自实现，语义与截断规则不统一。

**动作**：把文档块提取形状、failure/invariant 行字段与截断规则抽象进共享底座；各语言只提供本语言语法规则。

**验收**：所有语言事实行满足统一 schema；文档摘要缺失/存在各有黄金夹具；共享底座有独立单测；各语言事实行契约纳入 `plan-153` M5 多语言矩阵断言。

**前置**：无

**事实位**：`docs/plan/fact-contract/`。


#### `plan-93` 多语言适配器能力矩阵与注册表治理
**状态**：待办

**现状**：各适配器能力参差（包/可见性/依赖/失败/不变量/调用/文档），没有按语言的可见能力矩阵。

**动作**：登记每语言能力矩阵并在测试按矩阵断言；注册表继续作为唯一语言入口，digest/文档/测试不出现语言特判。

**验收**：能力矩阵与实测一致，新增语言只改配置与适配器即可被测试发现并纳入断言；架构门禁不出现语言硬编码；能力矩阵结果纳入 `plan-153` M5 多语言矩阵。

**前置**：无

**事实位**：`docs/plan/adapter-matrix/`。


### P4 — 先决门槛未过，暂缓

#### `plan-4` 语言包扩展（第二语种）
**状态**：待办

**现状**：先决门槛未过：第二语种的手稿尚不存在，换掉语言包后没有真实语种的正文可验证「双语等价性」；`data/language/` 目前只有 `zh.json`。图号标签与分隔符已由语言包 `figures` 段提供，其余取词仍在脚本里。

**动作**：按 `docs/plan/language-pack/` 分阶段推进（判据取值改造 → schema 冻结 → 第二语种包与骨架 → 双语等价性判据 → 产物与交付）：先把取词从脚本挪进语言包且中文版行为零变化，再上第二语种。

**验收**：第二语种可构建；章节数与图号与中文版逐一对应；`structure.py` 绿；判据脚本里不出现语种字面量，缺字段回退可见且有断言；第二语种基线纳入 `plan-153` M5 多语言矩阵。

**前置**：第二语种的源码树与读者需求

**事实位**：`docs/plan/language-pack/`；语言资源在 `data/language/`；读取入口见 `technical.md` §3.3。

#### `plan-6` 图示升级（ASCII → 结构化图）
**状态**：待办

**现状**：判据已齐（`diagrams.py` 计图片型图源、PDF 侧认矢量、EPUB 侧 `IMAGES` 判据＝图片资源数 == 合并稿图片引用数）；`ch7` 四张试点图已以资产形态入书，三个出口与 `diagrams.py`、`figures.py` 全绿。未决两条：载体（SVG／位图／布局引擎自绘）与随之而来的验证方式（`verify_pdf` 只认文字层与字体）没定。确定性生成仍走 ASCII，受 `ascii_max_cols` 与 `diagrams.py` 约束。**决策**：`diagram_form` 保持 `ascii`，因为重画/生图会丢失字段、方法与旁注信息。

**动作**：按 `docs/plan/diagram-upgrade/` 分阶段推进（门禁判据先行 → HTML → PDF → EPUB → 试点），先定载体与画法两条，再定下一批范围。

**验收**：换图后 `diagrams.py`、`figures.py`、`verify_pdf.py`、`verify_epub.py` 均绿且每条新判据都有能红的用例；图号引用不变；`make.py check` 与 `deliver` 全绿。

**前置**：重返条件：结构化渲染在抽检章上 `text_coverage ≥ 0.98` 且不丢字段／方法／旁注

**事实位**：`docs/plan/diagram-upgrade/`；图注体例与图号规则在 `../manuals/how-to-write.md` §14，图号唯一与连续由 `audit/structure.py` 判定、图注词表与长度由 `audit/captions.py` 判定。

#### `plan-88` Kotlin 语言真实源码树验收
**状态**：待办

**现状**：分析器与登记已具备（`ingest/languages/kotlin.py`，后缀 `.kt`，已提取 throw failures、assert/注释 invariants 与跨类 calls），但只有 `src/test/fixtures/mini-kotlin` 夹具与黄金锁，未在真实 Kotlin 项目树上跑过 `digest.py → outline.py → chapters.py`。

**动作**：取一棵结构清晰的 Kotlin 工程，把 `base.json [sources]` 指向它，跑 `digest.py → outline.py → chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每包有章归属；手稿里至少 20 处 `.kt:` 坐标通过核验；Kotlin 真实树读数纳入 `plan-153` M5 多语言矩阵。

**前置**：Kotlin 源码树接入

**事实位**：`docs/plan/kotlin-language/`；分析器 `ingest/languages/kotlin.py`，夹具 `src/test/fixtures/mini-kotlin`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

#### `plan-43` 图的版式、线条与字体：按印刷技术书重做
**状态**：待办
**算力**：中——只改 `lib/svgfigures.py` 的排版（字体栈、按字数换行、框宽自适应、字重），不动手稿；代价是逐张位图目视核对。

**现状**：可读性底线已达标（近黑文字、灰色 1.2px 框线、单一强调色、`--contrast` 门禁）；与已出版技术书的插图规范仍差在标签：等宽字体、长标签截断到 46 字符、框宽固定、无换行与字重区分。**本书 `diagram_form = ascii`，交付链路不读 SVG**：本项改完读者看不到变化。

**动作**：标签改无衬线字体栈（`DejaVu Sans` + `Droid Sans Fallback`／`Noto Sans CJK SC`，生成时 `fc-match` 探测并回落报告）；按字数换行、框宽自适应、留白 8px、行距 1.4；父节点加粗、仅主路径用强调色；等宽字体只留给 ASCII 派生图。

**验收**：结构图标签为无衬线字体栈、不截断（46 字符上限取消，按字数换行）、字号 ≥11pt——三条都能从生成的 SVG 直接读（字体族、标签全文、`font-size`）；`--contrast` 绿；逐页位图比对显示层级可辨；矢量逐字图列对齐不变。

**前置**：**`diagram_form` 是否切到 `image`**——已决定不切，保持 `ascii`（生图丢细节，ascii 保留的信息更全）；本项不排期。若将来重议，切形态的顺序：`plan-50` 引用外移 → 整批 `--regenerate` → 本项（版式）→ 重记 `figure-assets` 基线。

**事实位**：`docs/plan/figure-design/`。

#### `plan-50` 把 360 行隐藏图片引用与资产移出手稿
**状态**：待办
**算力**：中——改的是图的装配链路（引用行与 ASCII 备选分离、构建期注入）＋ manifest 一致性；359 行引用要一次性搬动，牵动 `diagram_assets`／`_mdfigures` 与切换验证。

**现状**：手稿里有 **359 行** `![…](assets/diagrams/…)`（约 28 KB）与 3.2 MB 资产，是为「一行切换」留的。ascii 形态下合并稿里的图片行是 0，读者看不到它们；代价在维护面：每次图号重排或图注改名都要连带改这些行，密度类读数还带 0.8% 的噪声。

**动作**：把图片引用与 ascii 备选体分文件存放（或构建期由 manifest 注入），手稿只留 ascii 围栏；切换形态仍是一行配置。

**验收**：手稿中没有渲染期不可见的图片引用行；`diagram_form` 切换仍只需改一行；图号重排不再需要改动手稿里的图片行。

**前置**：**与 `plan-43` 同一个 `diagram_form` 决定**——已决定不切 `image`，保持 `ascii`，本项不排期；若重议则顺序是 `plan-50`（引用外移）→ 整批 `--regenerate` → `plan-43`（版式）。

**事实位**：`docs/plan/hidden-image-refs/design.md`、`manuscript/diagram_assets.py`、`lib/_mdfigures.py`、`books/<书标识>/meta/figure-manifest.json`。

## 已完成

| # | 项 | 验收 |
| --- | --- | --- |
| plan-102 | 工具链文档：松耦合约束与架构说明（`docs/plan/doc-architecture/`） | 管理文档与用户手册无过期路径/命令/行为描述；每条需求有判据行；`doc_drift`/`requirement_trace`/`doc_registry` 全绿；文档同步覆盖通用流水线与 M1 评估入口 |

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
