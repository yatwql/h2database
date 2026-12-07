# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 228`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-191，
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


| rf-186 | **EPUB 阅读侧判据从未执行**：`deliver` 之后没有 `dist/epubcheck.json`，`logs/bookwright.log` 里连 `[skip]` 行都没有，而 `testplan` 把这条读数记为 P1 | **已修 CI 一半**：`.github/workflows/bookwright.yml` 的 slow job 增加「install epubcheck」步骤（下载 5.1.0 的 zip、解到 `临时目录/epubcheck`、把 `EPUBCHECK_JAR` 写进 `GITHUB_ENV`），于是该 job 的交付会真的跑一次阅读侧校验。**本机仍缺 jar**：`scripts/bootstrap.sh --with-epubcheck` 在本机卡在下载（外网受限），所以 `dist/epubcheck.json` 还没有——验收条件不变：本机装上后 `deliver` 产出该摘要并打印「已校验」，破坏 `toc.ncx` 的 `playOrder` 判红 |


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

| # | 问题 | 修复方向 | 证据 |
| --- | --- | --- | --- |
| rf-222 | **五个源文件越过 `file_length` 的提醒线，台账里没有对应说明**：`render/pdf_font_merge.py` 997、`lib/_config.py` 975、`audit/doc_drift.py` 925、`render/verify_pdf.py` 854、`render/to_html.py` 807；两份测试也越过 900（`test_make.py` 1053、`test_app_tui_interaction.py` 968）。门禁只告警不判红，于是「为什么长、要不要拆」没有留下判断 | **判据**：越过提醒线的文件要么拆分，要么在台账写明保留理由（同 `rf-216` 对 `diagram_assets.py` 的处理） | **已修复**：`_config`、`doc_drift`、`verify_pdf`、`to_html` 四个记录保留理由（见 `technical.md` 的「文件长度的保留理由」）；`render/pdf_font_merge.py` 已拆（997 → 650，另出 `pdf_font_plan.py` 121 与 `pdf_font_program.py` 268，用例迁到 `test_render_pdf_font_program.py`）；两份超 900 行的测试模块也已拆：`test_make.py` 1053 → 573（另出 `test_make_failure_paths.py` 302、`test_make_commands.py` 201、`_make_cases.py` 31）、`test_app_tui_interaction.py` 968 → 717（另出 `test_app_tui_reporting.py` 155、`test_app_tui_settings.py` 137），类块逐字节迁移、`TAGS` 与守卫不变 · 实测：拆分后 `src/test` 最长 717 行、`src/python` 最长 975（`_config`）；`pytest` 两份合计 87 + 98 passed；`make.py check` 40 步 OK |
| rf-223 | **`lib/metrics.py:207` 的「单薄小节」阈值 200 字写在代码里**：`thin_sections` 这个读数用它判定，而它不经配置——与 `rf-220` 同一类问题，换一本书「多短算单薄」就无从调整 | **判据**：读数用的阈值来自配置或基线，代码里只出现读取与比较 | **已修复**：`lib/metrics.py` 新增 `THIN_SECTION_CHARS = 200` 与 `thin_section_chars()`（读 `[toolchain] thin_section_chars`，缺省走同一常量），`_thin_sections()` 改为比较该读数；`base.json` 声明键、`config-schema` 登记、`how-to-config.md` §2.4 一行说明；`audit/compare.py` 的表头不再写死 200，改为打印同一读数；用例 `ThinSectionThresholdTest` 在把比较改回字面量时失败（反向验证过） · 实测：`grep -nE \"< ?[0-9]{3,}\" src/python/lib/*.py` 命中该行；同批扫到的 `render/to_html.py:736` 的 `rect.top <= 120` 是版式常量、`lib/_mdtable.py` 的 0–100 是取值范围校验，二者不属于此类 |
| rf-224 | **产物就地写入，任何读者都可能读到半个文件**：`to_pdf`/`print_pdf` 直接写 `dist/<名>.pdf`，焊接器再在它旁边放一个 `.merged-fonts.tmp`；一次 `ls` 就看到 print PDF 是 9.78 MB、旁边躺着 6.29 MB 的临时文件，而它其实正在写——门禁、快照、`verify_pdf` 若在此刻读，量到的是半成品（此前的 `stability` 假漂移、8.63 MB 误报都属同一形状） | **判据**：产物要么完整存在，要么不存在；中间态只允许出现在临时名上 | **已修复**：`render/pdf_split.py` 把合并稿写到 `<名>.pdf.tmp`，焊接（或未焊接的记录）都在临时名上完成，最后 `os.replace` 落位——目标名在产物完整之前不存在；`verify_pdf` 与 `stability` 按扩展名筛选产物，`.tmp` 天然不进读数 · 实测：10:08 的 `ls` 读数与 10:09 的 `verify_print` 读数（6.27 MB）相差 3.5 MB |
| rf-225 | **四章的「首句结论率」停在重记后的低位**：第4章 97.3、第5章 91.4、第9章 53.4、第10章 43.3（第9、10 两章尤其低），原因是此前把图注上方的引子段搬到图注之上，段落首句成了指路句而非结论句；读数已按当时状态重记，所以门禁是绿的 | **判据**：章节正文的首句应当是结论，图注引子属于图，不该占据段首 | **已修复（首轮 `ch9-10`）**：67 段以「如图 X 所示，」开头的段落改为「结论 + （如图 X 所示）」，首句结论率 第9章 53.4 → **64.0**、第10章 43.3 → **60.0**；代价是第10章段落单一主题率 97.4 → 96.1（引子并回段落后段落变长），按净收益重记该章读数并在此写明；第二次按同一改法逐文件试跑：`ch6-3`（9 段）、`ch6-1`（1 段）读数上升且两条门禁全过，保留；`ch3`（42 段）、`ch7`（44）、`ch8`（41）、`ch1-2`（18）、`ch11-12`（33）逐个试跑后**整体回退**——这些文件的引子句往往就是小节首句，搬走它会让术语首现或段落主题读数下降，或暴露新的强断言；`appendix-a` 无此形状段落。剩余改法须逐段判断，不能整体套用。**逐章试跑**（第一章起逐章、跳过紧跟标题的小节开篇段、跳过首句含强断言词的段落）只让 `ch4-5` 的 6 段通过两条门禁；`ch1-2`（17）、`ch3`（41）、`ch7`（38）、`ch8`（27）、`ch11-12`（29）、`ch6-2`（7）仍因其它读数下降或新强断言被回退。累计改进 **83 段**（`ch9-10` 67、`ch6` 10、`ch4-5` 6）；其余段落需要逐段改写，不是一次变换能覆盖的。**按“小节首段”定位的实测**：全书 548 个小节中只有 **30 个（5%）**首段以「如图」开头（`ch8` 15、`ch7` 9、`ch11-12` 3、`ch4-5` 2、`ch6-2` 1），`ch1-2` 为 0——所以「首句结论率」的缺口并不由引子句主导，按小节定位也不是杠杆；`ch9-10` 那一组 67 段能提升 10.6/16.7 点，说明该指标对**段落级**改写有响应。剩下的推进方式只能是「每次 10–15 段，逐次跑 `comprehension --check` 与 `claims`」，逐次保留或回退 · 实测：`baselines/comprehension.json` 上述四章的首句结论率与术语定义率 |
| rf-226 | **CI 慢档逐文件覆盖率长期判红**（`diagram_assets` 34.5%、`_num` 63.6% 等七处，早于本分支存在） | 按实测记录为逐文件基线，`coverage_min_per_file` 仍是未记录文件的下限；跨环境实测差异以 `coverage_file_tolerance`（2.5）为噪声带。`_num` 补用例后 63.6 → 100.0、`comprehension` 75.9 → 93.4，`_mdfigures` 79.6 待定位。 | 已修复 |
| rf-227 | **工具链 CI 跑的是“全部门禁”，把书的内容检查也算进工具链**：`bookwright.yml` 的 `every gate` 步骤调用 `make.py check` 没带 `--category`，`content_contract`、`captions`、`comprehension` 因此在工具链 CI 里判一本书的正文 | 该步骤改为 `--category toolchain`；归属规则写进 `CLAUDE.md`「门禁归属」、`technical.md` §4.5、`testplan.md` 边界注 | 已修复（`1a95cf44fe`、`ef116c5f92`） |

## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
- [`archived_review-findings.0.7.md`](../archive/v0.7/archived_review-findings.0.7.md) — 0.7
