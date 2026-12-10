# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 56`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-54，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 9 项：P2 2 项（**plan-47**、**plan-54**，前者余正文改写、后者收尾 14 个围栏）、P3 2 项（**plan-35**、**plan-55** 把校直接成工具与棘轮）、P4 5 项（**plan-4**、**plan-6**、**plan-12** 先决门槛不在本仓；**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，暂缓）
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

#### `plan-47` 代码密度：算法章要落到真实符号上
**算力**：重（内容）／轻（工具链）——门禁是一个新脚本的活；真正的工作在三个算法章，符号／千行要从 11.0 提到接近 26–35，等于逐段改写并补坐标摘录。
**状态**：进行中——门禁已落地（`audit/code_density.py` 判每章棘轮与代码块占比上限，`baselines/code-density.json` 已记录 12 章），仍开放的是三个算法章的正文改写。

**现状**：`audit/evidence.py` 的读数（符号／千行、坐标／千行）：`ch6-2` 11.0／5.4、`ch6-1` 26.1／24.2、`ch6-3` 12.0／10.9，而 `ch7` 35.7／27.2、`ch3` 32.6／18.3、`appendix-a` 76.7／23.4——三个算法章明显偏低，读者难以对照源码。代码围栏行占全章的 62–74%，缺的不是代码量，是「点到真实符号」。

**动作**：`audit/code_density.py` 复用 `evidence.py` 的量具，判每章棘轮（符号与坐标只许升）与代码块占比上限（`[toolchain] code_share_max_pct`）；正文改写让三个算法章落到真实符号上，`core/draft_paragraph.py` 的输入改为 AST 事实包，回稿须带坐标摘录。

**验收**：`audit/code_density.py` 判两条以 `evidence.py` 同一量具计的下限——符号／千行与坐标／千行，阈值进配置、按开项时的实测设棘轮，只许升；`ch6-1`／`ch6-2`／`ch6-3` 达到下限，且不以加长代码块的方式凑数（代码块行数上限同时判）；三条读数进报告。

**前置**：无（门禁可先落地，起草改造等事实包就绪）

**事实位**：`docs/plan/code-density/design.md`、`audit/code_density.py`、`core/draft_paragraph.py`、`base.json [toolchain]`。

#### `plan-54` ASCII 图的框线列对齐：把错位的墙焊回自己的列
**算力**：重（内容）——读数已有，工作是从 4488 行里逐章挑出真正错位的行并重排；每改一张图都要重算整框的显示列（CJK 记 2），再让四个读数不涨。
**状态**：待办。

**现状**：读数从 **4488 行 / 917 个框 / 11 个文件**开始，已收 `appendix-a`：该章 **71 → 0**（12 个围栏），余 **30 行**：只剩 `ch9-10` 的「五层并发控制总结」一个围栏（`MVTable-aefe4ae7` 的后继 id）——表格式嵌套框，列计划要按四列表头重定。`ch8` **0**（441 → 0）、`ch1-2` **0**（634 → 0）、`ch6-2` **0**（244 → 0）、`ch11-12` **0**（257 → 0）、`ch3` **0**（169 → 0）、`ch6-1` **0**（115 → 0）、`ch4-5` **2**（489 → 2：78 个围栏重排、24 个资产重渲；剩 1 个围栏 `4-50` 的 `│优先级│` 需 6 列、框内只有 5 列，且该图两个框顶比自身框体左两列，要重画不是挪空格）。11 个「字比框宽」的围栏已按批法处理完（标识符加宽顶边、散文缩词），`ch3`／`ch6-1` 均读 0；`ch3` 的 1011／1456／2370 三个已接受的歪框随之闭合，`readability` 的已接受集合 7 → 4（只收紧不放宽）。批法与规则见 `docs/plan/ascii-boxes/design.md`。`ch7` 的 `7-62` 与 `ch4-5` 的 `4-50` 已按列计划重画：`7-62` 重定列计划（外框 0–23、内框 3–21、箭头带 24–40、右栏 41–70），跨行箭头上的多余竖墙换成真正的交叉与箭头；`4-50` 两个框顶移回框体列、`优先级` 各得一格。`ch9-10` 的 `MVTable-e16279f1` 已按列计划重排（28 → 0）：由框角与连接点反推每图的列计划、逐行用单调最近匹配把墙归位，溢出格单独列出而不强拖。`ch9-10`：48 个围栏纯空白重排（1345 → 622）、16 个框加宽（622 → 255）、驱动脚本修正后 15 框的 MVStore 围栏 36 行归零、又 4 个框加宽（219 → 114），剩 5 个围栏 114 行——行宽比画出的边多 1–3 列且内框两侧都没有可让的空隙，需按列重画。`ch8`：51 个围栏、533 行纯空白重排，`8-38` 的九行树支补上缺的一列空格，全章读 0。`ch1-2`：32 个围栏纯空白重排、`2-20` 末行按框列重排、`2-21` 两个面板各加宽（+2／+1 个 `─`，从角后空隙扣除），全章读 0。`ch6-3`：21 个围栏读 0、6 个框按需加宽（`6-72b` +1 `─`、`6-91` +9 `─`），剩 4 个围栏 64 行——墙站在框外且同行邻框没有空隙可让，需按列重画。`ch7`：31/32 个围栏已读 0；剩 `7-62` 的 21 行——它两个框的内宽每一行都比顶边宽一列、箭头行横跨两框，消它要把两条顶边各加一个 `─`（宽度改动，不是缩标识符），属同一批法，留待收尾批次；另有 11 个格靠合并一个填充空格贴住墙（不丢字）。其中 1738 行完全不含宽字符——是纯墙列偏移，不是字宽模型的产物。ascii 形态下这张字符画**就是成品**，错位是读者直接看得见的缺陷；它也是本书图质量问题里体量最大的一块，比 `plan-43` 的 SVG 版式更值得做（后者在 ascii 下不可见）。

**动作**：按章推进，每章先用读数逐围栏列出错位行，再按该框的顶边列重排整框（`repair_boxes` 只能消掉歪边，列对齐要整框重排）；每章改完把该章读数记进 `books/<书标识>/baselines/readability.json` 的同一把秤（只许降）。图的语义、图注、出处行一律不动。

**验收**：逐章「墙体错列」行数只降不升（按文件棘轮）；`readability` 的 `BOX-DRAWING CLOSURE` 集合不变；`diagrams`／`figure_members --wide --gate`／`content_contract`／`captions` 保持绿；`fence_ids --check` 绿（内容变了要重盖章）。

**前置**：`rf-268` 的读数（已交付）。

**事实位**：`docs/plan/ascii-boxes/`（读数与判据）；`lib/boxgraph.py` 的 `wall_rows`、`audit/readability.py` 的读数、`books/<书标识>/baselines/readability.json`。

### P3 — 预期实施，有空时安排

#### `plan-35` 减表：把表格总量压回提出时的量级
**算力**：重——表格从 144 张减到 90 张以内（54 张要改写法），每张都涉及内容取舍；工具链侧没有新代码。
**状态**：待办。

**现状**：表格 **144 张**、表行 **1,213 行**（单表最大 23 行），标准版 **856 页**、印刷版 **817 页**；列宽只在 ≥5 列的表上启用（8 张）。工具链侧不欠工，剩下的是内容决策：表格是写进去的。

**动作**：逐章列出表格数与表行数，把「键 → 说明」型大表改两列清单或并入正文；`max_table_rows` 超限的 4 张（`ch1-2` 23 行、`ch7` 21 行两张、`ch6-1` 21 行）先处理；`ch6-3` 图 6-93、`ch7` 图 7-8 是图不是数据表，保持原样。

**验收**：表格 ≤ 90 张、表行 ≤ 700 行，或逐章写明不减的理由；`max_table_rows` 超限归零；页数不高于本项开项时的基线（标准 856 页、印刷 817 页）——目标是「减表不再涨页」，不是回到某个绝对页数；`structure`／`smart`／`readability` 绿。

**前置**：无

**事实位**：`docs/plan/table-volume/`；读数来自 `make.py compare --artifacts <快照>`，判据在 `audit/structure.py`、`audit/smart.py`，列宽策略见 `lib/_mdtable.py`（默认关）。

#### `plan-55` 把「框线列对齐」做成工具链能力，并把读数接成棘轮
**算力**：轻（工具链）——一个 `manuscript/` 下的命令 + 一个每文件棘轮；剩下的存量由同一条命令批量跑。
**状态**：待办。

**现状**：`plan-54` 的 4488 行已经手工批到 2931 行，靠的是每轮临时写在 `data/tmp/` 的脚本（最近的驱动是 `relayout2.py`）；每换一章就重写一次，且没有门禁阻止新图再画歪。检查侧已有读数（`readability` 的「墙体错列」），但按 `rf-268` 的决定只报数、不入棘轮。

**动作**：把临时驱动提升为 `manuscript/align_boxes.py`：按框顶边定列、整框重排（只动空白、CJK 记 2 列），支持 `--chapter`、`--check`（只报）、`--write`；「格内文字比顶边宽」的围栏跳过并列出，交给 `plan-54` 已定的宽度批法。然后把 `readability` 的该读数接成每文件棘轮（`baselines/` 增一份，只许降），使 `plan-54` 的余量一次跑完、且新图不会再涨。

**验收**：`align_boxes.py --check` 与 `readability` 读数一致；`--write` 后同一章读数为 0 且 `git diff -w` 为空；棘轮在读数上涨时判红、下降时提示收紧；`plan-54` 的剩余章节可由一条命令批量处理。

**前置**：`plan-54` 已定的批法与规则（宽度批法表在它的事实位目录里）。

**事实位**：`docs/plan/box-alignment/`、`manuscript/align_boxes.py`、`audit/readability.py`、`books/<书标识>/baselines/`。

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

**现状**：阶段 1–4 的判据齐（`diagrams.py` 计图片型图源、PDF 侧认矢量、EPUB 侧 `IMAGES` 判据＝图片资源数 == 合并稿图片引用数）；`ch7` 四张（图 7-5、7-8、7-11、7-75）以资产形态入书，HTML +2.15%、EPUB +0.76%、标准版 PDF −4.9 KB／850 页、印刷版 +1 页（823），`--check` 逐字节一致，三个出口与 `diagrams.py`、`figures.py` 全绿（读数见 `design.md` §6.5）。未决两条：载体（SVG／位图／布局引擎自绘）与随之而来的验证方式（`verify_pdf` 只认文字层与字体）没定，按画法（结构重画 vs 逐字矢量化）的铺开规模上限也没定；已落地的确定性生成（依赖图、调用链）仍走 ASCII，受 `ascii_max_cols` 与 `diagrams.py` 约束。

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

**现状**：可读性底线已达标（近黑文字、灰色 1.2px 框线、单一强调色、`--contrast` 门禁）；与已出版技术书的插图规范仍差在标签：等宽字体、长标签截断到 46 字符、框宽固定、无换行与字重区分。**但这本书现在 `diagram_form = ascii`，交付链路不读 SVG**：交付 HTML 里 `<img>` 与内联 `<svg>` 都是 0、合并稿图片行 0、`text` 围栏 900，359 个 SVG 资产在 ascii 形态下不参与渲染——本项改完读者看不到任何变化。

**动作**：标签改无衬线字体栈（`DejaVu Sans` + `Droid Sans Fallback`／`Noto Sans CJK SC`，生成时 `fc-match` 探测并回落报告）；按字数换行、框宽自适应、留白 8px、行距 1.4；父节点加粗、仅主路径用强调色；等宽字体只留给 ASCII 派生图。

**验收**：结构图标签为无衬线字体栈、不截断（46 字符上限取消，按字数换行）、字号 ≥11pt——三条都能从生成的 SVG 直接读（字体族、标签全文、`font-size`）；`--contrast` 绿；逐页位图比对显示层级可辨；矢量逐字图列对齐不变。

**前置**：**先决定 `diagram_form` 是否切到 `image`**（与 `plan-6`、`plan-50` 同一个取舍）。切形态的顺序：`plan-50` 引用外移 → 整批 `--regenerate` → 本项（版式）→ 重记 `figure-assets` 基线；不切形态则本项不排期。

**事实位**：`docs/plan/figure-design/`。

#### `plan-50` 把 360 行隐藏图片引用与资产移出手稿
**算力**：中——改的是图的装配链路（引用行与 ASCII 备选分离、构建期注入）＋ manifest 一致性；359 行引用要一次性搬动，牵动 `diagram_assets`／`_mdfigures` 与切换验证。
**状态**：待办。

**现状**：手稿里有 **359 行** `![…](assets/diagrams/…)`（占 42,347 行的 0.8%、字节的 1.1%，约 28 KB）与 3.2 MB 资产，是为「一行切换」留的（登记在 `rf-211`）。读者看不到它们——ascii 形态下合并稿里的图片行是 0。真正的代价是维护面：每次图号重排或图注改名都要连带改这些行；密度类读数带 0.8% 的噪声。原先写的「重复 16-gram 1957 条几乎都来自这些路径」已不成立：`book_quality` 的 `duplicate_ratio` 现在没有判红。

**动作**：把图片引用与 ascii 备选体分文件存放（或构建期由 manifest 注入），手稿只留 ascii 围栏；切换形态仍是一行配置。

**验收**：手稿中没有渲染期不可见的图片引用行；`diagram_form` 切换仍只需改一行；图号重排不再需要改动手稿里的图片行。

**前置**：**与 `plan-43` 同一个 `diagram_form` 决定**——不切 `image` 则本项不排期（收益只是维护面）；切形态时顺序是 `plan-50`（引用外移）→ 整批 `--regenerate` → `plan-43`（版式）。`plan-42` 的 ascii 重写已完成。

**事实位**：`docs/plan/hidden-image-refs/design.md`、`manuscript/diagram_assets.py`、`lib/_mdfigures.py`、`books/<书标识>/meta/figure-manifest.json`。

## 已完成

| 项 | 完成内容 | 证据 |
| --- | --- | --- |
| plan-44 | 图注动词化：每条图注是「动词 + 对象 + 关键限定」，名词短语不作标题；判据取 `captions` 的 normal 档（6–35 字、动词开头、无模糊后缀） | `captions` normal 档 0 违规（`NO_VERB`／`TOO_LONG`／`VAGUE`／`TOO_SHORT` 均为 0），`editorial`、`comprehension` 全绿；strict 档的 66 条属 8–30 字的另一套阈值；`docs/plan/caption-style/` |
| plan-53 | 图的生成侧：写前按源码校验点名的成员（`lib/figurenames.py`），生成器自写 `源：`／`示意：` 行（`lib/_mdfigures.figure_rows`），插删图经 `lib/figurenumbers.py` 重编号并改引用 | `figure_assets`、`figure_facts`、`audit_ascii`、`structure` 全绿；`docs/plan/figure-generation/` |
| plan-52 | 源码树的内容身份：`lib/_source_digest.py` 取内容 sha256 前 8 位，`status` 显示 `source=<版本>@<digest8>`，`version_consistency` 缺戳只报告 | `versions`／`source_refs`／`architecture` 绿，用例钉住「声明版本不变而内容变了」；`docs/plan/source-identity/` |
| plan-51 | 表格图就是表格：`table-figure` 是独立状态（`gaps()`／`--decide`／manifest 同口径），现有 8 张（3-17、3-24、3-39、3-53、6-37、6-41、6-71、6-88） | `captions`／`structure`／`content_contract` 全绿；`--regenerate` 不把它改回围栏（用例钉住）；`docs/plan/table-figures/` |
| plan-49 | 绘图瑕疵：判据换成结构判（`lib/boxgraph.py`：同行配对、顶边须有同列底边），`manuscript/repair_boxes.py` 由整幅图裁决边 | `readability` 的 `accepted` 7 条（3 文件）、退出码 0；`docs/plan/drawing-defects/` |
| plan-48 | 图引用只剩 `如图 X-M 所示` 一种写法且每张图都有正文引导（`audit/content_contract.py` 的 `REFERENCE_FORM` 读正文视图） | 变体与无引导句都读作 0；`content_contract`／`comprehension`／`style_rules`／`structure` 绿；`docs/plan/figure-refs/` |
| plan-46 | 逐章句长：逐章读数 + 红线 + 逐章棘轮；全书 21.1% 长句比、均句 47.9 字、正文章 ≤22% | `prose_quality` 的逐章表判绿；`docs/plan/sentence-budget/` |
| plan-42 | 图的重生成：`owned_fence(caption)` 收在 `lib/_mdfigures.py` 一处，`--regenerate [--target] [--form svg\|ascii]` 两形态共用，出处只认图内已有的 `<!-- 源：… -->` | `figure_assets` 与 `--check` 判绿，56 条相关用例；`docs/plan/asset-pipeline/` |
| plan-41 | HTML 体积：内联 `<svg>` 不用（PDF +39%）、坐标 1 位小数、三图重画 | `make.py check` 与 `make.py deliver` 全绿；`docs/plan/html-size/` |

#### `plan-45` 图的内容保真：出处、省略行与逐章开启
**算力**：重——144 张未标注图要逐张判「示意」还是补 `源：`，每张都要读源码定区间；工具链侧（`--propose`／`--apply`）已就绪，省不掉的是判断。
**状态**：已完成——`propose` 从图本身点名的成员出发，`--apply` 一并写 `省略：` 行；`provenance_required` 已开 6 章（`ch1-2`、`ch3`、`ch6-1`、`ch6-2`、`ch6-3`、`ch11-12`）且全绿；余下是 5 章 144 张未标注的逐章补标记。

**现状**：全书 504 张图：48 有出处、456 示意、**未标注 0**（起点 144）。逐章收口：`appendix-a` 11、`ch4-5` 6、`ch7` 16、`ch8` 37、`ch9-10` 73，其余章本来就是 0。

**动作**：出处与省略行由 图的生成侧的 `--regenerate --form ascii`（已上线） 写在围栏正文里，本项不另造重写逻辑；历史图逐章补标记，翻完一章即开该章的 `--require-provenance`。

**验收**：已开的 6 章 `figure_facts --require-provenance` 判绿；每新开一章，该章未标注归零且全书未标注数只降不升（读数取自 `figure_provenance --report`，示意不计入）；新生成图 100% 自带出处或示意行与省略行。

**前置**：图的生成侧的 `--regenerate --form ascii`（已上线）

**事实位**：`docs/plan/figure-provenance/`、`audit/figure_facts.py`、`manuscript/diagram_assets.py`、`testplan.md` 的「图内容」行。


## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — 0.1
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — 0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — 0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — 0.4
- [`archived_plan.0.5.md`](../archive/v0.5/archived_plan.0.5.md) — 0.5
- [`archived_plan.0.6.md`](../archive/v0.6/archived_plan.0.6.md) — 0.6
- [`archived_plan.0.7.md`](../archive/v0.7/archived_plan.0.7.md) — 0.7
