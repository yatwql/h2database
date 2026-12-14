# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 76`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-73，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 6 项：P1 空、P2 1 项（**plan-75** 生成块按章白名单）、P3 空、P4 5 项（**plan-4**、**plan-6**、**plan-12** 先决门槛不在本仓；**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，暂缓）
单项的范围、验收与事实位只在本文维护；系统怎么搭见 `technical.md`，怎么验证见
`testplan.md`。

---

**状态词只有四个**：`待办`（P1–P4，按时机分档）、`进行中`（已有一部分落地，余下仍开放）、
`已完成`（当前版本，已完成内容可随时迁入当前版本目录）、`归档`（`docs/archive/` 下的历史计划）。一项完成后从待办表删除、
进「已完成」；已完成的行**随时**可迁入当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时再把剩下的整段
快照一并迁出——不写「已解决」「已处理」「待归档」等同义词。`进行中` 有义务：
状态行各用一句说清**已落地的是什么**与**仍开的是什么**，两句缺一句就等于没标状态。

## 当前迭代待办

### P1 — 当前待办（立即执行）

入选标准：不做就让门禁或文档事实失去意义。

### P2 — 下一阶段就绪（条件满足即开工）

入选标准：价值明确、成本可控，前置条件可判定。

#### `plan-75` 生成块按章可配置（白名单与落点）
**状态**：待办。

**现状**：`chapters.py --insert-markers` 是「骨架给什么就插什么」——本次给 4 个章各插 11–12 块，直接带来 +46 张表、+407 处源码坐标、+954 处行内代码，而正文只涨 2.0%；`ch11` 的坐标密度因此到 102.56/千行（全书 25.88）。附录 A/B 也会被建议插 `packages`/`api`，说明「插哪些块」需要按章声明，而不是按骨架全量。

**动作**：在 `book.toml` 加一张按章的生成块白名单（键沿用 `[chapters]`），`marker_mode` 只插白名单内的块；未声明的章沿用现行「全量插入」以保持兼容，并在报文里说明用的是默认。

**验收**：`--check-markers` 对附录不再建议 `packages`/`api`；白名单声明后逐章插入的块数可从配置复算；1-1 的刷新覆盖率不因此下降。

**前置**：无（本次插入的块已落地，可先按章评审后回收不需要的）。

**事实位**：`docs/plan/fact-marker-whitelist/`、`ingest/factblocks.py`（`marker_mode`、`plan_insertions`）。

### P3 — 预期实施，有空时安排

### P4 — 先决门槛未过，暂缓

入选标准：先决条件不在本仓或尚未具备。

#### `plan-4` 语言包扩展（第二语种）
**状态**：待办。

**现状**：先决门槛未过：第二语种的手稿尚不存在，换掉语言包后没有真实语种的正文可验证「双语等价性」；`data/language/` 目前只有 `zh.json`。取词改造已落地一半：图号标签与分隔符已由语言包 `figures` 段提供（台账 `rf-279`），其余取词仍在脚本里。

**动作**：按 `docs/plan/language-pack/` 分阶段推进（判据取值改造 → schema 冻结 → 第二语种包与骨架 → 双语等价性判据 → 产物与交付）：先把取词从脚本挪进语言包且中文版行为零变化，再上第二语种。

**验收**：第二语种可构建；章节数与图号与中文版逐一对应；`structure.py` 绿；判据脚本里不出现语种字面量，缺字段回退可见且有断言。

**前置**：第二语种的源码树与读者需求

**事实位**：`docs/plan/language-pack/`；语言资源在 `data/language/`；读取入口见 `technical.md` §3.3。

#### `plan-6` 图示升级（ASCII → 结构化图）
**状态**：待办。

**现状**：阶段 1–4 的判据齐（`diagrams.py` 计图片型图源、PDF 侧认矢量、EPUB 侧 `IMAGES` 判据＝图片资源数 == 合并稿图片引用数）；试点为 `ch7` 四张（图 7-5、7-8、7-11、7-75）以资产形态入书，`--check` 逐字节一致，三个出口与 `diagrams.py`、`figures.py` 全绿（HTML／EPUB／PDF 的体积与页数读数见 `design.md` §6.5）。未决两条：载体（SVG／位图／布局引擎自绘）与随之而来的验证方式（`verify_pdf` 只认文字层与字体）没定，按画法的铺开规模上限也没定；确定性生成（依赖图、调用链）仍走 ASCII，受 `ascii_max_cols` 与 `diagrams.py` 约束。

**动作**：按 `docs/plan/diagram-upgrade/` 分阶段推进（门禁判据先行 → HTML → PDF → EPUB → 试点），先定载体与画法两条，再定下一批范围；「四项读数不过就停在试点」的判据见 `design.md` §6.5。

**验收**：换图后 `diagrams.py`、`figures.py`、`verify_pdf.py`、`verify_epub.py` 均绿且每条新判据都有能红的用例；图号引用不变；`make.py check` 与 `deliver` 全绿。

**前置**：重返条件：结构化渲染在抽检章上 `text_coverage ≥ 0.98` 且不丢字段／方法／旁注

**事实位**：`docs/plan/diagram-upgrade/`；图注体例与图号规则在 `../manuals/how-to-write.md` §14，图号唯一与连续由 `audit/structure.py` 判定、图注词表与长度由 `audit/captions.py` 判定。

#### `plan-12` C 语言源码解析（源码树 → 书）
**状态**：待办。

**现状**：阶段 1–4 完成（`ingest/languages/c.py` 按目录切包、头文件声明即 public、引号 `#include` 解析、清单与大纲可用）；阶段 5 未做，门槛不在代码：本仓库只带被分析的那棵 Java 树，没有真实 C 树可跑，`digest.py` 换树要先有 `[sources].src_main` 指向的 C 工程。

**动作**：按 `docs/plan/c-language/` 跑阶段 5：用一棵真实 C 树跑 `digest.py → outline.py → chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。

**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常且每包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验。

**前置**：C 源码树接入与语言包

**事实位**：`docs/plan/c-language/`；分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

#### `plan-43` 图的版式、线条与字体：按印刷技术书重做
**算力**：中——只改 `lib/svgfigures.py` 的排版（字体栈、按字数换行、框宽自适应、字重），不动手稿；代价是逐张位图目视核对。
**状态**：待办。

**现状**：可读性底线已达标（近黑文字、灰色 1.2px 框线、单一强调色、`--contrast` 门禁）；与已出版技术书的插图规范仍差在标签：等宽字体、长标签截断到 46 字符、框宽固定、无换行与字重区分。**本书 `diagram_form = ascii`，交付链路不读 SVG**：交付 HTML 里 `<img>` 与内联 `<svg>` 都是 0、合并稿图片行 0、`text` 围栏 900，359 个 SVG 资产不参与渲染——本项改完读者看不到变化。

**动作**：标签改无衬线字体栈（`DejaVu Sans` + `Droid Sans Fallback`／`Noto Sans CJK SC`，生成时 `fc-match` 探测并回落报告）；按字数换行、框宽自适应、留白 8px、行距 1.4；父节点加粗、仅主路径用强调色；等宽字体只留给 ASCII 派生图。

**验收**：结构图标签为无衬线字体栈、不截断（46 字符上限取消，按字数换行）、字号 ≥11pt——三条都能从生成的 SVG 直接读（字体族、标签全文、`font-size`）；`--contrast` 绿；逐页位图比对显示层级可辨；矢量逐字图列对齐不变。

**前置**：**先决定 `diagram_form` 是否切到 `image`**（与 `plan-6`、`plan-50` 同一个取舍）。切形态的顺序：`plan-50` 引用外移 → 整批 `--regenerate` → 本项（版式）→ 重记 `figure-assets` 基线；不切形态则本项不排期。

**事实位**：`docs/plan/figure-design/`。

#### `plan-50` 把 360 行隐藏图片引用与资产移出手稿
**算力**：中——改的是图的装配链路（引用行与 ASCII 备选分离、构建期注入）＋ manifest 一致性；359 行引用要一次性搬动，牵动 `diagram_assets`／`_mdfigures` 与切换验证。
**状态**：待办。

**现状**：手稿里有 **359 行** `![…](assets/diagrams/…)`（占 42,347 行的 0.8%、字节的 1.1%，约 28 KB）与 3.2 MB 资产，是为「一行切换」留的。ascii 形态下合并稿里的图片行是 0，读者看不到它们；代价在维护面：每次图号重排或图注改名都要连带改这些行，密度类读数还带 0.8% 的噪声。

**动作**：把图片引用与 ascii 备选体分文件存放（或构建期由 manifest 注入），手稿只留 ascii 围栏；切换形态仍是一行配置。

**验收**：手稿中没有渲染期不可见的图片引用行；`diagram_form` 切换仍只需改一行；图号重排不再需要改动手稿里的图片行。

**前置**：**与 `plan-43` 同一个 `diagram_form` 决定**——不切 `image` 则本项不排期（收益只是维护面）；切形态时顺序是 `plan-50`（引用外移）→ 整批 `--regenerate` → `plan-43`（版式）。

**事实位**：`docs/plan/hidden-image-refs/design.md`、`manuscript/diagram_assets.py`、`lib/_mdfigures.py`、`books/<书标识>/meta/figure-manifest.json`。

## 已完成

| # | 项 | 验收 |
| --- | --- | --- |
| plan-74 | 补齐事实块标记：把 `--insert-markers` 摆到入口上 | 已完成 · `actions.analyze(markers=True)` 跑 `chapters.py --insert-markers`（预览，不带 `--apply`）；动作 `analyze-markers` 进 `ANALYZE_ACTIONS`；源码屏第 4 行「预览事实块标记怎么补」（`k`）→ **最终撤掉该行**：标记已一次补齐，`1-1` 的报文会点名缺标记的章，低频动作留在 CLI；手册与 `DESIGN-TUI.md` 补该行与 CLI 的 `--insert-markers --apply --block/--at`；用例覆盖动作接线与菜单行；事实位 `docs/plan/fact-markers/` |
| plan-73 | 归档副本：列与删（CLI／TUI／Web） | 已完成 · `lib/_archive.py`（策略与走读，写方 `manuscript/archive.py` 共用）、`core/archives.py`（列／删／回收站恢复／清空）、`archive-*` 五个动作与 `--archive-date`、TUI「书籍管理 › 书籍归档文件管理」（`x` 删除、`t` 回收站、Enter 恢复）、`GET/POST /api/archives*`；用例 `test_core_archives.py` 覆盖清单、`.trash` 不算日期目录、移而不删、恢复冲突、清空；事实位 `docs/plan/archive-manager/` |
| plan-72 | 与快照比对：选哪一份就比它承载的那一侧 | 已完成 · `core/snapshot_compare.py` 按快照的 `kind`／`holds` 选侧（手稿／产物／成对两侧），`make.py compare` 的 `--side` 只量那一侧、`--report` 定下文件（默认 `compare-<标签>.md`，重跑覆盖同一份），无一侧可比时以 2 拒绝并说明；动作表 `compare-snapshot` 带 `--snapshot-label`；TUI 快照屏每行 Enter 比对、报告进上下滚动的查看器并回报文件路径；Web `POST /api/snapshots/compare` 同页回整份报告与 `report` 路径（拒绝为 409）。用例 `test_core_snapshot_compare.py` 12 条、`test_make_commands.py` 的 compare 组 4 条、`test_app_web.py` 2 条、`test_app_tui_snapshots.py` 比对与查看器各若干。主题文档：`docs/plan/snapshot-compare/` |
| plan-71 | 快照管理：CLI／TUI／Web 三处都能列、建、删 | 已完成 · `core/snapshots.py` 承担全部判断（列／建手稿／建产物／成对／删除进 `.trash`／回收站的列与恢复与清空），`core/actions.py` 的动作表是唯一入口；CLI 用 `--snapshot-label`／`--force`／`--suffix`，TUI 新增「快照」屏（列、三种建法、`d` 删除、Enter 比对、`t` 回收站）与「快照回收站」屏（恢复／清空），Web 有列／建／删／恢复／清空的六条路由；`find()` 是标签→快照的唯一解析处。用例 `test_core_snapshots.py`＋`test_app_tui_snapshots.py`（19 条）＋`test_app_web.py` 的六条路由。主题文档：`docs/plan/snapshot-ops/` |

本版本的已完成条目已归档：见 [`archived_plan.0.9.md`](../archive/v0.9/archived_plan.0.9.md)。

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
