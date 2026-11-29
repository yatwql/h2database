# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.2
> 版本：v0.2
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 27`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-26，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 6 项：P1 1 项（**plan-26**）、P2 1 项（**plan-20**）、P3 1 项（**plan-15**）、P4 3 项（**plan-6**、**plan-12**、**plan-4**）。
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

#### `plan-26` 编辑要素回灌骨架与起草契约

**现状**：七个要素的形态只在本书记录里成立，生成侧一个都还没有。`ingest/chapters.py` 的骨架会写
「本章小结」「常见误区」（每章三条「误区 + 为什么」）、「术语对照」（条目指到书末术语表，不给英文
原名）、包/类型/依赖表与少量 `> 提示：` 区块；它不写章首的「章节要点」条目块，也不写围栏源码。
于是新手书在教程档的三项下限上从零起算——学习目标（骨架计 0，下限 3）、代码清单（0，下限 5）、
术语对照（0，下限 10）；手册档不判这三项，所以只有教程档与实战档会红。起草端还有第二道折损：
`[llm_tasks]` 只约束字数、段数与数字，而 `prose()` 把回稿压成单段（剥掉列表符号），哪怕契约定下
条目化的小结也落不进手稿。这一步原本是编辑风格档迭代计划的阶段 2 第 2 步
（docs/plan/editorial-profile/plan.md），那一项只落下了手稿侧，因此单独立为一项。

**动作**：按 `docs/plan/editorial-backfeed/plan.md` 分两步推进——先让骨架产出章首「章节要点」条目块
（标签取语言包 `sections.goals`）、至少一条源码围栏（正文由 `manuscript/excerpt.py` 按清单坐标取行）
与带英文原名的术语条目；再给起草契约加一个条目形态的任务，让 `prose()` 按任务收口而不是一律压平。

**验收**：在试验书目上新生成一章，`audit/editorial.measure_files` 对它量出 `learning_goals ≥ 3`、
`code_listings ≥ 1`、`term_pairs ≥ 1`，三种形态各有一条能红的用例；本书手稿与
`data/baselines/editorial.json` 不变；`make.py check` 与 `make.py build` 全绿。

**事实位**：设计与计划在 `docs/plan/editorial-backfeed/design.md` 与 `docs/plan/editorial-backfeed/plan.md`；
骨架在 `src/python/ingest/chapters.py`，起草契约在 `data/book/book.toml [llm_tasks]` 与语言包 `prompts`。

### P2 — 下一阶段就绪（条件满足即开工）

入选标准：价值明确、成本可控，前置条件可判定。

#### `plan-20` 源码摘录优先（可核验的实现论述）

**现状**：判据与生成器已落地（摘录头行接受 `文件:起-止`，无省略逐行相等、`// ...` 按子序列校验；`excerpt.py --check/--repair` 可复核与重定位）。**验收目标已重定**：原口径「`text` 围栏降到 600 以下」在本书量错了对象——围栏里绝大多数是 ASCII 图（结构示意、时间线、区块布局），压到 600 等于删掉三百多张图；现在的目标改为「凡是把伪代码或说明文字塞进 `text` 围栏的，那个围栏必须消失」：要么变成可核验的源码摘录（`文件:行号` 头 + 真实行），要么拆成正文段落、编号步骤或 Markdown 表格；ASCII 图与格式示意（chunk 布局、hex 与 Properties 片段）保留。按这条口径已改完 17 处（清单内 14 处，另有 3 处同类顺带处理）：ch6-1 的吞吐量表转表格；ch6-2 的碎片根因图拆成「图 + 正文」、LIRS 算法流程与 `allocate`/`isFragmented` 换成 `CacheLongKeyLIRS.java`/`FreeSpaceBitSet.java` 摘录、合并场景转表格、递归与迭代的分裂对比转「摘录 + 表格」；ch6-3 的 `calculateBestPlan`、`getMaxBruteForceFilters`、`Plan.calculateCost`、遗传算法突变（`calculateGenetic`/`shuffleTwo`）、R-Tree 查找与插入、Tokenizer 与 Parser 设计；ch8 的外连接；ch9-10 的 XTS 段。实测：全书 40,468 → 40,498 行、围栏 1,040 → 1,046（`text` 925 → 915、`java` 109 → 125、`sql` 6）、坐标 285 → 327、摘录 29 → 44 条、图 599 张不变、表格行 751 → 777。**剩余 17 块**：把表格画在围栏里的 6 处（ch6-1 的写放大表 1 处、ch6-2 的条目类型/操作/影响范围 3 处、ch6-3 的复杂度与恢复策略表 2 处），伪代码带图的 11 处（ch4-5 的事务状态 2 处、ch6-1 的分裂策略与 CAS 概率模型、ch6-2 的 Phase 1 步骤与缓存分层、ch6-3 的策略-表数关系、贪心选择、二维矩形与 R-Tree 分裂、ch8 的嵌套循环）；LIRS 状态序列与 chunk/Properties 片段这类示意留作说明性围栏。

**动作**：存量已清零（16 处按源码重新生成）；坐标下限随最弱章（ch11-12 的 0.4）从 0.3 抬到 0.4。剩余按同一口径逐块推进：先存量表（改成 Markdown 表格，行数可被 `structure.py` 的表格判据核验），再伪代码带图的 11 处（能摘则换成 `lib/_mdutil.draws_figure()` 不认的真源码，不能摘则拆成编号步骤并指向已有摘录）。
**验收**：生成器产出直接过判据且可复现；改一行代码即红；把伪代码或说明塞进 `text` 围栏的写法不再出现（ASCII 图与格式示意除外），每处替换都由 `excerpt.py --check` 复核。

**事实位**：设计与计划在 `docs/plan/excerpts/design.md` 与 `docs/plan/excerpts/plan.md`；
判据 `src/python/audit/content_depth.py`，源码定位 `[sources].src_main`，存量基线 `data/baselines/content-depth.json`。

### P3 — 预期实施，有空时安排

#### `plan-15` 依据化（claims 判据与三类事实块）

**现状**：`claims` 判据（强断言须带依据）在门禁里运行；`ingest/factblocks.py` 能生成 `packages`/`types`/`coords`/`failure`/`invariants` 五类块，五类都已在正文被引用，共九块：`packages` 五块（ch3 §3.1、ch4-5 §5.1、ch6-1 §6.1、ch7 §7.1、ch8 §8.1）、`types-1` 一块（ch3 §3.1，只上了第一块，表内是该章两个主责包里规模较大的那个包的四个类型）、`coords` 一块（ch6-1 §6.1，该章两个包的公开入口行号；表按 20 行封顶，封顶行全被第一个包占满、第二个包一行未进，导语点名列出的是哪个包、其余几条不在表内）、`failure` 一块（ch7 §7.1，本章四个包的失败入口共 403 条——`throw` 383 条、声明 `throws` 20 条；表按 20 行封顶，封顶行按包轮流取，四个包各 5 行，导语点名四个包各占几行与其余 383 条不在表内）、`invariants` 一块（ch6-1 §6.1，两个包共 18 条——`assert` 8 条、注释 10 条，未触及封顶，全部列出；导语写明注释一项是六个词匹配的结果、不是源码里全部的不变量，并指一行命中的坐标作例）。每块前后各一句正文，都在标记之外；`--refresh-facts` 全书字节不变，二次插块是 no-op。块落在哪一节由新增的 `--at <标题前缀>` 指定：骨架标题是生成器写的、小节标题是人写的，自动锚按节号会落到别的小节（类型块会落到 §3.2.1「jdbc 包」），点名后块开在该小节标题之下、本节正文之前，块体仍由生成器产出。ch3/ch6-1/ch8 三章正文里没有专讲本章主责包的小节（ch3 通篇不提它主责的那两个包），按第 7 章的先例开在首节并在引导句里说明。抽取在语言适配器（`ingest/languages/java.py`）：`failure` 取 `throw` 语句点名的类、声明的 `throws` 类型与语句里的 `ErrorCode` 常量/工厂方法/消息字面量，`invariants` 取 `assert` 语句与带 never/always/must/必须/绝不/只会 任一词的整块注释。两份清单都只读代码——注释先整段抹成空格（行号不动）、跨行写的调用按逻辑语句合拢、`assert` 的条件与 `:` 后的消息分开记（消息只在带文字的字面量里保留）、一条注释规则按整块计一行；词表随清单进 `data/state/source-inventory.json`，由块导语点名。适配器不抽就是空表，空块渲染成一句「没有记录」而不是报错；`chapters.py` 只读 `data/state/outline.json`（清单的唯一读者是 `outline.py`）。**未上块的七处**：ch1-2、ch9-10、ch11-12 是多章合一文件，骨架对每个章号各出一块、插块通路取最后一块，块体只含第二个章号那半的余数（三处各只列出一个包，同文件的其余包整个漏掉），插进去就是一句关于本章代码范围的假话，故跳过；附录 A/B 不占包，骨架里的包表是空表；ch6-2/ch6-3 在 `[chapters.numbering]` 里没有章号，插块通路按章号表遍历，走不到它们——这两条也是 `invariants` 没落在最该落的包上的原因：`assert` 最多的那个包（135 处）归 ch6-2，可达的章里只有 ch6-1 排得上。上块时修掉两处上游缺陷：Java 包注释抽取曾把 Javadoc 锚在文件末尾（`DOC_RE` 的 `\s*$`），于是一个都不命中，生成器又把「没抽到」写成「无包注释」这一关于源码的断言——现在包注释取自 `package-info.java`，抽不到就渲染成 `—`。实测表格行 932 → 974、坐标 360 → 399、行数 40,918 → 40,988，摘录 44、围栏 1,059 与图 599 不变；`packages`/`types`/`coords` 那七块与它们的读数不变。
**动作**：三处多章合一文件的包表要能上块，得先让骨架对这类文件只出一块（文件级包表）或给块名带上章号——那是生成器的块布局，不是插块侧能补的；`failure`/`invariants` 已落地，剩下按 `docs/plan/evidence-and-claims/plan.md` 的 `paths` 推进：语言内调用图、断链显式标注。**验收差一条**：第一条（`claims` 判据能红且基线可复现）与第二条（`failure`/`invariants` 两块新事实块在正文被引用）已满足；第三条「路径首尾坐标可解析、断链处显式标注」要等 `paths` 块落地。故仍在办。
**验收**：claims 判据能红且本书基线可复现；两块新事实块能在正文被引用；路径首尾坐标可解析，断链处显式标注。

**事实位**：设计与计划在 `docs/plan/evidence-and-claims/design.md` 与 `docs/plan/evidence-and-claims/plan.md`；
事实块机制在 `src/python/ingest/factblocks.py`，坐标解析在 `src/python/audit/source_refs.py`。

### P4 — 先决门槛未过，暂缓

入选标准：接入前有硬性先决条件，门槛未过不排期。

#### `plan-4` 语言包扩展（第二语种）

**现状**：先决门槛未过：第二语种的手稿尚不存在，换掉语言包后没有真实语种的正文可验证「双语等价性」；`data/language/` 目前只有 `zh.json`。
**动作**：按 `docs/plan/language-pack/plan.md` 分阶段推进（判据取值改造 → schema 冻结 →
第二语种包与骨架 → 双语等价性判据 → 产物与交付）；先把取词从脚本挪进语言包且中文版行为
零变化，再上第二语种。
**验收**：第二语种可构建；章节数与图号与中文版逐一对应；`structure.py` 绿；判据脚本里
不出现语种字面量，缺字段回退可见且有断言。
**事实位**：设计与计划在 `docs/plan/language-pack/design.md` 与 `docs/plan/language-pack/plan.md`；
语言资源在 `data/language/`；读取入口见 `technical.md` §3.3。

#### `plan-6` 图示升级（ASCII → 结构化图）

**现状**：未开始，且前置是一个产品决策——把复杂流程从 ASCII 换成分层结构化表达，要先决定载体（SVG / 位图 / 布局引擎自绘）与随之而来的验证方式（`verify_pdf` 目前只认文字层与字体），这两条不定，写再多生成器也只是换一种 ASCII。已落地的确定性生成（依赖图、调用链）仍走 ASCII，受 `ascii_max_cols` 与 `diagrams.py` 约束。
**动作**：按 `docs/plan/diagram-upgrade/plan.md` 分阶段推进（门禁判据先行 → HTML → PDF → EPUB → 试点），
先挑 2 张最拥挤的流程图改为 SVG，验证三个出口与既有门禁后再决定是否铺开。
**验收**：换图后 `diagrams.py`、`figures.py`、`verify_pdf.py`、`verify_epub.py` 均绿且
每条新判据都有能红的用例；图号引用不变；`make.py check` 与 `deliver` 全绿。
**事实位**：设计与计划在 `docs/plan/diagram-upgrade/design.md` 与 `docs/plan/diagram-upgrade/plan.md`；
图注体例与图号规则在 `../manuals/how-to-write.md` §14，图号唯一与连续由 `audit/structure.py` 判定、
图注词表与长度由 `audit/captions.py` 判定。

#### `plan-12` C 语言源码解析（源码树 → 书）

**现状**：阶段 1–4 已落地（`ingest/languages/c.py` 按目录切包、头文件声明即 public、引号 `#include` 解析、清单与大纲可用）。**未做**阶段 5，而阶段 5 的门槛不在代码：本仓库只带被分析的那棵 Java 树，没有真实 C 树可跑；`digest.py` 换树要先有 `[sources].src_main` 指向的 C 工程，否则只能拿合成样例自证，那正是验收要防的。
**动作**：还剩阶段 5：按 `docs/plan/c-language/plan.md` 用一棵真实 C 树跑 `digest.py → outline.py →
chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。
**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常
且每包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验。
**事实位**：设计与计划在 `docs/plan/c-language/design.md` 与 `docs/plan/c-language/plan.md`；
分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，
后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

## 待归档（已完成，等版本发布时移入 `docs/archive/`）

> 收录已完成的迭代：工作已落地，结论在 `changelog.md` 与问题台账里；设计文件等发布时
> 由 `core/docs_archive.py` 整体移入 `docs/archive/v<major>.<minor>/`。本表不占计划编号，
> 每行只给主题目录与结论出处——没有这一节，完成的迭代就会成为没人认领的孤儿目录。

| 迭代目录 | 结论出处 |
| --- | --- |
| `docs/plan/llm-review`（**plan-25**） | 只读评审 + 与脚本判红项取交集的合并视图；第 7 章真机评审 5 条 findings 全部逐字校验通过，合并视图交集为空、差集分列；评审不改门禁与基线 |
| `docs/plan/editorial-profile`（**plan-14**） | 七个要素全部开判，本书手稿逐章达到**教程档**下限（学习目标 3、要点回顾 4、常见误区 1、代码清单 5、术语对照 10、提示区块 2、表格密度 1.5）：四项此前只报数的要素按「补内容 → 开判 → 重记基线」逐个打开——术语对照 ch7/ch8 8→10、5→10；表格密度 ch1-2/ch7/ch8/ch9-10 0.45/0.54/0.88/0.75 → 1.72/1.88/1.76/1.80 张每千行；代码清单 ch1-2/ch3/ch6-1/ch11-12 1/1/3/2 → 5/5/5/5，13 条摘录全由 `excerpt.py` 生成并过 `--check`；清单的编号与正文引用仍归渲染期，判据只数条数。**换档只验证到判据行为**：未启用的元素只报数、启用的按本档下限判定，每个形态各有能红的用例；本书的**内容**只在教程档验过——`manual` 只判要点回顾（下限 3，本书最少的一章 4 条），`hands-on` 有缺口：换成 `hands-on`（代码清单 8、术语对照 8、提示区块 3、常见误区 2、表格密度 2.0）时，十个章文件里代码清单五个不足（ch1-2、ch3、ch6-1、ch11-12 各 5 条，ch6-2 7 条）、表格密度五个不足（ch1-2 1.72、ch6-3 1.64、ch7 1.88、ch8 1.76、ch9-10 1.80）、常见误区一个不足（ch3 1 条），学习目标、术语对照、提示区块三项无缺口。生成侧的回灌未做，另立一项在 P1 |
| `docs/plan/tabular-comparisons`（**plan-13**） | 附录 A 三条路径对照与附录 B 版本差异表落地；「升级与回滚」无对应正文，不单独立表 |
| `docs/plan/llm-contract-drafting`（**plan-16**） | `[llm_tasks]` 契约、ledger、违约回退到确定性文本；自评审由交叉评审一项承接 |
| `docs/plan/snapshot-identity`（**plan-18**） | 快照 identity、按书分层目录、`adopt`、`diff --cross`、`list --book/--source` 全部落地 |
| `docs/plan/coordinate-density`（**plan-19**） | `evidence` 三项密度开判（0.4 坐标/千行、8 符号/千行），本书全绿 |
| `docs/plan/reader-obstacles`（**plan-21**） | `audit/comprehension.py` 六项读者侧指标；表达层判据从它开判 |
| `docs/plan/expression-checks`（**plan-22**） | 首句结论率、摘录解释率、图示引用率开判并逐章棘轮；其余三项只报数 |
| `docs/plan/figure-generator`（**plan-23**） | `lib/figurekit.py` 依赖图与调用链，`ingest/figureblocks.py` 写块；对比表复用 `_mdutil.table` |
| `docs/plan/llm-drafter`（**plan-24**） | `core/draft_paragraph.py` 起草 + `core/apply_proposal.py` 三闸落稿，真机试点通过 |

其余已完成的迭代已随 `docs/archive/v0.1/` 归档。

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — v0.1（2026-11-26 发布）
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — v0.2（2026-11-27 发布）
