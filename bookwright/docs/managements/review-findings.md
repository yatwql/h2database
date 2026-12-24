# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 472`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-471，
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

待处理 8 项（H1 0 项、H2 8 项）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |







| rf-471 | 复评 v6（71.6/77.9/67.4，均值 72.3）暴露：18/20 公开入口仅有坐标无语义；`managed`/读写事务 rwlock/mmaplock/`tx.pages`/`Tx.page` 读路径语义未展开；经典取舍多为源码注释原文搬运；事实表把实参求值标为主干/清理；注释坐标行与实际声明行错位（如 rebalance 156 vs 154）；跨章 3 跳不可在包内核对 | 丰富公开入口与生命周期语义叙述、取舍结论化（非搬运注释）、统一实参/主干/清理分类与声明坐标、补跨章路径证据窗口或标注口径；生成器/模板/门禁修复并补回归；由 `plan-135`/`plan-142` 承接 | `data/tmp/plan148-recheck6/reviews/reviewer-{1,2,3}.md`、`packet.md` | 进行中 |



| rf-468 | 检查器与生成器互相应付：低级重复/错误前提/行话/口径漂移每次只能靠盲评发现；缺少生成器输出级不变量检查（模板/内部行话、跨节重复、图示与计数一致、失败入口并列、文档“why/取舍”存在性）和生成前校验，导致反复在实测环节暴露 | 新增生成器/门禁共同契约的生成前静态检查与负面样例（内部行话、模板句、重复计数、图边矛盾、缺设计取舍），并纳入 `plan-135`/`plan-142` 验收；任何新模板/生成句须通过对应检查器 | 复评过程反复发现同类缺陷；`book_quality`/`claims`/`content_depth` 现行门禁 | 进行中 |


| rf-452 | 核心机制仍以清单/表项为主，未解释双 meta 校验与交替写、inline bucket、页字节布局、split/rebalance、freelist.release 生命周期与 rwlock/mmap 并发一致性；现有机制深度门禁只验证入口名+动作词，判不出解释深度不足 | 机制深度门禁按实际状态变化/分支/算法步骤与关键机制覆盖校验，生成器补机制正文与证据；补回归与真实响应夹具；由 `plan-142/146/148` 承接 | 机制深度门禁只验证入口名+动作词；机制正文/证据覆盖不足 | 进行中 |
| rf-453 | 多处图示边归属/源码坐标/API 签名/计数不一致：`Stats→DB`、`Tx→TxStats` 错调用者，`batch.run`/`Tx.forEachPage`/`DB.page` 等坐标混用声明点与调用点，`Open` 参数写成 `DB/error`，路径/公开入口多口径数字不一致，索引漏 `Tx.Stats/Tx.Writable/Tx.WriteTo` 等 | 统一边归属与调用点/声明点口径，按单一事实源生成路径/入口计数，补索引/术语完整性与生成器测试；由 `plan-148/135` 复核 | 坐标/计数口径与索引完整性待收口；Go 参数解析、调用点边归属、`api_surface` 私有导出方法与索引截断有单测覆盖 | 进行中 |
| rf-455 | 单章运行已达标：slice6 零未解决拒收、12/12 门禁、零作用域泄漏、完整评审包（21 次调用、1.139 元）；mechanism 315 字节根因已修复（书默认 220 字符上限覆盖内置 1600） | `plan-145` 已冻结失败分类与夹具并补 LLM 元数据记录；`plan-146/150` 已修任务 facts 内坐标误拒、契约上限优先级、必含事实提示词前缀、有界修复与长文截断（max_chars=4000）；`plan-147` 单章复跑仍未达零拒收，已停止待下一轮离线修复 | `data/tmp/plan147-slice2/report.json`（15 次调用、1.281 元、12/12、4 拒收：必含事实缺失与 section 数字越界）、`docs/plan/contract-closure/README.md`、回归测试 | 进行中 |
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
| `src/python/ingest/chapter_body.py` 991 行 | 占比 99%（已拆出 `chapter_body_tail.py`），正文的九组小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）留在 `ingest/chapters.py`。拆分方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线；句式规则按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。剩余方向是句切分 |
| `src/python/audit/review_packet.py` 668 行 | 占比 67%，单章评审包输入快照（术语表、被引用章节、书级地图、源码坐标与清单）与通用门禁复核包共用一份文件。拆分方向：把单章评审包的收集与渲染拆到独立模块，文件内只留通用门禁复核包与 CLI 入口 |
| `src/python/lib/_config.py` 920 行 | 占比 91%；书目发现与策略加载已拆到 `lib/_config_load.py`，余下为 `Config` 本体、活动书门面与转发 |

## 已修复

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-458 | `figurequality` 未计入分层图新增的入向/章外/内部分组方框（`┌`）与 `──入向──▶` 边，重建含入向/章外依赖章节会触发 `diagram-count-mismatch` 与 `diagram-edge-unanchored`，使 `book_consistency` 内容门禁报红 | `figurequality` 只统计源码包角色方框、放行 `──入向──▶` 或为入向边补坐标；补 `architecture_figure`→`diagram_block_violations` 回归测试 | 复评 P1；`src/python/lib/figurequality.py:578-634`、`src/python/ingest/narrative_figures.py:51-114` | 已修复（`figurequality` 分层图计数/`──入向──▶` 豁免与 `architecture_figure→diagram_block_violations` 回归通过）；证据：`figurequality` 分层图计数/`──入向──▶` 豁免与 `architecture_figure→diagram_block_violations` 回归通过 |
| rf-461 | 重建 boltdb 后 `book_consistency` 报 `unit-public-count`：`batch` 正文 58 != inventory 0、`BenchResults` 32 != 4；正文公开入口归属/正则误判，导致内容门禁失败 | 修正 `lib/book_claims.py` 实体归属与公开入口计数匹配（词边界/最近单元名/坐标所属），补真实正文回归；由 `plan-135`/`plan-142` 承接 | 重建 `ch-1/ch-6` 后的 `book_consistency` JSON | 已修复（`book_claims` 公开入口最近单元/分句归因与 `book_consistency` 重建 0 违例）；证据：`book_claims` 公开入口最近单元/分句归因与 `book_consistency` 重建 0 违例 |
| rf-462 | 重建 boltdb 后 `book_quality` 报机制覆盖与深度下降：`mechanism_keyword_coverage 66.7% < 80%`、`mechanism_depth 20% < 80%`；`table_rows max 29` 超标；需查生成事实/表格与门禁口径，避免模板或截断导致 | 对齐机制事实注入与文档生成，保留完整状态/条件/失败事实；表格行数按实际控制；补重建回归；由 `plan-142`/`plan-135` 承接 | `book_quality --json` on rebuilt chapters | 已修复（机制深度/覆盖事实注入恢复、表格行数控制与 `book_quality` 重建通过）；证据：机制深度/覆盖事实注入恢复、表格行数控制与 `book_quality` 重建通过 |
| rf-463 | 重建 boltdb 后 `book_quality` 报 `cross_section_template_lines 25 处`，生成器仍重复模板/摘录引导句；另 `table_heading_count`/`subsection_numbering` 等在单章重建时出现 | 去重模板生成并以门禁回归锁定；统一标题计数与小节编号；由 `plan-135` 承接 | `book_quality --json`、`audit/quality_defects.py` | 已修复（跨节模板去重、摘录 lead 去重、标题/编号与 `quality_defects` 回归通过）；证据：跨节模板去重、摘录 lead 去重、标题/编号与 `quality_defects` 回归通过 |
| rf-464 | 重建 boltdb 后 `style_rules` 报 3 处超长段落：`ch-1` 3212 字、`ch-2` 1442 字、`ch-3` 1069 字；生成器未按段长限制拆分 | 在生成/规范化阶段按句号边界拆分超长段落，补回归；由 `plan-135` 承接 | `style_rules.py` 输出 | 已修复（`_prose_dedupe` 分句超长段落拆分与 `style_rules` 通过）；证据：`_prose_dedupe` 分句超长段落拆分与 `style_rules` 通过 |
| rf-465 | 复评 63.2/57.9/64.2（均值 61.8，低于 ≥80）暴露生成/模板缺陷：摘录标签与坐标错位（`packet:237/305` 标 `tx.go:24/627` 实为其他区块）、「Commit 实现摘录见 Page/DeleteBucket」「14 个示例/12 个方法体」等模板事实/提示不实、`txid` 调用路径前提不实、机制表/长行重复与可读性偏低 | 以生成器/模板/门禁回归修摘录标签坐标与计数模板、清理重复长提示和错误前提、统一机制表/路径计数口径与病句；补 `plan-142/135` 回归；由 `plan-135`/`plan-142` 承接 | `data/tmp/plan148-recheck/reviews/reviewer-{1,2,3}.md`、`packet.md` | 已修复（摘录标签/坐标、路径/任务计数与模板事实修复及回归测试通过）；证据：摘录标签/坐标、路径/任务计数与模板事实修复及回归测试通过 |
| rf-466 | 复评暴露规划/叙事缺口：§3.4 设计取舍全节缺实质内容、事务生命周期与崩溃安全/锁语义/不变量动机未解释、机制叙事多为步骤清单与计数复述，可读性维度 2 分 | 在 `plan-142` 事实层与 `plan-135` 生成器层补生命周期/取舍/失败恢复动机与去重叙事，补对应回归与复评；由 `plan-142`/`plan-135` 承接 | `data/tmp/plan148-recheck/reviews/` | 已修复（§3.4 取舍/生命周期/失败恢复动机与去重叙事已补并回归）；证据：§3.4 取舍/生命周期/失败恢复动机与去重叙事已补并回归 |
| rf-467 | 复评 仍见低级生成缺陷：§3.4 经典设计取舍仅复述前文（未用 tx.go:174-175/245/312-335/480-482 等源码设计理由）、图 3-1 与图 3-2 信息重复且图 3-2 单边与“调用关联 2/1 条”矛盾、同一不变量/类型规模句重复 6–8 次、内部行话外泄（“候选单元表同源/下表按 20 行封顶/覆盖矩阵按索引核对”）、失败入口仅 panic 漏 `_assert`、分支数口径不一致、局部坐标 146/148/239 错位 | 在生成器/模板层补设计取舍证据与图去重、去重重复句/内部行话、统一失败入口/分支/坐标口径；补正负回归并在 `book_quality`/`claims`/`content_checks` 门禁固化；由 `plan-135`/`plan-142` 承接 | `data/tmp/plan148-recheck2/reviews/reviewer-{1,2,3}.md`、`packet.md` | 已修复（取舍证据化、图去重、重复句/行话清理、失败入口与坐标口径修复并门禁覆盖）；证据：取舍证据化、图去重、重复句/行话清理、失败入口与坐标口径修复并门禁覆盖 |
| rf-469 | 复评 暴露：Commit 阶段名与计数冲突（8 步 vs 10 阶段、条件调用混入主干序列）、`txid` 零内容却列核心单元、§3.2.3 指针数与 §3.8.5 表 20 行不符、`Tx.Check` 注释与实现矛盾被照抄、职责见 §3.1 重复 17 处、事实表把类型/运算符标为调用/条件、事实句截断无省略标记、术语表缺 `pgid`、23 文件模板口径冲突、跨章索引漏 `cmd/bolt` | 生成器/模板/门禁系统修：阶段计数从单一来源、主干与条件调用分离、零内容单元降级/不列核心、指针计数与表行同步、事实分类器修正、截断补省略标记、模板句去重与术语/索引补齐；补回归与负向门禁；由 `plan-135`/`plan-142` 承接 | `data/tmp/plan148-recheck5/reviews/reviewer-{1,2,3}.md`、`packet.md` | 已修复（阶段/条件分类、txid 降级、指针/表计数、事实分类、截断标记、术语索引修复与门禁通过）；证据：阶段/条件分类、txid 降级、指针/表计数、事实分类、截断标记、术语索引修复与门禁通过 |
| rf-470 | 同一根因：检查器/生成器契约仍缺生成前校验（阶段/条件/分类/截断/模板句/术语索引一致性），导致同类低级错误只能靠盲评发现 | 把复评缺陷固化为生成前校验与负向样本，纳入 `plan-135`/`plan-142` 门禁；新模板/生成句必须通过同一检查器 | 复评缺陷清单；`lib/chapter_defects.py`、`audit/book_quality.py` | 已修复（生成前契约校验与负向样本接入 `chapter_defects`/`book_quality`/`chapters` 写前路径）；证据：生成前契约校验与负向样本接入 `chapter_defects`/`book_quality`/`chapters` 写前路径 |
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