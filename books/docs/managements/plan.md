# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.2
> 版本：v0.2
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 26`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-25，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 15 项：P1 1 项（**plan-21**）、P2 8 项（**plan-13**、**plan-14**、**plan-16**、**plan-18**、**plan-19**、**plan-20**、**plan-22**、**plan-24**）、P3 5 项（**plan-6**、**plan-12**、**plan-15**、**plan-23**、**plan-25**）、P4 1 项（**plan-4**）。
单项的范围、验收与事实位只在本文维护；系统怎么搭见 `technical.md`，怎么验证见
`testplan.md`。

---

## 当前迭代待办

> **P1** = 当前待办（立即执行） · **P2** = 下一阶段就绪（条件满足即开工） ·
> **P3** = 预期实施，有空时安排 · **P4** = 先决门槛未过，暂缓。
>
> 分档表达时机，不改变编号；一项完成后从表中删除，摘要写进 `changelog.md` 对应版本段。

> **归档放弃项边界（禁止重提）**：不做通用静态站点生成器、不追求门禁的语义智能、
> 不做多书合一构建、不替代版本控制（理由见 `technical.md` §10）。

### P1 — 当前待办（立即执行）

入选标准：不做就让门禁或文档事实失去意义。

#### `plan-21` 读者障碍清单（先量后治）

**现状**：证据与结构的判据都有了（坐标 6.95/千行、断言带据、摘录新鲜度），但「读者读不下去」这一类问题没有度量：
首句是不是结论、摘录后有没有解释、图有没有被正文引用、术语首现有没有定义，全靠人读。本书 599 图、745 行表、198 个单薄小节，
没有任何一项判据指向「理解成本」。
**动作**：新增 `audit/comprehension.py`（只读度量）：按章算六项代理指标——首句结论率、摘录解释率、图示引用率、
术语首现定义率、段落单一主题率、前置知识点名率；输出每章 top-3 障碍（JSON + 文本），先只报数不进 `make.py check`。
阶段 2 再定基线、开判据（`plan-22`）。
**验收**：报告能点名每章最弱两项，且与 `evidence`/`content_depth`/`figure_clusters` 的判红项一致；单章运行 < 2 秒。

**事实位**：设计与计划在 `docs/plan/reader-obstacles/design.md` 与 `docs/plan/reader-obstacles/plan.md`；
度量实现 `src/python/audit/comprehension.py`，形状取自 `lib/_mdutil`，阈值将落在 `style.json [comprehension]`。

### P2 — 下一阶段就绪（条件满足即开工）

入选标准：价值明确、成本可控，前置条件可判定。

#### `plan-13` 对比类论述表格化

**现状**：附录 B 的版本差异与第 7 章的 Statement/PreparedStatement 对照已改为 3 列表（试点完成），
门禁与三个出口均已验证；其余候选（升级与回滚对照、附录 A 案例链路对照）仍是段落。
**动作**：阶段 3 已落地——附录 A 增「三条路径对照」；另一候选「升级与回滚对照」在本手稿里没有对应正文（只有零散提及升级困难），故不单独立表。原计划：把剩余候选逐一表格化，每处独立提交，
每次改动后跑全量门禁与一次 `deliver`/`print` 目视检查 EPUB 窄屏排布。
**验收**：每处改写前后事实逐条对应、无新增断言；交付校验（PDF、EPUB 两侧）全绿；`content_depth`、
`readability` 的结论与改动前一致（指标仍在区间内）；EPUB 窄屏下表格不溢出。
**事实位**：设计与计划在 `docs/plan/tabular-comparisons/design.md` 与 `docs/plan/tabular-comparisons/plan.md`；
表格体例在 `docs/manuals/how-to-write.md`，表格渲染与校验在 `render/to_html.py` 与交付校验两步。

#### `plan-14` 编辑风格档（元素集合与密度）

**现状**：优秀技术书的要素（学习目标、前置知识、要点回顾、常见误区、代码清单编号、术语中英对照、
提示类区块、图表并重）只有四项被 `[sections]` 强制，其余靠自觉；本书实测提示类 2 条、代码标注 0 处、
表格 3 处、学习目标 3/14 章。
**动作**：按 `docs/plan/editorial-profile/plan.md` 分阶段推进；阶段 1 已落地——`book.toml [editing]`
声明风格档与逐项覆盖，三档预设写在 `lib/_editorial.py`，`audit/editorial.py` 量出学习目标、要点回顾、
常见误区、表格密度四项并按基线棘轮判定。阶段 2 已落地：八处「本章小结」条目化、`key_points` 打开，十四个章末各有一节「常见误区」（共 25 条，均带坐标或符号），`pitfalls` 已启用并重记基线；该节同时进了 `[sections] per_chapter`，章节模板与脚手架也会产出它。**剩余元素**：代码清单编号、术语中英对照、提示类区块、表格密度四项尚无判据。
**验收**：每个元素都有能红的判据；本书三档判据全绿；换档只改配置即可通过。

**事实位**：设计与计划在 `docs/plan/editorial-profile/design.md` 与 `docs/plan/editorial-profile/plan.md`；
段落契约在 `data/book/book.toml [sections]`，标签词表在 `data/language/`，判据实现进 `src/python/audit/`。

#### `plan-16` LLM 契约起草与自评审

**现状**：LLM 只起草导读与小节小结，输入是包摘要，输出没有任何可核验约束，写多了风险就大。
**动作**：按 `docs/plan/llm-contract-drafting/plan.md` 分阶段推进；阶段 1 已落地——`book.toml [llm_tasks]`
声明每个任务的长度与取数规则，`lib/_llm_contract.py` 校验并把每次调用（含被拒）写进
`data/state/llm-ledger.jsonl`（prompt/响应摘要 + 模型 + 配置指纹），违约草稿回退到确定性文本。
**验收**：模型不得引入事实块之外的数字、不得增删标注编号；每个任务产出全部过判据；人工抽查无编造。

**事实位**：设计与计划在 `docs/plan/llm-contract-drafting/design.md` 与 `docs/plan/llm-contract-drafting/plan.md`；
调用面在 `src/python/ingest/chapters.py`，provider 配置在 `data/config/`。

#### `plan-18` 快照身份（换书、换源树之后仍可安全比对）

**现状**：阶段 1 已落地——`manifest.json` 增 `identity` 段（书 slug/版本、源树根与版本、工具版本、配置指纹、语种），
新快照写入 `data/snapshots/<book-slug>/<date>-<label>`，`list` 输出「名称／书／源版本／工具／配置／文件／字节」，
`diff A B` 先比身份：不同书或不同源树默认拒绝，`--cross` 才放行并声明「不是退化」；旧平铺目录只读兼容并显示为 `legacy`。
同一次改动里把原来 `data/baselines/` 下的快照体积账本并入 manifest（`lib/_snapshot.py` 成为唯一读取方，
`snapshot.py baseline` 与那份 json 一并删除）。
**动作**：按 `docs/plan/snapshot-identity/plan.md` 推进阶段 2：`snapshot.py adopt` 给旧快照补身份并归位；
`diff --cross` 输出固定的身份差异摘要；`list --book/--source` 过滤。
**验收**：同日两本书的快照互不覆盖；`list` 一眼可辨书与源版本；跨书 `diff` 返回 2 并提示 `--cross`；
旧快照补身份后能与新快照正常比对；体积门禁从 manifest 取数，`data/baselines/` 不再有快照副本。

**事实位**：设计与计划在 `docs/plan/snapshot-identity/design.md` 与 `docs/plan/snapshot-identity/plan.md`；
读取方 `src/python/lib/_snapshot.py`，写入与命令 `src/python/manuscript/snapshot.py`，
体积门禁 `src/python/audit/content_volume.py`，目录归属见 `docs/managements/folder.md`。

#### `plan-19` 坐标密度底线（每章可核验依据的下限）

**现状**：阶段 1 已落地——`audit/evidence.py` 按章给出三项密度，阈值在 `style.json [evidence]` 且目前为 0（只报数）。
实测最稀薄的是 ch6-3（0.3 坐标/千行、4% 段落有依据）与 ch6-2（1.9、4%），最厚的是 ch4-5 与附录 A（21.5、20–47%）。
**动作**：按 `docs/plan/coordinate-density/plan.md` 分三阶段：先加只读判据按章算三项密度并记录现状，
再按 `claims` 清单补依据，最后把阈值写成实测的 80% 进门禁。
**验收**：三项密度按章可复现；补证据阶段 `claims` 计数不升；开判后构造一章无坐标正文即失败，本书全绿。

**事实位**：设计与计划在 `docs/plan/coordinate-density/design.md` 与 `docs/plan/coordinate-density/plan.md`；
密度判据尚待实现（届时落在 `audit/` 下），坐标解析沿用 `audit/source_refs.py`，
阈值 `data/config/style.json [evidence]`。

#### `plan-20` 源码摘录优先（可核验的实现论述）

**现状**：阶段 1 已落地——摘录头行接受 `文件:起-止`，无省略逐行相等、有 `// ...` 按顺序子序列校验；
一次暴露 16 处引用错行或省略未标注的存量，已记账。本书 72.8% 的行是围栏块，其中真源码只有 111 块。
**动作**：存量已清零（16 处按源码重新生成）；向最薄的两章补了 4 条摘录——ch6-3 从 0.3 升到 1.4 坐标/千行、ch6-2 从 1.9 到 2.1；坐标下限随最弱章（ch11-12 的 0.4）从 0.3 抬到 0.4。剩余：继续给 ch11-12 与 ch6-2 补摘录。
**验收**：生成器产出直接过判据且可复现；改一行代码即红；`text` 围栏降到 600 以下、坐标增到 600 以上。

**事实位**：设计与计划在 `docs/plan/excerpts/design.md` 与 `docs/plan/excerpts/plan.md`；
判据 `src/python/audit/content_depth.py`，源码定位 `[sources].src_main`，存量基线 `data/baselines/content-depth.json`。

#### `plan-22` 表达层判据（首句 / 摘录解释 / 图示引用）

**现状**：三项已开判（阶段 1 完成）：`style.json [comprehension]` 记下限（17/89/99，取实测值作棘轮），
逐章读数记入 `data/baselines/`（记录值只许升），`make.py check` 的 verify 组增加 `comprehension` 一步。
其余三项（术语首现、段落单一主题、前置知识）继续只报数——它们的判定需要语义，先不冒险。
**动作**：为三项最容易判定的指标建基线：首句结论率、摘录解释率、图示引用率；写进 `style.json [comprehension]` 的
下限，判红前先记一次当前值（棘轮只许升）。三项各配一条可解释的失败信息（哪一节、缺哪一项）。
**验收**：本书基线记录后判据稳定；故意删掉某节的解释句 / 图注引用，门禁点名到节。

**事实位**：设计与计划在 `docs/plan/expression-checks/design.md` 与 `docs/plan/expression-checks/plan.md`；
判据在 `src/python/audit/comprehension.py`，阈值 `style.json [comprehension]`，基线落在 `data/baselines/`（plan-22 建立）。

#### `plan-24` LLM 起草器（隔离提案 + 事实位校验）

**现状**：起草端与闸门都已落地（阶段 1、2）：`core/draft_paragraph.py --weakest` 按读者侧读数挑章、把事实交给模型、
回稿过契约后写成提案（`data/tmp/llm/<章>/<任务>.json`，不碰手稿）；`core/apply_proposal.py` 校验三件事——`[llm_tasks]` 契约、至少一处事实位、
目标章的读者侧读数不降——全过才写手稿，失败保留提案并说明原因；`--dry-run` 只打印替换。
顺带修正契约里的一处误判：坐标里的行号（`Page.java:382`）原被当成「凭空数字」而拒稿，现在作为事实位放行。
**动作**：新增提案通道：LLM 只对判红元素起草，产物写 `data/tmp/llm/<章>/<段>.patch`；`core/apply_proposal.py`
在落稿前校验三件事——`[llm_tasks]` 契约（字数/单段/数字白名单）、至少一处事实位（坐标或符号）、脚本复测指标不降。
**验收**：一份候选补丁通过全部门禁且 `make.py compare` 的密度不降；事实位缺失的提案被拒并给出原因。
阶段 2 的试点已跑通：`--weakest` 选中附录 B，模型起草的段落带出处、首句 ≤ 起句上限，闸门 `--dry-run` 放行；
期间暴露并修掉三处设计问题——坐标行号被契约误判为凭空数字、按「整节替换」会删掉子标题（改为**只替换一段**）、
起句长度把引用算进字数（改为引用不计入）。

**事实位**：设计与计划在 `docs/plan/llm-drafter/design.md` 与 `docs/plan/llm-drafter/plan.md`；
场景路由 `llm_provider.json routing.scenario`，契约 `_llm_contract.py`，账本 `data/state/llm-ledger.jsonl`。

### P3 — 预期实施，有空时安排

入选标准：收益明确，但需要等时机或积累。

#### `plan-6` 图示升级（ASCII → 结构化图）

**现状**：关键流程用 ASCII 图表达，宽度受 `ascii_max_cols` 约束，复杂流程难画全。
**动作**：按 `docs/plan/diagram-upgrade/plan.md` 分阶段推进（门禁判据先行 → HTML → PDF → EPUB → 试点），
先挑 2 张最拥挤的流程图改为 SVG，验证三个出口与既有门禁后再决定是否铺开。
**验收**：换图后 `diagrams.py`、`figures.py`、`verify_pdf.py`、`verify_epub.py` 均绿且
每条新判据都有能红的用例；图号引用不变；`make.py check` 与 `deliver` 全绿。
**事实位**：设计与计划在 `docs/plan/diagram-upgrade/design.md` 与 `docs/plan/diagram-upgrade/plan.md`；
图注体例与图号规则在 `../manuals/how-to-write.md` §14，图号唯一与连续由 `audit/structure.py` 判定、
图注词表与长度由 `audit/captions.py` 判定。

#### `plan-12` C 语言源码解析（源码树 → 书）

**现状**：阶段 1–4 已落地——`ingest/languages/c.py` 按目录切包、头文件声明即 public、引号 `#include`
转包级依赖，注册表与 `sources.suffixes` 都已收 `c`，坐标匹配全部按 `sources.suffixes` 现建。
**动作**：还剩阶段 5：按 `docs/plan/c-language/plan.md` 用一棵真实 C 树跑 `digest.py → outline.py →
chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。
**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常
且每包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验。
**事实位**：设计与计划在 `docs/plan/c-language/design.md` 与 `docs/plan/c-language/plan.md`；
分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，
后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

#### `plan-15` 依据化（claims 判据与三类事实块）

**现状**：`source_refs` 只校验已写出的坐标是否过期，不检查强断言是否有依据；分析器只抽包/类型/
API/依赖/坐标，失败路径、不变量、调用链没有产出。
**动作**：按 `docs/plan/evidence-and-claims/plan.md` 分阶段推进（claims 判据 → `failure`/`invariants`
块 → `paths` 块）；句式词表进语言包，抽取按语言适配器实现。
**验收**：claims 判据能红且本书基线可复现；两块新事实块能在正文被引用；路径首尾坐标可解析，断链处显式标注。

**事实位**：设计与计划在 `docs/plan/evidence-and-claims/design.md` 与 `docs/plan/evidence-and-claims/plan.md`；
事实块机制在 `src/python/ingest/factblocks.py`，坐标解析在 `src/python/audit/source_refs.py`。

#### `plan-23` 图例生成器（确定性出图，LLM 只写图注）

**现状**：依赖图已落地（阶段 1）：`lib/figurekit.py`（纯函数：依赖边 + 计数、调用链、块封装）与
`ingest/figureblocks.py`（按 `[chapters.packages]` 归属出图，写进 `<!-- generated:figure:deps -->` 块，重复运行字节一致）。
调用链也已落地（阶段 2）：`--kind chain` 把带出处的摘录里本项目的 `Class.method(` 串成竖向链，每条带出处；
无出处的调用与非本项目的类（库调用）不入链，所以链短但每一步都能打开对应源码。第 3 章依赖图与第 4-5 章调用链均已试出。
阶段 3 的对比表复用 `_mdutil.table`（`api_sections` 已在用），不再单独造轮子；图注与桥接句仍由人/LLM 写，生成块里只有边与步骤。
**动作**：新增确定性图生成：结构图（包/模块依赖）、调用链（沿 `Class.method` 精度）、对比表（同维度取值）三类，
数据来自源码清单与摘录；LLM 只负责「这段该用哪一种」与图注/桥接句文本，不画图。
**验收**：新增图 100% 被正文引用且有桥接句；同一源码两次生成字节一致。

**事实位**：设计与计划在 `docs/plan/figure-generator/design.md` 与 `docs/plan/figure-generator/plan.md`；
生成侧 `ingest/factblocks.py`、`manuscript/case_studies.py` 已有能力，判据 `audit/captions.py`、`audit/figure_clusters.py`。

#### `plan-25` LLM 交叉评审（与门禁取交集）

**现状**：评审端已落地（阶段 1、2）：`core/review_paragraph.py` 按 `--chapter` 或 `--weakest` 选章（同起草端：按 `lib/reader.py` 的三项开判率之和取最弱），把目标小节正文（截断到一段预算）与该章三项开判率、低于下限的项一并交给模型，只收脚本测不到的语义问题；
回稿由 `_llm_contract.record` 记入账本（拦截不了的调用也记一条），findings 落 `data/tmp/llm/review/<章>.json`，跑完退出码 0、模型回稿读不成 findings 数组时退出码 1、用法错误为 2。
**quote 逐字校验**是这一层唯一的硬规则：引用在章正文里找不到即丢弃（只归一空白，改写一律不认），因为打卡在原文上的 finding 才可核查；每条 finding 的 `evidence` 字段仅作待读文本，不当判据。
手稿只读，不碰任何门禁阈值、基线与退出码。
尚未做：与脚本判红项取交集、把差集汇入 `scorecard` 整改视图（阶段 3）。
**动作**：新增只读评审场景：LLM 对已完成段落产出 findings（断言无据、跳跃、术语裸奔、例子不达意），与脚本门禁
取交集（两边都判 → 必修）与差集（只有 LLM 判 → 进 `scorecard` 整改视图，不阻断）。
**验收**：交集为空或每条有解释；评审不改变任何门禁结果。

**事实位**：设计与计划在 `docs/plan/llm-review/design.md` 与 `docs/plan/llm-review/plan.md`；
场景 `routing.scenario.review` 已存在，视图在 `audit/scorecard.py`。

### P4 — 先决门槛未过，暂缓

入选标准：接入前有硬性先决条件，门槛未过不排期。

#### `plan-4` 语言包扩展（第二语种）

**现状**：先决门槛未过——第二语种的手稿尚不存在，语言包换掉文案后没有一个真实语种的正文可供验证「双语等价性」，判据只能自证。另：`data/language/` 只有 `zh.json`，骨架名与练习提示语是中文单份；
图注前缀、跳章引用句式、必备段落名仍写在判据脚本里。
**动作**：按 `docs/plan/language-pack/plan.md` 分阶段推进（判据取值改造 → schema 冻结 →
第二语种包与骨架 → 双语等价性判据 → 产物与交付）；先把取词从脚本挪进语言包且中文版行为
零变化，再上第二语种。
**验收**：第二语种可构建；章节数与图号与中文版逐一对应；`structure.py` 绿；判据脚本里
不出现语种字面量，缺字段回退可见且有断言。
**事实位**：设计与计划在 `docs/plan/language-pack/design.md` 与 `docs/plan/language-pack/plan.md`；
语言资源在 `data/language/`；读取入口见 `technical.md` §3.3。

## 待归档（已完成，等版本发布时移入 `docs/archive/`）

> 收录已完成的迭代：工作已落地，结论在 `changelog.md` 与问题台账里；设计文件等发布时
> 由 `core/docs_archive.py` 整体移入 `docs/archive/v<major>.<minor>/`。本表不占计划编号，
> 每行只给主题目录与结论出处——没有这一节，完成的迭代就会成为没人认领的孤儿目录。

| 迭代目录 | 结论出处 |
| --- | --- |

其余已完成的迭代已随 `docs/archive/v0.1/` 归档。

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — v0.1（2026-11-26 发布）
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — v0.2（2026-11-27 发布）
