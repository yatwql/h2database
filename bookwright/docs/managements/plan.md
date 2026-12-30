# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 160`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-159，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 18 项：P1 12 项（**plan-154**、**plan-156**、**plan-157**、**plan-158**、**plan-159**、**plan-153**、**plan-152**、**plan-128**、**plan-135**、**plan-118**、**plan-12**、**plan-124**）、P2 1 项（**plan-120**）、P4 5 项（**plan-4**、**plan-6**、**plan-88** Kotlin、**plan-43**、**plan-50** 先决门槛为 `diagram_form` 保持 `ascii`，两项不排期）
单项的范围、验收与事实位只在本文维护；系统怎么搭见 `technical.md`，怎么验证见
`testplan.md`。

**陌生源码成书链路**：`plan-153` 是总目标，负责通用多语言/多书流水线与可复现评估矩阵（M1 评估底座→M2 单章→M3 整书→M4 陌生库→M5 多语言稳定性）；`plan-118` 提供统一基准协议、固定语料与确定性/代理读数；`plan-128` 以参照标定定义机制优先成书方法并承接最终两次付费 LLM 复跑与双盲验收；`plan-135` 修盲评暴露的机制/图示/可读性/一致性缺陷并维护质量门禁。

当前阶段与任务：M1 离线评估底座与 M2 单章达标已落地，单章成本按同口径达标；`plan-154` 首轮付费重跑自动门禁通过但 2+1 盲评未达 ≥80，已回滚；现由 `plan-156` 唯一章节事实图 → `plan-157` LLM 受控组装 → `plan-158` 盲评缺陷硬门禁 → `plan-159` 单章试点与离线盲评预检重建，离线达标后再重跑整书并推进 `plan-153` M3/M4/M5 与 `plan-128` 验收。

---

**状态词只有四个**：`待办`（P1–P4，按时机分档）、`进行中`（已有一部分落地，余下仍开放）、
`已完成`（当前版本，已完成内容可随时迁入当前版本目录）、`归档`（`docs/archive/` 下的历史计划）。一项完成后从待办表删除、
进「已完成」；已完成的行**随时**可迁入当前版本的归档目录，发布时再把剩下的整段
快照一并迁出——不写「已解决」「已处理」「待归档」等同义词。`已完成` 表按完成先后**追加到表尾**，不重排、不在表中间插行——
行序就是完成时间的记录，归档按原序搬移。状态行只写状态词本身（`**状态**：进行中` / `**状态**：待办`），
不附过程叙述；当前状态与阻塞点写入 `现状` 块。

## 当前迭代待办

### P1 — 当前待办（立即执行）

#### `plan-154` 整书盲评缺陷系统整改（单一事实源/语义契约/结构呈现/整书门禁）
**状态**：进行中

**现状**：最近整书付费重跑自动门禁 12/12、`book_score=100`、覆盖 100%；2+1 盲评 81.1/76.8/77.9（中位 77.9 < 80）未达验收并已回滚至付费前基线；已登记 rf-527–rf-530（可读性模板、字面量截空、第6章骨架/依赖、图示表格）。

**动作**：按 `docs/plan/whole-book-remediation/plan.md` 与 `plan-156`→`plan-157`→`plan-158`→`plan-159` 继续收口 rf-527–rf-530，离线试点与预检 ≥80 后再申请下一轮预算重跑。

**验收**：整书自动门禁 12/12、`book_quality problems=[]`、`book_consistency violations=0`、`book_eval` 两次一致；封面/前置页/依赖节/图表/索引/术语表无占位符、空壳、重复表与章号错位；模板断言均可回溯源码且无事实反例；整书盲评包含 sha256 manifest，均值/中位 ≥80、各维 ≥3、无维度 <2；预算与回滚记录完整。

**前置**：`plan-156`/`plan-157`/`plan-158`/`plan-159` 离线试点与预检通过；付费重跑按 `plan-149` 预算闸门执行。

**事实位**：`docs/plan/whole-book-remediation/`、`src/python/ingest/`、`src/python/lib/`。

#### `plan-153` 通用多语言多书流水线与可复现评估体系
**状态**：进行中

**现状**：M1 评估底座、M2 单章（三评均值 84.2、中位 86.3）与单章成本同口径（≤整书 1/4）已达成；M3 自动门禁 12/12、`book_score=100`，盲评中位 77.9 未达 ≥80，待 `plan-156`–`plan-159` 收口后重评；M4 Caddy 剩余 17 条 `book_consistency`；M5 固定语料矩阵 14 条目两次 `book_eval` 一致。
**动作**：按 `docs/plan/general-pipeline/plan.md` 执行 M3 整书重跑验收 → M4 陌生源码库验证 → M5 多语言与多书稳定性；每阶段先离线验证、每轮唯一根因、付费预算硬闸门。

**验收**：固定语料两次确定性指标一致；BoltDB 单章与整书均 ≥80 且门禁/质量/一致性全绿；陌生源码库无需改工具链可跑通并产出可复评结果；多语言夹具与真实树稳定；无书专名硬编码与孤立手改手稿。

**前置**：复用现有语言适配器、夹具与 `plan-118`/`plan-128`/`plan-135`/`plan-148`/`plan-149` 产物；M3 复评前置为 `plan-156`–`plan-159` 离线试点与预检通过；付费整书重跑按 `plan-149` 预算闸门执行。
**事实位**：`docs/plan/general-pipeline/`、`src/python/ingest/languages/`、`src/python/audit/`、`books/`。


#### `plan-128` 参照标定的机制优先成书方法重置
**状态**：进行中

**现状**：机制优先目标由 `reference_brief` 派生，单章三评均值 84.2、中位 86.3 达标；整书盲评仍未达 ≥80（中位 77.9），待 `plan-156`–`plan-159` 收口 rf-527–rf-530 后重评验收。
**动作**：按 `docs/plan/reference-method/plan.md` 完成方法收敛；在 `plan-149` 成本达标后执行整书付费复跑与两名独立盲评；整书验收后按 `plan-153` M4 在陌生源码库复验，不写书专名、不手改稿件；最终验收仍以整书盲评为准。

**验收**：快层测试、配置、文档与计划门禁绿；两次 LLM 复跑 `book_score` 100、门禁 12/12、覆盖 100%，生成契约无误拒；两名独立盲评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3；陌生源码库按 `plan-153` M4 复验并产出可复评报告。

**前置**：`plan-153` M1/M2 评估底座已完成；`plan-156`–`plan-159` 离线试点与预检通过；`plan-149` 成本达标；付费预算按轮确认。
**事实位**：`docs/plan/reference-method/`。

#### `plan-135` 盲评缺口整改：机制深度、图示与自洽性
**状态**：进行中

**现状**：第 3 章三评均值 84.2、中位 86.3，12/12 门禁、质量 `problems=[]`；整书盲评可读性/模板/字面量/图示问题回归 rf-527–rf-530 与 `plan-156`–`plan-159`。
**动作**：按 `docs/plan/blind-review-remediation/plan.md` 收口 `rf-476` 与已暴露的图示/语义缺陷，并按 `plan-156`–`plan-159` 补门禁与负面回归；不依赖 `plan-142` 完成。
**验收**：整改落在工具链或打包模板文件；重建 BoltDB 的 `READ_CODES` 0、逐章与整体 `narrative_ratio` ≥0.45、`mechanism_depth_percent` 100%、`audit_exercises` 默认通过、`file_length` 清零；受控单章复评保留三评原始记录，均分/中位 ≥80 且无维度 <2、架构/覆盖/样板 ≥3；评估口径与回滚纪律按 `plan-153` M2。

**前置**：`plan-153` M1 评估底座；`plan-156`–`plan-159` 系统重建主线；依赖 `plan-152` 的结构整改与 `plan-148` 单章复评；最终整书双盲验收按 `plan-154` 通过后执行。
**事实位**：`docs/plan/blind-review-remediation/`、`rf-476`。

#### `plan-152` 生成器结构整改：跨节去重、图示协作者与计数单一来源
**状态**：进行中

**现状**：第 3 章三评均值 84.2、中位 86.3，整书确定性回放 12/12 与质量零问题；整书盲评暴露的计数/模板/结构缺陷由 `plan-156`–`plan-159` 与 rf-527–rf-530 收口；Caddy M4 剩余 17 条一致性随 M4 收口。
**动作**：配合 `plan-156`–`plan-159` 完成整书结构重建与试点；M4 剩余一致性与 longform 计量在陌生源码库批次处理。

**验收**：`book_quality` / `book_consistency` 零问题；确定性重建 12/12 门禁；上述缺陷在复评中不再出现且对照第 3 章当前基线无回退；新增判据与回归全绿；不消耗书级配置改动；三评复评目标按 `plan-148`。

**前置**：`plan-153` M1 评估与离线对照；`plan-156`–`plan-159` 为整书级生成器/门禁/试点主线；与 `plan-148` 单章复评衔接。
**事实位**：`docs/plan/generator-structure/`、`src/python/ingest/`。

#### `plan-118` 陌生仓库成书质量基准与迭代打磨
**状态**：进行中

**现状**：评估协议、固定语料、确定性/LLM 报告采集与评分量表已建立，机制事实/读者失败读数进入 `metrics.quality`；M1 固定语料清单已扩至 14 条目且两次 `book_eval` 一致（`outcome=ok`）；BoltDB 第 3 章三评均值 84.2、中位 86.3；整书盲评中位 77.9 未达 ≥80，待 `plan-156`–`plan-159` 收口后重评。当前缺口：按固定语料维护基线，SkyWalking 完整复验见 `plan-120`，整书基准尺子口径与最终整书验收归 `plan-128`/`plan-153`。

**动作**：维护 `docs/plan/quality-benchmark/plan.md` 的协议与语料基线；按同一快照与门禁集重跑确定性基准并更新报告；单章复评口径由 `plan-148` 输入，最终整书验收归 `plan-128`。

**验收**：评估协议与评分表可复跑、语料只落本地不入库快照目录；多语言报告可对比且重复实验读数稳定；机制事实/读者失败读数进入报告；产物可直接被 `plan-153` M1 复跑并纳入固定语料清单。

**前置**：无。

**事实位**：`docs/plan/quality-benchmark/`。

#### `plan-12` C 语言源码解析（源码树 → 书）
**状态**：进行中

**现状**：分析器与登记已具备（按目录切包、头文件声明与非 `static` `.c` 顶层函数定义即 public、`static` 函数私有、引号 `#include` 解析、单元行数为声明跨度、文件摘要只取首部注释；清单/大纲、failures/invariants 与 calls 可用）；本地 C 验证树（不入库）确定性基准覆盖 100%/`book_score` 100/门禁 10/10，C 回归测试通过。当前缺口：单文件内单元跨章分章、私有类型正文展示、空包 `—` 占位行与预处理/宏边界。

**动作**：在真实 C 树上继续补齐剩余缺口：扩展头文件原型与 `.c` 定义覆盖边界；评估单文件内单元分章与空文件包过滤对通用章节规划的影响；补齐预处理/宏边界夹具后更新黄金锁。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每个包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验；C 真实树读数与夹具纳入 `plan-153` M5 多语言矩阵。

**前置**：本地 C 验证树（不入库）；C 语言包已具备。

**事实位**：`docs/plan/c-language/`；分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。


#### `plan-156` 唯一 ChapterModel 与章节事实图
**状态**：进行中

**现状**：已新增 `ingest/chapter_model.py`（全单元名册、文件公开入口、路径/主单元可 JSON 导出），`chapter_scope` 与 `narrative_layers` 已接入；字段/分支/清理/图示边仍待完全收口到模型，第6章标题/主单元/依赖分类冲突见 rf-529。

**动作**：在 `ingest` 建立每章唯一的 `ChapterModel`/事实图（单元分类口径换算、字段、公开入口、路径、分支/清理动作、图示边、主单元与标题主线），正文/表格/图示/索引/术语表只读模型节点，删除旁路硬编码与重复计数。

**验收**：模型可导出 JSON 并附坐标；首节、分类表、图示、表格、索引/术语表计数完全相等并给出口径换算；负例证明模型变化时各节同步变化；第 1/6 章试点无计数矛盾。

**前置**：无。

**事实位**：`docs/plan/chapter-model/`、`src/python/ingest/`。

#### `plan-157` LLM 受控组装与槽位契约
**状态**：进行中

**现状**：受管标记/脏页缓存/清理句过滤与只读方法降级已落地并有回归（负例覆盖 help/void、非 managed、非 dirty-page）；仍需把槽位契约显式化为 fact-id 绑定与拒收回退，并修字面量/断句（rf-527/rf-528）。

**动作**：定义段落槽位契约（动作/返回/清理/字段职责/主单元等）与 fact-id + 坐标绑定；LLM 只从允许的 `ChapterModel` facts 组装，槽位不匹配或引用不在事实图即拒收并回退确定性安全段。

**验收**：负例先红后绿（help/void 分支、非 managed 字段、非 dirty-page 字段、无 cleanup 错误分支均不得套模板）；每段可追溯到 fact id 与坐标；试点章盲评无模板误套。

**前置**：`plan-156`。

**事实位**：`docs/plan/llm-controlled-assembly/`、`src/python/ingest/`。

#### `plan-158` 盲评缺陷硬门禁与负例回归
**状态**：进行中

**现状**：`book_consistency` 已补齐 template-slot-mismatch、ragged-table、占位符/空节/重复表判据并回归；跨节计数等式、图示数字、标题/主单元/机制主线一致、跨包术语错挂等判据仍待补（rf-527–530）。

**动作**：把盲评缺陷逐条落为先红后绿判据：跨节计数等式、图示数字=表格=正文、标题/机制主线/主单元一致、空节/重复段/跨节串项、跨包同名错挂、模板槽位语义校验，并接入 `book_consistency`/`book_quality`/离线预检。

**验收**：对首轮失败候选稿能捕获主要缺陷；每类判据有先红后绿负例测试；新稿自动门禁与离线盲评预检结论同向。

**前置**：`plan-156`、`plan-157` 可并行定义判据。

**事实位**：`docs/plan/blind-review-gates/`、`src/python/audit/`、`src/python/lib/`。

#### `plan-159` 单章试点与离线盲评预检
**状态**：进行中

**现状**：隔离副本 6 章重建已跑通，确定性稿两名独立预检均 73.7；最近付费重跑未达盲评 ≥80（中位 77.9）并回滚，仍需按 rf-527–530 修复后再预检。

**动作**：选第 1/6 章在隔离副本试点：离线重建→自动门禁→独立盲评预检（不写正式 `books/`）；试点达标后扩至全部 6 章，全章离线回放与预检通过后再申请下一轮付费重跑预算。

**验收**：试点章离线盲评 ≥80、各维 ≥3、无模板误套/计数矛盾；全 6 章隔离回放自动门禁与 `book_consistency`/`book_quality` 全绿、离线盲评均值/中位 ≥80 后才进入付费闸门；预算与回滚记录完整。

**前置**：`plan-156`/`plan-157`/`plan-158`。

**事实位**：`docs/plan/pilot-validation/`、`data/tmp/`。

#### `plan-124` 多语言适配器边界补齐
**状态**：进行中

**现状**：Rust 覆盖路径限定/实例方法/裸函数调用与声明索引；Java 覆盖嵌套/抽象方法、Builder/字段接收者及构造器/静态工厂返回类型链；C 覆盖调用边/测试头隔离/私有类型可见性与比较运算符后的普通调用；Python 覆盖条件/嵌套导入、包前缀解析及 `self`/类型化/字段/构造器/裸函数调用；六语言夹具与真实树双次确定性基准已重跑，剩余缺口列为产品限制。

**动作**：按语言适配器逐项补调用边、声明解析、包/模块归属、可见性与边界测试，更新黄金夹具与真实语料基准；保持语言无关公共模型。

**验收**：各语言真实语料基准覆盖率/门禁/质量稳定，适配器边界测试与 golden 更新；已知缺口清单逐项关闭或记录为明确产品限制；各语言真实语料双次确定性读数纳入 `plan-153` M1/M5 评估矩阵。

**前置**：无

**事实位**：`docs/plan/adapter-boundaries/`。


### P2 — 下一阶段就绪（条件满足即开工）

#### `plan-120` SkyWalking 大型 Java 语料复验
**状态**：待办

**现状**：本地 SkyWalking 压力语料（不入库）已登记 plan-118 与探测读数（64 章、35,400 非空行、覆盖 100%、`book_score` 100），尚未完成完整复跑与质量复核。

**动作**：按确定性协议对 SkyWalking 跑两次独立基准，确认 source_refs/其他门禁、覆盖率、得分、耗时/内存、64 章内容体积与质量读数；记录报告与缺口。

**验收**：两次 metrics 一致、门禁全过、无超时/崩溃、覆盖 100%、source_refs 引用零缺失/偏移/歧义（或说明合法基线）、报告与缺口写入 quality-benchmark plan；SkyWalking 报告纳入 `plan-153` M1/M5 语料矩阵。

**前置**：无

**事实位**：`docs/plan/skywalking-validation/`。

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
| plan-93 | 多语言适配器能力矩阵与注册表治理（`docs/plan/adapter-matrix/`） | 六语言七维能力矩阵登记在适配器 `Capabilities`，测试按注册表与黄金自动核对实测；digest/共享测试无语言特判，架构门禁布局目录名从配置派生；能力矩阵结果纳入 M5 多语言矩阵 |
| plan-155 | 产物与呈现质量残留收敛（`docs/plan/artifact-quality/`） | HTML 内联事件 2 → 0；MD 超长段按真实段落统计 62 → 46；重复句 24、超宽块 11、PDF 空白页 2/0 形成基线（人工参考框/源码摘录保真/分页取舍，不强改源码文本）；补内联事件、指标与摘录修复回归 |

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
- [`archived_plan.0.10.md`](../archive/v0.10/archived_plan.0.10.md) — 0.10