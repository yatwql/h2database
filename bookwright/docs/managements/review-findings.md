# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 319`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-296，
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
