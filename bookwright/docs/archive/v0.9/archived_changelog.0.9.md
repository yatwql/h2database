> 涵盖版本：0.9
> 归档时间：2026-12-15
## [0.9]

- **并行成了 POSIX 能力，Windows 走串行**：`_parallel.test_workers()`／`page_workers()` 在 Windows 返回 1，`check_runner` 因此不拼 `-n`；`lib/_proc` 的进程组按平台分支（POSIX 会话 + `killpg`，Windows `creationflags` + `proc.kill()`）。只能上 Windows 才能验的三条记在 `testplan.md` §1.4。
- **台账表格形状有了判据**：`audit/plan_coverage.py` 比对每行单元格数与表头，一行把内容挪进隔壁列即按文件与行号报；首次运行就抓到 `review-findings.md` 里被吞掉的一条 rf。
- **验证顺序写进 testplan**：便宜的先跑（单章/单用例 → 四问 → 全集），`make.py deliver`／`make.py print` 这类两三个分钟的渲染只在最后跑一次；改步骤表先跑静态判据（`test_toolchain_contract`）；台账改完先校验形状。
- **产物与正文同版可判**：`render/artifact_manifest.py` 在交付末尾记下正文摘要与产物清单（`dist/artifacts.json`），`artifact_freshness` 比对摘要，产物来自别的正文即点名；还没交付过的检出不算失败。
- **长块有了棘轮**：`audit/readability.py` 对超过 80 行的图／代码块按文件计数并记进 `baselines/block-length.json`，只许降；本次记录 7 块。
- **交付链恢复**：两版的 CJK 空格比按重记的读数（交付版 0.042、印刷版 0.029）通过，`make deliver` 与 `make print` 都产出新产物。
- **提交按域拆开**：`core/commit_domain.py` 把暂存路径映射到六个域（工具链代码／测试／配置／文档、书籍、基础设施），`pre-commit` 跨域即拒绝；`changelog.md` 与 `folder.md` 随任何域同行。
- **每个域跑自己的那一档**：`docs/managements/testplan.md` §1.3 是域 × 路径 × 必跑 × 可跳过 × 量级的唯一权威。
- **判据读物表**：八条判正文的门禁在模块顶部声明 `READS`（读的单位、认作标记的字符、记录值基线、重记写入器），`audit/judgement_map.py` 汇成 `technical.md` §4.5 的表并进 `make.py check`，缺声明或表过时即红。
- **书籍内容的流程归书**：`bookctl new` 生成 `<书>/meta/content-process.md`（模板在 `lib/_defaults/`），这本书先跑哪几步由它自己写。
- **内容改写的两个工具**：`manuscript/wrap_lines.py` 折行（只在「，」「、」之后断，避开行内代码／粗体／链接／列表项／图注）、`manuscript/split_long.py` 拆长句（子句边界改句号，冒号不切），写完都提示先跑 `scripts/check-content-edit.sh`。
- **取句与折行解耦**：句子读取在 `lib/_sentences.py`，`prose_sentences()` 先把段内折行接回去再切句，折行不动任何读数；`baselines/prose_chapters.json` 按新口径记录，`[prose]` 的 `long_ratio_good`／`long_ratio_bad` 为 9／31（`lib/_defaults/style.json` 同）。
- **基线陈旧有判据**：`lib/_baseline.drift()` 比「记录值 vs 实测」，偏离超过 `[toolchain] baseline_drift_pct`（默认 20）即打印「复核：」，不判红；`prose_quality`、`code_density`、`comprehension` 已接线。
- **手稿读数**：正文超长行 31（阈值 40 内，余下为列表项）、均句 44.5（阈值 45）、长句比 16.2%，`book_quality` 全部达标、`prose_quality` 综合 83.5。
- HTML 渲染器改为**一段一个 `<p>`**：原先每个非空正文行各成一段，手稿是硬折行的，成书里每处折行都变成 0.8em 的段落距；段落边界取 `_mdutil.prose_paragraphs()`，行内标记拆到 `render/inline_md.py` 守住模块行数预算。
- **章长判据改由书声明**：`book.toml [quality] chapter_lines` 按非空行给区间（未声明才退回 `style.json` 的默认值并在报文里写明），另叠一条增速棘轮，相对 `baselines/chapter-lines.json` 的记录值只许长 10%——定宽区间挡腰斩与暴涨，棘轮挡「还在界内但缓慢变胖」。
- 历史痕迹判据覆盖**逐次过程叙事**：`audit/traces.py` 四条模式（尝试句按否定收尾、带历史标记的回退、改前改后成对读数、台账证据栏以连接词起头的承接），文档与代码注释各一套；单次读数、描述今天行为分支的回退、成段散文里的承接、`changelog.md` 与两本台账的编号都不判。

- 两个报「图」的判据不再各自量一个数：`audit/figures.py` 报 `Total figures: 595`、`audit/content_contract.py` 报「图 574 条」，差 21，而两边的输出都没说各自数什么、不数什么。差额按形态有名字——**章内 1…N 序列 574**（`content_contract` 判的就是这一类）、**章内字母变体 1**（`图 6-72b`，插在已有号码之后）、**附录的字母序列 20**（`图 A-1…A-20`），595 = 574 + 1 + 20。分类只留一处读数 `lib/figurenumbers.caption_kind()`：`content_contract` 删掉自己那份 `_split_id()` 副本（六个调用点改读 `figurenumbers.split_id`，行为不变），`figures.py` 在总数后打印 `by class: chapter series · lettered variants · appendix`、`--json` 同步多出 `counts`，`content_contract` 的首行点名自己只数章内序列并指到 `figures.py` 的全书数。等式由 `FigureCountParityTest` 两条用例钉住；`testplan.md` 的两行判据与 `technical.md` §4.5 写明各自数什么、不数什么（rf-338）。
- 文风评分 79.9 → 80.4，附录 A 的长句比回到记录值以下：0.1 分的缺口不在 `sentence_length`（均句 47.3 已越过
  `avg_sentence_bad` 45 被钳成 0，跨它要把 11 章章均值压到 45 以下，那是 rf-313 的账），而在
  `long_sentence_ratio`（41.4）。拆开第 10 章十四条最长的句子（每条只加句号、把后半从句起成一句，事实、源码坐标与
  「如图 N 所示」的引导关系一字未动），该章长句比 34.9% → 26.1%、全书 20.9% → 20.1%、均句 47.3 → 47.0。
  附录 A 把本批被 rf-331／rf-333 写长的两句拆开，131 → 129 长句、25.0% → 24.5%，记录 24.7% 未动（不靠重记基线抹平）。
  读数：`prose_quality` 退出 0，`readability`／`evidence`／`claims`／`structure`／`content_contract`／`captions`／
  `comprehension --check` 全 0，`check-book.sh --no-build` 33 步全绿（rf-337）。
- 图注与图体必须共有一个实词（新读法 `BODY`）：图体的词取围栏里读者看得到的标签行、图自己的 `示
  意：` 行与该图的 SVG 文字，`源：`／`省略：` 不算。全书首次跑出 22 条——图注说 `begin`、图体画的是
  `Insert.update()` 一类——按 rf-332 的手法把这 22 条图注改成图体真正画的东西，改后 0 条。
- `baselines/captions.json` 的键换成图注自己的身份（`文件::图注标题摘要::违规类型`），
  不再是图号：图号是位置，一章重排一次，旧键就落到另一条没人评审过的图注上。
  同一文件里同名图注按读序加序号区分；存量按写基线那次提交的图号一次性迁过来，439 条
  各自落到自己的图注上，没有一条把「已接受」让给别的图注。

- 图注的章号必须属于它所在的文件：重排工具与 `content_contract` 原先都按图注**自报**的章号分组，于是「第 10 章的第一张图编成 `图 9-40`」在两边都算合规——第 9 章因此读成 1…40（正好就是阅读顺序）、第 10 章读成 1…36，而重排工具还会把它改写成第 9 章的下一个号：另一章的序列在决定这个文件的号码。章号改由 `book.toml [chapters]` 决定（`numbering`；续写的 `ch6-2`／`ch6-3` 经 `coverage` 继承同一章，一个章号因此可以跨三个文件连成一串），`lib/figurenumbers.chapters_by_file()` 是重排与判据共用的那一份读数。重排侧：不属于本文件的图注不进任何序列、保留原号由 `verify()` 报出，计划不通过即不写；判据侧新增 `[CHAPTER]` 一类。本书 574 图仍 0 个图号会改、`图注章号 0 处`（rf-326 ①）。
- `content_contract` 的 `[ORDER]` 与 `[CHAPTER]` 默认就判红，不再等 `--strict`：本书的常规检查（`scripts/check-book.sh` → `make.py check --category content`，CI 的 `book-h2-source-code-analysis-content.yml` 跑的是同一条）调用时不带 `--strict`，于是「图号不是 1…N 的阅读顺序」这类问题默认恒绿——R1 评审正是踩到这个假象。改成在 `main()` 里与引用棘轮并列判红，图源、距离、悬空引用几类仍等 `--strict`。没有在每个入口加开关，是因为 `check-book.sh`、workflow 与 `check_runner` 的手稿档都经 `make.py` 同一张步骤表，一处严一处松的口子不存在；`scripts/check-book.sh --no-build` 33 步全绿（rf-326 ②）。
- §10.7.2 的表格与它后面的围栏不再说两遍同一组五层权衡：逐层展开（70 行）删掉，围栏只留表里没有的场景表，其余收成一句指路；CAS 一层两处读数本有微差，按 `MVMap.tryLock()` 给出明确答案（读一次 `AtomicReference.get()`、写无竞争一次 CAS，都是纳秒；越过 `CPU_COUNT` 才 `yield()`、再往后 `lock.wait(1)` 才有 μs~ms），并把只在这张围栏里出现过的两个读数（`.lock.db` < 1KB、公平锁的上下文切换来源）并回表内而不是随围栏一起丢掉（rf-336）
- 两条 R1 评审的 P2 收进台账：§10.7.2 的性能权衡表格与紧随其后的无编号框图给出同一组五层信息，且两处已出现微差（CAS 一层表格记「写有竞争 μs~ms」、框图记「中（写路径）」），登记为待处理（rf-336）；`review-findings.md` 的「在办 N 项」也按 H2 表的实际行数由 1 改为 5，并删掉只在已归档的 v0.8 台账里、且早已修好的 `rf-304`／`rf-303`⑥ 引用。
- 第 10 章末尾的机制数目与后文对上：那句「差异集中在四个机制上」接着逐个交代的却是五样（`CommitDecisionMaker`、`Compact`、`Queue`、`Recover`、`VersionedValue`），读者数到第五个会回头找漏了什么；只改数量词，五个机制各自的解释、附录 B 的指路与「同一份差异不写两遍」的一句一字未动（rf-335）。
- 附录 A 的 `图 A-11` 改回它自己画的东西：图注「对比 CAS 提交前后的可见性翻转时刻」与正文「如图 A-11 所示，写者线程 W、读者线程 R 与 BackgroundWriter 线程 B 在同一时间轴上…」说的是它上面那条时间轴（未编号块），而 A-11 的图片 `fig-A-11.svg` 与回退围栏画的是后台写入线程每次 `tick` 的 `hasUnsavedChanges()` → `tryLock` → `store(syncWrite=false)` 落盘路径。图注改为「拆解后台写入线程每醒一次的判定与落盘步骤」，围栏里的 `示意：` 行同步；时间轴仍是无编号块、由正文描述，A-11 自己的引导句补在两者之间。图号顺序、图体与资产一个没动（rf-333）。

- `content-volume` 的收缩记录不再被下一次例行重记抹掉：`--update-baseline` 只在本次有收缩时才把 `accepted_shrinks` 追到新快照上，而 `snapshot()`／`from_snapshot()` 都不带这个键，写入器是整份覆盖——于是一次无收缩的重记就把 `baselines/content-volume.json` 里那条拆分记录与 `reviewed.reason` 一并删掉。改成重记时先继承旧基线的 `accepted_shrinks` 再追加本次条目（`editorial.save_baseline()` 一直是这么写的），用例补一条「先接受一次收缩、再做一次干净重记，记录仍在」（rf-334）。

- 第 10 章十余处「如图 X 所示」与三条图注重回它们真正描述的那张图（框线与图形行一字未动——只有两张新挂上图的围栏补了一条 `示意：` 说明行，图号仍 1…37 严格递增，三张 SVG 一个没动）：`图 10-23: CAS 重试循环与三级退避策略` 从 §10.5.7 的「读与写各走哪几步」搬到 §10.5.6 的 CAS 围栏，`图 10-24: 读路径 vs 写路径对比` 从「RootReference 三个锁状态」搬到真正的读写对比块，两个腾出来的围栏退成无编号详细块（锁状态围栏没有新编号：这一段只有两个号可用，发第三个号就得把后头 13 张整体 +1 并改两张 SVG 名）；`图 10-2` 的标题由「MVTable 锁数据结构关系图」改为它实际画的「拆解读锁与排他锁各自的取锁路径与超时分支」，真正叫那个名字的是同节未编号的那张；§10.3.2／§10.3.3 的 10-12／10-13 对调回来了，§10.6.1–§10.6.4 四处引用各退一位。围栏 id 因图注换挂点重盖 4 块，`baselines/captions.json` 用模块写入器重记（440 → 439）（rf-332）。

- 附录 A 六个同样不存在于源码的方法名回到现行实现：`updateStoreHeader(currentVersion++)` → `writeStoreHeader()`（`RandomAccessStore.java:635`，版本号自增其实在 `MVStore.java:940`）、`writeOrClose()` → `writeInBackground()`（`FileStore.java:1937`，调用点 `:2360`）、`flipCommittingBit(true/false)` → `flipCommittingTransactionsBit(txId, bool)`（`TransactionStore.java:645`，调用点 `:595`／`:639`）、`collectDirtyPages` → `collectChangedMapRoots(version)`（`MVStore.java:995`）、`buildChunk(k)` → `createChunk(...)`（`FileStore.java:826`）、`updateChunkRegistry` → `saveChunkMetadataChanges(chunk)`（`FileStore.java:887`）与内存里的 `chunks.put(c.id, c)`（`:1506`）。时间轴围栏的框线仍 84 列，t6 那一段由两行拆成三行——原来的两行各把两步压成一个不存在的名字，且把写头排在登记 Chunk 之后，与源码相反；§A.2.7 的正文按 `writeInBackground()` 重写（rf-331）。
- 读者侧棘轮不再是一条已经失效的底线：`baselines/comprehension.json` 改用模块自带的 `comprehension.py --update-baseline` 重记（不手写数字），14 章里 12 章的 19 个数值被抬到实测（`updated` 2026-12-10 → 2026-12-12）。抬超 5 个点的五章：ch1 的 `term_defined_rate` 61.3 → 90.3、ch2 68.6 → 84.6、ch3 的 `first_sentence_rate` 53.3 → 100.0、ch5 的 `excerpt_explained_rate` 0.0 → 100.0、ch7 的 `first_sentence_rate` 55.6 → 100.0；另 ch10 的 `figure_referenced_rate` 97.3 → 100.0 是 rf-324 修好后一直没跟着重记的那一条。记录值就是下限，从这次起改内容不得低于新值（rf-329）。

- 第 3 章与第 7 章剩下 30 个小节各补一句有判断的导语，两章的首句结论率同时到顶：ch3 66.7% → 100.0%（30 节）、ch7 55.6% → 100.0%（45 节），全书 72.3% → 79.0%。ch3 的十节此前以 `**路径**`／`**关键类**` 表头开篇，ch7 的二十节此前以 `源码位置：`、图注、围栏或「下面这段代码」开篇；导语说的是这一节证明什么，不是「本节介绍…」。条目原先担心「补导语会压低 ch7 的段落单一主题率」并未发生：95.1% → 95.3%，导语自成一段、以具体主语开头，既进分子又拉大分母。（rf-312）

- 第 9 章六个在源码里不存在的方法名回到现行实现：`isSaveNeeded()` → `requireStore()`（`MVStore.java:1419`，围栏那一行等号右边就是它的表达式）、`compileChunks()` → `rewriteChunks()`（`FileStore.java:1958`）、`openLayoutMap()` 与 `restoreLayoutMap()` → 布局 map 由 `FileStore.bind()` 建成 `layout = new MVMap<>(…)`（`FileStore.java:281`）、`restoreMetaMap()` → `metaMap = fileStore.start()` 加 `scrubMetaMap()`（`FileStore.java:977`、`MVStore.java:460`）、`updateStoreHeader()` → `writeStoreHeader()`（`RandomAccessStore.java:635`）。同一句里的 `accountForWrittenPage()` 坐标也错了（它在 `Chunk.java:529`，累加 `unsavedMemory` 的是 `registerUnsavedMemory()`），一并按源码重写；围栏行宽逐行不变，`readability` 的框墙错列仍 0 行（rf-330）。

- 第 9 章不再靠降低判据过门禁：拆分后它的符号密度是全书最低的 0.582／千字符，为此 `[evidence]` 的 `min_symbols_per_1000_chars` 降到 0.55。真正缺的不是代码而是「讲」——ch9 有 76% 的行在围栏里，9.2／9.4／9.5／9.6／9.7 五节的代码块之间没有一句能指回源码。逐节补上带坐标的讲解（页头 `type` 位域与 `check` 的三项异或、`getPagePosition()` 的回填与 64 位页指针按位拼装、undo log 就是 MVStore 的 map、两条保存阈值与后台线程入口、紧缩预算的忙闲两档、两份 header 与变长整数、恢复的快慢两条路），每条事实先到 `../h2/src/main` 核行号。读数：符号 0.582 → 0.751、坐标 0.227 → 0.642／千字符，下限回到 0.65（ch9 仍是全书最低的 0.751，次低 ch8 0.872，两章都在线之上），`code-density.json` 按模块 `--update-baseline` 重记，长句比 29.0% → 24.9%（plan-61）。
- 第 9 章的导读不再是合并章原文：路线图由只点到 9.6 改为覆盖 9.1–9.12（补上漏掉的 9.7 恢复与 9.8 压缩加密，共约 730 行），末句「10.8 从 ACID 视角总结」在拆后已属第 10 章，改成「详见第10章《锁实现与并发控制》」并点名节号；`章节要点` 仍 5 条但分别对到写路径、Chunk 生命周期、Page 与页指针、检查点／后台写入／恢复的分工、三级布局与恢复判据。判据侧的对子由 rf-327 记。
- 第 9 章两处实现指针指向不存在或不全的代码，按源码改正：后台线程的主循环不是 `writeOrClose()`（`mvstore` 包里零命中，现行是 `FileStore.BackgroundWriterThread.run()` 每醒一次调 `writeInBackground()`），`readStoreHeader()` 在单文件存储里的实现是 `RandomAccessStore.readStoreHeader()`，原先只写了多文件那一份；同时把页指针表里长度代码 31 的含义由「1 MB」正为「大页，长度取页内 `pageLength`」（rf-328）。
- 四张图的图注改成图体真正画的东西（图体一字未动、未新增图）：`图 10-30`「SOCKET 锁 vs FILE 锁对比」→「列出锁文件各键的写者与建验续删的生命周期」、`图 10-31`「锁文件格式详解」→「拆解并发控制五层各自的职责与冲突检测」、`图 10-32`「并发控制层次结构」→「追踪三类请求在五层并发控制里的取锁路径」、`图 10-34`「各层冲突预防矩阵」→「描绘单次写延迟随并发写者数变化的拐点」。同段两处「如图 X 所示」回到它真正在说的那个分句，指向的是句子里头一个分句所对应的图，不再挂到两个没图注的实证图上。
- 第 10 章的图号落成阅读顺序：首图 `图 9-40`（拆分前那串序列的尾巴）改成第 10 章序列，再经 `manuscript/renumber_figures.py` 把全章 36 个图号整体 +1，图注、正文引用（41 处）、围栏 id、三张 SVG 资产名同步；`meta/figure-manifest.json` 由 `diagram_assets.py --audit` 重生成，595 条图状态逐条不变、只有号变了。`content_contract --strict` 的 `[ORDER] 第 10 章` 因此消失。
- `content-volume.json` 的收缩记录改成可复算的读数：原先那句「was 6642 lines」量的是上一条基线（2026-12-03 的读数 6,642 行／461,828 字节），不是拆分时那个文件的行数——拆分前实测 6,310 行／522,625 字节，拆成 2,841 + 3,468 = 6,309 行／522,253 字节，差 −1 行／−372 字节；把理由里的「总量不变」收成「只对拆分这一步成立」。`thresholds.floor_ratio`（判据容差，随基线记录、改配置要重记才生效）与 `--accept-shrink`（改记录值本身）的分工也写进内容质量方针 §4（rf-323）。
- 拆分后还按旧名字索引的两份生成物按生成侧重生成了：`meta/figure-manifest.json` 的 76 条图状态改由 `diagram_assets.py --audit` 按图注所在文件分成 ch9 39 条、ch10 37 条（total 与五个状态桶一条没动），`state/outline.json` 由 `ingest/outline.py` 重算成两章的包归属，`ownership_conflicts` 为空（rf-321）。
- `org.h2.store` 不再同时判给两章：它归 `ch10-locking-concurrency`（该章引 `store/FileLock.java`），`ch9-persistence-engine` 只留 `[\"org.h2.store.fs\"]`。`content_depth` 的章内 owner 因此从第 9 章改为第 10 章（`FileLock`、`FileLockMethod`、`DataHandler`），基线重记后条目总数不变，只有两处 `no signpost` 的指向换了章（rf-322）。
- 拆分后的旧文件名从基线里清了：七份基线按各自模块的 `--update-baseline` 重记为 `ch9`／`ch10` 两行（`figure-refs`／`figure-citations` 没有写入器，按模块读数补 0），`diagrams.save_baseline()` 也补回了它一直丢掉的 `gate`／`keyed_by` 包封；顺带让「基线里没记录的那一章」在 `code_density` 与 `prose_quality` 的报告里被点名——原先缺一行就等于不判回落，拆分后的新章因此一路绿着过门禁（rf-319、rf-320）。
- 复核 rf-313 的判据侧：密度按每千字符、超长行只数正文两条都已落地，`scorecard` 的「文档质量」由 28 升到 64；剩下的三条扣分（均句 47.3 字、323 条正文超长行、11 个文件的章节长度越界）是手稿侧欠账，逐章折行前面 `claims` 与 `content_depth` 得先按句子判定。
- 语言包的句读三表有了关系：`punctuation.clause` 由 `，` 扩到 `，：`，切句器不在会把句子带走的分句符（本书的 `：`）上下刀，`stands_alone()` 增「介词短语头」与「冒号枚举未收全」两条否决——`从 A 到 B——` 这类无主谓的半句与「分两种：A」这类拆开的枚举不再被提议（rf-317）。`sentence_end` 与 `sentence_endings` 仍各答各的：前者是句末，后者是切句候选（含分句符 `；`），两者的包含关系由测试钉住。
- 句切分按 span 切片：`lib._mdutil.split_sentences()` 原先让游标跟着分得的那一片的长度走，而分隔式已含句末后的空白，于是第 k 句的文本整体左移一句一处空白；现在用 `finditer` 取边界、按 span 切原文，句文本与 span 一致（rf-316）。逐章长句比据此按正确文本重记。
- 一章拆两章：`ch9-10` 5,640 行按天然章界拆成 `ch9-persistence-engine` 与 `ch10-locking-concurrency`，图号不动、围栏 id 换章前缀，七份基线随后重记；ch6-2 把 `pageSplitSize` 的默认值由 4 KB 正为 16 KB（5 处，含一处 `4096`）。
- 密度读数改为每千字符（折行不再自伤），`book_quality` 的超长行只数正文；`ch1-2` 与 `ch6-1` 的长句比据此回落到 17.6%／16.9%。
- 封面「源码变更」改回它本来的问题：取被分析树最后一次提交的日期，而不是 `state/source-inventory.json` 的 mtime——后者每次重新 ingest 都会变，曾让成品写着「源码变更」而源码其实没动（rf-315）。
- 四层阅读阶梯不再写死在工具链里：`book.toml [chapters] ladder` 声明本书用哪四个层名，`book_quality` 逐章要求齐全；声明为空即该判据不适用，报告里写 `n/a` 而不是 `0/4`——目录约定属于书，判定属于工具链。
（开发中；发布时整段迁入 `docs/archive/`。）

## [0.9-dev]（已归档：plan-71…75、rf-378…387）

- **生成块按章声明**（`plan-75`）：`chapters.py --insert-markers` 以前是「骨架给什么就插什么」——一次给 4 个章各插 11–12 块，带来 46 张表、407 处源码坐标、954 处行内代码，而正文只涨 2.0%，附录也会被建议插包表与入口表。`book.toml` 新增 `[chapters.generated_blocks]`：列出的章只插这里点名的块，空列表＝该章不插（附录 A／B 声明为空：包表与入口表是主责章节正文的重复），没列出的章不声明、沿用骨架全量；声明了骨架没有的块名以 2 拒绝。

- **重复句判据也读合并稿**（`rf-385`）：`style.py` 的重复句按手稿读，一句在单个文件里重复、或重复的是生成块为每张图重写的表头与说明句时都不算，而读者拿到的是 PDF 里的合并稿。`audit/book_quality.py` 新增 `merged_duplicates()`：同一份读数（同一去重键、同一 `prose.dup_bad` 上限），合并稿的重复句比进 `merged_duplicate_ratio` 一项，超限即判红并在报文里点名合并稿与句数；没构建过的书没有合并稿，那一项按「缺读数」跳过，不当成干净的 0。

- **摘录重定位从原跨度出发**（`rf-386`）：`manuscript/excerpt.py --repair` 以前从文件头贪心找第一处匹配，一处 12 行的摘录能被改成跨四百多行的引用，改完还得人工再摸一遍行号。现在它先只在原跨度前后 `NEAR_WINDOW` 行里找候选、找不到才通读文件，且候选跨度与旧跨度行数必须相等；一处修不动时进程退 1（那一处不改，其余摘录照旧重定位）。

- **重记产物基线必须写理由**（`rf-387`）：`stability --update-baseline` 把容差带重新画一次是评审动作，但门禁分不清「有意的形变」与「被放过的退化」。现在它要求同时给 `--reason`（写明这次形变来自哪次内容决定），理由连同评审人、时间、提交号写进基线的 `reviewed` 块；缺理由退 2 且不改文件，只给 `--reason` 也不写（它只有一个去处），漂移时的处置行直接给出带理由的完整命令。

- **源码屏第 4 行：预览事实块标记怎么补**（`plan-74`）：13 个正文文件里只有 5 个带 `<!-- generated:* -->`，其余 8 个在源码变更后无法被 `--refresh-facts` 刷新，而唯一的出路是 `--force` 整篇重写。能力其实一直在 `ingest/chapters.py --insert-markers` 里（落点由 `factblocks.suggest_anchor()` 按小节标题算，写入前备份），缺的是入口：现在源码屏第 4 行（`k`）跑的就是它的**预览**，逐章给出「标记 n/m｜缺哪些」与每个块的落点；`--apply` 仍只在 CLI 上逐章、逐块应用——附录里插包表没有意义，一次按键写 4 块是错的。

- **文档跟此前的菜单与归档改动**（`plan-73` 结项）：`DESIGN-TUI.md` 的菜单树按现状重写（主菜单 7 行、字母键 A/M/E/F/B/C/T、源码屏 G/R/L、质量屏四行、书籍管理多出归档一行），`how-to-use-tui.md` 补归档两屏的按键，`how-to-use-cli.md` 补五个 `archive-*` 动作，并把 `analyze` 的说明改准：默认是「缺文件的章写骨架、已有文件的标记块就地重算」，`--refresh-facts` 才是「只重算、缺文件跳过」。

- **归档副本可列可删了，三个入口都有**（`plan-73`）：`data/archive/<书>/<日期>/` 是每天构建留下的一份手稿与产物副本（gitignored、45 天自动清理），此前只能去文件管理器里数。现在：`bookctl archive-list` 列出日期、含手稿还是产物、文件数、占用与保留天数，`archive-delete --archive-date 2026-12-07` 把一份移进`<archive>/.trash/<日期>-<时间>/`（移而不是删，手动 mv 即可恢复）；TUI 在「书籍管理 › 归档副本」（`5 › 4`）一屏一行、`x` 删除并先问一次；Web 页新增「归档副本」表与同一个删除按钮（`GET /api/archives`、`POST /api/archives/delete`），删掉的副本等在 `<archive>/.trash/` 里，另一个 `.trash` 与快照的回收站**不是同一处**（一个在 `data/archive`、一个在 `data/snapshots`）。归档回收站也自己管：`archive-trash-list` 列出目录名与原日期、`archive-restore --archive-date <目录名>` 按原日期放回（日期已被占用就拒绝）、`archive-empty-trash` 彻底删除；TUI 的归档屏多一行「回收站：恢复 / 清空」，进去 Enter 恢复、`x` 清空；Web 三个接口同形。目录与策略的走读在新模块 `lib/_archive.py`，写方 `manuscript/archive.py`与管理方 `core/archives.py` 分属两层、共用这一份。

- **长句比只留一处判据，并且真的会跑**（`rf-382`）：`prose.chapter_long_ratio_max`（全局 64%）与逐章记录值（`baselines/prose_chapters.json`）判同一件事，而松的那个说了算——实测最差章 23.2%，上限要到 2.8 倍才响；两个执行点又都不在 `make.py` 的步骤表里（记分板只读 `composite`、不看退出码），于是 ch3 的长句比从记录 14.7% 漂到 14.9% 也没人知道。上限删掉（三处：`style.json`、`lib/_defaults/style.json`、`config-schema.json`），`prose_quality.py` 新增 `--ratchet` 只判逐章记录，`make.py` 的 verify 组新增 `prose_ratchet` 步；综合分仍归记分板。ch3 的一处长句用 `manuscript/split_long.py` 切开，比值 14.6%（≤ 记录 14.7%）。

- **内容体积的下限只认配置**（`rf-383`）：门禁用 `base.json [toolchain] content_floor_ratio`，界面读数却读基线文件里的同一份快照，两边可以静默分叉；同块的 `page_ratio`/`size_ratio` 记了从没被读回。现在 `_volume.py` 与 `content_volume.compare()` 都读配置，两条写基线的路径不再落 `thresholds`，旧基线里的这个块按遗留忽略。

- **`book.toml` 两段注释改成实际规则**（`rf-384`）：`[chapters.packages]` 不再声称「每个源包恰好一章」——只描述被分析的包，匹配是精确包名、不向前缀继承（所以 `org.h2.store` 归第 10 章、`org.h2.store.fs` 归第 9 章互不牵扯）；`[quality] chapter_lines` 不再写死实测区间，指到 `book_quality` 的运行打印。`style.json` 的 `thresholds`/`limits` 各加一句 `_note` 说明这些数是本书尺度、打包默认在 `lib/_defaults/`。

- **文档漂移判据补齐两处看得见的空洞**（`rf-380`、`rf-381`）：`doc_drift` 比的是管理目录里的文件集合与测试套件的文件名，比不到「`folder.md` 自己写的用例总数」与「`src/python/` 的模块有没有行」——实测前者写着 244／9 而实际 294／8，后者有 17 个模块（`audit/placeholders.py`、`lib/_mdfigures.py`、`manuscript/rewrite.py` 等）没有行。新增 `SUITE_COUNT` 与 `MODULE_MAP` 两条判据（`audit/doc_registry.py`，由 `doc_drift` 汇总）：总数与实测不符即判红并同时点名两侧（没有总数不判），每个模块必须在文件夹地图里被点名（裸名或带目录前缀都算）。`folder.md` 的 17 行已补，总数改为 294／8。

- **格式 churn 的判据改成按语法判**（`rf-378`）：`scripts/check-churn.sh` 原来只认 `git diff -w` 前后同一路径——一次格式化同时会把单引号改成双引号、把实参拆行，`-w` 仍报这处差异，于是这类 churn 一个都点不出来。新增 `lib/_churn.py`：`.py` 在空白判据之外再问一句「两版语法树是否逐字相等」（`ast.dump`），相等就是格式化、没有人做过决定；Markdown 仍走空白判据。判据从 `check_runner.py` 抽出（该文件由 1000 行、正好等于 `style.json [limits] sources` 上限回到 979 行）。抽出后当场在工作区点名了 8 个 AST 等价文件，已按 `git checkout --` 复原。

- **兜底阈值不得与打包默认值分歧**（`rf-379`）：`_config.THRESHOLDS.get(key, n)` 的第二个参数是同一事实的第二份声明，而「一本书什么都不声明时得到什么」只在 `lib/_defaults/` 一处。`chapters_min_cross_refs` 已分歧（默认 2、兜底 1）：声明键缺失时门禁会静默按更松的数判。兜底值已对齐（今日判定零变化），`style_schema.py` 新增 `COPIES` 判据：源码里的 `THRESHOLDS.get(键, 数字)` 必须等于打包默认值，分歧即判红并点名两侧；打包默认里没有的键是代码自己的量纲默认值，不在判据范围。比对基准是 `lib/_defaults/` 而不是检出自己的 `data/config/style.json`——后者是这本书的覆盖，拿它当基准会把这本书的尺度焐进通用工具链。

- **与快照比对：选哪一份就比它承载的那一侧**（`plan-72`）：`core/snapshot_compare.py` 从快照自己的形态定侧——手稿快照只比手稿、产物快照只比产物、成对的两侧都比——量测仍是 `audit/compare.py` 的，落盘仍是 `make.py compare` 的，没有第二份读数。`make.py compare` 增 `--side`（只量一侧，两侧都没读数时以 2 拒绝并点名哪一侧）与 `--report`（默认 `compare-<标签>.md`，重跑覆盖同一份，不再按分钟散落多份）。动作表加 `compare-snapshot`（`--snapshot-label`）；TUI 快照屏每行 Enter 即比对，整份报告进上下滚动的查看器并回报保存路径；Web `POST /api/snapshots/compare` 同页返回报告正文与 `report` 路径（拒绝答 409）。

- **快照在三个入口都能列、建、删了**（`plan-71` 第二片，收口）：TUI 新增「快照」屏——列当前书的快照并标「手稿／产物」「成对／单边」「同批／不同批」与文件字节，三种建法各一行（同名被拒时问要不要覆盖），`d` 把光标那一份移进回收站，`t` 进「快照回收站」屏（恢复 / 清空，清空问一次）。`core/snapshots.py` 新增 `find()`，标签→快照的匹配（完整标签优先、`june` 认 `2026-12-15-june`、多义即拒绝）从此只有一处，删除也走它；「成对／单边」「同批」用词的唯一定义也在这一层，动作表与 TUI 都从这里取。`app/web.py` 的快照类型表改读 `core/menu.SNAPSHOT_KINDS`，页面上的 kind 与 CLI 动作不再各写一份。

- **快照能列、能建、能删了**（`plan-71` 第一片）：`core/snapshots.py` 负责全部逻辑——列出当前书的快照并标明「成对／单边」「两半是否同一个 batch」，只建手稿、只建产物、成对建，删除只移进 `data/snapshots/.trash/<标签>-<时间>/`（可恢复，不 `rmtree`）。同名标签默认拒绝，`--force` 覆盖（旧的先进 `.trash`）、`--suffix` 取 `<标签>-2`。`app/{cli,tui,web}` 只解析参数与渲染，判断一律在 core；核心不允许 `input()`，非交互环境不阻塞。

- **章节标题不再写实现手段**：ch7 7.5「全链路 ASCII 序列图」→「全链路调用序列」，ch8 8.7「ASCII 优化流程图」→「优化全流程」，第 5 章九个同名「流程图」小节各按图注改写，两章的本章结构与回顾句同步；`ASCII` 是画法，不是那一节的主题。写作规则写进 `how-to-write.md` §3.4，缺的标题判据记为 `rf-373`。

- **归档不再要求版本已发布**：`core/docs_archive.py` 原来 `--version` 必填，按项归档只能手工 `git mv`——任何 `--topic` 调用都会连带迁走活文档的 `[0.9]` 变更段与「本版本已修复（0.9）」整节。现在只给 `--topic` 就是开发中的日常形状：迭代目录迁进当前版本目录（缺省版本取 `TOOL_VERSION` 去掉 `-dev`，`0.9-dev` → `v0.9`），三份台账一个字不动，只刷新「## 归档」索引；`--version` 单独仍是整版归档（`--dry-run` 的动作清单与改前逐字相同），`--version --topic` 照旧。帮助文案、模块说明、`docs/archive/README.md` 的用法块与两处脚本表改成这个口径；归档侧没有、也不加「版本必须已发布」的判据（`rf-371`）。

- **手册写出的阈值现在有判据**：`audit/doc_drift.py` 的 `check_manual_values` 把 `docs/manuals/` 里为某个配置键写出的数值与配置解析出的值逐键比对（读法与跳过规则在 `lib/_docvalues.py`），不一致即判红并点名两侧（`file:line key=epub_size_ratio doc=0.9 config=0.85`）。数值只在两种位置算「写出」：表格里整格只有代码字体数字的值列（与键列按位置配对），和 `（默认 N）` 括号；带单位的超时、区间、公式操作数与没有数值的提及都跳过。打包缺省与书的覆盖各算一侧，手册标「默认」时可等于打包缺省，所以盖掉缺省的键不必改手册。一次全局 `0.9`→`0.9-dev` 替换曾把 `epub_size_ratio` 写成 `0.9-dev5`、把 `layout_body_min_ratio` 写成 `0.9-dev`，两条当时都是绿的，现在各有用例判红（`rf-372`）。

- **测试夹具各写一套改为共用基类**：`test_manuscript_figures.py` 的三处临时目录 + `build_book` + `write` + `refresh_config` 样板收进无 `test_` 方法的 `ManuscriptCase`；自造的 `_figures_module()` 删除，代价是 `_fixture.resolve_script(script, sub=None)`／`load_module(root, name, sub=None)` 多了一个按目录限定的入口——`figures.py` 同时存在于 `audit/` 与 `manuscript/`，按基名搜会先命中审计那个；`test_render_to_pdf.py` 的 `ToPdfCase` 改继承 `_cases.Base`，只留写 `base.json` 那一步（`rf-367`）。

- **`TJ` 里的 `null` 操作数不再让交付崩掉**：`render/pdf_marker_text.py` 的非文字判据由「列出 pikepdf 能给的标量」改成正向的 `isinstance(item, pikepdf.Object)`，pikepdf 把 PDF `null` 解成 `None` 而 `bytes(None)` 抛 `TypeError`；`str`／`bytes` 不进文字路径——没有用例把它们当文字项，放进去反而改变现有行为（`rf-369`）。

## [0.9-dev]（已归档：plan-64/65/68、rf-364…373）

- **覆盖率分母不再算 CLI，判定只落在改动文件**：`pyproject.toml` 的 `[tool.coverage.report] exclude_lines` 排除整段模块级 `main()` 与 `if __name__ == "__main__":` 守卫，语句从 30,703 降到 27,895，4 个「只有 CLI 没测」的文件转满分，`fence_ids` 89.9% → 96.6%；`make.py cover` 新增 `--only <路径>`／`--changed`，但**不新开第二种量测**：仍是那一次整条快档套件，只收窄逐文件下限与棘轮看哪些文件，空改动集明确跳过并打印理由。这一步接在**推送**而不是提交：一次完整量测是分钟级，放进提交门禁会推翻 `check_runner` 的分档设计，所以由它在「非 `--staged` 且改动集含 `src/python/**`」时加一步 `cover-changed`（实测 165s），`pre-commit` 不变。基线按门禁实际使用的快档重记，`note` 改由记录时的档位生成，默认 `make.py cover` 现在退出 0（`rf-364`）。`plan-65`。

- **交付记录移出 `dist/`**：`render/artifact_manifest.py` 把正文摘要与产物尺寸写进 `state/artifacts.json`，`dist/` 只剩五份产物（工具可用时另有 `epubcheck.json`）。「还没交付过」的判据改成只看 `delivered()`：记录活在 `state/`、会活过 `rm -rf dist`，再拿记录去判缺产物就会红出一串「交付记录里有 X，dist 里没有」。`plan-68`。

- **覆盖率欠账结项**：`plan-64` 列的 18 个低于门槛的文件全部到线，`make.py cover` 的逐文件下限转 PASS。四个只有 CLI 的工具把判定逻辑提成纯函数、`main()` 只留参数与打印，`figure_provenance` 由 80% 到 100%（五条 action 出口、台账形状的拒绝、源码树索引与候选判定的边界分支各有用例）；计划外的 8 个文件同法补齐。`fence_ids` 89.9%、`pdf_part_scale` 86.7% 记进基线，按各自的数棘轮。默认 `make.py cover` 的棘轮仍报 10 条 `< baseline`——基线是 `--full` 记的，默认只跑快档（`rf-364`，另案）。

- **`TJ` 数组里的页眉标记从未被剥离**：判据先是 `not hasattr(item, "get_object")`（对每个操作数都为真），后是按类型认却漏了 pikepdf 解 PDF real 得到的 `Decimal`（`bytes(Decimal("-0.5"))` 抛 `TypeError`，`to_pdf` 的调用点无守卫，带小数的 `TJ` 调整会让整次交付崩掉）。改成把 pikepdf 能给出的标量全列上，`TJ` 数组的逐项改写由此真正生效（`rf-365`）。

## [0.9-dev]（已归档：rf-388）

- **网页契约有了对账门禁**（`rf-388`）：`DESIGN-WEB.md` 的路由表只列三条，而 `app/web.py` 已服务十四条（books、快照六条、归档五条）——漏登 12 条没人发现。新增 `audit/web_routes.py`（`web_routes` 步）从实现抽路由、从契约抽表项逐条比，缺一侧即红；路由表补成完整 16 行，`/` 与 `/index.html` 算一条。

## [0.9-dev]（已归档：完成即归档，2026-12-14）

- **源码更新只跑一行**：主菜单 `1 源码 → 手稿` 下，缺省是「重算表格与坐标（正文不动）」（`r`，回车即执行）——它只换 `<!-- generated:* -->` 块，不凭空写章；「补齐缺失章节」（`g`）只在章节文件缺失时用，「用 LLM 润色」（`l`）会重写已有正文。

- **主菜单七行**：源码成书 1–4（源码 → 手稿／MD+HTML／EPUB+PDF／一次出全部）、书籍管理 5、配置与管理 6–7，字母键 A/M/E/F/B/C/T。印刷版不单列：`4` 含它，单独重建走 `bookctl print`。

- **质量屏四行、同一句式**：`1 检查手稿中图的编号与引用`、`2 检查手稿中全文内容`、`3 核对产物是否过期（不重建）`、`4 与快照比对`。前两行是手稿的同一契约分粗细，第三行判产物与正文是否同版。

- **配置屏五行、动作 + 对象**：查看状态、向 LLM 提一个问题（计入用量）、改配置项、选 provider、检查依赖与环境。

- **快照屏：成对第一，字母跟种类走**：`1/B 成对`、`2/D 只产物`、`3/M 只手稿`；`x` 移进回收站、`t` 进回收站屏；列表随增删重编号，字母不变。

- **归档副本三处入口**：`archive-list`／`archive-delete`／`archive-trash-list`／`archive-restore`／`archive-empty-trash`，TUI 在 `5 › 4`，Web 同形；删除只移进 `.trash/`，按原日期恢复，日期被占用即拒。

- **生成块按章可配置**：`book.toml [chapters].generated_blocks` 声明每章插哪些由源码算出的块（包表、类型表、坐标、失效入口）；空列表＝不插，未声明＝骨架全量，写了骨架没有的块名即以 2 拒绝。附录 A/B 声明为空。

- **事实块标记补齐，`1-1` 覆盖全书**：九个正文文件带 `<!-- generated:* -->`；`ch6-2`／`ch6-3` 是第 6 章的续写文件、不拥有 H1，附录按设计不插。

- **文风棘轮**：逐章长句比只许降，`prose_ratio_tolerance`（0.5 个百分点）内只标不判；合并稿的重复句比受同一上限约束（`book_quality` 的 `merged_duplicate_ratio`，超限点名合并稿）。

- **摘录重定位不改跨度**：`excerpt.py --repair` 先在原跨度附近找、找不到再全文件搜，新旧跨度行数必须相等；做不到就报出来、返回 1、文件不动。

- **形变重记要写理由**：`stability --update-baseline` 必须带 `--reason`，理由与 `by`／`at`／`commit` 一起进基线的 `reviewed` 块；首次自动记录不需要理由。

- **网页契约有对账门禁**：`web_routes` 步比对 `DESIGN-WEB.md` 的路由表与 `app/web.py` 的实现，缺一侧即红；路由表覆盖全部 16 条，`/` 与 `/index.html` 算一条。

- **归档口径**：`docs_archive.py --topic` 把迭代目录、台账那一行与点名叫它的变更条目一起迁进 `docs/archive/<版本>/`；`--item` 点名补迁，`--no-ledger` 只迁目录。

- **需求与技术文档**：`requirements.md` 51 条需求（含快照、归档副本、产物同版、改动集合覆盖率、文风棘轮、生成块白名单），`testplan.md` 每条一个判据行；`technical.md` 的 §3 编号连续，阈值口径为「兜底值必须等于 `lib/_defaults/` 的声明值」。

- **用户手册**：`[chapters]` 键表与工具链键表补齐新键；归档副本的五个动作、以及「重复句按合并后的全文算」各有一句。

- **章级 KPI 台账**：`audit/chapter_kpi.py` 一章一行给出坐标/千行、图/千行、练习数、术语首现定义率与均句，逐列标明来源；偏低只看前四列，低于跨章均值 50% 才标记。

- **函数长度棘轮**：`file_length.py` 按文件记「≥60 行的函数个数」，只许降，变多即判红并点名；`report health` 与它共用同一处读数。

- **CJK 空格比：底线与日常判据分开**：`pdf_cjk_spacing_max`（0.06）是读者底线，高于每一版读数；日常判据是 `baselines/cjk-spacing.json` 的每版记录值加噪声带。

- **基线陈旧可见**：`manuscript/baselines.py --measure` 标出早于手稿或门禁最近改动的记录，表下逐条点名，`--json` 同步。

- **一条事实只留一处**：档位→步骤只写 `check_runner.MODES`，`deliver` 的步骤只写 `make.py` 的 `GROUPS`／`STEPS`，章末必备段落只写书的 `[sections] per_chapter`（先后由 `audit/exercises.py` 判）；其余文档只引用。

- **测试与覆盖率**：`repair_boxes` 套件的夹具是没有用例的基类，端到端用例只跑 1 遍（套件 24 条）；`coverage` 给自己启动的进程设 `COVERAGE_RUN`，推送侧据此不再追加 `cover-changed`，一次覆盖运行不会从用例里再起一整套。

## [0.9-dev]（已归档：完成即归档，2026-12-15）

- **检查复用改为内容指纹与分步复用**（`plan-76`）：`check_record` 记录整档与步骤的内容指纹，`check_runner` 用同输入指纹复用整档与窗口内通过步骤；旧记录退回 `HEAD` 比较，`build`/`artifact-gates`/`deliver`/`order` 不跨轮借用，`tests` 仅在 junit 报告仍在时借用；`pre-commit` 暂存区产生的记录提交后可在 `pre-push` 复用。
- **推送按域分批**（`plan-78`）：`.githooks/pre-push` 在混合推送时打印可拆分域与对应窄档；手册补按提交顺序逐段推与先窄域后代码两种做法。
- **归档文档去除历史复盘痕迹**：`docs/archive/` 下 13 份文档清理了复盘、轮次、批次、Phase、试错/回退、相对时间等过程叙事与创建日期元数据，保留技术结论、状态事实与追踪编号。

- **测试覆盖到 100%（语句与分支）**：`app`、`lib`、`audit`、`other`、`core`、`manuscript`、`render`、`ingest` 八层全部到 100%，全量 `29810/29810` 语句、`10638/10638` 分支。补齐 `release.py` 缺变更日志时的 `ToolError` 捕获，删掉 `_mdfigures`、`figurequality`、`to_html`、`to_pdf` 的死分支；新增 `test_lib_coverage_edges`、`test_audit_coverage_edges`、`test_branch_edges` 及 render/app 的分支用例，`test-coverage.md` 与 `folder.md` 计数同步；覆盖率报告的红线下限回退值与打包默认对齐（90→88）。随后去掉为拿分支覆盖加的 `no branch` 抑制：`to_html` 的封面表与围栏收尾改为无死分支写法，`to_pdf` 复用首轮定位结果、`pdf_text_layer` 去掉恒真判断。

- **`make.py cover` 恢复文档契约**：跑完覆盖率量测后重新渲染 `docs/managements/test-coverage.md`（此前只量不渲染，`folder.md`／`testplan.md` 描述的两份输出只落了一份；失败时仍保留上一份报告，不覆盖）。

- **快照比对：先给答复，报告出来再看报告**：在快照屏按 Enter 比对时，先打印一行「正在比对 <标签>…（只比它承载的那一侧；手稿与产物都要量一遍，通常十几秒）」，量完之后才打开查看器，状态行带用时。查看器里放的是**落盘的那份报告**，不是控制台摘要——页数、密度、字体、版式结构这些对比节只在报告里。

- **小结首句的资格线与长句线明确分工**：`comprehension.summary_sentence_chars` 保持 70（首句不超过它才计入「首句结论率」），`[toolchain] long_sentence_chars` 保持 60（超过按长句计）。压成同值会让 9 章的首句结论率跌破记录值（第 10 章 61.7%→43.3%），因为它们是两条不同用途的线：一条判「这句话够不够短、能不能当结论」，一条量「这段文字里有多少长句」。两处并列写进 `_note` 与手册，不再当成矛盾。

- **TUI 首页的源码行带上更新日**：`源码 /path (2.5.259-SNAPSHOT · 更新 2026-12-14)`。日期读 `state/source-inventory.json` 的 `updated_at`（digest 运行时记下），旧清单没有该字段时退回清单文件 mtime，不再问 git（同一仓库里工具链自身的提交会把它顶成当天）；按路径在进程内缓存，首页重绘不重复取。有它才能一眼看出「这本书描述的是上周的树」。

## [0.9-dev]（已归档：配置拆分，2026-12-15）

- **拆分 `lib/_config.py`**（`plan-80`）：书目发现与策略加载下沉到 `lib/_config_load.py`，`_config.py` 由 998 行降到 890 行；`Config` 与活动书门面、`_IMPORT_ROOT`/`ConfigError`/`candidate_books` 语义保持不变。

## [0.9-dev]（已归档：混合域档位，2026-12-15）

- **混合变更按域组合检查档位**（`plan-77`）：`auto_mode` 遇到多个已知域时按域取步骤并集（代码域用 `p0`，其余域用各自域模式步骤并按步骤名去重），基础设施或无法归类仍退回 `p1`；`--staged` 与单域映射不变。

## [0.9-dev]（已归档：长句比整改，2026-12-15）

- **手稿长句比棘轮整改**（`plan-81`）：用 `manuscript/split_long.py --max-chars 60` 拆分 `ch10-locking-concurrency.md` 3 句、`ch6-1-data-structures.md` 2 句，只改分句标点为句号；两章长句比 23.4%→22.4%、19.0%→18.8%，回到记录值以内，`prose_quality --ratchet` 全章通过。

## [0.9-dev]（已归档：风格警告清理，2026-12-15）

- **手稿 advisory 风格警告清理**（`plan-82`）：改正 appendix-a、ch10、ch6-1 的 8 条 `structure.py` warning（内联代码、禁用语、弱动词、重复连接词），`structure.py` 风格检查 0 warnings。

## [0.9-dev]（已归档：TUI 进度文案，2026-12-15）

- **TUI 运行进度文案统一**：所有产出动作统一用「构建产物」，隐藏 make 内部 `构建：N 步`/`交付：N 步` 阶段头；每行给出产物序号、当前第几步做什么（如 `构建产物 4/5 · 标准版 PDF（第 1/2 步：生成标准版 PDF）：开始`），多步骤产物只报一次完成时间，心跳改为 `仍在构建：…`。

## [0.9-dev]（已归档：三端统一进度，2026-12-15）

- **三端统一进度与日志格式**（`plan-84`）：进度格式化下沉到 `core/progress.py`，CLI/Web/TUI 共用同一份「构建产物」文案（产物序号、总步数、当前步骤做什么，隐藏 make 内部阶段头，多步骤产物只报一次完成）；`core/actions.py` 统一返回格式化文本，TUI 改用共享流式进度。

## [0.9-dev]（已归档：全维度分析报告，2026-12-15）

- **内建产物与手稿全维度分析报告**（`plan-83`）：`audit/content_report.py` 输出产物维度、手稿逐章质量、日志/验证摘要与其他发现的 Markdown/JSON 报告；`content-report` 动作接入 CLI（含 `--json`）、Web（`/api/reports/content` 与独立可滚动报告区）、TUI（质量屏 5，完整报告进可上下滚动查看器）。

## [0.9-dev]（已归档）


- **覆盖率量测并行化**：`make.py cover` 的量测改由 `pytest-cov` 分派到 xdist worker（`-n --dist loadfile`，worker 数取 `test_workers`），会话结束合并各 worker 数据；完整快档逐文件读数与串行一致，没有 `pytest-cov` 时退回串行 `coverage run`。`tests` 的 junit 报告与只判变更文件的棘轮口径不变。（`plan-79`）
- **内容报告与快照比对共用维度层**：报告读数全部来自 `lib/metrics.py`（快照比对同一批键），产物读页数/字体/版式/文本层/图片/链接/表格，手稿读结构/句长/图注长度带与前置动词/图片形态/坐标/密度；`metrics` 补上图注与图片形态维度，快照比对同步得到；字体字典读取下沉 `lib/pdf_fonts.py`，交付判据与报告共用；CLI/Web/TUI 与 Agent 的 `--json` 读同一份结构。（`plan-85`、`rf-392`）
- **核心进度模块去重与用例守卫归位**：`tui.py` 去掉与 `core/progress.py` 重复的 `LOG_LINE`，删除无读者的 `tui_progress.py` 兼容壳；`test_app_tui_reporting.py` 的用例类回到 `__main__` 守卫之前。（`rf-390`）
