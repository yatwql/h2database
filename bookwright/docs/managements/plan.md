# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 84`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-83，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 9 项：P1 空、P2 3 项（**plan-79**、**plan-81**、**plan-83**）、P3 1 项（**plan-82**）、P4 5 项（**plan-4**、**plan-6**、**plan-12** 先决门槛不在本仓；**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，暂缓）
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

#### `plan-81` 手稿长句比棘轮超限整改
**状态**：待办。

**现状**：`prose_quality` 逐章批棘轮实测 `ch10-locking-concurrency.md` 23.4%（记录 23.2%）与 `ch6-1-data-structures.md` 19.0%（记录 18.9%）判红。

**动作**：按 `docs/plan/prose-ratchet/` 用 `manuscript/split_long.py` 定点拆分两章超限长句，只加句号不改事实与坐标。

**验收**：两章长句比回到记录值以内，`prose_quality --ratchet` 全章通过，其余章不退化。

**前置**：无。

**事实位**：`docs/plan/prose-ratchet/`；读数入口 `audit/prose_quality.py`。

#### `plan-83` 内建产物与手稿全维度分析报告
**状态**：待办。

**现状**：产物与手稿的全维度分析仍需临时脚本拼统计；现有 `scorecard`、`chapter_kpi`、`book_quality`、`prose_quality`、`health` 等只覆盖分项，缺统一报告入口。

**动作**：按 `docs/plan/content-report/` 新增内建报告脚本，聚合已有脚本与 state/log 读数，输出产物清单表、手稿逐章质量表、日志/验证摘要与其他发现；并接入 CLI、Web（页面/API）与 TUI（菜单 + 可上下滚动的完整报告查看器）。

**验收**：CLI、Web、TUI 三处均可触发并产出同一份产物与手稿全维度报告（Markdown/JSON），TUI 可上下滚动查看完整报告；读数全部复用现有审计脚本；用例与文档登记通过。

**前置**：无。

**事实位**：`docs/plan/content-report/`；实现入口拟 `src/python/audit/content_report.py`。

#### `plan-79` 覆盖率量测与测试步骤合并
**状态**：进行中。

**现状**：带 `src/python/**` 改动的推送先跑 `tests`，再追加 `cover-changed`（串行约 215 秒，跑完整 fast 套件）；并行覆盖率方案尚未落地（完整套件下会丢失部分 worker 数据，不可用）。

**动作**：按 `docs/plan/coverage-measure/` 重新评估可行方案（优先修正并行 coverage 数据收集或把 `tests` 与覆盖率量测合并为一次运行），保持 junit 报告与只判变更文件的棘轮口径。

**验收**：推送带源码改动时套件只跑一遍（或覆盖率量测并行且完整套件覆盖率与串行一致）；`order` 可借用的 junit 仍在；覆盖率判定与基线不变；用例与文档同步。

**前置**：无（现有覆盖率依赖与 junit 步骤已在仓库）。

**事实位**：`docs/plan/coverage-measure/`；实现见 `src/python/lib/_coverage.py`、`src/python/check_runner.py`。

### P3 — 预期实施，有空时安排

#### `plan-82` 手稿结构/style advisory 警告清理
**状态**：待办。

**现状**：`structure.py` 报 8 条 advisory warning（中英混合内联代码、弱动词构造等），不阻塞但属文风欠账。

**动作**：按 `docs/plan/style-warnings/` 逐条修订措辞与行内代码标记，不动事实、图号与源码坐标。

**验收**：`structure.py` warning 收敛到 0（或剩余均登记接受），手稿相关门禁无回归。

**前置**：无。

**事实位**：`docs/plan/style-warnings/`；读数入口 `audit/structure.py`。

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
