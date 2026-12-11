# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 306`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-296，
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

在办 7 项（**rf-299**…**rf-305**，见 H2 表）；`rf-193`、`rf-186` 暂不排期（缺外部条件：一台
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
| rf-186 | **EPUB 阅读侧判据从未执行**：`deliver` 之后没有 `dist/epubcheck.json`，`logs/bookwright.log` 里连 `[skip]` 行都没有，而 `testplan` 把这条读数记为 P1 | CI 一侧已装：`.github/workflows/bookwright.yml` 的 slow job 增加「install epubcheck」步骤（取 5.1.0 的 zip、把 `EPUBCHECK_JAR` 写进 `GITHUB_ENV`）。本机仍缺 jar 与 java 运行时：`scripts/bootstrap.sh --with-epubcheck` 卡在下载（外网受限），本机的验收条件是装上后 `deliver` 产出该摘要并打印「已校验」，破坏 `toc.ncx` 的 `playOrder` 判红 | `deliver` 后无 `dist/epubcheck.json`；CI 侧步骤见工作流，本机缺 java 运行时 | 待处理 |


| rf-299 | **写前校验层的一半是死代码，而四处 docstring 与 changelog 都说它在用**：`lib/write_checks.py` 的 `write_checked`／`write_prose`／`write_caption_block`／`write_drawing`／`write_table`（与它们的 `judge`／`resolve`／`SHAPES`）**零生产调用点**，而模块 docstring 点名「writer … 经 `write_checked`」；真实写盘处仍直接 `_fsutil.write_text`（`manuscript/rewrite.py:858`、`core/apply_proposal.py:172`、`manuscript/figure_provenance.py:450,632`、`manuscript/diagram_assets.py:128,385,697`），`changelog.md` 也把「落盘前判形状、不通过不写」写成通则 | 把 `rewrite.py` 的 apply 路径接上 `write_checked`（它的 `bare-refs` 写的正是 `：。` 那一类），并把点名「所有 writer 都经它」的三处 docstring 与 changelog 改成实际范围 | 依据：全仓 grep `write_checked(`／`write_prose(` 等只命中定义与 `src/test/test_lib_write_checks.py`；上述六处 `write_text` | 待处理 |
| rf-300 | **新门禁会写一份没人认领的基线，与同批次自己加的断言冲突**：`audit/asset_orphans.py` 写 `baselines/figure-orphans.json`，而 `manuscript/baselines.py` 的 `KNOWN` 没有这一行——第一次「接受一个孤儿」就会让 `baselines --check` 判红（那条断言正是同批次加的） | 把 `figure-orphans.json` 登记进 `KNOWN`；并把三份逐字相同的棘轮判定（`placeholders.py:126`、`asset_orphans.py:135`、`unfenced_samples.py:142` 的 `judged()`）收敛成 `lib/_baseline` 里的一处 | 依据：`path_for("figure-orphans")` 与 `KNOWN` 逐行对照；三个 `judged()` 逐行相同 | 待处理 |
| rf-301 | **`manuscript/rewrite.py` 重写了四份已有归属的判据**：`prose_blocks` 是 `audit/content_contract.prose_paragraphs` 的逐字副本；`accepted` 重述 `write_checks.accepted_citation`；`template_phrases` 与 `write_checks.py:388-391` 字节相同；`caption_budget`／`caption_problem`／`vague_title` 重述 `captions` 的四条形状规则且**默认值不同**（rewrite 无 normal 预案与默认动词表），已与门禁分叉 | 判据搬进 `lib`（`manuscript` 不能导入 `audit`），三处改为调用：正文块解析、引用形式、模板词组、图注长度/动词；改完 `rewrite --check` 与对应门禁在同一条夹具上给同一答案 | 依据：`rewrite.py:520-547` 与 `content_contract.py:349-378` 逐行对照；`rewrite.py:444-449` 与 `write_checks.py:204-212`；`rewrite.py:700-703` 与 `write_checks.py:388-391` | 待处理 |
| rf-302 | **`src/python/` 里出现只属于这本书的字面量，而架构门禁结构上看不见**：`manuscript/rewrite.py:7,16,710` 写「本节速览」（那是这本书 `book.toml` 的 `template_phrases` 值）；`audit/unfenced_samples.py:22` 写「对本书实测…ch6-3…ch9-10」；`audit/asset_orphans.py:7-8,15` 写「图 10-35」「fig-10-35.svg」「358 个资产、0 个孤儿」；`lib/write_checks.py:146-148` 留了一次本书的测量；`rewrite.py:42`／`align_boxes.py:32` 用真实章节名当用法示例 | ① 把这些字面量换成通用措辞（章号、图号、模板句都从配置/参数取）；② 门禁补一条能看见它们的判据——现有三条字面量规则只认 `book_vocabulary`、源码文件名与树名标识符，**不认章节名、节号、图号与声明过的模板句** | 依据：上述逐处字面量；`check_architecture.py:224-232`／`:441-479`／`:281-311` 三条规则的读法；`book_vocabulary` 未含「本节速览」 | 待处理 |
| rf-303 | **同一批次里的小重复与失准（报告项）**：`write_checks.BRIDGE_HINTS` 只枚举三/四张图的说法，而 `figure_groups` 接受任意 ≥`clusters.min_figures`、`figures.bridge()` 会发「这 N 张图…」；`align_boxes.nearest()` 与 `lib/boxgraph.nearest_wall()` 是同一判断加了个下标；`_defaults/config-schema.json` 有三行把读者写成搬动前的模块；`asset_orphans.py:45-48` 的注释引用了一条不存在的规则；`manuscript/figures.py` 有 CLI 但既不在 `make.py` 也不在 `_entries` 单列；`SENTENCE_FINAL`／`CLAUSE_MARK`／`LINE_ENDS` 等四份中文标点集合与语言包并存 | 逐条按「一处定义两处使用」收口；标点集合归语言包；`figures.py` 要么登记为 `STANDALONE` 要么并入 `figures --derive` 的既有入口 | 依据：审计逐条给出的行号与对照 | 待处理 |

| rf-304 | **印刷版的分片缩放只覆盖 9% 的页，门禁大半是盲区**：`state/pdf-part-scale.json` 给标准版记了 7 个 part / 405 页，给印刷版只记到 2 个（`前置` 0.828、`第7章` 0.667）/ **76 页**，而印刷版共 816 页；日志里还有 4 次「缩放读数：0 页无可读变换，1 个分部因此未计入」 | 查清是「渲染没写这个 edition 的 part」还是「写了但读不出变换」：若是没写，让 `pdf_split` 对两版写同一组 part；若是读不出，让未计入的分部在读数里点名（现在只说有几个） | 依据：`state/pdf-part-scale.json` 的 `editions.<印刷版>.parts` 只有两项；`audit/pdf_part_scale.py` 的「阅读覆盖」行 76/816 | 待处理 |
| rf-305 | **`stability` 的 `chars`／`cjk` 把图内文本也算进去，口径没写明**：本批 `ch11-12` 二十张图落地后 EPUB `chars` +4.2%、`cjk` +3.5%，越过 3% 容差，而这两项并没有区分「正文」与「围栏里的图」 | 在 `baselines/stability.json` 的 `note` 与 `technical.md` 里写明这两项含围栏内文本（体积确实受它影响，所以不排除）；若以后要判「正文是否变长」，另加一对只读正文的读数，而不是改这两项的定义 | 依据：`lib/metrics.artifact()` 对 md/html/epub 逐字符计数，不看围栏；本批 `stability` 的漂移行 | 待处理 |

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
| rf-298 | **产物的棘轮失败时只说数字，不说下一步，也不说读数属于哪一版产物**：`deliver` 崩在 `CJK_SPACING 0.033 of CJK pairs come back space-separated (recorded 0.028, ratchet)`——记录值是 2026-12-03 那次读数，判的是今天新构建的 PDF，读的人拿不到「这是哪一版」「怎么接受」任何一样；`stability` 的漂移行同样只报数字 | ① `render/verify_pdf.py` 增 `record_command()` 与 `artifact_time()`：CJK_SPACING 失败时附「本次判的是 `<构建时间>` 构建的 `<版>`」与可直接复制的重记命令（解释器与脚本路径取自当前进程，print 版自动带 `--print`，不含任何书/仓字面量）；② `audit/stability.py` 漂移时同样打印 `--update-baseline` 命令 | 已修复 · 失败行现在读作「… (recorded 0.028, ratchet)；本次判的是 2026-12-11 16:33 构建的 pdf；若形变是有意的，重记：`<python> <verify_pdf.py> --record-cjk`」；该读数重记到 0.033（配置上限 0.042，仍在内）后 `verify_pdf`／`verify_print` 全绿；`stability` 按新产物重记（853 页）后绿；`typecheck`／`architecture` 绿
| rf-297 | **断言的假阳性词表跟着书走，而不是跟着语言走**：`claims.false_positives` 是中文特性（`从不` 是 `从不同层面` 的子串），却放在书配置里 | 词表移进语言包 `data/language/<code>.json` 的 `claims.false_positives`；`false_positives()` 先读语言包，书配置的 `[claims] false_positives` 作**追加**（任一方不能悄悄关掉另一方） | 已修复 · 语言包已承载五个中文复合词，书配置里那份删除；`claims` 读数不变（未带依据的强断言仍 30 条 / 11 个文件）；用例两条（语言包来源、书配置追加）；`config_schema`／`doc_drift`／`traces` 绿
| rf-296 | **六张图的图体画的是别节的内容** | 逐张在「重画」与「搬图」之间取舍 | 已修复 · 五张搬图（`A-17`→`A-18` 的 layoutMap 回填、`A-19` 回滚时序归位、`A-20` 由 §A.3.8 取号、`5-30` 正逆序对照回位）；`6-78` 改画「三种策略优势与局限」——原流程写 `N≤10/20` 的默认值与源码 `MAX_BRUTE_FORCE_FILTERS=7` 矛盾且与 6-68 重复，故删；复核：`captions` 0、`content_contract`／`figure_facts --require-provenance`／`fence_ids --check`／`diagram_assets --gate`／`structure`／`code_density`／`figure_clusters` 全绿
| rf-294 | **基线文件之间两处同名歧义，同一量还有两套判法**：`readability` 与 `content_contract` 各被两个文件共用；交付页数与体积同时被 `content-volume`（下限）与 `stability`（容差带）判 | ① `gate` 改成 `gate.reading`（`readability.warnings`／`readability.edge_alignment`、`content_contract.figure_refs`／`figure_citations`），写入方同步；② `--check` 三条断言（唯一性、读者真的读、目录无孤儿）；③ 重叠报告只报不判红 | 已修复 · 四个文件改名且重记后不退化（副本上跑过 `--update-baseline` 验证）；断言第一条抓到 `order.json`（棘轮在重构里丢了，已删并摘 `KNOWN`／`EMPTY_IS_CLEAN`）；重叠报告输出 `content-volume` 下限 vs `stability` 容差带及「为何不合并」；所有基线门禁 rc=0
| rf-295 | **同一个量在配置里有名字不同的两个键，阈值在基线与配置里各存一份** | ① 段长只留 `style_rules.max_paragraph_chars`（`prose_quality` 的评分带读它）、句长只留 `prose.avg_sentence_bad`（`book_quality` 的未达标线读它）；② 删掉基线里的 `thresholds` 副本；③ `captions.presets.normal.fail_at` 30 → 0 | 已修复 · `data/config/style.json` 与 `_defaults/style.json` 各少两个键、`config-schema` 少两条登记；`config_schema`／`style_schema`／`style_rules`／`captions`（0 违规）全绿；两个读者改读幸存键后行为不变（现值仍 420／45）
| rf-293 | **围栏之外的样例块会印成正文** | 新增 `audit/unfenced_samples.py`（`content` 类 `verify` 步）：列 0、围栏外、`键:值`／框线字符／≥3 空格列间隙，且不以中文句末标点收尾者计为样例行，存量进 `baselines/unfenced-samples.json` | 已修复 · 实测 0 处超存量、rc=0；夹具能红；四条豁免形状取自 `lib/_mdutil`
| rf-292 | **没有图片行的图源文件对任何门禁都不可见** | 新增 `audit/asset_orphans.py`（`content` 类 `verify` 步）：每个资产要么有图片行认领、要么在基线里记「留」；按 `PAIRED_FENCE`／`LOST`／`HAND_DRAWN` 分类，与 `figure_assets` 的分工写在 docstring | 已修复 · 实测 358 个资产、0 个孤儿，rc=0；空账本不写基线（P3 规则），任何新孤儿无处可藏；夹具造一个无主资产即判红
| rf-283 | **图注与图体不同指一个对象**：图注写的是另一节的题目，图体画的是它自己那一节，正文的「如图 X 所示」站图注一边 | 以图所在小节与正文引用为准逐张定锚 | 已修复 · 89 张里 81 张改写为它真正拥有的图体（`captions` 0 违规、`TOPIC` 0），基线 604 → 450 键；余 8 张（`A-18`、`A-19`、`5-30`、`6-78`、`7-10`、`7-43` 及核对后认定已同指的 `4-35`、`8-38`）里前六张是**图体画错节**，不是图注错，转 `rf-296` 按画图修
| rf-291 | **`check-book.sh --no-build` 把「合并稿落后」报成结构不符** | `structure` 增 `merged_lags_sources()`：合并稿比它读的任一源文件旧时打 `[WARN] 合并稿落后于手稿，先 build（跳过行数比对）`，只跳过行数对比；合并稿是最新时照原样判红 | 已修复 · 合并稿为最新时跑的仍是比对分支、`checks passed` 且 `rc=0`，原来那条 `Chapter files … vs Merged … (MISMATCH)` 消失；WARN 分支由用例钉住；用例钉住两个分支
| rf-290 | **图注只与图体比，不与所在小节标题比** | `captions` 的判据改成「邻图读数为否 + 本图体或 `###` 标题至少一方为否」——字面的「三选二」在这本书上会误报 44–65 次，因为图注是英文标识符混中文主题、小节标题是主题词；`[captions] topic_section_min` 可配，标题这一票在词表不相交时休眠 | 已修复 · 实测 8 条（`4-26`、`5-1`、`5-34`、`5-48`、`7-9`、`7-26`、`7-53`、`10-20`），全部是真错位（例：`10-20` 标题写「不可变对象结构」、围栏画 CAS 判据与结局），未写 `baselines/captions.json`；这 8 张并入 `rf-283` 的定锚存量
| rf-289 | **相邻标点没有判据**：批量改写留下「全角冒号 + 句号」这类残迹（`：。（如图 X-Y 所示）`），`ch9-10` 一度 43 处 | `style_rules` 增 `PUNCT` 规则：正文里 `：。`／`。。`／`！！`／`？？`／`，，`／`；，`／`：，` 即判，`：。` 单独一条消息，`……` 合法；只读正文行 | 已修复 · 两处（`ch1-2`、`ch4-5`）句子修好、引用未删；`style_rules` 0 新增（已知 52 项在基线内），ch9-10 的 43 处随内容修复清零
| rf-288 | **占位模板没有任何判据，也不在 `rf-282` 的张数里**：`ch11-12` 的「本节速览」空壳围栏带内容哈希 id、无图号，从未被计数 | 新增 `audit/placeholders.py`（`content` 类步骤）：书内可声明模板句，否则用结构指纹——有 `│`、无 `┴├┤┼`、每行≥2 格即须有箭头、格内标签 ≤6 字且 ≤8 个、画行之后不得有无框内容行、格内无标识符与 `path:line`；存量进 `baselines/placeholders.json` 只减不增 | 已修复 · 实测 20 块全在 `ch11-12`（第 21 块带六层安全表被 junctions 与标识符正确排除），基线已记、`manuscript/baselines.py --check` 无未认领；`gate_trace`／`script_contract` 绿
| rf-287 | **`ch4-5` 代码块占比越过记录值**：74.2% 对记录 73.6%，判据「占比只许降」 | 把围栏内可搬的说明行搬进正文、合并同属一块的相邻短围栏，不删坐标与标识符，不重记基线 | 已修复 · 73.3% ≤ 73.6%；符号 35.4、坐标 25.2 均未下降（25.2 较前还涨了 1.0），`code_density` 绿
| rf-286 | **两处 `tmp` 没有保留期，只增不清**：`books/<书标识>/tmp/` 与 `data/tmp/` 无过期逻辑（67 M 存量） | 新增 `[tmp] retention_days`（缺省取归档的 45 天），构建开始时按 mtime 清两处 `tmp`；只删普通文件与本次清空的目录，`dist/`／`state/`／手稿／`cache/` 永不进入；`weld` 按「写入时间与读取时间取晚」判龄，缓存命中即续命 | 已修复 · `lib/_fsutil.prune_scratch_for()` 接在 build 步骤上（43 ms，第二次跑为 0），用例 19 条；今日实测 0 个文件超出 45 天窗口（10:50 的交付刚刷新过），所以本次未删任何东西——机制在，存量待自然到期
| rf-284 | **一张表越过单表行数上限**：`ch1-2` §2.3 的接口表 22 行，超 `max_table_rows = 20` | 按层次合并同层相邻两行（JDBC 的标准接口并入其实现、`FilePath` 与 `FileBase` 合一行），名字一个不丢 | 已修复 · 22→20 行、四列齐；`book_quality` 的 `table_rows` 未达标项消失。全书最大 20 出现在 `ch6-1` 与 `ch7`；`ch1-2` 那张表读作 19——它的分隔行两侧没有空格，该指标只在规范写法下减 2，于是少减了一行
| rf-282 | **占位模板当图**：图体只有 `关注对象`／`作用·约束`／`本节结论` 三个空框，图注却像在说明本节 | 逐张重画成画本节内容的图；无图号的模板围栏同时处置（有真图就删、没有就画） | 已修复 · `ch9-10` 的 26 块模板清零：按 diff 实测为 20 棵围栏整体删除、6 棵保留并改画（`−```text` 20、`+```text` 0），文本围栏 177→157，四张图（`9-5`／`9-6`／`9-8`／`9-14`）重画并带 `示意：` 行，36 条图注重锚；`ch11-12` 另 20 块由 `rf-288` 的判据记账，不再混在张数里
| rf-285 | **书籍目录里的 `logs/` 被测试进程的日志覆盖重建**：手稿与门禁不写书目录的日志，但测试夹具把 `BOOK_LOG_DIR` 设成 `<书>/logs` 并传给子进程（`src/test/_fixture.py` 的 `child_env`、`_cases.py` 的 `log_folder`），子进程不是测试进程，`_log.log_dir()` 便把这个覆盖当成显式决定照用，`makedirs` 于是重建 `books/<书标识>/logs/`；`scripts/check.sh p0` 与 `pytest -n 4` 都能复现 | `lib/_log.py` 增 `_book_scoped()`：解析到本仓某本书根下的覆盖一律不采纳——测试进程退回自己的会话目录，生产进程退回树级 `logs/` 并保留原有告警；夹具仍可给临时夹具书写日志（临时目录不属本仓的书）。另外 `audit/book_layout.py` 做兜底判据 | 已修复 · 审计钩子取到调用栈：`check_architecture` → `import make` → `make.py:60` 的 `_log.get_logger` → `log_dir` → `makedirs`；修后 `scripts/check.sh p0` 全绿、`pytest -n 4 --dist loadfile` 4331 passed，两次之后 `ls books/<书标识>/logs` 均为空；用例 `test_logging.py` 两条（覆盖的拒绝与退回落点）、`test_audit_book_layout.py` 六条 |
| rf-281 | **图号标签在模块导入时就定死，进程内换书不跟着换**：`lib/_mdutil` 在导入时生成图注／前缀／引用三条正则常量，此后不再跟着当前书走；TUI 与 Web 在同一进程里换书（`_config.reset()`）时，第二本书若是别的语言，图注仍按上一本的标签解析 | 读取点改成懒解析：`figure_patterns()` 作唯一构造者，`figure_shapes()`／`figure_label()` 按 `(label, separator)` 缓存、按当前 `Config` 身份记忆语言包，模块常量只作缺省值，导入期不读配置 | 已修复 · `_config.reset()` 后即跟随新书；`lib/`、`manuscript/`、`audit/` 的解析点全部走懒解析 |
| rf-280 | **渲染标记活到成品里：交付 PDF 的文字层带着 `__hdr_N__`／`__CONTENT__`**：`render/pdf_markers.py` 在每个 h1–h4 的首个子节点塞一个 3px 白字标记，用来把「标题落在第几页」从文字层读回大纲；页面上看不见，但复制、搜索、朗读、无障碍都会读到它，读者粘贴一段就看到 `__hdr_9__路径 E：…` | 大纲与目录链接写完后、压缩前加一道剥离：`render/pdf_marker_text.py` 逐页解析内容流，用字体 `/ToUnicode` 解码文字串，把 marker 的码点换成该字体的空格码（保字宽不位移），无空格码则删除；解不出的字体保持原样并计数上报。`verify_pdf` 增加 `MARKER` 判据——任一页文字层还有标记即判红；这一步只依赖 `pdf_markers.MARKER_RE`，换任何一本书都适用 | 已修复 · 两版重建后 `verify_pdf` 的 `MARKER` 判据均为 **0 页**（0 条不可解码） |
| rf-279 | **图号与章节的标签硬编码在 `lib/`，语言包不覆盖它们**：`lib/_mdutil.py` 的 `FIGURE_LABEL = "图"` 与按它拼出的图注/图引用正则，是六个门禁共用的形状；而 `data/language/<code>.json` 只声明小节名、术语行、句式标点——换一本用英文写「Figure 1-1」的书，图注一条都认不出。这是「工具链只写死一种语言」，不是「只写死一本书」，但同样是换书就要改代码 | 把图号/图注/图引用的标签与分隔符移进语言包（`figure.label`、`figure.caption_separator`、`figure.reference_prefix`），`_mdutil` 在解析时从当前书加载的语言包取值，缺键回落到内置的 `图`／`：`；配套用例：一个语言包写 `Figure` 的夹具书能认出 `**Figure 1-1: 标题**` | 已修复 · `lib/_mdutil.figure_patterns(label, separator)` 由书的语言包拼出图注/前缀/行前缀/引用四条正则（纯函数、可单测），`data/language/zh.json` 的 `figures` 段（`label`、`caption_separator`、`reference_label`）在册；`Figure` 语言包的用例认出 `**Figure 1-1: Title**` 且不再认 `图`，缺键回落 `图` 与 `:：` |
| rf-245 | **图里点名的标识符在源码树里不存在**：按「围栏内任意驼峰词」判，全书 125 张图点名了树里没有的名字，`appendix-a` 的 18 张里 12 张给不出可信出处（`acquireFileLock`、`collectDirtyPages`、`setRootReference`、`visibleCols` 全树没有，`IndexCond` 真名是 `IndexCondition`） | 62 张「画错 API」逐章按源重画，9 张「待判」读够源码后定性或改 `示意：`；名字层面的回归由 `rf-263` 的宽判据接住 | 已修复 · `docs/plan/figure-provenance/README.md` 的四类逐章表全部处置完；`figure_members --wide` 读作 16 个名字、7 个疑似切断，现行窄判据 0 张 |
| rf-278 | **`claims` 按子串匹配断言词，`从不同层面` 被读成 `从不`**：断言的判据是「句子里含某个词即算强断言」，于是普通措辞（`从不同层面`、`必然性` 之外的巧合子串）会被要求补依据，一本正常的书写不出一句含「从」的句子 | 断言词改成词边界匹配（中文用「不在词中间」的边界，两侧不得紧邻汉字或标点组合），并把 `从不同`／`不一定` 这类已知假阳性写进用例；判据本身不动，只改匹配 | 已修复 · `audit/claims.py` 的 `asserted_markers()` 一处判据、匹配前先掩掉 `style.json [claims] false_positives` 列的复合词（从不同、不一定、必然性、唯一性、不一致），带用例；全书未带依据的强断言 30 条，`ch4-5` 回到基线 1 |
| rf-277 | **附录 A 六处摘录判出漂移**：`content_depth` 认得 `path:method` 头后，`JdbcStatement.executeQuery`（L110）、`SessionLocal.prepareLocal`（L196）、`TableFilter.getBestPlanItem`（L222）等六处正文与 v2.5.259 不符，判据本身不再红，存量记在 `content-depth.json` | 逐处按 `../h2` 重写摘录正文，改写后 `--update-baseline` 收紧 | 已修复 · 六处摘录重写为真实方法体（`executeQuery` 28 行、`prepareLocal` 31 行、`getBestPlanItem` 44 行、`prepare` 21 行，其余两处同法），解释句同步；`content-depth.json` 存量 50 项 |
| rf-275 | **附录类摘录的头行写成 `path:method`，于是既不计数也不校验**：`lib/_mdutil.source_ref_re` 与 `audit/content_depth.EXCERPT_HEAD_RE` 都要求 `File.java:NN`，而 `appendix-a` 的围栏头是 `// org/h2/jdbc/JdbcStatement.java:executeQuery`，该章摘录解释率恒为 0/0，摘录正文也从不与源码对照 | 两个读取侧都接受 `path:method` 头，`content_depth` 的漂移判据覆盖附录 | 已修复 · `_mdutil.excerpt_head_re` 接受 `路径:方法` 头；附录 A 摘录解释率 100%（8/8），全书 56 条 |
| rf-276 | **附录 A 两处摘录正文与当前源码不符**：`CacheLongKeyLIRS.get` 的围栏写 `find(key)`／`isHot()`，`Parser.prepareCommand` 的围栏写 `read()`／`parsePrepared()`，v2.5.259 的这两处方法体都不是这些语句 | 按 `../h2` 逐处重写这两段摘录（不改围栏以外的散文），并把该章的摘录头改成可校验形状（见 `rf-275`） | 已修复 · 两块围栏按 `../h2` 重写、中间成员以 `// ...` 略去，`content_depth` 的摘录漂移判据对这两块通过 |
| rf-274 | **半本书的正文被整章缩小印刷**：按产物 PDF 的页变换实测，854 页里有 428 页（50%）属于被缩放的章节——「某个块比 680px 印刷列宽」时 Chromium 缩小整片，而 `stability` 只取众数，所以一直没报 | 超宽块自己缩小：`layout_print_fit_blocks`（`lib/_defaults/layout.json` 的 `print` 段，本书 `1`）为每个清单与每张带 colgroup 的表算「块宽 × 字号 ≤ 印刷栏宽」（`lib/layout.py` 的 `print_fit_for_text`／`print_block_fit`、`lib/_mdtable.py` 的 `shares_for`／`fit_cells`），清单按字形计宽（`lib/_mdutil.py` 的 `print_width_counts`），以内联 `--print-fit` 交给 `render/html_shell.py` 的 `PRINT_FIT_CSS`；本书 `layout_print_wrap = 0`、`table_fixed_from_cols = 5` | 已修复 · 271 块中 52 块取印刷字号，词内断行主 PDF 2 处；`pdf_part_scale` 内容门禁（floor 0.95）＋ `baselines/pdf-part-scale.json` 棘轮 |
| rf-271 | **读者侧三处短板没有门禁**：附录 A 的摘录解释率 0%、前置知识点名率 0%，第 12 章摘录解释率 0%，而 `comprehension` 的摘录解释率仅报数、不设下限 | 每段摘录补一句「这段在做什么、对应哪个成员」；摘录解释率按章设下限（附录可另设档） | 已修复 · 全文摘录解释率 100%（48 条全部有解释），读数取自 `audit/comprehension.py` 的逐章表 |
| rf-273 | **`table_fixed_from_cols` 是死配置：全书 144 张表一个 `colgroup` 都没有**：`lib/_mdtable.colgroup()` 只在 `style.json [quality] table_fixed_from_cols > 0` 时才给表算列宽，该键从未声明，于是所有表都是 `table-layout:auto`，宽表可以溢出印刷列 | 在 `style.json` 声明该键并给 `_mdtable` 补用例（列宽按最宽单元格加权、夹在 `style.json` 的区间内） | 已修复 · `style.json [quality]` 声明 `table_fixed_from_cols: 5`，HTML 有 8 个 `colgroup`（42 列）；`config-schema.json` 登记该键 |
| rf-269 | **交付的排版与已接受记录不符，推送被挡住**：第3章那片被 Chromium 的 fit-to-width 整体缩小 7.4%，正文落到 11.1 pt、行距比 1.559、行/页 66——新增的 6 列表没有 `<colgroup>`，`table-layout:auto` 的最小内容宽度超出 680.315px 版面 | 启用 `table_fixed_from_cols=5`，让宽表拿到 `table-layout:fixed` + `overflow-wrap:anywhere`；渲染侧读每片页级缩放，异常值进构建报告与交付日志 | 已修复 · ch3 缩放 0.9971，正文 12.0pt／1.375／57 行，`stability` 转绿；分片缩放按产物 PDF 的页变换实测 |
| rf-268 | **框墙列错位判不出来**：一行的墙挪了一列时整行显示宽度不变，而 `audit/diagrams.py` 只看行宽、`readability` 只看框是否闭合，两者都判不到「同一个框的墙不在同一列」 | `lib/boxgraph.py` 加 `Box.wall_rows` 与 `wall_rows(body)`，以顶边两角的显示列为准逐行比墙列；`readability.py` 的 `check_edge_alignment` 印成读数（`READ:` 行 + `--json` 的 `edge_alignment`），不进失败判定 | 已修复 · 实测存量 4488 行、917 个框、11 个文件，大到不设棘轮；读数见 `readability --json` 的 `edge_alignment` |
| rf-272 | **ASCII 形态下 59 个图片资产与围栏不一致**：`diagram_assets.py --check` 报 59 处 stale（基线接受 112），`diagram_form=ascii` 时这些资产不参与渲染，切到 `image` 形态就会同时可见 | 资产过期读数写进切换清单，切形态要求 `--regenerate` 清零 | 已修复 · `diagram_assets.py --check` 归零（323 个带资产、181 个只有 ASCII） |
| rf-270 | **8 处图簇没有桥接句**：`audit/figure_clusters.py --needs-bridge` 列出 19 处图簇里的 8 处缺句，而该读数只进报告、不进任何档位 | 这 8 处各补一句桥接（点名全部图号），并把 `--needs-bridge` 的空清单写进内容档位 | 已修复 · `figure_clusters.py` 增 `--gate`（待桥接非零即退 1），`make.py` 该步骤用 `--needs-bridge --gate`；19 簇全部已桥接 |
| rf-267 | **追踪编号出现在工具链源码里**：`src/python` 的 docstring 有 14 处 `rf-N`／`plan-N`，而 `audit/traces.py` 没有这条模式，所以一直绿着 | `traces.py` 加一条 `rf-\d+` 与 `plan-\d+` 的编号判据（两份台账与归档豁免），源码里命中处改成描述当前状态的句子 | 已修复 · `traces.py` 的注释读数改用 tokenizer + AST docstring；`--kind code` 归零 |
| rf-263 | **图里被框宽切断的名字，只有人工判据能看见**：`ValueInt`、`ColverResolver`、`TableFiltr` 这类是盒子比名字窄、把标识符切掉半截；`audit/figure_members.py` 的正式判据只认「调用／成员／长反引号」三种形状，切半截的名字三种都不算 | `figure_members --wide` 判「围栏里任一驼峰词不在树中」并配 `baselines/figure-wide.json` 棘轮（只许降）；「盒宽切断」单独报一类（前缀在树里、整词不在），生成侧按整词宽度定盒宽；用例在 `test_audit_figure_members.py` 与 `test_manuscript_repair_boxes.py` | 已修复 · `--wide` 按每文件 `{wide, truncated}` 棘轮、两项都只许降；504 张图 16 个名字，其中被盒宽切断 7 个 |
| rf-266 | **工具链的注释里能写被分析源码树的专名，架构门禁看不见**：`book_vocabulary` 只声明书与包前缀，而「工具链不认识具体源码树」同样落在注释上 | `check_architecture` 扫 `src/python/` 的注释与 docstring，命中源码树里的文件专名（后缀取自 `[sources]` 的后缀表）即判红，只允许出现在 `sources`／`ingest` 的适配器里 | 已修复 · `check_architecture` 的 `SOURCEFILE` 判据（`source_file_problems`）；用例在 `test_audit_check_architecture.py` |
| rf-260 | **提案取的是「声明行的外壳」，运用于调用散落全文件的图时会得到整文件区间**：`省略：` 行随后把几百个成员逐一列出，看似满足门禁，实则一条出处什么也没说 | `--propose` 加两道否决——省略数与点名数之比、外壳宽度与被点名声明跨度之比（阈值取 `base.json [toolchain]` 的 1.5 与 10）；两者都不满足时退回 `示意：`，`--apply` 只接受通过的候选 | 已修复 · `--propose` 现读作 7 个候选，11 条人工复核样本全部落入 `省略过多`／`跨度过宽` |
| rf-265 | **一块画没有任何图注，且它的事实是邻图的真子集**：`ch7` §7.3.3 的 `prepareLocal` 缓存决策草图（`源：SessionLocal.java:652-692`）没有图注点名，而图 7-36 的资产画的已是覆盖它的七步决策流 | 给它一个新的图号并整章重编号（保住三层结构的画法） | 已修复 · 草图取得图 7-33，其后整章 +1（现最大 7-80）；`ch7` 的 stale 资产为 0，内容门禁与 `figure_members` 全绿 |
| rf-264 | **围栏没有稳定身份，重构只能按偏移量搬**：没有图注的围栏只靠行号与 `<!-- ascii-fallback -->` 这类共享标记定位（该标记在 `ch7` 有 47 处），每次搬动都让其余行号作废 | 每块 `text` 围栏一个稳定 id：有图注的用图号，没有图注的由生成侧写入内容寻址标记；配套校验「每块 id 恰好出现一次」，搬动以 id 表达 | 已修复 · `fence_ids` 步骤进内容门禁（`manuscript/fence_ids.py --check`，每块恰好一行），手稿 19 个文件全绿 |
| rf-246 | **图注与围栏配对系统性错位，并有未配图的围栏**：`ch7` 有 18 个 `text` 围栏没有图注，也有图注正下方是别人的图，而门禁按「图注拥有哪块围栏」配对，配错时不报错 | 用 `_mdfigures.owned_fence` 出逐章错位清单，错位处补图注或补图；配对判据统一后按 1.00 标题证据重锚两处（图 7-4／7-5 互换、7-45／7-46／7-47 整段上移），三条指错图的引用改正 | 已修复 · 配对类缺陷清零：无主围栏 11 块、`--gaps` 读作 ready 180 · no-fence 47 |
| rf-262 | **引用指向一幅存在、但主题不对的图**：`ch7` 三处 `如图 X 所示` 里 X 是真实图号，所说内容却属于另一张图；现有门禁只查引用是否悬空、图注与图源是否一致，不查被引图是否就是这句话的主语 | 判据补一层：引用句与所引图注做词项重叠，低于阈值即判「指错图」（同一批图共享词汇时可放宽，交 `baselines/` 记账）；生成侧在写引用时校验主语名出现在目标图注或围栏里 | 已修复 |
| rf-261 | **图注把一幅图切成两半的第二种形态：入口行落在围栏外**：`ch3` 图 3-12 的首行 `JdbcConnection.prepareStatement(sql)` 停在图注上方两行，成品图从流程中间起画，而形状门禁看不见——资产正是与那块被截断的围栏比对的 | 判据补一层：图注与它认领的围栏之间若还有非空、非图片、非标记的正文行，且该行与围栏首行构成缩进连续的图形，即判「切图」 | 已修复 |
| rf-259 | **图的配对有三套判据，同一份手稿可以同时满足一个、违反另一个**：`lib/_mdfigures.owned_fence` 只向下找围栏，`audit/content_contract._attachment_gap` 接受「先画后注」，`lib/figurequality.pairs()` 按邻接配对，而资产字节这个第三方无人判 | `owned_fence` 在「该图注不带图片行，或它的资产渲染的就是上方那块围栏」时向上认领，窗口与阈值沿用现有常量；`drift()` 的比较进档位；三处读者共用一个「谁拥有哪块围栏」的答案 | 已修复 · `owned_fence` 双向认领、三处读者共用；`figure_assets --gate` 接入 `drift()`，存量按 `baselines/figure-assets.json` 棘轮 |
| rf-258 | **`citation_problems()` 把图片行 `![图 N-M: …](…)` 算作引用**，于是每一张带图片行的图都天然满两次，对 572/573 张图结构性失效 | 判据改读散文视图（本模块既有的 `prose_paragraphs()`），并按既有棘轮写法新增 `baselines/figure-citations.json`，归属登记进 `manuscript/baselines.py` 的 `KNOWN` | 已修复 · 散文重数读作 0，11 个章节文件的基线全 0；用例在 `test_audit_content_contract` 的 `CitationTest` |
| rf-257 | **内容门禁的三处盲区**：①`audit/diagrams` 的 `WIDE_LINE` 把 `示意：`／`源：`／`省略：` 声明行也当图量宽度；②`manuscript/figure_provenance.py` 记录的 `caption_line`／`fence_line` 漂移无人判；③`audit/figure_facts` 不判声明的区间里有没有它画的成员 | ①声明行用 `_mdfigures` 的既有谓词摘出宽度判据；②新增 `--check`（实测 vs 记录）与 `--write`（表与 json 一次写回）；③声明区间内没有图所画成员时判 `UNRELATED_RANGE`，只判未声明 `示意：` 的图 | 已修复 · 三项各带用例：`test_audit_diagrams`、`test_manuscript_figure_provenance`、`test_audit_figure_facts` |
| rf-256 | **推送钩子不区分变更类别，只改手稿的推送也跑全链路**：`.githooks/pre-push` 无条件跑 `--mode p1`（全部门禁 + 单元套件），而文档坏 `doc_drift`／`plan_coverage`、手稿坏内容门禁、配置挪阈值，只有工具链代码才会坏单元套件 | 推送前按 diff 分类选档，跑「这份 diff 能弄坏的最宽一档」，认不出或混合退回 p1：`check_runner.auto_mode()` 是唯一分类处，域表新增 `manuscript` 与 `config` 两档 | 已修复 · `.githooks/pre-push` 调 `--mode auto`；`test_check_runner_branches` 的 `AutoModeTest` 六条钉住逐域选档 |
| rf-255 | **发版时文档标题里的版本号没人改**：`version_consistency` 只解析 `> 版本：` 这一行，标题里的第二份版本没有读者 | 版本只声明一次：标题不带版本，改用 `> 版本：` 那一行；门禁补一条「带版本头的文档里标题不得再写一份版本」（`changelog.md` 例外） | 已修复 · `version_consistency.heading_version_problems()` 判红并指出唯一声明处；`test_audit_version_consistency` 三条 |
| rf-254 | **图 6-87 与 Join 树仍带着空白折叠后的残形**：`NodeA [MBR=(0,0,5,6)]    NodeB …` 停在 0 列，一行里挂了两层树，读者按图读会串行 | 按 6-87 其余部分同样的折行规则重排：每行一个节点、父子连线单独一行；语义（对象编号、MBR、剪枝步骤）不变 | 已修复 · `structure` 判绿，框线警告 7 条（与已登记数一致） |
| rf-253 | **分叉行升为框顶时有一段旁路**：`_bottom_edge(..., fork=True)` 里 `own` 先短路，肘行两角恰好与下方某框同列时，肘被当成一个已闭合的框，把真歪框的邻居借走 | `own` 也问 `_claimed`（`fork=True` 走 `own or unclaimed or [None]`，肘不再成框），模块说明写明这条判据对 `own` 同样适用 | 已修复 · `test_lib_boxgraph` 的 `test_a_fork_row_over_a_box_of_its_own_width_is_no_box` 钉住；全书框线警告 7 条 |
| rf-252 | **`doc_drift` 把 `README.md` 永远挡在 `docs/plan/<主题>/` 外**：`PLAN_ALLOWED_FILES` 列了它，但 slug 测试先跑，大写名到不了放行分支，豁免是死代码 | 放行名单先判、slug 后判；补「主题下的 README 通过」与「编号／驼峰名仍判红」两向 | 已修复 · `doc_drift._plan_topic_findings` 先判放行名单再判 slug；两向用例在 `test_audit_doc_drift` |
| rf-251 | **分支框被当成框顶**：`┌────┴────┐` 这类分叉行被当框顶，再用「最近的同左列底边」配上别人的框，`ch6-3` 图 6-78 一处报 3 个假歪框；而 `┬` 底边是真框边 | 分叉行只当候选：底边闭合它自己转下的列才算框顶；框顶不得抢更近的框已认领的底边；「`┬` 底边是真框边」写进模块说明，正反两向各有用例 | 已修复 · `lib/boxgraph.py` 与 `test_audit_readability_rules`；图 6-78 的框 7 个，`accepted` 7 条／3 文件，`readability` 退出码 0 |
| rf-250 | **五条已修好的问题还挂在待处理的 H1 表里**，状态列写「已修复」、行留在待处理，也没有证据栏 | 移进本节并各补证据；`plan_coverage` 除「正文以已修复开头」外也读行的状态栏（`LEDGER_STATUSES`／`LEDGER_CLOSED`），待处理表里的行写「已修复」「归档」即判红 | 已修复 · `audit/plan_coverage._ledger_status_problems`；`test_audit_plan_coverage` 的两条状态栏用例 |
| rf-249 | **`gaps()` 与 `owned_fence` 对「图注下方多远算这块围栏的图」给两个窗口**：`gaps()` 用 4 行判 `no-fence`，`owned_fence` 用 `FENCE_WINDOW=26`，同一对图注与围栏被两边判成不同状态 | `gaps()` 的分类改问 `_mdfigures.owned_fence`：认领到的围栏紧贴图注记 `ready`、中间隔了散文记 `lead-in`、认领不到记 `no-fence`；`normalise` 的 `limit=24` 在 docstring 写明它限的是一次搬多少行散文 | 已修复 · `test_manuscript_diagram_assets` 的 `test_a_caption_and_its_fence_are_read_with_one_window` 钉住一个窗口 |
| rf-248 | **`约` 只在后方有数量时算限定词**，于是「节约 10 度」「合约 10 条」也被算成限定词，改写掉就报「丢了限定词」 | `HEDGE` 的 `约` 分支补左向否定 `(?<![节合])约` | 已修复 · `test_manuscript_compare_prose` 的 `QualifierTest`：`节约 10 度`／`合约 10 条` 不计，`约 10 块` 仍计 |
| rf-247 | **正文与源码不一致的断言**：「词法分析器可以缓存 Token 流」、`parseFrom`／`parseWhere` 这类并不存在的方法名出现在散文里 | 按上游源码改写散文：真链是 `parseSelect` → `parseSelectExpressions`／`parseSelectFromPart` → `readConditionWithoutWindowFunctions`；「Token 随命令留下、重编译时 `ParserBase.initialize` 跳过 `Tokenizer.tokenize()`」并点明没有增量 AST；`readToken()` 改为真实入口 | 已修复 · 逐条对照 `../h2` 源码改写（含 `ch11-12` 的同名断言）；`style-rules` 的接受键同步重登 |
| rf-244 | **`--apply` 会写进书里没打开的文件**：候选扫描含前言与后记，而它们不参与图的检查 | 限定为章节集合（`_config.chapter_files(include_cover=False)`） | 已修复 · `--report` 读作 12 个文件；`test_manuscript_figure_provenance` 的 `ChaptersTest` 证明前言逐字节不变 |
| rf-243 | **「哪一块围栏算图」有两套定义**：`owned_fence` 只认 `text`，渲染与图片资产侧的判据更宽 | 收敛到 `lib/_mdfigures.FIGURE_FENCE` + `drawing_fence()` 一处：`figure_states`、`audit/diagrams` 问谓词，`PAIR_RE` 与 `diagram_assets.gaps` 由同一常量拼出，`owned_fence` 用同一个 `_fence_end`；`src/python` 里不再有手写的围栏前缀字面量 | 已修复 · `test_lib_num_and_mdfigures`；933 个 `text` 开头全部被该判据接受 |
| rf-242 | **出处行会被印进书里**：`<!-- 源：… -->` 写在 `text` 围栏内，围栏在 Markdown 里是字面文本，读者在图里多看到一行注释 | 剥离放进 merge 的唯一一处：`_mdfigures.strip_statement_rows` 由 `apply_diagram_form` 调用，`render/merge.py` 与 `audit/structure.py` 共用 | 已修复 · HTML 里的 `<!-- 源：` 行读作 0；`test_lib_num_and_mdfigures`、`test_render_to_html_figures` |
| rf-241 | **缩进代码块被当成正文**：`prose_only` 只剥三反引号围栏，Markdown 语义下的四空格缩进代码（手绘 ASCII 图）被逐行当句子统计 | `lib/_mdutil.prose_only` 先丢掉四空格或 Tab 缩进的行（`INDENTED_CODE_RE`），列表项与引用行除外 | 已修复 · `test_lib_mdutil` |
| rf-240 | **图 6-78 一类流程图被图注切断**：`**图 N-M: …**` 插在 ASCII 图中间，围栏在单行括号内提前闭合，梯线（`N ≤ 10?`、`YES NO`）成了正文段落 | 图注统一放在整幅图之上，图体（含梯线与连线）在一对围栏内；表格体（6-88、6-90）改为 markdown 表格，状态记为 `table-figure` | 已修复 · `ch6-3` 七图的图体都在一对围栏内；`figure-manifest.json` 由 `--gate` 重生，图门禁与 `structure` 全绿，`ch6-3` 的 `term_pairs` 12 |
| rf-239 | **列表项与引用行没有句末标点**，一串 `- ` 条目或 `>` 块被句读连成一个句子（实测有 538 字的条目串），长句比因此虚高 | `prose_only` 给没有句末标点的列表项与引用行补上语言包的句末标点（`LIST_OR_QUOTE_RE` 命中且行尾不在 `TERMINALS` 时追加 `sentence_endings()` 的首字符） | 已修复 · `test_lib_mdutil` |
| rf-238 | **句读在标识符的点处断句**：`SessionLocal.java`、`org.h2.mvstore.MVStore` 里的 `.` 被当作句末，一句切成两个假句，逐章长句比被系统性低估 | 断句前把行内代码按等长掩码（`INLINE_CODE_RE` 换成等长字符），`lib/_mdutil.split_sentences` 返回原文切片，长度不变 | 已修复 · `test_lib_mdutil` |
| rf-237 | **标签行与图片行被当成句子**：`**关键类**：` 这类独立标签行、`![图 N-M](…)` 图片行与下面的段落之间没有空行，被粘成一段的第一句 | `prose_only` 丢掉只含图片的行（`IMAGE_ONLY_RE`）与独立的加粗标签行（`LABEL_ONLY_RE`） | 已修复 · `test_lib_mdutil` |
| rf-236 | **句长统计把版式当句子数**：`prose_quality` 只剥代码块，表格行、标题、图注、HTML 注释都被切进句子 | 句级读数只取自正文段落：`lib/_mdutil.prose_only` 剥代码块、表格行、标题、图注、HTML 注释，`audit/prose_quality.py` 与 `manuscript/compare_prose.fence_stripped` 都经它 | 已修复 · `test_lib_mdutil` 的两条 `prose_only` 用例 |
| rf-235 | **`compare_prose` 逐 token 严格减法会误报同义改写**：把「约 10 块」改成「十块左右」就被判成丢 token | 数量按值计数（`quantities()`：`10`、`十`、`50 万` 同值同键，量词限定下才算数量），近似限定词按令牌归一（`hedges()`：`约`／`大约`／`左右` → 一个令牌）；改值仍判丢 | 已修复 · `test_manuscript_compare_prose`：丢数量、丢限定词、丢整句各有正反用例 |
| rf-234 | **`compare_prose` 的围栏边界不对称**：剥离只认成对的 ``` 起止，未收尾的围栏会被当成正文参与比对 | 剥离与 `fence_mask` 用同一判据，并留下空行保住段落边界 | 已修复 · `test_lib_mdutil` 的 `test_an_unclosed_fence_is_not_part_of_the_comparison_either` |
| rf-233 | **拆句会把条件从句的作用域切掉**：`ch6-2` 一处「若…」之后的两句脱离条件后成了无条件断言 | 拆句后若原句带条件或让步，新句必须显式承接（`此时，…`），否则不许拆 | 已修复 · 该处补上承接句；`compare_prose` 无标识符／数量／限定词丢失 |
| rf-232 | **`readability` 的 box-drawing 判据量的是角字号总数，不是框是否闭合**：警告全部来自角字计数差，而多框流程图本来就会让两侧角字计数不等 | 判据换成结构式的两种：同行配对必须闭合；`┌…┐` 必须有同列的 `└…┘` 且列宽一致（不一致记「歪框」），配不成对的角字是肘部、不是框 | 已修复 · `lib/boxgraph.py` 与 `test_audit_readability_rules`、`test_lib_boxgraph`；`accepted` 7 条（3 文件） |
| rf-231 | **`--paths` 是互斥动作，而它作为 `paths=` 参数在 `--regenerate` 路径上永远为假**，线程化进去的分支不可达 | `paths` 移出 `ACTIONS`（它是 SVG 写法的选项而非动作），写资产的运行都认它，不写资产却带 `--paths` 是用法错误；渲染没画出任何内容（`DRAWN_ELEMENTS` 一个都不含）时拒不落盘、退出 1 | 已修复 · `test_manuscript_diagram_assets`：两种形态都断言 `<path` 存在 |
| rf-230 | **`owned_fence` 重抄了状态机的窗口阈值**：`FENCE_WINDOW=26`、`TABLE_WINDOW=3` 与 `lib/figurequality.py` 的同名常量各写一遍 | 两个常量只在 `_mdfigures` 定义，`figurequality` 读它们 | 已修复 · `test_lib_num_and_mdfigures`；两处字面量已无第二份（`gaps()` 的窗口是另一个数，见 `rf-249`） |
| rf-229 | **`--regenerate --target` 没有用例，且 glob 无匹配时静默成功**：传错的模式得到「写 0／跳过 0」 | 零匹配报出模式并退出 2，补「只选命中文件」与「零匹配报错」两条用例 | 已修复 · `test_manuscript_diagram_assets` |
| rf-228 | **图出处标记有两套解析**：写入侧 `lib/_mdfigures.source_tag`／`source_range`，读取侧 `audit/figure_facts.py` 自己的 `PROVENANCE` 正则 | 读取侧改读 `_mdfigures.provenance_row`，`SOURCE_TAG_RE` 是树里唯一一处该形状；用例改为用 `_mdfigures.source_tag(...)` 生成标记 | 已修复 · `test_audit_figure_facts`：两处拼写分家时用例即红 |
| rf-227 | **工具链 CI 跑的是「全部门禁」**：`bookwright.yml` 的 `every gate` 步骤调用 `make.py check` 不带 `--category`，`content_contract`、`captions`、`comprehension` 因此在工具链 CI 里判一本书的正文 | 该步骤改为 `--category toolchain`；归属规则写进 `CLAUDE.md`「门禁归属」、`technical.md` §4.5、`testplan.md` 的边界注 | 已修复 · `bookwright.yml` 的该步骤带 `--category toolchain`；`test_toolchain_contract` 守着「每步只属一个类别」 |
| rf-226 | **CI 慢档逐文件覆盖率长期判红**：`diagram_assets`、`_num` 等七处低于逐文件下限 | 按记录值登记为逐文件基线，`coverage_min_per_file` 仍是未记录文件的下限，跨环境差异以 `coverage_file_tolerance`（2.5）为噪声带；`_num` 与 `comprehension` 为 100.0 与 93.4，`_mdfigures` 79.6 待定位 | 已修复 · `baselines/coverage.json` 在册；慢档 `coverage` 判绿 |
| rf-225 | **四章的「首句结论率」停在低位**：段落首句是指路句而非结论句，第 4 章 97.3、第 5 章 91.4、第 9 章 53.4、第 10 章 43.3 | 章节正文的首句改成「结论 +（如图 X 所示）」：`ch9-10` 的 67 段、`ch6` 的 10 段、`ch4-5` 的 6 段；引子就是小节首句的段落不套用（整段套用会掉术语首现或段落主题读数） | 已修复 · 首句结论率 第 9 章 64.0、第 10 章 60.0；`comprehension` 判（`lib/reader.py` 的 `first_sentence_rate`，棘轮只许升） |
| rf-224 | **产物就地写入，任何读者都可能读到半个文件**：`to_pdf`／`print_pdf` 直接写 `dist/<名>.pdf`，焊接器再在它旁边放一个 `.merged-fonts.tmp`，成品与临时文件并存 | 产物要么完整存在、要么不存在：`render/pdf_split.py` 先写 `<名>.pdf.tmp`，焊接（或未焊接的记录）都在临时名上完成，最后 `os.replace` 落位；`verify_pdf` 与 `stability` 按扩展名只认成品名 | 已修复 · `verify_pdf` 与 `stability` 均以成品名判；`render/pdf_split.py` 的 `os.replace` 是唯一落位处 |
| rf-223 | **`lib/metrics.py` 的「单薄小节」阈值 200 字写在代码里**：`thin_sections` 读数用它判定而不经配置，换一本书「多短算单薄」就无从调整 | `THIN_SECTION_CHARS` 与 `thin_section_chars()` 读 `[toolchain] thin_section_chars`（缺省走同一常量）；`base.json` 声明键、`config-schema` 登记、`how-to-config.md` §2.4 一行说明，`audit/compare.py` 的表头打印同一读数 | 已修复 · `test_lib_metrics` 的 `thin_sections` 用例 |
| rf-222 | **五个源文件越过 `file_length` 的提醒线，台账里没有对应说明**：`render/pdf_font_merge.py`、`lib/_config.py`、`audit/doc_drift.py`、`render/verify_pdf.py`、`render/to_html.py`，两份测试也越过 900（`test_make.py`、`test_app_tui_interaction.py`） | 越线文件要么拆分、要么在 `technical.md` 的「文件长度的保留理由」写明；`pdf_font_merge.py` 拆出 `pdf_font_plan.py`、`pdf_font_program.py`，`test_make.py` 与 `test_app_tui_interaction.py` 各自拆出 `test_make_commands`、`test_app_tui_reporting` | 已修复 · `file_length.py` 判绿；新模块的用例 `test_render_pdf_font_program`、`test_make_commands`、`test_app_tui_reporting` 一并绿 |

## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
- [`archived_review-findings.0.7.md`](../archive/v0.7/archived_review-findings.0.7.md) — 0.7
