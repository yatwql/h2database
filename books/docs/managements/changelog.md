# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.2
> 版本：v0.2
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

---

## [0.3-dev] - 开发中（未发布）

### 变更
- **源码版本只写一处**：ch9-10 末尾那张与附录 B 重复的版本变更清单删掉，改为指向附录 B 的 B.1/B.2 两张表，只保留四个机制的一句话定义；附录 B 把自己那段窗口标注为「早于封面所示的分析版本」，版本号只出现在封面「源代码信息」表与 `{{source_version}}` 占位符里。`version_consistency` 新增 SOURCE 判据：正文再手写分析版本号即失败。
- **清掉只有测试在调用的五个函数**：`lib/_mdutil.figure_caption()`（图注形状只留 `FIGURE_CAPTION_RE` 一份）、`lib/layout.margins_mm()`（被 `print_margins_mm()` 取代的旧边距规则）、`lib/layout.printable_width_pt()`、`render/pdf_metrics.Calibration` 与 `calibrate()`（无调用方、无 CLI 入口的二分搜索）、`audit/scorecard._json_metric()`；对应用例改为直接测共享定义或删除，`make.py cover` 仍为 98%。
- **渲染器不再认识某一本书**：`render/to_html.py` 里写死的 12 章导航表（含「第6章-h2-…」）改为从手稿的 H1 派生，侧栏折叠状态的 localStorage 键也按书名生成（`<书名>-sidebar-collapsed`）；`lib/_snapshot.py` 的示例路径去掉了书名。换一本书渲染时导航表跟着换，`getElementById` 的 id 与标题锚点由同一函数生成。
- **一个产物只说一次「完成」**：TUI 把每步的 `ok` 直接翻成「产物：完成」，而 Markdown 等多步产物（Markdown = `cover_stats` + `rebuild_merged`、归档 = `archive` + `archive_release`）因此各报一行、耗时还不同。现在按产物的末步聚合，打印一次「`Markdown：完成（0.20s）`」，时长为各步之和。
- **章首条目的文案离开代码**：学习目标条目、源码围栏导语、术语对照行改由 `data/templates/templates.toml` 提供（`goals_package`、`goals_type`、`fence_lead`、`terms_intro`、`term_line`），`ingest/lead_sections.py` 通过 `tpl` 渲染、取不到就用内置文案；`style_schema.py` 的模板白名单同步登记这五个键，翻译版改文案不必动代码。
- **产物比对按类型配对**：`audit/compare.py` 原来按文件名配对产物，两个版本命名不同时（`20260615.pdf` 与 `h2-source-code-analysis.pdf`）整节静默为空；现在按「是什么」配对，并把印刷版 PDF 与标准版分开列。
- **两处读者侧回退修回**：ch6-2 的 `FreeSpaceBitSet.free()` 摘录补回收尾大括号与一句解释（漂移判据曾经把它算作未解释），ch6-3 的四个小节补一句结论式开头（首句结论率 37.9% → 45.2%，超过 2026-06-11 快照）。
- **每一步都会说「完成」**：`make.py` 的 `ok 名称（耗时s）` 原来只在 `--timings` 下打印，于是 TUI/CI 只能看到「开始」，十分钟的 PDF 构建读起来像卡死；现在每步结束都打印这一行，`--timings` 只负责末尾的总计。心跳行也从「仍在进行：标准版 PDF：开始」改成「仍在进行：标准版 PDF」。
- **文档里的耗时数字按实测改写**：P0 提交档约 100 秒（3,0xx 条用例）、编辑期 `check-code.sh` 0.3 秒、`check-quick.sh` 3 秒、`make.py check` 18 秒；`requirements.md` 的 NFR-05 提交档预算从 60 秒改为 120 秒。
- **伪代码离开 `text` 围栏（plan-20 收口）**：两阶段压缩、嵌套循环连接、CAS 概率模型、first-fit/best-fit 对比、贪心填充与代价矩阵、R-Tree 种子选择、解析器错误报告、`prepareStatement()` 调用链改为正文、编号步骤或 Markdown 表格；顺带修好三处被拆碎的围栏（ch6-3 的贪心块与解析错误块）与一处失败锚点。手稿 40,836 行、`text` 围栏 949→936、坐标 442、表格行 1,086、图 599 不变；读者侧三项读数保持在记录值以上，`content_depth` 基线随存量收缩重记。
- **基线清点认识两份新账本**：`manuscript/baselines.py` 的 `KNOWN` 登记 `claims.json` 与 `comprehension.json`，`records` 形态按 `chapters` 行数计（读者侧棘轮此前被报成「空账本」）。
- **质量工具与书籍配置对齐**：术语别名表收敛到 `lib/_glossary.py`（起草侧与 `audit/editorial.py` 同读一份），章节证据 blob 与源码围栏各只留一处实现（`ingest/lead_sections.py`、`lib/_excerpt.py`，后者按 `[sources].suffixes` 取围栏语言）；`lib/_defaults/style.json` 补上 `claims`/`evidence`/`comprehension` 三节，`[baselines]` 登记 `claims` 与 `comprehension`；删掉无处调用的 `rewrite_allowed` 与 `figureblocks._open`。
- **生成侧带回编辑要素（plan-26）**：新生成的章首现在自带「学习目标」条目块（标签取语言包，一条一个包，包不够时用类型补到 3 条）、一条由 `lib/_excerpt` 按清单坐标取真实行的源码围栏、以及术语表反查出的 `中文（English）` 对应；起草契约新增列表形态（`single_paragraph = false`，`prose()` 保留 `- ` 起行并拒绝标题与围栏），本书的 `summary` 任务已切到该形态。试验书目上量到 `learning_goals` 4、`code_listings` 1、`term_pairs` 1。
- **调用链进正文，plan-15 收口**：适配器现在记录「公开方法体里对本仓其它类的调用」，整棵树读完后解析成入口 → 终点的链（最多三跳），走不通写「静态解析中断于 X」而不猜目标；第 7 章 §7.1 因此多了一块 `paths` 表（172 条可走通的链取 20 条，按跳数降序）。以异常工厂或纯工具类收尾的链、同一入口重复抵达同一终点的都不进表，导语写明这两条过滤。至此 plan-15 的三条验收全部满足——claims 判据在跑、五类事实块加调用链都在正文被引用、每条链的首尾坐标可解析——迭代移入待归档。
- **验证与文档的习惯收进仓库规则**：`CLAUDE.md` 的「工作节奏」改成一张可执行的表——改一个模块就跑该模块的用例（1–4 秒），手稿/文档/源码各有 `check-docs.sh` / `check-code.sh` / `check-quick.sh`（0.3–5 秒），提交交给 pre-commit 的 p0（约 95 秒），全量只在切片收尾跑一次；同时写明三条纪律：常规命令不加自定义 `timeout`、外部格式化器的改动先复原再动手、委派一批不超过 3 条改动。`check_runner.py` 增 `--print-tests`，直接给出当前 diff 能影响到的测试模块，配合 `pytest` 就是最快的一环。

- **失败路径与不变量两块进正文（plan-15 阶段 2）**：`failure`/`invariants` 两类事实块此前只有设计，现在是抽取、生成、插块、正文引用四条通路都通了的块。抽取在 `ingest/languages/java.py`，按语言无关的形状进 `data/state/source-inventory.json` 的每个包：`failure` 记 `throw` 语句点名的类（`throw new X(…)` 与 `throw X.get(…)` 都算）、声明的 `throws` 类型，每行带 `file:line` 与语句给出的触发点（`ErrorCode` 常量优先于工厂方法名，再退到消息字面量），裸 `throw e;` 不记——类型未知就不猜；`invariants` 记 `assert` 语句与以注释起行的整块注释（含 never/always/must/必须/绝不/只会 任一词的块；词表在适配器里，因为它是被分析语言的注释习惯，与 `style.json` 的 `claims.markers` 不是一个问题，而词表本身随清单进 `data/state/source-inventory.json`，块导语点名它）。两份清单都只读代码：注释先整段抹成空格、行号不动，`throw` 与 `assert` 不再从注释掉的代码里来；跨行写的调用按逻辑语句合拢（`throw DbException.get(` 下一行才算得出的 `ErrorCode` 因此留在触发点一列）；`assert` 的条件与 `:` 之后的消息分开记，消息只在带文字的字符串字面量里（也就是它给出理由时）保留。适配器不抽的语言两份清单是空表，骨架把它渲染成一句「没有记录」而不是报错。表格生成在新增的 `ingest/risk_sections.py`（与 `api_sections.py` 同一形态，纯装配），骨架在 §3 下多出「失败路径」「不变量」两个小节，封顶导语点名每个包在表内占几行、其余几条不在表内，封顶时按包轮流取行（包内按源码顺序），不再让包序最前的那一个包把 20 行占满；两块的小节标题与 `api_sections` 的 `## {章}.3.x` 同级（此前低一级）；单元格超长改为按词截断并以 `…` 结尾，导语说明长文本已省略。`chapters.py` 只读 `data/state/outline.json`（清单的唯一读者是 `outline.py`），不再额外解析 1.5 MB 的清单。正文里两块各落一章，前后各一句正文都在标记之外：`failure` 在 ch7 §7.1（四个包共 403 条，`throw` 383 与声明 `throws` 20），`invariants` 在 ch6-1 §6.1（两个包共 18 条，`assert` 8 与注释 10，未触及封顶）。两块没上到最该上的章——`assert` 最多的 `org.h2.mvstore`（135 处）归 ch6-2、失败入口行数最多的 `org.h2.jdbc`（`throw` 104 条、声明 `throws` 629 条）归 ch11-12，而前者在 `[chapters.numbering]` 里没有章号、后者是多章合一文件，两条都是插块通路既有的缺陷。实测手稿 40,918 → 40,988 行、表格行 932 → 974、坐标 360 → 399，围栏 1,059、摘录 44、图 599 不变；注释按整块计行后 `NULL` 在全书的使用次数越过 `content_depth` 的 60 次线，术语表补上 `NULL` 一条（第3章 §3.10.1、第7章 §7.6.3）。生成的两张表把 `Store` 在全书术语用量上推了三处，`content-depth` 基线的 `Store used 80x` 一条随之重记为 `83x`（其余条目与阈值未动）；读者侧两项棘轮没重记，改成让新写的引导句与收束句自己去满足（ch6 的首句结论、ch7 的段落单一主题）。

- **编辑档基线不再跨档比较**：`data/baselines/editorial.json` 记着它是在哪个档位测的，而判据只把读数与当前档的下限放在一起比——把 `[editing.profile] name` 换到另一档时，一档的内容会被拿去判另一档的下限，缺口正好的档反而可能静默通过。现在 `audit/editorial.py` 读到基线的 `profile` 与当前档不一致即判红，下限与棘轮两个判定都不做（`--json` 多出 `baseline_profile` 与 `profile_mismatch` 两个字段）；跨档要显式跑 `--update-baseline` 重记，重记时打一行说明原记录属于哪一档。基线缺 `profile` 的旧文件仍按当前档比，不当成冲突；`how-to-config.md` 的 `[editing]` 节写明这条口径。

- **编辑档的收口陈述对齐实现与实测（rf-101）**：四处口径改成与实现和实测一致。本书七个要素**只达到教程档下限**（`manual` 只判要点回顾且已达标；实战档的缺口按章文件计：代码清单五个、表格密度五个、常见误区一个），「换档只改配置即可通过」改成实际验证到的两条——未启用的要素只报数、启用的按本档下限判定，每个形态各有能红的用例。生成侧的形态回灌（`chapters.py` 骨架与起草契约）从未做过，不再挂在已归档的编辑风格档迭代名下。设计文档的开头与实现对齐：七个要素只有计数是门禁在判的，编号连续、与小节一一对应一类要求留在评审侧；迭代计划的命令改成能跑的形式（`make.py check --only editorial`、`audit/editorial.py` 与它的 `--update-baseline`）。

- **编辑风格档七个要素全部开判（plan-14）**：四项此前只报数的要素按「补内容 → 开判 → 重记基线」逐个打开。**提示区块**先开（每章已有 4–9 块，手稿不动）。**术语对照**补 7 处英文原名：ch7 的 「多态分发（Polymorphic Dispatch）」「短路求值（Short-Circuit Evaluation）」，ch8 的「连接顺序（Join Order）」「暴力枚举（Brute Force）」「混合策略（Hybrid Strategy）」「遗传算法（Genetic Algorithm）」「代价模型（Cost Model）」，两章 8/5 → 10/10；写英文原名时把被删掉的 `Chunk`/`DDL`/`DML`/`IndexCondition` 放回正文，不改「术语首现定义率」。**表格密度**把并列取值的条目改成表格（每张表有导语与结论，数据全取原条目、不新增断言）：ch1-2 的部署模式、层间依赖、MVStore 改进三处，ch7 的递归下降优点、Token 类型、`prepare()` 五步、`SmallLRUCache` 要素、Command 类型层次五处，ch8 的三个常量、遗传算法特点、索引代价、JOIN 顺序四处，ch9-10 的生命周期转换、无 WAL 的三条原因、`store()` 要点、header 选取、Page Pointer 位段、undo log 状态、可重入锁七处；四章 1/2/4/5 张 → 4/7/8/12 张（0.45/0.54/0.88/0.75 → 1.72/1.88/1.76/1.80 张每千行）。**代码清单**补 13 条可核验摘录，全由 `excerpt.py` 生成、逐条过 `--check`：ch1-2 的 `Engine` 单例、`Table.getScanIndex()`、`Index.find()`、`MVTable` 类声明；ch3 的 `JdbcConnection.prepareStatement()`、`SessionLocal.prepareCommand()`、`Prepared` 的两个模板方法、`MVStore.open()`；ch6-1 的 `MVMap.compareAndSetRoot()`、`VersionedValue` 类注释；ch11-12 的 `JdbcStatement.executeQuery()`、`TransactionMap.getFromSnapshot()`、`MVMap.put()`；四章 1/1/3/2 → 5/5/5/5。补摘录与补表时带出三处跨章引用（`TableBase`、`JdbcPreparedStatement`、`Insert`），按 `content-depth` 的要求就地补上「见第 N 章」式的点名。实测（`lib/metrics.manuscript_tree` 前后各量一遍）手稿 40,587 → 40,918 行、围栏 1,046 → 1,059（`java` 125 → 138，`text` 915 与 `sql` 6 不变）、表格行 820 → 932、坐标 347 → 360、图 599 张不变；`data/baselines/editorial.json` 随四项依次重记；《读者侧》三项开判率、`content-depth`（报告与判定）、`content-volume` 全绿且未重记。剩一条未做：清单的编号与正文引用仍归渲染期，判据只数条数。
- **手稿里三处关于事实块的断言改成事实上成立的说法**：ch3 §3.1 的引导句说「两个包里规模最大的类型列在下面」，而 `types` 块只收 `org.h2.api` 的四个类型，`org.h2.schema` 的 `Schema`（848 行）一行没有——改为「下表只列 `org.h2.api` 里规模最大的四个类型」；ch4-5 §5.1 的引导句原说「第5章的每条流程都从 `org.h2.command` 里发起」，而空间整理、Chunk 整理与数据读取三条另有起点，改为点明这三条（后台写线程 `FileStore.writeInBackground()` → `MVStore.compactFile()`、`RandomAccessStore.doHousekeeping()`、`TransactionMap.get()`）；ch6-1 §6.1 的 `coords` 块原按 20 行封顶却只说「取前若干条」，现在导语由生成器带出封顶行数与两边的包归属（`org.h2.value` 占满 20 行、`org.h2.result` 的 35 条不在表内），块后的正文也改成「规模表覆盖两个包、坐标表只覆盖 `org.h2.value`」。同一批把生成的坐标单元格从 `h2/src/main/org/h2/value/Value.java:929` 这种检出布局改成包路径（`org/h2/value/Value.java:929`）：路径在 `ingest/languages/_base.py` 的 `coordinate_path()` 一处相对分析根归一，清单、骨架态与块体同源，与正文既有写法及 FR-03 一致。
- **评审与合并按章存放（plan-25 边界收口）**：评审文件与合并报告的落盘名从「手稿文件」改为「文件 + 章」（`data/tmp/llm/review/<文件>.<章>.json`、`<文件>.<章>.merged.json`，章名取标题的可读 slug），多章合一的文件（ch1-2、ch4-5、ch9-10、ch11-12）里两章各留一份，后一章不再覆盖前一章的评审与其报告；`audit/scorecard.py` 的「语义评审」改按 (文件, 章) 汇总，每章只计一次，旧的无章名 `<文件>.merged.json` 仍读得到，与同章替换件并存时取较新的那一份，`--json` 的行给出 `file` 与 `chapter` 两个字段。另一条边界同时收口：`--weakest`/`--chapter` 选出的章与评审声明的章不一致时，摘要多打一行点名两者与理由（合并以评审为准，因为它读的是那一章），报告里 `chapter_source` 写 `review`/`requested`、`requested` 记下选章给出的那一个，`--json` 仍是一个对象。手稿、基线、阈值与门禁退出码都没动。
- **事实块进正文，三类各就各位（plan-15）**：`packages` 块按第7章试点的同一路径铺到还能渲染的四章——ch3 §3.1、ch4-5 §5.1、ch6-1 §6.1、ch8 §8.1，每张表前后各一句正文；`types` 与 `coords` 各上正文一处（ch3 §3.1 的 `org.h2.api` 类型表、ch6-1 §6.1 的公开入口坐标），三类块因此都有正文引用，共七块。手工小节标题与骨架标题叫法不同，原有的锚按节号会落到别的小节（类型块会落到 §3.2.1「jdbc 包」），所以 `chapters.py` 增 `--at <标题前缀>`：块开在点名的小节标题之下、本节正文之前，块体仍由生成器给出，`--refresh-facts` 字节不变、二次插块是 no-op。三处多章合一的文件（ch1-2、ch9-10、ch11-12）跳过：骨架对每个章号各出一块、插块通路取最后一块，块体是第二个章号那半的余数（只有 `org.h2`、`org.h2.store.fs`、`org.h2.tools`），插进去就是一句关于本章代码范围的假话；附录 A/B 不占包、ch6-2/ch6-3 不占章号，同样跳过。实测全书 40,498 → 40,587 行、表格行 777 → 820、坐标 327 → 347，摘录 44 条与图 599 张、围栏 1,046 不变；《读者侧》与《编辑档》基线未动。同批把 `coords` 块的导语改准：它报的是该章主责包的全部入口数，表却按 20 行封顶，新句写成「下表取前若干条」。

- **围栏里不再放伪代码与说明（plan-20）**：原验收目标「`text` 围栏降到 600 以下」在本书量错了对象——围栏里绝大多数是 ASCII 图（结构示意、时间线、区块布局），压到 600 等于删掉三百多张图。目标改为「把伪代码或说明文字塞进 `text` 围栏的，围栏必须消失」：能核验的换成 `文件:行号` 打头的真源码，其余拆成正文段落、编号步骤或 Markdown 表格，图与格式示意（chunk 布局、hex 与 Properties 片段）保留。共改 17 处：ch6-1 的吞吐量表转表格；ch6-2 的碎片根因图拆成「图 + 正文」、LIRS 算法流程与 `allocate`/`isFragmented` 换成 `CacheLongKeyLIRS.java`/`FreeSpaceBitSet.java` 摘录、合并场景转表格、递归与迭代的分裂对比转「摘录 + 表格」；ch6-3 的 `calculateBestPlan`、`getMaxBruteForceFilters`、`Plan.calculateCost`、遗传算法突变（`calculateGenetic`/`shuffleTwo`）、R-Tree 查找与插入、Tokenizer 与 Parser 设计；ch8 的外连接；ch9-10 的 XTS 段。实测全书 40,468 → 40,498 行、围栏 1,040 → 1,046（`text` 925 → 915、`java` 109 → 125）、坐标 285 → 327、摘录 29 → 44 条、图仍 599 张、表格行 751 → 777。顺带改正两处与源码不符的说法：R-Tree 的插入是「下潜途中分裂后再对父页重新分派」，不是插完再向上更新边界；`failureFlags` 没有"压缩后清零"这一步，旧位靠后续扫描左移自然挤出。`content-depth` 与 `content-volume` 基线按新读数重记（前者只动术语用量的计数键）。仍需处理 17 块（6 处表格、11 处伪代码带图）。

- **包表进正文，先在一章（plan-15 试点）**：生成器早就能出 `generated:packages` 块，但正文里一块也没有。现在 `chapters.py --insert-markers --block <名>` 只写指定的块（原先一次把该章缺的全部规划块一起插），块体首行留一个空行（表头贴着标记会被 `Markdown Tables` 判红），插块与正文间只留一个空行、不再吞掉文件末尾的换行。第7章因此多了一张四行包表——`[chapters.packages]` 里映射最多的章（四个包），文件数、行数与职责全取 `data/state/source-inventory.json`；`--refresh-facts` 二次运行字节不变，清单变化只动块内三行。手稿只动这一处（+10 行，封面行数随之由 `cover_stats` 写回），其余可渲染的七章仍未上块（ch6-2/ch6-3 不占章号，插块通路走不到），正文也还没一句点名这张表，所以该项仍在办。

- **编辑要素口径收口**：代码清单回到「围栏正文是源码」——原先任何本书分析语言的围栏都算，把树状图与坐标索引也数成了清单（ch6-1 记的 7 条实际是 1 条）；新增 `lib/_mdutil.draws_figure()` 认画出来的正文（框线、箭头、树线，注释尾里的箭头不算），图的标签写什么都不算清单，围栏判定改用 `fence_mask()`。`--update-baseline` 不再能把已记录的必选元素计数记低，要记低须 `--accept-shrink --reason`，理由留在基线的 `accepted_shrinks`；基线没有读数的必选元素按「还没有棘轮」处理，报告写一行说明，不拿零当下限。术语对照两侧大小写归一后再去重，术语表给的英文原名与正文写法不同不再重复计数；表格张数改用渲染器的表格形态（两个正则上收到 `lib/_mdutil.py`，`render/to_html.py` 与审计同读一份）；小节边界改用共用的 `heading_lines()`。三档预设改带语言包 `[sections]` 的键而不是小节名（与 `[sections].per_chapter` 同一口径），`config-schema.json` 的 `[editing]` 行改为指向真正读键的模块并补登四个可覆盖键。基线按新口径重记（代码清单 ch6-1 7→1、ch6-2 13→6）。
- **编辑要素补齐三个可判项（plan-14 阶段 3）**：`audit/editorial.py` 新增代码清单、术语中英对照、提示类区块三项，与既有四项同一形态——`book.toml [editing.elements.<名>]` 的 `enabled` 加每章下限，判定走 `data/baselines/editorial.json` 棘轮，未启用只报数；本书三项写 `enabled = false`，手稿未动。新增三项的形态各一处定义并写进模块说明：代码清单＝围栏语言属于 `[sources].languages`，或围栏内带 `文件:行号` 坐标的摘录（`text` 围栏的图不算）；术语对照＝`中文（English）`，或术语表 `[aliases]` 中英两侧同在（按英文原名去重，两侧都只从正文读）；提示区块＝引用块，或以粗体标签起行且标签以标记词开头（`markers` 可覆盖，默认 `注意`/`提示`/`警告`，一个引用块只算一次）；表格密度的每千行张数口径未动。三档预设同步补上三项下限，`lib/_defaults/config-schema.json` 增三行登记，基线重记（新增三项计数，同时把几章陈旧的行数与每千行张数读数校正到当前值）。
- **评审与判红项合并（plan-25 阶段 3）**：新增 `core/review_merge.py`，只读地把评审 findings 与按行定位的判据并排：`claims.py`、`content_depth.py` 以子进程跑 `--json`（`core` 不 import `audit`，子进程就是层间的缝），判据 findings 的行号经 `_mdutil.heading_lines` 与 `reader.chapter_span` 映射到所在小节，同一文件里别章的行不计入；评审 findings 按章重新校验引用，引用已不在正文里的丢弃；评审文件自己声明的 `chapter` 命中该文件的某个 H1 时，合并以它为准（`--chapter` 只给到文件粒度），`content_depth --json` 的 `findings` 只印前 120 条、条数看 `count`。两边都点名的节是**交集（必修）**，只有一边的是**差集（语义判断或计数属性，只作建议）**，报告写 `data/tmp/llm/review/<文件>.merged.json`，手稿、基线与退出码都不动。`audit/scorecard.py` 增「语义评审」一项：从合并报告汇总已合并章数与交集/差集计数，只印不计分、不改变任何退出码；六个计分维度与总分不变。逐字引文这条规则上收到 `lib/_llm_contract.verify_quotes()`（空白归一与 `flat_quote` 同源），评审与合并共用一份实现。

- **章归属按行号判，`--section` 全书可达（rf-94）**：`core/apply_proposal.py` 复测时按 `lines[start-1]` 的文本找归属章，而段落前一行多半是空行——每个章块都含空行，于是多 H1 文件从第二段起一律拿第一章的读数比对（MEASURE 闸门对它形同虚设），无 H1 文件还会 `IndexError`；同一处收口又让多 H1 文件的 `--section` 只在该文件的第一个 H1 里找，四个章点不到。现在 `lib/reader.chapter_span()` 给出 (标题, start, end)、`chapter_at()` 按行号取章（越界取末章、无 H1 退整文件），`chapter_blocks()` 由同一份范围派生；`--section` 恢复全书解析，由 `reader.section_target()` 带回所属章标题，评审、起草、落稿共用。同批收口评审端四件事：引文只对该章正文校验（兄弟章的一句不再算逐字命中）、非对象数组不再记成「零 findings 且接受」、`prompts.review` 增加渲染用例守住花括号转义、`--chapter` 与 `--weakest` 同时给出即退 2，用法错误三个工具统一退 2 并在 docstring 写明 1 的含义；起草端的 facts/anchors 改按选中的章计算（`facts.title` 变成章名，与提示语的「本章」一致），`--section` 帮助说明真实默认值，`plan.md` 的 findings 字段表对齐实现的 `section`/`quote`/`reason`/`evidence`。

- **语义评审收口（rf-93）**：`--weakest` 原按 H1 打分却只交回文件路径，接着评审的是该文件**第一个** H1——同一文件装多章时评审错章。现「挑最弱章」下沉到 `lib/reader.chapter_target()`（返回文件与**章标题**），「取小节范围」下沉到 `_mdutil.section_span()`，评审、起草、落稿三个工具共用；顺手修掉同一缺陷的四件事：`draft_paragraph.py` 的小节范围也限定在选中的章、其报错不再打印文件首行、`--chapter` 与提案里的文件名不再能越出手稿目录（统一 `ToolError(msg, 2)`）、`--json` 失败也输出 `{"findings": null, "reason": …}`。评审提示语移进语言包 `prompts.review`（另加英文兜底）并不再复述门禁清单；台账在 findings 因引文对不上被丢弃时记 `problems`，`accepted` 不再为真；`parse_findings` 先试整体 JSON，再按位置找数组，对象回稿 `{"findings": […]}` 也读得出；引文比对只忽略空白。手册里该工具只留按需表一行，`design.md` 的接受规则改为与实现一致：逐字引用是唯一硬规则，`evidence` 只作线索。

- **语义评审接上模型（plan-25 阶段 2）**：新增 `core/review_paragraph.py`，只读评审一个已完成小节——按 `--chapter` / `--weakest` 选章（后者同起草端，按 `lib/reader.py` 三项开判率之和取最弱），把目标正文与该章三项开判率、低于下限的项一并交给模型，只收脚本测不到的语义问题（论证跳跃、无据断言、例子不达意、术语裸奔、衔接断裂），脚本已在管的字数/图号/坐标一类明说不要报。**quote 逐字校验**是唯一的硬规则：引用在章正文里找不到即丢弃，只归一空白、不认改写；每次调用（含读不成 findings 数组的那次）都写进 `data/state/llm-ledger.jsonl`，findings 落 `data/tmp/llm/review/<章>.json`，退出码 0/1/2 分别为「跑完/回稿不可用/用法错误」。手稿只读，门禁阈值、基线与退出码都没动。与脚本判红项取交集、汇入 `scorecard` 不在这一阶段。

- **围栏判定归一（rf-78）**：「这一行是代码还是正文」原先在二十余处各写一遍状态机，同一个问题在 `captions` / `figure_clusters` / `exercises` 里甚至整函数重写。现统一到 `lib/_mdutil.fence_mask()`，十一个模块的逐行扫描只取掩码，`claims` / `evidence` 里重复定义的 `FENCE_RE` 一并删除。用 `--json` 逐个比对重构前后十一个审计的输出，逐字节相同（含 `structure` / `figures`）。文件膨胀登记表三行按实测重写（`file_length.py --update-ledger`），`ingest/chapters.py` 886 行、`audit/style.py` 609 行、`lib/_config.py` 838 行。
- **手稿文件清单只留一份实现（rf-77）**：`manuscript_files()` 原在 `audit/content_volume.py` 与 `lib/_volume.py` 各写一遍，现审计侧只做委托，测量归 `lib/_volume`。此前不敢合，是因为整套跑时变红：试验台本只丢 `lib._config`，`lib/_volume` 仍握着导入期那份旧配置，换书后依旧指向旧根；现在 `_fixture.refresh_config()` 把 `lib._volume` 与裸名 `_volume` 一并丢弃，并清掉 `lib._volume` 模块属性。
- **摘录比对规则收成一份（技术债）**：`audit/content_depth.py` 与 `manuscript/excerpt.py` 各自实现过「摘录行是否等于源码行」，且已经分叉（一边把空行当差异，一边不当）。现统一到 `lib/_mdutil` 的四个函数，两处调用方只做委托，随之删掉两个变成死代码的包装。手册与文本同步：章末必备段落从四段改为五段（含常见误区）。
- **第 6 章小节号跨文件连续（rf-76）**：三个手稿文件此前各自从 6.x 起编，`ch6-1` 的 6.4–6.7 与 `ch6-2` 重号、6.8–6.11 与 `ch6-3` 重号，`§6.4` 之类的引用有歧义。现统一为 6.1–6.22（ch6-1 6.1–6.7、ch6-2 6.8–6.15、ch6-3 6.16–6.22），全书 `§6.x` 与区间引用一并改写；`content-standard.md` 同时补上「小节号全书唯一、多文件章节跨文件连续」这条规则。
- **「常见误区」进入必备段落与模板（plan-14 阶段 2 收尾）**：`book.toml [sections] per_chapter` 增该项，`structure.py` 从此要求每个章末都有它；`chapters.py` 的骨架改为条目化「误区 + 为什么」（原来是一段散文，生成的书会低于自己的下限）；`scaffold.py` 的章节模板补上该节。多文件章节的小节同号问题记入 `content-standard.md` 作为已知债。
- **每章增「常见误区」（plan-14 阶段 2）**：十四个章末各一节，共 25 条，每条「误区 + 为什么」并带可核验的坐标或符号；`book.toml [editing.elements.pitfalls]` 打开，`data/baselines/editorial.json` 重记。同时修正判据两处口径：多章文件的「章节要点」块此前只数第一块（ch1-2 记 4 实为 8、ch9-10 记 5 实为 9），现在逐块累加；`regressions` 尊重 `enabled`，未启用的元素只报告不判红。
- **对比论述表格化收口（plan-13）**：附录 B 的版本差异、第 7 章的语句类型对照、第 9–10 章的并发开销、附录 A 的三路径对照均已表格化；「升级与回滚」在本手稿里没有对应论述，不单独立表。
- **附录 A 增「三条路径对照」表（plan-13 阶段 3）**：把读路径、写—提交路径、启动路径的起点、经过的关键层、一致性来源与失败后可恢复点并排，读者不必回读三节就能看出分工；正文论述未改。
- **ch11-12 补一条 COW 摘录**：在 12.1.1 的写时复制论述后插入 `Page.copy()`（382-387），该章坐标密度 0.4 → 0.8/千行；剩余最薄的是 ch6-2（2.1）与本章本身，继续按同样方式补。
- **补摘录把密度抬起来（plan-20 阶段 3 续）**：ch6-3 补 3 条（策略入口、全排列循环、遗传重启）、ch6-2 补 1 条（FreeSpaceBitSet 释放），坐标密度 ch6-3 **0.3 → 1.4**/千行、ch6-2 **1.9 → 2.1**；`evidence` 的坐标下限随最弱章（ch11-12，0.4）从 0.3 抬到 0.4。
- **摘录存量清零（plan-20 阶段 3）**：16 处引用错行或手改代码的摘录全部按源码重新生成，长跨度以 `// ...` 省略、超宽行以省略代替换行；`excerpt.py --check` 归零，`content-depth` 基线 78 → 63。随后实测：坐标总数仍是 232、ch9-10 仍是 2.9/千行——**修的是可信度，不是密度**；密度要靠给 ch6-2/ch6-3 补摘录，这两章目前 1.9 与 0.3/千行。
- **内容活的自我校验写成规程**：`how-to-write.md` §7.3 给出三条可被门禁证明的约束（摘录先行、断言带据、数字取事实）、一条操作纪律（一次一改、无改善回退）与两条门禁测不到时的办法（抽样复核、独立评审）；plan-20 阶段 3 定为「逐段五步法」。同节把重复的 7.1 编号纠正为 7.2。
- **P2 收口（代码部分）**：① `evidence` 判据开判——坐标 0.3/千行、符号 8/千行（取当前最弱章作棘轮，段落依据率仍只报告，因为附录本来没有正文）；② 快照 `list` 支持 `--book/--source` 过滤，无匹配时说明筛了什么；③ LLM 提示语配置化：`book.toml [llm.prompts]` → 语言包 `prompts` → 内置英文兜底，占位符填值失败时原样保留；④ 摘录生成器（plan-20 阶段 2）已在前一条提交。
- **摘录生成器（plan-20 阶段 2）**：`manuscript/excerpt.py` 三件事——按 `--file/--lines` 打印标准摘录块、`--check` 按与门禁相同的规则复核手稿、`--repair` 按源码重定位出错行的出处并补 `// ...`（不改代码）。阶段 3 的 16 处存量仍需人工确认：批量重定位会把「展示行不在该文件里」的情况改错，已回退。
- **摘录判据按范围核对（plan-20 阶段 1）**：头行 `文件:起-止` 现在逐行核对，允许 `// ...` 标注省略（按顺序子序列判定），行尾 `// 说明` 不算改动。一次暴露 **16 处**引用错行或省略未标注的摘录（集中在第 9–10 章），已进基线待修。`book.toml` 与手稿未改。
- **依据密度按章可测（plan-19 阶段 1）**：新增 `audit/evidence.py`，每章给出坐标/千行、符号/千行与段落依据率；阈值在 `style.json [evidence]`，当前全为 0 即只报数。首次实测：最厚的是附录 A（21.5 坐标/千行、79 符号/千行、47% 段落有依据）与 ch4-5（21.5、36.3、20%）；最薄的是 ch6-3（0.3、8.2、4%）与 ch6-2（1.9、9.4、4%）；ch7 与 ch11-12 的段落依据率尚可（43%、36%）但坐标密度只有 2.7 与 0.4。
- **强断言必须有依据（plan-15 阶段 1）**：新增判据 `audit/claims.py`——正文里的强断言（总是/绝不/唯一/保证了…）若句内没有 `文件:行号`、`Class.method(` 或反引号类名，按章计入「未带依据」；先量后治：本书记下 35 条作基线，计数只许降不许升。图注导语、表格与代码块不算正文。断言词表在 `style.json [claims].markers`，书可覆盖。
- **坐标密度立项（plan-19）**：本书每千行仅 5 处坐标、25 处符号引用、84% 的实质段落无可回溯依据；按章设置密度下限的迭代已立项，先只读量化、再补依据、最后开判。

- **文档按实测校对（四处命令与两处事实）**：`scripts-and-reference.md` 里 `glossary.py` 的 `--check`/`--update`、`captions.py` 的 `--fix`、`pdf_invariants.py --pdf` 都不存在，改为实际参数；`how-to-use-cli.md` 说 `--only` 取 `make.py check --list` 的步骤名，而 `--list` 没有实现，改为运行输出里的 `.. <名字>`；`excerpts` 计划里的 `content_depth.py --list` 同样不存在。`technical.md` 补 `lib/_volume` 一行（测量归它、门禁只判定），并把「围栏判定」写进「形状只定义一次」，同时把图注形状的「六个 audit 模块」纠正为七个加 `manuscript/cover.py`。

- **封面源代码信息由脚本写回（rf-79）**：这几行原先是手写的，源树换到 2.5.259-SNAPSHOT 后首页仍写 2.4.249-SNAPSHOT、229,575 行、测试 344 个/99,396 行，`cover_stats` 与 COVER 判据都只看「版本 vX」那行。现由 `cover.py` 从 `data/state/source-inventory.json` 与源码/测试两棵树测量写回，行名归 `book.toml [cover]`、测试树归 `[sources].test_root`；`version_consistency` 增加「表里的版本、文件数、行数必须等于清单」的判据。试验台同时修掉丢模块不删 `lib` 属性导致的旧副本（rf-80）。

- **交付前补上重建（流程）**：`make.py deliver` / `print` 只跑渲染那几步，手稿（含封面）改了之后直接交付会把旧合并稿与旧 HTML 渲染成新产物——这次封面修完仍出了旧数字就是这个原因。现在交付前比较手稿与 `dist/` 的时间，手稿更新就先跑 `cover_stats → rebuild_merged → to_html`（`--only` 时不动）；组名与手册里引用的步骤列表不变。

- **版本号在产物里生成，不在手稿里手抄（rf-81）**：封面表修好后剩下的 `front/copyright.md`、`front/preface.md`、附录 B 仍写着 v5.6 · 2026-06-15 / 2.4.249-SNAPSHOT。现手稿只写令牌 `{{source_version}}` / `{{book_version}}` / `{{book_date}}`，合并时由 `lib/_facts.py` 回填；`version_consistency` 增加「前置页不得手写版本号」「合并稿不得残留未回填令牌」两条判据。分析期间的历史窗口（v2.4.240 → v2.4.249）从前言移进附录 B，历史只出现在变更说明里。

- **内容概要表生成化，章节编号按 H1 校正（rf-82）**：前言那张「共 12 章 + 5 附录」的表原先是手写的；`[chapters.numbering]` 从第 6 章起整体偏移两号（ch6-2/ch6-3 声明了并不存在的章节号，ch7 之后依次错位），`[chapters.titles]` 的两个附录标题也与正文 H1 不符。现在表格由 `_facts.contents_block()` 从章节/附录 H1 与 `book.toml [chapters.blurbs]` 生成，`cover_stats` 写回，`version_consistency` 判「块与 H1 一致」与「numbering 与 H1 一致」。

- **正文表格真正渲染（rf-83）**：正文的 700 多行表格此前在 HTML/PDF/EPUB 里都是字面的 `| a | b |` 文本（只有封面表有渲染器）。`render_body` 现在输出 `table/thead/tbody`，按分隔行取对齐，单元格保留内联标记；HTML 表格 1 → 85 个，PDF 顺带由 935 页收到 883 页。13 处「表头与正文粘在一行或缺空行」的写法改正，`structure.py` 新增 p1 判据「Markdown Tables」防止回潮。

- **字体策略写成显式规则（rf-84、rf-85）**：字体来源分三层——内置缺省 → 生成机实际扫描 → `[toolchain] font_stack_*` 覆盖；屏幕与 EPUB 用完整候选，印刷侧只命名单面 TrueType 族（`fonts.print_stack()`），由 `html_shell` 在 `@media print` 里绑定。起因是「给中文标题真粗体」的 `@font-face` 尝试：Chromium 只嵌入 TrueType，CFF/`.ttc` 会描成 Type3，交付判据直接拦下（473 → 3,999 → 10,051 个 Type3），路线已撤销，规则留下来。

- **字体配置写在哪讲清楚了（rf-86）**：`font_stack_sans` / `font_stack_mono` 属于本书的 `data/config/base.json [toolchain]`（不是 `book.toml`）；`how-to-config.md` 给出 JSON 示例、生效顺序与三条确认命令，`make.py doctor` 增加 `font/screen`、`font/print`、`font/code` 三行显示实际生效的栈。

- **新书脚手架带上默认事实（rf-88）**：`cover.md` 模板增「源代码信息」表，`book.toml` 模板增 `[cover]` 行名与 `[chapters.blurbs]` 样例；源树未配置时 `cover.py` 保留占位行、`version_consistency` 报一条可执行提示而不是崩溃；`_base_config` 不再写已删除的 `file_suffix`。`how-to-new-book.md` 增「新书默认带什么」：封面表、内容概要、提示语缺省（语言包 → 内置英文）、字体三层来源。

- **配置键有了登记表与门禁（rf-89）**：新增 `lib/_defaults/config-schema.json`（文件 → 键 → 读者）与 `audit/config_schema.py`，判三种问题——配置里出现未登记的键、登记行没有读者、同一键在 `book.toml` 与 `base.json` 各写一遍；开放表（`chapters.*`、`providers`、`style_rules` 等）显式声明，不逐键登记。规则与执行方式写在新增的 `docs/managements/configuration.md`。

- **必备段落改成「书写键、包给名」（rf-90）**：`book.toml [sections].per_chapter` 不再写中文名，改写语言包 `sections` 的键；`_config.required_sections()` 解析成显示名，未知键直接报配置错误（以前是两边各写一份名字，改名就漂移）。`how-to-config`、`how-to-write` §7、`technical.md` 同步。

- **质量比对成为通用工具（rf-91）**：新增 `lib/metrics.py`——手稿侧（规模/结构/坐标/密度/逐章）与产物侧（页数、体积、字符、字符/页、字符/cm²、大纲、字体、Type3、表格、竖线残留）各一套计数，形状全部取自共享件与`[sources].suffixes`，不含任何书名；新增 `audit/compare.py --manuscript <快照> [--artifacts <快照>] [--write]`输出六段报告（规模、可核验性、密度、逐章、产物、读法），`--write` 把 Markdown 与 JSON 写进 `[reports].dir`。报告类工具，不进门禁。

- **全量自查清债（rf-92）**：`SYMBOL_RE`、`CLASS_RE`、`CJK_RE` 三种形状原在 `claims`/`evidence`/`source_refs`/`check_architecture`/`metrics` 各写一份（中文范围还两样），统一到 `lib/_mdutil`；删除 20 个声明后再无引用的模块级常量。门禁仍全绿，`lib/metrics` 与 `audit/compare` 的度量口径不受影响。

- **LLM 起草闭环接通（plan-24 阶段 2）**：`core/draft_paragraph.py` 按读者侧读数挑最弱的一章，把实测事实交给模型起草一段，回稿过 `[llm_tasks]` 契约后写成提案；`core/apply_proposal.py` 再过三闸（契约、事实位、读者侧复测）才落稿。两端都不写手稿的是前者、写手稿的必须过后者。试点中修掉三处口径：坐标行号不再算「凭空数字」、提案改为**只替换一段**（整节替换会删掉子标题）、起句长度不计引用字数；起草时把「首句上限」写进提示语，让模型去满足判据而不是让判据迁就模型。

- **依赖图由脚本生成（plan-23 阶段 1）**：`lib/figurekit.py` 从源码清单的 `depends_on` 与 `[chapters.packages]` 归属画图，`ingest/figureblocks.py` 把它写进 `<!-- generated:figure:deps -->` 块；排序固定、宽度取 `ascii_max_cols`，重复运行字节一致。图注与桥接句仍在正文里由人写——生成块只负责边与计数。`display_width` 同时上提到 `lib/_mdutil`，检查侧与生成侧共用一把尺。阶段 2 补上调用链：`--kind chain` 从带出处的摘录里抽取本项目的 `Class.method(`，无出处或非本项目的调用不入链。

- **计划收口：八项迭代移入待归档**：对比类表格化、LLM 契约起草、快照身份、坐标密度底线、读者障碍清单、表达层判据、图例生成器、LLM 起草器均已按验收落地，从「当前迭代待办」移入「待归档」（设计与计划留在 `docs/plan/<主题>/`，发布时整体归档）。在办剩 7 项：`plan-14`（四个元素待开判）、`plan-20`（补摘录）、`plan-6`/`plan-12`（结构化图、C 语言真实树）、`plan-15`（正文尚无事实块）、`plan-25`（评审与门禁取交集）、`plan-4`（第二语种，先决未过）。

- **包表进正文，并修掉上游抽取（plan-15 试点续）**：第 7 章 §7.1 的包表前后各补一句正文（引导 + 把两类包指向 §7.4 与 §7.6），表不再悬在章首正文之前。上块暴露的抽取缺陷一并修掉——Java 包注释原先锚在文件末尾，一个都抽不到，生成器于是把「没抽到」写成「无包注释」这一关于源码的断言；现在取自 `package-info.java`，抽不到渲染 `—`。`render_body` 跳过纯注释行，`<!-- generated:… -->` 不再渲染成空段落。

- **类型摘要取它自己的注释（rf-98）**：包注释抽好后暴露下一层——`ParserUtil`（695 行）的摘要曾是「A keyword.」，因为文件里第一块 Javadoc 属于常量而非类型。现在按文件角色取注释：`package-info.java` 取第一块，其余取类型声明之前的最后一块，没有就留空并渲染 `—`；缺摘要的三种写法统一成 `—`。

- **交叉评审收口（plan-25）**：`review` 场景 1200 tokens 时模型把额度全花在思考上、正文一个字不出，抬到 8000 后第 7 章真机评审产出 5 条 findings，逐字引文全部通过校验；合并视图把这 5 条列为「仅评审」、3 条脚本计数问题列为「仅脚本」，交集为空且门禁与基线未变——该项两条验收都已在本书上观测到，移入待归档。

## 版本口径

本文件记录工具链的版本段，版本号取 `lib/_version.py`。书籍版本（`book.toml`）与
封面统计不由本文维护；两者的历史都在 git 中。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — 0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — 0.2
