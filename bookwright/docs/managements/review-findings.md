# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 274`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-273，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有
一部分落地，余下仍开放）、`已修复`（当前版本，发布时整节归档）、`归档`（`docs/archive/`
下的历史台账）。不写「已解决」「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。
`进行中` 有义务：状态栏各用一句说清**已落地的是什么**与**仍开的是什么**，两句缺一句就等于没标状态。

---

## 处理顺序

同一时刻只有一个写者，在办项按下面的顺序推进；每项后面是它的进入条件，条件未满足就停在原地，
不在两件互相依赖的事之间反复横跳。

1. `rf-245`（`rf-246`、`rf-263` 已核销，不再等）——余下 62 张「画错 API」按源重画、
   9 张待判逐章分批；名字层面的读数已由宽判据（`figure_members --wide`，棘轮在
   `baselines/figure-wide.json`）接住，本项只剩画本身。

不在上表的事项（`plan-*`）由 `plan.md` 排期；两套编号不互相排队。

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档；在办为空时三张
分档表都是空的。

现在在办 7 项：H1 3 项（**rf-245**、**rf-268**、**rf-269**）、
H2 4 项（**rf-193**、**rf-186** 卡在外部条件：一台 Windows runner、本机的 java 运行时；
**rf-271**、**rf-273** 待开工）。
H3 空（没有兼容残留）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-245 | **图里点名的标识符在源码树里不存在**：`appendix-a` 18 张图里 12 张无法给出可信出处，其中 `acquireFileLock`、`collectDirtyPages`、`setRootReference`、`visibleCols` 全树没有，`IndexCond` 真名是 `IndexCondition`，示例字节布局是编的；全书放宽到「围栏内任意驼峰词」有 125 张点名了不存在的标识符 | 余下两项：62 张「画错 API」逐章按源重画，9 张「待判」读够源码后定性或改 `示意：`。分类表在 `docs/plan/figure-provenance/README.md`，改一张划掉一行；名字层面的回归由 `rf-263` 的宽判据接住，不再靠人工扫 | 依据：`docs/plan/figure-provenance/README.md` 的四类张数与逐章表（58／62／9／4），`audit/figure_members.py` 现行窄判据 0 张 | 进行中：已落地的是图库分类、`appendix-a` 12 张逐张定性、6-83／6-87 补 `示意：` 行、7-44 与 7-45 重画；仍开放的是 62 张画错 API 的重画与 9 张待判的定性 |


| rf-268 | **框墙列错位判不出来：一行的墙挪了一列，其余判据全绿**：把 `JdbcPreparedStmt` 改成真实名 `JdbcPreparedStatement` 后，那行内侧宽了一列、右墙压到相邻单元格的位置，而整行显示宽度不变——`audit/diagrams.py` 只看行宽与框线混用、`readability` 只看框是否闭合，两者都判不到「同一个框的墙不在同一列」。后果是重画类内容改动无法靠门禁自证 | 在 `lib/boxgraph.py` 补一条列对齐读数：以顶边的显示列为准，比框体各行首尾墙的列；接进 `readability` 作为读数（先只报数，不进失败判定），实测存量后再决定是否按文件棘轮。初版实现（凡首尾墙不在框列即报）在本树上误报 9k 行：兄弟框、连接行、树形图都不是「一个框的体」，需要按框的从属关系判——这一条尚未落地，`rf-245` 的重画在它可用之前不改手稿 | 依据：`rf-245` 的 ch1-2 批次改坏图 1-3 的一行，`diagrams`／`readability`／`content_contract` 全部 exit 0；初版判据在同树上报 9153 行、肉眼抽查多为兄弟框行 | 待处理 |

| rf-269 | **交付的排版与已接受记录不符，推送被挡住**：TUI 全量重生成后 PDF 正文 **12.0→11.1 pt**（−7.5%）、行距比 **1.375→1.559**（+13%）、行/页 **58→66**，页数 841→842。原因已定位：不是字体栈、不是 `@page` 缩放、也不是 `metrics` 采样——**第3章那一 parts 被 Chromium 的 fit-to-width 整体缩小了 7.4%**，其余 11 个 parts 逐页缩放两份 PDF 完全相同。第3章新增的 6 列「源类型 \ 目标类型」表没有 `<colgroup>`，`table-layout:auto` 的最小内容宽度超出 680.315px 版面，Chromium 于是把整个 parts（56 页）等比缩到 0.926，正文字号随之 12.0→11.1，行距比与行/页是同一因的派生量 | 排版取舍待定，两条都不该在没定之前动手。**(1) 生成侧（治本）**：`style.json [quality]` 没有 `table_fixed_from_cols`，`_mdtable.table_knobs()` 的默认 0 让 `colgroup()` 永远返回空串——全书 144 张表 0 个 `<colgroup>`，一律 auto 布局，宽表的最小内容宽度可以越过版面；把该旋钮设成 5（`to_html` 注释里「5 列就是该挤的地方」的口径）后宽表拿到 `table-layout:fixed` + `overflow-wrap:anywhere`，任何 parts 都不再溢出，也就不会被整体缩小。代价：≥5 列表格全部重排，需整本重建 + 逐章目视复核。**(2) 渲染侧（止血）**：`pdf_split.render_parts` 每个 chapter 一次 `page.pdf`，溢出时缩放是静默的；渲染完读一次该 parts 的页级缩放（内容流首个 `cm` 或正文实际 pt）写进构建报告，异常值进 `stability`／`pdf_invariants` 的读数——这一条不改排版，只让缩放可见。**基线不要重记**：11.1 pt 是真实缺陷（同一本书里 56 页比其余部分小 7.4%），不是新的可接受形状；`metrics`／`pdf_layout` 无需改，它如实报出了这个缩放 | 依据：逐页读内容流首个 `cm`——两份 PDF 的 parts 缩放除第3章外逐项相同（3.125／2.4124／2.4377／2.0833／2.4903／2.4233／2.4686／2.7479），只有第3章 3.116→2.8937（×0.9287，页 86-145→86-141）；0.75 即 1:1（16px×0.75=12.0 pt），0.6945 给 11.1 pt；26px 行距 ×0.75=19.5 pt、×0.6945=18.06 pt，池化中位 16.5→17.3 配字号 12.0→11.1 正是 1.375→1.559，`lines 58→66` 由 80 页样本里第3章的 35 页承重。第3章最宽元素同一把尺量得 642.8→692.2（比值 1.077），就是那张新增的 6 列表；CJK 字体集、交付 HTML 的 `<style>`、MediaBox 两份一致 | 待处理（原因已定位，等排版取舍） |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-193 | **xdist 在 Windows runner 上死锁，原因未定**：`check.ps1 p0`（含三千余条单元用例）在 `windows-latest` 上并行跑，打完第一行日志后 30 分钟零输出、被 `timeout-minutes` 取消；串行执行同一套用例可通过 | 调查计划（需要一台 Windows）：先量串行全套在该 runner 上的真实耗时，再以 `-n 2` 跑一层用例子集并开 `-v --timeout` 定位停在哪个用例；重点怀疑**嵌套进程池**——`lib/pdf_pages.py` 在 xdist worker 里再开 `ProcessPoolExecutor`，而 Windows 只有 spawn，worker 内部的池会重新导入主模块，`lib/_proc.py` 的 `start_new_session` 与 `os.killpg` 又都是 POSIX-only。候选修法已落地：`lib/_parallel.page_workers()` 在 `PYTEST_XDIST_WORKER` 存在时直接返回 1，分片进程内部不再派生进程池；待验的是 Windows 上 `-n 2` 跑完整套不再挂起 | `check.ps1 p0` 在 `windows-latest` 上的日志；`page_workers()` 的现有用例（`test_lib_pdf_pages` 的 `XdistWorkerTest` 两条）仍绿 | **待处理** |
| rf-186 | **EPUB 阅读侧判据从未执行**：`deliver` 之后没有 `dist/epubcheck.json`，`logs/bookwright.log` 里连 `[skip]` 行都没有，而 `testplan` 把这条读数记为 P1 | CI 一侧已装：`.github/workflows/bookwright.yml` 的 slow job 增加「install epubcheck」步骤（取 5.1.0 的 zip、解到临时目录、把 `EPUBCHECK_JAR` 写进 `GITHUB_ENV`），该 job 的交付会真的跑一次阅读侧校验。本机仍缺 jar：`scripts/bootstrap.sh --with-epubcheck` 卡在下载（外网受限），且无 java 运行时、无 sudo 可装，所以本机的验收条件不变——装上后 `deliver` 产出该摘要并打印「已校验」，破坏 `toc.ncx` 的 `playOrder` 判红 | `deliver` 后无 `dist/epubcheck.json`；CI 侧步骤见工作流，本机缺 java 运行时 | **待处理** |


| rf-271 | **读者侧三处短板没有门禁**：附录 A 的摘录解释率 0%、前置知识点名率 0%，第 12 章摘录解释率 0%——三处都是「代码摘录贴上去但没说它在做什么」，而 `comprehension` 只对首句结论率等指标设下限，摘录解释率仅报数 | 先给这三处的每段摘录补一句「这段在做什么、对应哪个成员」；再把摘录解释率按章设下限（附录可另设档），否则同类缺口会随新摘录继续出现 | 依据：`audit/comprehension.py` 的逐章读数（附录 A 摘录解释率 0%、第 12 章 0%）与该门禁的下限清单 | 待处理 |

| rf-273 | **`table_fixed_from_cols` 是死配置：全书 144 张表一个 `colgroup` 都没有**：`lib/_mdtable.colgroup()` 只在 `style.json [quality] table_fixed_from_cols > 0` 时才给表算列宽，该键从未声明，`table_knobs()` 取 0，于是所有表都是 `table-layout:auto`，宽表可以溢出印刷列——这正是 `pdf_split` 注释里说拆分要消除的「隐藏缩放」，结果换了一张表就回来了 | 要么在 `style.json` 声明该键并给`_mdtable` 补用例（列宽按最宽单元格加权、夹在 `style.json` 的区间内），要么删掉这条永不生效的分支并让宽表判红；两条路都要让「表宽是否溢出印刷列」成为一次可查的读数，而不是靠产物被整体缩放来发现 | 依据：当前 HTML 144 表 0 个 `colgroup`（12-08 归档同样 0）；`lib/_mdtable.table_knobs()` 与 `colgroup()` 的分支条件 | 待处理 |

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
| `src/python/manuscript/diagram_assets.py` 884 行 | 占比 80%，三类动作挤在一处：围栏定位与锚回（`owned_fence`/`gaps`/`normalise`）、SVG 与 ascii 两种写法的装配（`write_asset`/`render_*`）、CLI 与批处理编排。剩余方向是把「动作分发与批处理」留在原文件、把「写 asset 的两种形态」拆出去；`DRAWN_ELEMENTS` 的空图判据与两种形态一起走 |
| `src/python/ingest/chapter_body.py` 775 行 | 占比 78%，由 `ingest/chapters.py` 拆分而来：正文的九组小节、习题与术语块、`render_chapter` 都在这里，驱动那半（生成哪些章、何时重写、报告什么）留在原文件。剩余方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线：句式规则已按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定已上提到 `lib/_mdutil`（`fence_mask()`），剩余方向是句切分 |
| `src/python/lib/_config.py` 986 行 | 占比 99%，**余量只有 14 行，不得整文件重排**：一次格式化就能越过上限。版本与最后改动日期已抽到 `lib/_book_versions.py`（`BookVersions` 由 `Config` 继承，门面与模块属性转发不变），剩余方向是「书目发现／配置加载」与「路径与策略」两段。拆分时的三处内部依赖：`_IMPORT_ROOT` 由发现逻辑算出、`ConfigError` 被两侧共用、`candidate_books()` 反过来用 `Config`——先把前两者下沉到新模块、`candidate_books` 留在门面，才能避开循环导入 |

## 已修复

| # | 问题 | 修复方向 | 证据 |
| rf-272 | **ASCII 形态下 59 个图片资产与围栏不一致**：`diagram_assets.py --check` 报 59 处 stale（基线接受 112，故不判红），当前 `diagram_form=ascii` 时这些资产不参与渲染，但一旦切到 `image` 形态，59 处会同时可见 | 切形态之前先 `--regenerate` 清零；在那之前把这条读数写进切换清单，免得把「形态切换」与「资产过期」两件事混成一次排障 | 依据：`diagram_assets.py --check` 59 处、`baselines/figure-assets.json` 接受 112；`base.json [toolchain].diagram_form = ascii` | 已修复：`diagram_assets.py --regenerate --form svg` 重渲 59 个 stale 资产，`--check` 归零（323 个带资产、181 个只有 ASCII）；切 image 形态的前提已满足 |
| rf-270 | **8 处图簇没有桥接句**：连续多张图前应有一句点名所有图的叙述，`audit/figure_clusters.py --needs-bridge` 列出 19 处图簇里的 8 处缺句，而该读数只进报告、不进任何档位，缺了也不会被判红 | 给这 8 处各补一句桥接（点名全部图号），并把 `--needs-bridge` 的空清单写进内容档位；图簇是读者的导航线索，一句桥接比多画一张图更能减少跳读 | 依据：`figure_clusters --needs-bridge` 的 8 处（如 5-42…5-45、7-61…7-63、9-28…9-30），`testplan.md` 该行只要求「前置一句」而无判据接线 | 已修复：8 处图簇各补一句桥接（点名图号、只认 `如图 X-M 所示` 形式），`figure_clusters.py` 增 `--gate`（待桥接非零即退 1），`make.py` 的 `figure_clusters` 步骤改用 `--needs-bridge --gate`；`--needs-bridge` 读数 19 簇全部已桥接 |
| rf-267 | **追踪编号出现在工具链源码里**：`src/python` 的 docstring 有 14 处 `rf-N`／`plan-N`（`manuscript/diagram_assets.py`、`render/pdf_split.py`、`render/verify_pdf.py`、`audit/perf_baseline.py`、`audit/stability.py`、`audit/doc_drift.py`、`audit/crossrefs.py`、`lib/svgfigures.py`、`lib/figurequality.py`、`lib/_mdfigures.py`），而 `CLAUDE.md` 规定编号只属于两份台账；`audit/traces.py` 没有这条模式，所以一直绿着 | 给 `traces.py` 加一条 `rf-\d+|plan-\d+` 判据（`docs/managements/` 的两份台账与归档豁免），再把 14 处改成描述当前状态的句子——先有判据再有清理，否则同一类注释会再长回来 | 依据：`grep -rn 'rf-[0-9]\|plan-[0-9]' src/python` 14 处，`traces.py` 全绿 | 已修复：`traces.py` 的注释读数改用 tokenizer + AST docstring（原先只认以 `#`／`*` 开头或含引号的行，docstring 正文整块漏读），14 处编号注释改写为描述当前状态的句子；`--kind code` 归零 |
| --- | --- | --- | --- |
| rf-263 | **图里被框宽切断的名字，只有人工判据能看见**：`ValueInt`、`ColverResolver`、`TableFiltr`、`Colle`、`Isolat` 这类是盒子比名字窄、把标识符切掉半截，读者看到一个源码里不存在的名字；`audit/figure_members.py` 的正式判据只认「调用／成员／长反引号」三种形状，切半截的名字三种都不算，门禁一直绿着。本书当前宽判据（围栏里任一驼峰词不在树中）55 张图 113 个名字，其中 16 个是真错、10 张需重画，都是靠人工扫出来的 | 把宽判据做成门禁：`figure_members --wide` 判「围栏里任一驼峰词不在树中」，配 `baselines/figure-wide.json` 棘轮（只许降）；并对「盒宽切断」单独报一类（同一行里前缀在树中存在、整词不存在），生成侧写图时按整词宽度定盒宽 | 依据：rf-245 收口时逐名核对，`ValueInteger`/`ColumnResolver`/`TableFilter` 与 `ValueInt`/`ColverResolver`/`TableFiltr` 成对出现 · 已修复：宽判据落地为门禁。`lib/_mdfigures.wide_names`（`HUMPED_RE`：带内大写的词，反引号与否都算；全大写的词是图的用词，不是名字）与它唯一的读者一起存在；`audit/figure_members.py --wide` 出每章读数与逐图行，并把树里没有的名字分成两类——树中有标识符以它开头（≥5 字、大小写敏感）的记 `truncated`，其余记 `absent`，`--json` 里两列分开；前缀读数（`figure_members.prefix_cuts`）补上驼峰形状看不见的那一类残片——凡 ≥5 字符、树不拼写、恰是树里某个标识符开头、且紧贴框墙的词都读作 `truncated`，与驼峰词取并集后再分类。`baselines/figure-wide.json` 按每文件 `{wide, truncated}` 棘轮，两项都只许降；`--wide --gate` 任一上涨即判红，`--wide --update-baseline` 写回（`_baseline.save_at`，`gate=figure_wide`、`kind=counts`、`keyed_by=manuscript-path`），已登记为内容门禁的 `figure_wide` 步骤，`manuscript/baselines.py` 认领该文件。实测量：504 张图 16 个名字、其中被盒宽切断 7 个（ch4-5 5/2、ch6-3 2/1、ch7 3/0、ch8 5/3、ch9-10 1/1），存量全部入账。前缀读数把「贴着框墙的残片」也读进来，并要求紧贴框墙，`FOOTER`、`Fletcher`、`Algorithm`、`Alter`、`customer` 这类完整标签不再误记为切断——`Colle`、`Isolat` 这类没有内层大写的残片原先既不在 `wide` 也不在 `truncated` 里，现在读作 `truncated`。能见度仍有下限，写在这里免得当成判全了：残片要≥5 字符、且必须是**树里有的**标识符的开头，所以全大写常量被切断（`BRUTE_FORCE` 切出的 `BRUTE`）仍看不见——树没拼过那个名字，就无从证明它被切过。生成侧：`manuscript/repair_boxes.py` 的候选列遇到词内列改取整词边界（`_cuts_word`：取候选列之后第一个不落在任何一行名字内部的词尾），ch6-3 图 6-78 那处落在 `BRUTE_FORCE` 中间的候选列 36 不再出现，改报 43（整词边界）；那处最终没有能消掉歪框的边，一列也不写回。用例：`test_audit_figure_members.py` 的宽判据一组（宽形状、截断与不存在分家、前缀读数看见没有内层大写的残片、前缀不中不报、全大写词只在真当前缀时才报、棘轮涨红跌绿、两类各自棘轮、空树拒入基线、无树不判、示意图不判）、`test_manuscript_repair_boxes.py` 一组（词内列不作候选、切名字的边推到整词边界、所选列不在任何一行的名字内部、干净且含名字的框不动、只报拒不修的围栏照样出行并计数） |
| rf-266 | **工具链的注释里能写被分析源码树的专名，架构门禁看不见**：`book_vocabulary` 只声明书与包前缀，`check_architecture` 判的是这两类词；而「工具链不认识具体源码树」的约束同样落在注释上——本次 rf-260 的注释一句话里点了三个上游文件名与行号，门禁全绿。后果是通用工具链的说明开始只对一棵树成立，换一本书这句话就是错的 | 在 `book.toml [toolchain]` 之外补一档判据：`check_architecture` 扫 `src/python/` 的注释与 docstring，命中源码树里的文件专名（`.java`／`.py` 等后缀的字面量，取自 `[sources]` 的后缀表）即判红，只允许出现在 `sources`／`ingest` 的适配器里 | 依据：rf-260 的注释曾写「某文件:行号」三处，`check_architecture`、`doc_drift`、`traces` 全绿 · 已修复：`check_architecture` 新增 `SOURCEFILE` 判据（`source_file_problems`）：扫 `src/python` 每个文件的注释（tokenize）与 docstring（ast），命中带 `[sources].suffixes` 字面文件名的行即判红，后缀只算书在`[sources].languages` 里声明的语种（没声明语种的书一条也不禁）；`ingest/languages/` 的适配器读的就是那棵树，除外；仓库自己持有的同名文件不算（`.py` 语种的书不会把工具链模块名当成地名；自有文件按模块自身位置取 `src/`、`scripts/`、`.githooks/`，测试的样本树仍是别人的树，不在豁免内）。实测命中 28 处（`Widget.java`／`File.java`／`ClassName.java`／`A.java` 等占位名），逐条改写为不含文件名的写法（`<路径>:行` 形状），只有 `ingest/languages/` 两处保留。用例：`test_audit_check_architecture.py` 新增 `SourceFileNameTest` 六条（注释命中、docstring 命中、适配器放行、未声明后缀忽略、仓库自有文件不算、无声明语种不禁）、`ToolchainOwnFilesTest` 两条（`src/test/` 下独有的文件算自有、本仓库没有的名字照旧判红，均在夹具书上问）与 `check()` 接线一条；`testplan.md` 架构约束行与 `technical.md` C-13 同步登记 |
| rf-260 | **提案取的是「声明行的外壳」，运用于调用散落全文件的图时会得到整文件区间**：`--propose` 以「声明了最多被点名成员的那个文件」为准，区间取这些声明行的最小外壳。图里点的是若干次调用、散在整个文件里时，外壳就是整文件，而 `省略：` 行随后把几百个成员逐一列出——看似满足门禁，实则一条出处什么也没说。实测 11 条候选里 10 条被人工否掉：`FileStore.java:474-2340` 带 218 条省略（A-11 只画一次后台写）、`MVMap.java:827-1940` 带 113 条（4-31 画自旋/升级梯）、`TransactionMap.java:41-248` 带 26 条（5-19 画三段删除），另有三条落在单行注释或单行字段上（`Optimizer.java:99-99`、`Page.java:39-39`、`TransactionMap.java:573-573`） | 给候选加两道否决：一是省略数与图上点名数之比（或绝对上限）超过阈值就不算候选；二是外壳宽度超过被点名声明自身跨度的倍数就不算候选。两者都不满足时退回 `示意：`，而不是拿整文件区间交差；阈值进配置，与 `--propose` 同处，`--apply` 只接受通过的候选 | 依据：2026-12-09 逐章应用提案时的人工复核（11 条候选，保留 1 条） | 已修复：`--propose` 的两道否决（省略数／点名数比、外壳宽度／点名数比）分别判 `省略过多`、`跨度过宽`，阈值取 `base.json [toolchain]` 的 1.5 与 10，`--apply` 只写通过的候选；实测 24 个候选降到 7 个，11 条人工复核样本全部落入否决类 |
| rf-265 | **一块画没有任何图注，且它的事实是邻图的真子集**：`ch7` §7.3.3 的 `prepareLocal` 缓存决策草图（`源：SessionLocal.java:652-692`）没有图注点名，最近的是图 7-36「`prepareLocal()` 中的缓存逻辑展开为完整的决策流程」，而 7-36 的资产画的已是七步决策流（覆盖该草图的事实）| 二选一：删掉草图（事实是 7-36 的真子集，不丢信息），或给它一个新的图号并整章重编号；前者便宜、后者保住三层结构的画法 | 依据：`_mdfigures` 归属判定 + 7-36 资产逐行对照 | 已修复：草图取得图 7-33，其后整章 +1（现最大 7-80），48 图号/102 引用/38 围栏 id/36 资产随迁，ch7 stale 资产 23→0，内容门禁与 `figure_members` 全绿 |
| rf-264 | **围栏没有稳定身份，重构只能按偏移量搬**：有图注的画能以「图 7-29」被指认，没有图注的围栏（`rf-246` 里那 11 块）只能靠行号与 `<!-- ascii-fallback -->` 这类共享标记定位，而该标记在 `ch7` 有 47 处——等于没有锚点。后果是每次搬动都让其余行号作废：四格轮转的脚本连续三次锚点失败，改法只能是逐块按内容定位、每步重读校验。位置身份没有与内容身份对称的东西：`plan-52` 给图内容做了 `source_digest`（按内容认身份），围栏的位置身份则缺 `rf-246` 那种多块搬动的可重放操作 | 给每块 `text` 围栏一个稳定 id：有图注的用图号，没有图注的由生成侧写入内容寻址标记（如 `<!-- 围栏 ch7:prepareLocal-决策 -->`），搬动、合并、删除都以 id 表达；配套一条校验「重构后每块 id 恰好出现一次」，并在 `manuscript/` 加一个只做搬动的工具动词（不碰内容），使这类操作可重放、可验证，不再写一次性偏移脚本 | 依据：`ch7` 无主围栏 11 → 1 的收口过程里，四格轮转脚本三次锚点失败；`<!-- ascii-fallback -->` 在 `ch7` 计 47 处 | 已修复：`fence_ids` 步骤进内容门禁（`manuscript/fence_ids.py --check`，每块恰好一行），`test_manuscript_fence_ids.py` 15 条（写入/校验/重编同步/按 id 搬动/命令行），手稿 19 个文件全绿 |
| rf-246 | **图注与围栏配对系统性错位，并有未配图的围栏**：`ch7` 有 18 个 `text` 围栏没有图注，也有图注正下方是别人的图；门禁按「图注拥有哪块围栏」配对，配错时不报错。两个读数各数一边：18 数围栏侧（按 `_mdfigures.figure_blocks` 的归属重数是 14 个；`ch7` 共 79 条图注、89 个围栏＝75 个 `text` + 14 个 `java` 清单），`--gaps` 数图注侧（不带图片行的图注：`ch7` 22 条＝15 `ready` + 7 `no-fence`；`--gaps` 默认只列前 20 行，取数须 `limit=100000`）。三处判据与资产字节见 rf-259 | 用 `_mdfigures.owned_fence` 出一份逐章错位清单（图注下方围栏与图注内容不符、无主围栏），错位处补图注或补图——错位属于内容缺陷，不是排版偏好。`ch7` 的 14 个无主围栏已逐条读正文归类：A 类 9 个（同一成员的 `源：`／`示意：` 重画并存：L266、L737、L914、L982、L1076、L2277、L3210、L3284、L3390），B 类 5 个（图注比图低一格、名下没有别的图注可让：L213、L845、L1557、L2377、L3551）；另有 61 条图注拥有 `text` 围栏、7 条底下是 `java` 清单、11 条底下没有围栏。两条规则：A 类只能用资产**字节**定谁是谁（资产渲染哪块围栏就保留那块，删重复围栏仅在正文是保留者的严格子集时；标题措辞相同从不算证据——7-18 的资产字节等于 L1036，标题写的却是 L982 的主题），B 类只有图注不带图片行、或它的图片资产的字节正好渲染上方那块围栏时才能上移，否则给尾巴那块围栏补作者图注并同时补一句正文引用（否则 `content_contract` 的「未被引用」从 0 起涨）；图号一律交给 `lib/figurenumbers.py`，不手改。读数：`diagram_assets.py --audit` → `code-fence 47 movable 15 paired 358 short-fence 165 table-figure 8`；`--gaps` → `ready 180 · lead-in 0 · table-figure 8 · no-fence 47`。剩下的错位要么先有图号、要么重画那一张才能收口，属内容决策，与 rf-245 同一类　现状：配对判据已统一后按 1.00 标题证据重锚两处——图 7-4／7-5 两画两注互换（职责划分／分层架构各归其位，已重渲三张资产）、图 7-45／7-46／7-47 连续段整段上移，`ch7` 无主围栏 14 → 12；顺带改正三条指错图的引用（7-4→7-14、7-46→7-47、7-47→7-64）。余下：8 条 1.00 得分但目标围栏已被邻注占用（移位只是轮转）、2 条与自身 `源：` 孪生兄弟互指（收口需删一画，行重叠最高 21%，非真子集）、L213／L846／L915／L1558 停在 0.50–0.86 不足以下判、被 7-45／46／47 让出的 L2429 现无图注点名（补图注须整章重编号）、10 对紧邻图注均为两画两注错位一格。　孪生七对按「信息包含」而非行重叠重判：仅 L3211／图 7-64 一对删掉草图（其九行事实全被保留图覆盖），其余六对各有独有事实而保留——L738 独有缓存命中 `command.reuse()` 与词法→语法两段、L915 独有关键字三族分类、L983／L1077 各独有分支、L3273／L3379 独有条件表。无主围栏 12 → 11；余 L213、L738、L846、L915、L983、L1077、L1558、L2430、L3273、L3379、L3540。另记两处前提不成立：图 7-17、图 7-64 的保留图并非 `源：` 背书；`fig-7-14.svg` 的字节与它图注名下的围栏本就不符（基线未变，未动）。 | 逐块读 `ch7` 正文与图注归属（`_mdfigures.owned_fence`）、资产按 `diagram_assets.py --check` 的字节比对　已核销：配对类缺陷清零，余项转 rf-265 |
| rf-262 | **引用指向一幅存在、但主题不对的图**：`ch7` 三处 `如图 X 所示` 里 X 是真实图号，所说内容却属于另一张图（`prepareCommand` 流程引成 7-4、重编译触发引成 7-46、`Expression.getValue` 引成 7-47）；现有门禁只查引用是否悬空、图注与图源是否一致，不查被引图是否就是这句话的主语 | 判据补一层：引用句与所引图注做词项重叠，低于阈值即判「指错图」（同一批图共享词汇时可放宽，交 `baselines/` 记账）；生成侧同步在写引用时校验主语名出现在目标图注或围栏里 | 依据：rf-246 重锚后三条引用与被引图注逐条比对（`图 7-14 prepareCommand 方法执行流程` 等） | 已修复 |
| rf-261 | **图注把一幅图切成两半的第二种形态：入口行落在围栏外**：`ch3` 的图 3-12 首行 `JdbcConnection.prepareStatement(sql)` 停在图注上方两行，围栏从 `│`／`▼` 开始，于是成品图（`fig-3-12.svg`）从流程中间起画，入口当散文印出来；形状门禁看不见——资产正是与那块被截断的围栏比对的 | 判据补一层：图注与它认领的围栏之间若还有非空、非图片、非标记的正文行，且该行与围栏首行构成缩进连续的图形，即判「切图」；本例的修法是把入口行移进围栏并重渲资产 | 依据：复审对 `ch3` 图 3-12 逐行核对，并与 `fig-3-12.svg` 的首个文本块比对（`│`、`▼`、`┌…┐`） | 已修复 |
| rf-259 | **图的配对有三套判据，同一份手稿可以同时满足一个、违反另一个**：`lib/_mdfigures.owned_fence` 只向下找围栏；`audit/content_contract._attachment_gap` 明确接受「先画后注」；`lib/figurequality.pairs()` 按「图注 → 图片行 → 兜底标记 → 围栏」邻接配对。第三方是图片资产的字节：`diagram_assets --check` 报 110 个 stale 资产而无门禁因此判红，所以「挪图注」今天无法被验证。`ch7` 的 14 个无主 `text` 围栏全是画、没有一个是清单，其中 12 个有图注但图注在画下方，而把图注上移会挂上错的图：`fig-7-5.svg` 逐字节渲染的是 L313 那块围栏（不是 L266），`fig-7-19.svg` 渲染的是 L959（不是 L1076），标题相同只是措辞巧合 | 把方向纳入同一判据：`owned_fence` 在「该图注不带图片行，或它的图片资产渲染的就是上方那块围栏」时向上认领，窗口与阈值沿用现有常量；把资产字节作为配对的证据之一（`drift()` 已有比较，只是没进档位）；三处读者共用一个「谁拥有哪块围栏」的答案，而不是各写一套 | 逐围栏核对与资产字节比对见 rf-246 的类 A／类 B；`diagram_assets.py --check` | **已修复**：`owned_fence` 双向认领（向上只在向下无果、且上方围栏未被别的图注认领、且图注无图片行或其资产渲染的就是上方那块时成立），`content_contract._attachment_gap` 与 `figurequality.pairs()` 都改问这一个谓词；`figure_assets --gate` 接入 `drift()`，存量按 `baselines/figure-assets.json` 逐文件棘轮 |
| rf-258 | **`citation_problems()` 数的是文件里出现几次 `图 N-M`，而图片行 `![图 N-M: …](…)` 本身就是其中一次**：判据把「图注自身算一次」当作未被引用，于是每一张带图片行的图都天然满两次，对 572/573 张图结构性失效，只有纯 ASCII 的那一张可能被报出；按散文重数（围栏、图注、图片行、标题都不算散文）只报到 4 张：图 6-1、6-67、6-93、7-33 | 判据改读散文视图（本模块既有的 `prose_paragraphs()`），并按既有棘轮写法新增 `baselines/figure-citations.json`（每文件计数，只许降），`manuscript/baselines.py` 的 `KNOWN` 登记归属 `audit/content_contract.py` | 已修复 · 散文重数 4 → 0，11 个章节文件的基线全 0；`content_contract` 与 `test_audit_content_contract`（`CitationTest` 四条） |
| rf-257 | **内容门禁的三处盲区**：①`audit/diagrams` 的 `WIDE_LINE` 把 `示意：`／`源：`／`省略：` 声明行也当图量宽度；②`manuscript/figure_provenance.py` 记录的 `caption_line`／`fence_line` 漂移无人判（`ch7` 20 条里 16 条错、`ch6-3` 5 条错 7 行）；③`audit/figure_facts` 只判图点名的成员是否存在，不判声明的区间里有没有它画的成员，跨类示意图挂一个单一区间出处因此全员放行 | ①声明行用 `_mdfigures` 的既有谓词摘出宽度判据；②新增 `--check`（实测 vs 记录）与 `--write`（表与 json 一次写回）；③声明区间内没有图所画成员时判 `UNRELATED_RANGE`，只判未声明 `示意：` 的图 | 已修复 · 三项各带用例：`figure_assets`、`figure_facts` 与 `test_audit_diagrams`、`test_manuscript_figure_provenance`、`test_audit_figure_facts` |
| rf-256 | **推送钩子不区分变更类别，只改手稿的推送也跑全链路**：`.githooks/pre-push` 无条件跑 `--mode p1`（全部门禁 + 单元套件，60–70s），而变更类别不同、失败位置也不同——文档会坏 `doc_drift`／`plan_coverage`，手稿会坏内容门禁，配置会挪阈值，只有工具链代码才会坏单元套件 | 推送前按 diff 分类选档：文档／书籍内容／配置／测试／工具链／混合，跑「这份 diff 能弄坏的最宽一档」，认不出或混合退回 p1。`check_runner.auto_mode()` 是唯一分类处（`pushed_files()` 取 `@{u}...HEAD` 的改动集加未提交改动），域表新增 `manuscript` 与 `config` 两档，新模式 `manuscript`＝`lint-changed,gates-changed`（不跑单元套件）、`config`＝`lint-changed,fast-gates,gates-changed`；`code`→p0、`tests`→只跑改动涉及的模块 | 已修复 · `.githooks/pre-push` 调 `--mode auto`；`test_check_runner_branches` 的 `AutoModeTest` 六条钉住逐域选档；`testplan.md` §1.2 与 `CLAUDE.md` 同步 |
| rf-255 | **发版时文档标题里的版本号没人改**：`README.md` 的 H1 停在 `v0.5`，与同文件头部的 `> 版本：v0.8-dev` 差三个次版本，而 `version_consistency` 只解析 `> 版本：` 这一行，标题里的第二份版本没有读者 | 版本只声明一次：标题不带版本，改用 `> 版本：` 那一行；门禁补一条「带版本头的文档里标题不得再写一份版本」（`changelog.md` 例外，它记的就是历史版本） | 已修复 · `version_consistency.heading_version_problems()` 判红并指出唯一声明处；`test_audit_version_consistency` 三条（标题带版本／不带版本／历史标题豁免） |
| rf-254 | **图 6-87 与 Join 树仍带着空白折叠后的残形**：`NodeA [MBR=(0,0,5,6)]    NodeB …` 停在 0 列、`/` 在 21 列，一行里挂了两层树，读者按图读会串行 | 按 6-87 其余部分同样的折行规则重排：每行一个节点、父子连线单独一行；语义（对象编号、MBR、剪枝步骤）不变 | 已修复 · `structure` 重建后判绿，框线警告 7 = 已登记 7 |
| rf-253 | **分叉行升为框顶时有一段旁路**：`_bottom_edge(..., fork=True)` 里 `own` 先短路，肘行两角恰好与下方某框同列时，肘被当成一个已闭合的框，把真歪框的邻居借走 | `own` 也问 `_claimed`（`fork=True` 走 `own or unclaimed or [None]`，肘不再成框），模块说明写明这条判据对 `own` 同样适用 | 已修复 · `test_lib_boxgraph` 的 `test_a_fork_row_over_a_box_of_its_own_width_is_no_box` 改回旧写法即红；顺带修正 `ch9-10` 的 Leaf Page 底边两列差，全书框线警告 8 → 7 |
| rf-252 | **`doc_drift` 把 `README.md` 永远挡在 `docs/plan/<主题>/` 外**：`PLAN_ALLOWED_FILES` 列了它，但 slug 测试先跑，大写名到不了放行分支，豁免是死代码 | 放行名单先判、slug 后判；补「主题下的 README 通过」与「编号／驼峰名仍判红」两向 | 已修复 · `doc_drift._plan_topic_findings` 先判放行名单再判 slug；`test_audit_doc_drift` 两向用例；`docs/plan/figure-provenance/README.md` 由此可落地 |
| rf-251 | **分支框被当成框顶**：`┌────┴────┐` 这类分叉行被当框顶，再用「最近的同左列底边」配上别人的框，`ch6-3` 图 6-78 一处报 3 个假歪框；而 `┬` 底边是真框边（有向下的竖线），两者不能一起排除 | 分叉行只当候选：底边闭合它自己转下的列才算框顶，否则只报不配；框顶不得抢更近的框已认领的底边；「`┬` 底边是真框边」写进模块说明，正反两向各有用例 | 已修复 · `lib/boxgraph.py` 与 `test_audit_readability_rules`；图 6-78 的框 10 → 7，`accepted` 按实重登记为 7 条／3 文件，`readability` 退出码 0 |
| rf-250 | **五条已修好的问题还挂在待处理的 H1 表里**（rf-236、rf-237、rf-238、rf-239、rf-241），状态列写「已修复」，行留在待处理，也没有证据栏 | 移进本节并各补证据；`plan_coverage` 除「正文以已修复开头」外也读行的状态栏（`LEDGER_STATUSES`／`LEDGER_CLOSED`），待处理表里的行写「已修复」「归档」即判红 | 已修复 · `audit/plan_coverage._ledger_status_problems`；`test_audit_plan_coverage` 的 `test_a_status_cell_that_says_fixed_while_the_row_stays_is_reported` 与 `test_an_open_row_whose_status_says_open_is_clean` |
| rf-249 | **`gaps()` 与 `owned_fence` 对「图注下方多远算这块围栏的图」给两个窗口**：`gaps()` 用 4 行判 `no-fence`，`owned_fence` 用 `FENCE_WINDOW=26`，同一对图注与围栏被两边判成不同状态 | `gaps()` 的分类改问 `_mdfigures.owned_fence`：认领到的围栏紧贴图注记 `ready`、中间隔了散文记 `lead-in`、认领不到记 `no-fence`；`normalise` 的 `limit=24` 在 docstring 写明它限的是一次搬多少行散文、不是归属窗口 | 已修复 · `test_manuscript_diagram_assets` 的 `test_a_caption_and_its_fence_are_read_with_one_window`（改回四行窗口即报 `no-fence`） |
| rf-248 | **`约` 只在后方有数量时算限定词**，于是「节约 10 度」「合约 10 条」也被算成限定词，改写掉就报「丢了限定词」 | `HEDGE` 的 `约` 分支补左向否定 `(?<![节合])约` | 已修复 · `test_manuscript_compare_prose` 的 `QualifierTest`：`节约 10 度`／`合约 10 条` 不计，`约 10 块` 仍计 |
| rf-247 | **正文与源码不一致的断言**：「词法分析器可以缓存 Token 流」、`parseFrom`／`parseWhere` 这类并不存在的方法名出现在散文里 | 按上游源码改写散文：真链是 `parseSelect` → `parseSelectExpressions`／`parseSelectFromPart` → `readConditionWithoutWindowFunctions`；「Token 随命令留下、重编译时 `ParserBase.initialize` 跳过 `Tokenizer.tokenize()`」并点明没有增量 AST；`readToken()` 改为真实入口、示例语句 token 数 8 | 已修复 · 逐条对照 `../h2` 源码改写（含 `ch11-12` 的同名断言）；段落长度变化使 `style-rules` 的一个接受键按工具重登 |
| rf-244 | **`--apply` 会写进书里没打开的文件**：候选扫描含前言与后记，而它们不参与图的检查 | 限定为章节集合（`_config.chapter_files(include_cover=False)`） | 已修复 · `--report` 的文件数 19 → 12；`test_manuscript_figure_provenance` 的 `ChaptersTest` 证明前言逐字节不变 |
| rf-243 | **「哪一块围栏算图」有两套定义**：`owned_fence` 只认 `text`，渲染与图片资产侧的判据更宽 | 收敛到 `lib/_mdfigures.FIGURE_FENCE` + `drawing_fence()` 一处：`figure_states`、`audit/diagrams` 问谓词，`PAIR_RE` 与 `diagram_assets.gaps` 由同一常量拼出，`owned_fence` 用同一个 `_fence_end`；`src/python` 里不再有手写的围栏前缀字面量 | 已修复 · `test_lib_num_and_mdfigures`；933 个 `text` 开头全部被该判据接受 |
| rf-242 | **出处行会被印进书里**：`<!-- 源：… -->` 写在 `text` 围栏内，围栏在 Markdown 里是字面文本，读者在图里多看到一行注释 | 剥离放进 merge 的唯一一处：`_mdfigures.strip_statement_rows` 由 `apply_diagram_form` 调用，`render/merge.py` 与 `audit/structure.py` 共用 | 已修复 · merge→HTML 的 `<!-- 源：` 行 51 → 0（余下 2 处命中是散文「来源：」）；`test_lib_num_and_mdfigures`、`test_render_to_html_figures` |
| rf-241 | **缩进代码块被当成正文**：`prose_only` 只剥三反引号围栏，Markdown 语义下的四空格缩进代码（手绘 ASCII 图）被逐行当句子统计 | `lib/_mdutil.prose_only` 先丢掉四空格或 Tab 缩进的行（`INDENTED_CODE_RE`），列表项与引用行除外 | 已修复 · `test_lib_mdutil` |
| rf-240 | **图 6-78 一类流程图被图注切断**：`**图 N-M: …**` 插在 ASCII 图中间，围栏在单行括号内提前闭合，梯线（`N ≤ 10?`、`YES NO`）成了正文段落 | 图注统一放在整幅图之上，图体（含梯线与连线）在一对围栏内；表格体（6-88、6-90）改为 markdown 表格，状态记为 `table-figure` | 已修复 · `ch6-3` 七图解开了 16 处围栏中途闭合；`figure-manifest.json` 由 `--gate` 重生，图门禁与 `structure` 全绿，`ch6-3` 的 `term_pairs` 保持 12 |
| rf-239 | **列表项与引用行没有句末标点**，一串 `- ` 条目或 `>` 块被句读连成一个句子（实测有 538 字的条目串），长句比因此虚高 | `prose_only` 给没有句末标点的列表项与引用行补上语言包的句末标点（`LIST_OR_QUOTE_RE` 命中且行尾不在 `TERMINALS` 时追加 `sentence_endings()` 的首字符） | 已修复 · `test_lib_mdutil` |
| rf-238 | **句读在标识符的点处断句**：`SessionLocal.java`、`org.h2.mvstore.MVStore` 里的 `.` 被当作句末，一句切成两个假句，逐章长句比被系统性低估 | 断句前把行内代码按等长掩码（`INLINE_CODE_RE` 换成等长字符），`lib/_mdutil.split_sentences` 返回原文切片，长度不变 | 已修复 · `test_lib_mdutil` |
| rf-237 | **标签行与图片行被当成句子**：`**关键类**：` 这类独立标签行、`![图 N-M](…)` 图片行与下面的段落之间没有空行，被粘成一段的第一句 | `prose_only` 丢掉只含图片的行（`IMAGE_ONLY_RE`）与独立的加粗标签行（`LABEL_ONLY_RE`） | 已修复 · `test_lib_mdutil` |
| rf-236 | **句长统计把版式当句子数**：`prose_quality` 只剥代码块，表格行、标题、图注、HTML 注释都被切进句子（一本 45 行的版本变更表因此报出几十个长句） | 句级读数只取自正文段落：`lib/_mdutil.prose_only` 剥代码块、表格行、标题、图注、HTML 注释，`audit/prose_quality.py` 与 `manuscript/compare_prose.fence_stripped` 都经它 | 已修复 · `test_lib_mdutil` 的两条 `prose_only` 用例 |
| rf-235 | **`compare_prose` 逐 token 严格减法会误报同义改写**：把「约 10 块」改成「十块左右」就被判成丢 token | 数量按值计数（`quantities()`：`10`、`十`、`50 万` 同值同键，量词限定下才算数量，`一般`／`一致`／`上下文` 不算），近似限定词按令牌归一（`hedges()`：`约`／`大约`／`左右` → 一个令牌，`左右子树` 不算）；改值仍判丢 | 已修复 · `test_manuscript_compare_prose`：丢数量、丢限定词、丢整句各有正反用例 |
| rf-234 | **`compare_prose` 的围栏边界不对称**：剥离只认成对的 ``` 起止，未收尾的围栏会被当成正文参与比对 | 剥离与 `fence_mask` 用同一判据，并留下空行保住段落边界 | 已修复 · `test_lib_mdutil` 的 `test_an_unclosed_fence_is_not_part_of_the_comparison_either`（改回 `FENCE_BLOCK_RE` 即红） |
| rf-233 | **拆句会把条件从句的作用域切掉**：`ch6-2` 一处「若…，每段空闲都小于 10 块。任何 10 块以上的分配都要靠扩展文件满足。」里，第三句脱离 `若` 后成了无条件断言，而它并不总成立 | 拆句后若原句带条件或让步，新句必须显式承接（`此时，…`），否则不许拆——语义这一层比对工具判不了，只能靠审查读 | 已修复 · 该处与同批另三句按同一写法补齐承接；`compare_prose` 无标识符／数量／限定词丢失 |
| rf-232 | **`readability` 的 box-drawing 判据量的是角字号总数，不是框是否闭合**：923 条警告全部来自角字计数差，而多框流程图本来就会让两侧角字计数不等（同行内 `┌` 缺 `┐` 的行实测 0 处）；判据不改，`accepted` 只能靠改坏图来清零 | 判据换成结构式的两种：同行配对必须闭合；`┌…┐` 必须有同列的 `└…┘` 且列宽一致（不一致记「歪框」），配不成对的角字是肘部、不是框 | 已修复 · `lib/boxgraph.py`、`test_audit_readability_rules`、`test_lib_boxgraph`；`accepted` 923 → 7 条（3 文件），基线信封补上 `gate`／`kind`／`keyed_by` |
| rf-231 | **`--paths` 是互斥动作，而它作为 `paths=` 参数在 `--regenerate` 路径上永远为假**，线程化进去的分支不可达 | `paths` 移出 `ACTIONS`（它是 SVG 写法的选项而非动作），写资产的运行都认它，不写资产却带 `--paths` 是用法错误；渲染没画出任何内容（`DRAWN_ELEMENTS` 一个都不含）时拒不落盘、退出 1 | 已修复 · `test_manuscript_diagram_assets`：两种形态都断言 `<path` 存在 |
| rf-230 | **`owned_fence` 重抄了状态机的窗口阈值**：`FENCE_WINDOW=26`、`TABLE_WINDOW=3` 与 `lib/figurequality.py` 的同名常量各写一遍 | 两个常量只在 `_mdfigures` 定义，`figurequality` 读它们 | 已修复 · `test_lib_num_and_mdfigures`；两处字面量已无第二份（`gaps()` 的窗口是另一个数，见 rf-249） |
| rf-229 | **`--regenerate --target` 没有用例，且 glob 无匹配时静默成功**：传错的模式得到「写 0／跳过 0」 | 零匹配报出模式并退出 2，补「只选命中文件」与「零匹配报错」两条用例 | 已修复 · `test_manuscript_diagram_assets` |
| rf-228 | **图出处标记有两套解析**：写入侧 `lib/_mdfigures.source_tag`／`source_range`，读取侧 `audit/figure_facts.py` 自己的 `PROVENANCE` 正则 | 读取侧改读 `_mdfigures.provenance_row`，`SOURCE_TAG_RE` 是树里唯一一处该形状；用例改为用 `_mdfigures.source_tag(...)` 生成标记 | 已修复 · `test_audit_figure_facts`：两处拼写分家时用例即红 |
| rf-227 | **工具链 CI 跑的是「全部门禁」**：`bookwright.yml` 的 `every gate` 步骤调用 `make.py check` 不带 `--category`，`content_contract`、`captions`、`comprehension` 因此在工具链 CI 里判一本书的正文 | 该步骤改为 `--category toolchain`；归属规则写进 `CLAUDE.md`「门禁归属」、`technical.md` §4.5、`testplan.md` 的边界注 | 已修复 · `bookwright.yml` 的该步骤带 `--category toolchain`；`test_toolchain_contract` 守着「每步只属一个类别」 |
| rf-226 | **CI 慢档逐文件覆盖率长期判红**（`diagram_assets` 34.5%、`_num` 63.6% 等七处） | 按记录值登记为逐文件基线，`coverage_min_per_file` 仍是未记录文件的下限，跨环境差异以 `coverage_file_tolerance`（2.5）为噪声带；`_num` 与 `comprehension` 补用例后为 100.0 与 93.4，`_mdfigures` 79.6 待定位 | 已修复 · `baselines/coverage.json`；慢档 `coverage` 判绿 |
| rf-225 | **四章的「首句结论率」停在重记后的低位**：第 4 章 97.3、第 5 章 91.4、第 9 章 53.4、第 10 章 43.3，段落首句是指路句而非结论句 | 章节正文的首句应当是结论，图注引子属于图：`ch9-10` 的 67 段、`ch6` 的 10 段、`ch4-5` 的 6 段改为「结论 +（如图 X 所示）」，首句结论率 第 9 章 64.0、第 10 章 60.0，基线按净收益重记。其余 178 段的引子就是小节首句，须逐段改写：整段套用会掉术语首现或段落主题读数 | 已修复 · 读者侧读数由 `comprehension` 判（`lib/reader.py` 的 `first_sentence_rate`，棘轮只许升）；`test_audit_comprehension` |
| rf-224 | **产物就地写入，任何读者都可能读到半个文件**：`to_pdf`／`print_pdf` 直接写 `dist/<名>.pdf`，焊接器再在它旁边放一个 `.merged-fonts.tmp`，成品与临时文件并存 | 产物要么完整存在、要么不存在：`render/pdf_split.py` 先写 `<名>.pdf.tmp`，焊接（或未焊接的记录）都在临时名上完成，最后 `os.replace` 落位；`verify_pdf` 与 `stability` 按扩展名只认成品名 | 已修复 · `verify_pdf` 与 `stability` 均以成品名判；`render/pdf_split.py` 的 `os.replace` 是唯一落位处 |
| rf-223 | **`lib/metrics.py` 的「单薄小节」阈值 200 字写在代码里**：`thin_sections` 读数用它判定而不经配置，换一本书「多短算单薄」就无从调整 | `THIN_SECTION_CHARS` 与 `thin_section_chars()` 读 `[toolchain] thin_section_chars`（缺省走同一常量）；`base.json` 声明键、`config-schema` 登记、`how-to-config.md` §2.4 一行说明，`audit/compare.py` 的表头打印同一读数 | 已修复 · `test_lib_metrics` 的 `thin_sections` 用例（改回字面量即失败） |
| rf-222 | **五个源文件越过 `file_length` 的提醒线，台账里没有对应说明**：`render/pdf_font_merge.py` 997、`lib/_config.py`、`audit/doc_drift.py`、`render/verify_pdf.py`、`render/to_html.py`，两份测试也越过 900（`test_make.py`、`test_app_tui_interaction.py`） | 越线文件要么拆分、要么在台账写明保留理由（`technical.md` 的「文件长度的保留理由」）；`pdf_font_merge.py` 拆到 650（另出 `pdf_font_plan.py`、`pdf_font_program.py`），`test_make.py` 拆到 573、`test_app_tui_interaction.py` 拆到 717，类块逐字节迁移、`TAGS` 与守卫不变 | 已修复 · `file_length.py` 判绿；拆分后的用例随新模块（`test_render_pdf_font_program`、`test_make_commands`、`test_app_tui_reporting`）一并绿 |

## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
- [`archived_review-findings.0.7.md`](../archive/v0.7/archived_review-findings.0.7.md) — 0.7
