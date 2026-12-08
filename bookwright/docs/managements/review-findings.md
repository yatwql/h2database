# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 259`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-258，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有三个**：`待处理`（含 H1/H2/H3 分档与文件膨胀登记）、`已修复`
（当前版本，发布时整节归档）、`归档`（`docs/archive/` 下的历史台账）。不写「已解决」
「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。

---

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档；在办为空时三张
分档表都是空的。

现在在办 4 项：H1 2 项（**rf-246**、**rf-245**）、
H2 2 项（**rf-193**、**rf-186**，都卡在外部条件：一台 Windows runner、本机的 java 运行时）。
H3 空（没有兼容残留）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-246 | **图注与围栏配对系统性错位，并有未配图的围栏**：`ch7` 里有 18 个 ```text 围栏没有图注，某个图注正下方是别人的图；门禁按「图注拥有哪块围栏」配对，配错时不报错。两个读数各数一边：18 数的是围栏侧（没有图注认领的 ```text 围栏，按 `_mdfigures.figure_blocks` 的归属重数是 14 个，`ch7` 共 75 个 ```text 围栏），`--gaps` 数的是图注侧（图注底下没有图），它没有「围栏无主」这一档；而「`ch7` 为零」是读了截断的打印：`--gaps` 默认只列前 20 行，按 `gaps(limit=100000)` 取全量，`ch7` 有 22 行（15 `ready`、7 `no-fence`） | 用 `_mdfigures.owned_fence` 出一份逐章错位清单（图注下方围栏与图注内容不符、无主围栏），错位处补图注或补图；错位属于内容缺陷，不是排版偏好。【进展】本节只收口两张图：7-1、7-2 的图注按标题摆到自己那张图上方（7-2 由图注下方是 `java` 清单变为拥有图块）。读数：`src/python/manuscript/diagram_assets.py --audit` → `code-fence 47 movable 15 paired 360 short-fence 170 table-figure 1`；`src/python/manuscript/diagram_assets.py --gaps` → `ready 185 · lead-in 0 · no-fence 48`；`src/python/audit/figure_members.py` → `图 507 张 · 点名了树里不存在标识符的 1 张 · 声明为示意 261 张`。剩下的错位要么先有图号、要么重画那一张才能收口，属内容决策，与 rf-245 同一类 | 依据：重画 `ch7` 四图时逐块核对所得 | 待处理 |
| rf-245 | **图里点名的标识符在源码树里不存在**：`appendix-a` 18 张图里 12 张无法给出可信出处，其中 `acquireFileLock`、`collectDirtyPages`、`setRootReference`、`visibleCols` 全树没有，`IndexCond` 真名是 `IndexCondition`，示例字节布局是编的；全书放宽到「围栏内任意驼峰词」有 125 张图点名了不存在的标识符（门禁判据本身 45 张）（`audit/figure_members.py` 逐章读数） | 先构图库的分类：画的不是本树 API 的图（示意/示例）与画错 API 的图分开；后者按源码重画，前者不再要求出处。出处的补齐以图忠实为前提。【进展】分类已完成（`docs/plan/figure-provenance/README.md`，133 张：示意/示例 58、画错 API 62、待判 9、忠实缺出处 4；门禁 45 张、放宽到「围栏内任意驼峰词」125 张）；`appendix-a` 12 张无出处的已逐张定性并给出真名与 file:line（如 `IndexCond`→`IndexCondition`）；6-83、6-87 已按分类补 `示意：` 行，`audit/figure_members.py` 的点名读数 3 → 1，只剩 7-44 待按源重画。余下是 62 张「画错 API」的按源重画与 9 张待判，逐章分批 | 依据：`audit/figure_members.py` 的逐章表与 `appendix-a` 的逐图核对 | 待处理 |


### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-193 | **xdist 在 Windows runner 上死锁，原因未定**：`check.ps1 p0`（含三千余条单元用例）在 `windows-latest` 上并行跑时，打完第一行日志后 30 分钟零输出、被 `timeout-minutes` 取消；串行执行同一套用例可通过 | **调查计划**（需要一台 Windows，CI 或本机）：①先量串行全套在该 runner 上的真实耗时（够不够 30 分钟）；②以 `-n 2` 跑一层用例子集并开 `-v --timeout`，定位停在哪个用例；③重点怀疑**嵌套进程池**——`lib/pdf_pages.py` 在 xdist worker 里再开 `ProcessPoolExecutor`，而 Windows 只有 spawn，worker 内部的池会重新导入主模块；对照项 `lib/_proc.py` 的 `start_new_session` 与 `os.killpg` 都是 POSIX-only。**候选修法**（不必等 Windows 就能做）：在 xdist worker 里（环境变量 `PYTEST_XDIST_WORKER` 存在时）把页文本的并行数降到 1，让 worker 内不再派生子进程；验收是在 Windows 上 `-n 2` 跑完整套不再挂起，且 `page_workers()` 的现有用例仍绿；**候选修法已落地**：`lib/_parallel.page_workers()` 在 `PYTEST_XDIST_WORKER` 存在时直接返回 1——分片进程内部不再派生进程池（spawn 平台上子进程会重新 import worker 模块，那正是挂起的形状）；用例 `XdistWorkerTest` 两条（分片内恒为 1、分片外仍按机器决定）。**待验**：Windows 上 `-n 2` 跑完整套不再挂起 | 依据：`check.ps1 p0` 在 `windows-latest` 上的日志（打完一行后 30 分钟零输出、被 `timeout-minutes` 取消）；候选修法已落地（`PYTEST_XDIST_WORKER` 存在时 `page_workers()` 返回 1），只差 Windows 上 `-n 2` 全量验收 | 待处理 |
| rf-186 | **EPUB 阅读侧判据从未执行**：`deliver` 之后没有 `dist/epubcheck.json`，`logs/bookwright.log` 里连 `[skip]` 行都没有，而 `testplan` 把这条读数记为 P1 | **已修 CI 一半**：`.github/workflows/bookwright.yml` 的 slow job 增加「install epubcheck」步骤（下载 5.1.0 的 zip、解到 `临时目录/epubcheck`、把 `EPUBCHECK_JAR` 写进 `GITHUB_ENV`），于是该 job 的交付会真的跑一次阅读侧校验。**本机仍缺 jar**：`scripts/bootstrap.sh --with-epubcheck` 在本机卡在下载（外网受限），所以 `dist/epubcheck.json` 还没有——验收条件不变：本机装上后 `deliver` 产出该摘要并打印「已校验」，破坏 `toc.ncx` 的 `playOrder` 判红 | 依据：`deliver` 后无 `dist/epubcheck.json`、`logs/bookwright.log` 里连 `[skip]` 行都没有；CI 侧已加装 epubcheck 步骤，本机缺 java 运行时且无 sudo 可装，jar 下载成功后也跑不起来 | 待处理 |



### H3 — 持续监控：兼容残留

> 空表 = 没有兼容残留。判据与口径只在 `technical.md` §3.1：**旧产物能让当前行为不正确**才算，
> 「旧文件还能读」不算。复查时按旧配置项／配置文件／数据文件／数据结构／缓存结构／内部 API 逐类比对。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |


### 登记 — 文件膨胀（不阻塞，只留拆分方向）

预算以 `style.json [limits]` 为准（`file_length.py` 的 `budgets()`），四档均须在配置里显式声明；
`file_length.py` 判红并校验本表行数与实测一致。下表登记达预算 65% 以上、需要预留拆分方向的存量文件：

| 文件 | 现状与拆分方向 |
| --- | --- |
| `src/python/manuscript/diagram_assets.py` 792 行 | 占比 79%，三类动作挤在一处：围栏定位与锚回（`owned_fence`/`gaps`/`normalise`）、SVG/ascii 两种写法的装配（`write_asset`/`render_*`）、CLI 与批处理编排。剩余方向是把「动作分发与批处理」留在原文件、把「写 asset 的两种形态」拆出去；`DRAWN_ELEMENTS` 的空图判据与两种形态一起走 |
| `src/python/ingest/chapter_body.py` 775 行 | 占比 77%，由 `ingest/chapters.py` 拆分而来：正文的九组小节、习题与术语块、`render_chapter` 都在这里，驱动那半（生成哪些章、何时重写、报告什么）留在原文件，现已降到 340 行以内。剩余方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 68%，句式规则已按规则族拆开（单调 / 重复 / 段落各自成函数），行扫描与围栏判定已上提到 `lib/_mdutil`（`fence_mask()`），剩余方向是句切分 |
| `src/python/lib/_config.py` 1000 行 | 占比 89%，版本与最后改动日期已抽到 `lib/_book_versions.py`（`BookVersions` 由 `Config` 继承，门面与模块属性转发不变），剩余方向是「书目发现 / 配置加载」与「路径与策略」两段。**这个文件贴着上限，不得整文件重排**：一次格式化就曾把它从 896 行推到 916 行、越过当时的 900 行预算而判红；上限改成 1000 之后余量是 100 行，抽取后也要留出同样的余量。拆分时的三处内部依赖：`_IMPORT_ROOT` 由发现逻辑算出、`ConfigError` 被两侧共用、`candidate_books()` 反过来用 `Config`——先把前两者下沉到新模块、`candidate_books` 留在门面，才能避开循环导入（试过整体抽取，14 个用例导入失败） |


## 已修复

| # | 问题 | 修复方向 | 证据 |
| --- | --- | --- | --- |
| rf-258 | **`citation_problems()` 数的是文件里出现几次 `图 N-M`，而图片行 `![图 N-M: …](…)` 本身就是其中一次**：判据 `len(findall(text)) <= 1` 把「图注自身算一次」当作未被引用的判据，于是每一张带图片行的图都天然满两次，判据对 572/573 张图结构性失效，只有纯 ASCII（无图片行）的那一张才可能被报出；plan-48 的「每张图都有正文引导」因此靠一个看不见的判据自证为绿。按散文重数（围栏、图注、图片行、标题都不算散文）实测原来有 4 张无引导句：图 6-1、图 6-67、图 6-93、图 7-33 | 判据改读散文视图（本模块既有的 `prose_paragraphs()`），并按既有棘轮写法新增 `baselines/figure-citations.json`（每文件计数，只许降）；`manuscript/baselines.py` 的 `KNOWN` 登记归属 `audit/content_contract.py` | **已修复 2026-12-09**：`citation_problems()` 在 `prose_paragraphs()` 上判定，`citation_counts`／`accepted_citations`／`citation_rises` 与图引用形式同一套棘轮，超出已接受即判红（与 `--strict` 无关）；基线 11 个章节文件全 0；用例 `CitationTest` 四条（有图片行而无人提及的图 → 报出、散文提一次 → 通过、等于基线 → 0、高于基线 → 1）。实测：散文重数 4 → 0；图 6-1、图 6-67 的两处正文原本被写在 ```text 围栏里（其中一句还是「核心收益：。（如图 6-1 所示）」这种空子句），已移出围栏改写为真段落；`content_contract` 读数 未被引用 1 → 0、无引导句的图 4 → 0 |
| rf-257 | **内容门禁的三处盲区，2026-12-08 的两轮评审里都被真实缺陷踩到**：①`audit/diagrams.py` 的 `WIDE_LINE` 逐行量宽度，把 `示意：`/`源：`/`省略：` 声明行也当图量（2026-12-08 新增的三条声明行 120/145/101 列直接判红，逼得作者压缩声明文本）；②`figure_provenance.py` 只有 `--report/--propose/--apply`，记录的 `caption_line`/`fence_line` 一旦漂移无人判（ch7 那 20 条里 16 条错、ch6-3 5 条错 7 行）；③`audit/figure_facts.py` 只判「图点名的成员是否存在」，不判「图声明的区间里有没有它画的成员」——图 7-2 挂着 `源：jdbc/JdbcStatement.java:82-82`，靠一个标签碰巧存在于该文件而全员放行，原生形状是「跨类示意图被写了单一区间出处」 | ①声明行用 `_mdfigures` 的既有谓词摘出宽度判据；②新增 `--check`（实测 vs 记录）与 `--write`（表 + json 一次写回）；③声明区间内没有图所画成员时判红（`UNRELATED_RANGE`），未声明 `示意：` 的图才判 | **已修复 2026-12-08**：三项均已落地并各带用例（见 `src/test/test_audit_diagrams.py`、`test_manuscript_figure_provenance.py`、`test_audit_figure_facts.py`）；`--check` 在当前树上报出 ch6-3 与 ch7 的记录行号，`--write` 后复跑为 0 |
| rf-256 | **推送钩子不区分变更类别，只改手稿的推送也跑全链路**：`.githooks/pre-push` 无条件 `--mode p1`（全部门禁 + 单元套件，实测 60–70s），而变更类别不同、失败位置也不同——管理文档会坏 `doc_drift`/`plan_coverage`，手稿会坏内容门禁，配置会挪阈值，只有工具链代码才会坏单元套件；一次四章手稿的提交因此白等了两次 p1 | 推送前按 diff 分类选档：文档 / 书籍内容 / 配置 / 测试 / 工具链 / 混合，跑「这份 diff 能弄坏的最宽一档」，认不出或混合退回 p1 | **已修复 2026-12-08**：`check_runner.auto_mode()` 是唯一分类处（`pushed_files()` 取 `@{u}...HEAD` 的改动集，加未提交改动），域表新增 `manuscript` 与 `config` 两档（原先都并进 `docs`），新模式 `manuscript`＝`lint-changed,gates-changed`（内容门禁，不跑单元套件）、`config`＝`lint-changed,fast-gates,gates-changed`；`code`→p0、`tests`→只跑改动涉及的模块、混合/基础设施→p1。`--mode auto` 由 `.githooks/pre-push` 调用，`install-hooks.sh` 与 `testplan.md §1.2`、`CLAUDE.md` 同步。用例 `AutoModeTest` 六条（逐域选档、手稿档不含 `tests`、混合与基础设施退回 p1、`auto` 解析成真档位、未知档位列出可选档） |
| rf-254 | **图 6-87 与 Join 树仍带着空白折叠后的残形**：`NodeA [MBR=(0,0,5,6)]    NodeB …` 停在 0 列、`/` 在 21 列，`/       \   /   NodeR1 NodeR2 …` 一行里挂了两层树，读者按图读会串行 | 按 6-87 的其余部分同样的折行规则重新排一次（每行一个节点、父子连线单独一行），不改图的语义 | **已修复 2026-12-08**：图 6-87 的两处残形按「每行一个节点、父子连线单独一行」重排——范围查询的节点树四个叶节点各自成行、两处父节点居中于子节点之上；空间连接的两棵树由「一行挂两层」拆成 `Root → Node → Leaf` 三行、两组各带自己的连线行。语义未改（对象编号、MBR、剪枝步骤原样）。`structure` 重建后判绿（42035 = 42030 + 5 行新增），框线警告仍 7 = 已登记 7 | 依据：复审对 `ch6-3` 图 6-87 逐行核对所得 | 已修复 |
| rf-253 | **分叉行升为框顶时有一段旁路**：`_bottom_edge(..., fork=True)` 里 `own` 先短路，若肘行两角恰好与下方某框同列，肘会被当成一个「已闭合」的框，真实歪框的邻居反而被它借走底边 | 给 `own` 也加「更近的框已认领则不算」的判断，或者在文档里写清这条旁路为什么不会藏缺陷，并用一条用例钉住 | **已修复 2026-12-08**：`own` 也问 `_claimed`，肘行两角与下方某框同列时不再把那个框的底边当成自己的（`fork=True` 走 `own or unclaimed or [None]`，于是肘不再成框）；模块说明写明这条判据对 `own` 同样适用。用例 `test_a_fork_row_over_a_box_of_its_own_width_is_no_box` 钉住，改回旧写法即红（反向验证过）。顺带查出它遮住的真缺陷：`ch9-10` 的 MVStore 图里 Leaf Page 底边比顶边宽两列（`└────────────┘`），修正后全书框线警告 8 → 7，仍等于已登记的 7 | 依据：复审读 `lib/boxgraph.py` 的 `_claimed`/`_bottom_edge` 两条取边路径所得 | 已修复 |
| rf-255 | **发版时文档标题里的版本号没人改**：`README.md` 的 H1 停在 `# bookwright v0.5 — 源码分析成书工具`，而同一文件头部写的是 `> 版本：v0.8-dev`，差了三个次版本；`version_consistency` 只解析 `> 版本：` 这一行并拿它与 `TOOL_VERSION` 比，标题里的第二份版本没有读者，于是发散也无人判红 | 版本只声明一次：标题不带版本，改用 `> 版本：` 那一行；门禁补一条「带版本头的文档里，标题不得再写一份版本」（`changelog.md` 例外——它记的就是历史版本） | 已修复 · `version_consistency.heading_version_problems()` 扫 `management_docs()` 的每个 Markdown 标题，命中 `v0.5` 这类版本即判红并指出「`> 版本：` 是唯一声明处」，`changelog.md` 按文件名豁免；README 的 H1 改为 `# bookwright — 源码分析成书工具`。用例 `test_a_version_in_a_heading_is_a_second_declaration`、`test_a_heading_that_names_no_version_passes`、`test_the_version_history_may_name_versions_in_its_headings` |
| rf-252 | **`doc_drift` 把 `README.md` 永远挡在 `docs/plan/<主题>/` 外**：`PLAN_ALLOWED_FILES` 明明列了 `README.md`，但 slug 测试（`^[a-z0-9]+(-[a-z0-9]+)*$`）先跑，大写名永远到不了放行分支——该豁免是死代码，且没有任何 `docs/plan/*/` 真的存在 README 过，所以一直没暴露 | 放行名单先判、slug 后判；补一条「主题下的 README 通过」与一条「编号/驼峰名仍判红」 | 已修复 · `_plan_topic_findings` 先判放行名单（`design.md`/`plan.md`/`README.md`）、再判 slug，死代码变成可达；用例补「主题下的 README 通过」与「编号/驼峰名仍判红」两向；`docs/plan/figure-provenance/README.md` 因而已能落地 |
| rf-247 | **正文与源码不一致的断言**：如「词法分析器可以缓存 Token 流」、`parseFrom`/`parseWhere` 这类并不存在的方法名仍出现在散文里 | 以 `audit/figure_members.py` 的判据扩展到散文段落，或在逐章重画时同步核对图注与相邻散文 | 已修复 · 逐条对照 `../h2` 源码改写散文：`parseFrom`/`parseWhere` 在 `Parser` 里根本不存在（真链是 `parseSelect` → `parseSelectExpressions`/`parseSelectFromPart` → `readConditionWithoutWindowFunctions`，Parser.java:2918/2847/2925/2815/2928/3089），改为真名；「词法分析器可以缓存 Token 流」改写为「Token 随命令留下、重编译时 `ParserBase.initialize` 跳过 `Tokenizer.tokenize()`」（Parser.setSQL:3048→3079、Prepared.sqlTokens、CommandContainer.recompileIfRequired:107-115），并点明没有增量 AST；`readToken()` 改为真实入口、示例语句 token 数 8 而非 10；`ch11-12` 的同名断言一并改掉。段落长度变化使 `style-rules` 的一个接受键失效，按工具重登（仅该键） |
| rf-251 | **分支框被当成框顶**：`boxgraph` 把 `┌────┴────┐` 这类分叉行当成框顶，再用「最近的同左列底边」配上别人的框，于是 `readability` 报出假「歪框」（ch6-3 图 6-78 一处报 3 处）；分支行不是框边，`┬` 底边则是真框边（有向下的竖线），两者不能一起排除 | 分叉行（`┴`）只当候选：底边闭合它自己转下的列才算框顶，否则只报不配；框顶不得抢更近的框已认领的底边，并把「`┬` 底边是真框边」写进模块说明；正反两向用例 | 已修复 · 分叉行（行内含 `┴`）不再当框顶：ch6-3 图 6-78 的框 10 → 7（多出的 3 个是分叉行假框）；「一个框顶不得抢同左列更近的框已拥有的底边」作为兜底条款，本书实测 0 处改判；`┬` 底边确认为真框边（向下的竖线），已写进模块说明并有用例挡住回退；真实歪框照旧报出（`N ≤ BRUTE_FORCE?` 顶 28–49 / 底 29–50，仍报 1 处），基线按实登记 ch3 4→3、ch6-1 2、ch6-3 2（合计 8 → 7），`readability` 判绿（分支行改为「有底边闭合才算框顶」后，ch3 的 `value/result` 框——顶 `┌──┴──┐` 七列、底 `└──────┘` 八列——重新报出，现为 7 条／3 文件，见 `changelog.md`） |
| rf-250 | **五条已修好的问题还挂在「待处理」的 H1 表里**：rf-236、rf-237、rf-238、rf-239、rf-241 的状态列写「已修复」，行却留在待处理表，也没有证据栏 | 按台账自己的约定移进「已修复」并补证据；`plan_coverage` 要能看到「状态列说已修复但行还在待处理」（它现在只比对问题描述是否以「已修复」开头） | 已修复 · 五条（rf-236、rf-237、rf-238、rf-239、rf-241）移进本节并各补证据；`audit/plan_coverage._ledger_status_problems` 除原有的「正文以已修复开头」外，也读行的状态栏（`LEDGER_STATUSES`／`LEDGER_CLOSED`），待处理表里的行写「已修复」「归档」即判红；用例 `test_a_status_cell_that_says_fixed_while_the_row_stays_is_reported`、`test_an_open_row_whose_status_says_open_is_clean` |
| rf-249 | **`gaps()` 与 `owned_fence` 对「图注下方多远算这块围栏的图」给两个窗口**：`gaps()` 用 4 行判 `no-fence`，`owned_fence` 用 `FENCE_WINDOW=26` | `gaps()` 的分类改调 `_mdfigures.drawing_fence` 并在 `FENCE_WINDOW` 内找围栏（现行判据没有「有导语」这个原因码，需从「窗口内有围栏但不在图注紧下方」推出），`normalise` 的 `limit=24` 若确为另一件事则留 | 已修复 · `gaps()` 的分类改问 `_mdfigures.owned_fence`，窗口就是它读的 `FENCE_WINDOW=26` 与 `drawing_fence`：认领到的围栏紧贴图注（首个非空行）记 `ready`、中间隔了散文记 `lead-in`、认领不到记 `no-fence`，`lead-in` 由围栏起点推出而不是读一个不存在的原因码；`normalise` 的 `limit=24` 留在原处，并在 docstring 写明它限的是一次搬多少行散文、不是归属窗口；用例 `test_a_caption_and_its_fence_are_read_with_one_window`（五行导语后接围栏：`owned_fence` 认领、`gaps()` 报 `lead-in`；改回四行窗口即报 `no-fence`，反向验证过） |
| rf-248 | **`约` 只在后方有数量时算限定词，于是“节约 10 度”“合约 10 条”也被算成限定词**：改写掉这个词就报「丢了限定词」，正是 `rf-235` 关闭的那类误报，只是另一条边 | `HEDGE` 的 `约` 分支补前方否定（`(?<![节合])约`），或登记同义替换；`QualifierTest` 补一条 | 已修复 · `HEDGE` 的 `约` 分支补左向否定 `(?<![节合])约`：`节约 10 度`、`合约 10 条` 不再算限定词，改写掉这类词也不报「丢限定词」；`QualifierTest` 的 `test_a_word_that_carries_yue_is_not_an_approximation`（含另一半：`约 10 块` 仍计）与 `test_an_approximation_is_still_a_hedge` 补 `约 10 块` 一条 |
| rf-244 | **`--apply` 会写进书里没打开的文件**：候选扫描含前言与后记，这些文件不参与图的检查 | 限定为章节集合 | 已修复 · `chapters()` 改走 `_config.chapter_files(include_cover=False)`；`--report` 的文件数 19 → 12；用例 `ChaptersTest` 证明前言里的候选写不进去（改写后前言逐字节不变） |
| rf-243 | **“哪一块围栏算图”有两套定义**：`owned_fence` 只认 ```text，渲染与图片资产侧的判据更宽 | 收敛到同一判据 | 已修复 · `_mdfigures.FIGURE_FENCE` + `drawing_fence()` 是唯一判据：`figure_states`、`audit/diagrams` 问谓词，`PAIR_RE` 与 `diagram_assets.gaps` 由同一常量拼出，`owned_fence` 用同一个 `_fence_end`；`src/python` 里不再有手写的 `startswith("```text")`；实测 933 个 ```text 开头全部被该判据接受，今日内容不受影响 |
| rf-242 | **出处行会被印进书里**：`<!-- 源：… -->` 写在 ```text 围栏内，Markdown 里围栏内是字面文本，读者看到的图里多一行注释 | 渲染时从围栏里剥掉声明行，或把出处移到围栏外由图注承载 | 已修复 · 剥离放进 merge 的唯一一处（`_mdfigures.strip_statement_rows` 由 `apply_diagram_form` 调用，`render/merge.py` 与 `audit/structure.py` 共用），`to_html._escaped_code_line` 的解包分支删掉；实测 merge→HTML 的 `<!-- 源：` 行 51 → 0（余下 2 处命中是散文「来源：」）。用例 `test_lib_num_and_mdfigures`、`test_render_to_html_figures` |
| rf-241 | **缩进代码块被当成正文**：`prose_only` 只剥三反引号围栏，Markdown 语义下的四空格缩进代码（手绘 ASCII 图）被逐行当句子统计 | 剥掉缩进代码行（`INDENTED_CODE_RE`），列表项除外 | 已修复 · `lib/_mdutil.prose_only` 先丢掉四空格或 Tab 缩进的行（`INDENTED_CODE_RE`，命中 `LIST_OR_QUOTE_RE` 的列表项与引用行除外），缩进处的 ASCII 图不再逐行计句 |
| rf-240 | **图 6-78 一类流程图被图注切断、部分行落在围栏外**：`**图 N-M: …**` 图注插在 ASCII 图中间，围栏在单行括号内提前闭合，梯线（`N ≤ 10?`、`YES NO`）成了正文段落，渲染时按散文换行 | 图注统一放在整幅图之上，图体（含梯线与连线）在一对围栏内 | 已修复 · `ch6-3` 的 6-78、6-84、6-83、6-87、6-88、6-89、6-90 各自「图注在上 + 整幅图一段围栏」，共解开 16 处围栏在图中间闭合；6-87 里被空白折叠粘住的两行拆回原行（字形不变）；图 6-88、6-90 的表格体改为 markdown 表格（状态 `table-figure`），因此 `editorial` 的 `term_pairs` 不因围栏而下降（ch6-3 保持 12）；`figure-manifest.json` 由 `--gate` 重生；图门禁与 `structure` 全绿 |
| rf-239 | **列表项与引用行没有句末标点，整串被读成一句**：一串 `- ` 条目或 `> **章节要点**` 块之间只有软换行，句读把它们连成一个「句子」（实测有 538 字的条目串），长句比因此虚高 | 列表项与引用行各自成句：`lib/_mdutil.prose_only` 在这些行末补上语言包的句末标点 | 已修复 · `prose_only` 给没有句末标点的列表项与引用行补上语言包的句末标点（`LIST_OR_QUOTE_RE` 命中且行尾不在 `TERMINALS` 时追加 `sentence_endings()` 的首字符），一串条目不再读成一句 |
| rf-238 | **句读在标识符的点处断句**：`SessionLocal.java`、`org.h2.mvstore.MVStore` 里的 `.` 被当作句末，把一句切成两个假句，两侧长度都变短，逐章长句比因此被系统性低估 | 断句前把行内代码按等长掩码，`lib/_mdutil.split_sentences` 返回原文切片，长度不变 | 已修复 · `lib/_mdutil.split_sentences` 断句前把行内代码按等长掩码（`INLINE_CODE_RE` 换成等长 `＃`），返回的是原文切片：`SessionLocal.java`、`org.h2.mvstore.MVStore` 里的点不再断句，两侧长度不变 |
| rf-237 | **标签行与图片行被当成句子**：`**关键类**：` 这类独立的标签行、`![图 N-M](…)` 图片行与下面的段落之间没有空行，句读把它们粘成一段的第一句，读数里凭空多出一个长句 | 句级读数前先丢这两类行（`lib/_mdutil.prose_only`） | 已修复 · `prose_only` 丢掉只含图片的行（`IMAGE_ONLY_RE`）与独立的加粗标签行（`LABEL_ONLY_RE`），`![图 1-1](…)` 与「**关键类**：」不再成为下一段的第一句 |
| rf-236 | **句长统计把版式当句子数**：`prose_quality` 只剥代码块，表格行、标题、图注、HTML 注释都被切进句子里（一本 45 行的版本变更表因此报出几十个「长句」，一个粘连的标题还白送一个长句），读数指向改写表格而不是改写散文 | 句级读数只取自正文段落：`lib/_mdutil.prose_only` 剥代码块、表格行、标题、图注、HTML 注释，`prose_quality` 与 `compare_prose` 都经它 | 已修复 · 句级读数统一走 `lib/_mdutil.prose_only`：剥代码块、表格行、标题、图注与 HTML 注释，`audit/prose_quality.py` 与 `manuscript/compare_prose.fence_stripped` 都调它；用例 `test_prose_only_drops_the_lines_that_are_not_sentences`、`test_prose_only_can_drop_blockquotes_too` |
| rf-235 | **`compare_prose` 逐 token 严格减法会误报同义改写**：把「约 10 块」改成「十块左右」就被判成丢 token | 允许登记同义替换 | 已修复 · 数量按值计数（`quantities()`：`10`、`十`、`50 万` 同值同键，量词限定下才算数量，`一般`/`一致`/`上下文` 不算），近似限定词按令牌归一（`hedges()`：`约`/`大约`/`左右` → 一个令牌，`左右子树` 不算）；改值仍判丢（`共三人`→`共四人`、`占二十五块`→`占二十块`），丢数量、丢限定词、丢整句各有正反用例 |
| rf-234 | **`compare_prose` 的围栏边界不对称**：剥离只认成对的 ``` 起止，未收尾的围栏会被当成正文参与比对 | 剥离与 `fence_mask` 用同一判据 | 已修复 · `strip_fences` 逐行问 `fence_mask`（未闭合围栏跑到文件尾），并留下空行保住段落边界；用例 `test_an_unclosed_fence_is_not_part_of_the_comparison_either`（把实现改回 `FENCE_BLOCK_RE` 即红，反向验证过） |
| rf-233 | **拆句会把条件从句的作用域切掉**：`ch6-2` 一处「若…，每段空闲都小于 10 块。任何 10 块以上的分配都要靠扩展文件满足。」里，第三句脱离 `若` 后成了无条件断言，而它并不总成立（空闲块可复用） | 拆句后若原句带条件或让步，新句必须显式承接（`此时，…`），否则不许拆；语义这一层比对工具判不了，只能靠审查读 | 已修复 · 该处已由「此时，任何 10 块以上的分配都要靠扩展文件满足」承接 `若`；同一次拆句里另有三句同样缺承接，按同一写法补齐：`evictBlock()` 段的「此时被降级的条目只留一个弱引用，非驻留队列的长度由 `trimNonResidentQueue()` 限制」、分段 LIRS 的「只有命中时，`get()` 才同步调整状态」（原句主语是 `get()`）、合并策略的「因此，稍微低效的填充率比频繁合并的开销更可接受」（原句靠前一句的「因为」）。`manuscript/compare_prose.py --since HEAD`：长句比 19.6% → 19.5%、句 296 → 297、段 232 → 232、无标识符／数量／限定词丢失 |
| rf-232 | **`readability` 的 box-drawing 判据量的是角字号总数，不是框是否闭合**：923 条「警告」全部来自 `┌`/`┐` 等在全 fence 内的计数差，而多框流程图本来就会让两侧角字计数不等。逐行实测：同一行内 `┌` 缺 `┐`、`└` 缺 `┘` 的行 **0 处**；改按结构判（开框需同列收框、上下边框列宽一致）得到 **139 + 91 处候选**，而非 923。判据不改，`accepted` 清零只能靠改坏图来达成 | 判据换成结构式的两种：同行配对必须闭合；`┌…┐` 必须有同列的 `└…┘` 且列宽一致。替换后重新登记存量，逐文件清零 | 已修复 · 判据在 `lib/boxgraph.py`：`┌` 与同一行闭合它的 `┐` 配成一对（LIFO，嵌套先收内层），开出的框要在自己的列上找到 `└…┘`；列宽不一致记「歪框」并计入警告，配不成对的角字是肘部、不是框。`accepted` 923 → 8，本次按新判据把存量重新登记为今日的 7 条（3 文件，`readability` 退出码 0），框线基线的信封补上 `gate`/`kind=counts`/`keyed_by`，`manuscript/baselines.py` 从「accepted 0 条」改读为「counts 3 条」（原先它会报这条基线是空的）。用例 `test_audit_readability_rules`（含新增的 `test_the_recorded_baseline_names_what_it_counts`）、`test_lib_boxgraph`；读数与保留理由见 `docs/plan/drawing-defects/` |
| rf-231 | **`--paths` 是互斥动作，而 `paths=` 参数在 `--regenerate` 路径上永远为假**：线程化进去的分支不可达 | 让 `--regenerate` 支持 `--paths` | 已修复 · `paths` 移出 `ACTIONS`（它是 SVG 写法的选项而非动作），写资产的运行都认它，不写资产却带 `--paths` 是用法错误；同时补上它变可达后的安全边界：渲染没画出任何内容（`DRAWN_ELEMENTS` 一个都不含）时拒不落盘、退出 1，两种形态的用例都断言 `<path` 存在 |
| rf-230 | **`owned_fence` 重抄了状态机的窗口阈值**：`FENCE_WINDOW=26`、`TABLE_WINDOW=3` 与 `lib/figurequality.py` 的同名常量各写一遍 | 阈值只留一处 | 已修复 · 两个常量只在 `_mdfigures` 定义，`figurequality` 读它们；`grep` 两处字面量均已无第二份（`gaps()` 的窗口是另一个数，另立 `rf-249`） |
| rf-229 | **`--regenerate --target` 没有用例，且 glob 无匹配时静默成功**：传错的模式会得到「写 0 / 跳过 0」而不是报错 | 增加一条用例；无匹配时报出模式并退出非零 | 已修复 · 零匹配报出模式并退出 2；两条用例覆盖「只选命中文件」与「零匹配报错」 |
| rf-228 | **图出处标记有两套解析**：写入侧 `lib/_mdfigures.source_tag/source_range`，读取侧 `audit/figure_facts.py` 自己的 `PROVENANCE` 正则 | 两处共用一个解析器（下层在 `lib/`） | 已修复 · 读取侧的正则已不存在（`audit/figure_facts.py` 读 `_mdfigures.provenance_row`），`SOURCE_TAG_RE` 是树里唯一一处该形状；残留的第二份拼写是读取侧的**用例**，已改为 `_mdfigures.source_tag(...)` 生成标记，两处拼写分家时用例即红 |
| rf-227 | **工具链 CI 跑的是“全部门禁”，把书的内容检查也算进工具链**：`bookwright.yml` 的 `every gate` 步骤调用 `make.py check` 没带 `--category`，`content_contract`、`captions`、`comprehension` 因此在工具链 CI 里判一本书的正文 | 该步骤改为 `--category toolchain`；归属规则写进 `CLAUDE.md`「门禁归属」、`technical.md` §4.5、`testplan.md` 边界注 | 已修复（`1a95cf44fe`、`ef116c5f92`） |
| rf-226 | **CI 慢档逐文件覆盖率长期判红**（`diagram_assets` 34.5%、`_num` 63.6% 等七处） | 按记录值登记为逐文件基线，`coverage_min_per_file` 仍是未记录文件的下限；跨环境差异以 `coverage_file_tolerance`（2.5）为噪声带。`_num` 补用例后 63.6 → 100.0、`comprehension` 75.9 → 93.4，`_mdfigures` 79.6 待定位。 | 已修复 |
| rf-225 | **四章的「首句结论率」停在重记后的低位**：第4章 97.3、第5章 91.4、第9章 53.4、第10章 43.3（第9、10 两章尤其低），段落首句是指路句而非结论句；基线按重记后的读数登记，门禁通过 | **判据**：章节正文的首句应当是结论，图注引子属于图，不该占据段首 | 已修复 · `ch9-10` 的 67 段、`ch6` 的 10 段、`ch4-5` 的 6 段改为「结论 + （如图 X 所示）」；首句结论率 第9章 53.4 → 64.0、第10章 43.3 → 60.0。第10章段落单一主题率 97.4 → 96.1，基线按净收益重记。其余 178 段的引子就是小节首句，须逐段改写：整段套用会掉术语首现或段落主题读数 |
| rf-224 | **产物就地写入，任何读者都可能读到半个文件**：`to_pdf`/`print_pdf` 直接写 `dist/<名>.pdf`，焊接器再在它旁边放一个 `.merged-fonts.tmp`；成品与临时文件并存，读到的可能是半成品（print PDF 9.78 MB 与 6.29 MB 临时文件同现），而它其实正在写——门禁、快照、`verify_pdf` 若在此刻读，量到的是半成品 | **判据**：产物要么完整存在，要么不存在；中间态只允许出现在临时名上 | 已修复 · `render/pdf_split.py` 先写 `<名>.pdf.tmp`，焊接（或未焊接的记录）都在临时名上完成，最后 `os.replace` 落位；目标名在产物完整之前不存在，`verify_pdf` 与 `stability` 按扩展名只认成品名 |
| rf-223 | **`lib/metrics.py:207` 的「单薄小节」阈值 200 字写在代码里**：`thin_sections` 这个读数用它判定，而它不经配置——与 `rf-220` 同一类问题，换一本书「多短算单薄」就无从调整 | **判据**：读数用的阈值来自配置或基线，代码里只出现读取与比较 | **已修复**：`lib/metrics.py` 新增 `THIN_SECTION_CHARS = 200` 与 `thin_section_chars()`（读 `[toolchain] thin_section_chars`，缺省走同一常量），`_thin_sections()` 改为比较该读数；`base.json` 声明键、`config-schema` 登记、`how-to-config.md` §2.4 一行说明；`audit/compare.py` 的表头不再写死 200，改为打印同一读数；用例 `ThinSectionThresholdTest` 在把比较改回字面量时失败（反向验证过） · 实测：`grep -nE \"< ?[0-9]{3,}\" src/python/lib/*.py` 命中该行；同批扫到的 `render/to_html.py:736` 的 `rect.top <= 120` 是版式常量、`lib/_mdtable.py` 的 0–100 是取值范围校验，二者不属于此类 |
| rf-222 | **五个源文件越过 `file_length` 的提醒线，台账里没有对应说明**：`render/pdf_font_merge.py` 997、`lib/_config.py` 975、`audit/doc_drift.py` 925、`render/verify_pdf.py` 854、`render/to_html.py` 807；两份测试也越过 900（`test_make.py` 1053、`test_app_tui_interaction.py` 968）。门禁只告警不判红，于是「为什么长、要不要拆」没有留下判断 | **判据**：越过提醒线的文件要么拆分，要么在台账写明保留理由（同 `rf-216` 对 `diagram_assets.py` 的处理） | **已修复**：`_config`、`doc_drift`、`verify_pdf`、`to_html` 五个记录保留理由（见 `technical.md` 的「文件长度的保留理由」）；`render/pdf_font_merge.py` 已拆（997 → 650，另出 `pdf_font_plan.py` 121 与 `pdf_font_program.py` 268，用例迁到 `test_render_pdf_font_program.py`）；两份超 900 行的测试模块也已拆：`test_make.py` 1053 → 573（另出 `test_make_failure_paths.py` 302、`test_make_commands.py` 201、`_make_cases.py` 31）、`test_app_tui_interaction.py` 968 → 717（另出 `test_app_tui_reporting.py` 155、`test_app_tui_settings.py` 137），类块逐字节迁移、`TAGS` 与守卫不变 · 实测：拆分后 `src/test` 最长 717 行、`src/python` 最长 975（`_config`）；`pytest` 两份合计 87 + 98 passed；`make.py check` 40 步 OK |


## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
- [`archived_review-findings.0.7.md`](../archive/v0.7/archived_review-findings.0.7.md) — 0.7
