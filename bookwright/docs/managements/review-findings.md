# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 326`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-325，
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

在办 2 项（**rf-312**、**rf-313**，见 H2 表）；`rf-304` 与 `rf-303`⑥ 的读数验收待手工构建与一次全书重跑后复核；`rf-193`、`rf-186` 暂不排期（缺外部条件：一台
Windows runner、本机的 java 运行时）。H1、H3 空。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-324 | **ch10 的图号不是阅读顺序，首图还挂着第 9 章的章号**：`ch10-locking-concurrency.md:22` 的图注是 `图 9-40`、`:25` 围栏 id 是 `ch10:9-40`、`:113` 正文写「如图 9-40 所示」，而第 9 章的图号止于 9-39——全章第一张图编在别的章；同一章里 `图 10-36`（`:3291`）排在 `图 10-35`（`:3367`）之前，图号不是阅读顺序。`audit/content_contract.py --strict` 因此打印 `[ORDER] 第 10 章：图号不是 1…36 的阅读顺序…（2 处错位）`，而默认调用不带 `--strict`、退出码仍为 0，缺陷在绿报告后面躺着 | 先把三处改成第 10 章序列（图注、围栏 id、正文引用，暂记 `10-0`），再用 `manuscript/renumber_figures.py --write` 让全章落成 1…N：工具同步图注、正文引用、引导句、围栏 id 与 `assets/diagrams/` 里的资产名。工具按图注里的章号分组成序列，`图 9-40` 被算进第 9 章的那一串所以它不动——章号这半边只能手改；`fig-10-30→fig-10-31` 因目标名当时被占会被工具跳过，手工补；`meta/figure-manifest.json` 用 `diagram_assets.py --audit` 重生成，不手改 | 图注行与围栏 id 的实读；`renumber_figures.py` 默认只出计划，读数 figures 574、renumbered 2、captions 2、references 2、marks 2、assets 0、problems 空；第 9 章末图是 9-39 | 待处理 |
| rf-325 | **四张图的图注标题停在上一小节，正文两处「如图 X 所示」指的不是它描述的那张**：`图 10-29`「SOCKET 锁 vs FILE 锁对比」下面是 `.lock.db` 各键的写者读者与生命周期、`图 10-30`「锁文件格式详解」画的是并发控制五层的职责、`图 10-31`「并发控制层次结构」画的是三类请求各层的取锁时机、`图 10-33`「各层冲突预防矩阵」画的是单次写延迟随并发写者数；而 `:3108` 与 `:3184` 两处引用分别指向 `图 10-32`（五道关卡）与 `图 10-33`，它们描述的却是两个**没有图注**的实证图（§10.7.1 的冲突矩阵块 `ch10:Store-65fe79af`、§10.7.2 的逐层权衡块 `ch10:FileLock-d00072f9`）。判据侧：`audit/captions.py` 只判图注的动宾结构与长度（本次 0 违规），`content_contract` 只判图源有没有引用别的图，**没有一条判据比对「图注标题说的」与「图体画的」** | 图体是对的（拿 `../h2/src/main` 逐张核过），改错的一方是图注标题：按图体实际所画重写，措辞可以改，图体不动、不新增图。两处正文引用按「这句话在说什么」定点：指得到画那件事的带编号图就改号，指不到的删掉「，如图 X 所示」半句、保留引导语。检查侧缺口随本条记着，不另开条 | 逐张对照：`FileLock.java:308-405` 写的是 `id`／`method`／`ipAddress`／`port` 与 `MAGIC = "FileLock"`；`MVStore.java:163` 是 `new ReentrantLock(true)` + `AtomicBoolean`；`MVTable.java:167-210` 是快速路径与 FIFO 等待队列；`MVMap.java:1950-1995` 是 `CPU_COUNT`／`onSpinWait()`／`yield()`／`lock.wait(1)` 与 `estimateContention()` 的两次计数器之差 | 待处理 |
| rf-193 | **xdist 在 Windows runner 上死锁，原因未定**：`check.ps1 p0` 在 `windows-latest` 上并行跑，打完第一行日志后 30 分钟零输出、被 `timeout-minutes` 取消；串行执行同一套用例可通过 | 候选修法已落地：`lib/_parallel.page_workers()` 在 `PYTEST_XDIST_WORKER` 存在时返回 1，分片进程内部不再派生进程池；待验的是 Windows 上 `-n 2` 跑完整套不再挂起。重点怀疑嵌套进程池——`lib/pdf_pages.py` 在 worker 里再开 `ProcessPoolExecutor`，而 `lib/_proc.py` 的 `start_new_session` 与 `os.killpg` 是 POSIX-only | `check.ps1 p0` 在 `windows-latest` 上的日志；`page_workers()` 的现有用例（`test_lib_pdf_pages` 的 `XdistWorkerTest` 两条）仍绿 | 待处理 |
| rf-186 | **EPUB 阅读侧判据从未执行**：`deliver` 之后没有 `dist/epubcheck.json`，`logs/bookwright.log` 里连 `[skip]` 行都没有，而 `testplan` 把这条读数记为 P1 | 纯 Python 的 `pyepubcheck`（0.1.0，无 Java，读展开目录/OPF/XHTML/CSS/NCX，出 JSON）可作本机代理判据，但作者自陈「尚不是 Java 版的完整替代」——用它做本机日常、把真实 epubcheck 留在 CI 作权威；CI 一侧已装：`.github/workflows/bookwright.yml` 的 slow job 增加「install epubcheck」步骤（取 5.1.0 的 zip、把 `EPUBCHECK_JAR` 写进 `GITHUB_ENV`）。本机仍缺 jar 与 java 运行时：`scripts/bootstrap.sh --with-epubcheck` 卡在下载（外网受限），本机的验收条件是装上后 `deliver` 产出该摘要并打印「已校验」，破坏 `toc.ncx` 的 `playOrder` 判红 | `deliver` 后无 `dist/epubcheck.json`；CI 侧步骤见工作流，本机缺 java 运行时 | 待处理 |
| rf-312 | **两章的小节首句不是完整判断句**：ch3 53.3%、ch7 55.6%（其余章 71–97%）；成因是小节直接以围栏／表格／引述块开头，或首句超过 `summary_sentence_chars`（70 字），或「下面…」起头 | 给没有导语的小节补一句结论 | ch3 已到 66.7（3.2／3.6／3.15／3.16 各补一句，段落单一主题率仍 99.3）；ch7 未动——它的段落单一主题率棘轮是 95.0，补导语句会把它压到 94.5–94.8，两条判据的方向相反，需先定该判据怎么读新段落。仍开：全书 44 个「小节首个内容是围栏或表格」的站点 | 待处理 |
| rf-313 | **「文档质量 28/100」量的是手稿，不是 docs**：`scorecard.content_score` 跑 `audit/book_quality.py`，扣分项是手稿均句 47.4 字（阈值 45）与长行 347 处（阈值 40） | 先把判据量对东西，再改稿 | 判据侧已改并逐条核验：① `evidence`／`code_density` 的密度改为**每千字符**（`min_coords_per_1000_chars`／`min_symbols_per_1000_chars`，基线已重记）；② `book_quality` 的超长行只数正文（表格行、图注、标题、围栏不算），今日复测仍是 323 行。读数：`scorecard` 的「文档质量」28 → 64、综合 91。仍开的是内容侧：`avg_sentence_chars` 47.3 > 45、`long_lines` 323 > 40、`chapter_length` 有 11 个文件在 150–450 之外——折开这 323 条正文行要先让 `claims` 与 `content_depth` 按句子／段落判定，它们只在行末断句，折行会把同一句拆成两条、计数上升 | 进行中 · 已落地：判据按每千字符与「只数正文」量对对象，「文档质量」28 → 64；仍开：323 条正文超长行与均句 47.3 字要靠逐章折行回落，`claims`／`content_depth` 的断句口径得先跟上 |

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
| rf-323 | **收缩记录的理由与自己的数字相反**：`content-volume.json` 的 `accepted_shrinks` 写「行数与字节随之分到两个键上，总量不变」，而它的 `drops` 只有一句 `ch9-10-persistence-locking.md: gone (was 6642 lines)`——6642 不是拆分当时那个文件的行数，是 2026-12-03 记录的基线读数（同一个数还在 `data/snapshots/h2-source-code-analysis/2026-12-04-manuscript/manifest.json` 与 `data/tmp/rf246-before/content-volume.json`）；拆分前实际是 6,310 行／522,625 字节，拆成 2,841 + 3,468 = 6,309 行／221,333 + 300,920 = 522,253 字节，差 1 行／372 字节。「总量不变」只能对拆分这一步成立，对记录值是 12,823 字节的增长，两个口径混在一句话里，谁也无法用这句话复核 | 现状：`reason` 与 `drops` 用的是两个不同时点、不同对象的读数。动作：把理由改成可复算的读数（旧文件实测、两章实测、差额、字节同理），并注明 6642 的口径；`thresholds.floor_ratio`（判据容差，随基线记录，改配置要重记才生效）与 `--accept-shrink`（改记录值本身）的分工写进 `content-quality-policy.md` §4。验收：三个数都能用 `git show 05f9b5461b^:./books/…/ch9-10-persistence-locking.md  后数行与字节` 与 `wc -l -c` 两章复算；`content_volume` 绿 | 已修复 · ① 6642 的来源查清并写进记录：它不是拆分当时那个文件的行数，而是上一条体量基线（记于 2026-12-03，`reviewed.commit` `cdfb1ce25f`）为该文件记的读数 6,642 行／461,828 字节，同一读数也在 `data/snapshots/h2-source-code-analysis/2026-12-04-manuscript/manifest.json`（`lines: 6642`）与 `data/tmp/rf246-before/content-volume.json` 里；两次记录之间这个文件长了 60,797 字节、少了 332 行。② 理由与 `drops` 换成可复算的读数，`accepted_shrinks.reason` 与 `reviewed.reason` 同一段：拆分前实测 6,310 行／522,625 字节（`git show 05f9b5461b^:./books/h2-source-code-analysis/manuscript/ch9-10-persistence-locking.md 后数行与字节`），拆成 2,841 行／221,333 字节 + 3,468 行／300,920 字节 = 6,309 行／522,253 字节，差 −1 行／−372 字节；「总量不变」收窄成「只对拆分这一步成立（±1 行）」，全书总量那一段改成 2,514,464 字节／40,925 行 → 2,751,538 字节／43,616 行。这一段只能手改：门禁的写入器只记「本次相对上一条基线的差额」，事件过去之后再跑 `--update-baseline` 会把整条 `accepted_shrinks` 连同收缩事实一起丢掉（今天已在基线之上，无 drop 可记）。③ `thresholds.floor_ratio` 与 `--accept-shrink` 的分工补进 `content-quality-policy.md` §4：前者是判据容差（记录值 × 它，逐文件与总量各算一次，随基线一起记下来、门禁读基线里那份，改配置只对下一次重记生效），后者改的是记录值本身。读数：`content_volume.py` 绿（20 文件／2,751,551 字节／43,616 行，比记录多 13 字节，两处均为增长），`baselines.py --check` 绿 |
| rf-321 | **生成物还按旧文件名索引**：`meta/figure-manifest.json` 595 条图状态里 76 条的 `file` 仍是 `ch9-10-persistence-locking.md`（short-fence 38、movable 30、paired 7、code-fence 1），`state/outline.json` 的章节表也还只有旧键，且沿用拆分前的包归属（`org.h2.store`、`org.h2.store.fs`、`org.h2.util` 全给同一章） | 现状：两份生成物停在拆分之前。动作：用生成侧重生成（`manuscript/diagram_assets.py --audit`、`ingest/outline.py`），不手改。验收：两份文件里旧文件名 0 命中；`git diff` 只含文件名键的变化，图状态分布与 `total` 若也变了，说明手稿在两次生成之间改过，要单独说明而不是顺手抹平 | 已修复 · ① `manuscript/diagram_assets.py --audit` 重生成 `meta/figure-manifest.json`：`total` 595 → 595、`limit` 58、`diagram_form` `ascii` 都不变，五个状态桶逐一不变（short-fence 117、movable 67、paired 358、table-figure 8、code-fence 45），76 条旧键按图注所在文件拆成 `ch9-persistence-engine.md` 39 条、`ch10-locking-concurrency.md` 37 条——`git diff` 里只有 `file` 字段变，图状态一条没动（这正好证明手稿在两次生成之间没改过）。② `ingest/outline.py` 重生成 `state/outline.json`：旧的 `ch9-10-persistence-locking.md` 一条变两条，`ch9-persistence-engine.md`（1 个包，1,345 行／8 文件）与 `ch10-locking-concurrency.md`（2 个包，2,723 行／18 文件与 14,471 行／49 文件），其余 11 章逐字不变，`source_totals` 不变（58 包／843 文件／232,613 行），`ownership_conflicts` 为空。这一半排在 rf-322 的归属改正之后重生成：先重生成的话会把 `org.h2.store` 判给两章的冲突当现状记进 outline。读数：两份文件里旧文件名 `grep -c` 都是 0（重生成前 76 与 1）；`diagram_assets.py --gate` 与 `content_contract`／`structure` 仍绿。另记一条不属于本条的读数：`short-fence` 里的图 9-40 实体在 `ch10-locking-concurrency.md` 中，`content_contract` 的 `[ORDER] 第 10 章` 一行因此说该章图号不是 1…36——那是图号内容侧的事，见交付说明的「意外发现」 |
| rf-322 | **一个包判给两章**：`book.toml [chapters.packages]` 里 `ch9` 与 `ch10` 都声明 `org.h2.store`，与同表「每个包只归一章」的注释相反；`content_depth.owner_map()` 用 `setdefault` 取先出现的一章，于是 `FileLock`／`FileLockMethod`／`DataHandler` 的章内 owner 记成第 9 章，而写它们的是第 10 章——owner 一错，「前置知识该指向哪一章」这条判据就指向错章 | 现状：同一事实在表里声明两次，读它的两处代码各取一个答案。动作：`org.h2.store` 归 `ch10`（ch10 引 `store/FileLock.java`），ch9 只留 `["org.h2.store.fs"]`（ch9 的 `org.h2.store` 引用只有 `store/fs/encrypt/FilePathEncrypt.java`）；改完重跑 `content_depth.py` 并重记 `content-depth.json`，同时重生成 outline。验收：`FileLock`／`FileLockMethod`／`DataHandler` 的 book-internal owner 是第 10 章；`content_depth` 绿；outline 的 `ownership_conflicts` 为空 | 已修复 · `book.toml [chapters.packages]` 改为 `"ch9-persistence-engine.md" = ["org.h2.store.fs"]`、`"ch10-locking-concurrency.md" = ["org.h2.store", "org.h2.util"]`，一个包回到一个章。读数：`content_depth.owner_map()` 改前 `FileLock`／`FileLockMethod`／`DataHandler` 都是 `[9]`，改后都是 `[10]`，`FilePath` 仍是 `[9]`（`org.h2.store.fs` 留在第 9 章）。重记 `baselines/content-depth.json`：条目总数 49 → 49，差别只有两处 `DataHandler is owned by chapter 9` → `chapter 10`（站点仍是 `ch1-2-architecture.md:2066` 与 `ch4-5-modules-processes.md:18`，净增 0——owner 改名不算新账，但「缺第 10 章指路」这两处仍是同一笔旧账）。`content_depth.py` 重跑绿；`ingest/outline.py` 重生成后 `ownership_conflicts` 为空，包归 `org.h2.store` 2,723 行／18 文件、`org.h2.store.fs` 1,345 行／8 文件、`org.h2.util` 14,471 行／49 文件，与拆分前同一份读数分到两章（outline 那一半的 diff 记在 rf-321 的证据里） |
| rf-319 | **已删文件还留在基线里**：`ch9-10-persistence-locking.md` 拆分后，七份基线仍以它为键（`code-density`、`editorial`、`figure-wide`、`figure-refs`、`figure-citations`、`box-alignment`、`diagrams`），`content-volume` 的收缩记录也还写着它；难处不在多一行，在它让新章没有记录——`code_density` 的 `if prior:` 只按 basename 比对，没记录的一章既不判回落也不打印，于是拆分后 ch9 的符号密度 0.58／千字符（全书最低）一路绿着过门禁 | 现状：七份基线加一份收缩记录里的旧键。动作：删旧键，各模块用自己的 `--update-baseline` 为两章各记一行；`figure-refs`／`figure-citations` 没有写入器，按模块读数补 0 行并在台账写明。验收：各基线里旧文件名 0 命中；两章各有记录；`baselines.py --check` 无空账无失主 拆分提交 `05f9b5461b` 之后未再重记基线；`baselines.py --check` 与七条门禁的读数 | 已修复 · ① 七份基线与一份收缩记录里的旧键清了，`prose_chapters.json` 核对后本来就没有旧键（拆分那次已重记）。② 重记走各模块自己的写入器：`code_density.py --update-baseline`、`editorial.py --update-baseline`、`figure_members.py --wide --update-baseline`、`readability.py --update-baseline`、`diagrams.py --update-baseline`；`figure-refs.json`／`figure-citations.json` 在工具链里没有写入器（`content_contract.py` 只读），按模块当日读数（变体引用 0 处、无引导句的图 0 张）各补 ch9／ch10 两行 0。③ 顺带补了 `diagrams.save_baseline()` 的包封：它原先把 `gate`／`keyed_by` 写成空串，重记一次 `baselines.py --check` 就说不出这文件归谁；现在写 `gate="ascii"`／`keyed_by="file::rule::content-hash"`，用例断言包封（`test_audit_diagrams`）。读数：旧文件名在这七份基线里 0 命中（`content-volume` 的收缩记录仍点名它，那是台账里的收缩条目、不是键，见 rf-323）；ch9 符号 0.58／千字符、坐标 0.23，ch10 0.89／0.29 先有了记录；`baselines.py --check` 绿。重记同时收下的回落都是「修好了才降」：图宽 ch7 3→1、ch8 5/3→1/1，ASCII 图超宽 20→4，ch1-2 符号密度 1.606→1.605（四舍五入差，判据容差 0.05） |
| rf-320 | **下限棘轮对「没记录的章」不判也不说**：`code_density` 的符号／坐标密度与 `prose_quality` 的逐章长句比，只在基线里有这一行时才判，缺行等于放行，报告里也看不出这一章没被量（`editorial.py` 的 `unratcheted()` 会打印，是这两个模块没有）；计数棘轮不受影响——缺记录即已接受 0，那是更严而不是更松（`lib/_baseline.ratchet` 写明了这一条） | 现状：两处 `if prior:`／`if name in recorded` 静默跳过。动作：报告里补一行「未记录」并把该章点名，写明它此时不判回落。验收：新增一章未记录时报告出现该行、退出码仍为 0；两条纯函数用例 `code_density.py` 的 `judged()`、`prose_quality.py` 的 `chapter_ratchet()` 与 `editorial.py` 的 `unratcheted()` 对比 | 已修复 · `code_density.py` 增 `unrecorded(rows, base)`，报告末打印「未记录：<章>（基线里没有它，本次只报读数、不判回落）」，`--json` 增 `unrecorded` 字段；`prose_quality.py` 增 `recorded_ratios()`／`unrecorded(report, recorded)`／`note_unrecorded()`，在逐章长句比之后打印同一句话（`--update-baseline` 刚写过，自然为空，两种沉默因此分得开）。计数棘轮不补这一行：缺记录即已接受 0，方向是更严不是更松（`lib/_baseline.ratchet` 的注释写明）。用例：`test_audit_code_density` 的 `test_an_unrecorded_chapter_is_named_instead_of_passing_silently`（把 ch2 的行从基线里删掉后报告点名、退出码仍 0），`test_audit_prose_quality` 的 `ProseUnrecordedTest` 两条（只点名没记录的章；没有基线时报告说得出话） |
| rf-317 | **切点判据看不见冒号枚举**：`data/language/zh.json` 的 `sentence_endings`／`sentence_end`／`clause` 三张表没有定义彼此的关系（`clause` 只有 `，`），所以 `rewrite.py split-sentences` 只在逗号上切；`stands_alone()` 也放过「从…到…」介词头与「分 N 种：A，B」这类枚举 | 三张表对齐；`stands_alone` 增「介词短语头」「冒号枚举未收全」两条否决 | 已修复 · ① 两张语言包（`data/language/zh.json` 与打包默认 `lib/_defaults/language/zh.json`）同步：`clause` 由 `，` 扩到 `，：`，`sentence_end` 仍是 `。！？`，`punctuation._note`／`style._note` 写明三张表各答什么（句末／切句候选／分句界）。② `_mdutil.hands_on_marks()` 由三张表推出「切了会把句子带走的分句符」（本书为 `：`），`rewrite.cut_of` 不在这类标记上下刀——原先切在冒号上会把「分两种：」改成「分两种。」。③ `stands_alone()` 增两条否决：右半以介词短语起头（`从 A 到 B——都将…`），左半的冒号枚举未收全（`分两种：A`，按 lead-in 里的数量词数项）。④ 口径裁定：**没有**让 `sentence_end` 与 `sentence_endings` 取值相同——`；` 在中文里是分句而不是句末，取值相同会让 reader 的「首句」在 `；` 处收尾，`comprehension` 的首句结论率第12章 76.9→84.6、附录 A 60.6→63.6（判据变松，正是 rf-313 那类「量错对象」）；「对齐」按「关系有定义、有测试钉住」兑现，`test_lib_punctuation` 的 `ThePackInForceIsAlignedTest` 三条钉 `clause ∩ sentence_end = ∅` 与 `sentence_end ⊆ sentence_endings ⊆ line_end`。⑤ `test_manuscript_rewrite` 的 `StandAloneTest` 五条：两种形状被拒、枚举完整时不拒、冒号不是切点、端到端 proposals 0 且理由码为 `HALF_ALONE`。读数：本书 `split-sentences --check` 的提案 143 → 142、拒绝 960 → 961，退出的只有 `ch1-2:428` 那个介词头提案（「介词短语头」按 `^从…到…` 收窄：按「介词开头」判会误拒 `对每行评估…`／`基于代价模型…` 这类自带主谓的句子，实测误拒 8 处）；`comprehension`／`style_rules`／`editorial`／`claims` 四条门禁读数与改前逐字一致 |
| rf-316 | **`split_sentences()` 返回的句子文本从第二句起整体左移**：`lib/_mdutil.py` 用 `cursor += len(piece)` 累加，而分隔式 `(?<=[。！？.!?])\s*` 会吃掉句末后的空白，于是第 k 句取到的是 `start_k − C_k`；读句子**文本**的判据（`prose_quality` 的句形、`claims` 的断言截取、`reader` 的段落分析）都在读错位的文本 | 用 `finditer` 重切（分隔符零宽化或 `re.split` 带 lookbehind），并补 `test_lib_mdutil` 用例 | 已修复 · `split_sentences()` 改成 `finditer` 取边界、按 span 切片：`split_sentences("第一句。 第二句。")` 由 `["第一句。", " 第二句", …]` 变为 `["第一句。", "第二句。", ""]`，句文本与其 span 一致。`test_lib_mdutil` 新增 `SplitSentencesTest` 七条（连续多句、句末跟一个空白、跟多个空白、跟换行、中英混排、无句末符号收尾、代码跨度里的点不切）。读数：逐章长句比按正确文本重记（`prose_chapters.json`），`prose_quality` 与 `compare_prose` 用例全绿 |
| rf-318 | **ch6-2 把 `pageSplitSize` 的默认值写成 4 KB（5 处）**：源码是 `DataUtils.getConfigParam(config, "pageSplitSize", cache == null ? Integer.MAX_VALUE : Constants.DEFAULT_PAGE_SIZE)`，而 `Constants.DEFAULT_PAGE_SIZE = 16 × 1024`；有 1 处连数值也写成 `4096` | 改成 16 KB／16384，并按框线宽度重排空白 | 已修复 · 5 处（第 2997／4173／4218／4223／4268 行）改为 16 KB，`16384` 同步；框线宽度按原宽补回，`readability`／`diagrams`／`captions`／`content_contract`／`structure` 均绿 |
| rf-308 | **ch8 是全书的证据洼地**：坐标 8.8／千行、符号 16.7／千行、覆盖率 16%，贴着 `evidence` 的下限（6.5／16.5）过线 | 在讨论具体实现的小节里补真实 `file:line` 与「类.方法(」形式的符号，不加水 | 已修复 · 12 处坐标写进 8.1.5／8.1.6／8.1.7／8.4.2／8.4.4／8.4.5／8.4.6／8.5.3／8.6.2／8.6.4／8.6.5／8.6.8 —— 全部给出真实位置（`Optimizer.canStop()` 在 `Optimizer.java:99`、`IndexCursor.find()` 在 `IndexCursor.java:289`、`TableFilter.getIndex()` 在 `TableFilter.java:940` 等，逐条在 `h2` 树里核过行号）。读数：坐标 8.8 → 11.2／千行、符号 16.7 → 18.3／千行、覆盖率 16% → 23%；`evidence`、`code_density`、`claims` 均绿 |
| rf-307 | **附录 B 结构失衡**：「源码版本变更说明」72 行、0 张图、1 节、0 处 `详见第X章` 交叉引用、0 道练习（`book_quality` 的 `cross_refs` 与 `exercises` 因此判红） | 补交叉引用与练习，不靠拉长篇幅 | 已修复 · 两个小节各补一句「详见第9章／第10章」，新增「B.3 本附录用到的坐标」表与「B.4 思考小结」三道练习（🟢★／🔵★★／🟠★★★，各带回指）。读数：`cross_refs` 0 → 2、`exercises` 0 → 3，`book_quality` 两条问题消失；`code_density` 与 `comprehension` 的棘轮同时守住 |
| rf-310 | **术语首次出现没有定义**：ch1 61.3%、ch3 68.7%、ch2 69.2% 的术语在首现处没有定义标记（`comprehension --explain` 逐条给段落） | 首现处补一句定义，不改术语表 | 已修复 · ch1 把 Engine／Database／Command／Expression／B-Tree／MVCC／Page／Parser／Mode／Prepared 的定义写进首现段落，ch2 补 AbstractAggregate／MVCC／MVMap／PageStore 一类，ch3 补 Database／FilePath 系列。读数：ch1 61.3 → 100.0、ch2 69.2 → 84.6、ch3 68.7 → 76.1；首句结论率与段落单一主题率棘轮同时守住 |
| rf-314 | **ruff findings 拉低代码质量到 70/100** | 修遮蔽并让评分用锁定版本的 ruff | 已修复 · `app/tui.py` 的分组循环重命名（`keys` 遮了同名 import，新版 ruff 报 `F402`）；`scorecard.code_score` 改用 `sys.executable -m ruff`（原先 `uvx ruff` 现拉最新版，规则一变评分就动）。读数：`ruff check src/python src/test` 通过，`scorecard`「代码 100」、综合 87 |
| rf-309 | **3 张图没有标注出处**：ch4-5 的 5-29、ch9-10 的 9-18、附录 A 的 A-16 —— 三张都是决策树/流程图，`--propose` 对 5-29 与 9-18 给「省略过多」、对 A-16 给「多候选」，而 `--apply` 只写唯一候选，于是它们一直没有陈述行 | 二选一：补 `源：` 行，或写明 `示意：` | 已修复 · 三张各补一条 `示意：`（它们画的是判断路径，不是某段声明的区间）；`provenance_required` 从 6 章扩到 9 章（加上 ch4-5、ch9-10、附录 A），这段话的缺口从此由棘轮兜住；`figure_provenance --propose` 对写不出候选的图直接给「→ 建议写 示意：」，不再只报拒绝理由。读数：`--report` 的「未标注 3 → 0」（示意 457 → 460），`figure_facts --require-provenance` 绿 |
| rf-315 | **封面「源码变更」报的是工具链的读取时间**：`manuscript/cover.py` 的 `source_facts()` 在 `book.toml [cover] changed_note` 未配置时回退到 `state/source-inventory.json` 的 mtime，再贴「源清单刷新」，于是每次重新 ingest 这一行都会变，与被分析的源码无关 | 这一行必须回答源码的问题 | 已修复 · `cover.py` 增 `_source_changed_date()`：从 `[sources].src_main` 向上找到 `.git`，用相对 pathspec 跑 `git log -1 --format=%cs`；取不到才回退到刷新口径。`GIT_TIMEOUT` 常量化。读数：该树返回 `2026-12-08`，与 `git log` 一致；两条用例（有历史取提交日期、无 `.git` 返回空） |
| --- | --- | --- | --- |
| rf-311 | **四层阅读阶梯在全书都不存在**：`book_quality.py` 的 `LADDER` 曾要求每个正文章有 `## N.M 模块版图`／`核心类型`／`关键 API 与源码坐标`／`阅读路径` 四节，本书 10 个正文章全部 0/4（目录按主题分节）；附录 A 的 `prerequisite_rate=0` 是 `comprehension` 的报告项，不在此判据内 | 层名交给书声明：`book.toml [chapters] ladder` | 已修复 · `book_quality.py` 增 `ladder_names()` 从 `book.toml [chapters] ladder` 读：声明了层名就逐章要求齐全，声明为空即判据不适用、报告写 `n/a`。本书声明为空。`config_schema.json` 登记 `chapters.ladder`。读数：`problems` 6 → 4，`chapter_ladder` 消失 |
## 归档

- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
- [`archived_review-findings.0.7.md`](../archive/v0.7/archived_review-findings.0.7.md) — 0.7
- [`archived_review-findings.0.8.md`](../archive/v0.8/archived_review-findings.0.8.md) — 0.8
