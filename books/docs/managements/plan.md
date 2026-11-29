# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.2
> 版本：v0.2
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 32`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-26，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 7 项：P1 1 项（**plan-28**）、P2 2 项（**plan-29**、**plan-30**）、P3 1 项（**plan-31**）、P4 3 项（**plan-6**、**plan-12**、**plan-4**）。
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

#### `plan-28` 状态面板的重复检查

**现状**：一次交付期间日志里出现 6 次「check p0（1 步、0.00s）」，同一秒内连发——面板刷新与检查启动耦合在一起。
**动作**：按 `docs/plan/status-dedup/plan.md` 给面板的检查结果加「时刻 + 结果」，按 5 秒 TTL 复用；按键刷新强制重跑；交付/构建进行中不触发检查。
**验收**：一次交付期间 `check p0` 记录从 6 次降到 ≤1 次；面板仍显示最新结果；三条用例（复用、强制、进行中跳过）通过。
**事实位**：设计与计划在 `docs/plan/status-dedup/`；实现在 `src/python/app/tui.py` 与 `core/menu.py`。

### P2 — 下一阶段就绪（条件满足即开工）

入选标准：价值明确、成本可控，前置条件可判定。

#### `plan-29` 目录链接合进渲染

**现状**：交付档里渲染那一步 68.6s，紧随其后的目录链接步骤 17.4s；后者对已生成的 PDF 再做一次遍历与重写，占交付档约 18%。
**动作**：按 `docs/plan/pdf-links-inline/plan.md` 把链接主流程抽成函数，由 `to_pdf` 在同一步里调用（先做「合并为一步」，渲染期锚定留作后续）；`make.py` 的步骤表相应合并。
**验收**：交付档链接开销 ≤ 5s；`pdf_invariants.py`、`verify_pdf.py`、`epub_diff.py` 全绿，`outline`/`toc_links` 计数不降；失败信息仍能区分渲染与链接。
**事实位**：设计与计划在 `docs/plan/pdf-links-inline/`；实现 `render/pdf_toc_links.py`、`render/to_pdf.py`、`make.py` 步骤表。

#### `plan-30` 四章的读者侧洼地

**现状**：全书坐标密度 10.9/千行、首句结论率 51%，但 ch4-5（47.8%）、ch6-3（45.2%）、ch8（3.08）、ch11-12（3.03）四章落后；不是判据问题，是小节开头不说结论、实现论述缺坐标。
**动作**：按 `docs/plan/chapter-weak-spots/plan.md` 先导出四章最差的 10 个小节，逐节补结论句、换主语、补可解析坐标；每章改完跑一次 `comprehension.py --check` 与 `source_refs.py`。
**验收**：四章首句结论率 ≥ 全书均值、坐标密度 ≥ 6/千行；`comprehension.py --check` 绿且基线只升不降。
**事实位**：设计与计划在 `docs/plan/chapter-weak-spots/`；度量 `lib/reader.py`、判据 `audit/comprehension.py`。

### P3 — 预期实施，有空时安排

#### `plan-31` HTML 内联样式下沉

**现状**：`inline_styles` 1236 → 1975（+60%），`css_bytes` 只涨 7%——样式越来越多写在元素上，结构与表现耦合。
**动作**：按 `docs/plan/html-inline-styles/plan.md` 统计内联样式分布，按元素种类逐类下沉到 `html_shell` 样式表。
**验收**：`inline_styles` 比现状减少 ≥80%、`css_bytes` 增长 <2 KB；页数、字号、栏宽、目录条目数不变；`make.py check` 与 `deliver` 全绿。
**事实位**：设计与计划在 `docs/plan/html-inline-styles/`；实现 `render/to_html.py` 与 `render/html_shell.py`。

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
| `docs/plan/isolation-gate`（**plan-27**） | 套件跑完比对 `books/logs` 与 `books/dist` 的清单（大小+mtime）：会话开始记账、结束比对，有改动即退出码 1 并逐条点名（新增/消失/被改写）；实测故意写一行到 `logs/` 时该次运行退出码 1，正常跑完整套（3,028 条）两份清单一致 |
| `docs/plan/excerpts`（**plan-20**） | 伪代码、说明与表格离开 `text` 围栏：两阶段压缩、嵌套循环、CAS 概率模型、first-fit/best-fit、贪心填充与代价矩阵、R-Tree 种子选择、解析器错误报告与 `prepareStatement()` 调用链改成正文、编号步骤或 Markdown 表格，并修好三处被拆碎的围栏（`ch6-3` 的贪心块与解析错误块）；剩 10 个非图示 `text` 围栏全是格式示意（chunk 元数据行、字节布局、`Properties` 片段、LIRS 状态序列、碎片条形图），逐条有理由 |
| `docs/plan/editorial-backfeed`（**plan-26**） | 骨架为新课带出三种形态（语言包标签的「学习目标」条目块、由 `lib/_excerpt` 按清单坐标取行的源码围栏、术语表别名支撑的 `中文（English）` 对照），起草契约新增列表形态（`single_paragraph = false`，`prose()` 保留 `- ` 起行并拒绝标题与围栏） |
| `docs/plan/evidence-and-claims`（**plan-15**） | `claims` 判据在门禁里；五类事实块（`packages`/`types`/`coords`/`failure`/`invariants`）与 `paths` 调用链都能由适配器抽取并进正文，共十处在正文被引用；`paths` 每条链的首尾坐标可解析，断链标为静态解析中断 |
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
