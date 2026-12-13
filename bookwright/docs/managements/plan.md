# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 71`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-70，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 6 项：P1 空、P2 1 项（**plan-70**）、P3 空、P4 5 项（**plan-4**、**plan-6**、**plan-12** 先决门槛不在本仓；**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，暂缓）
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

#### `plan-70` 同一事实只留一处：管理文档与手册间的复述漂移
**状态**：进行中（已落地：三类事实各只剩一处清单、其余改为引用；`gate_trace` 已判「门禁表与步骤名一一对应」——`verify` 组的步骤没登记、或表里点名的脚本 `make.py` 没跑，都判红。仍开：档位→步骤集合，目前没有任何模块读 `check_runner.MODES`）。

**现状**：文档核对（管理文档之间、以及管理文档与 `docs/manuals/` 之间）判出多条同形冲突：一条事实被复述 3–5 遍，改代码时只改一处。三组——档位「提交跑什么」在 `testplan.md`／`requirements.md`／`technical.md`／`CLAUDE.md` 是四种说法；章末固定结构四段还是五段、顺序也不同；`deliver` 步骤清单三处不一致（手册还把「补链接」当一个步骤，而它写在 `to_pdf` 里）。读者跟着错的说法会得到错结论。版本事实那一组（`0.9` 既「已归档」又 `TOOL_VERSION = 0.9-dev`）不是叙述问题而是判据缺口，不在本项内解决，已另记 `rf-371`。

**动作**：每条事实先定**代码读或判的**权威位（档位→`check_runner.MODES`、门禁级别→`testplan.md` §2、章末段落→书的 `[sections] per_chapter` 与 `audit/exercises.py`、步骤序列→`make.py` 的 `STEPS` 表），其余文档改成引用；能机检的部分补进 `gate_trace`（只剩「档位→步骤集合」未补）。

**验收**：三类事实各只有一处清单、其余为引用；`gate_trace` 能在「档位少一步」（`MODES` 的档位与步骤集合和文档所述不符）时判红；`doc_drift`／`traces` 绿。

**内容改动的两个回头问**：生成侧——档位→步骤、`deliver` 步骤、章末段落三份清单都是代码算得出来的（`MODES`、`STEPS`、`[sections] per_chapter`），做法是让文档不再抄清单，而不是加生成器：清单已经不在文档里，生成器只省打字。检查侧——「文档抄的清单与代码不一致」已有 `doc_drift` 的 `DELIVER`／`PREFIX`／`LEVEL` 三条判据；档位→步骤与章末段落还没有判据（`structure.py` 判的是手稿侧的齐备，不是文档复述），缺口就是 `docs/plan/doc-truth/plan.md` 的第 4 项。

**前置**：无。

**事实位**：`docs/plan/doc-truth/`；`testplan.md` §2、`technical.md` §4.6、`docs/manuals/`、`audit/gate_trace.py`。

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
| plan-69 | 基线的陈旧信号：一次看出哪几份该重记 | 已完成 · `manuscript/baselines.py --measure` 给每份记录并排一个只读信号：它早于手稿最近一次改动、还是早于它自己的门禁最近一次改动（两者都报），表下逐条点名；`--json` 带 `stale` 字段；不写盘。事实位：`docs/plan/baseline-staleness/` |
| plan-67 | 章级 KPI 台账 | 已完成 · `audit/chapter_kpi.py` 一章一行列出坐标/千行、图/千行、练习数、术语首现定义率、均句，逐列标明来源，`--json` 同构；偏低只看前四列，低于该列跨章均值 50% 才标记，规则与均值随表打印。事实位：`docs/plan/chapter-kpi/` |
| plan-66 | 函数长度棘轮 | 已完成 · `audit/file_length.py` 按文件记「≥`function_length_warn` 行的函数个数」，与 `baselines/function-length.json` 比只许降，变多判红并点名两个数字；60 行仍是提醒线，读数只在 `lib/_file_length.functions_over()`。事实位：`docs/plan/function-length/` |
| plan-65 | 覆盖率机制：新文件门槛与分母口径 | 已完成 · `exclude_lines` 排除整段模块级 `main()` 与 `__main__` 守卫（分母 30,703 → 27,895 条语句）；`cover --only/--changed` 只收窄判定、接在推送侧（提交门禁不带分钟级量测）；基线按门禁同档重记。事实位：`docs/plan/coverage-mechanism/` |
| plan-68 | 交付记录移出 `dist/`：`artifacts.json` 归入 `state/` | 已完成 · 记录写 `state/artifacts.json`；`problems()` 只看 `delivered()`，dist 清空即无产物可判。事实位：`docs/plan/artifact-manifest/` |
| plan-64 | 覆盖率欠账：新增模块与四个只有 CLI 的工具 | 已完成 · 18 个低于门槛的文件全部到线：判定逻辑提成纯函数、`main()` 只留参数与打印，未登记文件过 90% 下限、已登记文件各自棘轮。事实位：`docs/plan/coverage-debt/` |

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
