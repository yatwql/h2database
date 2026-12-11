# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 58`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-57，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 10 项：P2 1 项（**plan-47**，余两个算法章的正文改写）、P3 4 项（**plan-35** 表格形状、**plan-55** 框线列对齐成工具与棘轮、**plan-56** 图的三句话从图体派生、**plan-57** 批量文字改写工具化）、P4 5 项（**plan-4**、**plan-6**、**plan-12** 先决门槛不在本仓；**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，暂缓）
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

#### `plan-47` 代码密度：两个算法章落到真实符号上
**算力**：重（内容）——两章逐段改写并补坐标摘录；工具链侧已无欠工。
**状态**：进行中——门禁已落地（`audit/code_density.py` 判每章棘轮与代码占比上限，`baselines/code-density.json` 记 12 章；`audit/evidence.py` 按 `style.json [evidence]` 判符号与坐标下限）；仍开放的是 `ch6-2`、`ch6-3` 的正文改写。

**现状**：符号／千行与坐标／千行——`ch6-2` 11.0／5.4、`ch6-3` 13.9／11.2，而 `ch6-1` 26.1／24.2、`ch7` 35.4／27.1、`ch3` 33.1／9.6，全书中位数 34.2。两章的代码围栏占比 67.8%／69.7%，缺的不是代码量，是「点到真实符号」。`ch6-2` 的符号密度正好等于 `[evidence]` 的下限 11.0，没有余量：再加一句不带符号的正文就会把 `evidence` 判红。`ch8`（16.7／8.8）高于这两章，不在本项；若它跌破 `[evidence]` 下限再纳入。

**动作**：两章逐段改写——把「这段在做什么」的叙述落到真实类、方法与 `file:line` 坐标上（量具与 `audit/evidence.py` 同源）；改写后把 `baselines/code-density.json` 的两章记录收紧到新读数，并按实测上调 `style.json [evidence]` 的下限（下限只许向当前最弱的一章靠，不许低于它）。

**验收**：`ch6-2` 与 `ch6-3` 的符号／千行 ≥ 20，坐标／千行 ≥ 11（现值见现状，`ch6-3` 的坐标已达标，只判不许退）；两章代码占比不高于记录值；`[evidence]` 的下限按新实测上调；`code_density`／`evidence`／`readability`／`content_volume` 绿。

**前置**：无（门禁与 `core/draft_paragraph.chapter_facts()` 已在）。

**事实位**：`docs/plan/code-density/design.md`、`audit/code_density.py`、`audit/evidence.py`、`books/<书标识>/baselines/code-density.json`、`data/config/style.json [evidence]`。

### P3 — 预期实施，有空时安排

#### `plan-35` 表格形状：逐张判断「名→说明」表该不该是表
**算力**：中——35 张「名→说明」逐张判断，其中 `ch3-packages` 19 张是同一版式；工具链侧没有新代码。
**状态**：待办。

**现状**：表格 **140 张**、表行 **860 行**，按形状分三列 44、四列以上 35、两列「名→说明」35、坐标索引表 20、两列其他 6。上限不在表数而在两个读数：`editorial` 的 `table_density` 下限（tutorial 档 1.5 张/千行）与 `baselines/editorial.json` 的「只升不降」，`ch1-2` 1.59、`ch8` 1.57、`ch9-10` 1.65，各减一张即判红。

**动作**：判据三选一（并入正文／降为清单／保留）先过 `ch3-packages` 的 19 张（同一版式：`**关键类**:` + `| 类名 | 职责 |`，一个包一张），再按同一判据过其余 16 张（`ch9-10` 6、`ch7` 5、`ch1-2` 2、`ch6-3` 2、`ch8` 1）；坐标索引表与参数矩阵不动；单表行数超 `max_table_rows` 的不属本项，按缺陷另跟。

**验收**：35 张每张都有处置结论与一条理由，处置与条目实际形状一致；转换后该小节不丢类名与职责，不靠「详见上文」；`editorial` 的 `table_density` 不低于下限与基线记录（某章若因此跌破 1.5 张/千行，该张保留，另开配置决定）；`structure`／`smart`／`readability`／`editorial` 绿；不设表格总量与页数指标。

**前置**：无

**事实位**：`docs/plan/table-volume/`；读数与判据在 `audit/editorial.py`、`books/<书标识>/baselines/editorial.json`、`audit/book_quality.py`，列宽策略见 `lib/_mdtable.py`（默认关）。

#### `plan-55` 把「框线列对齐」做成工具链能力，并把读数接成棘轮
**算力**：轻（工具链）——一个 `manuscript/` 下的命令 + 一个每文件棘轮；剩下的存量由同一条命令批量跑。
**状态**：待办。

**现状**：该书框线列对齐读数为 0 行（`readability` 的「墙体错列」），但维持这一状态的是写在 `data/tmp/` 下的临时脚本，不在工具链里，换个章就得重写；`readability` 的该读数也因此只报数、不入棘轮，新图再画歪没人拦。

**动作**：把临时驱动提升为 `manuscript/align_boxes.py`：按框顶边定列、整框重排（只动空白、CJK 记 2 列），支持 `--chapter`、`--check`（只报）、`--write`；「格内文字比顶边宽」的围栏跳过并列出，交给 `plan-54` 已定的宽度批法。然后把 `readability` 的该读数接成每文件棘轮（`baselines/` 增一份，只许降），使 `plan-54` 的余量一次跑完、且新图不会再涨。

**验收**：`align_boxes.py --check` 与 `readability` 读数一致；`--write` 后同一章读数为 0 且 `git diff -w` 为空；棘轮在读数上涨时判红、下降时提示收紧；`plan-54` 的剩余章节可由一条命令批量处理。

**前置**：宽度批法规则（先借同行富余、再加宽单框、再整图加宽，标识符不缩写）。

**事实位**：`docs/plan/box-alignment/`、`manuscript/align_boxes.py`、`audit/readability.py`、`books/<书标识>/baselines/`。

#### `plan-56` 图的三句话从图体派生：图注、正文引用句、图簇桥接句
**算力**：轻（工具链）——一个派生命令 + 生成环节的一次接线；存量由 `rf-283` 的逐张定锚清。
**状态**：待办。

**现状**：图与正文之间的三句话各自手写——图注（`图 X-Y: …`）、引用句（`如图 X-Y 所示`）、图簇桥接句（点名相邻几张图）——谁也不知道对方写了什么。检查侧的 `TOPIC` 只把图注与图体、相邻图体比词（不看小节标题，见 `rf-290`），能抓住错位但抓不全，只能事后补。生成环节（`manuscript/diagram_assets.py`、`manuscript/figure_provenance.py`）只管围栏与资产，不碰这三句。

**动作**：把图体的 `示意：`／`源：` 行当唯一事实源，三句话都从它派生——① `manuscript/figures.py` 增 `--derive`：读该围栏的声明行与小节标题，输出图注草案、引用句草案、簇桥接句草案（不自动写回，由人确认）；② 作图环节（`diagram_assets --regenerate` 与脚手架）写资产时同时输出「图体第一行主题 + 建议图注」，两者同源；③ 检查侧把三句与图体、小节标题做同一组比较（`rf-290` 补的第三条），未确认的派生结果不报红，手写的一律报。

**验收**：`--derive` 对已定锚的图给出的三句草案与现有文字同义；新画的图若图注、引用句或桥接句与图体不同指，提交时被 `captions`／`content_contract` 拦住；删去派生路径时门禁不报错（回到手写）。

**前置**：无（`rf-283` 的检查侧已落地，`rf-290` 的第三条比较是它的反面校验）。

**事实位**：`docs/plan/caption-topic/`、`manuscript/figures.py`、`manuscript/diagram_assets.py`、`audit/captions.py`、`audit/figure_clusters.py`。

#### `plan-57` 批量文字改写工具化：把一次性驱动变成具名命令
**算力**：轻（工具链）——`manuscript/` 下几个具名命令；存量是 `data/tmp/` 里那批用完就丢的脚本。
**状态**：待办。

**现状**：`data/tmp/` 里有 **176** 个一次性脚本，144 小时内 22 个提交自己就说着 driver／script／pass／sweep——拆句、裸引用改句、图注与引用句重写、模板围栏定位，每换一章重写一次驱动。框线列对齐那一条已由 `plan-55` 单独立项，本项只管其余几类。

**动作**：把出现三次以上的改写形状各提升为 `manuscript/` 下的具名命令，带 `--check`／`--write`／`--chapter`，每条命令自带「改完必须重跑哪几道门禁」；第一批（出现在 ≥3 章的）：按小节拆长句、把裸引用改成一句引用句、按图体的声明行重写图注、定位「本节速览」这类占位围栏。

**验收**：上述四种形状各有一条命令；同一种改写不再需要新脚本（`data/tmp` 里同类脚本数不再增长）；`--write` 后 `git diff -w` 只包含预期改动；每条命令声明的门禁集合与 `make.py check` 的步骤名一致。
**前置**：无。

**事实位**：`docs/plan/bulk-rewrites/`、`src/python/manuscript/`、`data/tmp/`（存量脚本）。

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
| --- | --- | --- |
| plan-44 | 图注动词化：每条图注是「动词 + 对象 + 关键限定」，名词短语不作标题；判据取 `captions` 的 normal 档（6–35 字、动词开头、无模糊后缀） | `captions` normal 档 0 违规（`NO_VERB`／`TOO_LONG`／`VAGUE`／`TOO_SHORT` 均为 0），`editorial`、`comprehension` 全绿；`docs/plan/caption-style/` |
| plan-53 | 图的生成侧：写前按源码校验点名的成员（`lib/figurenames.py`），生成器自写 `源：`／`示意：` 行（`lib/_mdfigures.figure_rows`），插删图经 `lib/figurenumbers.py` 重编号并改引用 | `figure_assets`、`figure_facts`、`audit_ascii`、`structure` 全绿；`docs/plan/figure-generation/` |
| plan-52 | 源码树的内容身份：`lib/_source_digest.py` 取内容 sha256 前 8 位，`status` 显示 `source=<版本>@<digest8>`，`version_consistency` 缺戳只报告 | `versions`／`source_refs`／`architecture` 绿，用例钉住「声明版本不变而内容变了」；`docs/plan/source-identity/` |
| plan-51 | 表格图就是表格：`table-figure` 是独立状态（`gaps()`／`--decide`／manifest 同口径），现有 8 张（3-17、3-24、3-39、3-53、6-37、6-41、6-71、6-88） | `captions`／`structure`／`content_contract` 全绿；`--regenerate` 不把它改回围栏（用例钉住）；`docs/plan/table-figures/` |
| plan-49 | 绘图瑕疵的结构判：`lib/boxgraph.py` 要求同行配对、顶边须有同列底边，`manuscript/repair_boxes.py` 由整幅图裁决边 | `readability` 的 `accepted` 7 条（3 文件）、退出码 0；`docs/plan/drawing-defects/` |
| plan-48 | 图引用只有 `如图 X-M 所示` 一种写法，且每张图都有正文引导（`audit/content_contract.py` 的 `REFERENCE_FORM` 读正文视图） | 变体与无引导句都读作 0；`content_contract`／`comprehension`／`style_rules`／`structure` 绿；`docs/plan/figure-refs/` |
| plan-46 | 逐章句长：逐章读数 + 红线 + 逐章棘轮；全书 21.1% 长句比、均句 47.9 字、正文章 ≤22% | `prose_quality` 的逐章表判绿；`docs/plan/sentence-budget/` |
| plan-42 | 图的重生成：`owned_fence(caption)` 收在 `lib/_mdfigures.py` 一处，`--regenerate [--target] [--form svg\|ascii]` 两形态共用，出处只认图内已有的 `<!-- 源：… -->` | `figure_assets` 与 `--check` 判绿，56 条相关用例；`docs/plan/asset-pipeline/` |
| plan-41 | HTML 体积：不用内联 `<svg>`（PDF 体积 +39%）、坐标 1 位小数 | `make.py check` 与 `make.py deliver` 全绿；`docs/plan/html-size/` |
| plan-45 | 图的内容保真：全书 504 张图 48 有出处、456 示意、未标注 0；附录A 11／ch4-5 6／ch7 16／ch8 37／ch9-10 73 | `figure_facts --require-provenance`、`figure_members --wide --gate` 绿；`docs/plan/figure-provenance/` |
| plan-54 | ASCII 框线列对齐：全书墙体错列 0 行（11 个文件）；宽度不足的围栏按宽度批法加宽，标识符不缩写 | `readability` 全书 0；`diagrams`／`content_contract`／`fence_ids`／`diagram_assets` 绿；`docs/plan/ascii-boxes/` |

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — 0.1
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — 0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — 0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — 0.4
- [`archived_plan.0.5.md`](../archive/v0.5/archived_plan.0.5.md) — 0.5
- [`archived_plan.0.6.md`](../archive/v0.6/archived_plan.0.6.md) — 0.6
- [`archived_plan.0.7.md`](../archive/v0.7/archived_plan.0.7.md) — 0.7
