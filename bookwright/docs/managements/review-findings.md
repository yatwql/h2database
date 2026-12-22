# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 450`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-449，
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

待处理 0 项（H1 0 项、H2 0 项）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |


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
| rf-435 | 盲评暴露的手稿自相矛盾、误指导坐标、未证实断言与空图/截断句 | 统一跨节计数与依赖口径，按真实类型解析重复方法名坐标，清理不实小结与截断句，让空关系图/重复单框图/截断句被门禁判红；与 plan-135 同批整改 | 已修复／已核销：`api_sections.py` 坐标表与分类计数同源并补列封顶外入口；`_base.py` 同包优先解析同名方法（page 元素回到 `page.go`）；`narrative_plan.py`/`narrative_figures.py` 生成组件边与调用点坐标；`_llm_contract.py` 拒收未证实概念与截断句；`book_consistency.py` 补零边/重复图判据；对应回归测试通过，确定性 boltdb 基准 `book_score` 100、覆盖 100%、门禁全过、质量 problems 0 | 已修复 |
| rf-436 | **源码摘要截断留下未闭合括号**：`ingest/languages/_base.py` 的 `first_sentence()` 把 `(vs. heading/noise)` 里的 `vs.` 当句末，`manuscript/terms.py` 的 `is_glossary_candidate` 摘要被截成 `... glossary candidate (vs.`；自书确定性基准 `book_consistency` 的 `unbalanced-delimiter` 由此产生 | 摘要截句识别括号内缩写点 | 已修复／已核销：`first_sentence()` 增加括号深度判断（`(`/`（` 未闭合时跳过点号）+ 单测覆盖 `(vs.`；自书确定性基准复跑 `book_consistency` violations=0，21 项聚焦单测通过 | 已修复 |
| rf-438 | 通用默认习题 `exercises_min_total=50` 与 6 章 BoltDB 书实际 24 题（每章 4 题）冲突；已改为 `min(configured, chapters_total * PER_CHAPTER_FLOOR)`（`PER_CHAPTER_FLOOR>0` 时生效），大书维持 50 | `audit/exercises.py` 已修复并经 BoltDB（floor `18`、24 题通过）与 `test_audit_exercises`/`test_audit_content_parsers` 验证 | `audit/exercises.py`、`test_audit_content_parsers` | 已修复 |
| rf-437 | 确定性生成稿 `readability` 原 3.81/5（BoltDB）与 4.22/5（SDS）：复核确认 `read_violations` 实为 0、`duplicate_ratio` 0.2%–0.3%，扣分仅来自 `body_step_paragraph`/调用链的过长复合句；已改为短句拆分与多行可读排布（零书名/仓名特判） | `ingest/design_fallbacks.py` 通用短句重构与 `core_mechanism_section` 多行分段；BoltDB `avg_sentence_chars` `37.2 → 28.5` / `readability` `3.92 → 4.94` / 总分 `97.7 → 99.9`；跨仓 SDS（C）`avg_sentence_chars` `34.6 → 30.8` / `readability` `4.22 → 4.67` / `narrative_ratio` `0.449 → 0.456`（`ready: true`） | `ingest/design_fallbacks.py`、BoltDB/SDS 确定性复核 | 已修复 |
| rf-439 | 首轮 BoltDB 付费复跑 `book_consistency` 报 2 处无主语残句（ch-2「是键值存储层级中的容器单位。」、ch-3「是调用方进入数据库读写路径的入口对象。」），`_llm_contract._fragment_problems` 未拦截该类残句，草稿被接受到门禁才失败 | 契约补无主语残句检查并复用审计同口径规则，补回归；证据 `data/tmp/benchmarks/plan135-wp6-llm-r1.json`（11/12、80 调用/¥3.1903） | `lib/_llm_contract.py`、`lib/_prose_rules.py`、`test_lib_llm_contract.py`；80 项相关测试通过，待下一次付费复跑复核 | 已修复 |
| rf-440 | 契约与 `book_consistency` 各自维护句级残句规则，缺乏单一事实源与付费失败回放/一致性测试，导致规则漂移 | 抽出 `lib/_prose_rules.py` 供契约与审计共用；把首轮付费失败句子与动作截断样本加入回放测试，补单测 | `lib/_prose_rules.py`、`lib/_llm_contract.py`、`audit/book_consistency.py`、`test_lib_llm_contract.py`；契约/审计/夹具测试通过 | 已修复 |
| rf-441 | 首轮付费复跑 LLM 80 次调用中 8 次草稿被契约拒收（清理断言、事务日志/MVCC/引用计数、绝对排名、省略号），`lead/summary` 提示词缺少统一护栏导致拒收后回退确定性文本 | 统一护栏写入 `lead/summary/section/architecture/flows/tradeoffs` 语言包（树级+打包默认），补提示词测试；下一次付费复跑复核 `rejected=0` | `data/language/zh.json`、`lib/_defaults/language/zh.json`、`test_lib_llm_prompts.py`；提示词测试通过，待付费复核 | 已修复 |

| rf-442 | `core/source_sync.py` 的 `_source_root()` 引用不存在的 `_config.ROOT`，TUI `5-5`→`1-1` 后置源同步直接抛 `AttributeError`，LLM 生成后整次动作失败（¥1.8636 已消耗且未完成归档）；既有单测把 `_source_root` 全部 mock 掉，未覆盖真实配置解析 | 改用 `_config.source_tree("src_main")` 并按边界捕获配置/目录缺失；新增 `test_source_root_resolves_configured_tree_without_config_root` 覆盖真实解析路径 | `core/source_sync.py`、`test_core_source_sync.py`；6 项聚焦测试与 `ruff` 通过 | 已修复 |
| rf-443 | 确定性重建的 BoltDB 样张中 `bucket.go:103-118`/`643-658` 摘录围栏缺少来源末尾空行，却仍引用含该空行的跨度，导致 `source_sync` 的 `excerpt.py --repair` 无法重定位、`content_depth` 报 2 处 `EXCERPT` 漂移 | `lib/_excerpt.py` 的 `build()`/`complete_block()` 统一裁掉正文尾部空行并按实际最后代码行回写引用结束行；新增 capped excerpt 回归测试 | `lib/_excerpt.py`、`test_lib_excerpt_complete.py`；5 项测试通过，重建后 `source_sync` 为 `ok`、`content_depth=ok`、`check-book --no-build` 通过 | 已修复 |
| rf-444 | `paid_gate.py` 只检查确定性代理与离线门禁，未验证已知付费 LLM 失败样本的契约拦截，导致同一类问题反复付费暴露 | 新增 `lib/_llm_replay.py` 与 `_defaults/llm_replay.json`，`paid_gate.evaluate` 将 replay 结果纳入 `allowed` 并输出 `replay` 状态；补回归 | `lib/_llm_replay.py`、`lib/_defaults/llm_replay.json`、`audit/paid_gate.py`、`test_lib_llm_contract.py`/`test_audit_book_proxy.py` 通过 | 已修复 |
| rf-445 | `lib/_llm_contract.record` 的 ledger 只保存 response digest，不保存被拒草稿原文，付费失败后无法离线回放定位 | 对被拒草稿写入本地 `state/llm-rejected/<digest>.txt` 并在 ledger 记录 `response_path`；补单测 | `lib/_llm_contract.py`、`test_lib_llm_contract.py` 通过 | 已修复 |
| rf-446 | 长文 `architecture` 草稿被契约拒收后被直接记入 `longform_rounds.errors`，单次拒收令整轮 11/12；缺少拒收后的有限修复/确定性回退与计数口径 | `core/longform_rounds.py` 明确：草稿/修复契约拒收走确定性回退/保留当前稿，只计 `rejected_drafts`，不写入硬 `errors`；错误仅留给模型调用失败、评审回复非法与 apply 失败；同步更新测试与退出码说明 | `core/longform_rounds.py`、`test_core_longform_rounds.py`；74 项聚焦测试通过 | 已修复 |
| rf-447 | `quality.cross_chapter_template_lines` 在最近一次付费稿中为 6：章首术语对照行 `term_line` 未带章号，跨章重复被计入模板行 | `ingest/lead_sections.py` 渲染 `term_line` 时传入章号，`_defaults/templates.toml`/`data/templates/templates.toml` 改为 `（第{num}章）`，补术语对照章号断言；离线重建后 `cross_chapter_template_lines` 归零 | `ingest/lead_sections.py`、模板配置、`test_ingest_chapters_sections.py`；74 项聚焦测试通过，BoltDB 确定性重建复核 0 | 已修复 |
| rf-449 | `paid-calib-r1b` 中 LLM 原稿“，是调用方按事务边界访问数据库的入口。”被 `_prose_format` 在「，是」处切句，生成无主语残句且仅在 `book_consistency` 暴露；源句本身合法被契约放行 | `CONTINUATION_STARTS` 加入「是」，切句不再拆出无主语残句；补 `test_lib_prose_format` 回归；确认 `llm.rejected` 的 review 丢弃与 draft 拒收分离 | `lib/_prose_format.py`、`test_lib_prose_format.py`；`paid-calib-r1b` 11/12 唯一失败项修复 | 已修复 |
| rf-448 | 离线 mock/replay 目前只有脚本化响应与少量失败样本，缺少真实 LLM 的接受稿、评审回复与随机失败语料；mock 只能验证管线/契约，不能证明实际模型输出质量与拒收率 | 已落 `audit/llm_corpus.py` + `lib/_llm_replay.export_corpus`，从真实运行 ledger/保留响应导出 `kind: replay` fixture；后续允许的真实运行持续积累接受/拒绝语料并扩充回放，mock 不作为盲审质量证明，真实样本仍需离线复核后才允许付费 | `lib/_llm_replay.py`、`audit/llm_corpus.py`、`audit/llm_replay_sim.py`；`paid-corpus-r1` 导出真实语料 78 接受/2 拒绝（`data/tmp/llm-replay-corpus-r1.json`）；空语料拒绝、临时副本/env 回放与 `rows=0`/`rejected` 校验已补测试；已校准 2 条真实拒收（`Cursor.seek` 未在摘录、`s.X/other.X` 占位符）与 review 丢弃统计口径（`rejected_drafts`/`rejected_reviews` 分离）；`paid-calib-r1b` 仍有 1 处归一化切句残句（rf-449）已修；仍需下一次真实运行复核 `rejected_drafts=0` 与全链路回放 | 已修复 |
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
