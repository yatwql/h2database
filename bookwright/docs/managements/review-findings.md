# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 388`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-384，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有
一部分落地，余下仍开放）、`已修复`（当前版本，已修复的行可随时迁入当前版本目录）、`归档`（`docs/archive/`
下的历史台账）。已修复的行**随时**可迁入当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时再把剩下的
整段快照一并迁出。不写「已解决」「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。
`进行中` 有义务：状态栏各用一句说清**已落地的是什么**与**仍开的是什么**，两句缺一句就等于没标状态。

---

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档。

待处理 0 项（H1–H3 三张表都空）。「登记」一表只留拆分方向，不阻塞。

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
| `src/python/manuscript/diagram_assets.py` 890 行 | 占比 80%，三类动作挤在一处：围栏定位与锚回（`owned_fence`/`gaps`/`normalise`）、SVG 与 ascii 两种写法的装配（`write_asset`/`render_*`）、CLI 与批处理编排。拆分方向：把「动作分发与批处理」留在原文件，把「写 asset 的两种形态」拆出去；`DRAWN_ELEMENTS` 的空图判据与两种形态一起走 |
| `src/python/ingest/chapter_body.py` 775 行 | 占比 78%，正文的九组小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）留在 `ingest/chapters.py`。拆分方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线；句式规则按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。剩余方向是句切分 |
| `src/python/lib/_config.py` 998 行 | 占比 99%，**余量只有 14 行，不得整文件重排**：一次格式化就能越过上限。版本与最后改动日期在 `lib/_book_versions.py`（`BookVersions` 由 `Config` 继承，门面与模块属性转发不变）。拆分方向是「书目发现／配置加载」与「路径与策略」两段；三处内部依赖：`_IMPORT_ROOT` 由发现逻辑算出、`ConfigError` 被两侧共用、`candidate_books()` 反过来用 `Config`——先把前两者下沉到新模块、`candidate_books` 留在门面，才能避开循环导入 |

## 已修复

| # | 问题 | 修复方向 | 证据 |
| --- | --- | --- | --- |
| `rf-378` | 格式 churn 的判据只认空白差异（`git diff -w` 前后同一路径即算），而一次格式化同时会把单引号改成双引号、把实参拆行——`-w` 仍报这处差异，于是这类 churn 既不被点名，也就照样带进了提交。工作区当时正躺着这样一批：8 个文件（2 个源文件 + 6 个用例）全部是 AST 等价的改写，`scripts/check-churn.sh` 一个都没报 | 判据改成按 AST 相等判（`lib/_churn.py` 的 `same_syntax()`，`ast.dump` 逐字比较），`.py` 在空白判据之外再问一句「两版是不是同一段代码」；判据从 `check_runner.py` 抽出成独立模块，该文件由 1000 行（正好等于 `style.json [limits] sources` 上限、再写一行就红）回到 979 行 | 已修复：`test_lib_churn.py` 钉住「引号归一化算 churn」「真实改动不算」「新文件不算」「Markdown 仍走空白判据」；抽出后立刻在工作区当场点名了那 8 个文件，按 `git checkout --` 复原，工作区回干净，`scripts/check-churn.sh` 退出 0 |
| `rf-379` | 同一道阈值的兜底值与其默认值分歧：`_config.THRESHOLDS.get(key, n)` 的第二个参数是同一事实的第二份声明，而「一本书什么都不声明时得到什么」只在 `lib/_defaults/` 一处。`chapters_min_cross_refs` 曾分歧（默认 2、兜底 1）：声明键缺失时门禁会静默按更松的数判，报文里看不出用了哪个数；其余八处兜底（`index_*` 四项）与打包默认一致，但没有任何判据拦住它们下次不同步 | 兜底值与打包默认对齐（今日判定零变化），并在 `style_schema.py` 新增 `COPIES` 判据：源码里出现的 `THRESHOLDS.get("键", 数字)` 必须与 `lib/_defaults/` 的默认值一致，否则判红并同时点名两侧；打包默认没有的键是代码自己的量纲默认值，不在判据范围 | 已修复：`test_audit_style_schema.py` 三条用例（一致即过、分歧点名两侧、未声明键放过）；对齐前判据命中 `crossrefs.py`，对齐后 `style_schema.py` 退出 0 |

| `rf-380` | `folder.md` 自己声明的用例总数无人核对（当时写 244／9，实测 294／8）。`doc_drift` 比的是目录里的**文件集合**，不是那句把它们加总的句子，于是每加一个门禁/用例文件，这个数就 silently 落后一格（这次落后 50）。 | 新增 `audit/doc_registry.py` 的 `check_suite_counts()`（`TOTAL`，由 `doc_drift` 调用）：把 `folder.md` 的「共 N 个测试模块、M 个夹具/工具模块」与 `src/test/` 的实测数逐项比，不符即判红并同时点名两侧；没有这句总数时不算缺口。 | 已修复：`test_audit_doc_drift.py` 三条用例（相符即过、陈旧时两侧都点名、没有总数不判）；`folder.md` 已改为 294／8，`doc_drift.py` 退出 0 |
| `rf-381` | 文件夹地图只被比「管理文档」与「测试套件」，`src/python/` 的模块没人比：17 个模块（`audit/placeholders.py`、`lib/_mdfigures.py`、`manuscript/rewrite.py` 等）在 `folder.md` 里没有行，地图读起来却像全的——新模块落地时只补了自己的用例行，自己的行漏了也没人发现。 | 新增 `audit/doc_registry.py` 的 `check_module_map()`（`MODULE`，由 `doc_drift` 调用）：`src/python/` 下每个模块（`__init__.py` 除外）必须在 `folder.md` 里被点名，裸名（`` `wrap_lines.py` ``）与带目录（`` `manuscript/wrap_lines.py` ``）都算登记；未登记即判红并点名路径。 | 已修复：`test_audit_doc_drift.py` 两条用例（未登记即报、带目录前缀算登记）；17 行已补进 `folder.md` 各自的分节表，`doc_drift.py` 退出 0 |

| `rf-382` | 同一道读数两个数、松的那个说了算：`style.json` 的 `prose.chapter_long_ratio_max` 是 64%，而同一份读数在 `long_ratio_bad` 里把 31% 叫「坏」，实测最差章 23.2%——上限要涨到实测的 2.8 倍才响，等于没有。更要紧的是这个上限与逐章记录值（`baselines/prose_chapters.json`）判同一件事，而两个执行点都不在 `make.py` 的步骤表里：`prose_quality.py` 被归为「记分板消费的读数」，记分板只看 `composite` 不看退出码，于是 ch3 的长句比早就从记录 14.7% 漂到 14.9%（模块自身退出 1），`make.py check --category content` 27 步仍然全绿。 | 删掉全局上限：逐章记录值就是判据（`--ratchet`），并在 `make.py` 的 verify 组加一步 `prose_ratchet`，让「一章变难读」变成会红的东西；综合分仍归记分板，不进门禁。ch3 的一处长句按 `manuscript/split_long.py` 切开，比值回到 14.6%（≤ 记录 14.7%），不动记录值。 | 已修复：`prose_quality.py` 的 `--ratchet` 只判棘轮并打印「记录只许降」的处置；`make.py` 新增 `prose_ratchet` 步（`gate_trace` 认它，testplan 已登记）；`style.json`、`lib/_defaults/style.json`、`config-schema.json` 三处去掉 `chapter_long_ratio_max`；门禁步现在退出 0，删键前以 ch3 14.9% 复现过退出 1 |
| `rf-383` | 内容体积的下限有两个来源：门禁 `content_volume.py` 用 `base.json [toolchain] content_floor_ratio`（0.95），而界面读数 `lib/_volume.headroom()` 读的是基线文件里记下的那份快照——TUI/Web 会说「再少 N 行即判内容变薄」，那个 N 用的是别的数。同名的 `page_ratio`/`size_ratio` 更是记了从没人读回。 | 下限是策略、不是历史事实：`_volume.py` 与 `content_volume.compare()` 都改读 `_config.THRESHOLDS`；两条写基线的路径（`--update-baseline` 与 `--from-snapshot`）不再落 `thresholds` 块，旧文件里的这个块按遗留忽略。 | 已修复：`content_volume.py` 退出 0，`baselines.py --measure` 的篇幅读数与门禁同源；旧基线仍可读（缺 `thresholds` 时不再回退到那份快照） |
| `rf-384` | `book.toml` 两处注释与事实相反：`[chapters.packages]` 写「每个源包恰好由一章描述」，实测 58 个包里 20 个有主、38 个没列入（`org.h2.expression.aggregate`、`org.h2.fulltext` 等）；`[quality] chapter_lines` 写「实测 2,153–4,464 非空行」，实测已是 2,262–4,487。前者让读者以为归属表是全的，后者把一份会变的读数钉死在注释里。 | 注释改成实际规则：只描述被分析的包、匹配是精确包名不向前缀继承（父子包分属不同章因此不冲突）；章长注释不再写死读数，指到 `book_quality` 每次运行的打印。 | 已修复：`book.toml` 两段注释改写；`node_modules`… 无（不动判据，只改说法） |
| `rf-385` | 合并稿的重复句没有判据：手稿侧 18→20 句，合并稿侧 29→**60** 句（+107%），差的 30 句来自生成块的表头与说明句。`style` 的重复句按手稿读，合并稿那一面没有门禁，读者拿到的是 PDF 里的重复。 | 把重复句判据改成同时读合并稿（同一读数、两处口径），或给生成块的表头做去重；现行判据只读手稿时要写明为什么不判合并稿。 | 已修复：`audit/book_quality.py` 新增 `merged_duplicates()`（读合并稿、同一 `prose.dup_bad` 上限、同一个 `_duplicate_keys()` 去重键），`measure()` 的 `merged` 键带合并稿文件名、句数与重复句比，`failures()` 新增 `merged_duplicate_ratio` 一项并点名合并稿与句数；合并稿尚未构建时该键为 `null`，报告说「缺读数」而不是清白的 0。用例 `test_audit_book_quality.py` 的 `MergedDuplicateTest`：超限即判红并点名合并稿、干净即过、没构建则跳过；`pytest src/test -q -k "book_quality"` 全绿 |
| `rf-386` | `manuscript/excerpt.py --repair` 会把引文跨度改成离谱的值：ch3 的一处 534-545 被改成 **129-553**（正文 12 行），因为它从文件头贪心找第一处匹配。改完还要人工再修一遍，比自己查行号更慢。 | 重定位从「引文出现的位置」出发而不是从文件头：先按原跨度附近搜，找不到才全文件搜，且新旧跨度行数必须相等。 | 已修复：`_retarget()` 先只在原跨度前后 `NEAR_WINDOW`（40 行）的窗口里找候选、找不到才通读文件，候选跨度与旧跨度行数不等即拒绝（报 `the span cannot move without changing its length`），一处修不动时 `repair()` 把它计入 `unretargeted` 并让进程退 1（文件不改，其余摘录照旧重定位）。用例 `test_manuscript_excerpt.py` 的 `test_a_line_shown_twice_is_retargeted_to_the_copy_near_the_span`、`test_a_copy_outside_the_window_is_found_in_the_whole_file`、`test_a_retarget_that_would_change_the_span_length_is_refused`、`test_repair_mode_exits_one_when_an_excerpt_cannot_be_retargeted`；`pytest src/test/test_manuscript_excerpt.py` 全绿 |
| `rf-387` | `stability` 的 3% 容差对「一次插入 1200 行」这种批量结构变更过窄：epub +3.4%、html +3.5% 就判红，只能重记基线。重记是评审动作，但门禁没有区分「形变」与「读者看到的改变」。 | 两条路选一条并写进 `technical.md`：给批量变更一个显式的「重记基线的理由」入口（记录里写明变更来自哪次内容决定），或把容差按「新增内容占比」缩放。 | 已修复：`audit/stability.py` 的 `reason_problem()` 要求 `--update-baseline` 与 `--reason` 成对出现（缺理由退 2 且不写基线；只给理由也不写，退 2 并说明理由只进 `reviewed` 块），`_reviewed()` 把 `by`／`at`／`commit`／`reason` 写进基线，漂移处置行给出带 `--reason` 的完整命令。用例 `test_audit_stability.py` 的 `UpdateBaselineReasonTest` 六条（缺理由退 2 且基线不动、理由与 `by`／`at`／`commit` 一起落地、无 git 仍可记、漂移指引点名要理由、只给理由退 2、无基线时只给理由也退 2）；`pytest src/test/test_audit_stability.py` 全绿 |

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
