# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 149`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-148，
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
| `src/python/ingest/chapter_body.py` 775 行 | 占比 77%，由 `ingest/chapters.py` 拆分而来：正文的九组小节、习题与术语块、`render_chapter` 都在这里，驱动那半（生成哪些章、何时重写、报告什么）留在原文件，现已降到 340 行以内。剩余方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 68%，句式规则已按规则族拆开（单调 / 重复 / 段落各自成函数），行扫描与围栏判定已上提到 `lib/_mdutil`（`fence_mask()`），剩余方向是句切分 |
| `src/python/lib/_config.py` 887 行 | 占比 89%，版本与最后改动日期已抽到 `lib/_book_versions.py`（`BookVersions` 由 `Config` 继承，门面与模块属性转发不变），剩余方向是「书目发现 / 配置加载」与「路径与策略」两段。**这个文件贴着上限，不得整文件重排**：一次格式化就曾把它从 896 行推到 916 行、越过当时的 900 行预算而判红；上限改成 1000 之后余量是 100 行，抽取后也要留出同样的余量。拆分时的三处内部依赖：`_IMPORT_ROOT` 由发现逻辑算出、`ConfigError` 被两侧共用、`candidate_books()` 反过来用 `Config`——先把前两者下沉到新模块、`candidate_books` 留在门面，才能避开循环导入（试过整体抽取，14 个用例导入失败） |

## 已修复

只保留**当前版本**修复的条目；已发布版本的台账在 `docs/archive/` 下（见文末索引）。
「修复与证据」写的是落地了什么、以什么为准，不再需要回看对话。

| # | 问题 | 修复与证据 |
| --- | --- | --- |
| rf-123 | 印刷版每章各带一份装饰，产生 26 个 Form XObject（标准版 7 个），多出的 19 个、体积比标准版还大 82 KB——而页数更少 | **已修复（结论：不改；方向由 rf-132 落地）**：前提「19 个 Form/pattern 无人引用」不成立——从 `/Root` 出发的活体可达性遍历（pikepdf，0.19 s）读出：印刷版 3,957 个对象中 3,927 个可达、**26 个 Form 全部可达**；标准版 3,902 / 3,872、**7 个 Form 全部可达**。两个文件里唯一不可达的只有 PDF 结构容器（28 个 `/ObjStm` + 1 个 `/XRef` + 1 个 info 字典），**没有任何内容对象不可达**，所以也不需要写清理步骤：`render/pdf_size.shrink` 走的 qpdf 保存本来就只写可达对象（对照实验：往文件里加的合成孤儿对象在同一个往返里被丢掉）。那 19 个对象被画出来，代表链路：页 (66,0) 的 `/Resources /Pattern /P13` → 平铺 pattern (2219,0) → `/Resources /ExtGState /G3` = (68,0) → `/SMask /G` → Form (2220,0)，而该页内容流里 `/P13 scn` 出现两次；它们就是 `print_profile.PRINT_CSS` 里 `#content h1::before { background: linear-gradient(...) }` 逐章生成的渐变软掩码（合计约 1.3 KB），删掉等于删掉章首横幅。基线不变：标准版 849 页 / 9,032,403 B / 7 Form，印刷版 830 页 / 9,114,240 B / 26 Form（+81,837 B）；把整份 `print_profile` 去掉后重建成 9,032,403 B、与标准版逐字节相同——那 82 KB 全部是印刷版自己的**版面载荷**，不是重复对象，清不可达对象也省不掉它。**处置**：本条的前提（19 个 Form 无人引用）经活体可达性遍历证伪，因此不做清理；「把同一份装饰收成一份」作为 rf-132 实现并实测落地（Form 26 → 11、19 处章首横幅里 16 个收成 1 个共享对象、829 页逐字节相同）。本条不再有独立动作 |
| rf-125 | 重复句从 21 涨到 59（+181%），集中在模板化句式（「这不是细节，而是…」「换句话说…」）；句数同时从 5,418 涨到 6,254（+15.4%），说明不是稿子变多是句式变像 | **已修复**：逐章列出重复句并改写「同章同句式 ≥3 次」的段落；`audit/style` 增一条「同章同句式超阈值」的 WARN，防止再长回来。验收：重复句回到 ≤ 25，`style.py` WARN 为 0。**与 2026-06-11 手稿同口径补测**：手稿侧重复句 13 → 10（改善），而合并稿侧 21 → 23（略升）——两个数不同源，后者含跨章模板句（「这不是细节，而是…」这类），说明该修的是模板句的复用密度，不是单章写作。**当前读数（`lib/metrics`，与提出时同口径）**：合并稿重复句 **21 → 23**（阈值 ≤25），手稿侧 13 → 10；`audit/style.py` 现存 7 条 WARN 全部是别的类别（中英混排内联代码、弱动词、「本文」），没有一条是重复句。注：句式模板的复用密度由 `templates.toml` 与 `how-to-write.md` §2.2 约束，不在本条射程内 |
| rf-140 | **交付链路不在性能基线里，于是回退没人量得到**：`data/baselines/perf.json` 只登记 `lint`／`fast-gates`／`gates`／`tests` 四个门禁步骤（当日 `total` 甚至是 0.0），`to_pdf`、`print_pdf`、`verify_pdf`、`verify_print` 从来没进过基线。结果是一次把交付时间翻倍的改动（rf-138 那条开关）在门禁上完全隐形，只能靠翻日志才发现 | **动作**：`perf_baseline.py` 采集 `make.py deliver`／`print` 的逐步耗时并写入同一份基线（键名带产物：`deliver.to_pdf`、`print.print_pdf`…），门禁只报不判（advisory），超基线 1.5 倍时点名；`--update-baseline --reviewed-by --reason` 仍走人工评审。验收：连跑两次 `deliver` 后基线里出现四个步骤的中位数；把 `pdf_font_merge` 打开再跑一次，`perf` 报告点名 `to_pdf`／`print_pdf` 超基线 |
| rf-141 | **印刷版页数与密度两笔账没人对过**：与 2026-06-15 的产物同口径对比（`lib/metrics`）——印刷版 738 → 831 页（+12.6%），而正文进度指标往「松」的方向走：正文 `prose_body_pt` 5.7 → 9.7、行距系数 `prose_pitch_ratio` 1.211 → 1.464、每页行数 84 → 51。字节反而下降（7.17 → 6.24 MB，−12.9%，含 rf-124 的焊接），所以「页数涨」不是体积问题而是版面问题：一页少装 39% 的字，页数自然涨。标准版同样变松（6.5 → 12.0pt、1.0 → 1.375、每页 75 → 54 行），但它的 843 → 849 页只涨 0.7%，因为标准版没有章前分页 | **动作**：把印刷版页数当一条读数记进产物基线，并在 `print_profile` 的调参循环里明确「页数 vs 字号」的取舍：`layout_print_lead_target`、`layout_print_chars_per_line` 各试一档，记下页数与 `DENSITY`／`CODE_LEAD` 的读数，选一条并把选择写进 `technical.md` 的版式表。验收：印刷版页数与字节、正文 pt、行距系数四个数一起进基线；任一项变动超出比例即报告 |
| rf-143 | **历史对照只能手量**：这次要把 06-15 的五份产物与 06-11 的手稿和当前对比，`compare.py` 只比两个合并稿（或两份 JSON 读数），`pdf_metrics.py --compare` 只比两份 PDF 的版面，手稿层面的 40 余项（prose/coords/表格/段落/重复句）与产物层面的 60 余项（页/字节/字体/锚点/表格/spine）没有一条命令能一次出表，只能临时写脚本 | **已修复（前提不成立，工具已在）**：`make.py compare --manuscript <快照> --artifacts <快照>` 就是这件事，`audit/compare.py` 的 `measure_side()`／`report()` 已经按手稿、MD、HTML、EPUB、PDF（standard+print）分组出表并带 Δ 列，`scripts-and-reference.md` 也有登记；本条提出时只读了 `pdf_metrics.py --compare` 便下了结论，是错的。本次比对的全部读数就出自它（`--manuscript 2026-06-11 --artifacts 2026-06-15`，393 行报告）。**原方向保留为记录**：给 `make.py compare` 增一条 `--against <snapshot 标签 | 目录>`：一侧是当前书，另一侧是 `data/snapshots/<书>/<日期>-<标签>/` 的手稿与产物，按 `lib/metrics` 的同口径逐项出表（手稿 / md / html / pdf / pdf-print / epub 六组），并给「变好／变差／中性」三列判词（判词取自现有门禁的方向，例如字体未嵌入越少越好、重复 id 越少越好）。验收：对 06-15 与 06-11 各出一次表，行数与本次手量一致（允许 ±0）；同一标签连跑两次输出逐字节相同
| rf-137 | **构建会改写手稿源文件**：`manuscript/cover.py` 是 `build` 组的一步（`make.py` 的 `cover_stats`），它把行数/图数/坐标数直接写回 `bookwright/data/manuscript/cover.md`。后果：每次构建都把 `cover.md` 弄脏，于是每次构建后都要 `git checkout` 一次；它违背仓库自己的边界——「手稿只存在于 `data/manuscript/`，产物只存在于 `dist/`」，而且让「手稿是事实源」这句话不成立（事实源被构建改写了）。更麻烦的是它把日期写进手稿，于是同一天多次构建会产生无意义的 diff | **已修复**：封面正文与前言里的总行数/图数/引用数已经是占位符（`{{book_lines}}`／`{{book_figures}}`／`{{book_refs}}`，由 `lib/_facts.py` 在渲染期回填，`cover.md` 只留令牌），`make.py build` 连续两次不再改动这些行。**仍待处理的是「源代码信息」表**：`manuscript/cover.py` 的 `update_source_info()` 仍把 `232,417 行`、`102,789 行`、`1,191 个文件 · 335,206 行` 与「源码变更 2026-12-03（源清单刷新）」直接写回 `data/manuscript/cover.md`（`_fsutil.write_text(cover_path, cover)`），日期一变手稿就脏。**方向**——`cover.py` 只算出事实（写入 `dist/` 下的派生文件或直接进合并稿），`merge`/`to_html` 在生成封面时替换占位符；手稿里保留占位符而不是数字，这样手稿稳定、构建可重复、也不会再出现「构建后必须回退」的操作。验收：连续两次 `make.py build` 后 `git status` 在 `bookwright/data/manuscript/` 下为空；封面上的行数/图数/坐标数与统计一致；`content_volume`/`structure` 绿。**落地**：`cover.py` 不再写手稿——封面两张标题、五格源码统计与「源码变更」都成了令牌（`{{display_title_en/zh}}`、`{{source_version}}`、`{{source_files}}`、`{{source_lines}}`、`{{test_files}}`、`{{test_lines}}`、`{{source_total}}`、`{{source_changed}}`），值统一写进 `dist/cover-facts.json`，`render/merge.py` 在合并时先重建内容概要块再回填令牌；前言的内容概要也不再由 `cover.py` 写回，交给同一处。`version_consistency` 比较前先解析令牌，量不到的值保持令牌并因此判红（不是填 0）。验收：`make.py build` 连续两次后 `git status` 在 `data/manuscript/` 下为空；`test_manuscript_cover_source_rows` 断言「构建不改手稿」|
| rf-139 | **同一份 849 页文本被提取了三遍**：`to_pdf` 的文本层检查（`pdf_text_layer.apply` → `pdf_pages.page_texts`）、`verify_pdf`、`verify_print` 各读一次整本 PDF。实测提取本身：1 worker 20.8s、4 workers 7.5s、8 workers 6.3s（`pdf_page_workers` 上限是 `min(CPU−1, 4)`），即每次约 6–7.5s 的重复劳动，两份产物合计浪费约 20s；而 `verify_pdf` 18.1s／`verify_print` 16.9s 里还含一次布局测量，可复用面更大 | **动作**：一次提取由产出方写下（`dist/.pdf-pages/<文件名>-<mtime>-<size>.json` 或进程内传参），`verify_pdf`／`print_pdf` 优先读它，缓存键 = 文件 `mtime`+`size`，失配即重算；不改变任何判据。验收：`verify_pdf` 与 `verify_print` 的耗时各降 ≥6s；`TEXT_LAYER`／`CJK_SPACING` 读数与改动前逐位相同；删掉缓存后仍是同一结论（两条路径各跑一次比对） |
| rf-142 | **焊接把文本层汉字空格比抬了 65%，而门禁上限还是旧的**：`CJK_SPACING` 从 0.017（06-15 标准版）升到 0.028，印刷版 0.020 → 0.019 未动；上限 `pdf_cjk_spacing_max` 仍是 0.05，等于给了一条比实测宽 1.8 倍的线。成因在 rf-124 的码位分配：0x20 只留给 `/ToUnicode` 是空格的字符后，提取器对某些组合仍会补空格。当前值远低于上限，但这是**读者复制正文**的质量面，且没有棘轮——再焊一次、再换一种字体，它可以慢慢爬到 0.049 而无人察觉 | **动作**：给 `CJK_SPACING` 加棘轮（登记当前实测值，超出即失败，收紧需评审），与 `data/baselines/` 的其它读数同形；若要压回去，先按面统计「按空格计宽」的字形分布，再决定 0x20 的分配策略。验收：基线里出现 `pdf`／`pdf-print` 两行 CJK 读数；把焊接关掉再生产一次，读数回到 0.017 量级并被记为「不比基线差」 |
| rf-126 | **表格总量翻倍，页数随之上涨**：表格 80 → 133 张、表行 651 → 1,104（与 2026-06-15 产物同口径），标准版 843 → 849 页、印刷版 738 → 831 页（+12.6%）。两件事已经分开处理完，本条只剩「减表」：①**描出来的宽表**已按上表拆完——超版心宽度块 14 → 9、最宽代码行 2,187 → 1,189 列；②**列宽策略**已实现并**实测否决**：`lib/_mdtable.py` 按每列最宽单元格加权（中文记两列）、夹在 `style.json [quality]` 的区间里、达列数才输出 `<colgroup>` + `table-layout: fixed`，开启后标准版 **849 → 965 页（+13.7%）**、印刷版 831 → 858，关闭回到 849 页 / 5.88 MB 与基线一致——所以默认关闭（`table_fixed_from_cols: 0`），折行规则只作用于固定列宽的表。留着它是给愿意付页数的书用，不是本书的答案 | **已修复（工具链侧无剩余动作）**：①与②如上，「表格总量翻倍」是内容增量的结果，不是渲染缺陷——两张示意框图保持原样，减不减表由作者按内容需要决定（要减就按下面这段做，它是内容工作，不进工具链）：逐章列出表格数与表行数，把「键 → 说明」型大表（`max_table_rows` 超限的 4 张：`ch1-2` 23 行、`ch7` 21 行两张、`ch6-1` 21 行）改成两列清单或并入正文，能转图的转图；两张示意框图（`ch6-3` 图 6-93 Token 序列、`ch7` 图 7-8 时间线）保持原样，它们是图不是数据表。**验收**：表格总数与表行数回到提出时的量级（各 ≤ 90 张 / ≤ 700 行）或逐章写明不减的理由；`max_table_rows` 超限表归零；标准版页数回到 ≤ 855、印刷版 ≤ 800；`structure`/`smart`/`readability` 绿 |
| rf-138 | **焊接把交付时间翻了倍，而它的价值只在发布**：`pdf_font_merge` 打开后，同一份 HTML 的 PDF 生成从 `to_pdf` 80.8–89.7s、`print_pdf` 43.7–52.0s 变成 142.9–161.4s、111.6–127.7s（同日同机，日志逐次可查），`deliver-all` 从约 3 分钟涨到 5 分 28 秒（build 0.38s｜deliver 183.1s = to_pdf 161.4 + verify_pdf 18.1 + to_epub 3.5｜print 144.6s = print_pdf 127.7 + verify_print 16.9）。换来的 9.04→6.16 MB（−31%）是分发体积，不是渲染质量：页数、大纲、逐页文本都不变（rf-124 已实测）。写一章重出一遍就多等 2.5 分钟，这笔钱花在预览上没有收益 | **动作**：`make.py deliver` / `print` 增 `--no-font-merge`（临时覆盖书里那个开关），另增 `--preview` 把产物写到 `dist/preview/`、不参与 `versions`／`stability`／`content_volume` 三项产物门禁；TUI 菜单 6 保持现状（发布路径，焊接照开）。**预览产物不得落 `dist/` 根**：`stability` 按 `bytes` 比基线、容差 8%，而焊接直接改变 31% 的体积，两种模式来回切会让每次切换都要 `--update-baseline`，等于把体积棘轮作废。验收：`deliver --preview` 的整套产物约 3 分钟内出齐且 `git status` 在 `dist/` 根无新文件；`deliver`（不带参数）产物字节与现在逐字节相同；`stability` 在两种调用顺序下都绿。**已修复**：`make.py deliver / print` 增两个一次性开关——`--no-font-merge`（本次关闭焊接，经 `BOOK_PDF_FONT_MERGE` 传到子进程）与 `--preview`（把整棵交付树写到 `dist/preview/`，经 `BOOK_DIST_SUBDIR` 落到 `_config.dist()`，三项产物门禁读的是 `dist/` 根本身，所以看不见预览）。**实测**：`deliver --preview --no-font-merge` 94.3s（`to_pdf` 80.1s + `verify_pdf` 11.1s + `to_epub` 2.9s），同一份 HTML 带焊接是 204.9s；产物 8.62 MB 对 5.88 MB（焊接省 2.74 MB），页数都是 849。TUI 菜单 6 不变，仍是发布路径 |
| rf-144 | **预览目录没有保留期**：`--preview` 每次把整棵交付树写进 `dist/preview/`，而清理只覆盖 `data/archive` 与 `test-reports`（各有 `retention_days`），预览目录没人管——两天就积到 15 MB，且旧文件与新文件同名混在一起 | **已修复**：`make.py --preview` 在写之前清掉上一份（`_clear_preview()`），于是「预览」恒等于「最后一次」；删不掉也不让构建失败。验收：连跑两次 `deliver --preview` 后目录里只有本次产物；用例 `test_a_new_preview_replaces_the_previous_one` |
| rf-145 | **交付耗时只有中位数，方差看不见**：`perf.json` 记中位与逐步骤中位，而同一份 HTML 的 `to_pdf` 实测在 161–187s 之间摆动；中位数相同的一次慢构建与一次快构建在门禁上完全一样，回退因此可能被噪声盖住 | **已修复**：`perf_baseline._medians()` 同时给出 `p90`（每个步骤一条），写进基线；报告仍以中位判回退，p90 供人看尾部。验收：`test_p90_names_the_slow_tail`（中位 92.5、p90 160）；基线重记后含 `p90` 段 |
| rf-146 | **`to_pdf` 的耗时方差比任何可优化的量都大，而日志看不出是谁在抖**：同一份 HTML、同一页数（849）今天四次实测 80.1s（关焊接）／133.9s／161.4s／186.9s；日志只在阶段边界各留一行（渲染＋焊接、TOC 链接、文本层、压缩），阶段内部没有读数 | **动作**：`to_pdf`／`print_pdf` 内部按阶段各打一行耗时（渲染各分卷、焊接、TOC 链接、文本层、结构压缩），run 结束后把这几行加进 `perf` 的步骤读数；连跑三次看分布，再决定要不要并行渲染。验收：日志里出现五段耗时且合计与 `to_pdf ok (…s)` 相差 <2s；`perf` 基线里出现这五段的中位与 p90。**已修复**：`lib/_stages.py` 定义行格式（`stage <name> <s>s`）与 `Timer`，`to_pdf`／`print_pdf` 在各阶段收尾处打一行，`make.py` 读回这些行并以 `deliver.to_pdf.<stage>` 写进 perf 窗口（与步骤总时长同一次记录）。**实测**（本书一次 `deliver --only to_pdf`）：browser 18.98 ／ render-parts 35.27 ／ merge 0.35 ／ weld 61.51 ／ outline 23.98 ／ toc-links 3.52 ／ text-layer 7.45 ／ compress 1.12，合计 152.18s 对步骤 152.91s（差 0.73s，在 2s 内）；基线已含这些键的中位与 p90。方差因此可归因：焊接一项就占 40% |
| rf-147 | **CJK 空格比的棘轮没有按实测收紧**：`data/baselines/cjk-spacing.json` 记的是实测值（`pdf` 0.028、`pdf-print` 0.019），而配置上限 `pdf_cjk_spacing_max` 仍是 0.05——1.8 倍余量。这个值从 0.017 涨到 0.028 是字体焊接的副作用，再焊一次或换字体栈就会继续爬，而直到 0.05 之前都不会有门禁说话 | **动作**：按「实测 × 1.5」把上限收到 `pdf` 0.042、`pdf-print` 0.030（写进 `base.json [toolchain]`，保留棘轮），并让 `--record-cjk` 在记录值高于上限时拒绝写入。验收：把上限改成 0.042 后 `verify_pdf` 仍绿；把焊接打开／关闭各跑一次，读数分别落在 0.028 / 0.017 量级且都被判为合格；用例覆盖「记录值高于上限即拒绝」。**已修复**：`base.json [toolchain]` 的 `pdf_cjk_spacing_max` 收到 **0.042**（实测 0.028 × 1.5），印刷版由已记录值 0.019 与其上限中更紧的一条判；`record_spacing()` 在记录值高于配置上限时抛 `ToolError` 并说明原因。用例：记录超上限被拒、两版各按更紧的一条判、当前实测值仍绿 |
| rf-148 | **EPUB 没有任何阅读侧验收**：分卷从 13 涨到 23、导航链接 2,440 → 2,914，结构更细是好事，但 `testplan` 的交付专项只有 `verify_epub.py` 的结构断言（spine、metadata、单 h1），没有一条判断「在真实阅读器里能不能翻、能不能跳」；`epubcheck` 也未接入 | **动作**：把 `epubcheck` 接进交付专项（有 jar 就跑、缺则报「未安装」不判红），再补一条人工抽检清单（目录跳转、脚注回链、代码块横向溢出、中文字体替换）。验收：`deliver` 后产出 `dist/epubcheck.json`；人为破坏 toc.ncx 的一个 `playOrder` 后门禁判红；`testplan` §4 增加这一行判据。**已修复**：`render/epubcheck.py` 两半——`record()` 在 EPUB 写完后跑工具并把摘要写进 `dist/epubcheck.json`（总数、按级别计数、前若干条消息），`judge()` 只对 `error` 级判红；工具缺失时打一行 `[skip] epubcheck 未安装` 且不失败（与 pikepdf／playwright 同一条规则）。`make.py` 新增 `epub_check` 步骤（**deliver 组**，跑在 `to_epub` 之后——它读的是那次交付产出的读数），`testplan` 已登记其判据与级别。用例：假工具写摘要并给出计数、缺工具走跳过路径返回 0、摘要含 error 时返回 1 |
| rf-124 | 分章渲染把 6 个字体族切成 152 份字体程序（约 18 KB/份，合计 2.67 MiB，两版相同）：每章一个 PDF 分卷，每卷各自做一次字体子集 | **已修复**：不动分卷，在合并之后把各分卷的程序焊成每面一份（`render/pdf_font_merge.py`：采集 → 归并 → 焊接 → 每页内容流重写），开关 `pdf_font_merge` 打开。**「任」后多一个空格的根因（字形级证据）**：`/W`、`/ToUnicode`、`TJ` 三者都不是——改写把「任」分到新码位 **0x0020**（标准版第 50 页 `/F6` 的 `Tj <0020>`，基线同一字形是 `Tj <1C93>`；两边该字的宽度都是 1000：新面 `/W` 无例外项、`/DW` 1000，基线面同样 `/DW` 1000）。问题在 pypdf 的口径：一个面的 `/ToUnicode` 里没有空格时，它的「空格码」回落成 `空格`（`_get_space_char`），于是拼作 0x20 的字形一律按空格计宽——`character_widths` 查不到就强制 200（pypdf 提取时 `space_width` 的默认值），「任」被算成 1/5 em（累计 `str_widths` 16,000 → 3,200），而它实际前进 12.35pt（缩放 0.75 × 16pt），越过「上一字形宽 + 空格宽」阈值（13.2 → 3.6）就插一个空格。全量扫过两版：基线 **0 页**、改写稿 **83 页**出现「非空格字形按空格计宽」，其中 **27 页**越过阈值，正是那 27 页，没有第二种成因。**修法**：0x0020 只给 `/ToUnicode` 是空格的字符（`SPACE_CODE` / `_unassigned`），别的字形跳过该码，焊出的程序里这一码是 `.notdef` 占位、`/W` 不给例外、`/ToUnicode` 不给条目。**实测（同一份 HTML、同一页框，开关开／关各重建一次，双版）**：程序 **152 → 6**（一面一份），程序存储标准版 2,811,137 → 177,801 B、印刷版 2,811,376 → 177,795 B（各 −2.51 MiB）；整档 9,038,744 → 6,161,311 B、9,114,572 → 6,244,827 B（各 −2.74 MiB）；页数 **849 / 831** 不变，657 条大纲条目（标题、层级、页号）逐条相同；逐页抽取文本 **849/849**、**831/831 逐字符相同**（不是折叠空白后），全量扫描「按空格计宽」0 页；`verify_pdf` 与 `verify_pdf --print` 双版绿，`TEXT_LAYER` 覆盖合并稿、`CJK_SPACING` 0.028（标准版，与基线同值）／0.019（印刷版）、`FONT_SWAP` 6 族与记录一致。开关落在书里（`data/config/base.json` 的 `pdf_font_merge: true`），工具链缺省仍是 false：本书是唯一用这份字体栈与这批分卷量过的书，别的书不该继承这个结论 |
| rf-136 | 架构审计的其余 P1：打包默认里混入了某本书的内容；源码坐标与摘录解析的形状被三处各写一遍；同一概念有八种拼写路径 | 按「一条规则一处实现」收口：坐标/摘录形状下沉到已有 `lib/_mdutil`、拼写收成一个枚举或常量、打包默认里只留通用值。逐条附证据后再动 | **已修复**：①打包默认不再描述某本书（`.java`/`org.h2`/`language: java`、模板里的 `org.h2` 句、本书术语表与 H2 类名），删除两个无读者的键，行为不变用旧/新默认的配置快照逐项比对证明；②坐标/摘录形状收口到 `lib/_mdutil`；③新增 `lib/_layers.py`，`check_architecture`/`claims`/`gate_trace`/`llm_policy` 从其派生 /
| rf-135 | 门禁自己看不见债：`audit/test_redundancy.py` 的 LOOSE-ASSERT 是词法判据，**37 条现存用例绕过去**；SUBSUMED 看不见主导写法 `self.mod.<sym>`，于是「真实套件无重复」那条一直绿着说假话 | 补齐两种判据（按 AST 取断言对象，而非正则匹配断言文本），并在同一片里用现存 37 条做回归基准；判据变严后出现的存量项进基线、棘轮只许降 | **已修复**：判据改读 AST（含别名），SUBSUMED 从 17 个文件扩到 158 个、LOOSE-ASSERT 开始判 36 条退出码用例；抓到 1 条真违规并修掉，3 个被吞掉的套件进基线（`data/baselines/test-redundancy.json`，登记 `KNOWN`、棘轮、移除即 exit 1）。耗时 1.72s → 1.8s /
| rf-134 | 一批用例**删掉被测行为仍然通过**：`test_scenarios_matrix.py:68` 的换行断言 `assertNotIn('\r\n', text.replace('\r\n','') and '')` 右值恒为 `''`，永远成立；同一文件 `:82-92` 的 `test_each_language_fixture_digests` 从不使用参数 `language`；`test_gate_entrypoints.py:85,106,116,120,124,139` 的「每个门禁都能跑/支持 `--json`」几处断言抓不住失败；`test_config.py:26-79` 的第一层用例直接读真实书且无 `skipUnless`，违反 `testplan §2.1.1` | 逐个改成能判红的形式：断言真实产物的属性（换行要读二进制或 `newline=''`）、把参数真正用上、门禁用例断言退出码与输出结构、读真书的用例改夹具或加 `skipUnless` 并写明它多证了什么 | **已修复**：换行维度改读字节并断言每支前提；语言用例真正使用参数；门禁用例断言退出码与报告形状（`SystemExit("error: …")` 不再当成功）；`test_config` 四组真书用例合并为一个 `skipUnless(REAL_BOOK)` 并写明多证了什么 /
| rf-133 | 版式这套「可覆盖的键」被声明了**四份**，而门禁只认其中一份：`_defaults/layout.json`（29 键，`lib/layout.py` 逐个读）、`config-schema.json` 只登记 12 个 `layout_*`、`print_pdf.CALIBRATION_KEYS` 21 个、`how-to-config.md` 文档 24 个。后果：`layout_page_size`、`layout_page_margin`、`layout_code_px`、`layout_column_px`、`layout_para_gap_em`、`layout_heading_gap_*` 等**约 20 个真的被读取的键在 `base.json` 里写一次就会判 `UNREGISTERED`**；同一条「版式键清单」有两套事实源，必漂 | 以 `layout.json` 为唯一清单：`config_schema` 的登记行由它生成或逐键对齐（一条用例断言两边集合相等），文档表只做人读的解释。顺带：`[paths].state`/`[paths].baselines` 有登记行但无人读、`_defaults/layout.json` 与书的 `base.json` 重复存同一值、某处读者硬编码回落与打包默认值不一致 | **已修复**：`layout.json` 成为唯一清单（新增 `print` 表、`layout.py` 发布 `KEYS`），`_config_schema` 从它派生全部 `toolchain.layout_*` 登记行（删掉 12 条手写行），`print_pdf.CALIBRATION_KEYS` 同源并退役无人读的 `layout_scale_min`；`doc_drift` 增 `check_layout_keys()`，手册改为解释而非第四份清单。顺带清掉无人读的 `[paths].state`/`baselines`、`base.json` 里重复的三个档位默认值、两处与默认值不符的硬编码回落 /
| rf-131 | 发布档的三件事都没有：10 分钟复用窗口只看 `HEAD` 与工作树，不看 `dist/` 是不是那次 `deliver` 产出的——在全新克隆、或删过产物的检出上，`p2` 会复用一份「没跑过 deliver」的通过记录；`p1` 通过后 `p2` 仍从头跑同一批步；`{build,lint,gates} ∥ {tests,order} ∥ {slow}` 的泳道并行没有 | **已修复**：先按职责拆再落地——`check_runner.py` 拆出 `check_record.py`（运行记录：`report_paths`／`produced_artifacts`／`_log_size`，内部调用一律经模块属性，用例的 patch 点因此仍只有一个）与 `check_lanes.py`（相位与泳道），入口行为不变。①**复用窗口自证产物**：运行记录写明自己写进 `dist/` 的文件与大小（`STEP_ARTIFACTS` → `artifact_paths()` → `produced_artifacts`），`check_record.artifacts_intact()` 要求这些文件仍在、且 mtime 不早于那次运行的开始时间，否则不复用；`test_a_cached_run_whose_artifact_is_gone_is_worth_running` 与 `…_older_than_it_is_worth_running` 各钉一条。②**跨档复用**：`SUBSUMES = {"p2": ("lint", "gates", "tests")}`，同 `HEAD`、干净工作区、窗口内通过的 `p1` 可顶替 `p2` 的这三步，且只借它记录里真有、标记也相同的步；`test_a_passing_p1_answers_lint_gates_and_tests_for_the_release` 钉住借走哪三步、`deliver`／`slow`／`order`／`artifact-gates` 仍归 `p2` 自己。③**泳道并行**：`PHASES` 是档位的相位表（`build` 独占第一相位；`deliver` 与 `{lint, gates}` 同相位；`{tests, order, slow, artifact-gates}` 收尾），`phases_for()` 对没有相位表的档位退化成「一相位一泳道」的原有顺序；`test_the_probe_reads_a_borrowed_report_and_runs_its_own_otherwise` 与 `phases_for` 的用例把借报告与分批两件事都钉住。`deliver` 不得与任何 pytest 会话同相位的硬约束写在 `PHASES` 的注释里（会话首尾对 `dist/` 与 `logs/` 做快照），不是靠记性 |
| rf-132 | 章首横幅是同一份装饰逐章重复：印刷版比标准版多 19 个 Form（逐章渐变软掩码）；点线目录与章首横幅都逐处重排，隔离重建成对测得点线 −20,825 B（目录重排、870 页）、单章横幅 −3,279 B，即把装饰共享最多省约 25 KB，对象数按实测记录而不是设体积门槛 | **已修复**：新增 `render/pdf_shared_forms.py`，把「画的是同一件事」的 Form 收成一份、各页的资源改指向它。比较键不做逐字节比对：先按被引用对象的摘要重命名每个资源名（渲染器逐页给样式编号，同一份渐变在这一章叫 `/P9`、下一章叫 `/P11`），再比字典、内容流与资源摘要；`/BBox`、`/Matrix` 或资源不同的 Form 一律不动，合并只能改对象住在哪，不能改一页画什么。**实测（同一份 HTML、同一页框，改前改后各跑一次 `make.py print`）**：829 页 → 829 页，Form 26 → 11、着色 pattern（PatternType 2）44 → 29（其中章首横幅 19 → 4）、对象 3,970 → 3,940，9,214,640 → 9,208,964 B（−5,676 B，−0.06%）。19 处章首横幅里 16 个只差资源编号，收成 1 个共享对象；另 3 个（`223,630,140×7`、`214,638,131×7`、`170,676,95×5`）尺寸与位置各不相同，合并会挪动或缩放横幅，故不并。**版面不变**：`verify_pdf --print --require-toc-links` 改前改后均绿（829 页、657 条大纲、657 条目录项、`TEXT_LAYER` 覆盖合并稿）；整份文件 36dpi 逐页栅格 **829/829 页逐字节相同**，章首页（第 35、51 页）300dpi 逐字节相同，横幅渐变采样像素改前改后同值（`(30,107,194)` → `(165,196,231)`）。体积只报不判：同一份未改代码的重建已在 `dist/` 上量到约 100 KB 的漂移，字节数当门槛会假红 |

## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — v0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — v0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — v0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — v0.4
