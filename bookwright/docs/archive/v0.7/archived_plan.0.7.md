> 涵盖版本：0.7
> 归档时间：2026-12-07
# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 45`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-39，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 8 项：P2 3 项（**plan-41**、**plan-42**、**plan-44**）、P3 2 项（**plan-35**、**plan-43**）、P4 3 项（**plan-4**、**plan-6**、**plan-12**）。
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

#### `plan-41` HTML 体积：在不改显示的前提下压回增量

**现状**：`plan-6` 铺开图片后，HTML 一路变胖——`ch7` 四张 +2.15%，`ch1-2` 三十二张 +11.6%（2.90 → 3.23 MB）。
增长来自三处可分离的浪费，与显示效果无关：①`<img src="data:image/svg+xml;base64,…">` 把字节膨胀 4/3；
②SVG 里每行一个 `<text>`、每个元素重复 `font-family`/`fill`，同一段字符串（`│`、`Session`）重复几十次；
③生成器保留 `<desc>`、完整精度坐标与空白。

**动作**（每一档都单独可测、可回退，显示不变是前置判据）：

| 手段 | 量级（估） | 显示风险 |
| --- | --- | --- |
| 以 `<svg>` 直接内联替代 base64 `data:` | 该图字节 −25% | 无（省掉的是编码开销） |
| SVG 压缩：去 `<desc>`/注释、坐标取 1 位小数、合并空白 | −20…40% | 无（精度仍高于一个像素） |
| 共享属性：`font-family`/`font-size`/`fill` 提到根 `<g>` 或一条 `<style>` | 与元素数成正比 | 无 |
| 重复片段复用：同一字形运行/同一 ASCII 列片段 → `<defs>` + `<use>` | 与重复度成正比（`│` 列、表格边框） | 无 |
| `[render] html_assets = "external"`（可选开关，默认 inline） | HTML 接近无图 | 失去「单文件可离线」特性，只作选项 |

**进度**（详表与读数在 `docs/archive/v0.8/html-size/design.md` §2.6–2.10）：A 档内联 `<svg>` **否决**（PDF +39%，焊接放弃）；B 档坐标降精度**已采用**（资产 424→420 KB、HTML −1.0%、PDF −4.7%）；C 档共享属性**无收益**（属性自始在根 `<g>` 上）；D 档按行合并**不成立**（空格 0.6021 em vs CJK 1.0 em，合并即错位）；**重画是三张实测**：25.0→2.95 KB、8.9→2.49 KB、9.5→2.85 KB（HTML −1.9%、标准版 −2 页），并已工具化——`svgfigures.classify_shape()` 分 `tree/layered/flow/free`、`structural_from_text()` 直接画前三类、`diagram_assets.py --plan` 按 `B = V − (K + k·E)` 排序，现书 **31 张可重画、合计可省 197,253 B**。**因此 −40% 的原始目标在“逐字矢量化 + 内联”框架内不可达，改由重画达成（每张 1/3–1/8 体积）；剩余工作是把 `--plan` 的候选做成批次并复测三项读数。**
**验收**（已按实测改写，原定「HTML −40%」作废）：①HTML 不再随图增长——当前 3.66 MB、350 张图，较铺开前的 3.23 MB 只涨 13%，而全量 529 张时是 3.92 MB；②结构生成成为默认（`expected_body` 先试 `structural_from_text`，只有 `free` 回落逐字矢量化），单张资产 2–4 KB（逐字矢量化 6–25 KB）；③版面闸门生效——围栏 <20 行不配图，交付读数稳定在标准版 975 页 / 印刷版 949 页，三个出口校验全绿；④每张图注处于 `figure-manifest.json` 的已知状态，`--audit` 判红未知状态。**原定「HTML −40%」作废**：实测证明在「内联 + 逐字矢量化」框架内不可达（85% 资产字节是 `<text>` 标记，按行合并会因 0.6021 em vs 1.0 em 的步进差而错位），只能靠重画，而重画受版面与人力约束，不作为全体铺开的前提。
**原始验收原文**（存档，已被上面取代）：同一批图在三项读数上：HTML 字节降 ≥40%（3.23 MB → ≤1.94 MB）、
标准版与印刷版 PDF 页数与字节不变（±0.5%）、EPUB 字节不变；`verify_pdf` 的 `TEXT_LAYER`/`CJK_SPACING` 与
`verify_epub` 的 `IMAGES` 全绿；HTML 与 PDF 的渲染对照用同一页截图比对（`pdftoppm` 或 Playwright 截图，
逐像素差为 0）。每档单独提交，任一档让显示发生变化即回退该档。

**事实位**：设计与测量方案在 `docs/archive/v0.8/html-size/design.md`；渲染入口 `render/to_html.py`，
资产生成 `lib/svgfigures.py` 与 `manuscript/diagram_assets.py`。

#### `plan-42` 图片资产批量重生成：改一次生成器，全量重写

**现状**：`--svg` 以「图注 → 图片行 → 兜底标记 → 围栏」为入口，资产已存在或配对形状稍异就报「没有图片引用」，一次 360 张只成功 24 张，于是「改生成器常量后全量重生成」并不可靠。

**动作**：抽出 `owned_fence(caption)`（不依赖图片行）；新增 `--regenerate [--target]` 遍历图注写资产并汇总「写 N / 跳过 M（原因）」；写完自带 `--check` 对账；与状态机对齐跳过 `code-fence` 与 `table-figure`。

**验收**：`svgfigures` 任一常量改动后一条命令重写全部资产，`--check` 与 `--contrast` 全绿，批量 < 10 秒，跳过项带原因。

**事实位**：设计与计划在 `docs/archive/v0.8/asset-pipeline/`。

#### `plan-44` 图注动词化：把名词短语改成一句话

**现状**：`captions` 的 normal 档判出 574 条不符合图注规范——`NO_VERB` 553、`TOO_LONG` 14、`VAGUE` 4、`TOO_SHORT` 3。它们是已接受的积压（基线记录、只在增长时判红），但读者看到「RootReference 不可变对象结构」这样的名词短语，读不出这张图做了什么。

**动作**：按章推进，单章一批，把图注改成「动词 + 对象 + 关键限定」（≤35 字、不用模糊后缀）；同一章内动词分散，避免整章统一为「展示 X」（`editorial` 的同形句判据兜底）；每批复跑 `captions`、`editorial`、`comprehension` 并重记该批基线。

**验收**：各章 `NO_VERB`/`TOO_LONG` 归零；`editorial` 同形句不增；`comprehension` 图示引用率不降；每批单独提交、可单独回退。

**事实位**：规范与批次计划在 `docs/archive/v0.8/caption-style/`。

### P3 — 预期实施，有空时安排

#### `plan-43` 图的版式、线条与字体：按印刷技术书重做

**现状**：可读性底线已修（近黑文字、灰色 1.2px 框线、单一强调色、`--contrast` 门禁）；但标签仍是等宽字体、长标签截断到 46 字符、框宽固定、无换行与字重区分，与已出版技术书的插图规范仍有明显差距。

**动作**：标签改用无衬线字体栈（`DejaVu Sans` + `Droid Sans Fallback`/`Noto Sans CJK SC`，生成时用 `fc-match` 探测并回落报告）；标签按字数换行、框宽自适应、框内留白 8px、行距 1.4；父节点加粗、仅主路径用强调色；等宽字体只保留给 ASCII 派生图。

**验收**：结构图标签无衬线、不截断、最小 11pt；`--contrast` 绿；逐页位图比对显示层级可辨；矢量逐字图列对齐不变。

**事实位**：设计与计划在 `docs/plan/figure-design/`。

#### `plan-35` 减表：把表格总量压回提出时的量级

**现状**：表格 80 → 133 张、表行 651 → 1,104（与 2026-06-15 产物同口径），标准版 843 → 849 页、印刷版 738 → 831 页（+12.6%）。工具链侧的两个方向已经处理完并收口：宽表拆分完成（超版心宽度块 14 → 9、最宽代码行 2,187 → 1,189 列），列宽自适应实现后因页数 +13.7% 被否决（默认关闭）。剩下的是内容决策：表格是写进去的。

**动作**：逐章列出表格数与表行数，把「键 → 说明」型大表改两列清单或并入正文；`max_table_rows` 超限的 4 张（`ch1-2` 23 行、`ch7` 21 行两张、`ch6-1` 21 行）先处理；两处示意图（`ch6-3` 图 6-93、`ch7` 图 7-8）保持原样，它们是图不是数据表。

**验收**：表格总数与表行数各 ≤ 90 张 / ≤ 700 行，或逐章写明不减的理由；`max_table_rows` 超限表归零；标准版 ≤ 855 页、印刷版 ≤ 800 页；`structure`／`smart`／`readability` 绿。

**事实位**：设计与逐章清单在 `docs/archive/v0.8/table-volume/design.md` 与 `docs/archive/v0.8/table-volume/plan.md`；读数来自 `make.py compare --artifacts <快照>`，表格判据在 `audit/structure.py`、`audit/smart.py`，列宽策略见 `lib/_mdtable.py`（默认关）。

### P4 — 先决门槛未过，暂缓

入选标准：先决条件不在本仓或尚未具备。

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
**已落地**：阶段 1–4 判据齐（`diagrams.py` 计图片型图源、PDF 侧认矢量、EPUB 侧新增 `IMAGES` 判据——图片资源数 == 合并稿图片引用数，并且 `to_epub.py` 补了 `--resource-path`，此前 EPUB 只写引用不打包图）；阶段 5 把两张图以图片形态入书出货：HTML +1.32%、EPUB −0.11%、标准版 PDF −1 页、印刷版 0 页，PDF 与 EPUB 两个出口校验、`diagrams.py`、`figures.py` 全绿（读数见 `design.md` §6.5）。**第一批已铺开**：`ch7` 四张（图 7-5、7-8、7-11、7-75）以资产形态入书，HTML +2.15%、EPUB +0.76%、标准版 PDF −4.9 KB/850 页、印刷版 +1 页（823），`diagram_assets.py --check` 逐字节一致。**剩余**：按画法（结构重画 vs 逐字矢量化）决定后续铺开的规模上限。
**动作**：按 `docs/plan/diagram-upgrade/plan.md` 分阶段推进（门禁判据先行 → HTML → PDF → EPUB → 试点），
先挑 2 张最拥挤的流程图改为 SVG，验证三个出口与既有门禁后再决定是否铺开。**前置评估已记**：收益与代价的五个实测读数（930 个 ```text 围栏、24,727 行、599 条图注、848 页 / 6.16 MB / 上限 12 MB）与「四项读数不过就停在试点」的判据见 `docs/plan/diagram-upgrade/design.md` §6.5。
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

## 已完成

### 本版本已完成（0.7）

#### `plan-40` 门禁按职责分组：工具链的健康归工具链，书的内容归书

**问题**：40 个门禁步骤只有「build / verify / deliver / print」这一维度，`make check` 一次跑完全部；于是内容门禁在工具链 CI 与 pre-commit 里一次都不跑，只能由作者在 TUI 里按一次键——书的内容是否正确，落在了用户身上。

**动作**：`make.py` 增加 `CATEGORIES`（`toolchain` / `content` / `artifact` / `deliver` / `build`）与 `--category`；`check_architecture` 增加判据——每个步骤**必须且只能**属于一个类别；新增 `scripts/check-book.sh|ps1`（`build` 后跑 `content` 类别）与每本书自己的 CI 作业（`bookctl new` 生成 `.github/workflows/book-<书标识>-content.yml`）；TUI 的 `9` 改为「本书内容与产物」，工具链门禁交回 `scripts/check-*.sh` 与交付流程。

**验收**：`make.py check --category content|artifact|toolchain` 各自跑对应步骤；`check_architecture` 能判出「某步骤不属于任何类别」与「属于多个类别」；`scripts/check-book.sh` 一条命令跑完一本书的内容门禁；每本书有独立 CI 作业；TUI 菜单 9 只剩内容自查 / 内容门禁 / 产物判据。

**落地**：`CATEGORIES` + `steps_in()`/`category_of()` 与 `--category`（与 `--only` 取交集）；`check_architecture._category_problems()`；`scripts/check-book.sh|ps1`；`core/actions.content_check`/`artifact_check`；`core/menu` 的 quality 屏重排；`core/scaffold.write_content_workflow()`（新建书籍时生成该书的 CI 作业）；现有书籍补一份 `.github/workflows/book-<书标识>-content.yml`；工具链作业更名为 `bookwright`（`.github/workflows/bookwright.yml`）。


## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — 0.1
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — 0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — 0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — 0.4
- [`archived_plan.0.5.md`](../archive/v0.5/archived_plan.0.5.md) — 0.5
- [`archived_plan.0.6.md`](../archive/v0.6/archived_plan.0.6.md) — 0.6
