> 涵盖版本：0.9
> 归档时间：2026-12-16
# 实施与维护计划

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：在办事项的**时机档与逐项验收**——每项现状 / 动作 / 验收 / 事实位只在这里；
> 不记设计细节（看 `technical.md`），也不存问题台账（看 `review-findings.md`）。
> **编号源**：`plan-next = 64`（新增计划项取此编号，写入后更新为 +1；已用最大 plan-61，
> 递增保证唯一，归档不回收。编号与 `review-findings.md` 的 `rf-*` 是两套，互不占用）

---

## 概述

在办 5 项：P3 空、P4 5 项（**plan-4**、**plan-6**、**plan-12** 先决门槛不在本仓；**plan-43**、**plan-50** 先决门槛是「`diagram_form` 是否切 `image`」的决定，暂缓）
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
| plan-59 | 印刷版自适应：缩放读数点名触发块，块级适配先让步 | 已完成 · 整章缩放清零（只剩非章节的「前置」0.828）；总页数 976（评审接受 +14.2%）；`state/pdf-part-scale.json` 清空即删，`EMPTY_OR_ABSENT` 认这种缺席；超宽块实测 0（印刷列 640px、下限 6px），不需要硬折行或重画。`verify_pdf --print` 与 p1 绿。主题文档：`docs/archive/v0.9/print-density/` |
| plan-60 | 拆开 ch9-10：持久化引擎与锁实现各成一章 | 已完成 · `ch9-persistence-engine.md` 与 `ch10-locking-concurrency.md` 各成一章，图号 9-x／10-x 不需重排，围栏 id 前缀换成 `ch9`／`ch10`；`book.toml` 的 files／titles／numbering／coverage／packages／provenance_required 同步改名；七份基线按新文件名重记，`evidence` 的符号下限按拆后最弱的 ch9 记为 0.55。主题文档：`docs/archive/v0.9/chapter-split/` |
| plan-61 | 补 ch9 的证据洼地并恢复符号下限 | 已完成 · 9.2／9.4／9.5／9.6／9.7 各补一段带坐标的讲解：页头 `type` 位域与 `check` 的三项异或、`getPagePosition()` 的回填与 64 位页指针拼装、undo log 就是 MVStore 的 map（状态位与负 `mapId` 的提交标记）、两条保存阈值与后台线程入口、紧缩预算的忙闲两档、两份 header 的属性表与变长整数、恢复的快慢两条路。主题文档：`docs/archive/v0.9/ch9-evidence/` |
| plan-62 | 内容整改的流程与判据读物表 | 已完成 · 判正文的八条门禁在模块顶部声明 `READS`，`audit/judgement_map.py` 汇成 `technical.md` §4.5 的表并进 `make.py check`；`rewrite.py`／`wrap_lines.py`／`split_long.py` 写完打印「先跑 `scripts/check-content-edit.sh`」；`how-to-write §6.0` 与 `testplan §1.3` 写明先四问再全集。用例 `test_audit_judgement_map.py` 六条。 |
| plan-63 | 验证顺序纪律：便宜的先跑，昂贵的只跑一次 | 已完成 · `testplan.md` §1.3 的纪律 4、5：单章／单用例 → 四问 → 内容门禁全集，`make.py deliver`／`make.py print` 只在前面全绿后跑一次；改步骤表先跑 `--only architecture,script_contract` 与 `test_toolchain_contract`；台账改完跑 `plan_coverage` 校验行形状。`CLAUDE.md` 指向这一节。 |
| plan-64 | 覆盖率欠账：新增模块与四个只有 CLI 的工具 | 已完成 · 18 个低于门槛的文件全部到线：判定逻辑提成纯函数、`main()` 只留参数与打印，未登记文件过 90% 下限、已登记文件各自棘轮。事实位：`docs/archive/v0.9/coverage-debt/` |
| plan-68 | 交付记录移出 `dist/`：`artifacts.json` 归入 `state/` | 已完成 · 记录写 `state/artifacts.json`；`problems()` 只看 `delivered()`，dist 清空即无产物可判。事实位：`docs/archive/v0.9/artifact-manifest/` |
| plan-65 | 覆盖率机制：新文件门槛与分母口径 | 已完成 · `exclude_lines` 排除整段模块级 `main()` 与 `__main__` 守卫（分母 30,703 → 27,895 条语句）；`cover --only/--changed` 只收窄判定、接在推送侧（提交门禁不带分钟级量测）；基线按门禁同档重记。事实位：`docs/archive/v0.9/coverage-mechanism/` |
| plan-66 | 函数长度棘轮 | 已完成 · `audit/file_length.py` 按文件记「≥`function_length_warn` 行的函数个数」，与 `baselines/function-length.json` 比只许降，变多判红并点名两个数字；60 行仍是提醒线，读数只在 `lib/_file_length.functions_over()`。事实位：`docs/archive/v0.9/function-length/` |
| plan-67 | 章级 KPI 台账 | 已完成 · `audit/chapter_kpi.py` 一章一行列出坐标/千行、图/千行、练习数、术语首现定义率、均句，逐列标明来源，`--json` 同构；偏低只看前四列，低于该列跨章均值 50% 才标记，规则与均值随表打印。事实位：`docs/archive/v0.9/chapter-kpi/` |
| plan-69 | 基线的陈旧信号：一次看出哪几份该重记 | 已完成 · `manuscript/baselines.py --measure` 给每份记录并排一个只读信号：它早于手稿最近一次改动、还是早于它自己的门禁最近一次改动（两者都报），表下逐条点名；`--json` 带 `stale` 字段；不写盘。事实位：`docs/archive/v0.9/baseline-staleness/` |
| plan-70 | 同一事实只留一处：管理文档与手册间的复述漂移 | 已完成 · 三类事实各只剩代码那一处（档位→`check_runner.MODES`、步骤序列→`make.py` 的 `STEPS`／`GROUPS`、章末段落→书的 `[sections] per_chapter` 与 `audit/exercises.py`），其余文档只留引用；`audit/gate_trace.py` 判两半——门禁表与步骤名一一对应，以及档位→步骤集合：`MODES` 里每个档位的步骤都真的能跑（`make.py` 的步骤或 `check_runner._command` 认的步骤），testplan §1 点名的档位都存在、且给某档列出的步骤集合就是 `MODES` 给那一档的，两半都有能红的用例。档位之间不判包含：`p0` 不是 `p1` 的子集（`fast-gates` 在 `gates` 里），`quick` 是并集。事实位：`docs/archive/v0.9/doc-truth/` |
| plan-76 | 检查复用改为内容指纹与分步复用 | 已完成 · `check_record` 记录整档/步骤内容指纹并支持同输入通过步骤借用；`check_runner` 接入且保持旧记录回退；用例通过 |
| plan-78 | 推送按域分批 | 已完成 · `.githooks/pre-push` 混合推送提示可拆分域与窄档，手册补按域分批推送；用例与文档门禁通过 |
| plan-80 | 拆分 `lib/_config.py` | 已完成 · 书目发现与策略加载下沉到 `lib/_config_load.py`，`_config.py` 978→890 行；`ConfigError` 同一对象、门面 patch 点保持，配置/隔隔离/契约用例通过 |
| plan-77 | 混合变更按域组合检查档位 | 已完成 · `auto_mode` 对已知多域取各域步骤并集（代码域用 `p0`，步骤按名去重）；`staged`/单域/基础设施仍保持原判据，`run()` 接入混合计划 |
| plan-81 | 手稿长句比棘轮超限整改 | 已完成 · `split_long.py` 定点拆分 ch10/ch6-1 长句（共 5 句，只切分句标点）；ch10 23.4%→22.4%、ch6-1 19.0%→18.8%，`prose_quality --ratchet` 全章通过 |
| plan-82 | 手稿结构/style advisory 警告清理 | 已完成 · 逐条修订 appendix-a、ch10、ch6-1 的 8 条 warning（内联代码、禁用语、弱动词、重复连接词）；`structure.py` 0 warnings |
| plan-84 | 三端统一进度与日志格式 | 已完成 · 新增 `core/progress.py` 作为 CLI/Web/TUI 共用格式化层；统一「构建产物」词汇、产物序号/步数/当前步骤描述，隐藏 make 阶段头，多步骤产物合并完成；TUI 改用共享流式进度 |
| plan-83 | 内建产物与手稿全维度分析报告 | 已完成 · 新增 `audit/content_report.py`（产物/手稿/日志/发现 Markdown+JSON），`content-report` 动作接入 CLI、Web（专用路由/页面区块）与 TUI（质量屏 5 + 可滚动查看器）；用例与文档门禁通过 |

## 归档
- [`archived_plan.0.1.md`](../archive/v0.1/archived_plan.0.1.md) — 0.1
- [`archived_plan.0.2.md`](../archive/v0.2/archived_plan.0.2.md) — 0.2
- [`archived_plan.0.3.md`](../archive/v0.3/archived_plan.0.3.md) — 0.3
- [`archived_plan.0.4.md`](../archive/v0.4/archived_plan.0.4.md) — 0.4
- [`archived_plan.0.5.md`](../archive/v0.5/archived_plan.0.5.md) — 0.5
- [`archived_plan.0.6.md`](../archive/v0.6/archived_plan.0.6.md) — 0.6
- [`archived_plan.0.7.md`](../archive/v0.7/archived_plan.0.7.md) — 0.7
- [`archived_plan.0.8.md`](../archive/v0.8/archived_plan.0.8.md) — 0.8
| plan-71 | 快照管理：CLI／TUI／Web 三处都能列、建、删 | 已完成 · `core/snapshots.py` 承担全部判断（列／建手稿／建产物／成对／删除进 `.trash`／回收站的列与恢复与清空），`core/actions.py` 的动作表是唯一入口；CLI 用 `--snapshot-label`／`--force`／`--suffix`，TUI 新增「快照」屏（列、三种建法、`d` 删除、Enter 比对、`t` 回收站）与「快照回收站」屏（恢复／清空），Web 有列／建／删／恢复／清空的六条路由；`find()` 是标签→快照的唯一解析处。用例 `test_core_snapshots.py`＋`test_app_tui_snapshots.py`（19 条）＋`test_app_web.py` 的六条路由。主题文档：`docs/archive/v0.9/snapshot-ops/` |
| plan-72 | 与快照比对：选哪一份就比它承载的那一侧 | 已完成 · `core/snapshot_compare.py` 按快照的 `kind`／`holds` 选侧（手稿／产物／成对两侧），`make.py compare` 的 `--side` 只量那一侧、`--report` 定下文件（默认 `compare-<标签>.md`，重跑覆盖同一份），无一侧可比时以 2 拒绝并说明；动作表 `compare-snapshot` 带 `--snapshot-label`；TUI 快照屏每行 Enter 比对、报告进上下滚动的查看器并回报文件路径；Web `POST /api/snapshots/compare` 同页回整份报告与 `report` 路径（拒绝为 409）。用例 `test_core_snapshot_compare.py` 12 条、`test_make_commands.py` 的 compare 组 4 条、`test_app_web.py` 2 条、`test_app_tui_snapshots.py` 比对与查看器各若干。主题文档：`docs/archive/v0.9/snapshot-compare/` |
| plan-73 | 归档副本：列与删（CLI／TUI／Web） | 已完成 · `lib/_archive.py`（策略与走读，写方 `manuscript/archive.py` 共用）、`core/archives.py`（列／删／回收站恢复／清空）、`archive-*` 五个动作与 `--archive-date`、TUI「书籍管理 › 书籍归档文件管理」（`x` 删除、`t` 回收站、Enter 恢复）、`GET/POST /api/archives*`；用例 `test_core_archives.py` 覆盖清单、`.trash` 不算日期目录、移而不删、恢复冲突、清空；事实位 `docs/archive/v0.9/archive-manager/` |
| plan-74 | 补齐事实块标记：把 `--insert-markers` 摆到入口上 | 已完成 · `actions.analyze(markers=True)` 跑 `chapters.py --insert-markers`（预览，不带 `--apply`）；动作 `analyze-markers` 进 `ANALYZE_ACTIONS`；源码屏第 4 行「预览事实块标记怎么补」（`k`）→ **最终撤掉该行**：标记已一次补齐，`1-1` 的报文会点名缺标记的章，低频动作留在 CLI；手册与 `DESIGN-TUI.md` 补该行与 CLI 的 `--insert-markers --apply --block/--at`；用例覆盖动作接线与菜单行；事实位 `docs/archive/v0.9/fact-markers/` |
| plan-75 | 生成块按章可配置（白名单与落点） | 已完成 · `book.toml [chapters.generated_blocks]` 按章声明可插的生成块（附录 A/B 声明空列表，不插包表与入口表），`_config.chapter_generated_blocks()` 是这张表的唯一读入口，`ingest/factblocks.py` 的 `scope_plan()` 只放行章声明的块、`--block` 只能收窄、声明了骨架没有的块以 2 拒绝；未列出的章沿用骨架全量并在报文里说明用的是默认；`--check-markers` 对附录不再建议 `packages`/`api`；用例 `test_ingest_factblocks_whitelist.py` 覆盖白名单生效、未声明回退、附录不插、未知块名拒绝；事实位 `docs/archive/v0.9/fact-marker-whitelist/` |

### 本版本已完成（0.9）

| # | 项 | 验收 |
| --- | --- | --- |
| plan-79 | 覆盖率量测与测试步骤合并 | 已完成 · 覆盖率量测改由 `pytest-cov` 分派到 xdist worker（`-n --dist loadfile`，worker 数取 `test_workers`），会话结束合并各 worker 数据；完整快档逐文件读数与串行一致（227 个文件 0 差异），无 `pytest-cov` 时退回串行 `coverage run`；`tests` 的 junit 与只判变更文件的棘轮口径不变 |
| plan-85 | 全维度分析报告与快照比对共用维度层 | 已完成 · 内容报告读数全部来自 `lib/metrics.py`（与快照比对同一批键）：产物读页数/字体/版式/文本层/图片/链接/表格，手稿读结构/句长/图注长度带与前置动词/图片形态/坐标/密度；`metrics` 补上图注与图片形态维度，快照比对同步得到；字体字典读取下沉 `lib/pdf_fonts.py`；CLI/Web/TUI 与 Agent 的 `--json` 读同一份结构；设计与动作见 `docs/archive/v0.9/report-dimensions/` |
| plan-86 | 台账已完成行按完成先后追加到表尾 | 已完成 · `audit/plan_coverage.py` 新增 `completed_ids`／`append_only_problems`／`committed_text`／`ledger_order_problems`，以 `HEAD` 为基准比对「已完成」/「已修复」表行序：旧行只许移除或保持相对顺序、新行只许尾部追加，重排与中插判红；夹具环境或 git 不可用跳过；`plan.md`、`review-findings.md`、`CLAUDE.md` 写明追加规则，`testplan.md`、`technical.md`、`scripts-and-reference.md` 同步判据；`test_audit_plan_coverage.py` 新增 `LedgerOrderTest` 九条。 |

### 本版本已完成（0.9）

| # | 项 | 验收 |
| --- | --- | --- |

本版本更早的已完成条目见 [`archived_plan.0.9.md`](../archive/v0.9/archived_plan.0.9.md)。

