# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 500`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-499，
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

待处理 0 项（H1 0 项、H2 2 项进行中）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-476 | （含 rf-481）recheck56 三评 71.6/67.4/77.9（均值 72.3）未达 ≥80：Commit 主干在 §3.1/§3.3.1/§3.4.1/§3.5.1 多处复述且相邻句重复；图 3-1 外部依赖计数少 1（六项加「另 9 个」=15，与全章 16 条矛盾）、图 3-2 树形符号与字段/方法引用归类错挂（`freelist` 误标为 `Tx` 方法引用类型、标识符内换行）；事实精度与模板填充句：§3.1 `Tx.WriteTo` 截断且 `io.CopyN` 长度口径写成 `Tx.Size`、§3.3.1 `commitHandlers` 执行时机错挂、行数口径 573/517/55 与 `tx.go` 686 行不符、`Tx.Rollback` 返回契约与 `Tx` 创建闭环缺失、「此处不再复述」等空转句；低信息量摘录（1 行 `type txid`、3 行 `DeleteBucket`）与延伸思考/检查清单重复题、清单第 4 题不可作答 | 生成器/模板层收口：Commit 步进只留一处主干叙述、其余改引用；图 3-1 依赖余数由总数减已列计算，图 3-2 分列字段与方法引用并禁标识符内换行；截断/错挂句按源码重建并统一行数口径；补 `Tx.Rollback` 返回契约与 `Tx` 创建闭环；删模板空转句；摘录设最低信息量门槛，延伸思考与检查清单去重并改为可作答；补回归与负向门禁 | `data/tmp/plan148-recheck56/reviews/` | 进行中 |
| rf-482 | 未闭项（recheck56）：§3.4.1 `managed` 无主语且未点名设置方（缺 `DB.Begin/Update/View`）、§3.5.1 `Tx.Bucket` 委托段与 `Commit` 入口守卫句错位拼接、§3.1 `tx.db.freelist.size` 与 `tx.db.meta.freelist` 缺调用括号、§3.5.2 `Commit` 事实行把 `tx.rollback` 错归到 `tx.meta.pgid > opgid`（源为 `tx.db.grow` 返回错误）且 `Tx.WriteTo` 漏第二 meta 页与 checksum | 工具链/模板层收口：`Tx.Bucket` 委托与 `Commit` 守卫分节归位，补 `managed` 设置方与坐标，表达式补调用括号，`tx.rollback` 归入 `tx.db.grow` 错误分支并把 191 并入恢复组，补 `Tx.WriteTo` 第二 meta 页与 checksum；补回归后送 `plan-148` 复评 | `data/tmp/plan148-recheck56/reviews/` | 进行中 |
| rf-483 | recheck56 确定性/事实层缺陷：`Tx.init` 漏掉 `*tx.root.bucket = tx.meta.root`（`tx.go:55`，`STATE_WRITE_RE` 不识别解引用目标且写去重只按 target/op 落入第二次赋值被去重）；图 3-1 外部依赖计数过滤了 `golang.org/x/…` 导致“另 9 个”与实际 16 个不符 | `ingest/mechanism_body.py`：写目标允许 `*` 解引用并归一化空白，保留同目标不同赋值的顺序；`ingest/narrative_layers.py`：外部依赖不过滤 `golang.org/x/`，按全部 import 计数 | `data/tmp/plan148-recheck56/reviews/`、`src/python/ingest/mechanism_body.py` | 进行中 |
| rf-484 | recheck56 评审 Top1：Commit 主链在 §3.1/§3.3.1/§3.5.1/§3.5.2 反复复述（同组 8 阶段与条件分支），散文缺少增量信息 | 工具链生成侧减少重复：`ingest/design_walkthrough.py`/`design_fallbacks.py` 中 Commit 类核心入口的源码精读不再整段复述（指向 §3.3.1/图 3-3，仅保留增量）；`lib/_prose_dedupe.py` 保护事实计数块的前提下按整段/步骤集合去重；补回归 | `data/tmp/plan148-recheck56/reviews/`、`review-packet.md` | 进行中 |
| rf-485 | recheck56 其余 Top 缺陷：确定性事实失准（`Tx.WriteTo` 误写打开目标、`Tx.Rollback` 写窄为只读、`TxStats` 12 计数器口径混 `time.Duration`、grow 条件/rollback 坐标错 1 行、`tx.db.stats` 接收者与“释放旧根桶”误述）；§3.13 小结虚构取舍、§3.2.4/§3.4.3 空壳要点、重复规模/查表题与低价值摘录；图 3-3 把实参求值列主干步骤；指向句以「与图 3-3」引用未用「如图 3-3 所示」被 content_contract REFERENCE_FORM 判红 | 工具链确定性生成与模板层修复：事实句从源码注释/条件/调用事件生成并校正坐标；取舍/题型只引用有坐标支撑的事实；低价值单行类型摘录跳过；图示步骤与实参求值分列；补回归 | `data/tmp/plan148-recheck56/reviews/`、`review-packet.md` | 进行中 |
| rf-486 | recheck57 验收 `zero_rejected_drafts=False`：section LLM 草稿复述提示词「注释摘要」被 `meta discourse about the excerpt in reader prose` 拒收 | 提示词模板层（`data/language/zh.json`、`lib/_defaults/language/zh.json`）补充“直接陈述事实，不复述提示词元话术”约束；重跑确定性门禁后重建 | `data/tmp/plan148-recheck57/report.json`、`books/boltdb-source-code-analysis/state/llm-rejected/ee1c923af22e36fe.txt` | 进行中 |
| rf-487 | recheck58 验收 `zero_rejected_drafts=False`：summary 提示词要求「收束…设计取舍」，但合同拒绝无坐标的「取舍在于…」断言，prompt 与合同自相矛盾 | 提示词模板层（`data/language/zh.json`、`lib/_defaults/language/zh.json`）summary 只要求机制主线与关键不变量，明确不得写无坐标取舍句 | `data/tmp/plan148-recheck58/report.json`、`llm-rejected/092f119b814656a4.txt` | 进行中 |
| rf-488 | CI `bookwright` 在 push 后失败：`file_length` 超长函数棘轮在 h2 书基线下判红（`docs_archive.py` 1>0、`design_sections.py` 4>3、`design_walkthrough.py` 2>0） | 拆分/压缩 `docs_archive.main`、`design_sections.evidence_context`/`design_section`/`_flow_evidence_lines`/`trim_draft_coordinates`、`design_walkthrough.delegation_observation_paragraph`/`walkthrough_paragraphs` 到阈值内（不抬高基线）；本地以 h2 `BOOK_ROOT` 校验后推送 | `.github` run 51982692004、`books/h2-source-code-analysis/baselines/function-length.json` | 进行中 |
| rf-489 | recheck65 三评共性缺陷（均值 69.8，较 recheck62 的 72.3 回退）：分支事实句失去调用宾语后渲染出空槽「该条件下调用 ；」「条件 `x` 成立时调用 ；」（`tx.go:146/242/250/307/459/554`，评审包 587/602/619/633 等）；分支为 `return`/`panic` 时没有可读行为 | 工具链生成侧：`ingest/mechanism_call_plan.branch_sites` 给无调用分支带上源码 `return`/`panic` 文本，`ingest/design_fallbacks._condition_sentences` 按分支行为渲染「返回 `ErrTxClosed`」等，不再拼空「调用」；`lib/chapter_defects` 增 `empty_branch_calls` 门禁并接入 `book_quality`，补回归 | `data/tmp/plan148-recheck65/reviews/` | 进行中 |
| rf-490 | recheck65：术语与跨章索引按子串匹配，`TxStats` 被误抽出 `Stats` 并标为「第3章涉及」（评审包 875），且 `Stats` 术语条目被标成第 1–6 章全部涉及 | 工具链生成侧：`ingest/back_glossary` 与 `ingest/lead_sections.glossary_hits` 对拉丁标识符用整词 token 边界匹配（CJK 保持子串）；术语章节归属与候选抽取都按同一边界；补回归与负面测试 | `data/tmp/plan148-recheck65/reviews/`、`books/boltdb-source-code-analysis/manuscript/back/glossary.md` | 进行中 |
| rf-491 | recheck65：图 3-2 字段类型列表把 `map[pgid]*page` 硬换行拆成 `map[` 与 `pgid]*page`，多条并列边全部用 `└─` 连接符；图 3-1/3-2 与类型表重复 | 工具链生成侧：`ingest/narrative_figures` 的字段/方法引用条目按条目边界换行（不在标识符内断行），树形连接符按全局兄弟序号决定 `├─`/`└─`；补回归 | `data/tmp/plan148-recheck65/reviews/` | 进行中 |
| rf-492 | recheck65：行数口径把实现行写成「源码跨度」，「源码跨度 517 行」与 `tx.go:24–624` 实际跨度约 601 行不符；跨节同名计数（63 条路径 / 23 同簇入口 / 20 公开入口 / 47 条去重 / 8 条代表）缺对账 | 工具链生成侧：`ingest/back_glossary`/`chapter_sections`/`design_walkthrough` 统一写「实现行 N 行（不含注释与空行）」，并把可解析路径与展示路径的口径在一处固定；补 `book_consistency`/`book_quality` 判据与回归 | `data/tmp/plan148-recheck65/reviews/` | 进行中 |
| rf-493 | recheck64 付费重建（¥0.51）完成后才在 `style_schema` 门禁失败：`lib/_defaults/style.json` 阈值曾与代码 fallback 漂移（2 vs 1），而 `audit/paid_gate` 的离线预检不含 `style_schema`/`config_schema`，导致带病配置仍放行付费调用 | 工具链：`audit/paid_gate.evaluate` 把 `style_schema`/`config_schema` 纳入付费前预检，问题写入 `missing` 并拒绝付费；补回归 | `data/tmp/plan148-recheck64/report.json`、`data/tmp/plan148-recheck64/benchmark.json` | 进行中 |
| rf-494 | recheck66/67 评审显示：LLM 叙述与模板产出多类误导/空壳句——把共享路径写成「完成只读事务的关闭」、把定义类型写成「类型别名式定义」；取舍节重复类型坐标（已删）后，机制总览/流程节仍与 §3.4.1/§3.5.2/图 3-3 重述 Commit 主干；§3.2.4 仅一条依赖角色、§3.9 指向 §3.8 补读其余实现、§3.10 仅「详见第1章」指针；图 3-2 漏 Tx→meta 边并把调用协作者标成「方法引用类型」 | 工具链与模板层：`lib/_prose_format.repair_claim_phrases` 修正两类通用误称；`design_rationale.mechanism_design_notes` 取舍节不再列步骤链；`design_sections.flows_section` 加 LLM 改写长度上限；`design_bullets._risk_bullets` 补不变量/失败边界；`chapter_reading` 阅读路径改指核心类型表；`design_sections.shared_dependency_note` 去掉「详见」；`narrative_structure` 边构建纳入全局类型名补 Tx→meta，图标签改「调用协作者」；补回归 | `data/tmp/plan148-recheck66/reviews/`、`data/tmp/plan148-recheck67/reviews/` | 进行中 |
| rf-495 | 经典设计叙事深度不足：§3.4.1 多为注释复述，未按「问题→选择→不变量→失效后果→坐标」解释 CoW/快照隔离、双 meta 校验与轮换、freelist 写时复制、锁契约、回调在 close 后执行等机制取舍 | 工具链生成侧：`ingest/design_rationale`/`design_causal`/`design_fallbacks` 用源码结构事件生成设计叙事段落（问题/选择/不变量/失效后果/坐标），不靠提示词补写；补回归 | `data/tmp/plan148-recheck71/reviews/` | 进行中 |
| rf-496 | 公开入口覆盖失衡：`WriteTo/CopyFile/check/checkBucket/ForEach/Page/Stats/DeleteBucket` 等只在坐标表占一行、缺少行为/状态/失败路径；`TxStats.Sub/add` 却逐字段展开过度 | 工具链生成侧：`ingest/design_walkthrough`/`design_fallbacks` 按证据为每个非 Commit 公开入口生成行为段（输入/状态/失败/坐标），压缩逐字段赋值表；补非 Commit 入口覆盖门禁与回归 | `data/tmp/plan148-recheck71/reviews/` | 进行中 |
| rf-497 | 同一事实跨节反复出现（573 行/20 入口/16 依赖/Commit 8 步/不变量原文在多节重复），缺少跨节事实去重与单源引用 | 工具链生成侧：`lib/_prose_dedupe`/`ingest/design_*` 建跨节事实单源表，已在别节展开的事实只留结论+坐标引用；`lib/chapter_defects` 增跨节重复事实门禁并接入 `book_quality`；补回归 | `data/tmp/plan148-recheck71/reviews/` | 进行中 |
| rf-498 | 模板腔与内部行话（第N章口径/同簇入口/可证主干/落点/受管标记）反复出现；延伸思考第 3/4 题与检查清单重复且指向与 §3.7 列名不符，部分题目不可作答 | 工具链与模板层：`ingest/chapter_sections` 生成唯一练习题（去重按证据坐标集），检查清单对齐真实表列；`ingest/*` 与 `templates.toml` 把内部行话替换为读者语言或只定义一次；补可作答性/去重回归 | `data/tmp/plan148-recheck71/reviews/` | 进行中 |
| rf-499 | 内容层门禁缺位：12/12 门禁通过但复评仅 68 左右——缺跨节事实重复率、公开入口最小叙事覆盖率、图 3-1/3-2 信息增量、悬空指向、断言与源码一致性的确定性判据 | 工具链门禁：`lib/chapter_defects`/`audit/quality_defects` 增加上述内容层判据并接入 `book_quality`，阈值走 `style.json [quality]`（不写死书级事实）；补负面回归 | `data/tmp/plan148-recheck71/reviews/` | 进行中 |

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
| `src/python/ingest/chapter_body.py` 826 行 | 占比 83%；尾部小节与模块版图分别在 `chapter_body_tail.py`、`chapter_map.py`，正文的其余小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）在 `ingest/chapters.py`。拆分方向：表格式小节的 `_api_sections`/`_reading_sections` 薄包装与散文式小节（导读、小结、视角）；`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%；句式规则按规则族分函数（单调／重复／段落），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。拆分方向：句切分 |
| `src/python/audit/review_packet.py` 668 行 | 占比 67%，单章评审包输入快照（术语表、被引用章节、书级地图、源码坐标与清单）与通用门禁复核包共用一份文件。拆分方向：把单章评审包的收集与渲染拆到独立模块，文件内只留通用门禁复核包与 CLI 入口 |
| `src/python/lib/_config.py` 920 行 | 占比 91%；`Config` 本体、活动书门面与转发在此，书目发现与策略加载在 `lib/_config_load.py` |

## 已修复

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-478 | CI 在第二本书入库后全红：三个 workflow 解析活动书时无 `.active`、两本书歧义即拒绝（`books 里有 2 本书…用 --book 指定`），自 boltdb 书入库起所有推送均红 | workflow 显式钉 `BOOK_ROOT`：工具链 CI 钉参照书 h2，两本书各自的内容 workflow 钉各自书 | `.github/workflows/{bookwright,book-h2-source-code-analysis-content,book-boltdb-source-code-analysis-content}.yml` | 已修复 |
| rf-479 | `chapter_body.py` 逼近预算，模块版图与核心类型两个表格式附录（`_map_sections` 133 行）与散文小节挤在一处 | 拆出 `ingest/chapter_map.py`（`map_sections` + `_map_intro`/`_package_table`/`_type_blocks`/`_empty_sections`，依赖经 `mod` 传入与 `chapter_body_tail` 同模式），`chapter_body._map_sections` 改为薄委派；`chapter_body.py` 826 行，无超长函数新增；同步文件夹地图与登记行 | `src/python/ingest/chapter_map.py`、`src/python/ingest/chapter_body.py`、`src/test/test_ingest_chapters_sections.py` 等 109 项 | 已修复 |
| rf-480 | `audit/script_contract.py` 的 `library` 免检清单硬编码 60 余条模块路径，每拆一个新库模块都要改审计表，属维护债务 | 改为形状规则：只定义名字（函数/类/常量）或只做导入的模块即库模块免检，无任何绑定且不执行才判「无入口」；免检清单整段删除；补回归 | `src/python/audit/script_contract.py`、`src/test/test_audit_script_contract.py`（16 项） | 已修复 |
| rf-477 | pre-push mixed 档在同日已有 `logs/check-mixed-<日期>.log` 时重写该文件，被 `_fsutil` 仓库写守卫判红（首次创建放行、重写判红），推送被拒；删当日日志后重推即过 | conftest 的豁免正则未接受 `tree/` 前缀（树快照路径带前缀），把当日自己的 `check-<mode>-<date>.{log,jsonl}` 误当泄漏；抽取 `_isolation.strip_runner_reports` 并接受前缀，补回归 | `src/test/_isolation.py`、`src/test/conftest.py`、`src/test/test_isolation.py` | 已修复 |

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
