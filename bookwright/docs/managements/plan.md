# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 69`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-68，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 9 项：P1 空、P2 4 项（**plan-65**、**plan-66**、**plan-67**、**plan-68**）、P3 空、P4 5 项（**plan-4**、**plan-6**、**plan-12** 先决门槛不在本仓；**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，暂缓）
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

#### `plan-65` 覆盖率机制：新文件门槛与分母口径
**状态**：待办。

**现状**：门槛只在 `make.py cover` 里整体判，新文件可以带着低覆盖合入；`main()` 与 `if __name__ == "__main__"` 的语句计入分母，
工具类模块因此长期低分（plan-64 列出的那批文件里过半属于这一类）。

**动作**：① 提交门禁对**改动文件**跑 `cover --only <files>`；② 分母排除 `main()` 与 `__main__` 块，让门槛量「可判定的逻辑」。

**验收**：改到 `src/python/**` 的提交会跑该文件覆盖率；排除 CLI 后重测，属「只有 CLI 没测」的几个转为 PASS。

**前置**：plan-64 落地后重测一次，作为排除 CLI 前后的对照。

**事实位**：`docs/plan/coverage-mechanism/`；`src/python/make.py` 的 `cover` 模式、`src/python/lib/_coverage.py`、`testplan.md` §1.2。

#### `plan-66` 函数长度棘轮
**状态**：待办。

**现状**：56 个函数超过 60 行的提醒线（最长 `audit/book_quality.py` 的 `failures` 80 行）；提醒不阻塞，因此只增不减。

**动作**：按文件记录「超过 60 行的函数个数」写进 `baselines/`，与其它棘轮同法只许降，报告点名增长的文件。

**验收**：`make.py check` 能报出「某文件超长函数变多」；现有 56 个记为初值，之后只降不升。

**前置**：无。

**事实位**：`docs/plan/function-length/`；`src/python/audit/file_length.py`、`toolchain.function_length_warn`。

#### `plan-67` 章级 KPI 台账
**状态**：待办。

**现状**：每章的坐标密度、图/千行、练习数、术语首现定义率、均句散落在 5 个读数里，没有一章一行的总表，看不出哪章最薄。

**动作**：由现有读数聚合出一张按章一行的表（坐标/千行、图/千行、练习数、术语首现定义率、均句），逐列标注来源命令。

**验收**：表一次列出全部章；某章某项明显偏低时一眼可见。

**前置**：无（书籍侧实施排在工具链覆盖率之后）。

**事实位**：`docs/plan/chapter-kpi/`；`src/python/audit/compare.py`、`lib/metrics.py`。

#### `plan-68` 交付记录移出 `dist/`：`artifacts.json` 归入 `state/`
**状态**：待办。

**现状**：`render/artifact_manifest.py` 把交付记录（正文摘要 + 五份产物字节数 + `built_at`）写进 `dist/artifacts.json`，`manifest_path()` 直接用 `_config.DIST_DIR`。`dist/` 在 `folder.md` 里的定义是「交付产物（生成物）」，下游只认五份产物——`release.py` 逐个列名、快照按 `DIST_SUFFIXES`（`.md`、`.html`、`.pdf`、`.epub`）取文件——这份记录与工具可用时的 `epubcheck.json` 是 dist 里仅有的两个非产物文件。

**动作**：① `manifest_path()` 改用 `_config.state_path("artifacts.json")`；② `problems()` 的「还没交付过」判据从 `not delivered() and not os.path.isfile(path)` 改为 `not delivered()`（记录活过 `rm -rf dist`，否则清一次 dist 就红一片「交付记录里有 X，dist 里没有」）；③ 模块 docstring 与诊断文案里的 `dist/` 改指新位置，`folder.md` 对应行同步；④ 补一条用例：dist 为空但 `state/` 有记录时报「无问题」。

**验收**：`make.py deliver` 之后 `dist/` 除工具可用时的 `epubcheck.json` 外只剩五份产物；`artifact_freshness` 绿；`rm -rf dist` 之后仍绿（没有产物可判）；已有用例全绿，新增一条钉住空 dist 的判据。

**前置**：无。

**事实位**：`docs/plan/artifact-manifest/`；`render/artifact_manifest.py`、`lib/_config.py` 的 `state_path()`、`folder.md` 的 `render/artifact_manifest.py` 行。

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
| plan-64 | 覆盖率欠账：本次新增模块与四个只有 CLI 的工具 | 已完成 · 快档逐文件下限全部转 PASS：18 个低于门槛的文件都到了线——四个工具把判定逻辑提成纯函数、`main()` 只留参数与打印（`figure_members`／`figure_facts` 90% 以上，`fence_ids` 89.9%、`pdf_part_scale` 86.7% 按 `technical.md` 的已登记／未登记二分各自棘轮，不向它们要 90%；这两个数是 `--full` 档记进基线的）；计划外的 8 个文件同法补齐，`figure_provenance` 80% → 100%（`--report`／`--propose`／`--apply`／`--write` 出口、台账形状错误、源码树索引与候选判定的边界分支各有用例），用例在 `test_manuscript_figure_provenance.py` 等十一个套件。`make.py cover` 的棘轮仍报 10 条 `< baseline`，那是 `rf-364` 的档位错位（基线按 `--full` 记、比较按快档），与本项的覆盖率债无关。主题文档：`docs/plan/coverage-debt/` |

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
