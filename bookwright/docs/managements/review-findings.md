# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 458`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-457，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有
一部分落地，余下仍开放）、`已修复`（当前版本，已修复的行可随时迁入当前版本目录）、`归档`（`docs/archive/`
下的历史台账）。已修复的行**随时**可迁入当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时再把剩下的
整段快照一并迁出。`已修复` 表按修复先后**追加到表尾**，不重排、不在表中间插行——行序就是修复时间的记录，归档按原序搬移。
不写「已解决」「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。

---

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档。

待处理 6 项（H1 0 项、H2 6 项）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-452 | 核心机制仍以清单/表项为主，未解释双 meta 校验与交替写、inline bucket、页字节布局、split/rebalance、freelist.release 生命周期与 rwlock/mmap 并发一致性；现有机制深度门禁只验证入口名+动作词，判不出解释深度不足 | 机制深度门禁按实际状态变化/分支/算法步骤与关键机制覆盖校验，生成器补机制正文与证据；补回归与真实响应夹具；由 `plan-142/146/148` 承接 | 机制深度门禁只验证入口名+动作词；机制正文/证据覆盖不足 | 进行中 |
| rf-453 | 多处图示边归属/源码坐标/API 签名/计数不一致：`Stats→DB`、`Tx→TxStats` 错调用者，`batch.run`/`Tx.forEachPage`/`DB.page` 等坐标混用声明点与调用点，`Open` 参数写成 `DB/error`，路径/公开入口多口径数字不一致，索引漏 `Tx.Stats/Tx.Writable/Tx.WriteTo` 等 | 统一边归属与调用点/声明点口径，按单一事实源生成路径/入口计数，补索引/术语完整性与生成器测试；由 `plan-148/135` 复核 | 坐标/计数口径与索引完整性待收口；Go 参数解析、调用点边归属、`api_surface` 私有导出方法与索引截断有单测覆盖 | 进行中 |
| rf-455 | 真实单章运行仍有 5 份草稿被契约拒收（必含事实缺失为主，且 plan-147 复跑出现 1 条不在 facts 的引用）；mechanism 315 字节实为书默认 220 字符上限覆盖内置 1600 导致的裁剪 | `plan-145` 已冻结失败分类与夹具并补 LLM 元数据记录；`plan-146` 已修任务 facts 内坐标误拒、契约上限优先级与必含事实提示词前缀；`plan-147` 单章复跑仍未达零拒收，已停止待下一轮离线修复 | `data/tmp/plan147-slice2/report.json`（15 次调用、1.281 元、12/12、4 拒收：必含事实缺失与 section 数字越界）、`docs/plan/contract-closure/README.md`、回归测试 | 进行中 |
| rf-456 | 单章成本 0.986 元，尚未按同架构/同配置/同计价口径证明 ≤整书 1/4；付费前预算/停止边界未强制 | 已加 `audit/cost_audit.py` 同配置对比与 `controlled_run` 付费前强制预算上限；`plan-149` 仍需按同口径验收 ≤1/4 与账目可复算 | `data/tmp/plan144-controlled-ch3-r3/report.json`；`plan-144/149` | 进行中 |
| rf-457 | 验收口径漂移风险：离线 replay/12 门禁/低基线可被误当作完成；`plan-148` 若仅要求高于 64.2 基线仍未绑定整书 ≥80 | `controlled_run` 报告已记录并强制 `acceptance`（零拒收/12 门禁/零作用域泄漏/完整评审包/零拒绝），任一失败即退出 1；`plan-148` 验收已绑定 ≥80 与无维度<2；`plan-149/128` 仅在全部通过后放行 | `src/python/core/controlled_run.py`、`src/test/test_core_controlled_run.py`、`docs/managements/plan.md` | 进行中 |
| rf-454 | 可读性/样板问题：固定 14 节、重复附录表与模板问句、机器拼接碎句/截断引文、单包空壳图、术语表只有坐标无定义、章末小结与章节主题脱节 | 去重与按章事实生成、术语表补定义、模板/空壳图/截断句门禁收口；生成器与模板层修复并补测试；离线复核并纳入 `plan-148` 复评 | 术语职责回退、单包分层图标题/核心类型详情与提示词模板约束有测试覆盖；内容深度门禁已排除 `的 page`/方法列举误报，其余可读性/样板缺陷待收口 | 进行中 |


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
| `src/python/ingest/chapter_body.py` 991 行 | 占比 95%（已拆出 `chapter_body_tail.py`），正文的九组小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）留在 `ingest/chapters.py`。拆分方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线；句式规则按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。剩余方向是句切分 |
| `src/python/audit/review_packet.py` 668 行 | 占比 67%，单章评审包输入快照（术语表、被引用章节、书级地图、源码坐标与清单）与通用门禁复核包共用一份文件。拆分方向：把单章评审包的收集与渲染拆到独立模块，文件内只留通用门禁复核包与 CLI 入口 |
| `src/python/lib/_config.py` 920 行 | 占比 91%；书目发现与策略加载已拆到 `lib/_config_load.py`，余下为 `Config` 本体、活动书门面与转发 |

## 已修复

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
本版本的已修复条目已归档：见 [`archived_review-findings.0.9.md`](../archive/v0.9/archived_review-findings.0.9.md)。

## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.10.md`](../archive/v0.10/archived_review-findings.0.10.md) — 0.10
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
- [`archived_review-findings.0.7.md`](../archive/v0.7/archived_review-findings.0.7.md) — 0.7
- [`archived_review-findings.0.8.md`](../archive/v0.8/archived_review-findings.0.8.md) — 0.8
- [`archived_review-findings.0.9.md`](../archive/v0.9/archived_review-findings.0.9.md) — 0.9
- [`archived_review-findings.0.9.md`](../archive/v0.9/archived_review-findings.0.9.md) — 0.9