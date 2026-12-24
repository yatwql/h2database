# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 475`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-474，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有
一部分落地，余下仍开放）、`已修复`（当前版本，已修复的行可随时迁入当前版本目录）、`归档`（`docs/archive/`
下的历史台账）。已修复的行**随时**可迁入当前版本的归档目录，发布时再把剩下的
整段快照一并迁出。`已修复` 表按修复先后**追加到表尾**，不重排、不在表中间插行——行序就是修复时间的记录，归档按原序搬移。
不写「已解决」「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。

---

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档。

待处理 3 项（H1 0 项、H2 3 项）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-472 | 单章内容仍有生成/模板缺陷：§3.2.3 承诺的「表前说明列出条数与未列条数」未落地；图-正文坐标错位、图 3-1 信息增量不足；模板残句与引用残留、同一模板句重复、延伸思考题重复；`TxStats`/`check` 以赋值清单代替解释；`managed` 字段赋值出处未说明 | 生成器/模板/门禁层修复：计数披露与表行同步、图与正文坐标同源、图 3-1 增加信息增量、模板句与残句去重、延伸题去重、类型/方法解释以证据替代清单、字段归因闭环；补回归与负向门禁；由 `plan-135`/`plan-142` 承接 | `data/tmp/plan148-recheck7/reviews/reviewer-{1,2,3}.md`、`packet.md` | 进行中 |
| rf-474 | recheck10 复评 73.7 未达 ≥80（recheck14 复评 57.9/63.2，缺陷集合一致；已修 longform 标记剥离与句中截断、取舍注释依据注入、行数口径声明，仍开重复/取舍/选样/占位）：读者视图残留 `<!-- /longform:* -->` 标记且 §3.2.1 一句在 token 中途截断（`book_consistency` 未拦）；Commit 主干四节重复复述、同组计数原样重复；导读承诺并发约束未交付；源码注释级经典取舍（freelist 上界分配、双 meta 页、`managed` 闭环）未解释；深读选样错配；行数口径 573 对 686 未声明；生成器内部措辞泄漏；§3.5.2 标签无图例、`同簇入口`计数与落点不吻合 | 生成器/读者视图层修复：剥离 longform 标记、长段裁剪改整句边界；补“读者视图不得含 `<!-- /longform:`”门禁与截断负向用例；主干去重与计数合并；补取舍解释与行数口径声明；深读选样按机制代表；补回归与负向门禁；由 `plan-135`/`plan-142` 承接，修后复评 | `data/tmp/plan148-recheck10/reviews/reviewer-{1,2}.md`、`scores.md`、`review-packet.md` | 进行中 |

### H3 — 持续监控：兼容残留

> 空表 = 没有兼容残留。判据与口径只在 `technical.md` §3.1：**旧产物能让当前行为不正确**才算，
> 「旧文件还能读」不算。复查时按旧配置项／配置文件／数据文件／数据结构／缓存结构／内部 API 逐类比对。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### 登记 — 文件膨胀（不阻塞，只留拆分方向）

预算以 `style.json [limits]` 为准（`file_length.py` 的 `budgets()`），四档均须在配置里显式声明；
`file_length.py` 判红并校验本表行数与实测一致。下表登记贴预算、需要预留拆分方向的存量文件：

| 文件 | 现状与拆分方向 |
| --- | --- |
| `src/python/manuscript/diagram_assets.py` 893 行 | 占比 89%，围栏定位与锚回（`owned_fence`/`gaps`/`normalise`）、SVG 与 ascii 两种写法的装配（`write_asset`/`render_*`）、CLI 与批处理编排挤在一处。拆分方向：把「动作分发与批处理」留在原文件，把「写 asset 的两种形态」拆出去；`DRAWN_ELEMENTS` 的空图判据与两种形态一起走 |
| `src/python/ingest/chapter_body.py` 991 行 | 占比 99%（已拆出 `chapter_body_tail.py`），正文的九组小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）留在 `ingest/chapters.py`。拆分方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线；句式规则按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。剩余方向是句切分 |
| `src/python/audit/review_packet.py` 668 行 | 占比 67%，单章评审包输入快照（术语表、被引用章节、书级地图、源码坐标与清单）与通用门禁复核包共用一份文件。拆分方向：把单章评审包的收集与渲染拆到独立模块，文件内只留通用门禁复核包与 CLI 入口 |
| `src/python/lib/_config.py` 920 行 | 占比 91%；书目发现与策略加载已拆到 `lib/_config_load.py`，余下为 `Config` 本体、活动书门面与转发 |

## 已修复

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-473 | 单章重建出两处缺陷：正文把 `_assert(!tx.managed` 的 `!` 当句末切句，一句被拆成两段（`book_consistency` 报括号不成对）；review 回稿不是 findings 数组时整次评审记错且无补救 | 拉丁句末 `. ! ?` 只在后接空白或文末时切句；评审回稿形状不可读时按同上下文有界重问一次并记账（`repair_of`）；补回归 | `data/tmp/plan148-recheck10/report.json`（12/12 门禁、零拒收草稿）、`src/test/test_lib_mdutil.py`、`src/test/test_core_review_paragraph.py` | 已修复（重跑验证） |


## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
- [`archived_review-findings.0.7.md`](../archive/v0.7/archived_review-findings.0.7.md) — 0.7
- [`archived_review-findings.0.8.md`](../archive/v0.8/archived_review-findings.0.8.md) — 0.8
- [`archived_review-findings.0.9.md`](../archive/v0.9/archived_review-findings.0.9.md) — 0.9
- [`archived_review-findings.0.10.md`](../archive/v0.10/archived_review-findings.0.10.md) — 0.10
