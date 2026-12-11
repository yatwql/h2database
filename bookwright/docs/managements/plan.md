# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 61`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-59，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 7 项：P3 2 项（**plan-59** 印刷版自适应、**plan-60** 拆开 ch9-10）、P4 5 项（**plan-4**、**plan-6**、**plan-12** 先决门槛不在本仓；**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，暂缓）
单项的范围、验收与事实位只在本文维护；系统怎么搭见 `technical.md`，怎么验证见
`testplan.md`。

---

**状态词只有三个**：`待办`（P1–P4，按时机分档）、`已完成`（当前版本，发布时随快照归档）、
`归档`（`docs/archive/` 下的历史计划）。一项完成后从待办表删除、进「已完成」，
发布后整表移入归档——不写「已解决」「已处理」「待归档」等同义词。

## 当前迭代待办

### P1 — 当前待办（立即执行）

入选标准：不做就让门禁或文档事实失去意义。

### P2 — 下一阶段就绪（条件满足即开工）

入选标准：价值明确、成本可控，前置条件可判定。

### P3 — 预期实施，有空时安排

#### `plan-60` 拆开 ch9-10：持久化引擎与锁实现各成一章

**算力**：中（内容 + 目录）——一章拆成两章，图号、交叉引用、基线随章节重排。
**状态**：待办。

**现状**：`ch9-10-persistence-locking.md` 6,219 行，是全书最长的一章（次长 4,913）；坐标密度
6.8／千行、符号 19.5／千行，`evidence` 的下限是 6.5／16.5——两个读数都贴着线，说明这一章是靠
篇幅撑起来的，不是靠源码证据。两半的主题（Buffer／PageStore／MVStore 与 RowLock／TableLock）
在正文里本来就不相交。

**动作**：① 按现有 `###` 小节把文件一分为二，先定分界（持久化引擎 / 锁与并发），两章各自
保留导读与小结；② 图号按新章重排，`figure-manifest`、`fence_ids` 的围栏 id 跟注释走；
③ 拆完补证据：两章各自要过 `evidence` 的全书下限，不足处补 `file:line`。

**验收**：两章都在 150–450…之外也允许，但 `evidence` 的符号与坐标密度不得低于改前；
`content_contract`、`captions`、`figures`、`crossrefs` 全绿；两版 PDF 页数变化记录在
`plan.md` 的完成行里。

**前置**：无（与 `plan-59` 不冲突：那个改版式，这个改章节结构）。

**事实位**：`docs/plan/chapter-split/`、`books/<书标识>/meta/book.toml [chapters]`、`books/<书标识>/manuscript/`、
`audit/evidence.py`、`baselines/code-density.json`。


#### `plan-59` 印刷版自适应：块级适配到顶之后再决定，整章缩放必须点名触发块
**算力**：中（工具链）——一个「点名触发块」的读数 + 分块适配策略；存量是四章的宽度决策。
**状态**：进行中（动作①已完成：`pdf_part_scale` 对每个低于下限的 part 列出仍超宽的块并给比例，无块时写明「块级适配已到顶」；动作②已完成：列宽按内容 water-filling、表内断行取代缩字号、门槛 3 列；7 章整章缩放清零，代价是标准版 +121 页，已评审接受；③④待办）。

**现状**：块级适配已经在了（`layout_print_fit_blocks`、`lib/layout.py` 的 `print_block_fit`／`print_text_fit_overflows`：按字形量宽、缩到可读下限 `layout_print_code_min_px` 为止），但标准版仍有四个 part 被整章缩小：第 7 章 **0.667**（54 页）、第 2 章 0.772（32 页）、第 6 章 **0.780**（186 页）、附录 A 0.790（35 页）——合计约 **307 页，占全书 36%**，正文等效字号从 12pt 掉到 8.0–9.5pt。说明这些章里存在「缩到下限仍比栏宽」的块，而现在的读数是整章缩放值，不说是哪一块。

**动作**：① `audit/pdf_part_scale.py` 在 part 低于下限时点名**触发块**：用 `print_text_fit_overflows` 把该章里仍超宽的块列出来（块的首行文本 + 超宽比例），让「该改哪一块」可判；② 按块类别定适配策略，能适配就不缩整章——表格允许单元格内断行（`overflow-wrap:anywhere`）并把列宽按内容重新分配；清单在栏宽处硬折行并保留坐标；图（框线/树线）不折行，只能重画得更窄；③ 以上都到顶时才允许缩整章，并在读数里写明「因哪一块」。

**验收**：`pdf_part_scale` 的输出对每个低于下限的 part 都点名至少一个触发块，或写明「块级适配已到顶」；被整章缩小的 part **清零**（动作②之后已达：只剩非章节的「前置」0.828）；**总页数的变化要写下来并评审**——本次为 855 → 976 页（+14.2%），这是「不再缩到 6px」换来的，属于接受的取舍而不是回归；`state/pdf-part-scale.json` 清空即删文件（`manuscript/baselines.py` 的 `EMPTY_OR_ABSENT` 认这种缺席）；`verify_pdf --print` 的 `DENSITY`／`CODE_LEAD`／`PAGES` 仍绿；`check.sh p1` 绿。

**前置**：无。

**事实位**：`docs/plan/print-density/`、`lib/layout.py`、`lib/_mdtable.py`、`render/html_shell.py`、`render/to_html.py`、`render/pdf_split.py`、`audit/pdf_part_scale.py`、`data/config/style.json`（`table_fixed_from_cols`）、`state/pdf-part-scale.json`。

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

**现状**：手稿里有 **359 行** `![…](assets/diagrams/…)`（占 42,347 行的 0.9-dev%、字节的 1.1%，约 28 KB）与 3.2 MB 资产，是为「一行切换」留的。ascii 形态下合并稿里的图片行是 0，读者看不到它们；代价在维护面：每次图号重排或图注改名都要连带改这些行，密度类读数还带 0.9-dev% 的噪声。

**动作**：把图片引用与 ascii 备选体分文件存放（或构建期由 manifest 注入），手稿只留 ascii 围栏；切换形态仍是一行配置。

**验收**：手稿中没有渲染期不可见的图片引用行；`diagram_form` 切换仍只需改一行；图号重排不再需要改动手稿里的图片行。

**前置**：**与 `plan-43` 同一个 `diagram_form` 决定**——不切 `image` 则本项不排期（收益只是维护面）；切形态时顺序是 `plan-50`（引用外移）→ 整批 `--regenerate` → `plan-43`（版式）。

**事实位**：`docs/plan/hidden-image-refs/design.md`、`manuscript/diagram_assets.py`、`lib/_mdfigures.py`、`books/<书标识>/meta/figure-manifest.json`。

## 已完成

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — 0.1
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — 0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — 0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — 0.4
- [`archived_plan.0.5.md`](../archive/v0.5/archived_plan.0.5.md) — 0.5
- [`archived_plan.0.6.md`](../archive/v0.6/archived_plan.0.6.md) — 0.6
- [`archived_plan.0.7.md`](../archive/v0.7/archived_plan.0.7.md) — 0.7
- [`archived_plan.0.8.md`](../archive/v0.8/archived_plan.0.8.md) — 0.8
