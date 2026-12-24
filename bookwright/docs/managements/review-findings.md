# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 473`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-472，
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

待处理 1 项（H1 0 项、H2 1 项）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-472 | 单章内容仍有生成/模板缺陷：§3.2.3 承诺的「表前说明列出条数与未列条数」未落地；图-正文坐标错位、图 3-1 信息增量不足；模板残句与引用残留、同一模板句重复、延伸思考题重复；`TxStats`/`check` 以赋值清单代替解释；`managed` 字段赋值出处未说明 | 生成器/模板/门禁层修复：计数披露与表行同步、图与正文坐标同源、图 3-1 增加信息增量、模板句与残句去重、延伸题去重、类型/方法解释以证据替代清单、字段归因闭环；补回归与负向门禁；由 `plan-135`/`plan-142` 承接 | `data/tmp/plan148-recheck7/reviews/reviewer-{1,2,3}.md`、`packet.md` | 进行中 |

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
| rf-458 | `figurequality` 未计入分层图入向/章外/内部分组方框与 `──入向──▶` 边，重建含入向/章外依赖章节触发 `diagram-count-mismatch` 与 `diagram-edge-unanchored` | 只统计源码包角色方框、放行入向边或补坐标，补 `architecture_figure→diagram_block_violations` 回归 | `lib/figurequality.py`、`ingest/narrative_figures.py` | 已修复（分层图计数与入向边豁免，回归通过） |
| rf-461 | `book_consistency` 报 `unit-public-count`：正文公开入口计数与 inventory 口径不一致（`batch` 58 vs 0、`BenchResults` 32 vs 4） | 修正 `lib/book_claims.py` 实体归属与公开入口计数匹配（词边界/最近单元名/坐标所属），补真实正文回归 | 重建 `ch-1/ch-6` 的 `book_consistency` 输出 | 已修复（最近单元/分句归因，重建 0 违例） |
| rf-462 | `book_quality` 报机制覆盖与深度低于阈值、`table_rows` 超标 | 对齐机制事实注入并保留状态/条件/失败事实，控制表格行数，补重建回归 | `book_quality --json`、`audit/quality_defects.py` | 已修复（机制覆盖/深度与表格行数门禁通过） |
| rf-463 | `cross_section_template_lines` 25 处，模板/摘录引导句重复；标题计数与小节编号不一致 | 跨节模板与摘录 lead 去重，统一标题计数与小节编号，门禁回归锁定 | `book_quality`、`audit/quality_defects.py` | 已修复（去重与编号回归通过） |
| rf-464 | `style_rules` 报 3 处超长段落（`ch-1` 3212 字、`ch-2` 1442 字、`ch-3` 1069 字） | 生成/规范化阶段按句号边界拆分超长段落并补回归 | `audit/style_rules.py` | 已修复（分句拆分与 `style_rules` 通过） |
| rf-465 | 摘录标签与坐标错位、模板事实/提示不实（「14 个示例/12 个方法体」「Commit 实现摘录见 Page/DeleteBucket」）、`txid` 调用路径前提不实、机制表与长行重复 | 修摘录标签坐标与计数模板、清理重复长提示和错误前提、统一机制表/路径计数口径 | `data/tmp/plan148-recheck/reviews/`、`packet.md` | 已修复（回归测试通过） |
| rf-466 | §3.4 设计取舍缺实质内容；事务生命周期、崩溃安全、锁语义、不变量动机未解释；机制叙事多为步骤清单 | 补生命周期/取舍/失败恢复动机与去重叙事，补对应回归 | `data/tmp/plan148-recheck/` | 已修复（动机与叙事回归通过） |
| rf-467 | §3.4 取舍复述前文；图 3-1/3-2 信息重复且图 3-2 单边与调用条数矛盾；同一不变量/类型规模句重复 6–8 次；内部行话外泄；失败入口漏 `_assert`；分支数口径不一致；局部坐标错位 | 取舍证据化、图去重、去重重复句与行话、统一失败入口/分支/坐标口径，补正负回归并固化门禁 | `data/tmp/plan148-recheck2/` | 已修复（门禁覆盖） |
| rf-469 | Commit 阶段名与计数冲突（8 步 vs 10 阶段、条件调用混入主干）、`txid` 零内容却列核心单元、指针数与表行不符、`Tx.Check` 注释与实现矛盾被照抄、职责句重复 17 处、事实分类错误、事实句截断无省略标记、术语表缺 `pgid`、模板口径冲突、跨章索引漏 `cmd/bolt` | 阶段计数单一来源、主干与条件调用分离、零内容单元降级、指针与表行同步、事实分类器修正、截断补省略标记、模板句去重与术语/索引补齐 | `data/tmp/plan148-recheck5/` | 已修复（门禁通过） |
| rf-470 | 检查器/生成器契约缺生成前校验（阶段/条件/分类/截断/模板句/术语索引一致性），同类低级错误只能靠盲评发现 | 把缺陷固化为生成前校验与负向样本，接入 `chapter_defects`/`book_quality`/`chapters` 写前路径 | `lib/chapter_defects.py`、`audit/book_quality.py` | 已修复 |
| rf-471 | 公开入口仅坐标无语义；`managed`/rwlock/mmaplock/`tx.pages`/`Tx.page` 读路径未展开；取舍搬运注释原文；实参求值误标主干/清理；注释坐标行与声明行错位；跨章 3 跳不可核对 | 公开入口表补职责/用途列与源码摘要、受管/锁/脏页缓存读路径语义、取舍结论+理由、实参求值/主干标签、注释行坐标与路径表中间跳调用点 | `data/tmp/plan148-recheck6/` | 已修复（重建后 book_quality/book_consistency/content_depth/claims/style_rules 全绿） |
| rf-468 | 缺生成器输出级不变量检查（模板/内部行话、跨节重复、图示与计数一致、失败入口并列、取舍存在性）与生成前校验 | `chapter_defects` 增补字段计数/未闭合引文/分支节选分母/图-表标签冲突检查并接入 `book_quality` 与 `chapters` 写前路径，负向样例覆盖 | `lib/chapter_defects.py` | 已修复（`GeneratedDefectContractNegativeTest`、`GeneratedDefectsPrewriteTest`） |
| rf-452 | 机制正文以清单/表项为主，未解释双 meta 校验与交替写、inline bucket、页字节布局、split/rebalance、`freelist.release` 生命周期与 rwlock/mmap 并发一致性；机制深度门禁只验入口名+动作词 | 机制深度门禁改按具体状态变化/分支/算法步骤与关键机制覆盖校验，生成器补机制正文与证据 | 机制深度门禁、`audit/book_quality.py` | 已修复（`test_lib_write_checks`、重建 `book_quality` 通过） |
| rf-453 | 图示边归属/源码坐标/API 签名/计数不一致：`Stats→DB`、`Tx→TxStats` 错调用者，声明点与调用点混用，`Open` 参数写成 `DB/error`，路径/公开入口多口径，索引漏 `Tx.Stats/Tx.Writable/Tx.WriteTo` | 统一边归属与调用点/声明点口径，按单一事实源生成路径/入口计数，补索引/术语完整性与生成器测试 | `api_surface`、`audit/source_refs.py` | 已修复（路径表中间跳调用点、公开入口职责列，`book_consistency` 通过） |
| rf-455 | 单章运行已达标（零未解决拒收、12/12 门禁、零作用域泄漏、完整评审包）；mechanism 315 字节根因是书默认 220 字符上限覆盖内置 1600 | 失败特征化、契约上限优先级、任务 facts 内坐标误拒、必含事实提示词前缀、有界修复与长文截断统一落地 | `docs/plan/contract-closure/README.md`、`data/tmp/plan147-slice6/` | 已修复（`test_lib_llm_contract`、`test_core_longform_rounds`） |
| rf-456 | 单章成本 0.986 元未按同配置/同计价口径证明 ≤整书 1/4；付费前预算/停止边界未强制 | `audit/cost_audit.py` 同配置对比与 `controlled_run` 付费前强制预算上限，`plan-149` 验收绑定写入文档 | `data/tmp/plan144-controlled-ch3-r3/report.json` | 已修复（`test_audit_cost_audit`） |
| rf-457 | 验收口径漂移风险：离线 replay/12 门禁/低基线可被误当作完成 | `controlled_run` 集中五项 `acceptance` 并以退出码 1 拒绝，`plan-148` 验收绑定 ≥80 与无维度 <2 | `core/controlled_run.py`、`docs/managements/plan.md` | 已修复（`test_core_controlled_run`） |
| rf-454 | 可读性/样板问题：固定 14 节、重复附录表与模板问句、机器拼接碎句/截断引文、单包空壳图、术语表只有坐标无定义、章末小结与章节主题脱节 | 去重与按章事实生成、术语表补定义、模板/空壳图/截断句门禁收口 | 术语职责/分层图标题/提示词模板测试 | 已修复（`test_ingest_back_glossary`、`GeneratedDefectContractNegativeTest`，重建内容门禁全绿） |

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
