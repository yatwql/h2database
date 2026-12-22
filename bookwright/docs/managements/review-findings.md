# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 455`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-454，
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

待处理 3 项（H1 0 项、H2 3 项）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-452 | 双盲评审（63.2/65.3）指出核心机制仍以清单/表项为主，未解释双 meta 校验与交替写、inline bucket、页字节布局、split/rebalance、freelist.release 生命周期与 rwlock/mmap 并发一致性；现有机制深度门禁只验证入口名+动作词，未能判出解释深度不足 | 机制深度门禁按实际状态变化/分支/算法步骤与关键机制覆盖校验，生成器补机制正文与证据；补回归、离线回放验证；与 `plan-135` 同批 | `data/tmp/plan141-final-blind/reviews/reviewer-{1,2}.md`、`data/tmp/benchmarks/plan141-final-llm-r2.json`；两位评审在覆盖/深度维度均为 3 | 待处理 |
| rf-453 | 双盲评审指出多处图示边归属/源码坐标/API 签名/计数不一致：`Stats→DB`、`Tx→TxStats` 错调用者，`batch.run`/`Tx.forEachPage`/`DB.page` 等坐标混用声明点与调用点，`Open` 参数写成 `DB/error`，路径/公开入口多口径数字不一致，索引漏 `Tx.Stats/Tx.Writable/Tx.WriteTo` 等 | 统一边归属与调用点/声明点口径，按单一事实源生成路径/入口计数，补索引/术语完整性与生成器测试；单独回放复核 | 两位评审报告（P1 #3/#4、缺陷 2/4）及 `books/boltdb-source-code-analysis/manuscript/` 样例 | 待处理 |
| rf-454 | 双盲评审指出可读性/样板问题：固定 14 节、重复附录表与模板问句、机器拼接碎句/截断引文、单包空壳图、术语表只有坐标无定义、章末小结与章节主题脱节（可读性 3/2 分） | 去重与按章事实生成、术语表补定义、模板/空壳图/截断句门禁收口；生成器与模板层修复并补测试；离线复核后再盲评 | 两位评审报告（P1/P2 #5、缺陷 1/5）及 `books/boltdb-source-code-analysis/manuscript/` | 待处理 |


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
| `src/python/ingest/chapter_body.py` 948 行 | 占比 95%（已拆出 `chapter_body_tail.py`），正文的九组小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）留在 `ingest/chapters.py`。拆分方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线；句式规则按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。剩余方向是句切分 |
| `src/python/lib/_config.py` 920 行 | 占比 91%；书目发现与策略加载已拆到 `lib/_config_load.py`，余下为 `Config` 本体、活动书门面与转发 |

## 已修复

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-435 | 手稿跨节计数/坐标/未证实断言/空图与截断句不一致 | 统一计数与依赖口径、按类型解析坐标、清理不实小结，空图/重复图/截断句判红 | `audit/book_consistency.py`、`ingest/languages/_base.py`、`ingest/{narrative_plan,narrative_figures}.py`、`lib/_llm_contract.py`；确定性 BoltDB 基准 `book_score` 100、覆盖 100%、门禁全过 | 已修复 |
| rf-436 | 源码摘要括号内缩写点被当句末，截断留下未闭合括号 | `first_sentence()` 识别括号深度，补 `(vs.` 单测 | `ingest/languages/_base.py`、`lib/first_sentence` 测试；自书 `book_consistency` violations=0 | 已修复 |
| rf-438 | 小书默认习题 floor=50 与 6 章 24 题冲突 | `audit/exercises.py` 按章数推导默认 floor（大书维持 50） | `audit/exercises.py`、`test_audit_content_parsers`；BoltDB floor=18/24 题通过 | 已修复 |
| rf-437 | 确定性生成稿可读性扣分（长复合句/短句结构差） | `design_fallbacks` 通用短句化与核心机制段落多行分段 | `ingest/design_fallbacks.py`、`core_mechanism_paragraphs`；BoltDB `readability` 4.94、`avg_sentence_chars` 28.5、`read_violations` 0 | 已修复 |
| rf-439 | 契约未拦截无主语残句，LLM 草稿到门禁才失败 | 契约补无主语残句检查并复用审计同口径规则，补回归 | `lib/_llm_contract.py`、`lib/_prose_rules.py`、`test_lib_llm_contract.py`；相关测试通过 | 已修复 |
| rf-440 | 契约与审计各自维护句级残句规则，缺少单一来源与回放测试 | 抽出 `lib/_prose_rules.py` 共用，补回放与一致性测试 | `lib/_prose_rules.py`、`lib/_llm_contract.py`、`audit/book_consistency.py`、`test_lib_llm_contract.py` | 已修复 |
| rf-441 | LLM 草稿因清理断言/概念/绝对措辞/省略号被契约拒收 | 四类生成提示词与 lead/summary 统一护栏（树级+默认语言包） | `data/language/zh.json`、`lib/_defaults/language/zh.json`、`test_lib_llm_prompts.py` | 已修复 |
| rf-442 | `source_sync` 使用不存在的 `_config.ROOT`，TUI `1-1` 后置同步崩溃 | 改用 `_config.source_tree("src_main")` 并捕获配置/目录缺失 | `core/source_sync.py`、`test_core_source_sync.py`；6 项测试通过 | 已修复 |
| rf-443 | 摘录缺少来源末尾空行却引用含空行跨度，`source_sync`/`content_depth` 漂移 | `_excerpt` 裁掉尾部空行并回写实际结束行 | `lib/_excerpt.py`、`test_lib_excerpt_complete.py`；BoltDB 重建后 `source_sync`/`content_depth` ok | 已修复 |
| rf-444 | `paid_gate` 未验证已知付费失败样本的契约拦截 | 新增 `_llm_replay` 回放硬闸门并接入 `paid_gate.evaluate` | `lib/_llm_replay.py`、`lib/_defaults/llm_replay.json`、`audit/paid_gate.py`、`test_audit_book_proxy.py` | 已修复 |
| rf-445 | LLM ledger 只存摘要，被拒草稿无法离线回放 | 保存接受/拒绝原文到 `state/llm-responses`/`llm-rejected` 并记录 `response_path` | `lib/_llm_contract.py`、`test_lib_llm_contract.py` | 已修复 |
| rf-446 | 长文草稿/修复契约拒收被记为硬 `errors`，单次拒收阻塞整轮 | 改为确定性回退/保留当前稿，仅计 `rejected_drafts`，硬错误只留模型/评审/apply 失败 | `core/longform_rounds.py`、`test_core_longform_rounds.py` | 已修复 |
| rf-447 | 术语对照行跨章重复，`cross_chapter_template_lines` 非零 | `term_line` 带章号，模板同步为 `（第{num}章）` | `ingest/lead_sections.py`、`templates.toml`、`test_ingest_chapters_sections.py`；确定性重建 `problems=[]` | 已修复 |
| rf-449 | `，是…` 被切句成无主语残句，`book_consistency` 判红 | `CONTINUATION_STARTS` 加入「是」，补切句回归 | `lib/_prose_format.py`、`test_lib_prose_format.py`；相关测试通过 | 已修复 |
| rf-448 | 缺少真实 LLM 响应语料与全链路离线回放，mock 不足以证明真实输出 | `llm_corpus.py` 导出 `kind: replay` 语料，`llm_replay_sim` 在临时副本跑全链路并拒绝空语料/草稿拒收 | `lib/_llm_replay.py`、`audit/llm_corpus.py`、`audit/llm_replay_sim.py`；真实语料 77 接受/3 review 丢弃，两次回放 12/12、`problems=[]`、`rejected_drafts=0` | 已修复 |
| rf-450 | BoltDB 付费校准稿的 flows 草稿被契约拒收：`identifiers absent from facts/excerpts: call.fn`（占位式字段访问） | flows 等生成提示词补“禁 `call.fn`/`s.X`/`other.X` 等占位或改写标识符”护栏，回放夹具补 `call.fn` 样本；`paid_gate`/`llm_replay_sim` 允许单条非致命回退但拒绝 ≥2 条草稿拒收；测试通过 | `data/tmp/benchmarks/plan141-calib2-llm-r1.json`（12/12、`rejected_drafts=1`）、`state/llm-rejected/1e301d6b13920280.txt` | 已修复 |
| rf-451 | 终轮付费草稿出现未证实清理断言（`任一步失败即经 db.close`）与未在证据中的坐标（`tx.go:488`），虽被契约正确拦截但提示词未禁具体写法 | 六类提示词补“坐标只能用事实/摘录给出的坐标、不得全称失败清理断言”；回放夹具补清理断言样本，长文补未知坐标拒收回归 | `data/language/zh.json`、`_defaults/language/zh.json`、`_defaults/llm_replay.json`、`test_lib_llm_contract.py`、`test_core_longform_rounds.py`；64 项测试通过 | 已修复 |
本版本的已修复条目已归档：见 [`archived_review-findings.0.9.md`](../archive/v0.9/archived_review-findings.0.9.md)。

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
