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

**起点读数（2026-12-04 一次完整交付）**：正文 9.7pt、行距系数 1.46、每页 51 行、831 页、6.24 MB；同一台的 `print_pdf` 97.4s（weld 39.5｜render-parts 37.7｜text-layer 9.9）。这条读数原本登记在问题台账（`rf-191`），因与本节同一件事已归入与本项，不再单列。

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

**验收**：手稿不再出现工具名；连续两次 `build` 后 `books/<书标识>/manuscript/` 无改动；模板缺项时合并稿残留令牌并判红。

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

**现状**：一本书的身份就是「哪个目录里有 `books/<书标识>/meta/book.toml`」（`lib/_config.config_file_of`），`[paths]` 的每个取值一律以**书根**为原点。因此现在一个工作树＝一本书，多本书的并存方式是并列的兄弟书根，由 `[paths] library`（缺省＝书根的父级）发现，`candidate_books()`／`books_in()`／`bookctl new`／`snapshot adopt` 全按这条契约走；`data/snapshots/<书 slug>/<日期>-<标签>/` 之所以带书的子目录，是因为它是**多本书共用的冻结仓库**，而在办的手稿与配置是恰好一本书的工作副本。用户在讨论图示资产根时提出：`books/<书标识>/meta`、`books/<书标识>/manuscript`、`books/<书标识>/state`、`books/<书标识>/srcref` 都是「书相关」的配置、手稿、状态与数据，是否也应像 `data/snapshots/` 一样按书分子目录，让一个树里能并放在办的多本书。
**已落地（阶段 1：身份层与路径层）**：布局契约选定为容器形态，判据集中在新增的 `lib/_books.py`——书根认标准/铺平/容器三种形态，容器里 `data/config/`、`data/language/` 属树，`[paths]` 相对书根；选书是显式选择（唯一一本即那本，多本时 `--book <书标识>` 或 `BOOK_ROOT`，缺省报错并列出可选书）。`Config.tree_root` 承载树级策略与语言包，模板在书内缺省时回落树的 `data/templates`。用例：`test_lib_config_books.py::ContainerTest` 六条（唯一书、多书拒绝并点名、按书标识解析、未知书标识报可选、树级策略 + 书级路径、从子目录向上发现）。**阶段 3 已落地**：`bookctl new` 在容器里把新书造在 `books/<书标识>/`，并写容器形态的 `[paths] book = "meta"`；`candidate_books()` 与 `Config.library_dir()` 把容器的书一并列出，TUI／Web 的书目屏因此自动看见它们（形态不用改：选书本来就是一次 `candidate_books()` 列表＋`--book`/`BOOK_ROOT` 的选择）；`folder.md` 的布局条款改为三种形态并写明容器里哪些目录属树。用例：`ContainerTest` 八条（含「parse 坏掉时先报文件名」「新书落在容器里」）。

**阶段 4 已试跑两次，尚未落地**：把本书搬进容器目录后，门禁的红集中在两堆——**文档引用**（75 处仍写 `books/<书标识>/meta/…`、`books/<书标识>/manuscript`）与**按书相对路径打键的基线**（`captions`／`audit_ascii`／`readability`／`style_rules`／`content_depth` 各一批）。代码侧的前置已经完成：`BOOK_ROOT`（书）与 `TOOLCHAIN_ROOT`（工具链树）拆成两个名字，`excluded_dirs()` 与 `file_length` 改走访问器，`_contained` 允许书引用树内共享目录。**剩余顺序固定**：改完那 75 处文档引用 → 重记五份基线（需具名评审）→ 再搬目录，每次只搬完就跑 `make.py check`。

**动作**：先定布局契约，再动代码——三条候选（现状 + `library`／`books/<书标识>/` 容器／`data/<书标识>/…` 与快照同构）的代价、判据与弃取理由见 `docs/plan/book-layout/design.md` §3–§4，分阶段步骤与每阶段的通过条件见同目录 `plan.md`。本项只记决策门槛：选定之前不提交实现改动。
**验收**：选定方案后按 `docs/plan/book-layout/plan.md` §3 的四条判据验收——`make.py check` 与 `deliver` 全绿、书的增删改名不改任何脚本、每条新判据都有能红的用例、写者边界不变。
**事实位**：书身份与发现 `lib/_config.py`（`config_file_of`、`candidate_books`、`books_in`、`Config.__init__`），布局条款 `technical.md` §2.5，路径与阈值的归属 §3.2，`[paths]` 清单 `books/<书标识>/meta/book.toml` 与 `lib/_defaults/*`，快照子目录先例 `lib/_snapshot.py`、`manuscript/snapshot.py`；相关前置：图示资产根是否也走同一个 slug 命名空间（`plan-6`）；设计与分阶段步骤在 `docs/plan/book-layout/design.md` 与 `docs/plan/book-layout/plan.md`。

## 已完成

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — 0.1
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — 0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — 0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — 0.4
- [`archived_plan.0.5.md`](../archive/v0.5/archived_plan.0.5.md) — 0.5
- [`archived_plan.0.6.md`](../archive/v0.6/archived_plan.0.6.md) — 0.6
