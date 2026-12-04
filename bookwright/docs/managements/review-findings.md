# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 194`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-191，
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


| rf-186 | **EPUB 阅读侧判据从未执行**：`deliver` 之后没有 `dist/epubcheck.json`，`logs/bookwright.log` 里连 `[skip]` 行都没有，而 `testplan` 把这条读数记为 P1 | **已修 CI 一半**：`.github/workflows/book.yml` 的 slow job 增加「install epubcheck」步骤（下载 5.1.0 的 zip、解到 `data/tmp/epubcheck`、把 `EPUBCHECK_JAR` 写进 `GITHUB_ENV`），于是该 job 的交付会真的跑一次阅读侧校验。**本机仍缺 jar**：`scripts/bootstrap.sh --with-epubcheck` 在本机卡在下载（外网受限），所以 `dist/epubcheck.json` 还没有——验收条件不变：本机装上后 `deliver` 产出该摘要并打印「已校验」，破坏 `toc.ncx` 的 `playOrder` 判红 |

### H3 — 持续监控：兼容残留

> 空表 = 没有兼容残留。判据与口径只在 `technical.md` §3.1：**旧产物能让当前行为不正确**才算，
> 「旧文件还能读」不算。复查时按旧配置项／配置文件／数据文件／数据结构／缓存结构／内部 API 逐类比对。

| # | 问题 | 修复方向 |
| --- | --- | --- |

| rf-192 | **「子集」判据把端到端用例误判成冗余**：`test_redundancy` 的 SUBSUMED 只比较「用到了哪些符号」，于是任何 CLI 级／端到端用例都像是单元模块的复制品——`test_app_tui_interaction.py`（941 行，驱动真实菜单）、`test_audit_order_dependence.py`、`test_source_symbols.py` 三条因此被塞进 accepted 基线，而删掉它们就会丢掉入口层唯一的端到端覆盖 | **已修复**：判据加一条——凡是**调用 `main(`／`subprocess`／`run_gate`** 的套件视为端到端，不参与「子集」比较（单元模块无法复述端到端行为）。三条 accepted 随之清空，基线只剩说明；用例 `test_an_end_to_end_suite_is_not_a_restatement` 钉住这条，反过来「纯单元子集」仍判红 |

| rf-193 | **xdist 在 Windows runner 上死锁，原因未定**：`check.ps1 p0`（含三千余条单元用例）在 `windows-latest` 上并行跑时，打完第一行日志后 30 分钟零输出、被 `timeout-minutes` 取消；同一套用例在该 runner 上串行能跑完（只是超过 30 分钟上限）。`BOOK_TEST_WORKERS=1` 是绕开而不是解释 | **调查计划**（需要一台 Windows，CI 或本机）：①先量串行全套在该 runner 上的真实耗时（够不够 30 分钟）；②以 `-n 2` 跑一层用例子集并开 `-v --timeout`，定位停在哪个用例；③重点怀疑**嵌套进程池**——`lib/pdf_pages.py` 在 xdist worker 里再开 `ProcessPoolExecutor`，而 Windows 只有 spawn，worker 内部的池会重新导入主模块；对照项 `lib/_proc.py` 的 `start_new_session` 与 `os.killpg` 都是 POSIX-only。**候选修法**（不必等 Windows 就能做）：在 xdist worker 里（环境变量 `PYTEST_XDIST_WORKER` 存在时）把页文本的并行数降到 1，让 worker 内不再派生子进程；验收是在 Windows 上 `-n 2` 跑完整套不再挂起，且 `page_workers()` 的现有用例仍绿 |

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
| rf-185 | **`test_render_second_book_end_to_end`（slow 档）的书是「第二本书」的假书，仍按旧布局搭**：它从本书 `meta/`、`manuscript/`、树的 `data/{config,language}` 拷骨架，再把两章正文写进真书的章节文件名；迁移后书名、章节表与目录都对不上了——用例仍会写进旧路径、或者产出的合并稿里一章都没有。同时暴露一处产品缺陷：`to_pdf.py` 的「内容起始页」诊断打印会索引到 `match_counts` 之外（两页的书直接 IndexError），而外层 `except Exception` 把它报成「Outline generation FAILED」 | **已修产品侧**：诊断打印对两端都做边界判断，异常消息改为带类型与位置（`to_pdf.py:275` 的越界不再被藏成一句话）。**待修测试侧**：夹具应改为「按 `book.toml [chapters].files` 声明的前两章写入正文、删掉其余章节与前件/后件」，并断言合并稿的 `#` 标题与 epub 章节数 |
| rf-154 | **Windows job 从未给出结论**：`dev` 上的 `windows-latest` job 一直以 `cancelled` 收场 | **已修复并验证**（北京时间 2026-12-04 20:42，运行 47336501213，提交 `465612c6`）：两个 `.ps1` 包装器步骤各 1 秒内完成——`bookctl.ps1 help` 解析到解释器、`check.ps1 p0 --only "lint,fast-gates"` 跑完八个门禁脚本，job 绿。过程与原因：①早先的 `cancelled` 是我们自己的 `cancel-in-progress: true` 打断了下一次推送的运行（改为 `false`，运行排队）；②`check.ps1 p0` 的完整档在该 runner 上跑不完（xdist 死锁；串行也超 30 分钟上限），job 的主张收窄为「包装器能解析解释器并执行门禁」，单元套件交给 Linux 的 3.11／3.13 两个 job；③收窄后第一次运行红了 1 分钟，日志一句话说清原因——PowerShell 把 `--only lint,fast-gates` 当数组传，到 Python 侧成了一个带空格的参数（`unknown step(s): ['lint fast-gates']`），加引号即绿。**教训**：前几轮把「被取消」当成「在跑」，没读作业日志就承诺结论 |
| rf-187 | **基线评审人允许机器名**：`perf.json` 的 `reviewed.by` 是 `worker`，与「基线必须具名评审人」冲突；`perf_baseline` 只校验非空，没有区分「谁负责」与「谁生成」 | **已修复**：责任与生成拆成两栏——`reviewed.by` 只收承接责任的人，`generated_by` 记录 `worker`／`ci` 等自动化；判据收敛到 `lib/_baseline.reviewer_problem()` 一处（空值、`worker`／`bot`／`agent`／`ci`／`github-actions`／`*[bot]` 一律拒绝并提示写 `generated_by`），`perf_baseline` 与 `content_volume` 都走它，`--generated-by` 新参数落进记录。`perf.json` 现有那条已改为 `by: Stallman WANG` + `generated_by: worker`。用例：`test_lib_baseline.ReviewerTest` 四条（人名通过、空值拒、机器名拒并点名生成栏、信封记录生成者）与 `test_audit_perf_baseline` 一条（机器名被拒 + 生成者落盘） |
| rf-188 | **outline 阶段重复抽取整本 PDF**：`text-layer` 已抽过 848 页、`verify_pdf` 再抽一次，outline 又扫一遍（26.6s/次） | **已修复**：`to_pdf` 的大纲改成读 `lib/pdf_pages.cached_page_texts()`（键为文件身份 mtime+size），不再自己用 pypdf 扫一遍。**实测**（同一棵树、同一份 HTML，三次 `deliver --only to_pdf`）：`outline` **26.57s → 9.04s → 10.39s**，且抽样文本层仍绿；`weld` 的 `_texts()` 也改为同一缓存，**37.95s → 19.68s**。整步 `to_pdf` 由 132.4s 降到约 112s |
| rf-189 | **weld 仍是交付最大单项（39s，缓存命中不降）**：缓存只省字体程序构造，逐页内容流改写与整档重存是主成本，这笔账从来没分开量过 | **已修复（先量后改）**：`pdf_font_merge` 在改写后与 `document.save` 后各加一个阶段读数。**实测**：`weld.rewrite` **10.52s**、`weld.save` **0.59s**，而 `weld` 合计 37.95s——所以「增量保存」只能省下 0.6s，不值得做；真正的重复劳动是 `_texts()` 对改写稿又整本抽一次文本（约 8s）与 `_fonts`/`_weld_all` 的程序构造。改为共用 `pdf_pages` 页文本缓存后 `weld` **37.95s → 19.68s**，页数、逐页文本、采纳判据全部不变 |
| rf-190 | **交付日志可能没落到树级日志**（提出时的依据是 `logs/bookwright.log` 里查不到 deliver 行） | **已核销（前提不成立）**：`logs/bookwright.log` 里 15:24–15:26 有完整的一次交付——`stage to_pdf.*` 十行、`step to_pdf ok (132.44s)`、`make deliver done in 150.39s`、`action deliver-all done rc=0`，与 `perf-history` 的记录逐值相同；提出时用的是 `grep 'stage '` 之外的错误模式，漏掉了 `make` 打的那几行。`child_env()` 继承 `os.environ`，`BOOK_LOG_DIR` 不会被 TUI 剥掉，因此不改代码 |
| rf-191 | **印刷版仍偏松**：正文 9.7pt、行距系数 1.46、每页 51 行、831 页（`rf-141` 记为取舍，没有棘轮） | **已核销（与 `plan-36` 同一件事，归入计划）**：这是「接受哪一档版式」的决策而不是缺陷——`plan-36` 已登记同一组读数（9.7pt／1.464／51 行／831 页）与同一动作（两档各跑一次 `print`，选定后写进版式表），台账不再重复记一条；本条只保留发现时的读数作为那次测量的起点 |

## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
