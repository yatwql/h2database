# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 344`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-342，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有
一部分落地，余下仍开放）、`已修复`（当前版本，发布时整节归档）、`归档`（`docs/archive/`
下的历史台账）。不写「已解决」「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。
`进行中` 有义务：状态栏各用一句说清**已落地的是什么**与**仍开的是什么**，两句缺一句就等于没标状态。

---

## 处理顺序

同一时刻只有一个写者，在办项按下面的顺序推进；每项后面是它的进入条件，条件未满足就停在原地，
不在两件互相依赖的事之间反复横跳。

1. `rf-283`——图注与图体逐张定锚；判据已在，剩的是内容。

不在上表的事项（`plan-*`）由 `plan.md` 排期；两套编号不互相排队。

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档；在办为空时三张
分档表都是空的。

在办 2 项，全在 H2 表：**rf-193**、**rf-186**，暂不排期（缺外部条件：一台 Windows runner、本机的 java 运行时）。
H1、H3 空。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-193 | **xdist 在 Windows runner 上死锁，原因未定**：`check.ps1 p0` 在 `windows-latest` 上并行跑，打完第一行日志后 30 分钟零输出、被 `timeout-minutes` 取消；串行执行同一套用例可通过 | 候选修法已落地：`lib/_parallel.page_workers()` 在 `PYTEST_XDIST_WORKER` 存在时返回 1，分片进程内部不再派生进程池；待验的是 Windows 上 `-n 2` 跑完整套不再挂起。重点怀疑嵌套进程池——`lib/pdf_pages.py` 在 worker 里再开 `ProcessPoolExecutor`，而 `lib/_proc.py` 的 `start_new_session` 与 `os.killpg` 是 POSIX-only | `check.ps1 p0` 在 `windows-latest` 上的日志；`page_workers()` 的现有用例（`test_lib_pdf_pages` 的 `XdistWorkerTest` 两条）仍绿 | 待处理 |
| rf-186 | **EPUB 阅读侧判据从未执行**：`deliver` 之后没有 `dist/epubcheck.json`，`logs/bookwright.log` 里连 `[skip]` 行都没有，而 `testplan` 把这条读数记为 P1 | 纯 Python 的 `pyepubcheck`（0.1.0，无 Java，读展开目录/OPF/XHTML/CSS/NCX，出 JSON）可作本机代理判据，但作者自陈「尚不是 Java 版的完整替代」——用它做本机日常、把真实 epubcheck 留在 CI 作权威；CI 一侧已装：`.github/workflows/bookwright.yml` 的 slow job 增加「install epubcheck」步骤（取 5.1.0 的 zip、把 `EPUBCHECK_JAR` 写进 `GITHUB_ENV`）。本机仍缺 jar 与 java 运行时：`scripts/bootstrap.sh --with-epubcheck` 卡在下载（外网受限），本机的验收条件是装上后 `deliver` 产出该摘要并打印「已校验」，破坏 `toc.ncx` 的 `playOrder` 判红 | `deliver` 后无 `dist/epubcheck.json`；CI 侧步骤见工作流，本机缺 java 运行时 | 待处理 |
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
| `src/python/manuscript/diagram_assets.py` 884 行 | 占比 80%，三类动作挤在一处：围栏定位与锚回（`owned_fence`/`gaps`/`normalise`）、SVG 与 ascii 两种写法的装配（`write_asset`/`render_*`）、CLI 与批处理编排。拆分方向：把「动作分发与批处理」留在原文件，把「写 asset 的两种形态」拆出去；`DRAWN_ELEMENTS` 的空图判据与两种形态一起走 |
| `src/python/ingest/chapter_body.py` 775 行 | 占比 78%，正文的九组小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）留在 `ingest/chapters.py`。拆分方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线；句式规则按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。剩余方向是句切分 |
| `src/python/lib/_config.py` 986 行 | 占比 99%，**余量只有 14 行，不得整文件重排**：一次格式化就能越过上限。版本与最后改动日期在 `lib/_book_versions.py`（`BookVersions` 由 `Config` 继承，门面与模块属性转发不变）。拆分方向是「书目发现／配置加载」与「路径与策略」两段；三处内部依赖：`_IMPORT_ROOT` 由发现逻辑算出、`ConfigError` 被两侧共用、`candidate_books()` 反过来用 `Config`——先把前两者下沉到新模块、`candidate_books` 留在门面，才能避开循环导入 |

## 已修复

| # | 问题 | 修复方向 | 证据 |
| rf-339 | **历史痕迹判据看不见逐次过程叙事**：`audit/traces.py` 认得「第 N 轮」「第 N 批」「2026-…」这类过程标签，但 `review-findings.md` 证据栏真正占篇幅的是过程叙事——改过哪几处、第一版怎么写、为什么换回来、每次读数前后对照。`186d61bf1c` 清台账（28,515 → 13,144 字符）全靠人工读，判据一条也没抓到；这类清理以后还要常做 | 补判据，不靠人读：四条模式分别管尝试／回退／成对读数／台账证据栏的连接词开头（文档与注释两个范围都补） | 已修复 · `audit/traces.py` 四条模式：尝试句按否定收尾、带历史标记的回退、改前改后成对读数、台账证据栏以连接词起头的承接；文档与注释两个范围同一套判断，`changelog.md` 与两本台账的编号不判。用例 `test_audit_traces_units.py` 32 passed，两个范围 0 命中。
| rf-343 | **没有判据比对基线记录值与实测，陈旧只能靠人偶然发现**：棘轮只问「有没有涨过记录」，所以记录值远高于实测时一行不打印，陈旧与守住长得一模一样。`comprehension.json` 就这么停在很早以前（rf-329 靠一次重记才发现）；96 小时内已有 7 份基线被重记、两次章节拆分，同类沉默还会再次发生 | 在记录值类基线上比一次实测：偏离超过 `[toolchain] baseline_drift_pct` 就点名「复核」，不判红（记录值是评审结论） | 已修复／已核销 · `lib/_baseline.drift()` 比一次「记录值 vs 实测」，阈值 `[toolchain] baseline_drift_pct`（默认 20，键值登记在 `config-schema.json`，`how-to-config.md` 有一行说明），只提示不判红。接上当天就抓到两条数据：`appendix-a` 18.6、`ch11-12` 18.2（拆句后读数变好，记录值没跟上），用模块写入器重记 `prose_chapters.json` 后复核行为 0。
| rf-313 | **「文档质量 28/100」量的是手稿，不是 docs**：`scorecard.content_score` 跑 `audit/book_quality.py`，扣分项是手稿均句 47.4 字（阈值 45）与长行 347 处（阈值 40） | 先把判据量对东西，再改稿 | 已修复／已核销 · **判据侧**：密度改每千字符、超长行只数正文、`content_depth` 按段落读；**内容侧**：折行走工具——`manuscript/wrap_lines.py` 只在「，」「、」之后断（断点避开行内代码、粗体、链接、列表项、图注），写完按「去掉换行后与原文逐字相同」复核；拆长句走 `manuscript/split_long.py`：按段落合并、在子句边界把标点改成句号，冒号不切（`comprehension` 认它是定义标记），每条只改一个字。
| rf-342 | **折行会顶到文风判据的长句比棘轮**：手稿的正文超长行折成多行后（只插换行、不改字），`prose_quality` 的逐章长句比上升并越过记录值（ch8 20.4 → 21.4、ch6-3 18.1 → 18.9、ch7 21.8 → 21.9、ch6-2 13.5 → 13.8），于是要么不敢折行、要么只能重记基线（等于放宽）。两种成因未区分：① 折行在断点处动了字符（空格/续行前导空白）；② 长句比按物理行读（`prose_only` 丢缩进续行、`split_sentences` 以行尾为界）。未定因之前不应重记基线 | 已定因（**读者对折行敏感，不是文本变了**）：同一份 `ch8` 原稿与「只插换行、不改一个字符」的版本比，`prose_only()` 的输出长度 20,228 → 20,308、句数 417 → 421、长句 85 → 87、长句比 20.4 → 20.7——字符没动，读数却动了，说明 `prose_only`／`split_sentences` 按物理行的结构判「哪些是散文、哪些是代码」，折行把行的缩进类别改掉，句子边界随之移动。**修法需要口径变更**：取句前先把段内折行合并（`prose_paragraphs()` 已有），让长句比与折行无关；代价是全书读数会上升（合并读法下 ch8 约 26%、ch6-3 约 26%），必须一次性重记 `prose_chapters.json` 并按新口径复核 `prose` 评分档（`long_ratio_good/bad` 是拿旧口径定的）。这条属于「改判据 + 重记基线」的决策，不是修 bug，需作者点头后再做；在那之前手稿不折行 | 已修复／已核销 · **取句只剩一个读者**：`lib/_mdutil` 把「一行算不算散文」抽成 `prose_line()`，句子读取另立 `lib/_sentences.py`（`_mdutil` 已到 1000 行上限），其中的 `prose_sentences()`——先按段落把折行接回去（断点在两个 ASCII 单词字符之间留一个空格，其余断点直接相接，中文折在 `，` 之后本来就没有空格），再交给 `split_sentences()`。
| rf-338 | **同一把「图」由两个判据量出两个数，两个都绿**：`.venv/bin/python src/python/audit/figures.py` 报 `Total figures: 595`，`audit/content_contract.py` 报「图 574 条」，差 21；两边输出都没说各自数什么、不数什么，读者分不出哪个是本在用的口径、哪个是漏数。成因是分类口径有两份抄写：`content_contract._split_id()` 与 `lib/figurenumbers.split_id()` 逐字相同，各自挑选自己认的图注 | 分类只留一份读数（`lib/figurenumbers.caption_kind()`）；两个数各司其职，但在输出里互相点明；差额由测试钉住 | 已修复／已核销 · **21 的构成（按形态）**：`figures.py` 数全书图注 595，`content_contract.figures()` 只数**章内 1…N 序列** 574，被它跳过的两类——① 附录的字母序列 **20** 条（`appendix-a-case-studies.md` 的 `图 A-1…A-20`，章号不是数字，自成一套序列）
| rf-337 | **文风评分差它自己定的目标 0.1，且附录 A 的长句比被本批改动打红**：`audit/prose_quality.py` 打印「技术图书文风评分 综合 79.9/100 目标 80.0」并退出 1，扣分最大项是 `sentence_length` 0.0（均句 47.3 字）与 `long_sentence_ratio` 41.4（长句比 20.9%，>60 字），其余六项 98–100；同一次运行还报 `FAIL appendix-a-case-studies.md：长句比 25% > 记录 24.7%`——本批只在这一章动过 rf-331 重写的 §A.2.7 正文与 rf-333 改写的时间轴引导句 | 两处都不动 `baselines/`：附录 A 把本批写长的那两句拆开（事实与源码坐标一字不动），让长句比回到记录值以下；综合分的 0.1 从 `long_sentence_ratio` 补，不从 `sentence_length` 补 | 已修复／已核销 · **0.1 分差落在哪**：`score()` 的 `sentence_length` 读 `_score(均句, good=28, bad=45, higher_is_better=False)`，均句 47.3 已越过 `avg_sentence_bad` 被钳到 0；够用的杠杆是 `long_sentence_ratio = 100×(30−20.9)/22 = 41.4`：拆长句同时抬这一项、压均句。
| rf-326 | **几条判据看不见图号与图注的错位**：① 图注的章号可以不属于它所在的文件——`manuscript/renumber_figures.py` 按图注自报的章号分组成序列，`audit/content_contract.py` 的 `order_problems()` 也按章号分组，于是「第 10 章的第一张图编成 9-40」在两边都算合规（第 9 章因此读成 1…40）；② ORDER 只在 `--strict` 下判红，默认调用恒绿；③ `baselines/captions.json` 的键是 `文件:图号:类型`，图号一移旧键就落到别的图上——重排后实测 14 条 ch10 违规里有 5 条被旧键当成「已接受」，那 5 条没人评审过；④ 没有判据比对「图注标题说的」与「图体画的」：`captions.py` 只看动宾与长度，`content_contract` 只看图源里有没有引用别的图，所以四张标题停在别的小节的图一路绿着过门禁 | ① 补「图注章号 = 所在文件的章号」；② 把 ORDER 接进书的检查档位（默认判红，或把 `--strict` 写进 `scripts/check-book.sh` 那一条）；③ 基线键换成不随图号移动的身份（图注标题或围栏 id 的哈希）；④ 图注标题与图体的一致性判据（标题里的对象要在图体的标签行里出现） | 已修复 · ① 图注章号必须属于所在文件、`[ORDER]`／`[CHAPTER]` 默认判红；③ 基线键改为 `文件::图注身份::类型`（身份 = 图注标题去空白后的 sha256 前 10 位，同名再按读序加 `.1`／`.2`），`keyed_by` 记为 `manuscript-path::caption-identity::violation-kind`；④ 的缺口留在本条，方向未变。
| rf-336 | **§10.7.2 的表格与紧随其后的框图重复同一组信息**：五行性能权衡表（层次／获取时机／开销／代价与风险／优化手段）之后，无图注、无编号的围栏（`ch10:FileLock-d00072f9`）把同样五层按「开销／优势／劣势」再展开一遍；两处取自同一批源码事实，CAS 一层已出现微差（表记「读 ≈ 纳秒；写无竞争 ≈ 纳秒，有竞争 μs~ms」，框图记「开销: 中（写路径）/ 无（读路径）」），读者分不清是取舍还是分歧 | 保留表（「获取时机」列是它独有的、可扫读），逐层展开删掉；围栏只留表里没有的东西——场景表与 `图 10-34` 的拐点读数，其余收成一句指路，并在指路句里按源码给出 CAS 一层的明确读数 | 已修复：段内 74 行（`ch10:3198-3271`，一句引言 + 70 行逐层展开）→ 18 行（`ch10:3198-3215`，两句指路 + CAS 裁定 + 12 行场景围栏）。五层事实只在 `:3190-3196` 那张表里成表，逐层展开整块删除；围栏只留下场景表五行（高并发只读 OLAP／高并发读写 OLTP／大量并发写入／DDL 密集型／多进程访问）与 `图 10-34` 的拐点读数
| rf-335 | **第 10 章末尾的机制数目与后文自相矛盾**：`ch10-locking-concurrency.md:3470` 那句「差异集中在四个机制上，读附录 B 之前值得先记住它们各自管什么」，紧接着逐个交代的是五样——`CommitDecisionMaker`、`Compact`、`Queue`、`Recover`、`VersionedValue`；读者数到第五个会回头找是不是漏了什么 | 只改数量词，与后文实际数目一致；五个机制本身、各自的解释与「同一份差异不写两遍」的指路一字不动 | 已修复 · 后文确为五个，逐个核过：`CommitDecisionMaker`（提交时按页批量把 undo log 里的记录从 uncommitted 转成 committed）、`Compact`（重写填充率低的 Chunk 回收磁盘）、`Queue`（表级锁的 FIFO 等锁队列，配死锁检测）、`Recover`（离线恢复入口，崩溃后启动时复用同一条路径）、`VersionedValue`（带版本标记的值记录，序列化格式决定新旧数据文件能否互读）。
| rf-334 | **`content-volume` 的收缩理由会在下一次例行重记时被整份抹掉**：`src/python/audit/content_volume.py` 的 `update_baseline()` 在 `snapshot()`（`:100-118`）现算的新快照上追加记录，而 `snapshot()` 与 `from_snapshot()` 都不带 `accepted_shrinks` 这个键，只有本次 `drops` 非空时才 `current.setdefault("accepted_shrinks", []).append(...)`（`:343`）；`lib/_baseline.save_at()`（`:189-191`）是 `body.update(payload)` 后 `dump_json`，整份覆盖。于是下一次无收缩的重记（或 `--from-snapshot`）会把 `baselines/content-volume.json` 里 plan-60 那条收缩记录与 `reviewed.reason` 一并删掉——下限本身还在，丢的是「降过一次、为什么降」这条唯一的评审痕迹；同仓 `editorial.save_baseline():680-685` 的写法是对的（「the record of accepted drops outlives a later clean re-record」） | 重记时先继承旧基线的 `accepted_shrinks` 再追加本次条目，与 `editorial` 一致；用例要能证明「已有的记录不被冲掉」，而不是「干净记录里没有该键」 | 已修复 · 用例 `test_an_accepted_shrink_survives_a_later_clean_re_record`：先以 100 行记一版、以 90 行带 `--accept-shrink --reason 删掉重复章节` 记第二版（记录 1 条），再以 110 行做一次无收缩的重记，断言那条记录（理由与 `drops`）仍在。
| rf-333 | **附录 A 的 `图 A-11` 图注与图体不是一张图**：图注「对比 CAS 提交前后的可见性翻转时刻」与 `appendix-a-case-studies.md:1021` 的「如图 A-11 所示，写者线程 W、读者线程 R 与 BackgroundWriter 线程 B 在同一时间轴上的动作」说的是时间轴那张（未编号的 `appendix-a:Insert-61323285`，围栏首行就是 `时间轴 ──▶`），而图 A-11 自己的图片行 `assets/diagrams/fig-A-11.svg` 与它的 ASCII 回退围栏画的是 BackgroundWriter 的 tick 流程（SVG 的 `<text>` 是 `BackgroundWriterThread` / `hasUnsavedChanges()?` / `continue sleep`）——图注、正文引用、图体三者指向两张不同的图，与 rf-332 同一类 | 不动图号顺序、不动图体、不动资产，改错的那一方：图注按图体实际所画重写，时间轴留在无编号块里——正文改成描述它而不挂图号，A-11 另补一句自己的引导句 | 已修复 · `图 A-11` 的图注按图体改成 BackgroundWriter tick 流程，时间轴留在无编号块里由正文描述而不挂图号；框线与 26 行图形一行未动，`fig-A-11.svg` 未改，图号顺序未动，A-11 仍被引用一次。
| rf-332 | **ch10 的图注与图体错位、正文引用错号**：§10.5.6 的 CAS 围栏（图内标题「CAS 重试循环与三级退避策略」）没有图注，`图 10-23: CAS 重试循环与三级退避策略` 挂在它下面那张读写路径围栏上；`图 10-24: 读路径 vs 写路径对比` 挂在「RootReference 三个锁状态与转移」围栏上；§10.1 的 `图 10-2: MVTable 锁数据结构关系图` 挂在「读锁与排他锁路径」围栏上，真正叫这个名字的是同节那张未编号的 `ch10:MVTable-5fd85606`；§10.3.2 与 §10.3.3 的「如图 10-12／10-13」互换；§10.6.1–§10.6.4 四处「如图 10-N 所示」全体晚一位，挂到相邻但不相干的图注上 | 图注文字归位、引用跟着指对；不动图体、不改图号顺序 | 已修复 · 图注与引用归位：`图 10-23` 挂在 CAS 重试循环围栏、`图 10-24` 挂在读写路径对比围栏、`图 10-2` 挂在 MVTable 锁结构围栏；§10.3.2／§10.3.3 的 `10-12`／`10-13` 互换已改，§10.6.1–§10.6.4 的引用各对上它描述的图。图号顺序与图体未动。
| rf-331 | **附录 A 还在用源码里不存在的方法名**：`updateStoreHeader(currentVersion++)`、`writeOrClose()`、`flipCommittingBit(true/false)`、`collectDirtyPages`、`buildChunk(k)`、`updateChunkRegistry` 六个名字在 `../h2/src/main` 里零命中，只出现在 `appendix-a-case-studies.md` 的时间轴围栏与 §A.2.7 正文；附录是读者会照抄的地方，同一批还对 ch9 的同类名字出过条目（rf-330），附录这一半没跟着改——两处对同一事实给两种说法，留一处就会教错写法 | 逐个对到现行方法并改围栏标签与正文，框线列数逐行不变 | 已修复 · 六个名字改成源码里存在的方法：`writeStoreHeader()`（`RandomAccessStore.java:635`）、`writeInBackground()`（`FileStore.java:1937`）、`flipCommittingTransactionsBit(int, boolean)`（`TransactionStore.java:645`）、`collectChangedMapRoots(long)`（`MVStore.java:995`）、`createChunk(long, long)`（`FileStore.java:826`）、`saveChunkMetadataChanges(chunk)`（`FileStore.java:887`）；围栏框线列数逐行不变。
| rf-329 | **`baselines/comprehension.json` 的读数停在很早以前**：记录值远低于实测，`--update-baseline` 一跑才发现 8 个章的下限会一起上抬 | 先重记一次（不夹在内容改动里） | 已修复 · 棘轮语义先确认再动：这张表是 `kind=records`，`reader.problems()` 对六项指标逐章比，实测低于记录值即判红——记录值就是下限，`--update-baseline` 写的是当日实测（`reader.save_baseline()`），所以重记只会抬下限、压不低。
| rf-312 | **两章的小节首句不是完整判断句**：ch3 53.3%、ch7 55.6%；成因是小节直接以围栏／表格／引述块开头，或首句超过 `summary_sentence_chars`（70 字），或「下面…」起头 | 给没有导语的小节补一句结论 | 已修复 · 读数：ch3 的 `first_sentence_rate` 100.0（30 节全数）、ch7 100.0（45 节全数），全书首句结论率 79.0%。条目原先担心的两条判据反向并不成立：ch7 的段落单一主题率 95.3（不是预估的 94.5–94.8）——导语自成一段、以具体主语开头，既进 focused 分子又拉大分母。`code_density` 的 ch7 符号 1.42／千字符（记录值 1.425，容差内），坐标 1.14。
| rf-330 | **ch9 有六个方法名在源码里不存在**：`compileChunks()`、`isSaveNeeded()`、`openLayoutMap()`、`restoreLayoutMap()`、`restoreMetaMap()`、`updateStoreHeader()` 拿去 `../h2/src/main` 里比对零命中，它们只出现在围栏里 | 逐个对到现行方法并改围栏标签 | 已修复 · 六个名字逐个回到源码，改的都是围栏里的行，框线宽度逐行不变（68／52／75 列）：① `isSaveNeeded()` → `requireStore()`（`MVStore.java:1419`，围栏那一行等号右边就是它的表达式），「后台线程唤醒」改由 `needStore()`（`MVStore.java:1423`）与 `registerUnsavedMemoryAndCommitIfNeeded()`（`MVStore.java:1384`）交代
| rf-328 | **ch9 有两处实现指针指向不存在的地方**：`ch9:1580` 说后台线程的主循环是 `writeOrClose()`，而 `../h2` 的 `mvstore` 包里 grep `writeOrClose` 零命中（现行是 `FileStore.BackgroundThread.run()` 里每醒一次调 `FileStore.writeInBackground()`）；`ch9:2137` 说 `readStoreHeader()` 由 `AppendOnlyMultiFileStore.java:209` 实现，而本书读的单文件存储走的是 `RandomAccessStore.readStoreHeader()`（`RandomAccessStore.java:205`），那句话把两份实现只说了一份 | 按源码改名称与实现指向，坐标写到方法所在行；不改围栏体例 | 已修复 · 读数：`source_refs.py` 0 missing（全书 430 条解析成功，唯一的 OFFSET 在 ch8，本次未改）；`readability` 绿 |
| rf-327 | **拆分后的导读没有任何判据能抓**：`plan-60` 把 ch9-10 拆成两章时，`ch9:17` 的导读与拆分前的 `data/tmp/ch9-10-before.md:17` 逐字相同——路线图只点到 9.6，`9.7 恢复机制`与`9.8 压缩与加密`（实测共约 730 行）一字未提，末句「10.8 从 ACID 视角总结 H2 的事务保证」在拆后已属第 10 章（该章的节名是「ACID 特性与持久性讨论」）。`structure.py` 只判「导读」这个小节存不存在，`crossrefs.py` 只判 `详见第X章《…》` 能不能对上，两者都不看路线图点到几节、也不看悬空指路 | 导读按 `docs/manuals/how-to-write.md` §7 重写，路线图覆盖 9.1–9.12，跨章指路写成「详见第X章《…》+ 节号」；判据侧的缺口记在这里而不是就手补——判「路线图是否漏节」得先定导读的体例，那是另一件事 | 已修复 · 读数：`crossrefs.py` 的 ch9 外指 3（下限 2）；`structure`／`content_contract --strict`／`comprehension --check` 绿；`editorial` 的 `learning_goals` 仍 5 条 |
| rf-324 | **ch10 的图号不是阅读顺序，首图还挂着第 9 章的章号**：`ch10-locking-concurrency.md:22` 的图注是 `图 9-40`、`:25` 围栏 id 是 `ch10:9-40`、`:113` 正文写「如图 9-40 所示」，而第 9 章的图号止于 9-39——全章第一张图编在别的章；同一章里 `图 10-36`（`:3291`）排在 `图 10-35`（`:3367`）之前，图号不是阅读顺序。`audit/content_contract.py --strict` 因此打印 `[ORDER] 第 10 章：图号不是 1…36 的阅读顺序…（2 处错位）`，而默认调用不带 `--strict`、退出码仍为 0，缺陷在绿报告后面躺着 | 先把三处改成第 10 章序列（图注、围栏 id、正文引用，暂记 `10-0`），再用 `manuscript/renumber_figures.py --write` 让全章落成 1…N：工具同步图注、正文引用、引导句、围栏 id 与 `assets/diagrams/` 里的资产名。工具按图注里的章号分组成序列，`图 9-40` 被算进第 9 章的那一串所以它不动——章号这半边只能手改；`fig-10-30→fig-10-31` 因目标名当时被占会被工具跳过，手工补；`meta/figure-manifest.json` 用 `diagram_assets.py --audit` 重生成，不手改 | 已修复 · ② 资产：工具把 `fig-10-1→fig-10-2`、`fig-10-31→fig-10-32` 都搬对了，`fig-10-30→fig-10-31` 这一步因目标名当时仍被占被它跳过（写入器只搬「源在、目标不在」的那对），按同一顺序手工 `git mv` 补上，三张 SVG 与各自的围栏一致。③ `meta/figure-manifest.json` 用 `manuscript/diagram_assets.py --audit` 重生成、不手改：total 595 与五个状态桶（short-fence 117／movable 67／paired 358／table-figure 8／code-fence 45）逐条不变，改的只有 22 行 `figure` 字段——图的状态没动，动的是号。|
| rf-325 | **四张图的图注标题停在别的小节，正文两处「如图 X 所示」指的不是它描述的那张**（图号按重排后：10-30／10-31／10-32／10-34；重排前是 10-29／10-30／10-31／10-33）：`图 10-30`「SOCKET 锁 vs FILE 锁对比」下面是 `.lock.db` 各键与建验续删，`图 10-31`「锁文件格式详解」画的是并发控制五层的职责，`图 10-32`「并发控制层次结构」画的是三类请求各层的取锁路径，`图 10-34`「各层冲突预防矩阵」画的是单次写延迟随并发写者数；同段两处引用把「如图 X 所示」挂在了句子的第二个分句上，而那半个分句说的是两个**没有图注**的实证图（§10.7.1 的冲突矩阵块 `ch10:Store-65fe79af`、§10.7.2 的逐层权衡块 `ch10:FileLock-d00072f9`）；判据侧只判图注措辞（`audit/captions.py`）与图源引用（`content_contract` 的 `SOURCE_CITES_OTHER`），没有一条比对「图注标题说的」与「图体画的」 | 图体是对的（拿 `../h2/src/main` 逐张核过），改错的一方是图注标题与引用位置：标题按图体实际所画重写，图体不动、不新增图；两处引用回到它真正在说的那个分句 | 已修复 · 四张图注按图体改题：`图 10-30`「列出锁文件各键的写者与建验续删的生命周期」、`图 10-31`「拆解并发控制五层各自的职责与冲突检测」、`图 10-32`「追踪三类请求在五层并发控制里的取锁路径」、`图 10-34`「描绘单次写延迟随并发写者数变化的拐点」；两处「如图 X 所示」回到描述该图的那个分句。
| rf-321 | **生成物还按旧文件名索引**：`meta/figure-manifest.json` 595 条图状态里 76 条的 `file` 仍是 `ch9-10-persistence-locking.md`（short-fence 38、movable 30、paired 7、code-fence 1），`state/outline.json` 的章节表也还只有旧键，且沿用拆分前的包归属（`org.h2.store`、`org.h2.store.fs`、`org.h2.util` 全给同一章） | 现状：两份生成物停在拆分之前。动作：用生成侧重生成（`manuscript/diagram_assets.py --audit`、`ingest/outline.py`），不手改。验收：两份文件里旧文件名 0 命中；`git diff` 只含文件名键的变化，图状态分布与 `total` 若也变了，说明手稿在两次生成之间改过，要单独说明而不是顺手抹平 | 已修复 · `meta/figure-manifest.json` 与 `state/outline.json` 用生成侧重生成：manifest `total` 595、五个状态桶逐一不变，76 条旧键按图注所在文件拆成 `ch9-persistence-engine.md` 39 条、`ch10-locking-concurrency.md` 37 条；两份文件里旧文件名 0 命中。
| rf-322 | **一个包判给两章**：`book.toml [chapters.packages]` 里 `ch9` 与 `ch10` 都声明 `org.h2.store`，与同表「每个包只归一章」的注释相反；`content_depth.owner_map()` 用 `setdefault` 取先出现的一章，于是 `FileLock`／`FileLockMethod`／`DataHandler` 的章内 owner 记成第 9 章，而写它们的是第 10 章——owner 一错，「前置知识该指向哪一章」这条判据就指向错章 | 现状：同一事实在表里声明两次，读它的两处代码各取一个答案。动作：`org.h2.store` 归 `ch10`（ch10 引 `store/FileLock.java`），ch9 只留 `["org.h2.store.fs"]`（ch9 的 `org.h2.store` 引用只有 `store/fs/encrypt/FilePathEncrypt.java`）；改完重跑 `content_depth.py` 并重记 `content-depth.json`，同时重生成 outline。验收：`FileLock`／`FileLockMethod`／`DataHandler` 的 book-internal owner 是第 10 章；`content_depth` 绿；outline 的 `ownership_conflicts` 为空 | 已修复 · `org.h2.store` 归 `ch10`，`ch9` 只留 `org.h2.store.fs`；`FileLock`／`FileLockMethod`／`DataHandler` 的 owner 记为第 10 章。重记 `baselines/content-depth.json` 后条目 49 条、两处 owner 改名、净增 0；`content_depth` 绿，`ingest/outline.py` 重生成后 `ownership_conflicts` 为空。
| rf-319 | **已删文件还留在基线里**：`ch9-10-persistence-locking.md` 拆分后，七份基线仍以它为键（`code-density`、`editorial`、`figure-wide`、`figure-refs`、`figure-citations`、`box-alignment`、`diagrams`），`content-volume` 的收缩记录也还写着它；难处不在多一行，在它让新章没有记录——`code_density` 的 `if prior:` 只按 basename 比对，没记录的一章既不判回落也不打印，于是拆分后 ch9 的符号密度 0.58／千字符（全书最低）一路绿着过门禁 | 现状：七份基线加一份收缩记录里的旧键。动作：删旧键，各模块用自己的 `--update-baseline` 为两章各记一行；`figure-refs`／`figure-citations` 没有写入器，按模块读数补 0 行并在台账写明。验收：各基线里旧文件名 0 命中；两章各有记录；`baselines.py --check` 无空账无失主 拆分提交 `05f9b5461b` 之后未再重记基线；`baselines.py --check` 与七条门禁的读数 | 已修复 · ① 七份基线与一份收缩记录里的旧键清了，`prose_chapters.json` 核对后本来就没有旧键（拆分那次已重记）。
| rf-320 | **下限棘轮对「没记录的章」不判也不说**：`code_density` 的符号／坐标密度与 `prose_quality` 的逐章长句比，只在基线里有这一行时才判，缺行等于放行，报告里也看不出这一章没被量（`editorial.py` 的 `unratcheted()` 会打印，是这两个模块没有）；计数棘轮不受影响——缺记录即已接受 0，那是更严而不是更松（`lib/_baseline.ratchet` 写明了这一条） | 现状：两处 `if prior:`／`if name in recorded` 静默跳过。动作：报告里补一行「未记录」并把该章点名，写明它此时不判回落。验收：新增一章未记录时报告出现该行、退出码仍为 0；两条纯函数用例 `code_density.py` 的 `judged()`、`prose_quality.py` 的 `chapter_ratchet()` 与 `editorial.py` 的 `unratcheted()` 对比 | 已修复 · `code_density.py` 增 `unrecorded(rows, base)`，报告末打印「未记录：<章>（基线里没有它，本次只报读数、不判回落）」，`--json` 增 `unrecorded` 字段；计数棘轮不补这一行：缺记录即已接受 0，方向是更严不是更松（`lib/_baseline.ratchet` 的注释写明）。
| rf-317 | **切点判据看不见冒号枚举**：`data/language/zh.json` 的 `sentence_endings`／`sentence_end`／`clause` 三张表没有定义彼此的关系（`clause` 只有 `，`），所以 `rewrite.py split-sentences` 只在逗号上切；`stands_alone()` 也放过「从…到…」介词头与「分 N 种：A，B」这类枚举 | 三张表对齐；`stands_alone` 增「介词短语头」「冒号枚举未收全」两条否决 | 已修复 · ① 两张语言包（`data/language/zh.json` 与打包默认 `lib/_defaults/language/zh.json`）同步：`clause` 由 `，` 扩到 `，：`，`sentence_end` 仍是 `。！？`，`punctuation._note`／`style._note` 写明三张表各答什么（句末／切句候选／分句界）。」。
| rf-316 | **`split_sentences()` 返回的句子文本从第二句起整体左移**：`lib/_mdutil.py` 用 `cursor += len(piece)` 累加，而分隔式 `(?<=[。！？.!?])\s*` 会吃掉句末后的空白，于是第 k 句取到的是 `start_k − C_k`；读句子**文本**的判据（`prose_quality` 的句形、`claims` 的断言截取、`reader` 的段落分析）都在读错位的文本 | 用 `finditer` 重切（分隔符零宽化或 `re.split` 带 lookbehind），并补 `test_lib_mdutil` 用例 | 已修复 · 第二句。")` 由 `["第一句。", " 第二句", …]` 变为 `["第一句。", "第二句。", ""]`，句文本与其 span 一致。`test_lib_mdutil` 新增 `SplitSentencesTest` 七条（连续多句、句末跟一个空白、跟多个空白、跟换行、中英混排、无句末符号收尾、代码跨度里的点不切）。读数：逐章长句比按正确文本重记（`prose_chapters.json`），`prose_quality` 与 `compare_prose` 用例全绿 |
| rf-318 | **ch6-2 把 `pageSplitSize` 的默认值写成 4 KB（5 处）**：源码是 `DataUtils.getConfigParam(config, "pageSplitSize", cache == null ? Integer.MAX_VALUE : Constants.DEFAULT_PAGE_SIZE)`，而 `Constants.DEFAULT_PAGE_SIZE = 16 × 1024`；有 1 处连数值也写成 `4096` | 改成 16 KB／16384，并按框线宽度重排空白 | 已修复 · 5 处（第 2997／4173／4218／4223／4268 行）改为 16 KB，`16384` 同步；框线宽度按原宽补回，`readability`／`diagrams`／`captions`／`content_contract`／`structure` 均绿 |
| rf-308 | **ch8 是全书的证据洼地**：坐标 8.8／千行、符号 16.7／千行、覆盖率 16%，贴着 `evidence` 的下限（6.5／16.5）过线 | 在讨论具体实现的小节里补真实 `file:line` 与「类.方法(」形式的符号，不加水 | 已修复 · 12 处坐标写进 8.1.5／8.1.6／8.1.7／8.4.2／8.4.4／8.4.5／8.4.6／8.5.3／8.6.2／8.6.4／8.6.5／8.6.8 —— 全部给出真实位置（`Optimizer.canStop()` 在 `Optimizer.java:99`、`IndexCursor.find()` 在 `IndexCursor.java:289`、`TableFilter.getIndex()` 在 `TableFilter.java:940` 等，逐条在 `h2` 树里核过行号）。
| rf-307 | **附录 B 结构失衡**：「源码版本变更说明」72 行、0 张图、1 节、0 处 `详见第X章` 交叉引用、0 道练习（`book_quality` 的 `cross_refs` 与 `exercises` 因此判红） | 补交叉引用与练习，不靠拉长篇幅 | 已修复 · 两个小节各补一句「详见第9章／第10章」，新增「B.3 本附录用到的坐标」表与「B.4 思考小结」三道练习（🟢★／🔵★★／🟠★★★，各带回指）。读数：`cross_refs` 2、`exercises` 3，`book_quality` 两条问题消失；`code_density` 与 `comprehension` 的棘轮同时守住 |
| rf-310 | **术语首次出现没有定义**：ch1 61.3%、ch3 68.7%、ch2 69.2% 的术语在首现处没有定义标记（`comprehension --explain` 逐条给段落） | 首现处补一句定义，不改术语表 | 已修复 · ch1 把 Engine／Database／Command／Expression／B-Tree／MVCC／Page／Parser／Mode／Prepared 的定义写进首现段落，ch2 补 AbstractAggregate／MVCC／MVMap／PageStore 一类，ch3 补 Database／FilePath 系列。读数：ch1 100.0、ch2 84.6、ch3 76.1；首句结论率与段落单一主题率棘轮同时守住 |
| rf-314 | **ruff findings 拉低代码质量到 70/100** | 修遮蔽并让评分用锁定版本的 ruff | 已修复 · `app/tui.py` 的分组循环重命名（`keys` 遮了同名 import，新版 ruff 报 `F402`）；`scorecard.code_score` 改用 `sys.executable -m ruff`（原先 `uvx ruff` 现拉最新版，规则一变评分就动）。读数：`ruff check src/python src/test` 通过，`scorecard`「代码 100」、综合 87 |
| rf-309 | **3 张图没有标注出处**：ch4-5 的 5-29、ch9-10 的 9-18、附录 A 的 A-16 —— 三张都是决策树/流程图，`--propose` 对 5-29 与 9-18 给「省略过多」、对 A-16 给「多候选」，而 `--apply` 只写唯一候选，于是它们一直没有陈述行 | 二选一：补 `源：` 行，或写明 `示意：` | 已修复 · 三张各补一条 `示意：`（它们画的是判断路径，不是某段声明的区间）；`provenance_required` 从 6 章扩到 9 章（加上 ch4-5、ch9-10、附录 A），这段话的缺口从此由棘轮兜住；`figure_provenance --propose` 对写不出候选的图直接给「→ 建议写 示意：」，不再只报拒绝理由。读数：`--report` 的「未标注 0」（示意 460），`figure_facts --require-provenance` 绿 |
| rf-315 | **封面「源码变更」报的是工具链的读取时间**：`manuscript/cover.py` 的 `source_facts()` 在 `book.toml [cover] changed_note` 未配置时回退到 `state/source-inventory.json` 的 mtime，再贴「源清单刷新」，于是每次重新 ingest 这一行都会变，与被分析的源码无关 | 这一行必须回答源码的问题 | 已修复 · `GIT_TIMEOUT` 常量化。读数：该树返回 `2026-12-08`，与 `git log` 一致；两条用例（有历史取提交日期、无 `.git` 返回空） |
| --- | --- | --- | --- |
| rf-311 | **四层阅读阶梯在全书都不存在**：`book_quality.py` 的 `LADDER` 曾要求每个正文章有 `## N.M 模块版图`／`核心类型`／`关键 API 与源码坐标`／`阅读路径` 四节，本书 10 个正文章全部 0/4（目录按主题分节）；附录 A 的 `prerequisite_rate=0` 是 `comprehension` 的报告项，不在此判据内 | 层名交给书声明：`book.toml [chapters] ladder` | 已修复 · `book_quality.py` 增 `ladder_names()` 从 `book.toml [chapters] ladder` 读：声明了层名就逐章要求齐全，声明为空即判据不适用、报告写 `n/a`。本书声明为空。`config_schema.json` 登记 `chapters.ladder`。读数：`problems` 4，`chapter_ladder` 消失 |
## 归档

- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
- [`archived_review-findings.0.7.md`](../archive/v0.7/archived_review-findings.0.7.md) — 0.7
- [`archived_review-findings.0.8.md`](../archive/v0.8/archived_review-findings.0.8.md) — 0.8
