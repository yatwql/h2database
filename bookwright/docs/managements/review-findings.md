# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 357`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-342，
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

在办 1 项，在 H2 表：**rf-186**（本机缺 java 与 epubcheck 运行时）。
H1、H3 空。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-186 | **EPUB 阅读侧判据从未执行**：`deliver` 之后没有 `dist/epubcheck.json`，`logs/bookwright.log` 里连 `[skip]` 行都没有，而 `testplan` 把这条读数记为 P1 | 纯 Python 的 `pyepubcheck`（0.1.0，无 Java，读展开目录/OPF/XHTML/CSS/NCX，出 JSON）可作本机代理判据，但作者自陈「尚不是 Java 版的完整替代」——用它做本机日常、把真实 epubcheck 留在 CI 作权威；CI 一侧已装：`.github/workflows/bookwright.yml` 的 slow job 增加「install epubcheck」步骤（取 5.1.0 的 zip、把 `EPUBCHECK_JAR` 写进 `GITHUB_ENV`）。本机仍缺 jar 与 java 运行时：`scripts/bootstrap.sh --with-epubcheck` 卡在下载（外网受限），本机的验收条件是装上后 `deliver` 产出该摘要并打印「已校验」，破坏 `toc.ncx` 的 `playOrder` 判红 | `deliver` 后无 `dist/epubcheck.json`；CI 侧步骤见工作流，本机缺 java 运行时 | 待处理 |
| rf-356 | **一批用例断言过松，门禁的退出码被当成「0 或 1 都算过」**：13 条用例写 `assertIn(code, (0, 1))`，其中 JSON 输出类（`json_output_*`）与「被报告即失败」类（`*_is_reported`）本该是确定的 0／1 | 逐条按语义收紧：JSON 模式断言 0、「被报告」断言 1；两处 `code is None` 的契约（`doctor`／`archive --json` 无失败时返回 None）保持原样 | 已修复／已核销 · 收紧 13 条（JSON 6 条 → `assertEqual(code, 0)`；`reported` 7 条 → `assertEqual(code, 1)`），`src/test/test_make.py`、`test_manuscript_archive.py` 两条属于「无失败返回 None」的契约，回到原判据并注明；`test_redundancy` 与 `test_meta_taxonomy` 复核为干净（无重复体、无空断言、无标签错配），跨文件同名用例 36 组经抽样核对分属不同模块，不是重复 | 待处理 |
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
| rf-355 | **测试会重建生产产物**：一次 `p0` 跑完，`dist/` 的合并稿与 HTML 的 mtime 从 21:29 跳到 21:36（晚于交付记录），内容是字节相同的确定性重建，所以数字没漂，但 mtime 变了；这也正是之前那次 `p0` 判红的真实原因（守卫报 `rewritten dist/…md`、`…html`），我先前把它归因于「并发跑了两份 p0」是错的 | 找出重写生产 `dist/` 的那条用例并让它落到 fixture 沙箱；守卫按内容而非 mtime 判定，或让重建只在沙箱里发生 | 已核销（误判）· 复现两次都不成立：整套 `check.sh p0` 跑完 `dist/*.md`、`*.html` 的 mtime 不变；把 470+ 个测试文件分成六块逐块跑，六块全部干净。21:36 那次重建是**另一个进程**（同一时段的一次交付/构建）写的，不是测试写的；最早那次 `p0` 判红则是守卫的会话快照期间被那个进程改了内容。本条最初把它记成「测试重建生产产物」，是我在没有复现的情况下下的结论，记录在此以免再被引用。 |
| rf-354 | **`os.path.relpath` 在 Windows 上跨盘抛 `ValueError`**：`check_runner` 有五处把路径折成「相对检出」，而 Windows 上 `D:` 相对 `C:` 无法相对化，于是日志/报告那一行直接崩溃（CI 里 `test_two_runs_of_a_day_share_one_journal` 就是这样红的） | 统一走 `repo_relative()`：能相对就相对，跨盘返回自身并统一分隔符 | 已修复／已核销 · `check_runner.repo_relative()`：能相对就相对，跨盘（Windows `D:` 相对 `C:`）返回自身并统一分隔符；五处调用点全部改走它。同时把三处「平台无关」的单测钉到 POSIX 口径（显式 `windows=False`），`_proc` 的两条进程组用例在 Windows 上带理由跳过。用例 `RepoRelativeTest` 两条。 |
| rf-353 | **交付的鲜度判据跑在印刷版之前**：`artifact_freshness` 排在 deliver 组末尾（实测 21:02:36），而 `print_pdf` 与 `verify_print` 在 21:04:06／21:04:21 才跑；印刷版重建之后没有任何一步再核「记录与磁盘一致」，一次坏的印刷版会被记录进 `artifacts.json` 并通过 | 把 `artifact_freshness` 也排进 print 组末尾（写完记录再判），或让 `deliver_all` 在最后一步统一判一次 | 已修复／已核销 · 真正的原因是执行顺序取自 `STEPS` 的声明次序，`GROUPS` 里的元组只决定「谁属于这一组」——改了两处 `GROUPS` 元组并不改运行次序。现在 `STEPS` 里排成 `print_pdf → verify_print → artifact_manifest → artifact_freshness`，`deliver` 组同理以 `artifact_manifest → artifact_freshness` 收尾；解析出的实际顺序已核（deliver 八步、print 四步）。用例 `test_toolchain_contract.DeliveryOrderCase::test_the_delivery_record_closes_every_group_that_writes_artifacts`：两组都以 `artifact_manifest`、`artifact_freshness` 结尾，且都在写入方之后——这条把 rf-351 与 rf-353 一起钉住。 |
| rf-352 | **Windows 作业不跑测试，rf-193 的三条判据无人验**：`Windows wrappers` 只跑 `check.ps1 p0 --only "lint,fast-gates"`（7.85s 通过），pytest 从未在 Windows 上执行；`testplan.md` §1.4 把该作业当日志判据，于是「p0 不挂起」「命令行没有 -n」两条永远不被它证明 | 让 Windows 作业跑 `p0`（本身就是串行一个进程），或单列一条只跑测试的命令，§1.4 的判据与作业实际执行的内容对齐 | 已修复／已核销 · Windows 作业补三步：`tests_command()` 的命令行断言（必须没有 `-n`）、`test_lib_proc`／`test_lib_pdf_pages`／`test_check_runner_units` 三个平台敏感模块的 pytest、以及原有的 `p0 --only "lint,fast-gates"`。`testplan.md` §1.4 按作业实际执行的四步重写，并把「PDF 文本层串行」明确标为尚未覆盖（作业不构建产物）。下一步的判据是下一次运行 `Windows wrappers` 作业的日志。 |
| rf-351 | **交付记录写在印刷版之前**：`deliver_all` 的顺序是 build → deliver → print，而 `artifact_manifest` 排在 deliver 组的末尾，于是记录在印刷版 PDF 重建之前就落盘；实测记录里印刷版 6,536,449 字节、磁盘上是 6,536,410，差 39 字节。`artifact_freshness` 只比正文摘要不比产物，所以照样绿 | `artifact_manifest` 也排进 print 组（写完印刷版再记），并让 `artifact_freshness` 一并比对记录里的产物大小 | 已修复／已核销 · `artifact_manifest` 同时排进 print 组（写完印刷版再记），`artifact_freshness` 一并比对记录里的产物大小，记录之后重建过的产物按字节数点名。本次重记后记录与磁盘一致。用例 `test_render_artifact_manifest.SizeTest` 两条。 |
| rf-350 | **`pipe_rows` 把折行的表格碎片各算一行**：`lib/metrics._pdf_text_layer` 数文本层里 ≥3 个竖线符号的行，围栏内的 ASCII 表格一旦在 PDF 里折行，同一个表就贡献多行——同一张 mvstore 表在旧版占 332–333 页、8 行连续，当前被拆到 328 页成多段，计数由 89 涨到 99 | 按「连续的同宽竖线行算一个表」计数，或同时对「整行宽度」计一次，使读数反映表格数量而不是折行次数 | 已修复／已核销 · `lib/metrics._complete_rows()`：只数两端都是竖线的整行，围栏内 ASCII 表被折出的碎片不再各算一行；同一口径下旧版快照 7、当前 8，增量与「新增一张表」一致。`compare.py` 的标签改为「整行表格行（文本层）」。用例 `test_lib_metrics.PipeRowTest` 三条。 |
| rf-349 | **目录页码只在交付那一刻存在**：`render/toc_pages.apply()` 由 `to_pdf` 把页码写进 HTML 的 `#toc-page-nav`，但映射不落盘；之后任何一次 `to_html` 重建（`p1` 的 build 步就会跑）都把 658 处 `toc-page-num` 冲成 1 处，交付出去的 HTML 于是没有目录页码 | 把页码映射落盘（如 `state/toc-pages.json`），`to_html` 重建时按它重新盖章；或让交付链在最后一次 HTML 构建之后才盖章 | 已修复／已核销 · `render/toc_pages` 增加页码映射的持久化：`save_map()` 在 `to_pdf` 盖完章后把 keys／pages 与合并稿摘要写进 `state/toc-pages.json`，`to_html` 写完盘后 `reapply()` 按记录重新盖章；摘要不符（正文变过）就不盖，宁可没有页码也不盖错。用例 `test_render_toc_pages.PageMapTest` 四条。 |
| --- | --- | --- | --- |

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
