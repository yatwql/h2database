# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 40`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-39，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 7 项：P4 4 项（**plan-6**、**plan-12**、**plan-4**、**plan-39**）、P3 3 项（**plan-35**、**plan-36**、**plan-38**）。
单项的范围、验收与事实位只在本文维护；系统怎么搭见 `technical.md`，怎么验证见
`testplan.md`。

---

**状态词只有三个**：`待办`（P1–P4，按时机分档）、`已完成`（当前版本，发布时随快照归档）、
`归档`（`docs/archive/` 下的历史计划）。一项完成后从待办表删除、进「已完成」，
发布后整表移入归档——不写「已解决」「已处理」「待归档」等同义词。

## 当前迭代待办

> **P1** = 当前待办（立即执行） · **P2** = 下一阶段就绪（条件满足即开工） ·
> **P3** = 预期实施，有空时安排 · **P4** = 先决门槛未过，暂缓。
>
> 分档表达时机，不改变编号；一项完成后从表中删除，摘要写进 `changelog.md` 对应版本段。

> **归档放弃项边界（禁止重提）**：不做通用静态站点生成器、不追求门禁的语义智能、
> 不做多书合一构建、不替代版本控制（理由见 `technical.md` §10）。

### P1 — 当前待办（立即执行）

入选标准：不做就让门禁或文档事实失去意义。

### P2 — 下一阶段就绪（条件满足即开工）

入选标准：价值明确、成本可控，前置条件可判定。

### P3 — 预期实施，有空时安排

#### `plan-35` 减表：把表格总量压回提出时的量级

**现状**：表格 80 → 133 张、表行 651 → 1,104（与 2026-06-15 产物同口径），标准版 843 → 849 页、印刷版 738 → 831 页（+12.6%）。工具链侧的两个方向已经处理完并收口：宽表拆分完成（超版心宽度块 14 → 9、最宽代码行 2,187 → 1,189 列），列宽自适应实现后因页数 +13.7% 被否决（默认关闭）。剩下的是内容决策：表格是写进去的。

**动作**：逐章列出表格数与表行数，把「键 → 说明」型大表改两列清单或并入正文；`max_table_rows` 超限的 4 张（`ch1-2` 23 行、`ch7` 21 行两张、`ch6-1` 21 行）先处理；两处示意图（`ch6-3` 图 6-93、`ch7` 图 7-8）保持原样，它们是图不是数据表。

**验收**：表格总数与表行数各 ≤ 90 张 / ≤ 700 行，或逐章写明不减的理由；`max_table_rows` 超限表归零；标准版 ≤ 855 页、印刷版 ≤ 800 页；`structure`／`smart`／`readability` 绿。

**事实位**：设计与逐章清单在 `docs/plan/table-volume/design.md` 与 `docs/plan/table-volume/plan.md`；读数来自 `make.py compare --artifacts <快照>`，表格判据在 `audit/structure.py`、`audit/smart.py`，列宽策略见 `lib/_mdtable.py`（默认关）。

#### `plan-36` 印刷版页数与正文密度的取舍

**现状**：印刷版正文 5.7 → 9.7 pt、行距系数 1.211 → 1.464、每页行数 84 → 51，页数 738 → 831（+12.6%），字节反而 −12.9%。字号变大是「可读性优先」的结果，但页数上涨的成本（纸张、印刷）没有对应的决策记录；`stability` 已把 页数／字节／每页行数／正文 pt／行距系数 五项记进基线，但「接受哪一档」仍是人未决定的。

**动作**：给 `layout_print_lead_target` 与 `layout_print_chars_per_line` 各定两档（现状 / 更紧一档），各跑一次 `make.py print`，把页数、正文 pt、行距系数、`DENSITY` 与 `CODE_LEAD` 读数记下来；选定一档并写进 `technical.md` 的版式表，另一档作为注释说明为何没选。

**验收**：版式表里出现该档的四个数字与选择理由；`stability` 的印刷版五项与所选档一致；`verify_pdf --print --require-toc-links` 绿。

**事实位**：设计与分档计划在 `docs/plan/print-density/design.md` 与 `docs/plan/print-density/plan.md`；实现是 `render/print_profile.py`、`lib/_defaults/layout.json`、`data/config/base.json [toolchain]` 的 `layout_print_*`；读数 `lib/pdf_layout.py`。

#### `plan-38` 整段通稿进模板

**现状**：`templates.toml` 只放章节骨架的句子，而「致谢工具署名」「文末免责声明」这类整段文字只能手写进手稿；
一旦手稿里写死工具名，版本门禁的「书里不得出现工具名」就会与它冲突。

**动作**：`templates.toml` 增 `[tokens]` 表（变量取自 `lib/_version.py` 与 `book.toml [project]`），
`lib/_facts.template_facts()` 解析、`fill()` 合并。**已落地四段**：`ack_toolchain`、`ack_reviewers`、
`source_compat`（配套新增 `[project].source_upstream` 并登记）、`disclaimer`；手稿只留令牌。
**剩余候选**：阅读指南开篇（需先定「通用句式」边界，避免把书的判断写进模板），见计划文件。

**验收**：手稿不再出现工具名；连续两次 `build` 后 `data/manuscript/` 无改动；模板缺项时合并稿残留令牌并判红。

**事实位**：设计与候选清单在 `docs/plan/template-tokens/design.md` 与 `plan.md`；解析在 `lib/_facts.py`，
模板在 `data/templates/templates.toml`，令牌判据在 `audit/version_consistency.py`。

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

#### `plan-39` 书籍相关目录按书分子目录（多书共处一个树）

**现状**：一本书的身份就是「哪个目录里有 `data/book/book.toml`」（`lib/_config.config_file_of`），`[paths]` 里 `manuscript`／`book`／`state`／`srcref`／`tmp`／`baselines` 的取值一律以**书根**为原点。因此现在一个工作树＝一本书，多本书的并存方式是并列的兄弟书根，由 `[paths] library`（缺省＝书根的父级）发现，`candidate_books()`／`books_in()`／`bookctl new`／`snapshot adopt` 全按这条契约走；`data/snapshots/<书 slug>/<日期>-<标签>/` 之所以带书的子目录，是因为它是**多本书共用的冻结仓库**，而在办的手稿与配置是恰好一本书的工作副本。用户在讨论图示资产根时提出：`data/book`、`data/manuscript`、`data/state`、`data/srcref` 都是「书相关」的配置、手稿、状态与数据，是否也应像 `data/snapshots/` 一样按书分子目录，让一个树里能并放在办的多本书。
**动作**：先定布局契约，再动代码。三条候选（需一次决策，不得边写边定）：
① **现状 + `library`**——一书一树、多书并列，`[paths] library` 指向父目录；成本最低，但不满足「一个树里放多本书的在办副本」。
② **容器形态**——书根下加 `books/<slug>/`，`data/book`／`data/manuscript`／`data/state`／`data/srcref` 都落进该子目录；需要新增「活动书」概念（显式键或从 cwd 推断）、`config_file_of` 认嵌套形态、`bookctl new`／`snapshot adopt`／TUI／Web 的选书路径同步，且 `[paths]` 全部键的「相对什么」要重新定义一次。
③ **`data/<slug>/…` 与快照同构**——`snapshots` 与在办目录共用一个 slug 命名空间；代价是「配置在哪」重新变成需要推断的第二处声明，与 `rf-167`（五处各自拼 `data/book/book.toml`）刚收敛的方向相反。
无论选哪条，都要先写进 `technical.md` §3.1 的布局条款与 §3.2 的 `[paths]` 语义，再改实现；②③ 还必须给出「同一时刻只有一本书可写」的边界（本仓一条纪律：一个工作树只有一个写者）。
**验收**：选定方案后 `make.py check` 与 `deliver` 全绿；`bookctl new` 在容器形态下创建的树能被 `candidate_books()` 发现并切换；`[paths]` 每个键的基准在同一份文档里有唯一定义；书的增删不改任何脚本；新增判据都要有能红的用例。
**事实位**：书身份与发现 `lib/_config.py`（`config_file_of`、`candidate_books`、`books_in`、`Config.__init__`），布局条款 `technical.md` §3.1，`[paths]` 语义 §3.2，路径清单 `data/book/book.toml` 与 `lib/_defaults/*`，快照子目录先例 `lib/_snapshot.py`、`manuscript/snapshot.py`；相关前置：图示资产根是否也走同一个 slug 命名空间（`plan-6`）；设计与分阶段步骤在 `docs/plan/book-layout/design.md` 与 `docs/plan/book-layout/plan.md`。

## 已完成

只列**当前版本**完成的迭代；发布时由 `core/docs_archive.py` 把设计目录与
本表所在版本的快照移入 `docs/archive/v<major>.<minor>/`，活动文件不再保留旧行。

| 迭代目录 | 结论出处 |
| --- | --- |
| `docs/plan/evidence-density`（**plan-37**） | 逐章证据密度：两章最低（`ch9-10` 4.7、`ch6-2` 5.6）经判断属「格式/算法叙述为主」，不补；`style.json [evidence]` 的下限从 0.4/8.0 抬到 **4.0/11.0**（今日最弱一章之下）作棘轮，段落依据率仍为 0（附录无正文段落） |
| `docs/plan/layout-base`（**plan-32**） | 版式缺省成为数据：`lib/_defaults/layout.json` 给出 `reading`／`compact` 两档（`reading` 逐键等于原先的 `DEFAULTS`，`compact` 每行 45em、正文 13–14px），`lib/layout.py` 从它载入并由 `[toolchain] layout_profile` 选档、档位之上逐键覆盖，未知档位作为配置问题上报后回落默认档；键登记在 `config-schema.json`，解析顺序写在 `how-to-config.md` 的版式表。`reading` 档下本书两份产物的度量与改动前逐项相同；选档、逐键覆盖、未知档位、`compact` 度量小于 `reading` 各有用例（`test_lib_layout`），`config_schema` 与 `check-docs` 绿 |
| `docs/plan/rename-books-dir`（**plan-34**） | 工具链目录 `books/` → `bookwright/`：全仓 `git mv` + 路径引用替换（代码字面量、脚本相对路、钩子与 CI、配置、全部管理文档）；门禁在新路径下全绿，`bookctl new` 的新书在新树下可构建 |
| `docs/plan/font-subsets`（**plan-33**） | 分卷字体程序 152 → 6（一面一份），两版整档各降约 2.74 MiB；根因与实测见 `review-findings.md` rf-124，开关 `pdf_font_merge` 落在书里、工具链缺省仍为 false |

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — v0.1
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — v0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — v0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — v0.4
