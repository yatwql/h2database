# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 150`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-149，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 25 项：P1 17 项（**plan-128**、**plan-135**、**plan-142**、**plan-143**、**plan-144**、**plan-145**、**plan-146**、**plan-147**、**plan-148**、**plan-149**、**plan-100**、**plan-101**、**plan-102**、**plan-118**、**plan-12**、**plan-121**、**plan-124**）、P2 1 项（**plan-120**）、P3 2 项（**plan-92**、**plan-93**）、P4 5 项（**plan-4**、**plan-6**、**plan-88** Kotlin、**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，已决定保持 `ascii`：当前生图丢细节、ascii 保留的信息更全，故两项不排期）
单项的范围、验收与事实位只在本文维护；系统怎么搭见 `technical.md`，怎么验证见
`testplan.md`。

**陌生源码成书链路**：`plan-118` 提供统一基准协议、固定语料与确定性/代理读数（尺子）；`plan-128` 以参照标定定义机制优先成书方法并承接最终两次付费 LLM 复跑与双盲验收；`plan-135` 修盲评暴露的机制/图示/可读性/一致性缺陷并维护质量门禁；`plan-141` 是付费复跑前的离线闸门（契约/回放/真实语料/长文/模板），已完成。系统化实施按五段串行链推进：`plan-145` 失败特征化（离线冻结真实失败样本与分类）→ `plan-146` 契约/提示词闭环（用真实拒收样本做黄金回归，零付费）→ `plan-147` 单章纵向切片（一次付费，验收=零拒收+12/12+作用域零泄漏+完整评审包+预算内）→ `plan-148` 单章评审与质量闭环（同包双评审、缺陷分流回夹具与 `plan-135` 门禁、复评）→ `plan-149` 成本与规模达标（同口径可复算账目证明 ≤整书 1/4）。依赖边界：`plan-145→146→147→148→149` 为硬串行；`plan-148` 的缺陷回路可回到 `plan-146` 与 `plan-135` 修复后重评，`plan-135` 的门禁整改可与 145/148 并行，但整书最终验收仍等 `plan-149`；`plan-118` 不阻塞本链，只提供尺子并吸收 `plan-145` 失败读数与 `plan-148` 复评校准；`plan-142/143/144` 作为能力事实位分别在 `plan-147/148/149` 通过前不结项；`plan-128` 是整书最终验收，硬前置为 `plan-145→149`（含单章复评 ≥80）；`plan-135` 的最终双盲验收后置于 `plan-149`；141 的回放/契约资产由 145/146 扩展。

---

**状态词只有四个**：`待办`（P1–P4，按时机分档）、`进行中`（已有一部分落地，余下仍开放）、
`已完成`（当前版本，已完成内容可随时迁入当前版本目录）、`归档`（`docs/archive/` 下的历史计划）。一项完成后从待办表删除、
进「已完成」；已完成的行**随时**可迁入当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时再把剩下的整段
快照一并迁出——不写「已解决」「已处理」「待归档」等同义词。`已完成` 表按完成先后**追加到表尾**，不重排、不在表中间插行——
行序就是完成时间的记录，归档按原序搬移。状态行只写状态词本身（`**状态**：进行中` / `**状态**：待办`），
不附过程叙述；当前状态与阻塞点写入 `现状` 块。

## 当前迭代待办

### P1 — 当前待办（立即执行）

#### `plan-128` 参照标定的机制优先成书方法重置
**状态**：进行中

**现状**：机制优先目标由 `reference_brief` 派生，章内叙事小节先于支撑附录，图与表作为证据跟随解释；`book_quality`/`book_benchmark` 采集叙述、结构、图、重复与机制覆盖读数。当前整书双盲 63.2/100、65.3/100，未达 80；根因是机制段仍由确定性模板生成、LLM 只写少量草稿，且单章运行仍有契约拒收回退与内容缺陷。

**动作**：按 `docs/plan/reference-method/plan.md` 完成方法收敛；先完成 `plan-145`→`plan-149` 的失败特征化、契约闭环、单章切片、评审闭环与成本达标，再经 `plan-141` 闸门执行整书付费复跑与两名独立盲评；最终验收仍以整书盲评为准。

**验收**：快层测试、配置、文档与计划门禁绿；两次 LLM 复跑 `book_score` 100、门禁 12/12、覆盖 100%，生成契约无误拒；两名独立盲评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3。

**前置**：`plan-141` 已完成；硬前置为 `plan-145`→`plan-146`→`plan-147`→`plan-148`→`plan-149` 全部完成（`plan-142/143/144` 随之结项）；付费调用需用户逐轮预算内确认。

**事实位**：`docs/plan/reference-method/`。

#### `plan-135` 盲评缺口整改：机制深度、图示与自洽性
**状态**：进行中

**现状**：机制深度、图示真实性、读者视图、共用的句级/概念/清理断言规则、术语对照章号化与 `cross_chapter_template_lines` 门禁均已具备；BoltDB 确定性重建 `book_score` 100、覆盖 100%、质量 `problems=[]`、离线代理通过。当前整书双盲 63.2/100、65.3/100，未达 80；阻塞点是机制深度/可读性/一致性缺陷（`rf-452/453/454`）与单章叙事比未达 ≥0.45。

**动作**：按 `docs/plan/blind-review-remediation/plan.md` 收口残余单章叙事比与盲评项；生成缺陷由 `plan-146` 夹具与 `plan-148` 缺陷分流回本项门禁修复；单章验收与成本由 `plan-147/149` 完成后，再经 `plan-141` 闸门执行双盲评。

**验收**：整改落在工具链或打包模板文件；重建 BoltDB 的 `READ_CODES` 0、逐章与整体 `narrative_ratio` ≥0.45、`mechanism_depth_percent` 100%、`audit_exercises` 默认通过、`file_length` 清零；两次付费复跑 `book_score` 100、覆盖 100%、12/12、长文 0 errors，两名独立盲评 ≥80 且无维度 <2、架构/覆盖/样板 ≥3。

**前置**：`plan-141` 已完成；门禁整改可与 `plan-145/148` 并行，最终双盲验收在 `plan-149` 完成后执行。

**事实位**：`docs/plan/blind-review-remediation/`、`rf-437`、`rf-438`。

#### `plan-142` 机制段模型重写与单章生成架构
**状态**：进行中

**现状**：章节单元 selector 隔离、机制事实注入、契约校验/回退、离线回放与通用 `--chapter` 可用，离线 replay/单测全绿；真实单章运行（`data/tmp/plan144-controlled-ch3-r3/`）12/12 门禁通过但仍有 5 份草稿拒收（mechanism/architecture/flows），并暴露小结错章/归属错标/伪代码/截断/重复；离线可修项有回归测试覆盖，真实 LLM 复跑与盲评待补。

**动作**：按 `docs/plan/llm-mechanism-rewrite/plan.md` 维护生成架构事实位；真实失败特征化、契约/提示词闭环与单章验收分别由 `plan-145/146/147/148` 执行。

**验收**：真实单章 LLM 输出通过契约且机制段无模板墙/错章/伪代码/重复、评审达到可比基线以上；相关单测与门禁通过。

**前置**：`plan-145/146/147/148` 的串联验收；复用 `plan-141` replay 与 `plan-118` 口径。

**事实位**：`docs/plan/llm-mechanism-rewrite/`、`data/tmp/plan144-controlled-ch3-r3/`。

#### `plan-143` 单章试点验证协议与评审包自包含
**状态**：进行中

**现状**：单章评审包含术语表、被明确引用章节只读快照、书级地图/目录与完整源码快照（默认不截断），输入清单有 sha256；`benchmark-rubric.md` 区分单章诊断与整书终验两级口径；单章可比基线 64.2/100。当前阻塞点：内容修复后的完整单章包尚未复评，待 `plan-147/148` 承接。

**动作**：按 `docs/plan/single-chapter-pilot-protocol/plan.md` 扩展通用单章评审包（目标章+源码+术语表+被引用章节快照/目录）；修订 `benchmark-rubric.md` 定义单章诊断与整书终验两级口径；固定双评审/记录模板；复核单章结果中的测量偏差与真实缺陷。

**验收**：通用评审包生成测试通过且不泄露报告/评分/他评；评分表/`plan-118` 口径更新；两次独立单章评审输入一致、记录可复现；复核报告区分偏差与真实缺陷；不消耗付费额度。

**前置**：`plan-118` 基准协议；`plan-147` 生成完整单章包后由 `plan-148` 复评。

**事实位**：`docs/plan/single-chapter-pilot-protocol/`、`docs/managements/benchmark-rubric.md`、`audit/review_packet.py`。

#### `plan-144` 受控单章运行与批次预算治理
**状态**：进行中

**现状**：`book_benchmark`/`paid_gate`/LLM 调用守卫支持 `--chapter` 作用域与预算/失败账目；`core/controlled_run.py` 提供离线门禁→单章运行→12/12 检查→评审包/报告/账目批次。授权单章运行实测 12 次调用、97,274 token、0.986 元、12/12 门禁、只改目标章、零作用域泄漏，仍有 5 份草稿契约拒收；成本为整书基线 2.007 元的 49%，未达 ≤1/4。

**动作**：按 `docs/plan/controlled-run-governance/plan.md` 维护 `book_benchmark`/`paid_gate` 的通用 `--chapter` 作用域与预算/调用/失败闸门，以及离线门禁→单章运行→12/12 检查→评审包/报告/账目落盘的批次脚本（经 `run-long` 后台一次收结论）；超预算或失败前置零调用；保留拒绝路径与作用域测试。

**验收**：单章运行只改目标章、成本 ≤ 整书 1/4（记录实测）；超预算/失败前置拒绝且零调用；批次脚本在临时副本可重复、报告/评审包/账目/退出码一致；相关测试与架构/文件长度/文档/计划门禁绿；本项不自行产生未授权付费调用。

**前置**：`plan-147`（单章切片）、`plan-148`（评审闭环）、`plan-149`（成本达标）；复用 `plan-141` replay。

**事实位**：`docs/plan/controlled-run-governance/`、`core/book_benchmark.py`、`audit/paid_gate.py`、`core/controlled_run.py`、`core/run_long.py`。

#### `plan-145` 失败特征化：真实运行失败分类与离线样本冻结
**状态**：待办。

**现状**：单章付费运行 `data/tmp/plan144-controlled-ch3-r3/` 暴露 5 份契约拒收（missing facts / citations absent；mechanism 响应仅 315 字节），失败原因散落在账目、拒绝响应与单测中，没有统一分类与可回归样本。

**动作**：冻结真实账目、prompt 哈希、响应全文与 stop_reason/usage（脱敏，不放 src/python）；定位 mechanism 响应仅 315 字节的机理（finish_reason/stop_reason、max_tokens、thinking/截断或提示词触发早停），按失败类建立分类学（响应截断、必含事实缺失、引用缺失、符号越章、计数冲突、模板/重复）；每类落可复现离线夹具与责任归属（契约/提示词/生成器/渲染器），并对现有实现做只读诊断报告。

**验收**：每个失败类有脱敏真实样本夹具、最小复现命令与失败原因结论；解释 mechanism 315 字节截断是模型/provider/参数/提示词哪一侧；明确哪些属契约或提示词缺陷；产出待办分流表写回 `plan-146/147` 事实位；不消耗付费额度。

**前置**：`plan-142` 事实位与 `plan-144` 账目 `data/tmp/plan144-controlled-ch3-r3/`。

**事实位**：`docs/plan/failure-characterization/`、`data/tmp/plan144-controlled-ch3-r3/`、`src/test/`。

#### `plan-146` 契约与提示词闭环：真实样本黄金回归
**状态**：待办。

**现状**：离线测试只覆盖人工构造响应，真实模型响应在必含事实/引用/截断上仍被拒收；没有“正确响应必过、错误响应必拒”的真实黄金集。

**动作**：把 `plan-145` 的真实样本转为黄金回归（正确响应通过、错误响应拒绝并给出明确原因）；修正契约误拒与提示词缺口（含截断与 stop_reason 处理），固定默认不重试、有界修复且修复调用计入预算；禁止弱化覆盖校验来换取通过。

**验收**：真实拒收样本中属于误拒的类别全部转绿，真实错误样本仍被拒；新增回归测试纳入工具链门禁；12 门禁与既有单测保持绿；零付费调用。

**前置**：`plan-145`。

**事实位**：`docs/plan/contract-closure/`、`src/python/lib/_llm_contract.py`、`src/python/lib/_llm_prompts.py`、`data/language/*.json`。

#### `plan-147` 单章纵向切片验收（一次授权付费）
**状态**：待办。

**现状**：单章运行 12/12 门禁通过，但仍有 5 份草稿拒收、成本 0.986 元约为整书基线 2.007 元的 49%，尚未满足 `plan-142/144` 的联合验收。

**动作**：在 `plan-146` 离线黄金集全绿后，按既定预算上限执行唯一一次单章付费运行（单章作用域）；验收同时检查零拒收、12/12 门禁、只改目标章、作用域零泄漏、完整不截断评审包与预算内收口；任何一项失败即停止并回到 `plan-146`，不做额外付费试错。

**验收**：一次运行同时满足：拒收草稿=0、12/12 门禁、仅目标章变更、scope_violations=[]、评审包完整（无 `--max-bytes` 截断）、账目/报告可复算；不满足则记录失败原因并停止。

**前置**：`plan-145`、`plan-146`；复用 `plan-144` 批次。

**事实位**：`docs/plan/single-chapter-slice/`、`data/tmp/`、`src/python/core/controlled_run.py`。

#### `plan-148` 单章评审与质量闭环
**状态**：待办。

**现状**：单章评审与缺陷分流尚未收口：评审暴露小结错章、归属错标、伪代码/截断摘录、重复事实墙等缺陷；`plan-147` 的完整评审包尚未送双评审，复评未达 64.2 基线。

**动作**：对 `plan-147` 的完整评审包按同一 sha256 做双评审（分差大触发第三评）；把缺陷按“测量偏差 / 生成缺陷 / 门禁缺陷”分流回 `plan-146` 夹具与 `plan-135` 门禁；修复后复评，保留原始评分与差异归因。

**验收**：两次独立评审输入一致、原始评分落盘可复现；缺陷全部有名有归因并有对应测试/门禁；复评达到与整书终验一致的 ≥80/100、无维度 <2 且架构/覆盖/样板 ≥3（仅高于 64.2 基线不足以放行），否则缺陷回 `plan-146/135` 修复后复评；不消耗付费额度（评审材料来自已生成包）。

**前置**：`plan-147`；评审协议见 `plan-143`。

**事实位**：`docs/plan/review-quality-loop/`、`docs/managements/benchmark-rubric.md`、`data/tmp/`。

#### `plan-149` 单章成本与规模达标
**状态**：待办。

**现状**：单章实测 12 次调用、97,274 token、0.986 元，尚未按同架构/同配置/同计价口径证明 ≤整书 1/4；成本对照口径与事前预算/停止约束仍待建立。

**动作**：基于 `plan-147` 的账目拆解调用/token 成本（拒收重试、长文审稿、各任务占比），先离线优化调用路径与预算上限；建立同架构/同配置/同计价的整书成本对照口径（可用逐章累计模型，若需真实整书运行须单独授权且只做一次），证明 ≤1/4 后把候选交回 `plan-128/135`；任何付费动作前先写死预算与停止条件。

**验收**：单章成本与整书成本按同一配置/计价口径可复算，≤整书 1/4 有账目或逐章模型支撑；调用数/拒收数/预算停止条件有记录；无未授权付费调用；达标后才允许整书盲评。

**前置**：`plan-147`、`plan-148`；复用 `plan-144` 账目。

**事实位**：`docs/plan/cost-scale/`、`data/tmp/benchmarks/`、`data/tmp/plan144-controlled-ch3-r3/`。

#### `plan-100` Java 解析保障与共享词法基座
**状态**：进行中

**现状**：共享 `_syntax.py` 词法扫描/规则注释/不变量行与 Java 黄金锁 `java-rules`/`java-edge`、真实 H2 树 digest 对账已具备，Java 接入共享不变量词表与规则判定，其余语言复用同一底座。当前缺口：文档块与失败原因抽取尚未沉淀为可配置底座，真实树与边界回归待补。

**动作**：把 Java 的文档块/失败原因抽取能力沉淀为可配置底座，补 Java 真实树与边界回归；调用模型/能力矩阵在 `plan-91`～`plan-93` 收口。

**验收**：Java 输出对真实树与黄金锁稳定，共享底座单测通过，其他语言可切换适配器且无语言硬编码。

**前置**：无

**事实位**：`docs/plan/java-foundation/`。


#### `plan-101` 启动器与渠道使用习惯兼容
**状态**：进行中

**现状**：`scripts/_python.ps1` 在 `.venv` 不可用时回退 PATH 的 `python`（保留 `.venv` 优先与 `PYTHON` 覆盖）；核心 `core/book_choice.py` 支撑 TUI/CLI/Web 多书渠道呈现，单书保持直启。当前缺口：其余 `.sh`/`.ps1` 包装的回退规则与脚本契约测试、Windows 启动冒烟待补。

**动作**：核对 `launch`/`bookctl`/`check` 的 `.sh`/`.ps1` 回退与转发规则；补 Windows 启动冒烟与脚本契约测试；复核文档说明。

**验收**：单书 checkout 原命令无需改参数可直接启动；缺 venv 有解释器即可运行并提示；多书只在需要选择时提示，无 traceback。

**前置**：无

**事实位**：`docs/plan/launcher-compat/`。


#### `plan-102` 工具链文档：松耦合约束与架构说明
**状态**：进行中

**现状**：松耦合需求与技术设计已入 `requirements.md`（`IR-15`～`IR-18`、`NFR-13`）、`technical.md`（工具链边界/松耦合/多书选择/渠道流转四幅 ASCII 图与设计描述）、`testplan.md`（判据行）。当前缺口：管理文档与用户手册尚未逐页复核，遗留旧术语待清点。

**动作**：继续逐页核对管理文档与用户手册同当前实现一致，发现漂移即更新并跑 `doc_drift`/`requirement_trace`/`doc_registry`。

**验收**：所有管理文档与用户手册无过期路径/命令/行为描述；每条需求都有判据行；文档门禁绿。

**前置**：无

**事实位**：`docs/plan/doc-architecture/`。


#### `plan-118` 陌生仓库成书质量基准与迭代打磨
**状态**：进行中

**现状**：评估协议、固定语料、确定性/LLM 报告采集与评分量表已建立，机制事实/读者失败读数进入 `metrics.quality`；单章两级口径与 64.2/100 可比基线可用。当前缺口：按固定语料维护基线；`plan-145` 提供真实失败读数、`plan-148` 提供复评校准，本项保持整书基准尺子口径。

**动作**：维护 `docs/plan/quality-benchmark/plan.md` 的协议与语料基线；按同一快照与门禁集重跑确定性基准并更新报告；失败样本口径由 `plan-145`、单章复评口径由 `plan-148` 输入，最终整书验收归 `plan-128`。

**验收**：评估协议与评分表可复跑、语料只落 `data/tmp/`；多语言报告可对比且重复实验读数稳定；机制事实/读者失败读数进入报告。

**前置**：无。

**事实位**：`docs/plan/quality-benchmark/`。

#### `plan-12` C 语言源码解析（源码树 → 书）
**状态**：进行中

**现状**：分析器与登记已具备（按目录切包、头文件声明与非 `static` `.c` 顶层函数定义即 public、`static` 函数私有、引号 `#include` 解析、单元行数为声明跨度、文件摘要只取首部注释；清单/大纲与 failures/invariants 可用，calls 留空）；真实 C 树 `data/tmp/c` 确定性基准覆盖 100%/`book_score` 100/门禁 10/10，C 回归测试通过。当前缺口：C `calls` 抽取（归 plan-91）、单文件内单元跨章分章、私有类型正文展示、空包 `—` 占位行与预处理/宏边界。

**动作**：在真实 C 树上继续补齐剩余缺口：扩展头文件原型与 `.c` 定义覆盖边界；推进调用边模型（plan-91）；评估单文件内单元分章与空文件包过滤对通用章节规划的影响；补齐预处理/宏边界夹具后更新黄金锁。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每个包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验。

**前置**：本地 C 验证树 `data/tmp/c`（不入库）；C 语言包已具备。

**事实位**：`docs/plan/c-language/`；分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。


#### `plan-121` 工具链自身语料自审缺陷整改
**状态**：进行中

**现状**：自书语料（bookwright `src/python`）的连通拆分、`source_names` 自引用/`src` 前缀豁免、测试过滤、Unit API 截断、`__future__`/root 依赖、Python 类/成员引用索引、`excerpt` 换行、`content_depth.owner_map` 与 `_prereq.owners_from` 同源、`rf-436` 摘要括号截断均已具备，`book_consistency` violations=0。当前缺口：两次自书确定性基准复核与全量离线门禁收口。

**动作**：补两次自书确定性基准复核并记录覆盖/得分/质量缺口，收口全量离线门禁；相关单测与门禁保持绿。

**验收**：工具链自身语料两次确定性基准 metrics 一致、≥2 章且 crossrefs 通过；`book_consistency` 检查通过；覆盖/得分/质量缺口完整记录；`check_architecture` 在自书下不误报；相关单测与门禁绿。

**前置**：无

**事实位**：`docs/plan/self-corpus-fixes/`。


#### `plan-124` 多语言适配器边界补齐
**状态**：进行中

**现状**：Rust 提取路径限定关联调用、模块限定函数与 turbofish（含后置 turbofish 与嵌套泛型参数），不提取实例方法与裸函数调用；Java 覆盖嵌套/抽象方法、Builder 接收者、文本块 assert 排除与字段接收者（含注解/限定字段、`this.field.method()`），不做构造器/静态工厂链式推断；C 覆盖调用边、测试/非生产头文件隔离与私有类型可见性，单文件分章与占位等属呈现层限制；Python 覆盖条件/嵌套导入与包前缀解析；真实语料基准尚未重跑。

**动作**：按语言适配器逐项补调用边、声明解析、包/模块归属、可见性与边界测试，更新黄金夹具与真实语料基准；保持语言无关公共模型。

**验收**：各语言真实语料基准覆盖率/门禁/质量稳定，适配器边界测试与 golden 更新；已知缺口清单逐项关闭或记录为明确产品限制。

**前置**：无

**事实位**：`docs/plan/adapter-boundaries/`。


### P2 — 下一阶段就绪（条件满足即开工）

#### `plan-120` SkyWalking 大型 Java 语料复验
**状态**：待办。

**现状**：`data/tmp/skywalking` 已登记 plan-118 压力语料与探测读数（64 章、35,400 非空行、覆盖 100%、`book_score` 100），尚未完成完整复跑与质量复核。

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
**状态**：待办。
**算力**：中——只改 `lib/svgfigures.py` 的排版（字体栈、按字数换行、框宽自适应、字重），不动手稿；代价是逐张位图目视核对。

**现状**：可读性底线已达标（近黑文字、灰色 1.2px 框线、单一强调色、`--contrast` 门禁）；与已出版技术书的插图规范仍差在标签：等宽字体、长标签截断到 46 字符、框宽固定、无换行与字重区分。**本书 `diagram_form = ascii`，交付链路不读 SVG**：本项改完读者看不到变化。

**动作**：标签改无衬线字体栈（`DejaVu Sans` + `Droid Sans Fallback`／`Noto Sans CJK SC`，生成时 `fc-match` 探测并回落报告）；按字数换行、框宽自适应、留白 8px、行距 1.4；父节点加粗、仅主路径用强调色；等宽字体只留给 ASCII 派生图。

**验收**：结构图标签为无衬线字体栈、不截断（46 字符上限取消，按字数换行）、字号 ≥11pt——三条都能从生成的 SVG 直接读（字体族、标签全文、`font-size`）；`--contrast` 绿；逐页位图比对显示层级可辨；矢量逐字图列对齐不变。

**前置**：**`diagram_form` 是否切到 `image`**——已决定不切，保持 `ascii`（生图丢细节，ascii 保留的信息更全）；本项不排期。若将来重议，切形态的顺序：`plan-50` 引用外移 → 整批 `--regenerate` → 本项（版式）→ 重记 `figure-assets` 基线。

**事实位**：`docs/plan/figure-design/`。

#### `plan-50` 把 360 行隐藏图片引用与资产移出手稿
**状态**：待办。
**算力**：中——改的是图的装配链路（引用行与 ASCII 备选分离、构建期注入）＋ manifest 一致性；359 行引用要一次性搬动，牵动 `diagram_assets`／`_mdfigures` 与切换验证。

**现状**：手稿里有 **359 行** `![…](assets/diagrams/…)`（约 28 KB）与 3.2 MB 资产，是为「一行切换」留的。ascii 形态下合并稿里的图片行是 0，读者看不到它们；代价在维护面：每次图号重排或图注改名都要连带改这些行，密度类读数还带 0.8% 的噪声。

**动作**：把图片引用与 ascii 备选体分文件存放（或构建期由 manifest 注入），手稿只留 ascii 围栏；切换形态仍是一行配置。

**验收**：手稿中没有渲染期不可见的图片引用行；`diagram_form` 切换仍只需改一行；图号重排不再需要改动手稿里的图片行。

**前置**：**与 `plan-43` 同一个 `diagram_form` 决定**——已决定不切 `image`，保持 `ascii`，本项不排期；若重议则顺序是 `plan-50`（引用外移）→ 整批 `--regenerate` → `plan-43`（版式）。

**事实位**：`docs/plan/hidden-image-refs/design.md`、`manuscript/diagram_assets.py`、`lib/_mdfigures.py`、`books/<书标识>/meta/figure-manifest.json`。

## 已完成

| # | 项 | 验收 |
| --- | --- | --- |

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — 0.1
- [`archived_plan.0.10.md`](../archive/v0.10/archived_plan.0.10.md) — 0.10
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — 0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — 0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — 0.4
- [`archived_plan.0.5.md`](../archive/v0.5/archived_plan.0.5.md) — 0.5
- [`archived_plan.0.6.md`](../archive/v0.6/archived_plan.0.6.md) — 0.6
- [`archived_plan.0.7.md`](../archive/v0.7/archived_plan.0.7.md) — 0.7
- [`archived_plan.0.8.md`](../archive/v0.8/archived_plan.0.8.md) — 0.8
- [`archived_plan.0.9.md`](../archive/v0.9/archived_plan.0.9.md) — 0.9
- [`archived_plan.0.9.md`](../archive/v0.9/archived_plan.0.9.md) — 0.9