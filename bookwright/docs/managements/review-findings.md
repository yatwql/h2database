# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.6
> 版本：v0.6
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 196`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-191，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有三个**：`待处理`（含 H1/H2/H3 分档与文件膨胀登记）、`已修复`
（当前版本，发布时整节归档）、`归档`（`docs/archive/` 下的历史台账）。不写「已解决」
「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。

---

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档；在办为空时三张
分档表都是空的。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 |
| --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 |
| --- | --- | --- |
| rf-193 | **xdist 在 Windows runner 上死锁，原因未定**：`check.ps1 p0`（含三千余条单元用例）在 `windows-latest` 上并行跑时，打完第一行日志后 30 分钟零输出、被 `timeout-minutes` 取消；同一套用例在该 runner 上串行能跑完（只是超过 30 分钟上限）。`BOOK_TEST_WORKERS=1` 是绕开而不是解释 | **调查计划**（需要一台 Windows，CI 或本机）：①先量串行全套在该 runner 上的真实耗时（够不够 30 分钟）；②以 `-n 2` 跑一层用例子集并开 `-v --timeout`，定位停在哪个用例；③重点怀疑**嵌套进程池**——`lib/pdf_pages.py` 在 xdist worker 里再开 `ProcessPoolExecutor`，而 Windows 只有 spawn，worker 内部的池会重新导入主模块；对照项 `lib/_proc.py` 的 `start_new_session` 与 `os.killpg` 都是 POSIX-only。**候选修法**（不必等 Windows 就能做）：在 xdist worker 里（环境变量 `PYTEST_XDIST_WORKER` 存在时）把页文本的并行数降到 1，让 worker 内不再派生子进程；验收是在 Windows 上 `-n 2` 跑完整套不再挂起，且 `page_workers()` 的现有用例仍绿；**候选修法已落地**：`lib/_parallel.page_workers()` 在 `PYTEST_XDIST_WORKER` 存在时直接返回 1——分片进程内部不再派生进程池（spawn 平台上子进程会重新 import worker 模块，那正是挂起的形状）；用例 `XdistWorkerTest` 两条（分片内恒为 1、分片外仍按机器决定）。**待验**：Windows 上 `-n 2` 跑完整套不再挂起 |


| rf-186 | **EPUB 阅读侧判据从未执行**：`deliver` 之后没有 `dist/epubcheck.json`，`logs/bookwright.log` 里连 `[skip]` 行都没有，而 `testplan` 把这条读数记为 P1 | **已修 CI 一半**：`.github/workflows/book.yml` 的 slow job 增加「install epubcheck」步骤（下载 5.1.0 的 zip、解到 `data/tmp/epubcheck`、把 `EPUBCHECK_JAR` 写进 `GITHUB_ENV`），于是该 job 的交付会真的跑一次阅读侧校验。**本机仍缺 jar**：`scripts/bootstrap.sh --with-epubcheck` 在本机卡在下载（外网受限），所以 `dist/epubcheck.json` 还没有——验收条件不变：本机装上后 `deliver` 产出该摘要并打印「已校验」，破坏 `toc.ncx` 的 `playOrder` 判红 |

| rf-195 | **图号顺序与图源错配（体系性问题，非单个图）**：四个章节的图号是两套序列交织——`ch7` 的顺序是 7-1…7-5、**7-65**、7-6、7-7、**7-66**、7-8、7-9、**7-67**、7-10…，`ch8` 有 19 处、`ch4-5` 2 处同类；更严重的是**图注与图源错配**：图 7-7「两种 JDBC 语句的内部处理差异」下面的围栏实际是「Statement 与 PreparedStatement 生命周期对比」（即图 7-66 的内容），围栏里还写着「如图 7-66 所示」——所以试点件画出来的当然是别人的图 | **已核对的规模**：全书 578 条图注，按每章阅读顺序重排会改动 **236 个图号** 与 **404 处正文引用**（围栏内的数字不能动，它们是图形的一部分）；`ch6` 跨三个文件、`ch9-10`/`ch1-2` 各跨两个文件，编号必须**按章跨文件**连续校验 | **动作**：①先定「图注与图源是否配对」的判据（图注话题 vs 围栏首行话题，人工过一遍 4 个问题章）；②写一个可 dry-run 的重编号工具（围栏感知、按章跨文件、输出 fig-N 映射与引用改动清单）；③dry-run 报告人工确认后再落地，并用 `figures.py` 的 uncited 列表做前后对照（改动前 8+8 条）。**在此之前**书里保持 `diagram_form = "ascii"`，产物即手稿原样，不再出现「图是别人的」；**已判定的结构**：所谓「乱序」其实是**重复图注**——每张图有两个图注：正常号（如 7-7「两种 JDBC 语句的内部处理差异」）紧跟 ASCII 图源，随后「异常号」图注（7-66「Statement 与 PreparedStatement 生命周期对比」）下面只有一段解释文字、没有图源；7-5/7-65、7-9/7-67、7-18/7-77、7-19/7-78、7-21/7-79 都是这种成对关系。所以修法不是把 236 个图号重排，而是**把每对合成一张图**：保留有图源的那条图注（或保留描述更准的一条）、删掉重复图注及其无图源的段落，再统一重编号。判据（工具链口径）：**图源属于紧挨它上方的图注**；一条图注后面紧跟的是解释文字而不是围栏，它就没有自己的图源；**已落地**：`manuscript/renumber_figures.py` 按阅读顺序重排并自校验，修复共改动 **236 个图号、169 处正文引用、160 处围栏引子、2 个资产名**；`content_contract` 的图号顺序问题从 5 章降到 **0 章**，`structure` 无重复号。三处判据缺陷同时修掉：图注允许 `**…**` 后的括注（`图 8-38` 因此不再被漏掉）、全角冒号可识别、围栏首行的「如图 X-Y 所示」按上一段引子处理（图源错配从 125 降到 61）。**剩余（内容侧，另行处理）**：61 处图源里引用了别的图——多数是**图形内部的文字**（例如 `如图 8-89 所示` 被画进了 ASCII），以及 5 条无正文引用的图；**61 处 SOURCE 的成因已定位，且试过两种修法**：这些围栏的首行是「如图 X-Y 所示，<图形内容>」——前缀是**上一段的引子**被粘在围栏第一行上，所引的 X-Y 是**下一张图**。①直接把前缀从围栏里删掉：SOURCE 归零，但 `figures.py` 的无引用从 5 涨到 **217**、`structure` 报 130 处 FAIL——因为对那些图来说，这行引子就是**唯一的正文引用**。②把整句**移出围栏、放到所引那张图的图注之前**：既消除 SOURCE，又不丢引用。这条属于内容改动（318 处），要按重编号同样的纪律做：dry-run → 校验（SOURCE 归零、无引用不增加、structure 绿）→ 落盘；**61 处已定位到行，且修法验证过两次（结论：需要一次评审才能落地）**：这 61 行是「下一张图的引子」被粘进了上一张图的围栏（如图 3-15 的围栏末行写着「如图 3-16 所示，TableFilter ──→ PlanItem」）。把这类行**移出围栏、放到所引那张图的图注之前**（315 行，逐文件改完即重跑构建再判定）后：`SOURCE` **61 → 0**、`uncited` 保持 5、`structure` 保持 0 FAIL——但两条棘轮随之下降：`readability` 的 box-drawing 闭合计数据升 1–2 处（被移走的那行本身是图的一部分），`comprehension` 有 4 章的速率低于记录值（新增的独立段落稀释了「术语首现定义率」「首句结论率」）。两者都只许涨不许跌，所以落地需要一次**具名评审重记基线**（`--update-baseline --reviewed-by --reason`），或接受这 61 处作为 advisory 积压；二者都属内容决策 |

### H3 — 持续监控：兼容残留

> 空表 = 没有兼容残留。判据与口径只在 `technical.md` §3.1：**旧产物能让当前行为不正确**才算，
> 「旧文件还能读」不算。复查时按旧配置项／配置文件／数据文件／数据结构／缓存结构／内部 API 逐类比对。

| # | 问题 | 修复方向 |
| --- | --- | --- |



### 登记 — 文件膨胀（不阻塞，只留拆分方向）

预算以 `style.json [limits]` 为准（`file_length.py` 的 `budgets()`），四档均须在配置里显式声明；
`file_length.py` 判红并校验本表行数与实测一致。下表登记达预算 65% 以上、需要预留拆分方向的存量：

| 文件 | 现状与拆分方向 |
| --- | --- |
| `src/python/ingest/chapter_body.py` 775 行 | 占比 77%，由 `ingest/chapters.py` 拆分而来：正文的九组小节、习题与术语块、`render_chapter` 都在这里，驱动那半（生成哪些章、何时重写、报告什么）留在原文件，现已降到 340 行以内。剩余方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 68%，句式规则已按规则族拆开（单调 / 重复 / 段落各自成函数），行扫描与围栏判定已上提到 `lib/_mdutil`（`fence_mask()`），剩余方向是句切分 |
| `src/python/lib/_config.py` 1000 行 | 占比 89%，版本与最后改动日期已抽到 `lib/_book_versions.py`（`BookVersions` 由 `Config` 继承，门面与模块属性转发不变），剩余方向是「书目发现 / 配置加载」与「路径与策略」两段。**这个文件贴着上限，不得整文件重排**：一次格式化就曾把它从 896 行推到 916 行、越过当时的 900 行预算而判红；上限改成 1000 之后余量是 100 行，抽取后也要留出同样的余量。拆分时的三处内部依赖：`_IMPORT_ROOT` 由发现逻辑算出、`ConfigError` 被两侧共用、`candidate_books()` 反过来用 `Config`——先把前两者下沉到新模块、`candidate_books` 留在门面，才能避开循环导入（试过整体抽取，14 个用例导入失败） |

## 已修复

| # | 问题 | 修复与证据 |
| --- | --- | --- |
| rf-192 | **「子集」判据把端到端用例误判成冗余**：`test_redundancy` 的 SUBSUMED 只比较「用到了哪些符号」，于是任何 CLI 级／端到端用例都像是单元模块的复制品——`test_app_tui_interaction.py`（941 行，驱动真实菜单）、`test_audit_order_dependence.py`、`test_source_symbols.py` 三条因此被塞进 accepted 基线，而删掉它们就会丢掉入口层唯一的端到端覆盖 | **已修复**：判据加一条——凡是**调用 `main(`／`subprocess`／`run_gate`** 的套件视为端到端，不参与「子集」比较（单元模块无法复述端到端行为）。三条 accepted 随之清空，基线只剩说明；用例 `test_an_end_to_end_suite_is_not_a_restatement` 钉住这条，反过来「纯单元子集」仍判红 |

## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
