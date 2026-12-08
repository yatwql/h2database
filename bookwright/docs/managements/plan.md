# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 54`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-53，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 13 项：P2 5 项（**plan-44**、**plan-45**、**plan-47**、**plan-48**、**plan-51**）、P3 5 项（**plan-35**、**plan-43**、**plan-50**、**plan-52**、**plan-53**）、P4 3 项（**plan-4**、**plan-6**、**plan-12**）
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

#### `plan-51` 表格类图：表格就是表格，不再画成 ASCII 围栏

**现状**：扫描类/评分类图（如 `ch6-3` 的适用场景评分矩阵）领在图注下，图的体是列对齐的 ASCII
表格；放进 ```text 围栏后，表头里的「范围查询（Range Query）」这类术语不再计入 `editorial` 的
`term_pairs`，一张图的排版选择可以压低一个内容读数。`_mdfigures.owned_fence` 已有
`table-figure` 状态（图注下的 markdown 表格照旧算图），但本书绝大多数表格图仍是围栏。

**动作**：逐章判断「图的体是表格还是画」：表格改 markdown 表格（图注、图号、每行值不变），
画（框线、梯线、连线）继续留围栏；同时让 `figure_states`/`figure_manifest` 的 `table-figure`
进入统计口径，并在 `docs/manuals/how-to-write.md` 写一句判据（什么算表格图）。

**验收**：改动过的章 `editorial` 各元素不降、`term_pairs` 不因表格入围栏而下降；
`captions`/`figure_facts`/`audit_ascii` 均绿；`src/python/manuscript/diagram_assets.py --regenerate`
不会把表格图改回围栏。

**前置**：无（`ch6-3` 的两张已按此改完，可当样本）

**事实位**：`docs/plan/table-figures/`（本项判据与逐章清单）、`lib/_mdfigures.py`（`table-figure`）、`lib/figurequality.py`（`figure_states`）、
`books/<书标识>/meta/figure-manifest.json`、`ch6-3` 的图 6-88 与图 6-90

#### `plan-44` 图注动词化：把名词短语改成一句话

**现状**：`captions` 的 normal 档判出 574 条不符合图注规范——`NO_VERB` 553、`TOO_LONG` 14、`VAGUE` 4、`TOO_SHORT` 3。它们是已接受的积压（基线记录、只在增长时判红），但读者看到「RootReference 不可变对象结构」这样的名词短语，读不出这张图做了什么。

**动作**：按章推进，单章一批，把图注改成「动词 + 对象 + 关键限定」（≤35 字、不用模糊后缀）；同一章内动词分散，避免整章统一为「展示 X」（`editorial` 的同形句判据兜底）；每批复跑 `captions`、`editorial`、`comprehension` 并重记该批基线。

**验收**：各章 `NO_VERB`/`TOO_LONG` 归零；`editorial` 同形句不增；`comprehension` 图示引用率不降；改动可独立提交与回退。

**前置**：`plan-48`：先统一引用形式，再改图注动词

**事实位**：规范与分步计划在 `docs/plan/caption-style/`。

#### `plan-45` 图的内容保真：出处、省略行与逐章开启

**现状**：`audit/figure_facts.py` 已能判「图里声明的成员是否还在」，但全书 **507 张图只有 48 张有出处**（`src/python/manuscript/figure_provenance.py --report`；`src/python/audit/figure_members.py` 的图块计数同值），其余图这道门禁仍只能报「未标注」。SVG 那版丢字段、丢整列注解时，形状门禁全部放行——同样的风险现在存在于 ascii 图。

**动作**：①生成侧由 `plan-42` 的 `--regenerate --form ascii` 负责，写围栏正文时一并写出处与省略行，本项不另造重写逻辑；②历史图逐章补标记，翻完一章即开该章的 `--require-provenance`。

**验收**：`figure_facts --require-provenance` 在补齐的章上判红改为判绿；新生成图 100% 自带出处与省略行。

**前置**：`plan-42` 的 `--regenerate --form ascii`（历史图可先手工补）

**事实位**：`docs/plan/figure-provenance/design.md`、`audit/figure_facts.py`、`manuscript/diagram_assets.py`、`testplan.md` 的「图内容」行。

#### `plan-47` 代码密度：算法章要落到真实符号上

**现状**：全书代码占行比 **7.0%**；标识符密度每千字 `ch6-2` **2.4**、`ch6-1`/`ch6-3` 4.9，而 `ch3` 11.7、`ch8` 10.4。三个算法章讲得抽象、几乎不点真实类/方法/字段名，读者无法对照源码。

**动作**：①新增 `audit/code_density.py`：逐章判「代码行占比」「标识符/千字」两条下限（阈值进配置，按当前读数设棘轮）；②`core/draft_paragraph.py` 的输入改为 AST 事实包，回稿须带坐标的代码摘录。

**验收**：三条读数进报告；`ch6-1/6-2/6-3` 不低于设定下限，且不靠贴大段代码凑数（代码块行数上限同时判）。

**前置**：无（门禁部分可先落地，起草改造等事实包就绪）

**事实位**：`docs/plan/code-density/design.md`、`audit/code_density.py`、`core/draft_paragraph.py`、`base.json [toolchain]`。

#### `plan-48` 图引用只剩一种写法，且每张图都有正文引导

**现状**：573 张图；正文引用已全部写成「如图 X-M 所示」，`content_contract` 读数为 0 处，逐章上限见 `baselines/figure-refs.json`；仍有 1 张图（图 7-2）在正文里没有引导句。

**动作**：①`content_contract` 增一项：图引用只允许 `如图 X-M 所示`；②逐章为无引导的图补一句结论式引导（与 `rf-225` 的改法同源）。

**验收**：变体引用 0 处；未被正文引导的图 0 张。

**前置**：`plan-44` 与本项改同一批图注行，一次改完

**事实位**：`docs/plan/figure-refs/design.md`、`audit/content_contract.py`、手稿各章。

### P3 — 预期实施，有空时安排

#### `plan-35` 减表：把表格总量压回提出时的量级

**现状**：表格 80 → 133 张、表行 651 → 1,104（与 2026-06-15 产物同口径），标准版 843 → 849 页、印刷版 738 → 831 页（+12.6%）。工具链侧的两个方向已经处理完并收口：宽表拆分完成（超版心宽度块 14 → 9、最宽代码行 2,187 → 1,189 列），列宽自适应实现后因页数 +13.7% 被否决（默认关闭）。剩下的是内容决策：表格是写进去的。

**动作**：逐章列出表格数与表行数，把「键 → 说明」型大表改两列清单或并入正文；`max_table_rows` 超限的 4 张（`ch1-2` 23 行、`ch7` 21 行两张、`ch6-1` 21 行）先处理；两处示意图（`ch6-3` 图 6-93、`ch7` 图 7-8）保持原样，它们是图不是数据表。

**验收**：表格总数与表行数各 ≤ 90 张 / ≤ 700 行，或逐章写明不减的理由；`max_table_rows` 超限表归零；标准版 ≤ 855 页、印刷版 ≤ 800 页；`structure`／`smart`／`readability` 绿。

**前置**：无

**事实位**：设计与逐章清单在 `docs/plan/table-volume/design.md` 与 `docs/plan/table-volume/plan.md`；读数来自 `make.py compare --artifacts <快照>`，表格判据在 `audit/structure.py`、`audit/smart.py`，列宽策略见 `lib/_mdtable.py`（默认关）。

#### `plan-43` 图的版式、线条与字体：按印刷技术书重做

**现状**：可读性底线已修（近黑文字、灰色 1.2px 框线、单一强调色、`--contrast` 门禁）；但标签仍是等宽字体、长标签截断到 46 字符、框宽固定、无换行与字重区分，与已出版技术书的插图规范仍有明显差距。

**动作**：标签改用无衬线字体栈（`DejaVu Sans` + `Droid Sans Fallback`/`Noto Sans CJK SC`，生成时用 `fc-match` 探测并回落报告）；标签按字数换行、框宽自适应、框内留白 8px、行距 1.4；父节点加粗、仅主路径用强调色；等宽字体只保留给 ASCII 派生图。

**验收**：结构图标签无衬线、不截断、最小 11pt；`--contrast` 绿；逐页位图比对显示层级可辨；矢量逐字图列对齐不变。

**前置**：无

**事实位**：设计与计划在 `docs/plan/figure-design/`。

#### `plan-50` 把 360 行隐藏图片引用与资产移出手稿

**现状**：`rf-211` 保留 360 行 `![…](assets/diagrams/…)` 与 3.2 MB 资产以便「一行切换」，代价是任何文本重复度/密度指标都被它污染（重复 16-gram 的 1957 条几乎全来自这些路径），读者也看不到它们。

**动作**：把图片引用与 ascii 备选体分文件存放（或在构建期由 manifest 注入），手稿只留 ascii 围栏；切换形态仍是一行配置。

**验收**：手稿中没有渲染期不可见的图片引用行；`diagram_form` 切换仍只需改一行；重复度读数不再被路径污染。

**前置**：`plan-42` 的 ascii 重写

**事实位**：`docs/plan/hidden-image-refs/design.md`、`manuscript/diagram_assets.py`、`lib/_mdfigures.py`、`books/<书标识>/meta/figure-manifest.json`。

#### `plan-52` 给源码树记内容身份：`source_digest` 与带戳读数

**现状**：工具链靠*声明*的版本识别被分析的那棵源码树——`lib/_book_versions.py` 的 `source_version()` 读 `source-inventory.json` 里的 `source_version`（今天是 `2.5.259-SNAPSHOT`）。这串字符不随树的内容变：2026-12-08 源码树更新后版本号未变，台账里按旧树记的读数（图张数、摘录行区间、各门禁读数）静默变成陈述旧的，而台账里没有任何一处记录这个数字取自哪棵树。git 不是答案：被分析的树不必是自己的仓库（本书的 `h2/` 是外层书仓里跟踪的普通目录），提交号也对未提交的工作树一无所知。

**动作**：给 digest 一步记内容身份——`ingest/digest.py` 在 `source-inventory.json` 写 `source_digest`（该次读到的文件按 `路径:大小:内容哈希` 排序后取 sha256，截前 8 位，与 git 无关）；`lib/_source_state.py` 的「源码是否变化」改以它为准（当前它比较两份 inventory，只能看见被 digest 记录的字段）；`status` 与台账里成段读数统一带戳，形如 `source=2.5.259-SNAPSHOT@3f9a1c2e`；树另有 git 仓时，把短号作为附注追加（`git:37281d4`），只供人肉对照、不参与判据。

**验收**：无 git 的普通目录下改一个被分析的 `.java` 文件，`status` 与下一次 digest 的读数带出不同的 `source_digest`；不改文件时两次 digest 的 `source_digest` 相同；`version_consistency` 认这枚戳（缺戳只报告、不判红）；有一份用例钉住「声明版本不变但内容变了」这个组合。

**前置**：无

**事实位**：`docs/plan/source-identity/design.md`、`src/python/ingest/digest.py`（写 inventory 的唯一处）、`src/python/lib/_source_state.py`（变化判定）、`src/python/lib/_book_versions.py`（`versions()` 的三版本）、`books/h2-source-code-analysis/state/source-inventory.json`（戳落在哪）

#### `plan-53` 图的生成侧：写的时候就不出错

**现状**：2026-12-08 的 13 个 `figures:` 提交都在做同一件事——把图里编出来的方法名换成真名。根因不是笔误，而是生成路径允许编名：`manuscript/diagram_assets.py --regenerate` 由围栏正文反过来写资产，正文是自由文本，没有一步问过「这个名字在树里存在吗」；`源：` 声明行由人手写，于是 7-2 挂了一条与本图无关的 `JdbcStatement.java:82-82` 却能靠一个标签碰巧存在而全员放行；声明行不受宽度预算约束，2026-12-08 那三条 `示意：` 行直接撑爆 `ascii_max_cols`；插删图后全书重编号靠人手改（`ef921d71d2` 一次 11 个文件）。

**动作**：①`--regenerate` 写正文前按源码校验点名的成员，不存在的名字拒写并报出（与 `audit/figure_members.py` 共用词表）；②声明行由生成器给出——能渲染出声明区间的写 `源：<file>:<start>-<end>`，跨类的写 `示意：<一句话>`；③声明行按 `ascii_max_cols` 折行后再落盘；④插删图后自动重编号并同步全书引用（把 `manuscript/renumber_figures.py` 提为被调用的库）。

**验收**：对改过的源码树重生成图，围栏里不存在树中没有的成员名（用例构造「编出来的方法」验拒写）；重生成的图 100% 自带声明行且无跨类图挂 `源：`（`UNRELATED_RANGE` 为重生成后为 0）；任一张图围栏内每行 ≤ `ascii_max_cols`；删图重生成后无悬空引用，`structure`/`content_contract` 均绿。

**前置**：`plan-52`（读数带戳，重生成前后才能证明「同名不同树」）

**事实位**：`docs/plan/figure-generation/design.md`、`src/python/manuscript/diagram_assets.py`、`src/python/manuscript/renumber_figures.py`、`src/python/lib/_mdfigures.py`、`src/python/audit/figure_members.py`

### P4 — 先决门槛未过，暂缓

入选标准：先决条件不在本仓或尚未具备。

#### `plan-4` 语言包扩展（第二语种）

**现状**：先决门槛未过：第二语种的手稿尚不存在，换掉语言包后没有真实语种的正文可验证「双语等价性」；`data/language/` 目前只有 `zh.json`。
**动作**：按 `docs/plan/language-pack/plan.md` 分阶段推进（判据取值改造 → schema 冻结 →
第二语种包与骨架 → 双语等价性判据 → 产物与交付）；先把取词从脚本挪进语言包且中文版行为
零变化，再上第二语种。
**验收**：第二语种可构建；章节数与图号与中文版逐一对应；`structure.py` 绿；判据脚本里
不出现语种字面量，缺字段回退可见且有断言。
**前置**：第二语种的源码树与读者需求

**事实位**：设计与计划在 `docs/plan/language-pack/design.md` 与 `docs/plan/language-pack/plan.md`；
语言资源在 `data/language/`；读取入口见 `technical.md` §3.3。

#### `plan-6` 图示升级（ASCII → 结构化图）

**现状**：未开始，且前置是一个产品决策——把复杂流程从 ASCII 换成分层结构化表达，要先决定载体（SVG / 位图 / 布局引擎自绘）与随之而来的验证方式（`verify_pdf` 目前只认文字层与字体），这两条不定，写再多生成器也只是换一种 ASCII。已落地的确定性生成（依赖图、调用链）仍走 ASCII，受 `ascii_max_cols` 与 `diagrams.py` 约束。
**现状**：阶段 1–4 判据齐（`diagrams.py` 计图片型图源、PDF 侧认矢量、EPUB 侧新增 `IMAGES` 判据——图片资源数 == 合并稿图片引用数，并且 `to_epub.py` 补了 `--resource-path`，EPUB 资源随包打入）；阶段 5 把两张图以图片形态入书出货：HTML +1.32%、EPUB −0.11%、标准版 PDF −1 页、印刷版 0 页，PDF 与 EPUB 两个出口校验、`diagrams.py`、`figures.py` 全绿（读数见 `design.md` §6.5）。**第一批已铺开**：`ch7` 四张（图 7-5、7-8、7-11、7-75）以资产形态入书，HTML +2.15%、EPUB +0.76%、标准版 PDF −4.9 KB/850 页、印刷版 +1 页（823），`diagram_assets.py --check` 逐字节一致。**剩余**：按画法（结构重画 vs 逐字矢量化）决定后续铺开的规模上限。
**动作**：按 `docs/plan/diagram-upgrade/plan.md` 分阶段推进（门禁判据先行 → HTML → PDF → EPUB → 试点），
试点范围是 2 张最拥挤的流程图；三个出口与既有门禁通过后才铺开。**前置评估**：收益与代价的五个读数（930 个 ```text 围栏、24,727 行、599 条图注、848 页 / 6.16 MB / 上限 12 MB）与「四项读数不过就停在试点」的判据见 `docs/plan/diagram-upgrade/design.md` §6.5。
**验收**：换图后 `diagrams.py`、`figures.py`、`verify_pdf.py`、`verify_epub.py` 均绿且
每条新判据都有能红的用例；图号引用不变；`make.py check` 与 `deliver` 全绿。
**前置**：重返条件：结构化渲染在抽检章上 `text_coverage ≥ 0.98` 且不丢字段/方法/旁注

**事实位**：设计与计划在 `docs/plan/diagram-upgrade/design.md` 与 `docs/plan/diagram-upgrade/plan.md`；
图注体例与图号规则在 `../manuals/how-to-write.md` §14，图号唯一与连续由 `audit/structure.py` 判定、
图注词表与长度由 `audit/captions.py` 判定。

#### `plan-12` C 语言源码解析（源码树 → 书）

**现状**：阶段 1–4 完成（`ingest/languages/c.py` 按目录切包、头文件声明即 public、引号 `#include` 解析、清单与大纲可用）。**未做**阶段 5，而阶段 5 的门槛不在代码：本仓库只带被分析的那棵 Java 树，没有真实 C 树可跑；`digest.py` 换树要先有 `[sources].src_main` 指向的 C 工程，否则只能拿合成样例自证，那正是验收要防的。
**动作**：还剩阶段 5：按 `docs/plan/c-language/plan.md` 用一棵真实 C 树跑 `digest.py → outline.py →
chapters.py`，填好 `book.toml [chapters.packages]` 后跑 `make.py check`。
**验收**：`digest.py` 产出的 inventory 行数与 `cloc` 同档、包数与目录结构一致；`outline.py` 无异常
且每包有章归属；`structure.py` 与 `source_refs.py` 绿，手稿里至少 20 处 `.c:` 坐标通过核验。
**前置**：C 源码树接入与语言包

**事实位**：设计与计划在 `docs/plan/c-language/design.md` 与 `docs/plan/c-language/plan.md`；
分析器契约 `ingest/languages/_base.py`，注册与探测 `ingest/languages/__init__.py`，
后缀表 `data/config/base.json [sources]`，坐标核验 `audit/source_refs.py`。

## 已完成

| plan-49 | 绘图瑕疵：判据从「角字号总数」换成结构判（`lib/boxgraph.py`：同一行配对、顶边须有同列底边），修复器 `manuscript/repair_boxes.py` 由整幅图裁决边改动（歪框数必须下降、对齐框不得变歪、框数不变），底边按顶边的接点列重建；`readability` 的 `accepted` 从 923 降到 8 | `readability` 8 条（4 文件），其余全部消解；手稿改动 0 行落在非边框行；剩余 8 条的边行内嵌标题，加宽会破坏同行框对齐、截短会丢信息，按「记录在案」收口（`rf-232` 记录判据问题）。设计与读数在 `docs/plan/drawing-defects/` |

| plan-42 | 图的重生成：`owned_fence(caption)` 在 `lib/_mdfigures.py` 一处（图注→围栏，越不过标题与下一条图注，reason 复用状态机词表）；`--regenerate [--target] [--form svg\|ascii]` 两种形态共用（ascii 侧重写时把图片行与兜底标记一并带过去，导语仍在），跳过项带原因、退出码 0；出处只认图内已有的 `<!-- 源：… -->`，散文里的坐标不提升（`no-source-range` 跳过）；语句行（`源：`/`省略：`）由 `statement_row` 一处判定，`expected_body`/`drift` 只比绘图，ascii 重写后 `--check` 仍绿 | `pytest src/test -m tier_fast` 3877 passed；`make.py check` 42 步绿；56 条相关用例，两轮 P1 修复各带回归用例（撤掉修复即红）。设计与计划在 `docs/plan/asset-pipeline/` |

| # | 完成内容 | 证据 |
| plan-46 | 逐章句长：逐章读数 + 红线 + 逐章棘轮；正文章全部 ≤22%，全书 21.1% 长句比、均句 47.9 字，综合 80.1 / 80（旧口径下的读数被断句缺陷抬高，已按新口径重记） | `prose_quality` 逐章表、`baselines/prose_chapters.json`、`lib/_mdutil.prose_only`/`split_sentences`、`docs/plan/sentence-budget/` |
| --- | --- | --- |
| plan-41 | HTML 体积压回：内联 `<svg>` 否决（PDF +39%）、坐标 1 位小数采用（HTML −1.0%、PDF −4.7%）、重画三图（25.0→2.95KB 等，HTML −1.9%、−2 页）；结论与读数在 `docs/plan/html-size/design.md` §2.6–2.10 | `make.py check` 42 步绿；`make.py deliver` 全绿 |

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — 0.1
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — 0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — 0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — 0.4
- [`archived_plan.0.5.md`](../archive/v0.5/archived_plan.0.5.md) — 0.5
- [`archived_plan.0.6.md`](../archive/v0.6/archived_plan.0.6.md) — 0.6
- [`archived_plan.0.7.md`](../archive/v0.7/archived_plan.0.7.md) — 0.7
