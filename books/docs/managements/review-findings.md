# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 132`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-131，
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
| rf-131 | rf-128 里「另立一单」的三项还没落地：10 分钟复用窗口只看 `HEAD` 与工作树，不看 `dist/` 是不是这次 `deliver` 产出的——在全新克隆、或删过产物的检出上，`p2` 能复用一份「没跑过 deliver」的通过记录；`p1`→`p2` 跨档不复用；`{build,lint,gates} ∥ {tests,order} ∥ {slow}` 泳道并行未做（预估 −130s） | 前置是拆分而不是加守卫：三项都会把 `check_runner.py` 推过 900 行预算（试过一版到 1050 行，`file_length` P0 判红），所以先按职责拆出「运行记录」（`report_paths` / `_record_perf` / `_log_size`），拆时把内部调用改成经模块属性访问（`record.report_paths(...)`），否则用例里打在旧名字上的 patch 会失效，表现为「测试真的往书目录写日志」；拆完再逐项落地。验收：删掉 `dist/` 后 `p2` 不复用、`p1`→`p2` 复用生效、泳道并行在干净检出上整档绿 |
| rf-125 | 重复句从 21 涨到 59（+181%），集中在模板化句式（「这不是细节，而是…」「换句话说…」）；句数同时从 5,418 涨到 6,254（+15.4%），说明不是稿子变多是句式变像 | 先量再写：用 `lib/metrics` 的重复句判据逐章列出现存重复句及位置，把「同一章同一句式 ≥3 次」的段落改写为直接陈述；`audit/style` 增一条「同章同句式超阈值」的 WARN，防止再长回来。验收：重复句回到 ≤ 25，`style.py` WARN 为 0 |
| rf-126 | 表格从 80 张 / 651 行涨到 131 张 / 1,086 行，最宽 40→60 列，HTML 真表格 1→129：页数上涨的主因（rf-116 已二分确认），且 60 列的表格在 A4 版心内必然换行或缩字 | 两张方向：①超 `ascii_max_cols` 宽度的表格改「拆表」（按主键分组）或改图示；②`to_html` 给宽表加 `table-layout` 与列宽策略，让窄列不抢宽列。验收：宽表（>40 列）归零或全部走拆表、页数下降 ≥20 页、`ascii`/`smart` 门禁绿 |
| rf-123 | 印刷版每章各带一份装饰，产生 26 个 Form XObject（标准版 7 个），内容流多 19 个流、体积比标准版还大 82 KB——而页数更少 | **把装饰做成可共享的单一对象**：章首横幅与点线目录走同一个 Form XObject（按页引用，不再按章内联），页内目录页码按文本层写入而非独立流。验收：印刷版 Form XObject ≤ 10、体积低于标准版、两份 PDF `verify_pdf`/`verify_print` 绿、页数不变 |
| rf-124 | 分章渲染把 6 个字体族切成 152 份字体程序（约 18 KB/份，合计 2.67 MiB，两版相同）：每章一个 PDF 分卷，每卷各自做一次字体子集 | **按「部」分卷而非按章**：`render_parts` 的分卷粒度从 H1 改为 part（读者看到的部），子集数 15→5 量级；需先验证「按部分卷」与「按章分卷」的分页完全一致（同一 HTML、同一页框），否则退回保守方案：分章渲染后合并字体字典（同一 BaseFont 的多份子集合并成一个）。验收：字体对象 152→≤40、体积下降 ≥0.8 MiB、页数与大纲条目不变、`TEXT_LAYER` 绿 |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 |
| --- | --- | --- |

### H3 — 持续监控：兼容残留

> **本节性质**：这是**已核销的盘点基线**，不是待办清单。下方表格为空 = 当前没有兼容
> 残留需要处理。兼容口径（不保留旧配置名、未登记键不生效）归 `technical.md` §3.1，
> 本文件只留盘点结论。

入选标准：需先确认数据契约再动，当前不影响行为正确性。

**盘点口径**（下次盘点照此执行）：逐类比对「旧配置项 / 旧配置文件 / 旧数据文件 /
旧数据文件结构 / 旧缓存结构 / 旧内部 API」；只有「旧版本产物能让当前版本**行为不正确**」
才算本类待办，仅「旧文件还能读」不算。

**盘点结论**：`book.toml` 缺表即视为未配置（不回落默认值）；`base.json` / `style.json`
缺文件时回落单文件 `config.json` 是显式声明的兼容形态，不是残留；`data/snapshots/`
与 `data/baselines/` 只读、不参与构建（体积账本已并入各快照的 `manifest.json`）；`data/state/` 每次 ingest 重建，
无兼容面。

| # | 问题 | 修复方向 |
| --- | --- | --- |

### 登记 — 文件膨胀（不阻塞，只留拆分方向）

预算以 `style.json [limits]` 为准（`file_length.py` 的 `budgets()`），四档均须在配置里显式声明；
`file_length.py` 判红并校验本表行数与实测一致。下表登记达预算 65% 以上、需要预留拆分方向的存量：

| 文件 | 现状与拆分方向 |
| --- | --- |
| `src/python/ingest/chapters.py` 880 行 | 占比 97%，章节正文已按小节组拆成模块版图 / 接口坐标 / 阅读路径 / 设计权衡 / 深读要点 / 术语 / 小结 / 视角 / 检查清单九个助手（每章事实只在 `_chapter_context` 算一次），剩余方向是骨架生成与语言适配调用两段（事实块标记与刷新已拆到 `ingest/factblocks.py`） |
| `src/python/audit/style.py` 609 行 | 占比 68%，句式规则已按规则族拆开（单调 / 重复 / 段落各自成函数），行扫描与围栏判定已上提到 `lib/_mdutil`（`fence_mask()`），剩余方向是句切分 |
| `src/python/lib/_config.py` 882 行 | 占比 89%，版本与最后改动日期已抽到 `lib/_book_versions.py`（`BookVersions` 由 `Config` 继承，门面与模块属性转发不变），剩余方向是「书目发现 / 配置加载」与「路径与策略」两段。**这个文件贴着 900 行上限，不得整文件重排**：一次格式化就把它从 896 行推到 916 行并判红，抽取后也要留出同样的余量。拆分时的三处内部依赖：`_IMPORT_ROOT` 由发现逻辑算出、`ConfigError` 被两侧共用、`candidate_books()` 反过来用 `Config`——先把前两者下沉到新模块、`candidate_books` 留在门面，才能避开循环导入（试过整体抽取，14 个用例导入失败） |

## 已修复

只保留**当前版本**修复的条目；已发布版本的台账在 `docs/archive/` 下（见文末索引）。
「修复与证据」写的是落地了什么、以什么为准，不再需要回看对话。

### 本版本已修复（0.4-dev）

| # | 问题 | 修复与证据 |
| --- | --- | --- |
| rf-129 | `slow` 是发布档的关键路径，其中 5 条用例各自从零渲染一次 PDF（合计 119s），两本夹具书只需「标准版 + 印刷版各一次」 | **已修复**：`src/test/_cases.py` 新增 `SharedBookCase`——类级夹具在 `setUpClass` 里建书并把 `BOOK_ROOT`、`BOOK_LOG_DIR` 与 `lib._log` 的 handler 一并钉住，`tearDownClass` 成对还原（因此同模块两个类可重入）；`render()` 在渲染处断言退出码，`restored()` 为「被原地重写的产物」做快照还原。只改 `test_pipeline_delivery` 与 `test_render_pdf_toolchain` 两个模块。第一次尝试失败的真正原因是**子进程**：`print_pdf.py` 会通过子进程重建 HTML，只钉书本不钉日志目录时该子进程解析到检出自己的书，改写了生产 `dist/`；上一版记录把它误记成「写日志」，以本次 gate 日志为准。**实测**：两个模块 10 条用例 63.7s（原先渲染单独就 103s）；发布档 255.8 → **209.9s**，`slow` 140.1 → **95.8s**，关键路径转为 `deliver`(113.6s)；连同 `test_isolation` 一起跑绿、`books/logs/` 无改动 |
| rf-128 | 发布档重复劳动与判定错位：`p1`/`p2` 里 `fast-gates` 是 `gates` 的真子集（白跑 3.5s）；`gates` 读 `dist/` 却跑在唯一的产出步 `deliver` 之前——判的是**上一次**交付，全新克隆直接判红；10 分钟复用窗口只看 `HEAD` 与工作树，而 `dist/` 被 gitignore，于是「没跑过 deliver 的 p2」也能被复用，`release.py` 还会静默跳过缺失产物写清单 | **部分修复**：①`build` 移到 `p1`/`p2` 头部（`make.py check` 不写文件，门禁必须先有稿可读），`test_the_artifact_gates_run_after_the_build_they_read` 钉住顺序；②`fast-gates` 退出 `p1`/`p2`，`test_fast_gates_are_inside_check` 断言 `FAST_GATES ⊆ GROUPS['check']`，防止将来 `gates` 收窄后静默漏检；③`tests`/`slow` 加 `--durations=10` 给下一轮排序用。**未做，另立一单**：复用窗口的产物守卫、p1→p2 跨档复用、泳道并行（`{build,lint,gates} ∥ {tests,order} ∥ {slow}`，实测预估值约 −130s）——三者都会把 `check_runner.py` 推过 900 行预算（一次实现曾到 1050 行，`file_length` P0 判红），必须先按职责拆出「运行记录」模块再落地，否则就是用技术债换秒数 | **拆分本身也有难点，记在这里免得下次重踩**：`run()` 调用的是它 import 进来的函数名，所以把 `report_paths` / `_record_perf` / `_log_size` 挪到新模块后，既有用例打在旧名字上的 patch 会失效——表现为「测试真的往书目录写日志」被隔离守卫拦下。拆模块的那一笔必须同时规定：内部调用改为经模块属性访问（`record.report_paths(...)`），否则一个 patch 点会变成两个，用例会同时钉住实现细节 **先生效的第五、六笔**：⑤`order` 不再等 `tests` 的报告：它自己同时跑正序/逆序两遍（两个 pytest 进程、同一 `-m not tier_slow`），复用路径保留（借来的 `tests` 报告当正序遍）；⑥门禁按「读什么」分两步：`versions`/`stability`/`content_volume` 单独成步 `artifact-gates`，排在 `deliver` 之后，从此判本次交付而不是上一次（全新克隆上 pdf/epub 不存在，三者原本静默跳过）。实测发布档 282.7s → 255.4s：`order` 78.0 → 95.4s、`tests` 83.7 → 94.3s、`gates` 30.7 → 15.9s（只剩读 `build` 产物的那批）、`artifact-gates` 11.3s、`deliver` 120.6 → 115.4s、`slow` 138.6 → 139.5s；关键路径从 `order` 移到 `slow`，第二步拆分对墙钟中性（拆前拆后同为 255.8/255.4s），为判据正确性而做。**硬约束，别再优化掉**：`deliver` 不能与 `tests`/`slow` 同阶段并行——pytest 会话在开始与结束时对 `dist/`、`logs/bookwright.log`、`logs/perf-history.jsonl` 做 `(size, mtime)` 快照并在有变化时判红（`src/test/conftest.py`、`src/test/_isolation.py`），并行的交付会被算成用例自己写了产物；这条写在 `check_runner.py` 的 `PHASES` 注释里。
| rf-127 | 文本层汉字间插空格比从 0.017 涨到 0.028（+65%）：复制正文时会夹空格，检索仍可用但观感与「逐字一致」的承诺有落差 | **已修复（查清为提取器的产物，不是文件内容）**：正文汉字在内容流里是逐字「`Td` 前移 + 一字节 `Tj`」排出来的（实测 `16.046875 0 Td <3A73> Tj`），两端对齐把间距推到 18.297（16pt 字号下 1.14 em）；CJK 子集字体（`DroidSansFallback` 的 `/F5`、`/F7`）的 `/ToUnicode` 里没有映射到 U+0020 的码位，只有 DejaVu 子集（`/F4`、`/F6`）把码位 0x0003 映射成空格。`pypdf` 7.1.1 的 `crlf_space_check` 在「下一段起点比已画文本宽 + 字体空格宽更靠右」时补一个空格，而 CJK 字体读不到空格字宽时按 0.1 em 计（16pt 下 1.6），阈值 16.0+1.6=17.6 小于 18.297，于是**每个汉字后面都被补了一个空格**（实测一页 107 次补空格，全部是 moved=18.297 / threshold=17.600）；把这层补丁关掉再量，全书比值从 **0.0279 降到 0.0025**（标准版 240 对 / 96,205 对，印刷版同为 0.0025），即读者选中复制拿到的文本本来就没有这些空格。落点：比值只在一处算（`lib/metrics.cjk_spacing`，docstring 写明它读的是提取器），`render/pdf_text_layer.pdf_readings()` 用**一次**全文抽取同时给出字表与比值（不新增一次抽取），`verify_pdf` 增 `CJK_SPACING` 一行，按 `pdf_cjk_spacing_max`（`base.json`，0.05）判，没有配置上限的书只报数不判。验收：两份 PDF 的 `TEXT_LAYER` 与 `CJK_SPACING` 均绿，读数为 0.028 ≤ 0.05；真插空格会把它推到 1.0 量级，因此这条既留了形也守得住 |
| rf-122 | 标准版正文字号偏大、密度低于印刷版 | **已修复，并推翻了两条自述**：①字号从来没有「由版心推导」——`body_size_px()` 读 `column()`、`column()` 读 `body_size_px()`，两者取默认值时无限递归，而 `body_px` 默认 16 又短路了推导，所以 12pt 只是浏览器默认值；②推导出的字号也从来没到过页面——`_style_rules` 里有 `body { font-size: 16px;` 的替换规则，但样式表里没有这一行，替换永远不触发。现在：`layout_body_px` 默认 0，推导输入改为**版面几何**（可印宽度 = 纸宽 − 2×`layout_print_margin_min_mm`）并向下取整（栏宽不会超出纸面）；新增 `layout_body_min_ratio`（默认 0.8）——推导出的字号不得低于「同一张纸按阅读区间最长行能给出的字号」的这个比例，两键都已登记 `config-schema.json` 并写进 `how-to-config.md`；样式表补上 `font-size` 行，替换开始生效。**实测**（三档里取 10.5pt，即 `layout_chars_per_line: 45`）：标准版 849 → **826 页**、正文 12.0 → **10.5pt**、每页字符 1,196 → 2,224、`DENSITY` 1.375 → 1.57（仍在 1.15–1.75）、体积 8.61 → 8.64 MiB；印刷版不变（9.7pt / 830 页 / 8.69 MiB）。两份 `verify_pdf`/`verify_print` 绿，`stability` 按新形状重记。**验收里「体积 −0.5 MiB」未达成**：页数降了 23 页而体积基本持平——小字号让每页内容更多，内容流总量不变，体积由字体程序与内容流决定，不由页数决定。用例：`test_lib_layout` 增三条（无配置时以版面为输入、栏宽不超纸面、长行受下限保护），`test_render_print_density` 增一条（推导字号真的进了样式表） |
| rf-130 | 套件在发布档里是单进程串跑：`tests` 103s、`order` 105s（正逆序各一遍）——3300 条用例占满两个相位的关键路径 | **已修复**：失败集合的根因不是随机抖动，是 worker 里的环境残留——同一进程里前面的用例把 `BOOK_ROOT` 指向已删除的临时树，后续用例在绑定自己的书之前就读配置；用例侧统一丢掉失效的 `BOOK_ROOT` 与随之缓存的 `_config`，整套 `-n 4 --dist loadfile` 四轮全绿（3,337 条用例 **29s**，串行 103s）。`tests` 步改为自适应：可用 CPU ≥ 4 且装了 `pytest-xdist` 时按文件分派到 `min(CPU−1, 4)` 个进程，否则发出的命令与串行时逐字相同；新键 `test_workers`（`0` 自适应）登记在 `config-schema.json`、读者 `check_runner.py`。`pytest-xdist==3.8.0` 钉在 `books/requirements-dev.txt`（与 `pytest` 同处：`OPTIONAL_TOOLS` 只列运行时可选能力，测试工具一直在 -dev）。`order` 两遍不分派——切成 N 个进程后，反序那一遍比的就不是同一件事了 |
| rf-121 | 发布流程把工具链和「正好被拿来练手的那本书」混为一谈：清单文件与建议的标签都按书籍版本命名（工具链 0.4 会被记成 `release-6.6.json` 并提示 `git tag v6.6`），三个版本混在一个平铺的 `versions` 里，读的人分不清发布的是什么；同一档还把同一套用例跑了三遍（pytest 全量、unittest 全量、顺序探测再跑两遍） | **已修复**：①发布对象固定为**工具链**，名字只取 `TOOL_VERSION`（`release-<TOOL_VERSION>.json` / `v<TOOL_VERSION>`），不提供「发布书」的入口——工具链不该知道自己在服务哪本书；②书籍与源码的版本降级为 `context` 字段，记录名、标题、标签都不随它们变；③发布档的用例不再重复：`tests` 跑 `not tier_slow`、`slow` 只跑 `tier_slow`，两段合起来是全集且各跑一次（原先 P2 的 12 分钟里约 9 分钟是同一套用例在和自己碰面）。用例：`test_check_runner_flow` 断言 `p2` 的标记与 `slow` 命令，`test_check_runner_branches` 同步 |
| rf-120 | 基线清点门禁（`manuscript/baselines.py --check`）修复前就是红的，四个文件各不相同：`content-volume.json` 明明记满整本账却被报「空」；`order.json`、`source-symbols.json`、`coverage.json` 三个本该为空的棘轮被建议「删掉」；`stability.json` 没信封也没登记，`coverage.json` 同样缺信封；`audit/stability.py` 里还留着一个 `if False:` 死分支 | **已修复**：①`_count` 的 counts 形状补读嵌套的 `manuscript.files`（体积账本按手稿文件记账，只读顶层就永远是 0）；②新增 `EMPTY_IS_CLEAN`（coverage / order / source-symbols）——棘轮为空的正确状态不是「删掉」，文件存在的意义是证明门禁量过；空表仍然照报；③`stability.py` 改用 `_baseline.save_at` 写信封（`kind=records`、`keyed_by=artifact-kind`），读侧兼容旧扁平文件，`_count` 认 `artifacts`；④删除 `if False:` 死分支。实测 `--check` 由 rc=1 变 rc=0，表格 14 行全部有主、形态与条数正确。用例：`test_manuscript_baselines` 增三条（嵌套体积账本计数、干净棘轮不报、别处空表照报），`test_audit_stability` 的往返用例改断言信封 |
| rf-119 | gs 退出交付路径后体积变大：标准版 9,054,326 → 9,660,825 B（+6.70%）；印刷版 9,000,463 → 9,741,841 B（+8.24%） | **已修复**：三条候选逐条量过——①gs 不用（它重建 CJK `/ToUnicode`，见 rf-114）；②`pypdf` 的 `compress_content_streams` 只省 0.3%，Chromium 交出的内容流本就已压缩，否决；③落地 `render/pdf_size.py`：pikepdf（qpdf 绑定，无需外部二进制）只重写**结构**——对象流、xref 流、内容流再 deflate——字体程序原样搬运，因此与 CMap 无关。接受条件是「更小且页数不变」，否则原样保留并记录原因；模块缺失时明确报告「未安装」。**实测：标准版 9,660,825 → 9,032,403 B（8.21 MiB，−6.5%），印刷版 9,741,841 → 9,114,240 B（8.69 MiB，−6.4%）**，耗时约 1s/份，`verify_pdf` 的 `TEXT_LAYER` 两份均绿（文本层逐字不变）。开关 `pdf_shrink`（默认开，读者 `render/pdf_size.py`），与 `pdf_optimize` 分工：前者问能不能压结构，后者问能不能让 gs 重画页面。依赖已钉在 `books/requirements.txt`，并登记进 `make.py` 的 `OPTIONAL_TOOLS` |
| rf-118 | 五份产物的「形状」没有任何门禁：页数、字节、正文字数可以无提示漂移 | **已修复（全部三项）**：①`audit/stability.py` 按产物种类记录 `pages`/`bytes`/`chars`/`cjk`，越出 `stability_*_ratio`（页数 3%、字节 8%、字数 3%）即报「产物漂移」，并作为 `verify` 组成员进入 `make.py check`（`GROUPS['check']` 即 `verify`，实测 `stability in check = True`）；②印刷版标定按配置（版面 + 字体键）缓存在 `data/state/print-calibration.json`，同一配置重建复用字号，`--recalibrate` 显式重解；③标定输入改为版面几何（见 rf-117 行），不再从渲染出的 PDF 反解 |
| rf-116 | 14:0x 这一批提交后产物页数明显上涨：标准版 820 → 849 页、印刷版 763 → 830 页（+8.8%），体积 7.16 → 9.00 MB（+25.5%），而同一批只有三处会碰版式 | **已结案（不是代码问题）**：用 `06a2ca67da`（这批改动之前）的代码、拿当前 HTML 重渲染印刷版得 **856 页**，比当前代码的 830 页还多；页数上涨来自 HTML/内容侧的渲染形状——表格从「管道符文本」变成真表格（残留管道符行 651 → 103，真表格 1 → 129），另有 135 个提示/引用块与目录页码。结论：不再把页数当「代码不稳」看，页数只走 `stability` 的形状账（rf-118） |
| rf-113 | 无字页裁切是逐个分卷重写：`render/pdf_split.trim_empty_pages()` 对 15 个分卷各做一次 pypdf 读+写（每个都要重新序列化字体），合计约 20–30s/份 | **已修复**：`trim_empty_pages()` 删除，改为「合并时跳过」——`render_parts` 只算出每卷要保留的页号（`_kept`，复用已抽的页文本，不额外读盘），`merge()` 拼接时按页号跳过，整份只写一次。判定规则与原先一致（去掉隐形标记后无文字即丢），页码偏移按保留页数递增，**大纲页号按「保留后的位置」算**——原先的 `offset + 原页号` 只在「先逐卷物理裁掉空页」这个前提成立时才对，改在合并时跳过之后，一个在章首被丢的空白页会把该章所有条目挪后一页，而 `verify_pdf` 只比对标题、TOC 链接又是照着大纲自己生成的，所以整条链路都看不见这个偏移；定向复检以 P1 提出，已改为按保留位置计数。用例：`test_print_pdf` 三条（首尾 / 仅标记页 / 有内容页）断言 `kept_pages()` 的页号，另加一条 `test_a_dropped_sheet_does_not_shift_the_outline`——用「空白页 + 带标记的章首」走 `render_parts`+`merge`，断言大纲页号指向合并稿里真正带该标题的那一页（把 `offset + position` 退回 `offset + local` 即判红） |
| rf-114 | gs 的结果有时会被覆盖：`to_pdf` 在合并后压缩（14.7s），随后目录链接写回再压（14.7s），而文本层修复一旦打补丁就整档重写——两次压全白跑 | **已修复，原假设被实测推翻**：破坏 CJK `/ToUnicode` 的是 gs 自己，不是 Chromium——干净的标准版（9,660,825 B / 849 页）过一遍 gs 得 8,460,535 B，`TEXT_LAYER` 判红（`最` 少 838、多 `昀×838`）；`/printer`、`/prepress`、`/default` 与加减 `-dSubsetFonts/-dCompressFonts` 输出同一份 8.47 MB、同样损坏；先修复再过 gs 则 30 条映射全部还原。因此「把压缩挪到最后」不可上线：本书 `pdf_optimize` 设为 false，交付文本层即 Chromium 真值（体积代价见 rf-119），文本层修复保留为安全网（实测计划 0 条映射） |
| rf-115 | 每份产物跑两次 gs（合并后、写回目录链接后），第二次已经把第一次的结果重写过，等于同一份 PDF 付费两次 | **已修复**：合并与目录链接两步都不再压缩，唯一决定点是 `render/pdf_split.compress_artifact`，位置在文本层修复之后（打过补丁则跳过），每份产物最多一次；本书开关关闭时为 0 次，两版各省两趟、各约 15s。用例：`test_print_pdf`（`_optimize` 恰好一次 / 开关关闭时零次 / 合并不压）、`test_render_print_density` |
| rf-111 | 渲染期重复抽全文：`render/to_pdf.py` 为大纲抽一遍页文本（15.8s/份），`render/pdf_text_layer.apply()` 为文本层比对又抽一遍（17.7s/份），同一份 PDF 两次全量抽取 | **已回滚**（留证，不再走这条捷径）：`apply()` 曾加 `pages=` 入参、由 `to_pdf` 把大纲步骤的页文本交给它，省一次抽取；但那份快照取自 `writer.write` 与写回目录链接这两次重写**之前**，修复据此规划的 CMap 补丁落在已换过含义的码位上——标准版缺 `片`×169、多 `煈`×521，而同一 HTML 的印刷版（未走捷径）干净。另：大纲步骤的 `strip_ws` 连 `\u3000` 一起去掉，而 `char_counts` 的 `CHAR_RE` 会把 `\u3000` 计入，两份文本本就不等价。`apply()` 恢复自己重读成品 PDF，`:16s/份` 视为独立判据的代价 |
| rf-112 | `render/verify_pdf.py` 的 `TEXT_LAYER` 又抽一遍全文（15.8s），而 `verify()` 已为大纲/目录校验抽过同一份文本，于是 `verify_pdf`/`verify_print` 从 ~3.5s 涨到 ~20s | **已否决，保留原实现**（两条路都试过并留证）：①**抽样**——按 160 页采样把耗时降到 ~2s，但把 `父×78` 判成缺字（该字只出现在被跳过的页上），门禁变成假红；②**构建期记录 + sha 绑定**——`to_pdf` 写 `data/state/text-layer.json`，`verify_pdf` 摘要吻合即复用（省 16s），实测复用的是**修复前**的结论（`缺 北/卖/商/挑`、`多 刀/刅/刖` 全是被修掉的错字），因为两版共用一份状态文件、且 `apply` 的早退路径会写入空记录。核验一个「独立性」判据值得 16s：`TEXT_LAYER` 保持全量抽取 |
| rf-117 | 印刷版字号从**渲染出的标准版 PDF** 反解（`prose_chars_per_line` 是估计值），内容比例一变整本缩放；这与「新建书籍没有历史产物」相冲突 | **已修复**：标定改为**几何**——`lib/fonts.mean_advance_em()` 用字体自身的 cmap/hmtx 量出语言包样本串的平均字宽（`data/language/zh.json [calibration_sample]`），`render/print_pdf.geometric_numbers()` 用「版心宽度 ÷ 平均字宽 ÷ `layout_print_cells`（默认 60 格）」解出正文字号，夹到不超过屏幕字号；输入只有版面配置与字体，**不读任何产物**，因此新建书与老书同规则、也不随章节内容漂移。渲染出的 PDF 退为**校验**用途（`adaptive_numbers` 只在字体读不出时回退到测量）。标定结果按配置缓存（`print-calibration.json`，键含 `rule=geometry-1`，规则一变自动失效），`--recalibrate` 显式重解。实测：本机解析出 body 13px / 行距 1.4 / 代码 10px（与旧输出一致，但不再依赖测量）；把字号退回屏幕尺寸（16px）实测印刷版 876 页，说明当前 830 页的密度就是几何解给出的那一档 |
| rf-109 | 三评审轮对 0.4-dev 这一片的 15 处发现（1 P0 + 8 P1 + 7 P2），逐条核实后修在 `e8e51a56dc`：①`file-length` 台账把 `_config.py` 记成 869 行、实测 882，干净检出时 +13 > 10 行容差会判红（P0）；②`audit/figures.py` 的引文正则把图注自己算成引用，`uncited` 恒为空（1,400 次提及 = 599 图注 + 801 引文）；③`plan_coverage` 的小节常量停在 `## 待归档`，改名后会误红；④`core/docs_archive.split_plan_block` 只停到下一个 `###`，会连 `## 归档` 一起切；⑤`pdf_text_layer` 重写 CMap 时 `N beginbfchar` 计数不更新、新块无计数（pypdf 容忍、门禁看不见）；⑥`PRINT_WRAP_CSS` 没包 `@media print`，开换行模式会让网页版也换行并丢行号；⑦台账/变更日志三处互相矛盾（ASCII 表是否已转、两处「已用最大」编号、软件 v0.2 对版本 v0.3）；⑧`layout_code_min_ratio` 被台账当配置键但从不在配置文件里；⑨`doc_archive._replayed_entries` 是死代码（删除）；⑩~⑯CODE_LEAD 用采样分子除总页数、`metrics.pdf()` 缺 `prose_pitch_ratio`、`pdf_optimize` 被两处绕过、`prose_quality` 还有第三份按 `\|` 切格、`html_anchors` 会生成重复 id 且有不可达分支与缺失的导航用例、台账表格被空行切断、`file_length` docstring 的 800/600 | 实测：`tier_fast` 3254 passed / 0 failed；六个文档门禁全绿；两份 PDF `TEXT_LAYER` 通过（标准版正文行距 1.38 / 1,666 个行距样本，印刷版 1.45 / 1,629；CODE_LEAD 1.23 / 1.11），成品 HTML 重复 id 0；定向复检结论 `Fix verdict: applied`、`Merge verdict: OK with notes` |
| rf-110 | 定向复检判 OK 后留下的 7 条 P2 与 4 条既有偏差 | ①`test_audit_file_length.py` 重复的 `__main__` 删除；②`audit/figures.py` 的 `uncited` 改为**全书解析**（与 `dangling` 同口径），引文在任何一章出现过就不算未引用；③`audit/file_length.py` docstring 改为实情——行值不是「等于实测」而是「不得超出 `ledger_growth` 行」，本地有 `data/state/file-length.json` 时以它为基线、CI 无该文件时以行值为基线；④`render/pdf_toc_links.py` 的注释改成管线实情（它在 outline 写入后压缩，但文本层修复可能在其后再重写一次，所以每个 gs 步骤都受 `pdf_optimize` 约束）；⑤`CODE_LEAD` 不再静默消失：样本不足时输出 `skipped: N line gaps on M sampled pages`；⑥`pdf_text_layer._counted_block` 的计数改成**对数**而非行数（Chromium 一行一对时等价，换生产者也不会谎报）；⑦补测试：`metrics.pdf()` 输出 `prose_pitch_ratio`、比对报告的「正文行距」行、`pdf_optimize` 透传到印刷版与 TOC 链接步骤、`CODE_LEAD` 的跳过行。既有偏差：`trim_empty_pages` 现在也裁 front part（封面 + 目录走同一套强制分页）；`to_html` 封面信息表改读 `_mdutil.table_cells()`，不再自带一份按 `\|` 切分 |
| rf-103 | 测试隔离：`_fixture.refresh_config()` 只重建 `lib._config`，换书前导入的模块仍持有旧副本；`p2` 的 `order` 步里 32 个用例 `normal=ok reverse=error`，发布门禁因此判红 | **已修复**（归零）：①门禁改用 pytest 驱动（正序/逆序各一次 `pytest`，读 junit 结果比较）——旧的 `unittest` 装载器先把所有模块 import 一遍，冻结了模块级配置绑定，`test_isolation`/`test_logging` 在它下面假红、在 pytest 下全绿，32 个里有 3 个是方法学产物；②`test_core_actions_dispatch` 断言的是环境残留（`child_env()` 只继承 `os.environ`），改为只断言它自己新增的键；③`_config.resolve_book_root()` 不再把不指向任何书的 `BOOK_ROOT` 当作选择（临时夹具书被删后留下的残值）；④门禁自带棘轮 `data/baselines/order.json`（空列表），新增顺序依赖即判红。实测：逆序整跑 3234 passed / 0 failed，门禁输出 `无顺序依赖（normal 0 失败 / reverse 0 失败）` |
| rf-105 | HTML 里有 24 个重复锚点 id（术语表/索引的字母标题 `id="a"` 与附录标题同名），目录与正文链接命中第一个同名锚点，跳到错误位置 | 新增 `render/html_anchors.py`：重名 id 加序号后缀，两个导航块（目录页与侧栏）**按位置重连**——第 i 个链接指向第 i 个标题，不靠 id 猜；在 `render/to_html.py` 组装完成后一次处理（片段缓存按章生成，看不见跨章重名）。成品 HTML 重复 id 24 → **0**，4 条用例通过 |
| rf-106 | 每部分 PDF 只裁首尾的无字页，中间的空纸留着（标准版仍有 1 张全无文字的页） | `render/pdf_split.trim_empty_pages()` 改为裁掉**任意位置**的无字页（判据：去掉隐形标记后没有文字），页码偏移按裁剪后的页数重算；3 条用例（首尾、中间、含标记的纯标记页）。成品：标准版 820 页 / 空白页 0、印刷版 763 页 / 空白页 0 |
| rf-107 | 标准版 PDF 不做 gs 重压（印刷版做），体积 8.9 MB / 字体对象 152（Chromium 逐页切子集），比旧版 +21.5% | 重压接入两版，开关是配置键 `pdf_optimize`（已登记 `config-schema.json`，读者 `render/to_pdf.py`）。**但体积目标未达成**：重压不是最后一个写文件的人——`render/pdf_text_layer.py` 的 CMap 修复在 `to_pdf` 后期整个文件重写，交付体积回到 8.51 MB / 152 个字体对象，与改动前持平；把 gs 挪到修复之后会让 `TEXT_LAYER` 判红（实测缺 `所`×1066、`如`×998、`大`×619）。开关保留（对无需修复文本层的书仍有效），顺序约束记在这里 |
| rf-108 | 手稿局部缺陷：3 行表格列数与表头不一致、16 个围栏块超过版心宽度、9 处图注未被正文引用 + 1 处引用不存在的图 | ①4 处被当成代码的散文去掉围栏（ch4-5 ×3、ch6-3 ×1）；②两张 `ch6-3` 手绘表**未**改 Markdown：转换打乱了围栏配对、`readability` 判红（caption inside fence + 图线落在 `<pre>` 外），已回滚；宽度项按裁定 A 由渲染期软换行处理；③列数不齐 3 → **0**：`_mdutil.table_cells()` 按「未转义管道」切格，渲染器与度量同读一份，`ch6-1:54` 的 `||` 已转义；④图注闭环**是判据误判**：`audit/figures.py` 只认「如图 X-Y 所示」且悬空判定只在单文件内做，改为 `_mdutil.FIGURE_REF_RE`（任何「图 X-Y」都算引用）+ 悬空按全书解析，`lib/metrics.py` 同步；结果 599 图 / 1,400 引用 / **0 未引用 / 0 悬空**，未把正文改写成模板句。⑤超宽块按裁定 A 不回折源码摘录（`File.java:LINE` 是保真承诺），改由 `print_wraps()` 在渲染期软换行 |
| rf-104 | 排版尺寸不随版面自适应：印刷版行距写死在一个比值上（实测行距/字号 1.107，旧版 1.404），代码字号只由「列宽能塞下几列」决定、可以掉到正文的一半以下（标准版代码层 5.2pt 对行文 12pt）——两处都靠常量决定，换一本书或换一档版面就失配 | ①代码列：`lib/layout.Layout.code_min_ratio`（配置 `layout_code_min_ratio`，默认 0.55）给出与正文成比例的可读下限，`print_wraps()` 在「按列宽算出的字号低于该下限」时改走换行，而不是继续缩字；20 条 layout/print-density 用例通过。②行距：实测发现原「1.107」是**判据口径**问题而非版面缺陷——`pitch_ratio` 是全部文本的中位行距（代码 1.1 把它拉低），正文实测标准版 1.38 / 印刷版 1.45，均在 1.15–1.75 带内；而 `verify_pdf` 的 DENSITY 以「每页正文行数 ≥ 8」才判，本书每页仅 2.1 行正文，印刷版从未被判过。判据改为按**总行距样本数 ≥ 200** 判（`MIN_PROSE_GAPS`），两版现在都判且绿（标准版 1,666 个样本 / 1.38，印刷版 1,629 个 / 1.45）；`audit/compare.py` 的排版表补 `prose_pitch_ratio`（正文行距）一行，不再拿混合中位数当正文行距 |

## 归档

- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — v0.1（2026-11-26 发布）
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — v0.2（2026-11-27 发布）
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — v0.3（2026-11-30 发布）
