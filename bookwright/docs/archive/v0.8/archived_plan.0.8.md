> 涵盖版本：0.8
> 归档时间：2026-12-11
# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.8
> 版本：v0.8
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 60`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-59，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 6 项：P3 1 项（**plan-59** 印刷版自适应）、P4 5 项（**plan-4**、**plan-6**、**plan-12** 先决门槛不在本仓；**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，暂缓）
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

（当前为空。）

#### `plan-59` 印刷版自适应：块级适配到顶之后再决定，整章缩放必须点名触发块
**算力**：中（工具链）——一个「点名触发块」的读数 + 分块适配策略；存量是四章的宽度决策。
**状态**：进行中（动作①已完成：`pdf_part_scale` 对每个低于下限的 part 列出仍超宽的块并给比例，无块时写明「块级适配已到顶」；动作②已完成：列宽按内容 water-filling、表内断行取代缩字号、门槛 3 列；7 章整章缩放清零，代价是标准版 +121 页，已评审接受；③④待办）。

**现状**：块级适配已经在了（`layout_print_fit_blocks`、`lib/layout.py` 的 `print_block_fit`／`print_text_fit_overflows`：按字形量宽、缩到可读下限 `layout_print_code_min_px` 为止），但标准版仍有四个 part 被整章缩小：第 7 章 **0.667**（54 页）、第 2 章 0.772（32 页）、第 6 章 **0.780**（186 页）、附录 A 0.790（35 页）——合计约 **307 页，占全书 36%**，正文等效字号从 12pt 掉到 8.0–9.5pt。说明这些章里存在「缩到下限仍比栏宽」的块，而现在的读数是整章缩放值，不说是哪一块。

**动作**：① `audit/pdf_part_scale.py` 在 part 低于下限时点名**触发块**：用 `print_text_fit_overflows` 把该章里仍超宽的块列出来（块的首行文本 + 超宽比例），让「该改哪一块」可判；② 按块类别定适配策略，能适配就不缩整章——表格允许单元格内断行（`overflow-wrap:anywhere`）并把列宽按内容重新分配；清单在栏宽处硬折行并保留坐标；图（框线/树线）不折行，只能重画得更窄；③ 以上都到顶时才允许缩整章，并在读数里写明「因哪一块」。

**验收**：`pdf_part_scale` 的输出对每个低于下限的 part 都点名至少一个触发块，或写明「块级适配已到顶」；四章按策略处置后，被整章缩小的页数下降（记录在 `state/pdf-part-scale.json`，棘轮只许收紧）；`verify_pdf --print` 的 `DENSITY`／`CODE_LEAD`／`PAGES` 仍绿。

**前置**：无。

**事实位**：`docs/archive/v0.9/print-density/`（若新建）、`lib/layout.py`、`render/html_shell.py`、`render/pdf_split.py`、`audit/pdf_part_scale.py`、`state/pdf-part-scale.json`。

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

| 项 | 完成内容 | 证据 |
| plan-56 | 图的三句话从图体派生：`manuscript/figures.py --derive <图号>` 读该围栏的 `示意：`／`源：` 行与小节标题，输出图注、引用句、簇桥接句三份草案；每份草案先被对应门禁的谓词判过（`write_checks.topic_drifts`／`accepted_citation`／`has_bridge`）再打印；作图侧写声明行时同时打印建议图注，两者同源 | `--derive 6-1` 三份草案全部通过（`captions TOPIC ✓`、`content_contract REFERENCE_FORM ✓`、桥接 ✓）；`captions`／`content_contract`／`figure_clusters --gate` 绿；谓词只在 `lib/` 一处；`docs/archive/v0.8/caption-topic/` |
| plan-57 | 批量改写成了命令：`manuscript/rewrite.py` 一条命令四个子任务（`split-sentences`／`bare-refs`／`captions`／`placeholders`），`--check`／`--write`／`--chapter`／`--json`；每个子任务声明「改完要重跑的门禁」，运行时打印 `改完重跑：…`，门禁清单不再记在人脑里；改作者原话的两类要 `--take` 显式点名 | `bare-refs` 0 处、`placeholders` 20 处（与 `audit/placeholders.py` 存量一致）、`split-sentences` 141 条提案 / 949 条按四类理由拒绝、`captions` 62 条提案 / 379 条拒绝；用例 31 条；`gate_trace`／`script_contract`／`architecture` 绿；`docs/archive/v0.8/bulk-rewrites/` |
| plan-58 | 写前校验成通则：`lib/write_checks.py`（`Check(name, judge)` 注册表 + `write_checked`，不通过不写并给行号）＋四类谓词（图注同指、单表行数、相邻标点、占位模板）；起草侧事实契约——段落不带事实包里的符号或 `file:line` 即丢弃；180 小时盘点把 145 个手稿提交归 16 类，逐类给出「生成侧／写前校验／门禁／无需」 | 四道门禁读数在谓词搬到 `lib/` 后不变（`captions` 0、`placeholders` 无超存量、`style_rules` 52 在基线、`book_quality` 无 `table_rows`）；`check-book.sh`（含 build）exit 0；`docs/archive/v0.8/write-checks/` |
| plan-55 | 框线列对齐成了命令与棘轮：`manuscript/align_boxes.py` 的 `--check`／`--write`／`--chapter`／`--json`，只搬空白——墙差一列时把空格从格内搬到墙外，不增删字形、不改行宽；「格内文字比顶边宽」与「墙边借不到空白」两类按名拒绝并列出，交给宽度批法 | `--check` 与 `readability` 的读数逐文件一致；`--write` 后全书 0 行错列，`git diff --stat` 只显示 `ch9-10` 那一行一个空格（那是本项开工前发现的回归）；每文件棘轮记在 `baselines/box-alignment.json`（全 0，只许降），`readability` 上涨判红；`get─trace`／`script_contract`／`architecture`／`file_length`／`test_redundancy` 绿，用例 59 条；`check-book.sh`（含 build）exit 0；`docs/archive/v0.8/box-alignment/` |
| plan-47 | 两个算法章落到真实符号上：`ch6-2` 16 个纯散文小节、`ch6-3` 8 个，逐段改到真实的类／方法 + `file:line`；`CacheLongKeyLIRS` 补术语条目（`content_depth` 的术语下限刚好被这次改写顶到） | `ch6-2` 符号/千行 11.0 → **21.4**、坐标 5.4 → **15.7**、代码占比 67.3%；`ch6-3` 13.9 → **22.0**、11.2 → **17.4**、69.4%；`baselines/code-density.json` 两章收紧，`style.json [evidence]` 下限按新最弱章上调（符号 11.0 → 16.5、坐标 4.0 → 6.5，`ch8` 16.7 与 `ch9-10` 6.8 是新的短板）；`code_density`／`evidence`／`source_refs`／`content_depth`／`editorial`／`smart`／`readability`／`captions` 绿，`check-book.sh`（含 build）exit 0；`docs/archive/v0.8/code-density/` |
| plan-35 | 表格形状逐张判断：35 张「名→说明」表每张给出「并入正文／降为清单／保留」与理由，实施的是判据与 `editorial` 棘轮共同允许的 4 张（全部在 `ch3-packages`：1 行的 cache 表、3 行的 rtree 表并入正文，另两张同页表合并）；其余 31 张保留——`ch1-2`／`ch7`／`ch8`／`ch9-10`／`ch4-5`／`ch11-12` 的表张数已等于各自记录值，`ch3` 的 4 张余量刚好用完；再减需走 `editorial` 的 `--accept-shrink --reason`（具名评审 + 理由 + 提交号，机制见 `audit/editorial.py:756`），这一次没有用 | `editorial` 无文件低于基线（`ch3` 24 张／密度 9.28）；`structure`／`smart`／`readability`／`captions`／`style_rules` 绿；`check-book.sh`（含 build）exit 0；`docs/archive/v0.8/table-volume/` |
| --- | --- | --- |
| plan-44 | 图注动词化：每条图注是「动词 + 对象 + 关键限定」，名词短语不作标题；判据取 `captions` 的 normal 档（6–35 字、动词开头、无模糊后缀） | `captions` normal 档 0 违规（`NO_VERB`／`TOO_LONG`／`VAGUE`／`TOO_SHORT` 均为 0），`editorial`、`comprehension` 全绿；`docs/archive/v0.8/caption-style/` |
| plan-53 | 图的生成侧：写前按源码校验点名的成员（`lib/figurenames.py`），生成器自写 `源：`／`示意：` 行（`lib/_mdfigures.figure_rows`），插删图经 `lib/figurenumbers.py` 重编号并改引用 | `figure_assets`、`figure_facts`、`audit_ascii`、`structure` 全绿；`docs/archive/v0.8/figure-generation/` |
| plan-52 | 源码树的内容身份：`lib/_source_digest.py` 取内容 sha256 前 8 位，`status` 显示 `source=<版本>@<digest8>`，`version_consistency` 缺戳只报告 | `versions`／`source_refs`／`architecture` 绿，用例钉住「声明版本不变而内容变了」；`docs/archive/v0.8/source-identity/` |
| plan-51 | 表格图就是表格：`table-figure` 是独立状态（`gaps()`／`--decide`／manifest 同口径），现有 8 张（3-17、3-24、3-39、3-53、6-37、6-41、6-71、6-88） | `captions`／`structure`／`content_contract` 全绿；`--regenerate` 不把它改回围栏（用例钉住）；`docs/archive/v0.8/table-figures/` |
| plan-49 | 绘图瑕疵的结构判：`lib/boxgraph.py` 要求同行配对、顶边须有同列底边，`manuscript/repair_boxes.py` 由整幅图裁决边 | `readability` 的 `accepted` 7 条（3 文件）、退出码 0；`docs/archive/v0.8/drawing-defects/` |
| plan-48 | 图引用只有 `如图 X-M 所示` 一种写法，且每张图都有正文引导（`audit/content_contract.py` 的 `REFERENCE_FORM` 读正文视图） | 变体与无引导句都读作 0；`content_contract`／`comprehension`／`style_rules`／`structure` 绿；`docs/archive/v0.8/figure-refs/` |
| plan-46 | 逐章句长：逐章读数 + 红线 + 逐章棘轮；全书 21.1% 长句比、均句 47.9 字、正文章 ≤22% | `prose_quality` 的逐章表判绿；`docs/archive/v0.8/sentence-budget/` |
| plan-42 | 图的重生成：`owned_fence(caption)` 收在 `lib/_mdfigures.py` 一处，`--regenerate [--target] [--form svg\|ascii]` 两形态共用，出处只认图内已有的 `<!-- 源：… -->` | `figure_assets` 与 `--check` 判绿，56 条相关用例；`docs/archive/v0.8/asset-pipeline/` |
| plan-41 | HTML 体积：不用内联 `<svg>`（PDF 体积 +39%）、坐标 1 位小数 | `make.py check` 与 `make.py deliver` 全绿；`docs/archive/v0.8/html-size/` |
| plan-45 | 图的内容保真：全书 504 张图 48 有出处、456 示意、未标注 0；附录A 11／ch4-5 6／ch7 16／ch8 37／ch9-10 73 | `figure_facts --require-provenance`、`figure_members --wide --gate` 绿；`docs/archive/v0.8/figure-provenance/` |
| plan-54 | ASCII 框线列对齐：全书墙体错列 0 行（11 个文件）；宽度不足的围栏按宽度批法加宽，标识符不缩写 | `readability` 全书 0；`diagrams`／`content_contract`／`fence_ids`／`diagram_assets` 绿；`docs/archive/v0.8/ascii-boxes/` |

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — 0.1
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — 0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — 0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — 0.4
- [`archived_plan.0.5.md`](../archive/v0.5/archived_plan.0.5.md) — 0.5
- [`archived_plan.0.6.md`](../archive/v0.6/archived_plan.0.6.md) — 0.6
- [`archived_plan.0.7.md`](../archive/v0.7/archived_plan.0.7.md) — 0.7
